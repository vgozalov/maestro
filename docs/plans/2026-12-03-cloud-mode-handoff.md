# Handoff: cloud mode

Run: `20261203-1303-cloud-mode-claude-only-routing-committed` (paused; no plan written yet)
Goal: the chief runs unattended in a Claude Code cloud session, so work continues with the owner's computer off.

## Owner's decisions (2026-12-03)

- In the cloud, Claude models only (Opus, Sonnet, Fable). Cloud installs default to Claude-only.
- The owner installs maestro on their claude.ai account (claude.ai/customize/plugins); plugins installed on the laptop are not available in the cloud.
- Run state (run folder, `progress.md`, `handoff.md`) is committed to the repo, for local runs too.
- The usage check gets a cloud-tolerant fallback.
- A Claude-only setting, and a place to connect ChatGPT or other provider accounts; asked at install, possibly also a dashboard Settings page.

## Chief's recommendations, not yet confirmed

- A settings file is the source of truth: user-level, with an optional per-repo override, kept out of the pinned `.maestro.json`.
- Setup asks at install and defaults to Claude-only when Codex is not installed or the session is a cloud session.
- The dashboard gets a Settings page as the local editor and status view; it shows whether each provider is connected and the command to connect, but cannot sign in. A mockup comes before building.
- Unattended runs open a pull request and never merge to `main`; CI and branch protection are the gate. This relaxes the standing rule that nothing is pushed without the owner's answer, so it needs the owner's decision.

## Verified on 2026-12-03

- Target is a plain single-repo cloud session (claude.ai/code, mobile, Desktop, `claude --cloud`), not Projects: a repo's hooks, permission rules and env do not load in Project threads.
- The repo must be on GitHub and pushed; unpushed commits and untracked files are absent.
- Subagents with per-agent models work in cloud sessions, which draw on the same plan limits.
- Run state is lost with the machine today: `.chief/runs/` ignores itself; `progress.md` and `handoff.md` live in the git-ignored `.parallel-build/<plan>/`; pointers and cost transcripts are under the home folder.
- `check-account-usage.py` reads Claude usage with `claude -p /usage`; if that fails it returns `ask` and the chief pauses every run.
- No Claude-only switch exists; `run-codex-job.py` crashes when Codex is absent. `CHIEF_DASHBOARD=off` exists but the skill doesn't use it. The dashboard on 127.0.0.1 can't be opened from the cloud.
- No script-readable usage source in the cloud is documented.

## Settle first with a cloud trial (throwaway repo)

- Do plugin hooks run in a cloud session?
- Does a chief waiting on background subagents count as idle? (The machine pauses after a few idle minutes; a reclaimed machine doesn't restore subagents.)
- Maximum session length.
- Default permission mode and sandbox in the cloud.
- Does `claude -p /usage` work there?

## Depends on

- Factory defaults landing first (`docs/plans/2026-12-03-factory-defaults-handoff.md`). Its deferred item belongs here: exempt Codex jobs in a linked worktree.
- AvenoxBeyin memory port (draft PR #20): its memory home is a folder on the owner's computer and is never committed, so it does not exist in the cloud, and its pre-PR `check-ready` hook would block `gh pr create` there. It needs a cloud answer: its own GitHub repo, a committed copy, or memory off in the cloud.

## Resume

```
/maestro:chief Resume run 20261203-1303-cloud-mode-claude-only-routing-committed (paused before research).
Read docs/plans/2026-12-03-cloud-mode-handoff.md first. Start with the cloud trial, then the plan.
```
