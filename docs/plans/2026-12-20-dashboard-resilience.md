# Dashboard resilience: an SQLite store for the board and its archive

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
4. One board build at a time: concurrent requests share the build in progress and a result younger than 2 s. Phase 2 replaces this with the collector.
5. The page polls in a loop (next poll after the last ends), with a 20 s timeout, backoff to 30 s while the server is slow or failing, no polling while the tab is hidden, and a status line with the board's age and the server's error.
6. `ensure_dashboard` replaces a dashboard only when it reports an older version. A port held by a `chief-run.py serve` that does not answer `/health` in time is retried and then reported as `running` with `detail: busy`, never killed. `CHIEF_DASHBOARD_IDLE_HOURS` sets the idle exit; `0` means never.
7. The recovery command in the page is the server's real, quoted script path. `dashboard` reports `board: failing` with the error when the last build failed. README gives the plugin path.

## Phase 2: the store (#23, #17, #18)

8. `skills/chief/scripts/dashboard_store.py`, loaded by `chief-run.py`. SQLite at `~/.chief/dashboard.sqlite3` (0600, folder 0700), WAL mode, incremental auto-vacuum, schema version in `meta`. Transcript tables are derived data: a schema change drops and rebuilds them, while `meta` and `cards` are kept.
   - `files(path, size, mtime_ns, ino, offset, lines, checksum, version, head_ok, head, last_text, ours, custom_title, ai_title, cwd, kept)`: one row per transcript. `offset` is how far it was read; `checksum` covers the 256 bytes before it, so a rewritten file is read again from the start. `version` drives an optimistic check, so two processes that write the same file's rows do not mix them.
   - `records(path, line, ts, at, side, kind, key, msg, msg_id, model, usage, input, output, cache_read, cache_create, write_1h, write_5m, stop, acts)`: one row per transcript line that counts. Token columns are NUMERIC so counts stay integers. Sums are computed from rows on each build, so a chief session's time window, and each message id counted once across resumed sessions, give the same totals as parsing the file.
   - `mentions(path, kind, text)`: run ids and run-folder paths that a main session names, used to find the chief session of a run that recorded none. Only a chief's own sessions (those that ran `chief-run.py`) keep records and mentions. Any other chat keeps only its offset, and is read again from the start once it becomes a chief's.
   - `codex_logs(path, size, mtime_ns, data)`: the last actions from each Codex event log, read from its last 2 MiB.
   - `cards(key, card, saved_at, digest)`: every run's last good card, written only when it changes.
9. A collector thread rebuilds the active board every 3 s, and the archived board only while a page has asked for it in the last 2 minutes. A request serves the last build and never parses a transcript. It answers 503 before the first build and 500 when there is none and the build fails. Once a board exists, a failing build serves the last good board with `X-Board-Error`. The active board is saved to `meta` at most once a minute, so a restarted server answers at once.
10. Each board carries an `ETag` over everything but its timestamp. The page sends `If-None-Match` and gets `304` when nothing changed.
11. Archive takes the run's totals from its saved card and returns once the next build is done (#18). The archived view reads saved cards and never touches transcripts, so it works after they are deleted. A run whose folder or registry entry is gone stays in the archive, marked `gone`.
12. Once an hour the store forgets transcripts last written a day or more before the oldest live run started, and transcripts that no longer exist. If a run comes back, its files are read again.
13. Deferred to a follow-up: splitting `/board.json` into an index plus `/run.json?key=` (#16), and search and paging over archived runs.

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
