#!/usr/bin/env python3
"""Where Claude Code usage went on this machine, from its transcripts, without spending a model turn.

  token-report.py [--days 7] [--compare 35] [--json] [--config-dir ~/.claude]
  token-report.py --cold [--days 7]

Reads every main-session and subagent transcript under <config dir>/projects and prints, for the
last --days and (with --compare N) for the same-length window starting N days ago:
  - API-equivalent cost and tokens, by model, split into main sessions and subagents;
  - start-up context: the first request's prompt size, median per main session and per subagent
    agent type (general-purpose agents load every skill, MCP tool and connector; lean ones do not);
  - requests whose prompt was over 200k tokens, the sign of long threads re-sent on every step.
Prices come from model-routing's prices.json; a model missing there is counted but left unpriced.
On a subscription the cost shows where usage went, not what is billed.

--cold replaces that report with the cold returns of the main chat: requests that rebuilt the prompt
cache (cache write over 20k and over the cache read), by the idle gap since the previous request, with
the cost if the cache had been warm, the wake cause for gaps of 55 min to 8 h, and the cache heartbeat's
own beats. It is the measure for comparing a week with the heartbeat against one without.
"""
import argparse
import collections
import glob
import importlib.util
import json
import os
import statistics
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

CHIEF_RUN = Path(__file__).resolve().parent / "chief-run.py"
BIG_PROMPT = 200_000
COLD_WRITE = 20_000
BEAT_MARKER = "maestro heartbeat: keeping the prompt cache warm."
GAPS = [("<55m", 55), ("55m-2h", 120), ("2h-8h", 480), (">8h", None)]
CAUSES = ("typed", "background task", "heartbeat", "hook", "other")
COLD_HINTS = ('"assistant"', '"human"', "task-notification", "hook_", "stop_hook_summary", "maestro heartbeat",
              "queued_command", '"peer"')


def load_chief_run():
    spec = importlib.util.spec_from_file_location("chief_run", CHIEF_RUN)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prompt_size(usage):
    return sum(usage.get(key, 0) or 0 for key in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))


def agent_type(path):
    try:
        with open(path[: -len(".jsonl")] + ".meta.json") as meta:
            return json.load(meta).get("agentType") or "?"
    except (OSError, ValueError):
        return "?"


def new_bucket():
    return {"cost": 0.0, "unpriced_requests": 0, "requests": 0, "big_prompts": 0, "sessions": 0,
            "tokens": collections.Counter(), "by_model": collections.defaultdict(float),
            "startup": collections.defaultdict(list)}


def scan(config_dir, windows, price, prices):
    """Fill one bucket per window name from every transcript touched since the earliest window start."""
    earliest = min(start for start, _ in windows.values())
    buckets = {name: {"main": new_bucket(), "subagents": new_bucket()} for name in windows}
    pattern = os.path.join(glob.escape(config_dir), "projects", "**", "*.jsonl")
    for path in glob.iglob(pattern, recursive=True):
        try:
            if datetime.fromtimestamp(os.path.getmtime(path), timezone.utc) < earliest:
                continue
        except OSError:
            continue
        sub = os.sep + "subagents" + os.sep in path
        kind = "subagents" if sub else "main"
        label = agent_type(path) if sub else "main session"
        seen, first = set(), None
        try:
            handle = open(path, errors="replace")
        except OSError:
            continue
        with handle:
            for line in handle:
                if '"assistant"' not in line:
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                message = entry.get("message")
                if entry.get("type") != "assistant" or not isinstance(message, dict):
                    continue
                usage = message.get("usage")
                if not usage or message.get("id") in seen:
                    continue
                seen.add(message.get("id"))
                try:
                    when = datetime.fromisoformat(entry.get("timestamp", "").replace("Z", "+00:00"))
                except ValueError:
                    continue
                window = next((name for name, (start, end) in windows.items() if start <= when < end), None)
                size = prompt_size(usage)
                if first is None:
                    first = (window, size)
                if window is None:
                    continue
                bucket = buckets[window][kind]
                model = message.get("model") or "?"
                cost = price(model, usage, prices)
                bucket["requests"] += 1
                bucket["big_prompts"] += size > BIG_PROMPT
                bucket["tokens"]["input"] += usage.get("input_tokens", 0) or 0
                bucket["tokens"]["cache_write"] += usage.get("cache_creation_input_tokens", 0) or 0
                bucket["tokens"]["cache_read"] += usage.get("cache_read_input_tokens", 0) or 0
                bucket["tokens"]["output"] += usage.get("output_tokens", 0) or 0
                if cost is None:
                    bucket["unpriced_requests"] += model != "<synthetic>"
                else:
                    bucket["cost"] += cost
                    bucket["by_model"][model] += cost
        if first and first[0] is not None:
            bucket = buckets[first[0]][kind]
            bucket["sessions"] += 1
            bucket["startup"][label].append(first[1])
    return buckets


