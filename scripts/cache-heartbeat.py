#!/usr/bin/env python3
"""maestro's cache heartbeat: keeps the main chat's 1-hour prompt cache warm while it sits idle.

The core is the transcript reading and the decision rules. Given the session transcript, the
current time and maestro's heartbeat numbers, decide() says whether to beat now, keep waiting, or
stop for good; audit() checks afterwards that a beat found the cache warm.
The plugin's Stop hook (asyncRewake) runs this script at the end of every turn: it becomes the
session's timer, and when the chat has idled long enough it exits 2 with one stderr line, which
wakes the idle session. A SessionEnd hook runs it with --disarm. stdout is unused (an asyncRewake
hook talks to Claude Code through its exit code and stderr only), except by --question.

No beat can reach a chat whose turn is still open on a question (AskUserQuestion). A PermissionRequest
hook runs this script with --question beside the dialog, and the first to decide wins: the person's
answer ends the hook, or shortly before the cache expires the hook closes the dialog and has Claude
ask in plain text and end the turn, after which the Stop hook's timer takes over.

Times are epoch seconds; a "unit" is one heartbeat minute (60 s live, shortened in tests with
MAESTRO_HEARTBEAT_UNIT_SECONDS). Stdlib only; the --disarm path (a SessionEnd hook with 1.5 s in
all) loads nothing but the modules above, the rest is imported where the arm path needs it.
"""
import fcntl
import json
import os
import signal
import subprocess
import sys
import time

TTL_UNITS = 60
STAND_DOWN_UNITS = 55
SHELLS = {"sh", "bash", "zsh", "dash", "env"}
BEAT_LINE = "maestro heartbeat: keeping the prompt cache warm. Reply with exactly . and nothing else; no tools."
OFF_LINE = ("maestro heartbeat: off for this session, the cache had expired before the beat (wrote {write}k, read {read}k). "
            "Reply with exactly this line and nothing else: maestro heartbeat is off for this session because the cache had expired.")
QUESTION_LINE = ("The user is away and has not answered yet; the question box was closed to keep the prompt cache warm. "
                 "This is not a refusal and not an approval. Do not choose for the user and do not start anything that depends "
                 "on the answer. End your turn now: write the same question with all its options as plain text, so the user "
                 "can answer when they are back.")


def unit_seconds():
    """Seconds in one heartbeat minute; the env var shortens it for tests."""
    import math
    try:
        value = float(os.environ.get("MAESTRO_HEARTBEAT_UNIT_SECONDS", ""))
    except ValueError:
        return 60.0
    return value if math.isfinite(value) and value > 0 else 60.0


def parse_time(text):
    """An ISO timestamp as Claude Code writes it (...Z) to epoch seconds, or None."""
    from datetime import datetime
    if not isinstance(text, str):
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def read_entries(path):
    """The transcript's JSON lines, without damaged lines and without sub-agent (sidechain) lines."""
    entries = []
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if isinstance(entry, dict) and entry.get("isSidechain") is not True:
                    entries.append(entry)
    except OSError:
        return []
    return entries


def is_request(entry):
    """An assistant line that carries a real API response's usage (not a synthetic notice)."""
    message = entry.get("message") if entry.get("type") == "assistant" else None
    return isinstance(message, dict) and isinstance(message.get("usage"), dict) and message.get("model") != "<synthetic>"


def _line_time(entry):
    return parse_time(entry.get("timestamp")) if isinstance(entry, dict) else None


def _first_lines(entries):
    """Index of the first line of every message id: a streamed response is written as several lines."""
    first = {}
    for index, entry in enumerate(entries):
        if is_request(entry) and entry["message"].get("id") is not None:
            first.setdefault(entry["message"]["id"], index)
    return first


