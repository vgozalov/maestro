# Dashboard resilience: a board that survives many sessions and keeps its archive

Issues: #24 (hotfix), #23 (file-backed board), #16, #17, #18. Branch `fix/dashboard-resilience`.

## Goal

The chief dashboard keeps working for weeks with many chief sessions writing at once. It never blanks because of one bad record, never piles up requests, and never needs a browser tab or a request to finish in time. Every archived run stays readable from data saved under `~/.chief`, even after Claude Code deletes old transcripts or a worktree is removed. The owner can see and control the server with plain commands, and the dashboard can find and open the AvenoxBeyin memory panel when both run.

## Constraints

- Everything comes from local files; watching costs no tokens.
- The page stays self-contained (no CDN, fonts ship with the skill), in the Concert Hall style. Visible design changes are shown as a mockup first.
- The chief starts the dashboard by itself; the owner never has to start or stop it by hand. The lifecycle commands are for diagnosis and control, not a required step.
- Python standard library only. SQLite through `sqlite3`.
- Designs taken from AvenoxBeyin are written as maestro's own code; no AvenoxBeyin source is copied.
- `DASHBOARD_VERSION` goes up with every server change so running dashboards are replaced.

## Design taken from each side

| From AvenoxBeyin's panels | From maestro's dashboard |
|---|---|
| Incremental store: a transcript is re-read only when its size or mtime changed; rows outlive the file | Runs, phases, plan tasks by wave, agents by role, Claude and Codex together |
| A failed file is skipped and retried, never fatal | Cost per provider, account gauges, burn rate |
| Collector separate from requests, one ingest at a time | One server for every repo and worktree; git warnings |
| Request deadline, connection cap | Session links, resume commands, transcripts |
| `status` / `stop` commands and a `running.json` record | Starts automatically with a chief run |
| The server notices it was updated and exits by itself | Concert Hall page |
| Read-only mode; CSRF on writes | |
| Context breakdown (tool outputs, hooks, startup), measured vs estimated | |

Improvement on their store: append-only reading. Chief transcripts grow constantly, so the store keeps each file's byte offset and parses only new lines; a file that shrank or was replaced is re-read from the start.

Left out: their 30-minute idle exit, their style and Turkish text, maestro's rebuild-per-request and fixed-interval polling.

## Phase 1: hotfix (#24)

1. `codex_acts` accepts an empty or whitespace command.
2. Errors are isolated per Codex record, per Claude transcript, per chief session and per run. A failed record becomes an `unreadable` row with its error; a failed run becomes a card with `error`. Each error is logged once per file and exception, not per request.
3. Handlers never drop a connection: any exception answers `500` with `{"error": ...}`; `BrokenPipeError` and `ConnectionResetError` are ignored. `/health` carries `last_build` (ok, seconds, at, error).
4. One board build at a time: concurrent requests share the build in progress and a result younger than 2 s.
5. The page polls in a loop (next poll after the last ends), with a 20 s timeout, backoff to 30 s while the server is slow or failing, no polling while the tab is hidden, and a status line with the board's age and the server's error.
6. `ensure_dashboard` replaces a dashboard only when it reports an older version. A port held by a `chief-run.py serve` that does not answer `/health` in time is retried and then reported as `running` with `detail: busy`, never killed. `CHIEF_DASHBOARD_IDLE_HOURS` sets the idle exit; `0` means never.
7. The recovery command in the page is the server's real, quoted script path. `dashboard` reports `board: failing` with the error when the last build failed. README gives the plugin path.

## Phase 2: the store (#23, #17, #18)

8. `skills/chief/scripts/dashboard_store.py`, loaded by `chief-run.py`. SQLite at `~/.chief/dashboard.sqlite3` (0600, folder 0700), WAL mode, schema version in `meta`.
   - `files(path, size, mtime, offset, kind, tag_run, task, role, description, session_id, agent_id, first_at, last_at, done, report, acts, context, cache, title, cwd, error)`
   - `requests(file, msg_id, ts, sidechain, model, input, output, cache_5m, cache_1h, cache_read, cost)` keyed by `(file, msg_id)`, replaced when a streamed message is written again.
   - `codex(record_path, mtime, size, row)` for Codex job records and their event-log tail.
   - `runs(key, card, archived_at)` holding the final card of every archived or finished run.
9. Collector thread: every 5 s it scans for changed transcripts and Codex records, parses only appended bytes, commits per file. A file that fails is recorded with its error and retried when it changes. Requests never parse transcripts.
10. Cards are assembled from the store: a subagent's sums come from `requests`; a chief session's from `requests` filtered by the run's time window and `sidechain = 0`, counting each message id once across the run's sessions.
11. `/board.json` serves an index: run summaries, and for open runs only the compact agent list the stage needs (id, role, kind, status, provider, model). `/run.json?key=` serves one run's full card. The JSON is built when the collector commits a change, and served with an `ETag`; the page sends `If-None-Match` and gets `304` when nothing changed.
12. Archive writes the run's final card to `runs` and returns at once (#18). The archived view reads only `runs`: no transcript access, so it works after transcripts are deleted. Search and paging over archived runs by title, repo and date.
13. `list_runs` keeps a run whose folder is gone when the store holds its final card.

## Phase 3: lifecycle and safety

14. `chief-run.py dashboard status` (pid, port, version, uptime, last build, store size, runs) and `dashboard stop`. `~/.chief/dashboard.json` records pid, port, version and start time (0600). A stale record whose process is gone is ignored, never acted on.
15. Request deadline of 10 s for reading a request; at most 32 open connections, extra ones closed at once.
16. The server checks its own script's mtime on each request; once updated it answers `/health` with its old version so the next chief run replaces it, and exits when idle.
17. `--read-only` serve flag: no archive or open-chat actions.
18. Writes (`/archive`, open chat) carry a per-page CSRF token in addition to the existing header check. Run links the chief prints keep working: GETs keep today's Host and header checks.

## Phase 4: working beside the memory panel

19. Discovery: each local panel writes `~/.chief/panels/<app>.json` with `app`, `version`, `url`, `pid` and `open` (the command that mints a login link). The dashboard reads the folder and shows a Memory link when the memory panel is running; following it runs the panel's `open` command on the server and redirects to the link it returns. The memory port (PR #20) writes the same file. Mockup first.
20. Context view: per run, the context that tool outputs, hooks and startup files add, measured and estimated values labelled. Feeds #27 and #28. Mockup first.

## Tests

- Unit tests in `skills/chief/tests/` for every task; page tests run through node.
- A fixture of 100 runs and 3,000 agents: index on screen in under 1 s after restart; archived view under 1 s with `~/.claude/projects` removed.
- Malformed records: the empty Codex command, a truncated JSONL line, a JSON record that is not an object.
- Two concurrent board requests run one build; a slow `/health` never leads to a kill.

## Release

Ships after #26 and #29, so its version is set at merge time. Version references in README, INSTALL.md, CHANGELOG and both plugin manifests follow the release; `tests/plugin.test.sh` checks them.
