#!/usr/bin/env python3
"""maestro's cache heartbeat: keeps the main chat's 1-hour prompt cache warm while it sits idle.

This file holds the pure core, the transcript reading and the decision rules. Given the session
transcript, the current time and maestro's heartbeat numbers, decide() says whether to beat now,
keep waiting, or stop for good; audit() checks afterwards that a beat found the cache warm.
The plugin's Stop and SessionEnd hooks run this script; stdout is unused (an asyncRewake hook
talks to Claude Code through its exit code and stderr only).

Times are epoch seconds; a "unit" is one heartbeat minute (60 s live, shortened in tests with
MAESTRO_HEARTBEAT_UNIT_SECONDS). Stdlib only.
"""
import importlib.util
import json
import math
import os
from datetime import datetime
from pathlib import Path

TTL_UNITS = 60
STAND_DOWN_UNITS = 55
SHELLS = {"sh", "bash", "zsh", "dash", "env"}
BEAT_LINE = "maestro heartbeat: keeping the prompt cache warm. Reply with exactly . and nothing else; no tools."
OFF_LINE = ("maestro heartbeat: off for this session, the cache had expired before the beat (wrote {write}k, read {read}k). "
            "Reply with exactly this line and nothing else: maestro heartbeat is off for this session because the cache had expired.")


def unit_seconds():
    """Seconds in one heartbeat minute; the env var shortens it for tests."""
    try:
        value = float(os.environ.get("MAESTRO_HEARTBEAT_UNIT_SECONDS", ""))
    except ValueError:
        return 60.0
    return value if math.isfinite(value) and value > 0 else 60.0


def parse_time(text):
    """An ISO timestamp as Claude Code writes it (...Z) to epoch seconds, or None."""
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


def _request_at(entries, last):
    """The request whose last written line is entries[last], with its start time."""
    entry = entries[last]
    message = entry["message"]
    first = last
    if message.get("id") is not None:
        for index, other in enumerate(entries[:last]):
            if is_request(other) and other["message"].get("id") == message["id"]:
                first = index
                break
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
    found = [_request_at(entries, last_of[key]) for key in order]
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
    a tool is mid-run, and only then the idle time itself."""
    if not numbers.get("heartbeat") or state.get("off"):
        return "off"
    if state.get("since") and now - state["since"] >= numbers["heartbeat_max_hours"] * 60 * unit:
        return "deadline"
    request = newest_request(entries)
    if (request is None or context_tokens(request["usage"]) <= numbers["heartbeat_min_context_tokens"]
            or not uses_1h_cache(entries)):
        return "unarmed"
    idle = (now - request["ts"]) / unit
    if idle >= STAND_DOWN_UNITS:
        return "stand_down"
    if tool_running(entries):
        return "busy"
    if idle >= numbers["heartbeat_idle_minutes"]:
        return "fire"
    return "wait"


def load_numbers():
    """The heartbeat numbers from maestro's settings (defaults in chief-run.py, one source), clamped
    to what works: an idle time under 5 would beat back to back, 55 or more never beats."""
    path = Path(__file__).resolve().parent.parent / "skills" / "chief" / "scripts" / "chief-run.py"
    spec = importlib.util.spec_from_file_location("chief_run", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    numbers = module.settings()
    numbers["heartbeat_idle_minutes"] = min(54, max(5, numbers["heartbeat_idle_minutes"]))
    numbers["heartbeat_max_hours"] = min(24, max(0.5, numbers["heartbeat_max_hours"]))
    numbers["heartbeat_min_context_tokens"] = max(0, numbers["heartbeat_min_context_tokens"])
    return numbers
