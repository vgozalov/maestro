# Changelog

## 1.3.3 (2026-12-31)

### Cache heartbeat

- The main chat's prompt cache lasts about an hour. From 2026-12-14 to 12-20 the author's chats made 79 cold returns (a request that rebuilt the whole prompt after the cache had expired), about $187 at API prices.
- A Stop hook (`scripts/cache-heartbeat.py`, `"asyncRewake": true`) keeps the cache warm: after a turn on a context of over `heartbeat_min_context_tokens` (default 50000), in sessions on the 1-hour cache only, it wakes the idle chat after `heartbeat_idle_minutes` (default 50) with one line asking for a reply of `.`, and repeats that until `heartbeat_max_hours` (default 8). A SessionEnd hook (`--disarm`) stops it; the newest turn's timer replaces any older one.
- The numbers live in `~/.chief/settings.json`; `"heartbeat": false` turns it off. `~/.chief/heartbeat/audit.log` gets one line for each beat, for a beat that found the cache expired, and for each time a timer gives up (`stand_down`, `deadline`, `cap`, `off`, `parent_gone`), with the parent process chain; turns that arm nothing are not logged. Headless (`claude -p`) runs are never armed. Claude Code only: Codex gets no hooks.
- A beat turn runs the repo's own Stop hooks too, so the heartbeat leaves a `heartbeat-beat` marker in the git dir before each beat, an auto-save hook skips the turn with one extra first line (the way it skips chief runs), and `git-check.py` warns about auto-commit hooks that lack it.
- No beat can reach a chat that waits on an open question, so a PermissionRequest hook (`--question`) runs beside every `AskUserQuestion` box. If nobody has answered `heartbeat_question_minutes` (default 45) after the request that asked, it closes the box; Claude is told that this is neither an approval nor a refusal, asks the same question as plain text and ends its turn, and the beats take over. The answer is then typed instead of clicked. Same switch, context and 1-hour-cache rules as the beats; `audit.log` gets a `question_closed` line, or `question_stand_down` when the cache was already lost and the box was left open.
- `token-report.py --cold [--days N]` lists the main chat's cold returns by the gap before them (`first`, `<55m`, `55m-2h`, `2h-8h`, `>8h`) with their cost and the cost had the cache been warm, the wake cause of the `55m-8h` ones, and what the beats cost.

## 1.3.2 (2026-12-21)

### Dashboard: no stale agent rows after the store is rebuilt

- The dashboard kept each transcript's summary in memory under the store's version counter for that file. When another process rebuilt the store (an older or newer dashboard, or `chief-run.py board` after a schema change), the counters started again and the dashboard could serve the summary of an earlier state of the file until it restarted: subagents missing, or a stale status. The summaries are now keyed by what was read from the file (bytes, lines, checksum), so a rebuild never matches an old entry.
- `DASHBOARD_VERSION` is now 12, so a running dashboard is replaced.

## 1.3.1 (2026-12-21)

### Dashboard: subagents show again, and show when they finish

Claude Code 2.1.353 changed how it writes subagent transcripts, and the dashboard showed only the chief row of a run.

- A subagent's transcript can now start with another record (a queued command) before the brief. The run tag is read from the first user message, not the first line, so subagents are listed again, including a brief written after the dashboard first read the file.
- A subagent can now finish by handing its report back through a tool call, which leaves that call's result as the last record. An agent is done when its reply ended its turn or when Claude Code marked it `finished` in its `.meta.json`; the handed-back report is shown and its verdict read.
- The dashboard store's schema version is now 6, so transcripts it already read are read again (saved cards are kept), and `DASHBOARD_VERSION` is now 11, so a running dashboard is replaced.

## 1.3.0 (2026-12-21)

### Guided testing

