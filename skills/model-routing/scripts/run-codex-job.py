#!/usr/bin/env python3
"""Run one Codex job and print a compact JSON summary instead of its transcript.

The brief is read from stdin. The full event log is kept on disk; its path is printed
only when the job did not complete.

A job is watched, not timed out: Codex writes an event for every step, so a job whose log has
not grown for --stall-minutes (default 20; --command-stall-minutes, default 60, while a shell
command it started is still running) is stopped as `stalled`, and one still running after
--max-hours (default 6) is stopped as `timed_out`. A job that keeps working runs on. Defaults
come from ~/.chief/settings.json (`codex_stall_minutes`, `codex_command_stall_minutes`,
`codex_max_hours`) when it sets them.
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

EFFORTS = ["low", "medium", "high", "xhigh", "max", "ultra"]
SANDBOXES = ["danger-full-access", "workspace-write", "read-only"]
USAGE_KEYS = {
    "input_tokens": "input",
    "cached_input_tokens": "cached",
    "output_tokens": "output",
    "reasoning_output_tokens": "reasoning",
}
USAGE_LIMIT_MARKERS = ["usage limit", "rate limit", "rate_limit"]
DEFAULTS = {"codex_stall_minutes": 20, "codex_command_stall_minutes": 60, "codex_max_hours": 6}
POLL_SECONDS = 15


def settings():
    """maestro's numbers: the defaults, overridden by ~/.chief/settings.json (CHIEF_HOME moves it)."""
    home = os.environ.get("CHIEF_HOME") or os.path.join(os.path.expanduser("~"), ".chief")
    values = dict(DEFAULTS)
    try:
        with open(os.path.join(home, "settings.json"), encoding="utf-8") as handle:
            stored = json.load(handle)
        values.update({key: stored[key] for key in DEFAULTS if isinstance(stored.get(key), (int, float))})
    except (OSError, ValueError, AttributeError):
        pass
    return values


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="Codex model slug, e.g. gpt-6-luna")
    parser.add_argument("--effort", default="medium", choices=EFFORTS)
    parser.add_argument(
        "--sandbox",
        default="danger-full-access",
        choices=SANDBOXES,
        help="danger-full-access (default) runs commands like a Claude agent: network, tests, local containers",
    )
    parser.add_argument("--cd", default=os.getcwd(), help="working root for the job")
    parser.add_argument("--resume", metavar="THREAD_ID", help="continue an earlier job's thread")
    parser.add_argument("--label", default="job", help="short name used in the log folder")
    numbers = settings()
    parser.add_argument("--stall-minutes", type=float, default=numbers["codex_stall_minutes"],
                        help="stop the job when its event log has not grown for this long")
    parser.add_argument("--command-stall-minutes", type=float, default=numbers["codex_command_stall_minutes"],
                        help="the same, while a shell command Codex started is still running (a long test suite)")
    parser.add_argument("--max-hours", type=float, default=numbers["codex_max_hours"],
                        help="stop the job when it is still running after this long")
    return parser.parse_args(argv)


def build_command(args, last_message_path):
    common = [
        "-m", args.model,
        "-c", f'model_reasoning_effort="{args.effort}"',
        "--disable", "multi_agent",
        "--json",
        "-o", last_message_path,
    ]
    if args.resume:
        return ["codex", "exec", "resume", *common, "-c", f'sandbox_mode="{args.sandbox}"', args.resume, "-"]
    return ["codex", "exec", *common, "-s", args.sandbox, "-C", args.cd, "-"]


def error_text(event):
    error = event.get("error")
    if isinstance(error, dict):
        return error.get("message") or json.dumps(error)
    return event.get("message") or (error if isinstance(error, str) else None)


def summarise_events(log_path):
    thread_id, error = None, None
    usage = {short: 0 for short in USAGE_KEYS.values()}
    steps, largest_item_chars = 0, 0
    with open(log_path, encoding="utf-8") as log:
        for line in log:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            event_type = event.get("type", "")
            if event_type == "thread.started":
                thread_id = event.get("thread_id")
            elif event_type == "item.completed":
                steps += 1
                largest_item_chars = max(largest_item_chars, len(line))
            elif event_type == "turn.completed":
                for key, short in USAGE_KEYS.items():
                    usage[short] += (event.get("usage") or {}).get(key, 0)
            elif event_type == "error" or event_type.endswith(".failed"):
                error = error_text(event) or event_type
    return thread_id, usage, steps, largest_item_chars, error


RUN_TAG = re.compile(r"^Run:[ \t]*(.+?)(?=[ \t]+(?:Task|Role):|[ \t]*$)(?:[ \t]+Task:[ \t]*(\S+))?(?:[ \t]+Role:[ \t]*(\S+))?", re.MULTILINE)


def parse_run_tag(brief):
    """The orchestrator run a brief belongs to, from its `Run: <dir>   Task: <id>   Role: <role>` line."""
    match = RUN_TAG.search("\n".join(brief.splitlines()[:5]))
    if not match:
        return None
    return {"run": match.group(1), "task": match.group(2), "role": match.group(3)}


def record_path(run_dir, stamp, label):
    return os.path.join(run_dir, "agents", f"codex-{stamp}-{label}.json")