def summarize(bucket):
    return {
        "cost_usd": round(bucket["cost"], 2),
        "requests": bucket["requests"],
        "sessions": bucket["sessions"],
        "prompts_over_200k": bucket["big_prompts"],
        "unpriced_requests": bucket["unpriced_requests"],
        "tokens": dict(bucket["tokens"]),
        "cost_by_model": {model: round(cost, 2) for model, cost in sorted(bucket["by_model"].items(), key=lambda kv: -kv[1])},
        "startup_median_tokens": {label: {"median": int(statistics.median(sizes)), "count": len(sizes)}
                                  for label, sizes in sorted(bucket["startup"].items(), key=lambda kv: -len(kv[1]))},
    }


def millions(value):
    return f"{value / 1e6:,.1f}M"


def render(report):
    lines = []
    for name, window in report["windows"].items():
        total = window["main"]["cost_usd"] + window["subagents"]["cost_usd"]
        lines.append(f"== {name}: {window['from']} to {window['to']}  API-equivalent ${total:,.0f}")
        for kind in ("main", "subagents"):
            part = window[kind]
            tokens = part["tokens"]
            lines.append(f"  {kind:<9} ${part['cost_usd']:>8,.0f}  {part['sessions']:>5} started  {part['requests']:>7,} requests"
                         f"  {part['prompts_over_200k']:>6,} over 200k  write {millions(tokens.get('cache_write', 0))}"
                         f"  read {millions(tokens.get('cache_read', 0))}  out {millions(tokens.get('output', 0))}")
            for model, cost in part["cost_by_model"].items():
                lines.append(f"      {model:<22} ${cost:>8,.0f}")
            if part["unpriced_requests"]:
                lines.append(f"      unpriced requests: {part['unpriced_requests']} (model missing from prices.json)")
        lines.append("  start-up context, median first prompt:")
        for kind in ("main", "subagents"):
            for label, stats in window[kind]["startup_median_tokens"].items():
                lines.append(f"      {label:<22} {stats['median'] / 1000:>6.1f}k  ({stats['count']})")
    return "\n".join(lines)


def entry_texts(entry):
    """The text strings a transcript entry carries, wherever a wake message might be written."""
    texts = []
    message = entry.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        texts.append(content)
    elif isinstance(content, list):
        texts += [block.get("text") for block in content if isinstance(block, dict) and block.get("type") == "text"]
    texts.append(entry.get("content"))
    attachment = entry.get("attachment")
    if isinstance(attachment, dict):
        texts += [attachment.get("content"), attachment.get("prompt"), attachment.get("text")]
    return [text for text in texts if isinstance(text, str)]


def wake_marks(entry):
    """Which wake causes one non-request entry shows."""
    kind = (entry.get("origin") or {}).get("kind") if isinstance(entry.get("origin"), dict) else None
    attachment = entry.get("attachment")
    attachment_type = attachment.get("type") if isinstance(attachment, dict) else None
    marks = set()
    beat = any(BEAT_MARKER in text for text in entry_texts(entry))  # anywhere: the hook's stderr may arrive wrapped
    if kind == "human" or (attachment_type == "queued_command" and not beat):
        marks.add("typed")
    elif beat:
        marks.add("heartbeat")
    if kind in ("task-notification", "peer") and not beat:  # the beat's own wake is filed as a task-notification
        marks.add("background task")
    if (isinstance(attachment_type, str) and attachment_type.startswith("hook_")) or (
            entry.get("type") == "system" and entry.get("subtype") == "stop_hook_summary"):
        marks.add("hook")
    return marks


def wake_cause(marks):
    return next((cause for cause in CAUSES if cause in marks), "other")


def gap_bucket(gap_minutes):
    if gap_minutes is None:
        return "first"
    return next(name for name, limit in GAPS if limit is None or gap_minutes < limit)


