#!/usr/bin/env python3
"""The tier, models, effort and agent type for one job, from its role: the routing table as code.

  pick-tier.py --role <role> --ceiling <your model> [--flags N] [--spec-cannot-tighten]
               [--substantial] [--design-flaw] [--author-tier N]

Prints one line of JSON: tier, claude and chatgpt model, effort, agent (the Claude subagent type to
spawn), why, and needs_higher_tier when the role's tier is above your ceiling (say so to the user,
never run it silently). Which role a job is, and how many of the five questions it flags, stay the
orchestrator's judgement; everything after that is this table.

Ceiling: your own model. sonnet/sol allows tiers 1-2, opus/astra 1-3, fable 1-4. "top" means the
highest tier the ceiling permits, capped at 3; tier 4 is never picked here (it needs a stated reason
after tier 3 failed).
"""
import argparse
import json
import sys

MODELS = {
    1: ("haiku", "gpt-6-luna"),
    2: ("sonnet", "gpt-6.1-sol"),
    3: ("opus", "gpt-6-astra"),
    4: ("fable", None),
}
CEILINGS = {"haiku": 1, "luna": 1, "sonnet": 2, "sol": 2, "opus": 3, "astra": 3, "fable": 4}
TOP = "top"

# role: (tier or TOP, agent, effort, why)
ROLES = {
    "narrow-research": (1, "maestro:scout", "medium", "narrow research, git state, commands, logs, environment"),
    "web-research": (2, "maestro:scout", "medium", "web research"),
    "broad-research": (TOP, "maestro:scout", "medium", "broad research, root cause or design options"),
    "plan-settled": (2, "maestro:worker", "medium", "plan writer, design settled by the user"),
    "plan-design": (TOP, "maestro:worker", "medium", "plan writer, the plan decides the design"),
    "plan-review": (2, "maestro:reviewer", "high", "plan reviewer, routine plan: one agent, both lenses"),
    "implement": (None, "maestro:worker", "medium", ""),
    "task-review": (None, "maestro:reviewer", "medium", "per-task review: implementer's tier, minimum 2"),
    "branch-review": (TOP, "maestro:reviewer", "high", "whole-branch review"),
    "fix-check": (None, "maestro:reviewer", "medium", "fix check: the repairer's tier, minimum 2"),
    "bug-fix": (2, "maestro:worker", "medium", "bug fixer"),
    "mechanical-fix": (1, "maestro:worker", "medium", "mechanical fixer, exact edit written out"),
    "failing-check": (2, "maestro:worker", "medium", "failing test or build"),
    "triage": (TOP, "maestro:reviewer", "medium", "triage of conflicting findings"),
    "git": (1, "maestro:worker", "medium", "git steward"),
}


def ceiling_tier(model):
    name = (model or "").lower()
    for key, tier in CEILINGS.items():
        if key in name:
            return tier
    raise ValueError(f"unknown ceiling model {model!r}; use one of {', '.join(CEILINGS)}")


def pick(role, ceiling, flags=0, spec_cannot_tighten=False, substantial=False, design_flaw=False, author_tier=None):
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}; use one of {', '.join(ROLES)}")
    tier, agent, effort, why = ROLES[role]
    cap = ceiling_tier(ceiling)
    top = min(cap, 3)
    notes = []
    if role == "implement":
        if spec_cannot_tighten:
            tier, why = TOP, "implementer, flags a tighter spec cannot remove; review it at top"
        elif flags <= 0:
            tier, why = 1, "implementer, all five questions clean"
        else:
            tier, why = 2, "implementer, local decisions remain"
            if flags >= 3:
                notes.append("three or more flags: send it back to the plan writer to tighten the spec before building")
    elif role in ("task-review", "fix-check"):
        tier = max(2, author_tier or 2)
    elif role == "plan-review" and substantial:
        tier, why = TOP, "plan reviewer, substantial plan: one agent"
        if top < 3:
            notes.append("on a sonnet ceiling: two tier-2 agents with one lens each, one per provider")
    elif role == "failing-check" and design_flaw:
        tier, why = TOP, "failing test or build caused by a design flaw"
    resolved = top if tier == TOP else tier
    result = {
        "role": role,
        "tier": resolved,
        "claude": MODELS[resolved][0],
        "chatgpt": MODELS[resolved][1],
        "effort": effort,
        "agent": agent,
        "why": why,
    }
    if resolved == 3:
        result["chatgpt_effort"] = "medium"
        notes.append("tier 3 on ChatGPT: Astra at medium effort; fall back to Sol at high when Astra is limited")
    if resolved > cap:
        result["needs_higher_tier"] = True
        notes.append(f"tier {resolved} is above your ceiling (tier {cap}): tell the user it needs a higher tier")
    if notes:
        result["notes"] = notes
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--role", required=True, choices=sorted(ROLES))
    parser.add_argument("--ceiling", required=True, help="your own model: haiku, sonnet, opus, fable, luna, sol or astra")
    parser.add_argument("--flags", type=int, default=0, help="how many of the five questions the job flags")
    parser.add_argument("--spec-cannot-tighten", action="store_true", help="implementer flags no tighter spec removes")
    parser.add_argument("--substantial", action="store_true", help="plan review of a substantial plan")
    parser.add_argument("--design-flaw", action="store_true", help="failing check caused by a design flaw")
    parser.add_argument("--author-tier", type=int, help="the author's tier, for task-review and fix-check")
    args = parser.parse_args(argv)
    try:
        result = pick(args.role, args.ceiling, args.flags, args.spec_cannot_tighten, args.substantial,
                      args.design_flaw, args.author_tier)
    except ValueError as error:
        print(json.dumps({"error": str(error)}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
