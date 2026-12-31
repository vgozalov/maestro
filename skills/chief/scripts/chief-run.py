#!/usr/bin/env python3
"""One chief run: its task, its phases, and every agent that worked on it, Claude and Codex.

  chief-run.py start [--title T] [--file F | --issue REF]   task text on stdin otherwise
  chief-run.py phase <run> <phase> [--plan P] [--workspace W]
  chief-run.py summary <run>                                 cost table for the report
  chief-run.py register                                      list this checkout's existing runs
  chief-run.py archive <run>... [--done] [--restore]         hide runs from the dashboard, or bring them back
  chief-run.py board [--days 14]                             the dashboard's data, as JSON
  chief-run.py dashboard                                     start the shared dashboard or join it
  chief-run.py serve [--port 8765] [--days 14]               the dashboard in the foreground

Runs live in <repo>/.chief/runs/<id>/, which git ignores. Every run also leaves a pointer in
~/.chief/runs/ (CHIEF_HOME overrides ~/.chief), so one dashboard shows the runs of every repo
and worktree on this machine; `serve` started a second time finds the first server and exits.
`start` and `phase` start that
dashboard in the background when none answers, and replace one older than this script.
This script is the only writer of run.json. Agents are never registered by hand: Claude subagents are found in Claude Code's
transcripts and Codex jobs in the records run-codex-job.py writes, both by the brief's first
line, `Run: <run dir>   Task: <id>   Role: <role>`. Costs are API-equivalent estimates from
model-routing's prices.json, kept per provider.
"""
import argparse
import collections
import errno
import functools
import hashlib
import glob
import http.server
import importlib.util
import json
import os
import re
import secrets
import shlex
import signal
import socketserver
import subprocess
import sys
import socket
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SKILLS_ROOT = SKILL_DIR.parent
PRICES_PATH = SKILLS_ROOT / "model-routing" / "prices.json"
GIT_CHECK_PATH = SKILLS_ROOT / "model-routing" / "scripts" / "git-check.py"
STORE_MODULE = SKILL_DIR / "scripts" / "dashboard_store.py"
USAGE_SCRIPT = SKILLS_ROOT / "model-routing" / "scripts" / "check-account-usage.py"
USAGE_CACHE = os.path.join(tempfile.gettempdir(), "model-routing-usage.json")
DASHBOARD = SKILL_DIR / "dashboard.html"
ROBOTS = SKILL_DIR / "robots.svg"  # drawn by assets/generate.py, the same robots as the README banner
FONTS = {name: SKILL_DIR / "fonts" / name for name in ("instrument-serif.woff2", "instrument-sans.woff2", "ibm-plex-mono.woff2")}

PHASES = ["intake", "research", "plan", "plan-review", "approval", "implement", "review", "report", "paused", "done"]
RUN_TAG = re.compile(r"Run:[ \t]*(.+?)(?=[ \t]+(?:Task|Role):|[ \t\r]*$)(?:[ \t]+Task:[ \t]*(\S+))?(?:[ \t]+Role:[ \t]*(\S+))?", re.MULTILINE)
STALE_SECONDS = 15 * 60
QUIET_SECONDS = 2 * 3600  # an unfinished run with no agent working and no phase change for this long has gone quiet
BUCKET_SECONDS = 600  # spend is kept in 10-minute buckets for the sparkline and the burn rate
VERDICT = re.compile(r"^\W*(?:status\W*)?(DONE_WITH_CONCERNS|DONE|BLOCKED|FAILED|NEEDS_CONTEXT|APPROVED|CHANGES(?:_REQUESTED)?)\b", re.I)
DEFAULT_DAYS = 14
DASHBOARD_APP = "chief-dashboard"
DASHBOARD_VERSION = 12  # a running dashboard older than this is replaced by the next run
DEFAULT_PORT = int(os.environ.get("CHIEF_DASHBOARD_PORT") or 8765)
COLLECT_SECONDS = 3  # the collector rebuilds the board this often; a request serves its last build
INDEX_AGENT_KEYS = ("id", "kind", "role", "provider", "model", "status", "superseded", "cost_usd")  # what the board's index keeps per agent; /run.json has the rest
REQUEST_TIMEOUT_SECONDS = 10  # a connection that sends or reads nothing for this long is dropped
MAX_CONNECTIONS = 32  # connections served at once; more are closed at once
STALE_IDLE_SECONDS = 600  # a dashboard whose own code changed exits after this long with no page open
PANEL_APP = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
LOCAL_URL = re.compile(r"https?://(?:127\.0\.0\.1|localhost)(?::\d{1,5})?(?:/[^\s\"'<>]*)?")
PRUNE_SECONDS = 3600  # how often the store forgets transcripts no live run can need
PRUNE_MARGIN_SECONDS = 86400  # kept before the oldest live run's start
ARCHIVED_INTEREST_SECONDS = 120  # the archived view is rebuilt while a page asked for it this recently
SAVE_BOARD_SECONDS = 60  # the last board is saved this often, so a restarted server shows it at once
BOARD_WAIT_SECONDS = 15  # a request that finds no board yet waits this long for the first build
HEALTH_RETRY_SECONDS = 10  # a busy dashboard gets this long to answer /health before it is left alone, never killed
PROVIDERS = ("claude", "chatgpt")


# ---- small helpers -----------------------------------------------------------------------


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_time(value):
    if not value or not isinstance(value, str):  # a hand-edited or damaged record can hold anything
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def runs_root(repo):
    return os.path.join(repo, ".chief", "runs")


def chief_home():
    return os.environ.get("CHIEF_HOME") or os.path.join(os.path.expanduser("~"), ".chief")


def registry_dir():
    """Pointers to every run on this machine, whichever repo or worktree holds it."""
    return os.path.join(chief_home(), "runs")


def repo_hash(repo):
    return hashlib.sha1(os.path.realpath(repo).encode("utf-8")).hexdigest()[:8]


def run_key(repo, run_id):
    """Unique across repos: two checkouts can start runs with the same id in the same minute."""
    return f"{run_id}@{repo_hash(repo)}"


def register_run(run_dir, repo):
    """Leave a pointer to the run where the shared dashboard finds it. Idempotent."""
    run_dir, repo = os.path.realpath(run_dir), os.path.realpath(repo)
    run_id = os.path.basename(run_dir)
    os.makedirs(registry_dir(), exist_ok=True)
    path = pointer_path(repo, run_id)
    current = read_json(path) or {}
    wanted = {**current, "id": run_id, "dir": run_dir, "repo": repo}  # keeps archive state
    if current != wanted:
        write_json(path, wanted)
    return path


def pointer_path(repo, run_id):
    return os.path.join(registry_dir(), f"{repo_hash(repo)}--{run_id}.json")


def set_archived(run, archived, totals=None):
    """Archive a run (hide it from the dashboard, keeping its totals for the all-runs spend) or restore it."""
    path = register_run(run["dir"], run["repo"])
    pointer = read_json(path) or {}
    if archived:
        pointer.update(archived=now_iso(), totals=totals)
    else:
        pointer.pop("archived", None)
        pointer.pop("totals", None)
    write_json(path, pointer)
    return pointer


def register_checkout(repo):
    """Register every run already in this checkout, for runs started before the registry."""
    count = 0
    for run_dir in glob.glob(os.path.join(runs_root(repo), "*")):
        if os.path.isfile(os.path.join(run_dir, "run.json")):
            register_run(run_dir, repo)
            count += 1
    return count


def write_json(path, data):
    temporary = f"{path}.{os.getpid()}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=1)
    os.replace(temporary, path)


def read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return default


def slugify(text, limit=40):
    words = re.findall(r"[a-z0-9]+", text.lower())[:6]
    return "-".join(words)[:limit].strip("-") or "task"


def git_toplevel(cwd="."):
    completed = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True)
    return completed.stdout.strip() if completed.returncode == 0 else None


# ---- starting a run and moving its phase ---------------------------------------------------


def start_run(repo, text, title=None, source="chat", now=None, session_id=None):
    if not text or not text.strip():
        raise ValueError("the task is empty: pass the request on stdin, with --file or with --issue")
    title = (title or text.strip().splitlines()[0]).strip()[:120]
    root = runs_root(repo)
    os.makedirs(root, exist_ok=True)
    ignore = os.path.join(repo, ".chief", ".gitignore")
    if not os.path.exists(ignore):
        with open(ignore, "w", encoding="utf-8") as handle:
            handle.write("*\n")
    stamp = time.strftime("%Y%m%d-%H%M", time.localtime(now))
    base = f"{stamp}-{slugify(title)}"
    run_id, counter = base, 2
    while True:
        try:
            os.makedirs(os.path.join(root, run_id))
            break
        except FileExistsError:
            run_id, counter = f"{base}-{counter}", counter + 1
    run_dir = os.path.join(root, run_id)
    with open(os.path.join(run_dir, "task.md"), "w", encoding="utf-8") as handle:
        handle.write(f"# {title}\n\nSource: {source}\n\n{text.strip()}\n")
    started = now_iso()
    state = {
        "id": run_id, "title": title, "source": source, "repo": repo, "started": started, "ended": None,
        "phase": "intake", "plan": None, "workspace": None, "session_id": None, "sessions": [],
        "phases": [{"phase": "intake", "at": started, "usage": usage_snapshot()}],
    }
    note_session(state, plain_session_id(session_id or os.environ.get("CLAUDE_CODE_SESSION_ID")))
    write_json(os.path.join(run_dir, "run.json"), state)
    try:
        register_run(run_dir, repo)
    except OSError as error:  # the run still works; only the shared dashboard misses it
        print(f"chief-run: could not register the run in {registry_dir()}: {error}", file=sys.stderr)
    return run_dir


def issue_command(ref, remote_url=None):
    gitlab = "gitlab" in ref or (not ref.startswith("http") and "gitlab" in (remote_url or ""))
    if gitlab:
        return ["glab", "issue", "view", ref, "--output", "json"]
    return ["gh", "issue", "view", ref, "--json", "title,body,url"]


def import_issue(repo, ref):
    remote = subprocess.run(["git", "remote", "get-url", "origin"], cwd=repo, capture_output=True, text=True).stdout
    command = issue_command(ref, remote)
    completed = subprocess.run(command, cwd=repo, capture_output=True, text=True)
    if completed.returncode != 0:
        raise RuntimeError(f"{' '.join(command[:3])} failed: {completed.stderr.strip()}")
    issue = json.loads(completed.stdout)
    body = issue.get("body") or issue.get("description") or ""
    url = issue.get("url") or issue.get("web_url") or ref
    return issue.get("title") or f"Issue {ref}", body or "(the issue has no description)", f"issue {url}"


def resolve_run(repo, run):
    """A run's folder from its id or its path, or None."""
    candidate = run if os.path.isabs(run) or os.sep in run else os.path.join(runs_root(repo), run)
    return candidate if os.path.isfile(os.path.join(candidate, "run.json")) else None


def load_run(run_dir):
    state = read_json(os.path.join(run_dir, "run.json"))
    if state is None:
        raise ValueError(f"no run.json in {run_dir}")
    return state


def set_phase(run_dir, phase, plan=None, workspace=None, config_dir=None, prices=None, session_id=None):
    if phase not in PHASES:
        raise ValueError(f"unknown phase {phase!r}; one of: {', '.join(PHASES)}")
    state = load_run(run_dir)
    at = now_iso()
    resumed = state.get("phase") in ("done", "paused")  # a run that goes back to work, as opposed to one that goes on working
    state["phase"] = phase
    # the session running this phase drives the run now: a run from before the id was recorded, or one resumed in a new session, learns it here
    resumed |= note_session(state, plain_session_id(session_id or os.environ.get("CLAUDE_CODE_SESSION_ID")))
    state["phases"].append({"phase": phase, "at": at, "usage": usage_snapshot()})
    if plan:
        state["plan"] = plan
    if workspace:
        state["workspace"] = workspace
    state["ended"] = at if phase == "done" else None
    write_json(os.path.join(run_dir, "run.json"), state)
    run = read_run(run_dir, None)
    if run and (read_json(pointer_path(run["repo"], run["id"])) or {}).get("archived"):
        if phase in ("done", "paused"):
            set_archived(run, True, build_cards([run], config_dir, prices)[0]["totals"])  # the totals taken at archive time are stale
        elif resumed:  # a run the user archived while it worked stays archived through its ordinary phase changes
            set_archived(run, False)  # a resumed run returns to the board, without its stale totals
    return state


# ---- account usage (read from model-routing's cache; never spends a model turn) ----------


def read_usage_cache(max_age=None):
    try:
        age = time.time() - os.path.getmtime(USAGE_CACHE)
    except OSError:
        return None
    if max_age is not None and age > max_age:
        return None
    readings = read_json(USAGE_CACHE)
    if not isinstance(readings, dict):
        return None
    as_of = datetime.fromtimestamp(os.path.getmtime(USAGE_CACHE), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"as_of": as_of, **{name: readings.get(name) for name in PROVIDERS}}


def usage_snapshot():
    cache = read_usage_cache(max_age=900)
    if not cache:
        return None
    return {name: {key: (cache.get(name) or {}).get(key) for key in ("5h", "week")} for name in PROVIDERS}


# ---- prices -----------------------------------------------------------------------------


def load_prices(path=PRICES_PATH):
    return read_json(path, {}) or {}


def price_claude(model, usage, prices):
    """API-equivalent USD for one Claude message, or None when the model has no price."""
    rates = (prices.get("claude") or {}).get(model)
    if not rates:
        return None
    split = usage.get("cache_creation") or {}
    write_1h = split.get("ephemeral_1h_input_tokens", 0) or 0
    write_5m = (usage.get("cache_creation_input_tokens", 0) or 0) - write_1h
    read = usage.get("cache_read_input_tokens", 0) or 0
    fresh = usage.get("input_tokens", 0) or 0
    long_rates = rates.get("long_context")
    if long_rates and fresh + read + write_5m + write_1h > long_rates.get("above_input_tokens", float("inf")):
        rates = {**rates, **long_rates}
    return (fresh * rates["input"] + (usage.get("output_tokens", 0) or 0) * rates["output"]
            + write_5m * rates["cache_write_5m"] + write_1h * rates["cache_write_1h"]
            + read * rates["cache_read"]) / 1e6