- New skill `guided-testing`: an agent writes small scripted checks against a real service's sandbox, a person runs them in their own terminal with their own credentials, and every answer ends up in one results file the agent reads to update the spec or plan.
- The runner makes the calls, shows what to look at, asks what only a person can see, waits with a limit and resumes where it stopped, and refuses live credentials. Practice mode runs the same tests with canned replies and no credential.
- The runner is copied into the project with `install-runner.sh`, so it keeps working when the plugin updates. It needs bash 3.2 or newer; `start.sh` is sourced in zsh or bash. Re-running the installer updates the runner and leaves the project's own service file and tests alone.
- The credential is typed at a hidden prompt and never written to a file, the environment, the arguments of a process or the shell history.
- `results.md` carries every answer with its time, marks late checks, says `PARTIAL` while any row is open, and lists what needs attention.
- Page steps test a service's embedded component that stays in the page (an onboarding form, a payment element). A test declares the page in a few lines (`PAGE_<step>`: the component file, its time limit, what to do, which question fills which row) and the step calls `gt_page`. A local page on `127.0.0.1` holds the component, shows one action at a time, and its answers are saved as rows under every rule terminal answers follow. A closed page, a page out of time or a component that did not load is inconclusive, never a no. The server is `python3` standard library only, the address opens the page once (an HttpOnly cookie), and answers need that cookie and the token of the last page load, and `Host` and `Origin` are checked; a real page gets no policy header that could hide a popup or sign-in window. The page gets only a publishable key (hidden prompt, live keys refused) and a session value the runner fetches with `gt_call --session`, which is never saved. Practice shows the same page with a stand-in and loads and fetches nothing from outside `127.0.0.1`; without a terminal no browser opens.
- New `guided-tests` key in the `## Skill paths` block (default `guided-tests`); `guided-testing` asks once when it is missing.
- Tests: `tests/guided-testing*.test.sh` (page steps: `tests/guided-testing-page.test.sh`, driven over HTTP with no browser and no network).

### Faster builds: scripts for the gate and the waves, caps in code

- The gate is a script: `model-routing/scripts/run-gate.py [--base <ref>] [--run <run folder>] -- "<command>" ...` runs the project's checks without a worker agent, prints pass or fail with each failing command's last 40 lines, and lists the test files the branch changed with the assertions they lost and the skips they gained. The whole-branch review still runs: that list goes into the reviewer's brief, so green tests that were bent to pass get looked at first. The chief's gate and parallel-build's final verification task use it.
- `parallel-build/scripts/plan-waves PLAN_FILE` reads the plan's own Parallel layout and keeps it, splitting a wave only where tasks' Owns overlap, a task has no backticked Owns or owns a frozen path, a task is missing from the layout, or a wave passes four tasks. Checked against the 90 plans on the author's machine before it was wired in: 56 of 86 layouts kept as designed apart from the four-task cap, no false overlaps. Parallel-build dispatches its waves instead of one task at a time; hand-offs inside a wave and shared test resources stay the controller's check.
- Codex jobs are watched, not timed out: `run-codex-job.py` stops a job whose event log has not grown for 20 minutes, or 60 while a shell command it started is still running (`stalled`), and one still running after 6 hours (`timed_out`); a stop ends the job's whole process group. Jobs that keep working run on; 12 of 495 past jobs ran over 45 minutes and all completed.
- `chief-run.py stalled <run id>` lists the run's Claude agents silent for 20 minutes (`check`: ask for a status line) or 30 (`stop`: stop and dispatch again), leaving out agents a newer one replaced and those from an earlier session. In 550k measured silences inside working subagents, 99.9% were under 18 minutes. The chief agent gains TaskStop.
- During a chief run the spawn hook (`--cap-attempts`) counts each task's implement and fix spawns, Claude and Codex, and turns away the fourth: the chief asks the user, and `chief-run.py attempts <run id> --reset <task>` allows more.
- The numbers live in `~/.chief/settings.json` (`codex_stall_minutes`, `codex_command_stall_minutes`, `codex_max_hours`, `agent_check_minutes`, `agent_stop_minutes`, `max_attempts`); without it the defaults above apply.

### Leaner workers and a free usage report

- New agents `maestro:worker`, `maestro:reviewer` and `maestro:scout` with fixed tool lists. A `general-purpose` worker loads every skill, MCP tool and connector the account has; in a headless test the lean worker started at 4.9k tokens against 32.8k, and every later step of a worker re-reads that start.
- During a chief run the spawn hook (`usage-before-spawn.py --require-lean-agents`) turns away a `general-purpose` or untyped Agent spawn and names the lean agent to use. The parallel-build, parallel-briefs and requesting-code-review templates dispatch the lean agents.
- During a chief run the same hook (`--require-model`) turns away an Agent spawn that names no model, which would silently inherit the session's most expensive one; forks are exempt. The code-reviewer template now carries a `model:` line.
- The routing table is a script: `model-routing/scripts/pick-tier.py --role <role> --ceiling <model>` prints the tier, both providers' models, the effort and the agent type. The model-routing skill drops the table (15.6k to 12.2k characters) and parallel-build its duplicate model-selection rules.
- Workers have no Skill tool, so skills reach them as files: `pick-tier.py` prints each role's skill paths (parallel-plans for plan writers, test-driven-development for implementers unless `--tests-waived`, systematic-debugging for bug and failing-check fixers), and every brief carries them in a "Read and follow these files before starting" line.
- `chief/scripts/token-report.py [--days 7] [--compare 35]` reports this machine's Claude Code usage from its transcripts without a model turn: API-equivalent cost by model, main sessions against subagents, start-up context per agent type, and prompts over 200k tokens.


