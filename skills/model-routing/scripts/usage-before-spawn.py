#!/usr/bin/env python3
"""Claude Code PreToolUse hook: before a Claude agent or a Codex job is spawned, add the
current usage of both accounts and the routing pick to the orchestrator's context.

It never blocks a spawn over usage; some jobs need one provider's model or capability. With
--require-lean-agents it does block one thing: a Claude spawn without a lean agent type (none, or
general-purpose), which would load every skill, MCP tool and connector into the worker. The denial
names maestro's worker, reviewer and scout agents instead. With --require-model it also blocks a
Claude spawn without a model (a fork excepted, which always runs on the session's model): an omitted
model silently inherits the session's, usually the most expensive one.

Register it once per project in .claude/settings.json under "hooks" (adjust the path for a
global install in ~/.claude/skills):

  "PreToolUse": [
    {"matcher": "Agent|Task", "hooks": [{"type": "command", "timeout": 75,
      "command": "python3 -B \"$CLAUDE_PROJECT_DIR/.claude/skills/model-routing/scripts/usage-before-spawn.py\""}]},
    {"matcher": "Bash", "hooks": [{"type": "command", "timeout": 75, "if": "Bash(*run-codex-job.py*)",
      "command": "python3 -B \"$CLAUDE_PROJECT_DIR/.claude/skills/model-routing/scripts/usage-before-spawn.py\""}]}
  ]

The maestro plugin registers it itself (hooks/claude-code.json) with --during-chief-run: it then
stays silent unless a chief run is active in the session's repository (the chief-run marker
that git-check.py --start-run creates), so ordinary sessions never wait on a usage read. The
plugin also passes --require-lean-agents, since it ships those agents, and --require-model; a
project install passes neither.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CACHE_SECONDS = 120
CODEX_JOB_LAUNCH = re.compile(
    r"(?:python3?(?:\s+-(?![cm]\b)\S+)*\s+|(?:^|[;&|\n])\s*)"
    r"(?:\"[^\"\n]*|'[^'\n]*|[^\s\"';&|]*)run-codex-job\.py"
)
CODEX_MODEL_FLAG = re.compile(r"--model[ =](\S+)")
HEAVY_AGENT_TYPES = ("", "general-purpose")
LEAN_AGENTS = "maestro:worker (build, fix, plan, git), maestro:reviewer (read-only review) or maestro:scout (research)"


def load_usage_check():
    path = Path(__file__).resolve().parent / "check-account-usage.py"
    spec = importlib.util.spec_from_file_location("check_account_usage", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def describe_spawn(hook_input):
    """(provider, model) for a spawn, or None when the tool call spawns nothing."""
    tool_input = hook_input.get("tool_input") or {}
    if hook_input.get("tool_name") in ("Agent", "Task"):
        return "claude", tool_input.get("model") or "default"
    command = tool_input.get("command") or ""
    if hook_input.get("tool_name") == "Bash" and CODEX_JOB_LAUNCH.search(command):
        model = CODEX_MODEL_FLAG.search(command)
        return "chatgpt", model.group(1) if model else "default"
    return None


def format_reading(name, reading):
    if not reading or reading.get("5h") is None:
        return f"{name} unreadable"
    blocked = " (blocked)" if reading.get("blocked") else ""
    return f"{name} 5h {reading['5h']:g}% / week {reading.get('week', 0):g}%{blocked}"


def usage_note(readings, pick, why, spawn):
    provider, model = spawn
    accounts = ", ".join(format_reading(name, reading) for name, reading in readings.items())
    if provider == pick:
        fit = "matches the pick"
    else:
        fit = "differs from the pick, which is fine when the user asked for it or the job needs this provider's model or capability"
    return f"Usage before this spawn: {accounts}. Routing: pick {pick} ({why}). This spawn runs on {provider} ({model}) and {fit}."


def chief_run_active(cwd):
    """True when the repository at cwd holds the chief-run marker; False outside git."""
    try:
        completed = subprocess.run(
            ["git", "-C", cwd or ".", "rev-parse", "--git-path", "chief-run"],
            capture_output=True, text=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if completed.returncode != 0:
        return False
    return os.path.exists(os.path.join(cwd or ".", completed.stdout.strip()))


def heavy_agent_spawn(hook_input):
    """True for an Agent spawn that would run as general-purpose: no subagent_type, or that one."""
    if hook_input.get("tool_name") not in ("Agent", "Task"):
        return False
    agent_type = (hook_input.get("tool_input") or {}).get("subagent_type") or ""
    return agent_type.strip() in HEAVY_AGENT_TYPES


def modelless_agent_spawn(hook_input):
    """True for an Agent spawn that names no model, so it would inherit the session's; forks always do."""
    if hook_input.get("tool_name") not in ("Agent", "Task"):
        return False
    tool_input = hook_input.get("tool_input") or {}
    if (tool_input.get("subagent_type") or "").strip() == "fork":
        return False
    return not (tool_input.get("model") or "").strip()


def modelless_agent_reason():
    return ("During a chief run, every agent spawn names its model: without one it inherits this session's model, "
            "usually the most expensive. Spawn again with the model pick-tier.py prints for the role; keep the brief "
            "and the agent type.")


def deny_output(reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def heavy_agent_reason():
    return (f"During a chief run, spawn {LEAN_AGENTS} instead of general-purpose: a general-purpose agent loads "
            "every skill, MCP tool and connector, several times the start-up context. Keep the brief and the model; "
            "pick-tier.py prints the agent for each role.")


def hook_output(note):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": note}}


def main():
    try:
        hook_input = json.load(sys.stdin)
        spawn = describe_spawn(hook_input)
        if spawn is None:
            return 0
        if "--during-chief-run" in sys.argv[1:] and not chief_run_active(hook_input.get("cwd")):
            return 0
        if "--require-lean-agents" in sys.argv[1:] and heavy_agent_spawn(hook_input):
            print(json.dumps(deny_output(heavy_agent_reason())))
            return 0
        if "--require-model" in sys.argv[1:] and modelless_agent_spawn(hook_input):
            print(json.dumps(deny_output(modelless_agent_reason())))
            return 0
        usage = load_usage_check()
        readings = usage.read_usage(CACHE_SECONDS)
        pick, why = usage.pick_provider(readings, "claude")
        print(json.dumps(hook_output(usage_note(readings, pick, why, spawn))))
    except Exception as error:
        print(f"usage check before spawn failed: {error}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