def _request_at(entries, last, firsts=None):
    """The request whose last written line is entries[last], with its start time."""
    entry = entries[last]
    message = entry["message"]
    first = last
    if message.get("id") is not None:
        first = (firsts if firsts is not None else _first_lines(entries)).get(message["id"], last)
    ts = _line_time(entries[first - 1]) if first > 0 else None
    if ts is None:
        ts = _line_time(entries[first])
    return {"id": message.get("id"), "uuid": entry.get("uuid"), "ts": ts, "usage": message["usage"], "first": first}


def _requests(entries):
    """Every request in order, one per message id (a streamed response is written as several lines)."""
    last_of = {}
    order = []
    for index, entry in enumerate(entries):
        if not is_request(entry):
            continue
        key = entry["message"].get("id") or f"line-{index}"
        if key not in last_of:
            order.append(key)
        last_of[key] = index
    firsts = _first_lines(entries)
    found = [_request_at(entries, last_of[key], firsts) for key in order]
    return [request for request in found if request["ts"] is not None]


def newest_request(entries):
    """{"id", "uuid", "ts", "usage"} of the newest real request; ts is when that request started.

    The cache's TTL refreshes when a request starts, and assistant lines are written while the
    response streams, so the start is the timestamp of the entry just before the response's first
    line (the prompt or tool result that sent it), else that first line's own timestamp."""
    for index in range(len(entries) - 1, -1, -1):
        if is_request(entries[index]):
            request = _request_at(entries, index)
            if request["ts"] is None:
                return None
            return {key: request[key] for key in ("id", "uuid", "ts", "usage")}
    return None


def context_tokens(usage):
    return sum(int(usage.get(key) or 0) for key in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))


def uses_1h_cache(entries):
    """True when the newest request that wrote to the cache wrote the 1-hour kind. A fully cached
    request writes nothing, so it cannot tell, and an earlier one has to."""
    for entry in reversed(entries):
        if not is_request(entry):
            continue
        usage = entry["message"]["usage"]
        if (usage.get("cache_creation_input_tokens") or 0) > 0:
            detail = usage.get("cache_creation")
            return isinstance(detail, dict) and (detail.get("ephemeral_1h_input_tokens") or 0) > 0
    return False


def tool_running(entries):
    """True when the newest response called tools (parallel calls are separate lines of one message
    id) and any of them has no tool_result yet: the chat is working, not idle."""
    newest = None
    for index in range(len(entries) - 1, -1, -1):
        message = entries[index].get("message") if entries[index].get("type") == "assistant" else None
        if isinstance(message, dict) and message.get("id") and message.get("model") != "<synthetic>":
            newest = (index, message["id"])
            break
    if newest is None:
        return False
    wanted = []
    first = newest[0]
    for index, entry in enumerate(entries):
        message = entry.get("message") if entry.get("type") == "assistant" else None
        if isinstance(message, dict) and message.get("id") == newest[1] and isinstance(message.get("content"), list):
            first = min(first, index)
            wanted += [block["id"] for block in message["content"]
                       if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("id")]
    answered = set()
    for entry in entries[first:]:
        message = entry.get("message") if entry.get("type") == "user" else None
        if isinstance(message, dict) and isinstance(message.get("content"), list):
            answered.update(block.get("tool_use_id") for block in message["content"]
                            if isinstance(block, dict) and block.get("type") == "tool_result")
    return any(tool not in answered for tool in wanted)


LOCAL_PREFIXES = ("<command-name>", "<command-message>", "<command-args>", "<local-command-")


def _sent_with_next_request(entry):
    """A main-chain line that goes out with the model's next request: a typed prompt, a tool result or
    a queued command. The lines of a slash command (/usage) and a local command's output are written
    as user lines too, but they send no request: a command that does gets an assistant line after it."""
    if entry.get("type") == "user":
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, list):
            first = next((block for block in content if isinstance(block, dict) and block.get("type") == "text"), None)
            content = first.get("text") if first else None
        return not (isinstance(content, str) and content.lstrip().startswith(LOCAL_PREFIXES))
    attachment = entry.get("attachment")
    return entry.get("type") == "attachment" and isinstance(attachment, dict) and attachment.get("type") == "queued_command"