def price_codex(model, usage, prices):
    """API-equivalent USD for one Codex job. Cached input is part of input; reasoning is part of output."""
    rates = (prices.get("chatgpt") or {}).get(model)
    if not rates or not usage:
        return None
    cached = usage.get("cached", 0) or 0
    uncached = max((usage.get("input", 0) or 0) - cached, 0)
    return (uncached * rates["input"] + cached * rates.get("cached_input", rates["input"])
            + (usage.get("output", 0) or 0) * rates["output"]) / 1e6


# ---- errors that must not take the board down -----------------------------------------------

_REPORTED = set()  # (where, exception type, message) already written to the log; one line each, not one per request


def report_error(where, error):
    """Log an error the board survived, once per place and exception."""
    mark = (where, type(error).__name__, str(error)[:200])
    if mark in _REPORTED:
        return
    _REPORTED.add(mark)
    print(f"chief-run: skipped {where}: {type(error).__name__}: {error}", file=sys.stderr, flush=True)


def error_text(error):
    return f"{type(error).__name__}: {str(error)[:300]}"


def unreadable_row(agent_id, provider, role, error, task="-", description=""):
    """A row for a record that could not be read: visible, counted, and never mistaken for running work."""
    tokens = {key: 0 for key in (("input", "cached", "output", "reasoning") if provider == "chatgpt"
                                 else ("input", "output", "cache_write_5m", "cache_write_1h", "cache_read"))}
    return {"id": agent_id, "provider": provider, "model": None, "task": task, "role": role,
            "description": description, "status": "unreadable", "error": error_text(error), "started": None,
            "ended": None, "tokens": tokens, "cost_usd": 0.0, "report": "", "verdict": None, "acts": [],
            "active": None, "context": None, "_spend": {}, "_transcript": None, "thread_id": None}


# ---- Claude agents, from Claude Code's transcripts ----------------------------------------

SESSION_ID = re.compile(r"^[A-Za-z0-9-]{1,80}$")
HANDBACK_TOOL = "SubagentHandback"  # how a subagent hands its report to its caller, ending its run
SESSION_MARKERS = ("chief-run.py start", "chief-run.py phase")  # a main session is the chief's when it ran either; a resumed one only runs phase


def plain_session_id(value):
    """The id when it is a plain session id, else None."""
    return value if isinstance(value, str) and SESSION_ID.fullmatch(value) else None


def run_sessions(run):
    """The chief sessions that drove a run, oldest first and the current one last. A run.json from before the
    list holds only `session_id`; a tampered or foreign entry is dropped."""
    listed = run.get("sessions")
    ids = list(dict.fromkeys(sid for sid in (listed if isinstance(listed, list) else []) if plain_session_id(sid)))
    current = plain_session_id(run.get("session_id"))
    return [sid for sid in ids if sid != current] + [current] if current else ids


def note_session(state, session_id):
    """Make `session_id` the run's current chief session, keeping the ones before it. No id changes nothing.
    Returns whether another session is current now."""
    if not session_id:
        return False
    changed = state.get("session_id") != session_id
    state["sessions"] = [sid for sid in run_sessions(state) if sid != session_id] + [session_id]
    state["session_id"] = session_id
    return changed


def prompt_text(entry):
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    return " ".join(block.get("text", "") for block in content or [] if isinstance(block, dict))


def short_path(path):
    parts = [part for part in str(path).split("/") if part]
    return "/".join(parts[-2:]) if parts else str(path)


def describe_tool(name, args):
    """One line for a tool call, as the dashboard's activity feed shows it."""
    args = args if isinstance(args, dict) else {}
    if name == "Bash":
        lines = (str(args.get("description") or args.get("command") or "")).strip().splitlines()
        return f"Bash {lines[0][:90]}" if lines else "Bash"
    if name in ("Read", "Edit", "Write", "MultiEdit", "NotebookEdit"):
        return f"{name} {short_path(args.get('file_path') or args.get('notebook_path') or '')}".strip()
    if name == "Grep":
        return f'rg "{str(args.get("pattern") or "")[:60]}"'
    if name == "Glob":
        return f"Glob {args.get('pattern') or ''}".strip()
    if name in ("Agent", "Task"):
        return f"Agent {args.get('description') or ''}".strip()
    if name == "WebFetch":
        return f"WebFetch {urllib.parse.urlparse(str(args.get('url') or '')).netloc}".strip()
    if name == "WebSearch":
        return f"WebSearch {str(args.get('query') or '')[:60]}".strip()
    if name == "TodoWrite":
        return "Update the todo list"
    return name


def verdict_of(report):
    match = VERDICT.match(report or "")
    return match.group(1).upper() if match else None


def cache_ttl(usage, written_ttl):
    """(ttl of the latest cache write, ttl this message implies) for one message's usage, given the ttl of the writes before it.

    A write names its ttl: 1 hour, else 5 minutes. A pure cache read writes nothing, so it does not say which ttl it
    refreshed: it takes the latest write's, else 5 minutes. No cache tokens at all means caching is off: None."""
    split = usage.get("cache_creation") or {}
    if (split.get("ephemeral_1h_input_tokens") or 0) > 0:
        return 3600, 3600
    if (split.get("ephemeral_5m_input_tokens") or 0) > 0 or (usage.get("cache_creation_input_tokens") or 0) > 0:
        return 300, 300
    if (usage.get("cache_read_input_tokens") or 0) > 0:
        return written_ttl, written_ttl or 300
    return written_ttl, None


def record_key(entry):
    """What names a user or assistant record across transcripts: an assistant message's id (a streamed message is
    written more than once), else the record's uuid. A resumed chat can start as a verbatim copy of the old one."""
    message = entry.get("message")
    if entry.get("type") == "assistant" and isinstance(message, dict) and message.get("id"):
        return "message:" + str(message["id"])
    return "uuid:" + str(entry["uuid"]) if entry.get("uuid") else None


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


CONTEXT_PARTS = {  # what Claude Code adds to a conversation as attachments, by the part of the context it fills
    "instructions": "instructions", "nested_memory": "instructions",
    "skill_listing": "skills", "invoked_skills": "skills",
    "deferred_tools_delta": "tool_listings", "deferred_tools_record": "tool_listings",
    "mcp_instructions_delta": "tool_listings", "agent_listing_delta": "tool_listings"}
NOT_CONTEXT = {"prompt_snapshot"}  # attachments the transcript keeps for itself, never sent to the model
CHARS_PER_TOKEN = 4  # the estimate for context parts the API does not measure
CONTEXT_KEYS = ("system", "instructions", "skills", "tool_listings", "hooks", "other", "tool_outputs", "unattributed")


def text_size(value):
    """Characters of text in a JSON value: its strings, not its keys or punctuation."""
    if isinstance(value, str):
        return len(value)
    if isinstance(value, dict):
        return sum(text_size(item) for key, item in value.items() if key not in ("type", "tool_use_id", "id"))
    if isinstance(value, list):
        return sum(text_size(item) for item in value)
    return 0


def context_facts(entry, message):
    """(part, ref, name, chars) for what a transcript entry adds to the context: an attachment, a tool's output, or a
    tool call (chars 0; it names the tool its output belongs to)."""
    kind = entry.get("type")
    if kind == "attachment" and isinstance(entry.get("attachment"), dict):
        attachment = entry["attachment"]
        name = str(attachment.get("type") or "")
        if name in NOT_CONTEXT:
            return []
        part = "hooks" if name.startswith("hook") else CONTEXT_PARTS.get(name, "other")
        return [(part, name, None, text_size({key: value for key, value in attachment.items() if key != "type"}))]
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, list):
        return []
    found = []
    for block in content:
        if not isinstance(block, dict):
            continue
        if kind == "user" and block.get("type") == "tool_result":
            found.append(("tool_output", str(block.get("tool_use_id") or ""), None, text_size(block.get("content"))))
        elif kind == "assistant" and block.get("type") == "tool_use" and block.get("id"):
            found.append(("tool_use", str(block["id"]), str(block.get("name") or "?"), 0))
    return found


def transcript_facts(text, line_no):
    """What one transcript line holds for the board: its record (a user or assistant entry), the reply text, the
    chat title and folder, and whether the chief's script ran in it. A user record also gives its opening: the first one,
    where the run tag is. Lines that are not JSON objects hold nothing but the marker."""
    found = {"ours": any(marker in text for marker in SESSION_MARKERS)}
    try:
        entry = json.loads(text)
    except json.JSONDecodeError:
        found["parsed"] = False
        return found
    found["parsed"] = True
    if not isinstance(entry, dict):
        return found
    kind = entry.get("type")
    if kind == "user":  # the store keeps the first: the brief, which a record such as a queued command may precede
        try:
            found["head_ok"], found["head"] = True, prompt_text(entry)[:600]
        except (AttributeError, TypeError):
            found["head_ok"] = False
    if kind in ("custom-title", "ai-title"):
        value = entry.get("customTitle" if kind == "custom-title" else "aiTitle")
        if isinstance(value, str) and value.strip():
            found["custom_title" if kind == "custom-title" else "ai_title"] = value.strip()
    if isinstance(entry.get("cwd"), str) and entry["cwd"]:
        found["cwd"] = entry["cwd"]
    message = entry.get("message")
    try:
        found["context"] = context_facts(entry, message)
    except (AttributeError, TypeError, RecursionError):
        found["context"] = []
    found["at"] = parse_time(entry.get("timestamp"))
    if kind not in ("user", "assistant"):
        return found
    is_message = isinstance(message, dict)
    usage = message.get("usage") if is_message else None
    has_usage = isinstance(usage, dict) and bool(usage)
    usage = usage if has_usage else {}
    split = usage.get("cache_creation") if isinstance(usage.get("cache_creation"), dict) else {}
    acts = []
    if kind == "assistant" and is_message and isinstance(message.get("content"), list):
        acts = [describe_tool(block.get("name"), block.get("input")) for block in message["content"]
                if isinstance(block, dict) and block.get("type") == "tool_use"]
    if kind == "assistant" and is_message:
        try:
            reply = prompt_text(entry).strip()
        except (AttributeError, TypeError):
            reply = ""
        handback = [block.get("input", {}).get("message") for block in message.get("content") or []
                    if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == HANDBACK_TOOL
                    and isinstance(block.get("input"), dict)]
        reply = next((text.strip() for text in handback if isinstance(text, str) and text.strip()), reply)  # a subagent's report
        if reply:
            found["last_text"] = reply[-6000:]
    stamp, model, msg_id, stop = entry.get("timestamp"), message.get("model") if is_message else None, \
        message.get("id") if is_message else None, message.get("stop_reason") if is_message else None
    found["record"] = {
        "ts": stamp if isinstance(stamp, str) else None, "at": parse_time(stamp), "side": int(bool(entry.get("isSidechain"))),
        "kind": kind, "key": record_key(entry), "msg": int(is_message), "msg_id": str(msg_id) if msg_id else None,
        "model": model if isinstance(model, str) else None, "usage": int(has_usage),
        "input": number(usage.get("input_tokens")), "output": number(usage.get("output_tokens")),
        "cache_read": number(usage.get("cache_read_input_tokens")), "cache_create": number(usage.get("cache_creation_input_tokens")),
        "write_1h": number(split.get("ephemeral_1h_input_tokens")), "write_5m": number(split.get("ephemeral_5m_input_tokens")),
        "stop": stop if isinstance(stop, str) else None, "acts": json.dumps(acts) if acts else None}
    return found


def record_usage(row):
    """The usage fields a stored record kept, in the shape Claude Code writes them."""
    return {"input_tokens": row["input"], "output_tokens": row["output"], "cache_read_input_tokens": row["cache_read"],
            "cache_creation_input_tokens": row["cache_create"],
            "cache_creation": {"ephemeral_1h_input_tokens": row["write_1h"], "ephemeral_5m_input_tokens": row["write_5m"]}}