def scan_cold(config_dir, start, end, price, prices):
    """Count main-chain requests in [start, end) that rebuilt the prompt cache, by idle gap and wake cause."""
    names = ["first"] + [name for name, _ in GAPS]
    cold = {"from": start.strftime("%Y-%m-%d %H:%M"), "to": end.strftime("%Y-%m-%d %H:%M"),
            "buckets": {name: {"count": 0, "cost_usd": 0.0, "warm_cost_usd": 0.0} for name in names},
            "causes_55m_8h": {cause: {"count": 0, "cost_usd": 0.0} for cause in CAUSES},
            "beats": {"count": 0, "cost_usd": 0.0}}
    pattern = os.path.join(glob.escape(config_dir), "projects", "**", "*.jsonl")
    for path in glob.iglob(pattern, recursive=True):
        try:
            if os.sep + "subagents" + os.sep in path or datetime.fromtimestamp(os.path.getmtime(path), timezone.utc) < start:
                continue
            handle = open(path, errors="replace")
        except OSError:
            continue
        seen, previous, marks = set(), None, set()
        with handle:
            for line in handle:
                if not any(hint in line for hint in COLD_HINTS):
                    continue
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict) or entry.get("isSidechain"):
                    continue
                message = entry.get("message")
                usage = message.get("usage") if isinstance(message, dict) else None
                if entry.get("type") != "assistant" or not usage:
                    marks |= wake_marks(entry)
                    continue
                request_marks, marks = marks, set()
                if message.get("id") in seen or message.get("model") == "<synthetic>":
                    continue
                seen.add(message.get("id"))
                try:
                    when = datetime.fromisoformat(entry.get("timestamp", "").replace("Z", "+00:00"))
                except ValueError:
                    continue
                gap = None if previous is None else (when - previous).total_seconds() / 60
                previous = when
                if not start <= when < end:
                    continue
                model = message.get("model") or "?"
                cost = price(model, usage, prices) or 0.0
                cause = wake_cause(request_marks)
                if cause == "heartbeat":
                    cold["beats"]["count"] += 1
                    cold["beats"]["cost_usd"] += cost
                write = usage.get("cache_creation_input_tokens", 0) or 0
                read = usage.get("cache_read_input_tokens", 0) or 0
                if not (write > COLD_WRITE and write > read):
                    continue
                warm = {**usage, "cache_creation_input_tokens": 0, "cache_read_input_tokens": read + write, "cache_creation": {}}
                bucket = cold["buckets"][gap_bucket(gap)]
                bucket["count"] += 1
                bucket["cost_usd"] += cost
                bucket["warm_cost_usd"] += price(model, warm, prices) or 0.0
                if gap is not None and 55 <= gap < 480:
                    cold["causes_55m_8h"][cause]["count"] += 1
                    cold["causes_55m_8h"][cause]["cost_usd"] += cost
    for part in (*cold["buckets"].values(), *cold["causes_55m_8h"].values(), cold["beats"]):
        for key in ("cost_usd", "warm_cost_usd"):
            if key in part:
                part[key] = round(part[key], 2)
    return cold


def render_cold(cold):
    lines = [f"== cold returns of the main chat (cache write > 20k and > read), {cold['from']} to {cold['to']}",
             "  idle gap     count     cost   if warm"]
    for name, bucket in cold["buckets"].items():
        lines.append(f"  {name:<9} {bucket['count']:>7,}  ${bucket['cost_usd']:>7,.2f}  warm ${bucket['warm_cost_usd']:,.2f}")
    lines.append("  wake cause, gaps of 55m-8h:")
    for cause, part in cold["causes_55m_8h"].items():
        lines.append(f"      {cause:<16} {part['count']:>5,}  ${part['cost_usd']:>7,.2f}")
    lines.append(f"  heartbeat beats: {cold['beats']['count']:,}  ${cold['beats']['cost_usd']:,.2f}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--days", type=int, default=7, help="window length in days (default 7)")
    parser.add_argument("--compare", type=int, help="also report the window that started this many days ago")
    parser.add_argument("--cold", action="store_true", help="count cold returns of the main chat instead of the usage report")
    parser.add_argument("--json", action="store_true", help="print JSON instead of a table")
    parser.add_argument("--config-dir", default=os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude"))
    args = parser.parse_args(argv)
    chief = load_chief_run()
    prices = chief.load_prices()
    now = datetime.now(timezone.utc)
    if args.cold:
        cold = scan_cold(args.config_dir, now - timedelta(days=args.days), now, chief.price_claude, prices)
        print(json.dumps(cold, indent=1) if args.json else render_cold(cold))
        return 0
    windows = {"current": (now - timedelta(days=args.days), now)}
    if args.compare:
        start = now - timedelta(days=args.compare)
        windows["earlier"] = (start, start + timedelta(days=args.days))
    buckets = scan(args.config_dir, windows, chief.price_claude, prices)
    report = {"windows": {}}
    for name, (start, end) in windows.items():
        report["windows"][name] = {"from": start.strftime("%Y-%m-%d %H:%M"), "to": end.strftime("%Y-%m-%d %H:%M"),
                                   **{kind: summarize(bucket) for kind, bucket in buckets[name].items()}}
    print(json.dumps(report, indent=1) if args.json else render(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