## 1.2.2 (2026-11-18)

### Chief: resumed runs and steadier gauges

- Fixed: activity is timed from a chat's last message, not from the transcript's modification time, so metadata written when a session stops no longer keeps an abandoned run "running" and never quiet. Any unarchived run can be archived from the dashboard; the button shows the working count when agents are live, and an archived run that is still working keeps counting its spend. `archive --done` now refuses instead of also archiving every finished run.
- Fixed: a run resumed in a new session comes back from the archive and follows that session: the chief row, cache badge, status, chat link and "Open chat". A run you archive while it works stays archived; only a real resume (the previous phase was done or paused, or another session became current) brings it back.
- Fixed: `run.json` keeps every session that drove a run in an ordered `sessions` list, the newest last. The summary and totals price each session, and a resumed chat that starts as a copy of the old one is counted once. A transcript counts as the chief's when it ran `chief-run.py phase`, not only `start`.
- Fixed: "Open chat" shows only on the current chief session. Older sessions stay as `chief-<session id>` rows, and with the newest transcript missing it refuses instead of resuming an older chat.
- Fixed: the gauge dial keeps a steady size on phones, with no jump around 410px: the gauges stack from 500px at the dial's own 104px, and a "Claude · blocked" title wraps instead of squeezing the dial.
- Fixed: an account with a week reading but no 5-hour reading is no longer labelled "no reading", and a blocked account with no reading says "Claude: blocked, no reading".
- Fixed: the burn rate's "/ h" stays on its figure's line, down to 320px.
- `DASHBOARD_VERSION` is 6: a running dashboard from 1.2.1 is replaced.

## 1.2.1 (2026-11-18)

### Chief: dashboard restyle

- Fixed: the header gauges are squareish again, as in 1.1.0: a dial with the 60% line and its flag, the 5-hour and weekly readings beside it, matched to the height of the ledger.
- Fixed: the header row fills the width with no gap on its right, and stays legible on phones (the ledger fits a 320px screen).
- Fixed: the programme's columns fill the width and wrap (260px basis, at most 650px, 34px rails for empty columns), and the page no longer scrolls sideways on phones.
- Fixed: the stages use the panel frame, and notes no longer fill into blocks.
- "Open chat" in the chief's panel resumes the chief chat in Terminal on macOS and replaces the VS Code link. `POST /open-chat` takes only the run key, refuses a chat that is live or was just opened (a double click opens one Terminal), and answers 500 on an unreadable run record. It checks Host and Origin, as `/archive` now does.
- The stage section collapses, and the choice is remembered. Collapsed, it runs no timer or animation and draws nothing.
- `DASHBOARD_VERSION` is 5: a running dashboard from 1.2.0 is replaced.

## 1.2.0 (2026-11-17)

### Chief: dashboard fixes

