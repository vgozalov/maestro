# Handoff: factory defaults

Run: `20261203-0221-adopt-talk-s-agentic-factory-defaults` (paused 2026-12-20, at approval)
Plan: `docs/plans/2026-12-03-factory-defaults.md`, revision 6

## State

- Revision 6 is written and waiting for the owner's approval. Nothing is built.
- Revision 5 passed a fix check on all eight findings from the revision 4 review. Revision 6 was not reviewed: it applies the reviewer's own fix for the one HIGH problem revision 5 introduced.
- 9 tasks in 4 waves: Task 1; then Tasks 2–6 and 9 in parallel; then Task 7 (integration); then Task 8 (final verification, run sandboxed). No two tasks in a wave own the same file.
- The plan's file:line references were checked against `main` on 2026-12-03. If `main` has moved since, have a tier-1 worker re-check them before building.

## Decisions the owner approved

- Round 2 findings 1–9, as given in the resume prompt of 2026-12-03, and the two chief additions: re-pin only at approval or paused, and a warning for file-based Codex logins.
- Security design follows the source talk: the config pin is a tripwire, not a boundary; CI is the authority; deny rules only for what cannot be undone.
- Hook runtime lives in `.claude/hooks/maestro/`, which the sandbox write-protects (`.claude/maestro/` is not protected).
- TaskCompleted hook dropped; SubagentStop only.
- Sandbox settings go to `.claude/settings.local.json` by default; `--commit-sandbox` commits them.
- The gate runs in the background, prints one line on a pass, and records "interrupted" if killed.
- The dashboard keeps working under the sandbox (local binding on macOS; on Linux the owner runs `serve`).
- The exempted Codex launcher lives in `~/.claude/maestro/`, outside every checkout; `--codex-exempt` is an explicit choice that defaults to no; a changed launcher or hook script is reported as "modified", distinct from "outdated".
- `--allow-write <path>` lets a later feature (the AvenoxBeyin memory home) add a sandbox write folder.

## Writer departures to confirm at approval

- `--no-codex-exempt` removed (no is the default).
- `--sandbox-dashboard` removed; local binding is part of `--sandbox` on macOS.
- `--allow-write` refuses wildcards and folders that contain a denied path.
- New `runtime-hashes.json`, updated by a script at each release, tells "outdated" from "modified".
- Task 3 also owns `test_chief_run.py`.
- A hook that cannot get the per-checkout lock before its deadline exits 0 with a note.

## Open until Task 8's manual runs

- Keychain access, SSH push, SSH commit signing and `gh` inside the sandbox.
- Whether `~/.claude/maestro/` is write-protected for sandboxed commands, and whether an exempt Codex job can write it (both are probes that must report "denied").

## Known remaining exposure

An exempt Codex job can still change the committed hook scripts in the checkout. The full fix (exempt Codex jobs in a linked worktree) is deferred to the provider-settings and cloud feature.

## Order with the other plans

1. This plan lands first.
2. Cloud mode: `docs/plans/2026-12-03-cloud-mode-handoff.md` (no plan yet).
3. AvenoxBeyin memory port: draft PR #20, `docs/plans/2026-12-02-avenoxbeyin-memory-port.md`. It shares files with this plan: `chief-run.py` and its tests, `INSTALL.md`, `tests/plugin.test.sh`, `hooks/claude-code.json`.

## Resume

```
/maestro:chief Resume run 20261203-0221-adopt-talk-s-agentic-factory-defaults (paused at approval, plan revision 6).
Read docs/plans/2026-12-03-factory-defaults-handoff.md first. Run git-check.py --start-run, check usage, re-check the plan's line references if main moved since 2026-12-03, then bring revision 6 to me for approval.
```