def write_record(path, record):
    """Write the job's record for the run dashboard, replacing the earlier one atomically."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = f"{path}.{os.getpid()}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=1)
    os.replace(temporary, path)


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def read_text(path):
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as handle:
        return handle.read().strip()


def stop_group(process, sig):
    try:
        os.killpg(process.pid, sig)
    except (ProcessLookupError, PermissionError):
        try:
            process.send_signal(sig)
        except ProcessLookupError:
            pass


def command_running(log_path):
    """True when the log's last event starts a shell command that has not finished yet."""
    try:
        with open(log_path, "rb") as log:
            log.seek(max(os.path.getsize(log_path) - 65536, 0))
            lines = log.read().decode("utf-8", "replace").strip().splitlines()
        event = json.loads(lines[-1]) if lines else {}
    except (OSError, ValueError):
        return False
    return event.get("type") == "item.started" and (event.get("item") or {}).get("type") == "command_execution"


def watch(process, log_path, stall_seconds, max_seconds, poll=POLL_SECONDS, command_stall_seconds=None):
    """Wait for the job; stop it when its log stops growing or it runs too long. None, stalled or timed_out.
    While a shell command runs, Codex writes nothing, so silence then gets command_stall_seconds."""
    started = last_change = time.monotonic()
    size = -1
    while process.poll() is None:
        time.sleep(poll)
        now = time.monotonic()
        try:
            current = os.path.getsize(log_path)
        except OSError:
            current = size
        if current != size:
            size, last_change = current, now
        limit = stall_seconds
        if command_stall_seconds and now - last_change >= stall_seconds and command_running(log_path):
            limit = command_stall_seconds
        reason = ("stalled" if now - last_change >= limit
                  else "timed_out" if now - started >= max_seconds else None)
        if reason:
            stop_group(process, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                stop_group(process, signal.SIGKILL)
                process.wait()
            return reason
    return None


def classify(exit_code, error, stopped=None):
    if stopped:
        return stopped
    if error and any(marker in error.lower() for marker in USAGE_LIMIT_MARKERS):
        return "rate_limited"
    if exit_code != 0 or error:
        return "failed"
    return "completed"


def main():
    args = parse_args()
    brief = sys.stdin.read()
    if not brief.strip():
        print(json.dumps({"status": "failed", "error": "empty brief on stdin"}))
        return 2

    stamp = time.strftime("%Y%m%d-%H%M%S")
    tag = parse_run_tag(brief)
    orchestrator_run = tag["run"] if tag and os.path.isfile(os.path.join(tag["run"], "run.json")) else None
    logs_root = os.path.join(orchestrator_run, "codex") if orchestrator_run else os.path.join(tempfile.gettempdir(), "codex-runs")
    run_dir = os.path.join(logs_root, f"{stamp}-{args.label}")
    os.makedirs(run_dir, exist_ok=True)
    log_path = os.path.join(run_dir, "events.jsonl")
    last_message_path = os.path.join(run_dir, "last-message.txt")
    record_file, record = None, None
    if orchestrator_run:
        record_file = record_path(orchestrator_run, stamp, args.label)
        record = {"provider": "chatgpt", "model": args.model, "effort": args.effort, "task": tag["task"],
                  "role": tag["role"], "label": args.label, "status": "running", "pid": os.getpid(),
                  "started": now_iso(), "ended": None, "thread_id": args.resume, "resumed": bool(args.resume),
                  "usage": None, "log": log_path}
        write_record(record_file, record)

    stderr_path = os.path.join(run_dir, "stderr.txt")
    with open(log_path, "w", encoding="utf-8") as log, open(stderr_path, "w", encoding="utf-8") as errors:
        process = subprocess.Popen(
            build_command(args, last_message_path),
            stdin=subprocess.PIPE,
            stdout=log,
            stderr=errors,
            text=True,
            cwd=args.cd,
            start_new_session=True,  # its own process group, so a stop also ends the commands it started
        )
        try:
            process.stdin.write(brief)
            process.stdin.close()
        except BrokenPipeError:
            pass
        stopped = watch(process, log_path, args.stall_minutes * 60, args.max_hours * 3600,
                        command_stall_seconds=args.command_stall_minutes * 60)

    thread_id, usage, steps, largest_item_chars, error = summarise_events(log_path)
    if stopped == "stalled":
        error = f"no new Codex event for {args.stall_minutes:g} minutes; the job was stopped"
    elif stopped == "timed_out":
        error = f"still running after {args.max_hours:g} hours; the job was stopped"
    elif process.returncode != 0 and not error:
        error = "\n".join(read_text(stderr_path).strip().splitlines()[-15:]) or f"codex exited with {process.returncode}"
    status = classify(process.returncode, error, stopped)

    summary = {
        "status": status,
        "thread_id": thread_id or args.resume,
        "usage": usage,
        "steps": steps,
        "largest_item_chars": largest_item_chars,
    }
    if args.resume:
        summary["usage_scope"] = "thread total so far"
    summary["last_message"] = read_text(last_message_path)
    if status != "completed":
        summary.update({"exit_code": process.returncode, "error": error, "log": log_path})
    if record_file:
        record.update(status=status, ended=now_iso(), thread_id=summary["thread_id"], usage=usage,
                      steps=steps, last_message=summary["last_message"], error=error)
        write_record(record_file, record)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