def pending_since(entries):
    """When the newest line written after the last assistant line was written, else None: the model's
    next request starts at that line, so the cache's clock restarts there although no response line is
    in the transcript yet."""
    for entry in reversed(entries):
        if entry.get("type") == "assistant":
            return None
        if _sent_with_next_request(entry):
            return _line_time(entry)
    return None


def audit(entries, beat_fired_at):
    """Did the beat find the cache warm? Looks at the first request that started after the beat.

    Returns ("none", None) when there is none yet, ("skip", usage) when the chat was compacted in
    between (a compaction rewrites the cache on purpose), ("expired", usage) when that request
    wrote more cache than it read, else ("ok", usage)."""
    for request in _requests(entries):
        if request["ts"] <= beat_fired_at:
            continue
        for entry in entries:
            if entry.get("type") == "system" and entry.get("subtype") == "compact_boundary":
                when = _line_time(entry)
                if when is not None and beat_fired_at < when <= request["ts"]:
                    return "skip", request["usage"]
        usage = request["usage"]
        written = usage.get("cache_creation_input_tokens") or 0
        read = usage.get("cache_read_input_tokens") or 0
        return ("expired" if written > read else "ok"), usage
    return "none", None


def decide(entries, now, numbers, unit, state):
    """What the timer does next: off, deadline, unarmed, stand_down, busy, fire or wait.

    The order of the checks is the rule: the switch and the session's own off flag first, then the
    run-time limit, then whether the chat is worth keeping warm, then the cache's age, then whether
    a tool is mid-run, and only then the idle time itself. The idle time counts from the newest request's
    start, or from a prompt, tool result or queued command written after it (the turn is under way)."""
    if not numbers.get("heartbeat") or state.get("off"):
        return "off"
    if state.get("since") and now - state["since"] >= numbers["heartbeat_max_hours"] * 60 * unit:
        return "deadline"
    request = newest_request(entries)
    if (request is None or context_tokens(request["usage"]) <= numbers["heartbeat_min_context_tokens"]
            or not uses_1h_cache(entries)):
        return "unarmed"
    since = pending_since(entries)
    idle = (now - max(request["ts"], since or 0)) / unit
    if idle >= STAND_DOWN_UNITS:
        return "stand_down"
    if tool_running(entries):
        return "busy"
    if idle >= numbers["heartbeat_idle_minutes"]:
        return "fire"
    return "wait"


def decide_question(entries, now, numbers, unit, state):
    """What the question's timer does next: off, unarmed, stand_down, close or wait. Only a request
    refreshes the cache, so the age counts from the newest one (the request that asked). Past the
    stand-down the cache is lost anyway: the question stays open and the rebuild waits for its answer."""
    if not numbers.get("heartbeat") or state.get("off"):
        return "off"
    request = newest_request(entries)
    if (request is None or context_tokens(request["usage"]) <= numbers["heartbeat_min_context_tokens"]
            or not uses_1h_cache(entries)):
        return "unarmed"
    age = (now - request["ts"]) / unit
    if age >= STAND_DOWN_UNITS:
        return "stand_down"
    return "close" if age >= numbers["heartbeat_question_minutes"] else "wait"