def summarize_records(rows, prices, start=None, end=None, sidechain=None, seen=None):
    """Usage, cost, recent tool calls, spend per 10 minutes and the last reply over a transcript's records, in order.

    `seen` is shared by the transcripts of one run, oldest first: a record an earlier one already counted is skipped
    as if absent (cost, start, last message), except for the cache, and this transcript's own records are added to it
    afterwards. The reply text is taken from rows that carry one; stored rows do not, and the caller supplies it."""
    messages, last_text, last_kind, last_stop, first_at, last_at = {}, "", None, None, None, None
    acts, stamps, mine = [], {}, set()
    last_cache, written_ttl = None, None  # the newest message's (time, ttl), and the ttl of the latest cache write
    for row in rows:
        at = row["at"]
        if start is not None and (at is None or at < start or (end is not None and at > end)):
            continue
        if sidechain is not None and bool(row["side"]) != sidechain:
            continue
        key = row["key"]
        if key and seen and key in seen:  # a copy of a record an earlier transcript counted
            if row["kind"] == "assistant" and row["usage"] and row["msg_id"]:
                written_ttl, ttl = cache_ttl(record_usage(row), written_ttl)  # the cache is the latest activity, not a cost: a copy still warms it
                last_cache = (at, ttl)
            continue
        if key:
            mine.add(key)  # only after the pass: a message streamed twice in one transcript still counts once, by its last copy
        last_kind, last_stop = row["kind"], row["stop"]
        first_at = first_at or row["ts"]
        last_at = row["ts"] or last_at
        if row["kind"] != "assistant" or not row["msg"]:
            continue
        if row["usage"] and row["msg_id"]:
            usage = record_usage(row)
            messages[row["msg_id"]] = (row["model"], usage)
            stamps[row["msg_id"]] = at
            written_ttl, ttl = cache_ttl(usage, written_ttl)
            last_cache = (at, ttl)
        for text in json.loads(row["acts"]) if row["acts"] else []:
            acts.append([row["ts"], text])
        if isinstance(row, dict) and row.get("text"):
            last_text = row["text"]
    tokens = {"input": 0, "output": 0, "cache_write_5m": 0, "cache_write_1h": 0, "cache_read": 0}
    cost, unpriced, model, spend, sizes = 0.0, False, None, {}, []
    for message_id, (message_model, usage) in messages.items():
        write_1h = usage["cache_creation"]["ephemeral_1h_input_tokens"]
        tokens["input"] += usage["input_tokens"]
        tokens["output"] += usage["output_tokens"]
        tokens["cache_read"] += usage["cache_read_input_tokens"]
        tokens["cache_write_1h"] += write_1h
        tokens["cache_write_5m"] += usage["cache_creation_input_tokens"] - write_1h
        sizes.append(usage["input_tokens"] + usage["cache_read_input_tokens"] + usage["cache_creation_input_tokens"])
        model = message_model or model
        price = price_claude(message_model, usage, prices)
        if price is None:
            unpriced = True
        else:
            cost += price
            if stamps.get(message_id):
                bucket = int(stamps[message_id] // BUCKET_SECONDS)
                spend[bucket] = spend.get(bucket, 0.0) + price
    if seen is not None:
        seen.update(mine)
    done = last_kind == "assistant" and last_stop == "end_turn"
    context = {"first": sizes[0], "last": sizes[-1], "peak": max(sizes)} if sizes else None
    cache = {"last_at": int(last_cache[0]), "ttl_s": last_cache[1]} if last_cache and last_cache[0] is not None else None
    return {"tokens": tokens, "cost_usd": None if unpriced else round(cost, 6), "model": model,
            "report": last_text, "started": first_at, "ended": last_at if done else None, "done": done,
            "acts": [act for act in reversed(acts[-6:])], "spend": spend, "context": context, "cache": cache,
            "last_at": last_at}


def parse_messages(lines, prices, start=None, end=None, sidechain=None, seen=None):
    """summarize_records over transcript lines held in memory."""
    rows = []
    for line in lines:
        found = transcript_facts(line, 1)
        if found.get("record"):
            rows.append({**found["record"], "text": found.get("last_text")})
    return summarize_records(rows, prices, start=start, end=end, sidechain=sidechain, seen=seen)


# ---- the store: what the board read from transcripts, kept between requests and restarts -------

_STORES = {}
_STORE_LOCK = threading.Lock()
_SUMMARIES = {}  # (path, read stamp, meta stamp, prices key) -> a subagent's summary; bounded below
_CHIEF_SUMMARIES = {}  # (run key, window, sessions and read stamps, prices key) -> its chief sessions' summaries


@functools.lru_cache(maxsize=1)
def store_module():
    spec = importlib.util.spec_from_file_location("dashboard_store", STORE_MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def store_path():
    return os.path.join(chief_home(), "dashboard.sqlite3")


def board_store():
    """The store for this machine's chief home. If the file cannot be opened the board still builds, from a store
    in memory that lasts as long as this process."""
    path = store_path()
    with _STORE_LOCK:
        if path not in _STORES:
            try:
                _STORES[path] = store_module().Store(path)
            except Exception as error:
                report_error(f"the store {path}", error)
                _STORES[path] = store_module().Store(":memory:")
        return _STORES[path]


def prices_key(prices):
    return hashlib.sha1(json.dumps(prices, sort_keys=True).encode("utf-8")).hexdigest()


def remember(cache, key, value, limit=20000):
    if len(cache) >= limit:
        cache.clear()
    cache[key] = value
    return value


@functools.lru_cache(maxsize=16384)
def real_path(path):
    return os.path.realpath(path)


def context_parts(rows, first, start=None, end=None, last=None):
    """What filled a Claude agent's context, estimated from transcript text (CHARS_PER_TOKEN), beside the measured
    first call: {"instructions", "skills", "tool_listings", "hooks", "other", "tool_outputs" (tokens), "by_tool"
    {name: tokens}, "system"}. "system" is the first call's measured context less the parts added before it: the
    system prompt, tool definitions and the brief. None without a measured first call. Rows from store.context();
    start and end keep a chief session's rows inside the run's time."""
    if not first:
        return None
    parts = {"instructions": 0, "skills": 0, "tool_listings": 0, "hooks": 0, "other": 0, "tool_outputs": 0}
    names, outputs, before = {}, [], 0
    first_call = None  # the line of the first tool call or output: whatever came before it was in the first call
    for row in rows:
        if start is not None and (row["at"] is None or row["at"] < start or (end is not None and row["at"] > end)):
            continue
        if row["part"] == "tool_use":
            names[row["ref"]] = row["name"]
            first_call = row["line"] if first_call is None else first_call
        elif row["part"] == "tool_output":
            outputs.append((row["ref"], row["chars"]))
        else:
            parts[row["part"] if row["part"] in parts else "other"] += row["chars"]
            if first_call is None:
                before += row["chars"]
    by_tool = {}
    for ref, chars in outputs:
        name = names.get(ref, "other")
        by_tool[name] = by_tool.get(name, 0) + chars
    tokens = {key: round(value / CHARS_PER_TOKEN) for key, value in parts.items()}
    tokens["tool_outputs"] = round(sum(by_tool.values()) / CHARS_PER_TOKEN)
    tokens["by_tool"] = dict(sorted(((name, round(chars / CHARS_PER_TOKEN)) for name, chars in by_tool.items()),
                                    key=lambda item: -item[1]))
    tokens["system"] = max(0, first - round(before / CHARS_PER_TOKEN))
    named = sum(tokens[key] for key in CONTEXT_KEYS if key != "unattributed")
    tokens["unattributed"] = max(0, (last or 0) - named)  # the last call less the parts above: the brief, replies, and estimate error
    return tokens


def read_stamp(file):
    """What a stored file's facts were read from: its bytes and lines read, their checksum and whether its rows were
    kept. A cache keyed by this stays right when another process rebuilds the store, which restarts every version."""
    return (file["offset"], file["lines"], file["checksum"], file["kept"])


def meta_stamp(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


def subagent_summary(store, path, prices, price_key):
    """(summary, mtime) of a subagent transcript whose brief carries a run tag, or (None, mtime). A subagent is done
    when its last reply ended its turn, or when Claude Code marked it finished in its .meta.json (one that hands its
    report back through a tool call ends on that call's result)."""
    file = store.sync(path, transcript_facts)
    meta_path = path[: -len(".jsonl")] + ".meta.json"
    key = (path, read_stamp(file), meta_stamp(meta_path), price_key)
    if key not in _SUMMARIES:
        tag = RUN_TAG.search(file["head"] or "") if file["head_ok"] else None
        summary = None
        if tag:
            summary = summarize_records(store.records(path, from_line=1), prices)
            summary["report"] = (file["last_text"] or "")[-6000:]
            measured = summary["context"] or {}
            summary["context_parts"] = context_parts(store.context(path), measured.get("first"), last=measured.get("last"))
            meta = read_json(meta_path, {}) or {}
            meta = meta if isinstance(meta, dict) else {}
            if meta.get("finished") is True and not summary["done"]:
                summary.update(done=True, ended=summary["last_at"])
            summary.update(tag_run=tag.group(1), task=tag.group(2) or "-", role=tag.group(3) or meta.get("agentType") or "agent",
                           description=meta.get("description") or "")
        remember(_SUMMARIES, key, summary)
    return _SUMMARIES[key], file["mtime_ns"] / 1e9


def claude_agents(config_dir, runs, prices):
    """{run id: [agent]} for every tagged subagent transcript, plus each run's chief session."""
    found = {run["id"]: [] for run in runs}
    if not runs:
        return found
    since = min(parse_time(run["started"]) or 0 for run in runs) - 300
    store, price_key = board_store(), prices_key(prices)
    by_dir, by_id = {}, {}
    for run in runs:  # the first run listed wins a tie, as the old scan in list order did
        by_dir.setdefault(real_path(run["dir"]), run)
        by_id.setdefault(run["id"], run)
    for path in glob.glob(os.path.join(config_dir, "projects", "*", "*", "subagents", "agent-*.jsonl")):
        try:
            if os.path.getmtime(path) < since:
                continue
            parsed, mtime = subagent_summary(store, path, prices, price_key)
        except OSError:
            continue
        except Exception as error:  # a transcript we cannot parse is skipped; it names no run we could show it under
            report_error(path, error)
            continue
        if not parsed:
            continue
        tag_run = parsed["tag_run"]
        match = by_dir.get(real_path(tag_run)) if os.path.isabs(tag_run) else by_id.get(tag_run)
        run = match
        if run:
            active = parse_time(parsed["last_at"]) or mtime  # the last message, not the file's mtime: trailing records bump that
            status = "done" if parsed["done"] else ("stopped" if time.time() - active > STALE_SECONDS else "running")
            verdict = verdict_of(parsed["report"]) if parsed["done"] else None
            if verdict in ("BLOCKED", "NEEDS_CONTEXT"):
                status = "blocked"
            elif verdict == "FAILED":
                status = "failed"
            found[run["id"]].append({
                "id": "claude-" + os.path.basename(path)[len("agent-"): -len(".jsonl")], "provider": "claude",
                "model": parsed["model"], "task": parsed["task"], "role": parsed["role"],
                "description": parsed["description"], "status": status, "started": parsed["started"],
                "ended": parsed["ended"], "tokens": parsed["tokens"], "cost_usd": parsed["cost_usd"],
                "report": parsed["report"], "verdict": verdict, "acts": parsed["acts"], "active": active,
                "context": parsed["context"], "context_parts": parsed["context_parts"], "_spend": parsed["spend"],
                "session_id": os.path.basename(os.path.dirname(os.path.dirname(path))),
                "agent_id": os.path.basename(path)[len("agent-"): -len(".jsonl")], "_transcript": path})
    candidates = functools.lru_cache(maxsize=1)(lambda: main_sessions(config_dir, since, store))
    for run in runs:
        try:
            found[run["id"]].extend(chief_sessions(config_dir, run, prices, since, candidates))
        except Exception as error:
            report_error(f"chief session of run {run['id']}", error)
            found[run["id"]].append(unreadable_row("chief", "claude", "chief", error, description="the chief session"))
    return found


def main_sessions(config_dir, since, store):
    """Main session transcripts written since `since`, in glob order, each brought up to date in the store."""
    paths = []
    for path in glob.glob(os.path.join(config_dir, "projects", "*", "*.jsonl")):
        try:
            if os.path.getmtime(path) < since:
                continue
            store.sync(path, transcript_facts, main=True)
        except OSError:
            continue
        except Exception as error:
            report_error(path, error)
            continue
        paths.append(path)
    return paths


def session_transcript(config_dir, session_id):
    """The main-session transcript for a session id, or None; an id that is not plain is never globbed."""
    if not plain_session_id(session_id):
        return None
    matches = sorted(glob.glob(os.path.join(glob.escape(config_dir), "projects", "*", session_id + ".jsonl")))
    return matches[0] if matches else None


def jsonl_records(text, *markers):
    """The JSON records of the lines containing any marker; lines that do not parse are skipped."""
    for line in text.splitlines():
        if any(marker in line for marker in markers):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(record, dict):
                yield record


def chat_title(text):
    """The chat's title: the last non-empty custom title, else the last AI-written one."""
    custom = ai = None
    for record in jsonl_records(text, "custom-title", "ai-title"):
        kind = record.get("type")
        if kind not in ("custom-title", "ai-title"):
            continue
        value = record.get("customTitle" if kind == "custom-title" else "aiTitle")
        if isinstance(value, str) and value.strip():
            if kind == "custom-title":
                custom = value.strip()
            else:
                ai = value.strip()
    return custom or ai


def session_cwd(text):
    """The folder the session ran in: the cwd of its first record that has one."""
    for record in jsonl_records(text, '"cwd"'):
        if isinstance(record.get("cwd"), str) and record["cwd"]:
            return record["cwd"]
    return None


def read_chief_session(run, path, file, sure, parsed, first):
    """One chief session's row from its summary: its own tokens inside the run's time, without the records an earlier
    session counted; None when its transcript cannot be stamped. It starts at its own first message; a session with
    none yet (a resumed chat that is only a copy so far) starts when its file was last written, and the run's first
    session, with no message in the run's time, at the run's start."""
    active = parse_time(parsed["last_at"]) or file["mtime_ns"] / 1e9
    started = parsed["started"] or (run["started"] if first else datetime.fromtimestamp(active, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    status = "done" if run.get("ended") else ("running" if time.time() - active < STALE_SECONDS else "stopped")
    return {"id": "chief", "provider": "claude", "model": parsed["model"], "task": "-", "role": "chief",
            "description": "the chief session", "status": status,
            "started": started, "ended": run.get("ended"), "tokens": dict(parsed["tokens"]),
            "cost_usd": parsed["cost_usd"], "report": "", "verdict": None, "acts": parsed["acts"][:3],
            "active": active, "context": parsed["context"], "context_parts": parsed.get("context_parts"), "_spend": dict(parsed["spend"]),
            "cache": None if run.get("ended") else parsed["cache"],
            "session_id": os.path.basename(path)[: -len(".jsonl")], "chat_title": file["custom_title"] or file["ai_title"],
            "cwd": file["cwd"], "_transcript": path if sure else None}


def chief_sessions(config_dir, run, prices, since, candidates=None):
    """The chief rows of a run, oldest session first: one per recorded session whose transcript is found. The
    newest recorded session's row is "chief"; any other is "chief-<session id>", so with the newest transcript
    missing there is no "chief" row. When no recorded session has a transcript, the first main session that names
    the run stands in, and is the "chief" only for a run that records no session at all. `candidates()` lists the
    main sessions to search for that, once per board."""
    store = board_store()
    found = []
    for session_id in run_sessions(run):
        path = session_transcript(config_dir, session_id)
        try:
            file = store.sync(path, transcript_facts, main=True) if path else None
        except OSError:
            file = None
        if file and file["ours"] and store.names_run(path, run["id"]):
            found.append((path, file, True))
    if not found:
        paths = candidates() if candidates else main_sessions(config_dir, since, store)  # synced before asking who names the run
        naming = store.files_naming(run["id"])
        for path in paths:
            if path in naming:
                file = store.file(path)
                if file and file["ours"]:
                    found.append((path, file, store.names_dir(path, run["dir"])))  # an id alone is a loose match
                    break
    start, end = parse_time(run["started"]) - 120, parse_time(run.get("ended"))
    key = (run.get("key"), start, end, tuple((path, read_stamp(file)) for path, file, _ in found), prices_key(prices))
    if key not in _CHIEF_SUMMARIES:
        seen = set()  # the records each session counts; a resumed chat's copy of an earlier one's is not counted again
        summaries = [summarize_records(store.records(path), prices, start=start, end=end, sidechain=False, seen=seen) for path, _, _ in found]
        for (path, _, _), summary in zip(found, summaries):
            measured = summary["context"] or {}
            summary["context_parts"] = context_parts(store.context(path), measured.get("first"), start, end, measured.get("last"))
        remember(_CHIEF_SUMMARIES, key, summaries, limit=2000)
    rows = [read_chief_session(run, path, file, sure, parsed, index == 0)
            for index, ((path, file, sure), parsed) in enumerate(zip(found, _CHIEF_SUMMARIES[key]))]
    newest = (run_sessions(run) or [None])[-1]
    for row in rows:
        if newest and row["session_id"] != newest:  # the chief is the newest recorded session, never an older one standing in for it
            row.update(id="chief-" + row["session_id"], description="an earlier chief session")
    return rows


# ---- Codex agents, from run-codex-job.py's records ----------------------------------------


def process_alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except (OSError, TypeError, ValueError):
        return False


def unwrap_shell(command):
    """`/bin/zsh -lc "npm test"` -> `npm test`."""
    match = re.match(r'^\S*sh\s+-l?c\s+(["\'])(.*)\1\s*$', command or "", re.S)
    return match.group(2) if match else (command or "")


CODEX_TAIL_BYTES = 2 * 1024 * 1024  # the recent tool calls are near the end of a job's event log


def codex_log_acts(log_path):
    """codex_acts for a job's log, remembered in the store until the log changes."""
    if not isinstance(log_path, str) or not log_path:
        return [], None
    try:
        acts, mtime = board_store().codex_log(log_path, lambda path: list(codex_acts(path)))
    except OSError:
        return [], None
    return acts, mtime


def codex_acts(log_path, limit=6):
    """The latest tool calls of a Codex job, newest first, from its events.jsonl. Only the newest carries a time."""
    try:
        with open(log_path, "rb") as handle:
            size = handle.seek(0, os.SEEK_END)
            handle.seek(max(size - CODEX_TAIL_BYTES, 0))
            lines = handle.read().decode("utf-8", errors="replace").splitlines()[-400:]
        mtime = os.path.getmtime(log_path)
    except (OSError, TypeError):
        return [], None
    acts, seen = [], set()
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        item = event.get("item") if isinstance(event, dict) else None
        if not isinstance(item, dict) or event.get("type") not in ("item.started", "item.completed") or item.get("id") in seen:
            continue
        kind, text = item.get("type"), None
        if kind == "command_execution":
            lines = unwrap_shell(str(item.get("command") or "")).strip().splitlines()
            text = f"Bash {lines[0][:90]}" if lines else "Bash"
        elif kind == "file_change":
            text = "Edit " + ", ".join(short_path(change.get("path", "")) for change in (item.get("changes") or [])[:2])
        elif kind == "mcp_tool_call":
            text = f"{item.get('server', 'mcp')}.{item.get('tool', '')}"
        elif kind == "web_search":
            text = f"WebSearch {str(item.get('query') or '')[:60]}"
        if text:
            seen.add(item.get("id"))
            acts.append([None, text])
    acts = list(reversed(acts[-limit:]))
    if acts:
        acts[0][0] = datetime.fromtimestamp(mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return acts, mtime


def inside(folder, path):
    """Whether path is a real location within folder."""
    if not isinstance(path, str) or not path:
        return False
    root = os.path.realpath(folder)
    return os.path.commonpath([root, os.path.realpath(path)]) == root


def codex_agents(run_dir, prices):
    agents = []
    for path in sorted(glob.glob(os.path.join(run_dir, "agents", "codex-*.json"))):
        try:
            row = codex_row(path, run_dir, prices)
        except Exception as error:
            report_error(path, error)
            row = unreadable_row(os.path.basename(path)[: -len(".json")], "chatgpt", "agent", error)
        if row:
            agents.append(row)
    latest = {}
    for agent in agents:
        if agent["thread_id"]:
            mark = agent["ended"] or agent["started"] or ""
            if agent["thread_id"] not in latest or mark >= latest[agent["thread_id"]][0]:
                latest[agent["thread_id"]] = (mark, agent["id"])
    for agent in agents:
        if agent["thread_id"] and latest[agent["thread_id"]][1] != agent["id"]:
            agent["superseded"] = True  # a later resume of the same thread reports its whole usage
    return agents


def codex_row(path, run_dir, prices):
    """One Codex job's row from its record, or None when the record is not a job record."""
    record = read_json(path)
    if not isinstance(record, dict):
        return None
    status = {"completed": "done"}.get(record.get("status"), record.get("status") or "running")
    if status == "running" and not process_alive(record.get("pid")):
        status = "stopped"
    usage = record.get("usage") or {}
    report = record.get("last_message") or ""
    verdict = verdict_of(report) if status == "done" else None
    if verdict in ("BLOCKED", "NEEDS_CONTEXT"):
        status = "blocked"
    elif verdict == "FAILED" or status == "failed":
        status = "failed"
    acts, active = codex_log_acts(record.get("log"))
    log = record.get("log")
    cost = price_codex(record.get("model"), record.get("usage"), prices)
    when = parse_time(record.get("ended") or record.get("started"))
    spend = {int(when // BUCKET_SECONDS): cost} if cost and when else {}
    return {
        "id": os.path.basename(path)[: -len(".json")], "provider": "chatgpt", "model": record.get("model"),
        "effort": record.get("effort"), "task": record.get("task") or "-", "role": record.get("role") or "agent",
        "description": record.get("label") or "", "status": status, "started": record.get("started"),
        "ended": record.get("ended"), "thread_id": record.get("thread_id"), "resumed": bool(record.get("resumed")),
        "tokens": {key: usage.get(key, 0) or 0 for key in ("input", "cached", "output", "reasoning")},
        "cost_usd": cost, "report": report[-6000:], "verdict": verdict, "acts": acts,
        "active": active or parse_time(record.get("ended") or record.get("started")), "context": None, "_spend": spend,
        "_transcript": log if inside(run_dir, log) else None}


# ---- plan tasks, from the plan's Owns lines, the build ledger and the live agents -------------


TASK_HEAD = re.compile(r"^###\s+Task\s+(\d+[a-z]?)\s*:\s*(.+?)\s*$")
WAVE_LINE = re.compile(r"^\s*(Wave\s+\d+|Integration|Final)\s*(?:\([^)]*\))?\s*:\s*Tasks?\s+([0-9a-z,\s]+)", re.I)
LEDGER_LINE = re.compile(r"^Task\s+(\d+[a-z]?)\s*:\s*(.+)$")
ROOTS = {"src", "lib", "app"}
GROUPS = {"apps", "packages", "libs", "services", "modules"}
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e", "cypress", "playwright"}


def area_of(path):
    """The part of the codebase a path belongs to: tests, or the first meaningful folder."""
    parts = [part for part in path.strip("`").split("/") if part and "*" not in part]
    if any(part in TEST_DIRS for part in parts) or re.search(r"\.(test|spec)\.", path):
        return "tests"
    while parts and parts[0] in ROOTS and len(parts) > 1:
        parts = parts[1:]
    if parts and parts[0] in GROUPS and len(parts) > 1:
        parts = parts[1:]
    if len(parts) <= 1:
        return "root"
    return parts[0]


def parse_plan(text):
    """[{id, name, owns, area, wave}] from a parallel-plans plan; empty when the plan has no task headings."""
    tasks, current, waves = [], None, {}
    for line in text.splitlines():
        head = TASK_HEAD.match(line)
        if head:
            current = {"id": head.group(1), "name": head.group(2)[:90], "owns": [], "area": None, "wave": None}
            tasks.append(current)
            continue
        wave = WAVE_LINE.match(line)
        if wave:
            for task_id in re.findall(r"\d+[a-z]?", wave.group(2)):
                waves.setdefault(task_id, wave.group(1).strip().capitalize() if not wave.group(1).lower().startswith("wave") else wave.group(1).strip())
        if current and line.strip().startswith("**Owns:**"):
            current["owns"] = re.findall(r"`([^`]+)`", line)
    for task in tasks:
        areas = [area_of(path) for path in task["owns"]]
        code = [area for area in areas if area != "tests"] or areas  # a task's code names it; tests alone make it "tests"
        task["area"] = max(sorted(set(code)), key=code.count) if code else None
        task["wave"] = waves.get(task["id"])
    return tasks


def ledger_states(text):
    """{task id: (state, fix round)} from a build ledger's `Task N: ...` lines; the last line about a task wins."""
    states = {}
    for line in text.splitlines():
        match = LEDGER_LINE.match(line.strip())
        if not match:
            continue
        task_id, rest = match.group(1), match.group(2).lower()
        previous_round = states.get(task_id, (None, 0))[1]
        if rest.startswith("complete"):
            states[task_id] = ("done", previous_round)
        elif "blocked" in rest or "parked" in rest:
            states[task_id] = ("blocked", previous_round)
        elif rest.startswith("fix round"):
            number = re.match(r"fix round\s+(\d+)", rest)
            states[task_id] = ("fix", int(number.group(1)) if number else previous_round + 1)
        elif rest.startswith("review") or "review dispatched" in rest:
            states[task_id] = ("review", previous_round)
        elif rest.startswith(("dispatched", "implemented")):
            states[task_id] = ("build", previous_round)
    return states


ROLE_KINDS = ("chief", "research", "plan", "implement", "review", "fix", "git")


def role_kind(role):
    """The section a brief's role belongs to: `implementer` -> implement, `plan-review` -> review, `fixer` -> fix."""
    role = (role or "").lower()
    if "review" in role:
        return "review"
    for kind in ROLE_KINDS:
        if role.startswith(kind[:4]):
            return kind
    if role in ("steward", "merge", "commit", "push"):
        return "git"
    return "other"


def run_tasks(run, agents):
    """The run's plan tasks with a status each: a live agent first, then the ledger, else waiting."""
    plan = run.get("plan")
    if not plan:
        return []
    try:
        with open(os.path.join(run["repo"], plan), encoding="utf-8", errors="replace") as handle:
            tasks = parse_plan(handle.read())
    except OSError:
        return []
    ledger = {}
    if run.get("workspace"):
        try:
            with open(os.path.join(run["repo"], run["workspace"], "progress.md"), encoding="utf-8", errors="replace") as handle:
                ledger = ledger_states(handle.read())
        except OSError:
            pass
    live = {"implement": "build", "review": "review", "fix": "fix"}
    for agent in agents:
        agent.setdefault("kind", role_kind(agent["role"]))
    for task in tasks:
        state, fix_round = ledger.get(task["id"], ("queued", 0))
        mine = [agent for agent in agents if agent["task"] == task["id"]]
        for agent in mine:
            if agent["status"] == "running" and agent["kind"] in live:
                state = live[agent["kind"]]
            elif agent["status"] in ("blocked", "failed") and state != "done":
                state = "blocked"
        fixes = [agent for agent in mine if agent["kind"] == "fix"]
        task.update(status=state, round=max(fix_round, len(fixes)),
                    who=next((agent["model"] for agent in reversed(mine) if agent["kind"] in ("implement", "fix")), None))
        task.pop("owns")
    return tasks


# ---- the board ----------------------------------------------------------------------------


def token_count(agent):
    tokens = agent["tokens"]
    if agent["provider"] == "chatgpt":
        return tokens.get("input", 0) + tokens.get("output", 0)
    return sum(tokens.values())


def totals_for(agents):
    totals = {name: {"agents": 0, "tokens": 0, "cost_usd": 0.0, "unpriced": 0} for name in PROVIDERS}
    for agent in agents:
        bucket = totals[agent["provider"]]
        bucket["agents"] += 1
        if agent.get("superseded"):
            continue
        bucket["tokens"] += token_count(agent)
        if agent["cost_usd"] is None:
            bucket["unpriced"] += 1
        else:
            bucket["cost_usd"] += agent["cost_usd"]
    for bucket in totals.values():
        bucket["cost_usd"] = round(bucket["cost_usd"], 6)
    totals["total_cost_usd"] = round(sum(totals[name]["cost_usd"] for name in PROVIDERS), 6)
    totals["estimate"] = True
    return totals


def read_run(run_dir, repo):
    state = read_json(os.path.join(run_dir, "run.json"))
    if not isinstance(state, dict) or not state.get("id"):
        return None
    repo = os.path.realpath(repo or state.get("repo") or os.path.dirname(os.path.dirname(os.path.dirname(run_dir))))
    return {**state, "dir": run_dir, "repo": repo, "key": run_key(repo, state["id"])}


def list_runs(repo=None, days=None):
    """Every registered run on this machine plus the given checkout's own, newest first.

    Pointers whose run folder is gone (a removed worktree) are dropped. With days, runs that
    ended longer ago are left out; running and paused runs always stay. Archived runs are
    included and marked; build_board decides what to show."""
    found = {}
    for path in glob.glob(os.path.join(registry_dir(), "*.json")):
        pointer = read_json(path)
        run_dir = isinstance(pointer, dict) and pointer.get("dir")
        run = read_run(run_dir, pointer.get("repo")) if run_dir else None
        if run is None:
            if not run_dir or not os.path.exists(run_dir):
                try:
                    os.remove(path)
                except OSError:
                    pass
            continue
        run["archived"] = pointer.get("archived")
        run["archived_totals"] = pointer.get("totals")
        found[os.path.realpath(run_dir)] = run
    if repo:
        for run_dir in glob.glob(os.path.join(runs_root(repo), "*")):
            if os.path.realpath(run_dir) not in found:
                run = read_run(run_dir, repo)
                if run:
                    found[os.path.realpath(run_dir)] = run
    cutoff = time.time() - days * 86400 if days else None
    runs = [run for run in found.values()
            if not cutoff or not run.get("ended") or (parse_time(run["ended"]) or 0) >= cutoff]
    runs.sort(key=lambda run: str(run.get("started") or ""), reverse=True)
    return runs


def git_state(repo):
    try:
        spec = importlib.util.spec_from_file_location("git_check", GIT_CHECK_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        result = module.report(repo)
        return {"branch": result.get("branch"), "upstream": result.get("upstream"), "warnings": result.get("warnings", [])}
    except Exception as error:  # the board still renders without git
        return {"error": str(error)}


def default_config_dir():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def build_cards(runs, config_dir=None, prices=None):
    prices = load_prices() if prices is None else prices
    try:
        claude = claude_agents(config_dir or default_config_dir(), runs, prices)
    except Exception as error:  # the Claude side failed as a whole; the runs still show their Codex jobs and phases
        report_error("Claude transcripts", error)
        claude = {run["id"]: [] for run in runs}
    cards = []
    for run in runs:
        try:
            cards.append(build_card(run, claude[run["id"]], prices))
        except Exception as error:  # one run that cannot be built never takes the others with it
            report_error(f"run {run.get('id')}", error)
            card = {key: run.get(key) for key in CARD_KEYS}
            card.update(agents=[], totals=totals_for([]), tasks=[], last_activity=run.get("started"), quiet=False,
                        session_id=None, chat_title=None, cwd=run.get("repo"), cache=None, error=error_text(error))
            cards.append(card)
    return cards


CARD_KEYS = ("key", "id", "title", "source", "phase", "phases", "started", "ended", "plan", "workspace", "dir", "repo",
             "archived")


def build_card(run, claude_rows, prices):
    agents = claude_rows + codex_agents(run["dir"], prices)
    agents.sort(key=lambda agent: agent.get("started") or "")
    for agent in agents:
        agent["kind"] = role_kind(agent["role"])
    card = {key: run.get(key) for key in CARD_KEYS}
    chief_row = next((agent for agent in agents if agent["id"] == "chief"), None) or {}
    card.update(session_id=chief_row.get("session_id") or (run_sessions(run) or [None])[-1],
                chat_title=chief_row.get("chat_title"), cwd=chief_row.get("cwd") or run.get("repo"),
                cache=chief_row.get("cache"))
    last = max([parse_time(entry.get("at")) or 0 for entry in run.get("phases") or []]
               + [agent.get("active") or 0 for agent in agents] + [parse_time(run.get("started")) or 0])
    working = any(agent["status"] == "running" and agent["kind"] != "chief" for agent in agents)
    open_run = run.get("phase") not in ("done", "paused")
    card.update(agents=agents, totals=totals_for(agents), tasks=run_tasks(run, agents),
                last_activity=datetime.fromtimestamp(last, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if last else None,
                quiet=bool(open_run and not working and last and time.time() - last > QUIET_SECONDS),
                context=run_context(agents))
    return card


def run_context(agents):
    """The run's context in sum, over its Claude agents that report it: the measured first and last calls (in all
    and on average), each part of CONTEXT_KEYS added up, and tool output by tool. ChatGPT agents are counted apart:
    Codex does not report context per call."""
    measured = [agent for agent in agents if (agent.get("context") or {}).get("first") and not agent.get("superseded")]
    codex = sum(1 for agent in agents if agent.get("provider") == "chatgpt" and not agent.get("superseded"))
    if not measured:
        return {"agents": 0, "codex_agents": codex} if codex else None
    firsts = [agent["context"]["first"] for agent in measured]
    parts, by_tool = {key: 0 for key in CONTEXT_KEYS}, {}
    for agent in measured:
        found = agent.get("context_parts") or {}
        for key in CONTEXT_KEYS:
            parts[key] += found.get(key) or 0
        for name, tokens in (found.get("by_tool") or {}).items():
            by_tool[name] = by_tool.get(name, 0) + tokens
    ranked = sorted(by_tool.items(), key=lambda item: -item[1])
    tools = [[name, tokens] for name, tokens in ranked[:8]]
    if len(ranked) > 8:
        tools.append(["other tools", sum(tokens for _, tokens in ranked[8:])])
    return {"agents": len(measured), "codex_agents": codex, "first_avg": round(sum(firsts) / len(firsts)), "first_total": sum(firsts),
            "last_total": sum(agent["context"]["last"] for agent in measured),
            "peak": max(agent["context"]["peak"] for agent in measured), "parts": parts, "by_tool": tools}


def spend_summary(agents, archived_total, now=None):
    """All-runs spend, the last 24 hours in 10-minute buckets, and the burn rate over the last hour."""
    now = now or time.time()
    current = int(now // BUCKET_SECONDS)
    buckets = [0.0] * 144
    for agent in agents:
        if agent.get("superseded"):
            continue
        for bucket, cost in (agent.get("_spend") or {}).items():
            age = current - int(bucket)
            if 0 <= age < 144:
                buckets[143 - age] += cost
    every = totals_for(agents)["total_cost_usd"]
    return {"all_runs": round(every + archived_total, 4), "last_24h": round(sum(buckets), 4),
            "burn_per_hour": round(sum(buckets[-6:]), 4), "buckets": [round(value, 4) for value in buckets]}


def is_archived(run, days):
    if run.get("archived"):
        return True
    ended = parse_time(run.get("ended"))
    return bool(days and ended and time.time() - ended > days * 86400)


def build_board(repo=None, config_dir=None, prices=None, with_git=True, days=None, git=None, archived=False):
    """Every run on this machine; archived=True lists the archived ones instead. git(repo) supplies each
    checkout's git state; with_git=False skips it. Runs that ended more than `days` ago count as archived."""
    store = board_store()
    every_run = list_runs(repo)
    shown = [run for run in every_run if is_archived(run, days) == archived]
    archived_runs = [run for run in every_run if run.get("archived") and run.get("archived_totals")]
    working = [] if archived else [run for run in archived_runs if run.get("phase") not in ("done", "paused")]
    stored = [run for run in archived_runs if run not in working]  # a run archived mid-work is counted live below
    orphans = orphan_cards(store, every_run)
    if archived:
        cards = archived_cards(store, shown, config_dir, prices) + orphans
        cards.sort(key=lambda card: str(card.get("started") or ""), reverse=True)
    else:
        cards = build_cards(shown, config_dir, prices)
        save_cards(store, cards)
    agents = [agent for card in cards for agent in card["agents"]]
    archived_total = 0.0 if archived else sum((run["archived_totals"] or {}).get("total_cost_usd") or 0 for run in stored)
    spend = spend_summary(agents + [agent for card in build_cards(working, config_dir, prices) for agent in card["agents"]], archived_total)
    for agent in agents:
        agent.pop("_spend", None)
        agent["has_transcript"] = bool(agent.pop("_transcript", None))
    repos = []
    for path in dict.fromkeys(card["repo"] for card in cards):
        state = (git or git_state)(path) if with_git else None
        repos.append({"repo": path, "name": os.path.basename(path), "git": state})
    return {"generated": now_iso(), "repo": repo, "repos": repos, "runs": cards, "totals": totals_for(agents),
            "spend": spend, "accounts": read_usage_cache(), "days": days, "view": "archived" if archived else "active",
            "archived_count": sum(1 for run in every_run if is_archived(run, days)) + len(orphans),
            "prices_note": "API-equivalent estimates from model-routing/prices.json; on a subscription the window use is what limits you"}


def prune_store(store, repo=None, days=None):
    """Forget the stored transcripts that no live run can need: those last written a day or more before the oldest
    live run started. Archived runs read their saved cards; a run brought back has its files read again."""
    every_run = list_runs(repo)
    live = [run for run in every_run if not is_archived(run, days)
            or (run.get("archived") and run.get("archived_totals") and run.get("phase") not in ("done", "paused"))]  # as build_board
    starts = [parse_time(run.get("started")) for run in live]
    if None in starts:  # a run without a readable start reads every transcript: keep them all
        return 0
    oldest = min(starts + [time.time()])
    return store.prune(int((oldest - PRUNE_MARGIN_SECONDS) * 1e9))


def save_cards(store, cards):
    """Keep each card in the store, so the run stays readable once archived or once its files are gone."""
    for card in cards:
        if card.get("key") and not card.get("error"):
            try:
                store.save_card(card["key"], card, now_iso())
            except Exception as error:  # the board is still right without its saved copy
                report_error(f"saving the card of {card['key']}", error)


def archived_cards(store, runs, config_dir, prices):
    """The cards of archived runs as they were last built, with the run's own record on top; a run with no saved
    card is built once and saved. No transcript is read for a run that has one."""
    cards, missing = [], []
    for run in runs:
        card = store.card(run["key"])
        if card:
            card.update({key: run.get(key) for key in CARD_KEYS})
            cards.append(card)
        else:
            missing.append(run)
    built = build_cards(missing, config_dir, prices)
    save_cards(store, built)
    return cards + built


def orphan_cards(store, runs):
    """Saved cards of runs no longer registered: their folder or worktree was removed. They count as archived."""
    known = {run["key"] for run in runs}
    orphans = []
    for key in sorted(store.card_keys() - known):
        card = store.card(key)
        if card:
            card.update(archived=card.get("archived") or "gone", gone=True)
            orphans.append(card)
    return orphans


def archive_runs(repo, keys, archived=True, config_dir=None, prices=None, saved=False):
    """Archive or restore runs by key or id. Returns the keys changed. With saved=True (the dashboard, which keeps
    cards current) the totals come from the run's saved card when it has one; otherwise the card is built."""
    runs = list_runs(repo)
    store = board_store()
    changed = []
    for key in keys:
        run = find_run(runs, key)
        if not run:
            raise ValueError(f"no run {key}")
        totals = None
        if archived:
            card = store.card(run["key"]) if saved else None
            if not card:
                card = build_cards([run], config_dir, prices)[0]
                save_cards(store, [card])
            totals = card["totals"]
        set_archived(run, archived, totals)
        changed.append(run["key"])
    return changed


def money(value):
    if value is None:
        return "unpriced"
    return "<$0.01" if 0 < value < 0.005 else f"${value:,.2f}"


def task_attempts(run_dir, reset=None):
    """The spawn hook's count of implement and fix spawns per task; reset drops one task's counts."""
    path = os.path.join(run_dir, "attempts.json")
    counts = read_json(path, {})
    counts = counts if isinstance(counts, dict) else {}
    if reset is not None:
        counts = {key: value for key, value in counts.items() if key.split("|")[0] != reset}
        write_json(path, counts)
    return counts


SETTINGS_DEFAULTS = {"agent_check_minutes": 20, "agent_stop_minutes": 30, "heartbeat": True,
                     "heartbeat_min_context_tokens": 50000, "heartbeat_idle_minutes": 50, "heartbeat_max_hours": 8,
                     "heartbeat_question_minutes": 45}


def settings():
    """maestro's numbers: the defaults, overridden by <chief home>/settings.json."""
    values = dict(SETTINGS_DEFAULTS)
    stored = read_json(os.path.join(chief_home(), "settings.json"), {})
    if isinstance(stored, dict):
        values.update({key: stored[key] for key in SETTINGS_DEFAULTS if isinstance(stored.get(key), (int, float))})
    return values


def stalled_agents(agents, now=None, numbers=None):
    """Claude agents of a run still working on their task but silent too long: check them, or stop them."""
    now = time.time() if now is None else now
    numbers = numbers or settings()
    session_start = max((parse_time(agent.get("started")) or 0 for agent in agents if agent.get("role") == "chief"), default=0)
    newest = {}
    for agent in agents:
        if agent.get("role") != "chief" and agent.get("task") not in (None, "-"):
            key = (agent["task"], agent.get("role"))
            newest[key] = max(newest.get(key, 0), parse_time(agent.get("started")) or 0)
    found = []
    for agent in agents:
        if agent.get("provider") != "claude" or agent.get("role") == "chief":
            continue
        if agent.get("status") not in ("running", "stopped") or not agent.get("active"):
            continue  # done, blocked or failed agents have answered; Codex jobs watch themselves
        if agent["active"] < session_start:
            continue  # left over from an earlier session of the run; it cannot still be working
        started = parse_time(agent.get("started")) or 0
        if agent.get("task") not in (None, "-") and newest.get((agent["task"], agent.get("role")), 0) > started:
            continue  # a newer agent took over its task
        silent = (now - agent["active"]) / 60
        if silent < numbers["agent_check_minutes"]:
            continue
        found.append({"agent_id": agent.get("agent_id"), "task": agent.get("task"), "role": agent.get("role"),
                      "model": agent.get("model"), "silent_minutes": round(silent),
                      "action": "stop" if silent >= numbers["agent_stop_minutes"] else "check"})
    return sorted(found, key=lambda row: -row["silent_minutes"])


def summary_markdown(repo, run_dir, config_dir=None, prices=None):
    run = read_run(os.path.normpath(run_dir), repo)
    if run is None:
        raise ValueError(f"no run {os.path.basename(os.path.normpath(run_dir))}")
    card = build_cards([run], config_dir, prices)[0]
    for agent in card["agents"]:
        agent.pop("_spend", None)
    lines = [f"Run {card['id']}: {card['title']}", "",
             "| provider | model | role | task | status | tokens | API-eq $ |", "| --- | --- | --- | --- | --- | --- | --- |"]
    sessions = sum(1 for agent in card["agents"] if agent["role"] == "chief")
    for agent in card["agents"]:
        tokens = agent["tokens"]
        task = f"session {agent['session_id'][:8]}" if sessions > 1 and agent["role"] == "chief" else agent["task"]  # a run resumed in a new session has a chief row per session
        if agent["provider"] == "chatgpt":
            detail = f"in {tokens['input']:,} (cached {tokens['cached']:,}) / out {tokens['output']:,} (reasoning {tokens['reasoning']:,})"
        else:
            detail = (f"in {tokens['input']:,} / cache w {tokens['cache_write_5m'] + tokens['cache_write_1h']:,}"
                      f" r {tokens['cache_read']:,} / out {tokens['output']:,}")
        cost = "in the resume below" if agent.get("superseded") else money(agent["cost_usd"])
        lines.append(f"| {agent['provider']} | {agent['model'] or '?'} | {agent['role']} | {task} | {agent['status']} | {detail} | {cost} |")
    totals = card["totals"]
    for name, label in (("claude", "Claude"), ("chatgpt", "ChatGPT")):
        bucket = totals[name]
        extra = f", {bucket['unpriced']} unpriced" if bucket["unpriced"] else ""
        lines.append(f"{label} subtotal: {money(bucket['cost_usd'])} over {bucket['agents']} agent(s), {bucket['tokens']:,} tokens{extra}")
    lines.append(f"Total: {money(totals['total_cost_usd'])}, an API-equivalent estimate; on subscriptions the window use below is what limits you.")
    snapshots = [entry for entry in card.get("phases") or [] if entry.get("usage")]
    if snapshots:
        first, last = snapshots[0], snapshots[-1]
        for name in PROVIDERS:
            before, after = (first["usage"].get(name) or {}), (last["usage"].get(name) or {})
            lines.append(f"{name} 5-hour window: {before.get('5h')}% at {first['phase']} -> {after.get('5h')}% at {last['phase']}; week {before.get('week')}% -> {after.get('week')}%")
    return "\n".join(lines)


# ---- files the dashboard may open ----------------------------------------------------------


def find_run(runs, key):
    """The run a dashboard link names: its key, or a bare run id when only one run has it."""
    if not key:
        return None
    exact = [run for run in runs if run["key"] == key]
    if exact:
        return exact[0]
    by_id = [run for run in runs if run["id"] == key]
    return by_id[0] if len(by_id) == 1 else None


# ---- resuming the chief chat from the dashboard ---------------------------------------------

OPEN_CHAT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]{0,79}$")  # stricter than SESSION_ID: never starts with "-", so never reads as an option
OPENED_CHATS = {}  # session id -> when this process last opened it; a chat opened within STALE_SECONDS counts as live
OPEN_CHAT_LOCK = threading.Lock()  # the check and the record happen under it, so two requests cannot both open one chat


def launch_terminal(cwd, session_id, run=subprocess.run, folder=None):
    """Open Terminal in `cwd` on `claude --resume <session_id>` through a one-use .command file that deletes
    itself. `open -a Terminal` on a file needs no Automation permission; osascript would ask for one.
    Returns the argv it ran; a failed launch removes the file and raises."""
    fd, path = tempfile.mkstemp(prefix="chief-chat-", suffix=".command", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(f"#!/bin/sh\nrm -f -- {shlex.quote(path)}\n"
                         f"cd -- {shlex.quote(cwd)} && exec claude --resume {shlex.quote(session_id)}\n")
        os.chmod(path, 0o700)
        argv = ["open", "-a", "Terminal", path]
        run(argv, check=True, timeout=10)
    except BaseException:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    return argv


def open_chat(repo, key, config_dir=None, prices=None, launch=None):
    """Resume a run's chief chat in Terminal. Returns (http status, json body). The client names only the run; the
    folder and session id come from the run's own record, and a chat that is still being written is never forked."""
    run = find_run(list_runs(repo), key)
    if not run:
        return 404, {"error": "run not found"}
    card = build_cards([run], config_dir, prices)[0]
    if card.get("error"):
        return 500, {"error": card["error"]}
    chief_row = next((agent for agent in card["agents"] if agent["id"] == "chief"), None)
    session = card.get("session_id")
    if not chief_row or not isinstance(session, str) or not OPEN_CHAT_ID.fullmatch(session):
        return 404, {"error": "no chief chat is recorded for this run"}
    cwd = card.get("cwd")
    if not isinstance(cwd, str) or not (os.path.isabs(cwd) and os.path.isdir(cwd)):
        return 404, {"error": "the chat's folder no longer exists"}
    path = session_transcript(config_dir or default_config_dir(), session)
    try:
        mtime = os.path.getmtime(path) if path else 0
    except OSError:
        mtime = 0
    # The file's mtime counts as well as the card's `active`: `active` can stop at the run's end or its last message.
    if chief_row.get("status") == "running" or time.time() - max(chief_row.get("active") or 0, mtime) < STALE_SECONDS:
        return 409, {"error": "live"}
    if sys.platform != "darwin":
        return 501, {"error": "Open chat needs macOS Terminal"}
    # A chat this process opened is live from the moment it is opened, though its transcript has not changed yet
    # (a double click, or a second click before the user types). Reserve it before the launch, under the lock.
    with OPEN_CHAT_LOCK:
        now = time.time()
        for old in [sid for sid, at in OPENED_CHATS.items() if now - at >= STALE_SECONDS]:
            del OPENED_CHATS[old]
        if session in OPENED_CHATS:
            return 409, {"error": "live"}
        OPENED_CHATS[session] = now
    launched = False
    try:
        (launch or launch_terminal)(cwd, session)
        launched = True
    except (OSError, subprocess.SubprocessError) as error:
        return 500, {"error": f"Terminal did not open: {error}"}
    finally:
        if not launched:  # nothing opened, so nothing to protect: the next click may try again
            with OPEN_CHAT_LOCK:
                OPENED_CHATS.pop(session, None)
    return 200, {"opened": "Terminal"}


def resolve_file(run, name):
    """A file the dashboard may show for this run, inside the run's own checkout, or None."""
    if not run:
        return None
    repo, run_dir, state = run["repo"], run["dir"], run
    fixed = {"task": os.path.join(run_dir, "task.md"), "run": os.path.join(run_dir, "run.json")}
    if name in fixed:
        return fixed[name]
    targets = {"plan": state.get("plan"),
               "progress": state.get("workspace") and os.path.join(state["workspace"], "progress.md"),
               "handoff": state.get("workspace") and os.path.join(state["workspace"], "handoff.md")}
    target = targets.get(name)
    if not target:
        return None
    path = os.path.realpath(os.path.join(repo, target))
    return path if path.startswith(os.path.realpath(repo) + os.sep) and os.path.isfile(path) else None


def resolve_transcript(run, agent_id, config_dir=None, prices=None):
    """The transcript of an agent this run knows by id, or None. The id is looked up in the board's own agents,
    never turned into a path, and the path is checked against the allowed folders here, at serve time."""
    if not run or not agent_id:
        return None
    agent = next((row for row in build_cards([run], config_dir, prices)[0]["agents"] if row["id"] == agent_id), None)
    path = agent.get("_transcript") if agent else None
    if not isinstance(path, str) or not path:
        return None
    real = os.path.realpath(path)
    projects = os.path.join(os.path.realpath(config_dir or default_config_dir()), "projects")
    if os.path.isfile(real) and (inside(projects, real) or inside(run["dir"], real)):
        return real
    return None


def tool_result_text(content):
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return str(content or "")
    return " ".join(str(block.get("text", "")) for block in content if isinstance(block, dict))


def render_entry(entry, line):
    """One transcript record as text, or None when it has nothing to show."""
    message = entry.get("message")
    if message is None:
        return f"[{entry.get('type') or '?'}] {line.strip()[:2000]}"
    if entry.get("type") not in ("user", "assistant") or not isinstance(message, dict):
        return None
    parts = [f"[{entry.get('timestamp') or ''}] {entry['type']}"]
    content = message.get("content")
    for item in [{"type": "text", "text": content}] if isinstance(content, str) else content or []:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "text":
            parts.append(str(item.get("text") or "")[:4000])
        elif item.get("type") == "tool_use":
            parts.append("→ " + describe_tool(item.get("name"), item.get("input")))
        elif item.get("type") == "tool_result":
            parts.append(tool_result_text(item.get("content"))[:2000])
    return "\n".join(parts)


def render_transcript(path, limit=300):
    """A transcript as plain text, the last `limit` entries, each tool call on one line. A record that
    cannot be rendered is skipped, never fatal."""
    blocks, total = collections.deque(maxlen=limit), 0
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            try:
                entry = json.loads(line)
                block = render_entry(entry, line) if isinstance(entry, dict) else None
            except Exception:
                continue
            if block is not None:
                blocks.append(block)
                total += 1
    omitted = total - len(blocks)
    return "\n\n".join(([f"… {omitted} earlier entries omitted"] if omitted else []) + list(blocks))


# ---- the dashboard server ------------------------------------------------------------------


def refresh_usage_forever(minutes):
    """Keep model-routing's usage cache fresh for the gauges; reading usage spends no model turn."""
    try:
        spec = importlib.util.spec_from_file_location("check_account_usage", USAGE_SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    except Exception:
        return
    while True:
        try:
            module.read_usage(minutes * 60)
        except Exception:
            pass
        time.sleep(60)


def host_allowed(handler):
    port = handler.server.server_port
    return handler.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")


def request_allowed(handler, data):
    """Whether a GET may be answered: the Host names this server (a rebinding page carries its own host), and
    for data the page's own header, which another site cannot add without a CORS preflight this server never answers."""
    if not host_allowed(handler):
        return False
    return not data or handler.headers.get("X-Chief-Dashboard") == "1"


class DashboardServer(http.server.ThreadingHTTPServer):
    """HTTPServer without the reverse DNS lookup of its own address (socket.getfqdn) on bind, which can stall
    for many seconds on macOS; the dashboard only ever listens on 127.0.0.1."""

    open_connections = 0
    slots = threading.Lock()

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def process_request(self, request, client_address):
        """Serve at most MAX_CONNECTIONS at once; past that a connection is closed at once instead of queued."""
        with self.slots:
            if self.open_connections >= MAX_CONNECTIONS:
                self.shutdown_request(request)
                return
            self.open_connections += 1
        try:
            super().process_request(request, client_address)
        except BaseException:
            with self.slots:
                self.open_connections -= 1
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            with self.slots:
                self.open_connections -= 1


def dashboard_page(token=""):
    page = DASHBOARD.read_text(encoding="utf-8")
    try:
        robots = ROBOTS.read_text(encoding="utf-8")
    except OSError:
        robots = ""  # the board still works; the stage draws no figures
    page = page.replace("<!--ROBOTS-->", robots, 1)
    page = page.replace("/*TOKEN*/\"\"", json.dumps(token), 1)
    return page.replace("/*RECOVERY*/null", json.dumps(recovery_command()).replace("</", "<\\/"), 1)


def dashboard_health(port, timeout=2):
    """The /health reply of a chief dashboard on this port, or None."""
    return dashboard_probe(port, timeout)[1]


def dashboard_probe(port, timeout=2):
    """(answered, health): whether anything answered /health on the port in time, and the reply when it is a chief
    dashboard's. A server that answers with something else (an error page, a dashboard from before /health) has
    answered; a timeout or refused connection has not."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=timeout) as response:
            health = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError:
        return True, None
    except Exception:
        return False, None
    return True, (health if isinstance(health, dict) and health.get("app") == DASHBOARD_APP else None)


def dashboard_current(health):
    """Whether a /health reply is from a chief dashboard as new as this script whose own code has not changed since
    it started."""
    return bool(health) and health.get("version", 0) >= DASHBOARD_VERSION and not health.get("stale")


def dashboard_running(port):
    """True when a current chief dashboard (dashboard_current) answers on this port."""
    return dashboard_current(dashboard_health(port))


def port_free(port):
    """True when nothing listens on the port. A connect probe: on macOS a test bind can succeed beside a listener."""
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", port)) != 0


def listener_pids(port):
    """Processes listening on the port, from lsof; empty when lsof is missing."""
    try:
        completed = subprocess.run(["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"],
                                   capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return []
    return [int(pid) for pid in completed.stdout.split() if pid.isdigit()]


def command_line(pid):
    completed = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True)
    return completed.stdout.strip()


def dashboard_listening(port):
    """Whether a chief-run.py serve process holds the port, from lsof and ps."""
    return any("chief-run.py" in command_line(pid) and " serve" in command_line(pid) for pid in listener_pids(port))


def stop_old_dashboard(port, health):
    """Stop an older chief dashboard holding the port. Anything that is not chief-run.py serve is left alone."""
    pids = [health["pid"]] if health and health.get("pid") else listener_pids(port)
    targets = [pid for pid in pids if health or ("chief-run.py" in command_line(pid) and " serve" in command_line(pid))]
    if not targets:
        return False
    for pid in targets:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    deadline = time.time() + 5
    while time.time() < deadline:
        if port_free(port):
            return True
        time.sleep(0.1)
    return False


def auto_idle_hours():
    """Hours a dashboard the chief started waits with no page open before exiting; CHIEF_DASHBOARD_IDLE_HOURS, 0 never."""
    try:
        return max(float(os.environ.get("CHIEF_DASHBOARD_IDLE_HOURS") or 0), 0.0)
    except ValueError:
        return 0.0


def dashboard_record_path():
    """The running dashboard's record: pid, port, version and start time. Informational: a record whose process is
    gone is ignored, never acted on."""
    return os.path.join(chief_home(), "dashboard.json")


def write_private_json(path, value):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    temp = f"{path}.{os.getpid()}.tmp"
    with open(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as handle:
        json.dump(value, handle)
    os.replace(temp, path)


def remove_own_record(path):
    """Remove a record this process wrote; one another dashboard wrote since is left alone."""
    record = read_json(path)
    if isinstance(record, dict) and record.get("pid") == os.getpid():
        try:
            os.remove(path)
        except OSError:
            pass


def source_stamps():
    """(mtime_ns, size) of the files this dashboard runs: its script, its page and its store module."""
    stamps = []
    for path in (Path(__file__).resolve(), DASHBOARD, STORE_MODULE):
        try:
            stat = os.stat(path)
            stamps.append((str(path), stat.st_mtime_ns, stat.st_size))
        except OSError:
            stamps.append((str(path), None, None))
    return stamps


def dashboard_status(port=None):
    """What runs on the dashboard port: a chief dashboard's health, a busy one, something else, or nothing."""
    port = port or DEFAULT_PORT
    url = f"http://127.0.0.1:{port}/"
    record = read_json(dashboard_record_path())
    record = record if isinstance(record, dict) else None
    answered, health = dashboard_probe(port, timeout=HEALTH_RETRY_SECONDS)
    if health:
        started = parse_time(health.get("started"))
        return {"running": True, "url": url, "pid": health.get("pid"), "version": health.get("version"),
                "current": dashboard_current(health), "stale": bool(health.get("stale")),
                "uptime_s": round(time.time() - started) if started else None, "runs": health.get("runs"),
                "store_bytes": health.get("store_bytes"), "last_build": health.get("last_build")}
    if answered:
        return {"running": False, "url": url, "detail": f"port {port} answers, but not as a current chief dashboard"}
    if not port_free(port) and dashboard_listening(port):
        return {"running": True, "url": url, "busy": True, "pid": (record or {}).get("pid"),
                "detail": f"a chief dashboard holds port {port} but did not answer within {HEALTH_RETRY_SECONDS} s"}
    result = {"running": False, "url": url}
    if record and not process_alive(record.get("pid")):
        result["detail"] = f"the record of pid {record.get('pid')} is stale (that process is gone) and was ignored"
    return result


def stop_dashboard(port=None):
    """Stop the chief dashboard on the port, busy or not. Anything that is not chief-run.py serve is left alone."""
    port = port or DEFAULT_PORT
    answered, health = dashboard_probe(port, timeout=HEALTH_RETRY_SECONDS)
    if health or (not answered and not port_free(port) and dashboard_listening(port)):
        stopped = stop_old_dashboard(port, health)
        return {"stopped": stopped, **({"pid": health.get("pid")} if health else {}),
                **({} if stopped else {"detail": f"port {port} is still held"})}
    return {"stopped": False, "detail": f"no chief dashboard on port {port}"}


def panels_dir():
    """Where local panels announce themselves: one <app>.json each, written by the panel while it runs, with
    app, name, version, url (on 127.0.0.1 or localhost) and pid. The dashboard links to the url; it runs nothing."""
    return os.path.join(chief_home(), "panels")


def read_panels(skip=DASHBOARD_APP):
    """The panels running beside this dashboard. A file counts only when this user owns it, no one else can write
    it, its process is alive and its url is local; anything else is ignored."""
    panels = []
    for path in sorted(glob.glob(os.path.join(panels_dir(), "*.json"))):
        try:
            stat = os.stat(path)
        except OSError:
            continue
        if stat.st_uid != os.getuid() or stat.st_mode & 0o022:
            continue
        panel = read_json(path)
        if not isinstance(panel, dict) or not isinstance(panel.get("app"), str) or not PANEL_APP.match(panel["app"]):
            continue
        if panel["app"] == skip or not process_alive(panel.get("pid")):
            continue
        url = panel.get("url")
        if not isinstance(url, str) or LOCAL_URL.fullmatch(url) is None:
            continue
        panels.append({"app": panel["app"], "name": str(panel.get("name") or panel["app"])[:80],
                       "version": str(panel.get("version") or "")[:40], "url": url})
    return panels


def recovery_command():
    """The command that starts this dashboard, with this script's real path, safe to paste into a shell."""
    return f"python3 {shlex.quote(str(Path(__file__).resolve()))} dashboard"


def dashboard_log():
    return os.path.join(chief_home(), "dashboard.log")


def ensure_dashboard(port=None, wait=8):
    """Make sure the shared dashboard answers on the port: join it, replace an older one, or start one.

    Runs register through their pointer files, so a running dashboard needs no call to pick them
    up. Returns {"url", "server": running|started|replaced|failed, "detail"?}; never raises."""
    port = port or DEFAULT_PORT
    url = f"http://127.0.0.1:{port}/"
    if os.environ.get("CHIEF_DASHBOARD", "").lower() in ("off", "0", "no"):
        return {"url": url, "server": "off"}
    try:
        health = dashboard_health(port)
        if dashboard_current(health):
            return {"url": url, "server": "running"}
        replaced = False
        if not health and not port_free(port) and dashboard_listening(port):
            answered = False
            for _ in range(2):  # a dashboard in the middle of a build answers late; a slow answer is no reason to kill it
                answered, health = dashboard_probe(port, timeout=HEALTH_RETRY_SECONDS)
                if answered:
                    break
            if dashboard_current(health):
                return {"url": url, "server": "running"}
            if not answered:
                return {"url": url, "server": "running",
                        "detail": f"busy: the dashboard on port {port} did not answer within {HEALTH_RETRY_SECONDS} s; it was left running"}
        if not port_free(port):
            if not stop_old_dashboard(port, health):
                return {"url": url, "server": "failed",
                        "detail": f"port {port} is held by something other than a chief dashboard; set CHIEF_DASHBOARD_PORT to another port"}
            replaced = True
        os.makedirs(chief_home(), exist_ok=True)
        with open(dashboard_log(), "a", encoding="utf-8") as log:
            subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), "serve", "--port", str(port),
                              "--idle-hours", str(auto_idle_hours())],
                             cwd=chief_home(), stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                             start_new_session=True)  # its own session: it outlives the chief's shell
        deadline = time.time() + wait
        while time.time() < deadline:
            if dashboard_running(port):
                return {"url": url, "server": "replaced" if replaced else "started"}
            time.sleep(0.2)
        return {"url": url, "server": "failed", "detail": f"the dashboard did not answer; see {dashboard_log()}"}
    except Exception as error:  # the run goes on without a dashboard
        return {"url": url, "server": "failed", "detail": str(error)}


def board_index(board):
    """The board with each agent cut to INDEX_AGENT_KEYS: enough for the cards and the stage. /run.json serves a
    run's whole card when its score opens."""
    return {**board, "runs": [{**card, "agents": [{key: agent[key] for key in INDEX_AGENT_KEYS if key in agent}
                                                   for agent in card.get("agents") or []]} for card in board.get("runs") or []]}


def board_page(index, query="", limit=0, offset=0, repo=""):
    """The runs of a board index from one checkout (repo, or all) that match every word of the query (title, repo,
    run id, key, source, chat title or start date), `limit` of them from `offset` (0: all). "total" is how many match."""
    runs = [card for card in index.get("runs") or [] if not repo or card.get("repo") == repo]
    words = query.lower().split()
    if words:
        fields = ("title", "repo", "id", "key", "source", "chat_title", "started")

        def text(card):
            started = parse_time(card.get("started"))
            day = datetime.fromtimestamp(started) if started else None  # as the page shows it: "18 Dec", local time
            return " ".join([str(card.get(field) or "") for field in fields] + ([f"{day.day} {day:%b %Y}"] if day else [])).lower()
        runs = [card for card in runs if all(word in text(card) for word in words)]
    total = len(runs)
    offset = max(offset, 0)
    runs = runs[offset: offset + limit] if limit > 0 else runs[offset:]
    return {**index, "runs": runs, "total": total, "query": query, "offset": offset, "limit": limit}


def public_card(card):
    """A card as the page reads it: no private bookkeeping (_spend, the transcript path), has_transcript instead."""
    card = dict(card)
    agents = []
    for agent in card.get("agents") or []:
        agent = {key: value for key, value in agent.items() if not key.startswith("_")}
        agent.setdefault("has_transcript", False)
        agents.append(agent)
    for agent, raw in zip(agents, card.get("agents") or []):
        if "_transcript" in raw:
            agent["has_transcript"] = bool(raw["_transcript"])
    card["agents"] = agents
    return card


def etag_of(value):
    return '"' + hashlib.sha1(json.dumps(value, sort_keys=True).encode("utf-8")).hexdigest() + '"'


class Collector:
    """Builds the board in the background, so a request serves the last build and never parses a transcript.

    The active view is rebuilt every COLLECT_SECONDS; the archived view only while a page has asked for it lately.
    Each result carries an ETag over everything but its timestamp, so an unchanged board answers 304. The outcome
    of the last build is kept for /health. Every `tidy_every` seconds it calls tidy(), which prunes the store."""

    def __init__(self, build, interval=COLLECT_SECONDS, saved=None, save=None, tidy=None, tidy_every=PRUNE_SECONDS):
        self.build, self.interval, self.save = build, interval, save
        self.tidy, self.tidy_every, self.tidied_at = tidy, tidy_every, None
        self.results = dict(saved or {})  # view -> {"body", "etag"}
        self.asked = {}
        self.last = None
        self.begun = self.finished = 0
        self.kicked = False
        self.saved_at = time.monotonic()
        self.cond = threading.Condition()

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()
        return self

    def run(self):
        while True:
            self.cycle()
            if self.tidy and (self.tidied_at is None or time.monotonic() - self.tidied_at > self.tidy_every):
                self.tidied_at = time.monotonic()
                try:
                    self.tidy()
                except Exception as error:
                    report_error("pruning the store", error)
            with self.cond:
                if not self.kicked:
                    self.cond.wait(self.interval)
                self.kicked = False

    def cycle(self):
        with self.cond:
            self.begun += 1
            number = self.begun
            recent = [view for view, at in self.asked.items()
                      if view != "active" and time.monotonic() - at < ARCHIVED_INTEREST_SECONDS]
        for view in ["active"] + recent:
            self.refresh(view)
        with self.cond:
            self.finished = number
            self.cond.notify_all()

    def refresh(self, view):
        started = time.monotonic()
        try:
            board = self.build(view)
            index = board_index(board)
            etag = etag_of({**index, "generated": None})
            result = {"body": json.dumps(index), "etag": etag, "index": index,
                      "cards": {card["key"]: card for card in board.get("runs") or [] if card.get("key")}}
        except Exception as error:
            report_error(f"building the {view} board", error)
            self.last = {"ok": False, "seconds": round(time.monotonic() - started, 2), "at": now_iso(), "error": error_text(error)}
            return
        self.last = {"ok": True, "seconds": round(time.monotonic() - started, 2), "at": now_iso(), "error": None}
        with self.cond:
            changed = (self.results.get(view) or {}).get("etag") != etag
            self.results[view] = result
        if view == "active" and changed and self.save and time.monotonic() - self.saved_at > SAVE_BOARD_SECONDS:
            self.saved_at = time.monotonic()
            try:
                self.save({"body": result["body"], "etag": result["etag"]})
            except Exception as error:
                report_error("saving the board", error)

    def get(self, view, wait=BOARD_WAIT_SECONDS):
        """The last build of a view; when there is none yet, ask for one and wait up to `wait` seconds."""
        with self.cond:
            self.asked[view] = time.monotonic()
            if view not in self.results:
                need = self.begun + 1
                self.kicked = True
                self.cond.notify_all()
                deadline = time.monotonic() + wait
                while view not in self.results and self.finished < need and time.monotonic() < deadline:
                    self.cond.wait(deadline - time.monotonic())
            return self.results.get(view)

    def card(self, key):
        """A run's whole card from the last build of either view, or None."""
        with self.cond:
            results = list(self.results.values())
        for result in results:
            card = (result.get("cards") or {}).get(key)
            if card:
                return card
        return None

    def failing(self):
        """The last build's error, or None when it worked."""
        return self.last["error"] if self.last and not self.last["ok"] else None

    def kick(self, wait=0):
        """Start a build now; with wait, return once a build that started after this call has finished."""
        with self.cond:
            need = self.begun + 1
            self.kicked = True
            self.cond.notify_all()
            deadline = time.monotonic() + wait
            while wait and self.finished < need and time.monotonic() < deadline:
                self.cond.wait(deadline - time.monotonic())


def serve(repo, port, refresh_minutes=5, days=DEFAULT_DAYS, idle_hours=0):
    url = f"http://127.0.0.1:{port}/"
    token = secrets.token_urlsafe(24)  # in the page, and required on every write: a page from another server or start cannot write
    started_at, sources = now_iso(), source_stamps()
    stale_check = {"at": 0.0, "stale": False}

    def stale():
        """Whether this dashboard's own code changed on disk since it started; checked at most every 5 s."""
        if time.time() - stale_check["at"] > 5:
            stale_check.update(at=time.time(), stale=source_stamps() != sources)
        return stale_check["stale"]
    if repo:
        register_checkout(repo)
    git_cache = {}
    last_request = {"at": time.time()}

    def cached_git(path):
        at, value = git_cache.get(path, (0, None))
        if time.time() - at > 15:
            value = git_state(path)
            git_cache[path] = (time.time(), value)
        return value

    store = board_store()
    try:
        saved = {"active": json.loads(store.meta("board:active") or "null")} if store.meta("board:active") else {}
    except ValueError:
        saved = {}
    collector = Collector(lambda view: build_board(repo, days=days, git=cached_git, archived=view == "archived"),
                          saved=saved, save=lambda result: store.set_meta("board:active", json.dumps(result)),
                          tidy=lambda: prune_store(store, repo, days))

    class Handler(http.server.BaseHTTPRequestHandler):
        timeout = REQUEST_TIMEOUT_SECONDS  # a client that sends nothing, or reads nothing, does not hold a thread

        def handle(self):
            try:
                super().handle()
            except (BrokenPipeError, ConnectionResetError, TimeoutError):
                pass  # the page went away, gave up on a slow answer, or sent nothing in time; nothing to tell it

        def failed(self, error):
            """Answer an error the handler did not expect, instead of dropping the connection."""
            report_error(f"request {self.command} {urllib.parse.urlparse(self.path).path}", error)
            try:
                self.send(500, json.dumps({"error": error_text(error)}), "application/json")
            except OSError:
                pass

        def do_GET(self):
            try:
                self.get()
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as error:
                self.failed(error)

        def do_POST(self):
            try:
                self.post()
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as error:
                self.failed(error)

        def send(self, status, body, content_type, headers=()):
            data = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Cache-Control", "no-store")
            for name, value in headers:
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def get(self):
            url = urllib.parse.urlparse(self.path)
            data = url.path in ("/board.json", "/run.json", "/panels.json", "/file", "/transcript")
            if not request_allowed(self, data):
                if not host_allowed(self):
                    body = f"Open the dashboard at http://127.0.0.1:{self.server.server_port}/ — this host name is not allowed."
                else:
                    body = "This page is out of date — reload it."
                return self.send(403, body, "text/plain; charset=utf-8")
            if url.path != "/health":
                last_request["at"] = time.time()
            if url.path in ("/", "/index.html"):
                return self.send(200, dashboard_page(token), "text/html; charset=utf-8")
            if url.path.startswith("/fonts/") and url.path[len("/fonts/"):] in FONTS:
                try:
                    data = FONTS[url.path[len("/fonts/"):]].read_bytes()
                except OSError:
                    return self.send(404, "not found", "text/plain; charset=utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "font/woff2")
                self.send_header("Cache-Control", "max-age=86400")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return None
            if url.path == "/health":
                active_board = (collector.results.get("active") or {}).get("index")
                return self.send(200, json.dumps({"app": DASHBOARD_APP, "version": DASHBOARD_VERSION, "pid": os.getpid(), "port": port,
                                                  "started": started_at, "stale": stale(),
                                                  "runs": len(active_board["runs"]) if active_board else None,
                                                  "last_build": collector.last, "store_bytes": store.size()}), "application/json")
            if url.path == "/board.json":
                query = urllib.parse.parse_qs(url.query)
                archived = query.get("view") == ["archived"]
                result = collector.get("archived" if archived else "active")
                if not result and collector.failing():
                    return self.send(500, json.dumps({"error": collector.failing()}), "application/json")
                if not result:
                    return self.send(503, json.dumps({"error": "the board is still being built; the first build after an update reads every recent transcript once"}),
                                     "application/json")
                body, etag = result["body"], result["etag"]
                paging = {name: (query.get(name) or [""])[0] for name in ("q", "limit", "offset", "repo")}
                if any(paging.values()):  # a search or a page of the archive: cut from the last build, never rebuilt
                    try:
                        limit, offset = int(paging["limit"] or 0), int(paging["offset"] or 0)
                    except ValueError:
                        return self.send(400, json.dumps({"error": "limit and offset are numbers"}), "application/json")
                    page = board_page(result.get("index") or json.loads(body), paging["q"][:200], limit, offset, paging["repo"])
                    body, etag = json.dumps(page), etag_of([etag, paging["q"][:200], limit, offset, paging["repo"]])
                headers = [("ETag", etag)] + ([("X-Board-Error", collector.failing()[:300])] if collector.failing() else [])
                if self.headers.get("If-None-Match") == etag:
                    return self.send(304, "", "application/json", headers)
                return self.send(200, body, "application/json", headers)
            if url.path == "/panels.json":
                return self.send(200, json.dumps(read_panels()), "application/json")
            if url.path == "/run.json":
                key = (urllib.parse.parse_qs(url.query).get("key") or [""])[0]
                card = collector.card(key)
                if card is None:
                    saved = store.card(key) if key else None
                    card = public_card(saved) if saved else None
                if card is None:
                    return self.send(404, json.dumps({"error": f"no run {key}"}), "application/json")
                etag = etag_of(card)
                if self.headers.get("If-None-Match") == etag:
                    return self.send(304, "", "application/json", [("ETag", etag)])
                return self.send(200, json.dumps(card), "application/json", [("ETag", etag)])
            if url.path == "/file":
                query = urllib.parse.parse_qs(url.query)
                run = find_run(list_runs(repo), (query.get("run") or [""])[0])
                path = resolve_file(run, (query.get("name") or [""])[0])
                if not path:
                    return self.send(404, "not found", "text/plain; charset=utf-8")
                with open(path, encoding="utf-8", errors="replace") as handle:
                    return self.send(200, handle.read(), "text/plain; charset=utf-8")
            if url.path == "/transcript":
                query = urllib.parse.parse_qs(url.query)
                run = find_run(list_runs(repo), (query.get("run") or [""])[0])
                path = resolve_transcript(run, (query.get("agent") or [""])[0])
                if not path:
                    return self.send(404, "not found", "text/plain; charset=utf-8")
                try:
                    text = render_transcript(path)
                except OSError:
                    return self.send(404, "not found", "text/plain; charset=utf-8")
                return self.send(200, text, "text/plain; charset=utf-8")
            return self.send(404, "not found", "text/plain; charset=utf-8")

        def post(self):
            # Only the dashboard page sends this header; a page on another site cannot add it without a
            # CORS preflight, which this server never answers.
            url = urllib.parse.urlparse(self.path)
            port = self.server.server_port
            origin = self.headers.get("Origin")
            if (not host_allowed(self) or (origin is not None and origin not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"))
                    or url.path not in ("/archive", "/open-chat") or self.headers.get("X-Chief-Dashboard") != "1"):
                return self.send(403, "forbidden", "text/plain; charset=utf-8")
            if not secrets.compare_digest(self.headers.get("X-Chief-Token") or "", token):  # a page served before a restart
                return self.send(403, "This page is out of date — reload it.", "text/plain; charset=utf-8")
            last_request["at"] = time.time()
            if url.path == "/open-chat":
                if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                    return self.send(415, json.dumps({"error": "send application/json"}), "application/json")
                try:
                    length = min(int(self.headers.get("Content-Length") or 0), 65536)
                    body = json.loads(self.rfile.read(length) or b"{}")
                    key = str(body.get("key") or "")  # the only field read: never a command, folder or session id
                except (ValueError, AttributeError):
                    return self.send(415, json.dumps({"error": "the body is not a JSON object"}), "application/json")
                try:
                    status, payload = open_chat(repo, key)
                except Exception as error:  # a run record the card code cannot read must not drop the connection
                    status, payload = 500, {"error": f"{type(error).__name__}: {error}"}
                return self.send(status, json.dumps(payload), "application/json")
            try:
                length = min(int(self.headers.get("Content-Length") or 0), 65536)
                body = json.loads(self.rfile.read(length) or b"{}")
                keys = [str(key) for key in body.get("keys") or []][:200]
                changed = archive_runs(repo, keys, archived=bool(body.get("archived", True)), saved=True)
            except (ValueError, TypeError, AttributeError) as error:
                return self.send(400, json.dumps({"error": str(error)}), "application/json")
            collector.kick(wait=BOARD_WAIT_SECONDS)  # the page's next poll gets the board without these runs
            return self.send(200, json.dumps({"changed": changed}), "application/json")

        def log_message(self, *args):
            pass

    try:
        server = DashboardServer(("127.0.0.1", port), Handler)
    except OSError as error:
        if error.errno != errno.EADDRINUSE:
            raise
        if dashboard_running(port):
            print(f"Agent runs dashboard already running for every repo: {url}")
            return
        raise RuntimeError(f"port {port} is taken by something that is not a current chief dashboard (an older one"
                           " shows fewer runs): `chief-run.py dashboard` replaces an older one; otherwise pass --port")
    collector.start()
    record_path = dashboard_record_path()
    try:
        write_private_json(record_path, {"app": DASHBOARD_APP, "pid": os.getpid(), "port": port, "version": DASHBOARD_VERSION,
                                         "started": started_at, "script": str(Path(__file__).resolve())})
    except OSError as error:
        report_error("writing the dashboard record", error)
    panel_path = os.path.join(panels_dir(), f"{DASHBOARD_APP}.json")
    try:  # so the memory panel can link back here, as this one links to it
        write_private_json(panel_path, {"app": DASHBOARD_APP, "name": "Agent runs", "version": str(DASHBOARD_VERSION),
                                        "url": url, "pid": os.getpid()})
    except OSError as error:
        report_error("announcing the dashboard in the panels folder", error)

    def exit_when_stale_and_idle():
        while True:
            time.sleep(30)
            if stale() and time.time() - last_request["at"] > STALE_IDLE_SECONDS:
                server.shutdown()  # the next chief run starts the updated one
                return
    threading.Thread(target=exit_when_stale_and_idle, daemon=True).start()
    if refresh_minutes > 0:
        threading.Thread(target=refresh_usage_forever, args=(refresh_minutes,), daemon=True).start()
    if idle_hours > 0:
        def stop_when_idle():
            while time.time() - last_request["at"] < idle_hours * 3600:
                time.sleep(min(60, idle_hours * 3600 / 4))
            server.shutdown()  # the next chief run starts it again
        threading.Thread(target=stop_when_idle, daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=server.shutdown, daemon=True).start())
    print(f"Agent runs dashboard for every repo on this machine: {url}  (Ctrl-C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        remove_own_record(record_path)
        remove_own_record(panel_path)


# ---- command line -------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    start = commands.add_parser("start", help="create a run from the task text on stdin, a file or an issue")
    start.add_argument("--title")
    source = start.add_mutually_exclusive_group()
    source.add_argument("--file", help="read the task from this file")
    source.add_argument("--issue", help="import a GitHub or GitLab issue: number or URL")
    phase = commands.add_parser("phase", help="record the phase the run enters")
    phase.add_argument("run")
    phase.add_argument("phase", choices=PHASES)
    phase.add_argument("--plan", help="the plan file, relative to the repo")
    phase.add_argument("--workspace", help="the plan workspace holding progress.md and handoff.md")
    summary = commands.add_parser("summary", help="the cost table for the report")
    summary.add_argument("run")
    stalled = commands.add_parser("stalled", help="the run's Claude agents silent too long: check (20 min) or stop (30 min);"
                                  " the numbers come from <chief home>/settings.json")
    stalled.add_argument("run")
    attempts = commands.add_parser("attempts", help="each task's implement and fix spawns, counted by the spawn hook;"
                                   " --reset <task> clears one after the user agrees to more")
    attempts.add_argument("run")
    attempts.add_argument("--reset", metavar="TASK")
    commands.add_parser("register", help="add this checkout's existing runs to the shared dashboard")
    archive_command = commands.add_parser("archive", help="hide runs from the dashboard, or bring them back")
    archive_command.add_argument("runs", nargs="*", help="run ids or dashboard keys")
    archive_command.add_argument("--done", action="store_true", help="every finished run on this machine; use it on its own, without run names")
    archive_command.add_argument("--restore", action="store_true", help="bring the runs back instead")
    board_command = commands.add_parser("board", help="print the dashboard data")
    serve_command = commands.add_parser("serve", help="serve the dashboard for every repo on 127.0.0.1")
    serve_command.add_argument("--port", type=int, default=DEFAULT_PORT)
    serve_command.add_argument("--idle-hours", type=float, default=0,
                               help="exit after this many hours with no page open; 0 never")
    dashboard_command = commands.add_parser("dashboard", help="start the shared dashboard in the background or join the running one;"
                                            " status reports it, stop stops it")
    dashboard_command.add_argument("action", nargs="?", choices=("start", "status", "stop"), default="start")
    for command in (board_command, serve_command):
        command.add_argument("--days", type=int, default=DEFAULT_DAYS,
                             help="leave out runs that ended more than this many days ago; 0 keeps all")
    serve_command.add_argument("--refresh-usage", type=int, default=5, metavar="MINUTES",
                               help="refresh both accounts' usage this often for the gauges; 0 turns it off")
    args = parser.parse_args()

    repo = git_toplevel()
    if not repo and args.command not in ("board", "serve", "dashboard", "archive"):
        print("chief-run: run it inside the project's git repository", file=sys.stderr)
        return 2
    try:
        if args.command == "start":
            if args.issue:
                title, text, origin = import_issue(repo, args.issue)
            elif args.file:
                with open(args.file, encoding="utf-8") as handle:
                    title, text, origin = None, handle.read(), f"file {args.file}"
            else:
                title, text, origin = None, sys.stdin.read(), "chat"
            run_dir = start_run(repo, text, title=args.title or title, source=origin)
            key = run_key(repo, os.path.basename(run_dir))
            server = ensure_dashboard()
            print(json.dumps({"run": run_dir, "id": os.path.basename(run_dir), "key": key,
                              "dashboard": f"{server['url']}?run={urllib.parse.quote(key)}",
                              "dashboard_server": server["server"], **({"dashboard_detail": server["detail"]} if "detail" in server else {}),
                              "tag": f"Run: {run_dir}   Task: <id>   Role: <role>"}))
        elif args.command in ("phase", "summary", "stalled", "attempts"):
            run_dir = resolve_run(repo, args.run)
            if not run_dir:
                raise ValueError(f"no run {args.run} under {runs_root(repo)}")
            if args.command == "phase":
                register_run(run_dir, repo)  # a run from before the registry joins the shared dashboard
                state = set_phase(run_dir, args.phase, plan=args.plan, workspace=args.workspace)
                result = {"id": state["id"], "phase": state["phase"]}
                if args.phase != "done":  # a resumed session, or a dashboard that went idle, comes back
                    server = ensure_dashboard()
                    result.update(dashboard=f"{server['url']}?run={urllib.parse.quote(run_key(repo, state['id']))}",
                                  dashboard_server=server["server"], **({"dashboard_detail": server["detail"]} if "detail" in server else {}))
                print(json.dumps(result))
            elif args.command == "attempts":
                print(json.dumps(task_attempts(run_dir, reset=args.reset)))
            elif args.command == "stalled":
                run = read_run(os.path.normpath(run_dir), repo)
                numbers = settings()
                print(json.dumps({"stalled": stalled_agents(build_cards([run])[0]["agents"], numbers=numbers),
                                  "check_minutes": numbers["agent_check_minutes"], "stop_minutes": numbers["agent_stop_minutes"]}))
            else:
                print(summary_markdown(repo, run_dir))
        elif args.command == "archive":
            keys = list(args.runs)
            if args.done and keys:
                raise ValueError("--done archives every finished run; run it on its own, without run names")
            if args.done:
                keys += [run["key"] for run in list_runs(repo) if run.get("phase") == "done" and not run.get("archived")]
            if not keys:
                raise ValueError("name the runs to archive, or pass --done")
            changed = archive_runs(repo, keys, archived=not args.restore)
            print(json.dumps({"restored" if args.restore else "archived": changed}))
        elif args.command == "register":
            print(json.dumps({"registered": register_checkout(repo), "registry": registry_dir()}))
        elif args.command == "board":
            board = build_board(repo, days=args.days or None)
            print(json.dumps(board))
        elif args.command == "dashboard" and args.action == "status":
            print(json.dumps(dashboard_status()))
        elif args.command == "dashboard" and args.action == "stop":
            print(json.dumps(stop_dashboard()))
        elif args.command == "dashboard":
            if repo:
                register_checkout(repo)
            result = ensure_dashboard()
            health = dashboard_health(DEFAULT_PORT) if result["server"] in ("running", "started", "replaced") else None
            last = (health or {}).get("last_build")
            if last and not last.get("ok"):  # it answers, but the board itself fails to build
                result.update(board="failing", board_error=last.get("error"))
            print(json.dumps(result))
        else:
            serve(repo, args.port, args.refresh_usage, days=args.days or None, idle_hours=args.idle_hours)
    except (ValueError, RuntimeError, OSError) as error:
        print(f"chief-run: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