- Fixed: tag paths with spaces (#9).
- Fixed: an unknown `?run=` link shows a "Run not found" state (#1). One shared dashboard for every repo is kept.
- Fixed: polling never rebuilds the score while you scroll, drag or select (#3).
- Fixed: gauges and metrics sit in one row (#4).
- The page is no longer capped at 1600px, and the staff, measures and sparkline stay crisp.
- Session badge and sibling runs, chat title, resume command, and read-only transcripts (#6, #7).
- Context size is shown per Claude agent; Codex agents show as not reported (#8).
- Every dashboard request checks its Host and header.
- `DASHBOARD_VERSION` is 4: a running dashboard from an earlier version is replaced.
- No model attribution on commits and PRs: a silent SessionStart hook sets Claude Code's `attribution` to empty strings in the user settings once per plugin version, only when the key is absent (backup at `settings.json.maestro-bak`; `MAESTRO_KEEP_ATTRIBUTION=1` opts out), and `git-check.py` warns about AI trailers in commits since the base.
- The stage is redesigned: each chief run is its own small stage with a proscenium and curtains, and up to 10 playing robot agents grouped by role. The chief conducts while agents work, rests when the run is idle and bows when it is done; the stage turns to face the audience on joins, finishes and phase changes.
- A prompt-cache badge on the run card and the score header shows whether the chief session's cache is hot (with the minutes left) or expired.

## 1.1.0 (2026-11-14)

### Maestro: one plugin for Claude Code and Codex

- The repo is now `vgozalov/maestro` (it was `vgozalov/skills`). GitHub redirects the old name, and `install.sh` still treats a `vgozalov/skills` line in a manifest as this repo, so existing manifests keep working.

- The repo now installs as the `maestro` plugin, with updates delivered by each tool's own marketplace. Claude Code: `/plugin marketplace add vgozalov/maestro`, then `/plugin install maestro@maestro` (turn on auto-update for the marketplace in `/plugin` → Marketplaces). Codex: `codex plugin marketplace add vgozalov/maestro`, then `codex plugin add maestro@maestro`.
- Plugin skills are namespaced: `/maestro:chief`, `maestro:parallel-build`, and the agent `maestro:chief`.
- In Claude Code the plugin registers the usage hook itself (`hooks/claude-code.json`), so `configure-hooks.py` is needed only for the optional auto-save patch. The plugin's hook runs only while a chief run is active (`usage-before-spawn.py --during-chief-run`), so ordinary sessions never wait on a usage read. `check-account-usage.py` reports `spawn_hook: registered` when the plugin carries it.
- Codex gets the skills and no hooks, which keeps the plugin eligible for OpenAI's directory.
- `npx skills add` and `install.sh` keep working; install one way, not both, or every skill appears twice.
- Tests: `tests/plugin.test.sh` keeps both manifests, both marketplaces and the newest CHANGELOG entry on one name and one version.

### Chief: one dashboard for every repo and worktree

- Fixed: chiefs running at once in two repos, or in several worktrees of one repo, could not share the dashboard. Runs were listed only from the checkout `serve` started in, and a second `serve` failed on port 8765 that was already taken, so the second run's `?run=` link opened a dashboard that did not know it.
- Each run now leaves a pointer in `~/.chief/runs/` (`CHIEF_HOME` overrides), and the dashboard lists every registered run on the machine, with a filter per repo, the repo on each card, and git warnings per checkout. Plan, progress and handoff files open from the run's own checkout.
- The chief starts the dashboard itself: `chief-run.py start` and every phase change except `done` start it in the background (in its own session, so it outlives the chief's shell) when none answers, and join it when one does. A chief dashboard older than the script, including the single-repo one from 1.0, is stopped and replaced; anything else on the port is left alone and reported. The output carries `dashboard` (this run's link) and `dashboard_server` (`running`, `started`, `replaced`, `failed` or `off`).
- A dashboard started this way exits after 6 hours with no page open (`serve --idle-hours`); the next run starts it again. Its log is `~/.chief/dashboard.log`. `CHIEF_DASHBOARD_PORT` sets the port, `CHIEF_DASHBOARD=off` turns the automatic start off, and `chief-run.py dashboard` starts or joins it by hand.
- `serve` started while a current dashboard is running prints its address and exits. `serve`, `board` and `dashboard` work outside a git repo.
- Run links use a key that is unique across repos (`<run id>@<repo hash>`, printed by `start` as `dashboard`); a bare run id still opens when only one repo has it.
- Runs that ended more than 14 days ago move to the archived view (`--days`, 0 turns that off). Pointers to removed worktrees are dropped. `chief-run.py register` adds a checkout's earlier runs; `phase` registers its run too.
- The board reads each main-session transcript once per change instead of on every poll for every run.

### Chief: the Concert Hall dashboard

- The dashboard is redrawn in the README's style. The stage at the top shows every live run as an ensemble: its chief as the conductor on a podium and each working agent as a brass robot under its own lamp, with the agent's latest tool call beneath it. The instrument is the role (violin research, clarinet plan and fix, cello implement, trumpet review, double bass git); brass is Claude, verdigris is ChatGPT. Working robots sway and send up notes; anyone with reduced motion turned on sees them still. Ensembles wrap onto a second row rather than shrinking past readability.
- Run cards are short: the title, a seven-bar staff for the phases with the plan's tasks as notes on it, the number of players, a count per role and the Claude/ChatGPT cost split. The agents themselves are in the run's score, which opens on click: time per phase as measures, plan tasks by wave with their area (from the top folders in each task's Owns paths), agents by section, and the selected agent's recent tool calls and reply.
- The header shows the spend of all runs, the last 24 hours with a sparkline, the burn rate over the last hour, and each account's 5-hour and weekly use as a needle dial with the 60% switch line.
- Everything is read from files already on disk, so watching the board costs no tokens: tool calls come from Claude Code's transcripts and from each Codex job's `events.jsonl`, task status from the plan, the build ledger's `Task N:` lines and the live agents, and an agent counts as blocked or failed from the first word of its reply (`DONE`, `BLOCKED`, `FAILED`, also after `Status:`). Roles match by prefix, so `implementer`, `reviewer`, `fixer` and `plan-review` land in their sections.
- Archive: finished runs can be archived one at a time from their score, all at once from the Done column, or with `chief-run.py archive <run>... | --done [--restore]`. Archived runs move to their own view and can be restored; their spend still counts in the all-runs total. An unfinished run with no agent working and no phase change for two hours shows as quiet, leaves the stage, and can be archived too. Run state lives on disk, so it survives a restart; a run whose session ended without `done` turns quiet instead of looking busy forever.
- The page stays self-contained: the robots come from `assets/generate.py` (`skills/chief/robots.svg`) and its three typefaces ship with the skill as small WOFF2 files under SIL OFL 1.1, so nothing is fetched from another host. The archive endpoint accepts only requests carrying the page's own header.

## 1.0.1 (2026-11-12)

- Fixed: `model-routing`'s `description` held an unquoted `: `, which is invalid YAML, so `npx skills add` and `npx skills update` refused the skill. The text is unchanged apart from a dash in place of that colon.
- Tests: the frontmatter check now fails an unquoted description containing `: ` or ` #`.

## 1.0.0 (2026-11-12)

First stable release. Every skill and the agent are self-contained: nothing here needs another plugin.

### The chief: one orchestrator for agent teams

- New `chief` skill and `chief` agent (were `conduct` and `conductor`). Start a run with `/chief <task>` in any session or `claude --agent chief`; it also answers to "orchestrate", "orchestrator", "manage agents", "team of agents" and "use parallel agents". The agent loads the skill, so the two never drift apart.
- Tasks come from anywhere: a description in chat, a file from a client or manager, or a GitHub or GitLab issue. Each run gets a folder under `.chief/runs/` (ignored by git) with the request saved verbatim.
- Every brief starts with a run tag, so Claude subagents and Codex jobs are found without bookkeeping: `chief-run.py` reads Claude Code's transcripts and the records `run-codex-job.py` now writes.
- Live dashboard (`chief-run.py serve`): runs in columns by phase, a chip per agent on either provider, both accounts' 5-hour and weekly use with the 60% switch line, git warnings, and per-run detail with each agent's reply and the run's task, plan, progress and handoff.
- Cost report (`chief-run.py summary`): one row per agent, a Claude subtotal, a ChatGPT subtotal and their sum labelled as an API-equivalent estimate, plus each account's window use from start to end. Prices from the official Anthropic and OpenAI pages in `model-routing/prices.json`, including Haiku 5.5 long-context rates.
- Pipeline adds a gate (the project's full checks before any reviewer runs) and a finish step (pull request, local merge, keep or discard, only on the user's answer).

### Routing and git hygiene

- The usage check runs at intake, each new request, each phase start, before each wave and after a usage-limit stop, so one account is no longer drained while the other sits idle. It reports whether the pre-spawn hook is registered.
- New `git-check.py`: auto-committing Stop hooks, skip-worktree files that differ from HEAD, stray `*-E`/`*.orig`/`*.bak` files and auto-save commits, with a `chief-run` marker that auto-save hooks can respect. Briefs forbid `sed -i` and ask workers to name stray files.
- New `configure-hooks.py` registers the usage hook and, with permission, makes auto-save hooks skip chief runs.

### Renames and independence

- `parallel-agent-development` is now `parallel-build`, rebased on the current upstream text word for word (its `references/` files, `plan-repo` and `-C DIR` support in the scripts), with our parallel waves, ownership checks, verification budget, pause and resume, and run tag kept as separate sections. `parallel-plans` is likewise the current upstream text plus the parallel layout, ownership and final verification task. Workspaces live under `.parallel-build/`.
- New in this repo, copied word for word with only names changed: `executing-plans`, `requesting-code-review`, `using-git-worktrees`, `finishing-a-development-branch`, `test-driven-development`, `systematic-debugging` and `verification-before-completion`, the skills the build hands off to. Nothing here needs another plugin.
- `parallel-plans` and `parallel-build` have descriptions of their own, so "parallel agents" requests reach them instead of similarly described skills from other plugins.
- `check-account-usage.py --conductor` is now `--orchestrator` (the old flag still works).

### Install

- New [INSTALL.md](./INSTALL.md): point any agent at it to install the skills, the agent and the hooks.
