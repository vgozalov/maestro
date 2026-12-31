<div align="center">

<img alt="skills for Claude Code and Codex. The chief, a conductor robot on its podium, leads an orchestra of brass clockwork robots, each reading from its own music stand under its own lamp: every agent owns its part." src="./assets/banner.svg" width="100%">

<br>

Agent skills for running coding agents in parallel without collisions, writing plans that say who owns which file, and closing sessions cleanly.

<br>

[![tests](https://img.shields.io/github/actions/workflow/status/vgozalov/maestro/test.yml?branch=main&style=flat-square&label=tests&labelColor=17110C)](https://github.com/vgozalov/maestro/actions/workflows/test.yml)
[![license](https://img.shields.io/github/license/vgozalov/maestro?style=flat-square&labelColor=17110C&color=B88A34)](./LICENSE)
[![agents](https://img.shields.io/badge/agents-Claude%20Code%20%2B%20Codex-D4703C?style=flat-square&labelColor=17110C)](#install)
[![bash](https://img.shields.io/badge/bash-3.2%20to%205-E4B04A?style=flat-square&labelColor=17110C)](#development)

<a href="#install"><b>Install</b></a>&nbsp;&nbsp;&nbsp;&nbsp;
<a href="#the-skills"><b>Skills</b></a>&nbsp;&nbsp;&nbsp;&nbsp;
<a href="#parallel-waves"><b>Parallel waves</b></a>&nbsp;&nbsp;&nbsp;&nbsp;
<a href="#why-this-repo-exists"><b>Why</b></a>&nbsp;&nbsp;&nbsp;&nbsp;
<a href="#how-installing-works"><b>How it works</b></a>&nbsp;&nbsp;&nbsp;&nbsp;
<a href="#faq"><b>FAQ</b></a>

</div>

<br>

Every skill here is a plain `SKILL.md` folder with a name of its own, so it installs next to anything else you use and replaces nothing. The [`skills`](https://www.npmjs.com/package/skills) CLI puts one copy where Codex reads it and a symlink where Claude Code reads it.

## Install

**Let your agent do it.** Tell Claude Code or Codex: *"Install the skills from https://github.com/vgozalov/maestro following its INSTALL.md."* [INSTALL.md](./INSTALL.md) walks the agent through the skills, the `chief` agent, the usage hook, auto-save hooks, the `AGENTS.md` block and a final check, asking you only what it must.

Or by hand; none of these need a clone.

### Codex plugin

```bash
codex plugin marketplace add vgozalov/maestro
codex plugin add maestro@maestro
```

Update later with `codex plugin marketplace upgrade`. Use the plugin to give Codex the whole of maestro; the `npx skills` route below copies only the skills folders.

### Just these skills

```bash
npx skills@latest add vgozalov/maestro -a claude-code -a codex
```

Swap in any agent the `skills` CLI supports (`cursor`, `opencode`, `windsurf`, `amp`, and more), or omit `-a` to choose interactively. `wrap-up`, `create-sprint`, `parallel-briefs` and `guided-testing` work on their own. `parallel-plans` and `parallel-build` work as a pair and hand off only to skills in this repo (`using-git-worktrees`, `requesting-code-review`, `finishing-a-development-branch`, `executing-plans`, and through them `test-driven-development`, `systematic-debugging` and `verification-before-completion`), so install them together. `chief` uses all of them plus `model-routing`.

### A whole repo from a manifest

For repos that pull skills from several sources, list them in `.agents/skills.txt` and let `install.sh` install them in the right order:

```
# source                  skills ("*" = all)
anthropics/skills         frontend-design webapp-testing
vgozalov/maestro           *
```

Then, from the repo root, run the script straight from GitHub (add `-s -- --dry-run` after `bash` to preview), or from a clone with `<clone>/install.sh`:

```bash
curl -fsSL https://raw.githubusercontent.com/vgozalov/maestro/main/install.sh | bash
```

It installs every line for Claude Code and Codex, installs `vgozalov/maestro` last whatever its position in the file, pins the CLI to `skills@1.7.2`, and turns off the CLI's telemetry. [More in how installing works](#how-installing-works).

<details>
<summary><b>Then add the instructions block</b> to <code>AGENTS.md</code> (with <code>CLAUDE.md</code> symlinked to it)</summary>
<br>

```markdown
## Skills

Skills live in `.claude/skills/` (Claude Code) and `.agents/skills/` (Codex).
Before any task, including questions, check whether a skill applies. If one
plausibly does, load it and follow it.

## Skill paths

- specs: context/specs
- plans: docs/plans
- memory: context/memory
- learnings: context/learnings.md
- sprints: sprints
- guided-tests: guided-tests
```

Adjust the paths to your repo. `wrap-up`, `create-sprint` and `guided-testing` read them, and ask once when a key is missing.

</details>

<details>
<summary><b>Commit what was installed</b></summary>
<br>

Commit `.agents/skills/`, the `.claude/skills/` symlinks, `skills-lock.json` and, if you use one, `.agents/skills.txt`. Teammates and CI then get exactly the same skills without installing anything.

</details>

<details>
<summary><b>Update</b></summary>
<br>

```bash
npx skills@1.7.2 update -p -y    # this repo
npx skills@1.7.2 update -g -y    # global skills
codex plugin marketplace upgrade maestro    # the Codex plugin
```

`update` re-fetches changed skills, keeps pinned tags, and keeps each skill tied to its source, so these skills keep updating from this repo.

</details>

<details>
<summary><b>Global document skills</b>, available in every repo</summary>
<br>

```bash
npx skills@latest add anthropics/skills -g -s docx pdf xlsx pptx doc-coauthoring skill-creator -a claude-code -a codex -y
```

or the manifest version, which installs [`global.txt`](./global.txt): those six plus `claude-md-improver` and `claude-automation-recommender`.

```bash
curl -fsSL https://raw.githubusercontent.com/vgozalov/maestro/main/install.sh | bash -s -- --global
```

</details>

## The skills

| Skill                                                                                                                                                          | What it does                                                                                                                                                                                         |
| :------------------------------------------------------------------------------------------------------------------------------------------------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| <img src="./assets/marker-chief.svg" width="44" alt=""><br>[**chief**](./skills/chief/SKILL.md) | The orchestrator pipeline, as `/chief <task>` in any session or loaded by the `chief` agent. A task can come from chat, a file or an issue; each run gets a folder, a live dashboard of every Claude and Codex agent on it, and a cost summary per provider. |
| <img src="./assets/marker-model-routing.svg" width="44" alt=""><br>[**model-routing**](./skills/model-routing/SKILL.md) | Picks the model for each delegated job across Claude and ChatGPT (Codex): the cheapest tier that can do it, never above the orchestrator's own model. Jobs stay on the orchestrator's own provider until it has used 60% of its 5-hour window, then move to the other, so the orchestrator never runs dry mid-session. Ships usage, Codex-launch and pre-spawn hook scripts. |
| <img src="./assets/marker-parallel-plans.svg" width="44" alt=""><br>[**parallel-plans**](./skills/parallel-plans/SKILL.md)                                     | Turns a spec into a task-by-task plan. Each task declares the files it **owns**, and the plan lists the files frozen while tasks run in parallel.                                                    |
| <img src="./assets/marker-parallel-build.svg" width="44" alt=""><br>[**parallel-build**](./skills/parallel-build/SKILL.md) | Runs a plan through implementer and reviewer subagents. Tasks that touch different files run **in parallel waves** in one worktree, and `ownership-check` rejects any commit outside a task's files. |
| <img src="./assets/marker-parallel-briefs.svg" width="44" alt=""><br>[**parallel-briefs**](./skills/parallel-briefs/SKILL.md)                                  | Splits work across several agents outside a plan. Each gets a brief: your files, do not touch, read first, and what to do when shared code is missing.                                               |
| <img src="./assets/marker-wrap-up.svg" width="44" alt=""><br>[**wrap-up**](./skills/wrap-up/SKILL.md)                                                          | Ends a session: feedback, learnings, the day's memory file, a one-line "Last Session" pointer, and the docs commit.                                                                                  |
| <img src="./assets/marker-create-sprint.svg" width="44" alt=""><br>[**create-sprint**](./skills/create-sprint/SKILL.md)                                        | Turns a written plan into a verification sprint, a `prod.json` acceptance harness, from its bundled example.                                                                                         |
| [**guided-testing**](./skills/guided-testing/SKILL.md) | Scripted checks against a real service's sandbox that a person runs in their own terminal with their own credentials. The runner makes the calls, asks what only a person can see, waits and resumes, refuses live credentials, and collects every answer into one results file the agent reads to update the spec. Page steps open a local page that holds a service's embedded component and save what the person saw in it. |

The build also hands off to these:

- [**executing-plans**](./skills/executing-plans/SKILL.md): Runs a plan inline in one session, task by task, when you choose that over agents at the plan's handoff.
- [**requesting-code-review**](./skills/requesting-code-review/SKILL.md): The code-reviewer prompt every whole-branch review uses: strengths, graded findings, what it set aside, and a ready-to-merge verdict.
- [**using-git-worktrees**](./skills/using-git-worktrees/SKILL.md): Sets up an isolated worktree: detects existing isolation, prefers the harness's own tool, checks the folder is ignored, takes a baseline.
- [**finishing-a-development-branch**](./skills/finishing-a-development-branch/SKILL.md): Ends a branch: verifies the tests, confirms the base, offers merge, pull request or keep, and cleans up only what it created.
- [**test-driven-development**](./skills/test-driven-development/SKILL.md), [**systematic-debugging**](./skills/systematic-debugging/SKILL.md), [**verification-before-completion**](./skills/verification-before-completion/SKILL.md): The disciplines the build and inline execution hand off to: test first, find the root cause before fixing, and evidence before any claim of done.

## The chief agent

[`agents/chief.md`](./agents/chief.md) is a Claude Code agent that delivers a feature through subagents and Codex jobs and never codes itself: research, plan, plan review, your approval, parallel build, whole-branch review, report with token costs. Its pipeline lives in the `chief` skill; it routes every job with `model-routing`, plans with `parallel-plans`, and builds with `parallel-briefs` or `parallel-build`, so install those skills first.

Its workers are three lean agents, [`worker`](./agents/worker.md), [`reviewer`](./agents/reviewer.md) and [`scout`](./agents/scout.md). Each loads only file, shell (and, for the scout, web) tools, so it starts with a fraction of the context of a `general-purpose` agent, which carries every skill, MCP tool and connector (in a headless test, 4.9k tokens against 32.8k; in a desktop session with connectors a general-purpose agent starts near 45k). In the plugin they are `maestro:worker`, `maestro:reviewer` and `maestro:scout`, and during a chief run the plugin's spawn hook turns a `general-purpose` spawn away to them.

The `skills` CLI installs skills, not agents, so copy the agents yourself (copied, they are named `worker`, `reviewer` and `scout`):

```bash
mkdir -p ~/.claude/agents && cp agents/*.md ~/.claude/agents/   # every project
# or: mkdir -p .claude/agents && cp agents/*.md .claude/agents/ # one project
claude --agent chief        # tool limits enforced by the agent file
# or, in any session: /chief <the task, a file path, or an issue number>
```

It defaults to Opus; started on Sonnet it runs as a Sonnet chief with a lower ceiling. No issue tracker is needed: the task you describe, or a client's or manager's request in a file, is saved verbatim as the run's `task.md` under `.chief/runs/<id>/`, which git ignores.

### The run dashboard

```bash
python3 ~/.claude/plugins/cache/maestro/maestro/<version>/skills/chief/scripts/chief-run.py dashboard   # plugin install
python3 .claude/skills/chief/scripts/chief-run.py dashboard   # skills copied into a project
# http://127.0.0.1:8765; when the page cannot reach the server it shows this command with the real path to copy
```

The stage at the top shows who is playing now: each live run is its own small stage with curtains, and up to 10 of its agents sit in it as brass robots grouped by role (research, plan, plan review, implement, task review, review, fix, fix check, git), brass for Claude and verdigris for ChatGPT with a model letter; more wait as a "+N" on the title plate. The chief conducts while agents work, reads the score when none are, rests when the run goes quiet, and bows when it ends, then the stage closes and it leaves. Beside the stages are the spend of all runs, the last 24 hours, the burn rate, and both accounts' 5-hour and weekly use with the 60% switch line. Below, one short card per run, in columns by phase that fill the width and wrap; click one for its score: time per phase, plan tasks by wave and area, agents by section, each agent's recent tool calls and reply, and the run's task, plan, progress and handoff. Everything comes from files already on disk, so watching costs no tokens.

Each card shows its chat session, and the score links to that session (its resume command, and an "open chat" button that resumes it in Terminal on macOS) and to each agent's transcript. Each agent shows its context size. The score's Context section adds up what filled every Claude agent's context in the run (the system prompt and brief, CLAUDE.md, skills, tool listings, hooks, and tool output by tool), and each player shows its own: the first, last and peak call are measured, the parts are estimated from transcript text. The stage section collapses, and collapsed it runs no animation.

Archive any run from its score, finished runs all at once from the Done column, or with `chief-run.py archive --done` (on its own, without run names). Archived runs move to the archived view, which shows 24 at a time and searches by title, repo, run id or date; they can be restored, and their spend still counts in the total. A run that stopped without finishing turns quiet two hours after its last message, when no agent is working and no phase has changed.

The chief starts it for you: `chief-run.py start`, and each phase change, start the dashboard in the background when none answers, join it when one does, and replace a chief dashboard older than the script. It covers every repo and worktree on the machine: each run leaves a pointer in `~/.chief/runs/` (set `CHIEF_HOME` to move it), so chiefs running in parallel in different checkouts all show up, with a filter per repo and git warnings per checkout. A dashboard the chief started keeps running until you stop it or the machine restarts; set `CHIEF_DASHBOARD_IDLE_HOURS` to have it exit after that many hours with no page open (the next run brings it back). Its log is `~/.chief/dashboard.log`. What it reads from transcripts and Codex logs is kept in `~/.chief/dashboard.sqlite3`, with the last card of every run, so a restarted dashboard answers at once and an archived run stays readable after its transcripts or worktree are gone. Deleting the file is safe: it is rebuilt, and only runs whose transcripts are gone lose their saved cards. `chief-run.py dashboard status` reports the running dashboard (pid, version, uptime, last build, store size) and `chief-run.py dashboard stop` stops it; a dashboard whose own code changed since it started is replaced by the next run, and exits after ten minutes with no page open. `CHIEF_DASHBOARD_PORT` changes the port, `CHIEF_DASHBOARD=off` turns the automatic start off, and `chief-run.py serve` still runs it in the foreground. Other local panels can sit beside it: a panel that writes `~/.chief/panels/<app>.json` (`app`, `name`, `version`, a local `url` and its `pid`) gets a link in the header that opens it in a new tab, and the dashboard announces itself there as `chief-dashboard.json`. Runs that ended more than 14 days ago move to the archived view (`--days`). Runs started before 1.1.0 join at their next phase change, or after `chief-run.py register` in their checkout.

Agents are found through the run tag that starts each brief, Claude subagents and Codex jobs alike. Costs are API-equivalent estimates, kept per provider. `chief-run.py summary <run id>` prints the same numbers for the final report. Prices are in `skills/model-routing/prices.json`; Rates come from the official Anthropic and OpenAI pricing pages (2026-11-12); update the file when they change.

<details>
<summary><b>What model-routing needs on the machine</b></summary>
<br>

- `python3` for the scripts in `skills/model-routing/scripts/`.
- Recommended for Claude Code: run `python3 .claude/skills/model-routing/scripts/configure-hooks.py` (add `--global` for every project) to register `usage-before-spawn.py` as a PreToolUse hook; it is idempotent and keeps your other settings. Before every agent spawn and Codex job it adds both accounts' usage and the routing pick to the orchestrator's context. It never blocks a spawn.
- The chief reads git state from `git-check.py`: auto-commit Stop hooks, skip-worktree files that differ from HEAD (their changes never reach a commit), stray `*-E`/`*.orig`/`*.bak` files, and auto-save commits. To keep a project's auto-save Stop hook out of orchestrator runs, make its first line `[ -e "$(git rev-parse --git-path chief-run)" ] && exit 0`.
- To keep model attribution off commits and PRs, maestro sets `"attribution": {"commit": "", "pr": ""}` in your user settings (`~/.claude/settings.json`, or `$CLAUDE_CONFIG_DIR/settings.json`) once per plugin version, only when the `attribution` key is absent; it never overwrites an existing value and keeps a backup at `settings.json.maestro-bak`. Set `MAESTRO_KEEP_ATTRIBUTION=1` to opt out.
- The prompt cache lasts about an hour, and a chat left idle longer pays to rebuild its whole context at the next message. A Stop hook (`scripts/cache-heartbeat.py`, Claude Code only) keeps it warm: after a turn on a context of over `heartbeat_min_context_tokens` (default 50000), in sessions on the 1-hour cache, it wakes the idle chat after `heartbeat_idle_minutes` (default 50), the chat answers one `.`, and the hook repeats that for up to `heartbeat_max_hours` (default 8). A question box (`AskUserQuestion`) left open would block the beats, so after `heartbeat_question_minutes` (default 45) a PermissionRequest hook closes it and Claude asks the same question as plain text, without choosing for you; you then type the answer. A SessionEnd hook stops it, and headless (`claude -p`) runs are never armed. Set the numbers in `~/.chief/settings.json` (`CHIEF_HOME` moves it); `"heartbeat": false` turns it off. `~/.chief/heartbeat/audit.log` gets one line for each beat, for a beat that found the cache expired, and for each time a timer gives up (`stand_down`, `deadline`, `cap`, `off`, `parent_gone`), with the parent process chain; turns that arm nothing are not logged. And `token-report.py --cold` lists the cold returns and what each beat cost. A repo's auto-save Stop hook (`git add -A && git commit`) would also run on a beat turn and commit your uncommitted work, so the heartbeat leaves a short-lived `heartbeat-beat-<session_id>` marker for its session in the git dir before each beat, and such a hook skips the turn with one extra first line, the same way it skips chief runs (`git-check.py` names the hooks that lack it): `d="$(dirname "$(git rev-parse --git-path heartbeat-beat)")"; [ -n "$(find "$d" -maxdepth 1 -name 'heartbeat-beat-*' -mmin -2 2>/dev/null)" ] && exit 0`. In a JSON settings `"command"` value, prefix your existing command with the escaped form (replace `your-existing-command`): `"command": "d=\"$(dirname \"$(git rev-parse --git-path heartbeat-beat)\")\"; [ -n \"$(find \"$d\" -maxdepth 1 -name 'heartbeat-beat-*' -mmin -2 2>/dev/null)\" ] && exit 0 ; your-existing-command"`
- Codex jobs run outside Codex's sandbox by default (`--sandbox danger-full-access`), so they can run tests, reach the network and use local containers like a Claude agent. Pass `--sandbox workspace-write` to fence one.
- The `claude` CLI, logged in with a Claude subscription: Claude usage is read from `claude -p "/usage"`, a local command that spends no tokens.
- For ChatGPT workers, the Codex CLI (`codex`) logged in with ChatGPT. Usage is read from its local app-server, and jobs run through `codex exec`. Without Codex the skill still routes everything to Claude.
- Keep project rules in `AGENTS.md` with `CLAUDE.md` symlinked to it, so Claude and Codex workers load the same rules without them being pasted into every brief.
- Codex jobs are saved sessions; list them with `codex resume --all --include-non-interactive`.
- Optional: `"idleCompaction": false` in `~/.claude/settings.json` stops Claude Code compacting a long chief session while it waits on workers.

</details>

## Parallel waves

Running several implementer agents at once is the obvious speed-up. It's also how you get two agents editing the same registry, or one agent's `git add -A` sweeping up another's half-written files.

`parallel-plans` makes every task declare what it owns. `parallel-build` dispatches up to four tasks at once when their files don't overlap, then checks every commit before the next wave starts.

<p align="center">
<img alt="A plan flows into Wave 0, the shared kit, then fans out to tasks 2 to 5 running in parallel. All four pass through ownership-check: clean commits go to the integration task and on to main; a violation resumes that implementer." src="./assets/parallel-waves.svg" width="100%">
</p>

A plan declares ownership like this:

```markdown
## Parallel layout

Frozen during waves: `src/registry.ts`, `package-lock.json`

### Task 2: Feature A

**Owns:** `src/feature-a/**`

### Task 3: Feature B

**Owns:** `src/feature-b/**`
```

When an agent strays, `ownership-check` names the commit, the file, and the likely cause:

```console
$ bash scripts/ownership-check plan.md BASE HEAD 2,3
2fcef57 src/registry.ts: frozen during waves
2fcef57: spans tasks 2 and 3
2fcef57: looks like an auto-commit Stop hook ran mid-wave
```

If an agent needs shared code that doesn't exist yet, it writes it in a file it owns and reports it as _proposed for shared_. An integration task folds those proposals in once the wave is done, so no agent ever waits on another.

Each agent checks only what it touched: its own test files and a typecheck of the packages it edited, in its task and in every fix round. Every suite, end-to-end included, runs once, in the plan's last task. A small fix gets its re-review on the cheapest model, and a docs task runs beside whichever wave it shares no files with.

> [!NOTE]
> This repo was built this way: two parallel waves of four and two implementers, every wave ownership-clean.

## Why this repo exists

| The problem                                                                                                                  | The fix                                                                                                                                 |
| :--------------------------------------------------------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------------------------- |
| **Parallel agents step on each other.** Shared registries get edited twice, and one agent's commit sweeps up another's work. | Each task owns its files, shared files are frozen during a wave, and `ownership-check` fails any commit that crosses a line.            |
| **Skills drift between repos.** Three repos end up with three different `wrap-up`s.                                          | One source of truth here. Repos install from it and update with one command, and every change arrives as a diff.                        |
| **Skills assume one repo layout.** A skill that hardcodes `context/memory/` breaks everywhere else.                          | Paths live in each repo's `AGENTS.md` under `## Skill paths`. The skills read them, and ask when one is missing.                        |
| **Customizations vanish on plugin updates.** Edit a skill in a plugin's cache, and the next version replaces it.             | Customized skills live here under names of their own and install with one command, so an update of anything else never overwrites them. |

## How installing works

<p align="center">
<img alt="Sources are installed one after another through npx skills add, with this repo last so it replaces skills of the same name. Each skill is written once to .agents/skills, which Codex reads, with a symlink in .claude/skills for Claude Code, and its source and tag go into skills-lock.json." src="./assets/install-flow.svg" width="100%">
</p>

When two sources ship a skill with the same name, the one installed last replaces the other: its folder and its `skills-lock.json` entry. One copy remains. That's why `install.sh` installs this repo last: a customized copy hosted here takes the place of the original it was made from.

A few rules keep this predictable:

- **Never edit installed copies.** `update` overwrites local edits without warning. Change a skill here, or host a customized copy of someone else's.
- **Keep one scope per skill name.** Claude Code prefers the personal (`~/.claude/skills`) copy over the project one, and Codex shows both. Install each skill at one scope.
- **Pin with `#tag`, never `@tag`.** The CLI silently ignores `owner/repo@tag` and installs the latest version.
- **Watch for built-in names.** A project skill named `code-review` replaces Claude Code's built-in `/code-review`.
- **Removing doesn't happen by itself.** Deleting a manifest line leaves the skill installed. Run `npx skills@1.7.2 remove <name> -y`.
- **Same-named folders get replaced.** Installing a skill replaces an existing `.claude/skills/<name>` folder, so a local untracked skill with that name is lost.

<details>
<summary><b>install.sh flags and settings</b></summary>
<br>

- `--dry-run` prints the CLI commands instead of running them.
- `--global` installs [`global.txt`](./global.txt) at user scope: `~/.agents/skills/`, symlinked from `~/.claude/skills/`.
- `SKILLS_CLI`, `HOSTED_SOURCE` (default `vgozalov/maestro`) and `MANIFEST` override the CLI command, the source installed last, and the manifest path.
- The hosted line is recognised in any common spelling (`https://github.com/vgozalov/maestro`, `.git`, `git@github.com:vgozalov/maestro.git`, `github:vgozalov/maestro`, a trailing `/`, with or without `#ref`), as is the repo's former name `vgozalov/skills`, and it is passed to the CLI exactly as written.
- If the script fails part-way, run it again before committing, because some skills may still be the copies from another source.

</details>

## FAQ

<details>
<summary><b>Why not a Claude Code plugin?</b></summary>
<br>

Plugin skills are namespaced (`my-plugin:wrap-up`), so they never take the place of a same-named skill from another source. Plugins also update themselves, and a Claude Code plugin is Claude-only (Codex has its own plugin, see [Install](#install)). Installing with `skills` gives one copy of each skill, under its plain name, for every agent, and updates only when you run `update`.

</details>

<details>
<summary><b>Why have install.sh if npx works?</b></summary>
<br>

For one or two sources, plain `npx` is all you need. The script earns its place when a repo pulls from several sources: it reads one file, installs everything for both agents in the right order, pins the CLI version, and turns off telemetry.

</details>

<details>
<summary><b>Does it work with Cursor, OpenCode or other agents?</b></summary>
<br>

The skills are plain `SKILL.md` folders, so any agent the `skills` CLI supports can install them with `-a <agent>`. They're written and tested against Claude Code and Codex. `parallel-build` needs an agent that can dispatch subagents.

</details>

## Development

```bash
bash tests/run.sh
```

This runs every `tests/*.test.sh`, then shellcheck over the scripts. [CI](https://github.com/vgozalov/maestro/actions/workflows/test.yml) runs it on Linux with bash 5 and on macOS with `/bin/bash` 3.2, the version every script has to support.

The art (the banner, the skill emblems and the two diagrams) is drawn by [`assets/generate.py`](./assets/generate.py). It needs `fonttools`, downloads its three typefaces once into `assets/.fonts/` (pinned and checked against a SHA-256), and turns all text into outlines so the SVGs look the same everywhere:

```bash
pip install fonttools && python3 assets/generate.py
```

## Licenses

MIT. See [`LICENSE`](./LICENSE).

Do not install these skills next to another plugin that ships skills with the same names. Skills installed from other sources keep their own licenses and are never committed here. Anthropic's `docx`, `pdf`, `xlsx` and `pptx` are only ever installed from their source. The art uses Instrument Serif, Instrument Sans and IBM Plex Mono (SIL Open Font License 1.1); only their outlines appear in the SVGs.