def load_numbers():
    """The heartbeat numbers from maestro's settings (defaults in chief-run.py, one source), clamped
    to what works: an idle time under 5 would beat back to back, 55 or more never beats. The same
    bounds keep a question open for at least 5 minutes and close it before the cache is lost."""
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parent.parent / "skills" / "chief" / "scripts" / "chief-run.py"
    spec = importlib.util.spec_from_file_location("chief_run", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    numbers = module.settings()
    numbers["heartbeat_idle_minutes"] = min(54, max(5, numbers["heartbeat_idle_minutes"]))
    numbers["heartbeat_question_minutes"] = min(54, max(5, numbers["heartbeat_question_minutes"]))
    numbers["heartbeat_max_hours"] = min(24, max(0.5, numbers["heartbeat_max_hours"]))
    numbers["heartbeat_min_context_tokens"] = max(0, numbers["heartbeat_min_context_tokens"])
    return numbers


def _safe_session_id(session_id):
    return "".join(char if char.isalnum() or char in "-_." else "_" for char in session_id)


def state_path(session_id):
    """<chief home>/heartbeat/<session id>.json; the chief-run import is avoided on purpose, a
    SessionEnd hook has 1.5 s in all."""
    home = os.environ.get("CHIEF_HOME") or os.path.join(os.path.expanduser("~"), ".chief")
    return os.path.join(home, "heartbeat", _safe_session_id(session_id) + ".json")


def read_state(path):
    try:
        with open(path, encoding="utf-8") as handle:
            state = json.load(handle)
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def write_state(path, state):
    """Whole file or nothing: readers never see half a state."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = f"{path}.{os.getpid()}.tmp"
    try:
        with open(temp, "w", encoding="utf-8") as out:
            json.dump(state, out)
        os.replace(temp, path)
    except BaseException:
        try:
            os.remove(temp)
        except OSError:
            pass
        raise


class _Lock:
    """An exclusive lock on the session (a lock file beside its state), held while a timer decides
    to beat and writes its state, and while a disarm ends the session, so the two cannot interleave."""

    def __init__(self, path):
        self.path = path[:-len(".json")] + ".lock" if path.endswith(".json") else path + ".lock"

    def __enter__(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(self.fd, fcntl.LOCK_EX)
        return self

    def __exit__(self, *_):
        os.close(self.fd)


def _ps(pid, fields):
    try:
        done = subprocess.run(["ps", "-o", fields, "-p", str(pid)], capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip()


def claude_pid(start=None):
    """The process that runs this hook, i.e. Claude Code: walk up from the parent (or `start`) past
    shell wrappers, at most 3 hops. Returns its pid and the chain [[pid, command], ...] for the log.
    If all 3 hops are shells, the third one's parent is taken."""
    pid = os.getppid() if start is None else start
    chain = []
    for _ in range(3):
        fields = _ps(pid, "ppid=,comm=").split(None, 1)
        chain.append([pid, _ps(pid, "command=")])
        name = os.path.basename(fields[1].strip()).lstrip("-") if len(fields) > 1 else ""
        if name not in SHELLS:
            return pid, chain
        try:
            pid = int(fields[0])
        except ValueError:
            return pid, chain
    return pid, chain


def is_headless(environ, chain):
    """True for a `claude -p` / `--print` run, which no person attends and which an async Stop hook
    would keep alive and beating. Claude Code gives its hooks CLAUDE_CODE_SESSION_ATTENDED, 0 under -p
    and 1 in a chat (the terminal, the VS Code extension); when that is missing, the claude process's
    own command line (the last of the chain) says -p or --print."""
    attended = environ.get("CLAUDE_CODE_SESSION_ATTENDED")
    if attended in ("0", "1"):
        return attended == "0"
    tokens = (chain[-1][1] if chain else "").split()
    if not any("claude" in token for token in tokens[:2]):  # the binary, or node and its claude script
        return False
    return any(token in ("-p", "--print") for token in tokens[1:])


def parent_gone(pid):
    """True only when Claude Code is certainly gone: no such process, or this timer was adopted by init."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except OSError:  # PermissionError: it exists, it is just not ours to signal
        pass
    return os.getppid() == 1


WAKE_KINDS = ("human", "task-notification")


def _has_beat_line(value):
    if isinstance(value, str):
        return BEAT_LINE in value  # anywhere: the hook's stderr may arrive wrapped
    if isinstance(value, dict):
        return any(_has_beat_line(item) for item in value.values())
    if isinstance(value, list):
        return any(_has_beat_line(item) for item in value)
    return False


def _after(entries, when):
    return [entry for entry in entries if (_line_time(entry) or 0) > when]


def _is_person(entry):
    """A typed message or a finished background task. Claude Code files the beat's own wake as a
    task-notification too, with the beat line in it: that is the beat, not a task that finished."""
    if entry.get("type") != "user" or not isinstance(entry.get("origin"), dict):
        return False
    kind = entry["origin"].get("kind")
    return kind == "human" or (kind in WAKE_KINDS and not _has_beat_line(entry))


def _person_follows(entries):
    """A typed message or a finished background task: the user is (still) there."""
    return any(_is_person(entry) for entry in entries)


def _is_typed(entry):
    return entry.get("type") == "user" and isinstance(entry.get("origin"), dict) and entry["origin"].get("kind") == "human"


def _person_before_beat(entries, beat_fired_at):
    """True when a typed message or a finished task comes after the beat but before its wake line (or,
    with no wake line, before the first response): the beat never arrived, the next request is theirs."""
    for entry in _after(entries, beat_fired_at):
        if not _is_typed(entry) and _has_beat_line(entry):
            return False
        if _person_follows([entry]):
            return True
        if is_request(entry):
            return False
    return False


def beat_turn(entries, beat_fired_at, last_message):
    """Was the turn that just ended the beat's own? True when the beat's wake line is in the
    transcript after the beat and nobody typed or finished a task since; only when the transcript
    shows no wake line at all does a bare "." as the last reply stand for it."""
    after = _after(entries, beat_fired_at)
    for index, entry in enumerate(after):
        if not _is_typed(entry) and _has_beat_line(entry):  # a typed message that quotes the line is not the wake
            return not _person_follows(after[index + 1:])
    return (last_message or "").strip() == "."


def _log(session_id, text):
    """One line in the audit log. A log that cannot be written never stops the timer or a beat."""
    try:
        folder = os.path.dirname(state_path(session_id))
        os.makedirs(folder, exist_ok=True)
        from datetime import datetime, timezone
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
        with open(os.path.join(folder, "audit.log"), "a", encoding="utf-8") as handle:
            handle.write(f"{stamp} {session_id} {text}\n")
    except Exception:
        pass


def _clean(folder):
    """Drop state files of sessions that ended without a disarm (the audit log stays)."""
    limit = time.time() - 48 * 3600
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        path = os.path.join(folder, name)
        try:
            if name != "audit.log" and os.path.isfile(path) and os.path.getmtime(path) < limit:
                os.remove(path)
        except OSError:
            pass


def _beat_marker(hook):
    """The session's heartbeat-beat-<session_id> file in its cwd's git dir (Stop stdin `cwd`, else
    this hook's own), or None outside a work tree. Auto-save Stop hooks skip when any session's
    marker is fresh (see git-check.py)."""
    cwd = hook.get("cwd") if isinstance(hook.get("cwd"), str) and hook.get("cwd") else os.getcwd()
    try:
        name = "heartbeat-beat-" + _safe_session_id(hook["session_id"])
        done = subprocess.run(["git", "-C", cwd, "rev-parse", "--is-inside-work-tree", "--git-path", name],
                              capture_output=True, text=True, timeout=1)
        inside, path = done.stdout.split("\n")[:2]
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return os.path.join(cwd, path) if done.returncode == 0 and inside == "true" and path else None


def _leave_marker(hook, when, unit):
    """Write the beat time and owner. Best effort and silent: stderr is the wake text."""
    try:
        path = _beat_marker(hook)
        if path:
            with open(path, "w", encoding="utf-8") as out:
                json.dump({"session_id": hook["session_id"], "beat_fired_at": when}, out)
            directory = os.path.dirname(path)
            for name in os.listdir(directory):
                if name.startswith("heartbeat-beat-") and name != os.path.basename(path):
                    try:
                        other = os.path.join(directory, name)
                        if os.lstat(other).st_mtime < when - 60 * unit:
                            os.unlink(other)
                    except Exception:
                        pass
    except Exception:
        pass


def _drop_marker(hook):
    """Remove only this session's marker, best effort and silent."""
    try:
        path = _beat_marker(hook)
        if path:
            os.remove(path)
    except Exception:
        pass


def _ended_since(path, start):
    """True when the session was disarmed (a tombstone in the state file) at or after `start`."""
    ended = read_state(path).get("ended")
    return isinstance(ended, (int, float)) and not isinstance(ended, bool) and ended >= start


def arm(hook):
    """The Stop hook's timer, behind a guard: any failure ends it silently with exit 0, because stderr
    on exit 2 is the wake text and a traceback or exit 1 at every Stop is worse than no heartbeat."""
    try:
        return _arm(hook)
    except Exception:
        return 0


def _arm(hook):
    """The timer itself: runs until it is due to beat (exit 2, the beat line on stderr) or has
    no reason left to stay (exit 0). A newer timer for the same session takes over the state file
    and this one leaves. A disarm that comes after this timer started (even before it wrote any
    state) leaves a tombstone, and the timer leaves too; a Stop after the disarm starts later and arms."""
    start = time.time()
    session_id, transcript = hook.get("session_id"), hook.get("transcript_path")
    if not (isinstance(session_id, str) and session_id and isinstance(transcript, str) and transcript):
        return 0
    import math
    chosen, chain = claude_pid()
    if is_headless(os.environ, chain):
        return 0
    unit = unit_seconds()
    time.sleep(unit / 30)  # the transcript's last lines are still being written when Stop fires
    path = state_path(session_id)
    _clean(os.path.dirname(path))
    numbers = load_numbers()
    if not numbers.get("heartbeat"):
        return 0
    old = read_state(path)
    entries = read_entries(transcript)
    request = newest_request(entries)
    fired = old.get("beat_fired_at")
    fired = fired if isinstance(fired, (int, float)) else None
    newest = request["ts"] if request else time.time()
    on_beat_turn = fired is not None and beat_turn(entries, fired, hook.get("last_assistant_message") or "")
    since = old["since"] if on_beat_turn and isinstance(old.get("since"), (int, float)) else newest
    if not on_beat_turn:
        _drop_marker(hook)  # the beat turn is over; a stale marker would make auto-save hooks skip a real turn
    beats = old.get("beats") if isinstance(old.get("beats"), int) else 0
    if fired is None or _person_follows(_after(entries, fired)):
        beats = 0
    where = f"claude_pid={chosen} chain={json.dumps(chain)}"  # on every line a timer writes, so once per timer
    if beats >= math.ceil(numbers["heartbeat_max_hours"] * 60 / numbers["heartbeat_idle_minutes"]) + 1:
        _log(session_id, f"cap beats={beats} {where}")
        return 0
    state = {"pid": os.getpid(), "claude_pid": chosen, "chain": chain, "since": since, "off": old.get("off"),
             "beats": beats, "transcript": transcript, "background_tasks": hook.get("background_tasks")}
    previous = None
    if fired is not None and not _person_before_beat(entries, fired):  # else the next request is theirs, not the beat's
        verdict, usage = audit(entries, fired)
        previous = usage
        if verdict == "expired":
            written, read = usage.get("cache_creation_input_tokens") or 0, usage.get("cache_read_input_tokens") or 0
            state["off"] = "expired"
            with _Lock(path):
                if _ended_since(path, start):
                    return 0
                write_state(path, state)
                _leave_marker(hook, time.time(), unit)
                print(OFF_LINE.format(write=round(written / 1000), read=round(read / 1000)), file=sys.stderr)
                _log(session_id, f"expired write={written} read={read} {where}")
                return 2
    with _Lock(path):
        if _ended_since(path, start):
            return 0
        write_state(path, state)
    while True:
        if read_state(path).get("pid") != os.getpid():
            return 0
        if parent_gone(chosen):
            _log(session_id, f"parent_gone {where}")
            return 0
        verdict = decide(read_entries(transcript), time.time(), numbers, unit, state)
        if verdict in ("wait", "busy"):
            time.sleep(unit / 2)
            continue
        if verdict != "fire":
            if verdict != "unarmed":  # a small or 5-minute-cache chat is the common case, not worth a line per turn
                _log(session_id, f"{verdict} {where}")
            return 0
        with _Lock(path):  # a disarm or a newer timer may have taken the state since the loop's check
            current = read_state(path)
            if current.get("pid") != os.getpid():
                return 0
            current["beat_fired_at"] = time.time()
            current["beats"] = beats + 1
            write_state(path, current)
            _leave_marker(hook, current["beat_fired_at"], unit)
            prev = previous or {}
            print(BEAT_LINE, file=sys.stderr)
            _log(session_id, "beat prev_write={} prev_read={} {}".format(
                prev.get("cache_creation_input_tokens", 0) if previous else "-",
                prev.get("cache_read_input_tokens", 0) if previous else "-", where))
            return 2


def question(hook):
    """The PermissionRequest hook's timer. Any failure leaves the question open: no output is no decision."""
    try:
        return _question(hook)
    except Exception:
        return 0


def _question(hook):
    """Wait beside an open question; close it (a deny on stdout) when the cache is about to expire.
    Claude Code stops this process when the person answers first. The Stop timer's state is only read."""
    session_id, transcript = hook.get("session_id"), hook.get("transcript_path")
    if hook.get("tool_name") != "AskUserQuestion" or hook.get("agent_id"):
        return 0
    if not (isinstance(session_id, str) and session_id and isinstance(transcript, str) and transcript):
        return 0
    chosen, chain = claude_pid()
    if is_headless(os.environ, chain):
        return 0
    unit = unit_seconds()
    time.sleep(unit / 30)  # the request that asked may still be on its way into the transcript
    numbers = load_numbers()
    where = f"claude_pid={chosen} chain={json.dumps(chain)}"
    while not parent_gone(chosen):
        verdict = decide_question(read_entries(transcript), time.time(), numbers, unit, read_state(state_path(session_id)))
        if verdict == "wait":
            time.sleep(unit / 2)
            continue
        if verdict == "close":
            _log(session_id, f"question_closed {where}")
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest",
                                                     "decision": {"behavior": "deny", "message": QUESTION_LINE}}}))
        elif verdict == "stand_down":
            _log(session_id, f"question_stand_down {where}")
        return 0
    return 0


def disarm(hook):
    """The SessionEnd hook: replace the session's state with a tombstone (the time it ended), which
    stops a timer about to beat and one that has not written its state yet, then stop the recorded
    timer. Only json, os, signal, subprocess, sys, fcntl and time: the hook has 1.5 s in all."""
    try:
        session_id = hook.get("session_id")
        if not (isinstance(session_id, str) and session_id):
            return 0
        path = state_path(session_id)
        with _Lock(path):
            pid = read_state(path).get("pid")
            write_state(path, {"ended": time.time()})
        if isinstance(pid, int) and not isinstance(pid, bool) and pid > 1 and pid != os.getpid():
            os.kill(pid, 0)
            if "cache-heartbeat.py" in _ps(pid, "command="):
                os.kill(pid, signal.SIGTERM)
    except Exception:  # a hook that fails must not trouble the session ending
        pass
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    try:
        hook = json.load(sys.stdin)
    except ValueError:
        hook = {}
    if not isinstance(hook, dict):
        hook = {}
    if "--disarm" in argv:
        return disarm(hook)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # a disarm asks the timer to leave
    if "--question" in argv:
        return question(hook)
    return arm(hook)


if __name__ == "__main__":
    sys.exit(main())
