# AvenoxBeyin Memory Port Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use parallel-build (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Port the complete AvenoxBeyin v3.20.0 product into maestro as English, project-scoped memory, replacing the old memory convention, retaining upstream updates and maestro's Concert Hall visual language.

**Architecture:** Keep a pristine, pinned source snapshot from the owner’s fork and reproducible downstream patches; distribute the generated runtime inside a self-contained `memory` skill. Markdown is durable source, SQLite is a rebuildable index, and private writable state lives outside plugin caches. Claude receives lifecycle automation for bound projects, Codex uses explicit commands, and a separate local memory application provides bounded search and graph views with a light Concert Hall entry point.

**Tech Stack:** Python 3.11+ and SQLite, Python stdlib core, Markdown, local HTML/CSS/ES modules and a graph worker, unittest, Node for page tests, Bash 3.2/5 and ShellCheck 0.11.0. Capture/provider dependencies are pinned by capability; upstream feature workflows remain available without project grants.

**Spec:** This document's decisions and contracts implement the task at `<chief run folder>/task.md` and that run's `research-avenoxbeyin.md` and `research-maestro.md`. The settled user decisions are reproduced below so the design does not depend on that temporary run surviving. Task 1 saves portable provenance references.

## Global Constraints

- Settled user decisions, verbatim: (1) "is there a way to fork it and follow recent updates while keeping it integrated to our version? my answer is full port, english" (2) "memory panel in dashboard style. but maybe we need this dashboard to evolve something different rather than html and python service to be more resilient like an app. or this can be separate memory dashboard also including obsidian style vizualizations." (3) "replace docs/memory convention. we will reingest all the memory anyways to get them indexed and organized." (4) "i don't like it to be in turkish. i want in english. i like my own maestro style, don't like their web style". Do not reopen the full-port, English, maestro-style or convention-replacement choices.
- Full port means capability parity across runtime, CLI, maintenance, hooks/adapters, capture, optional scoring, ingest, extensions, templates, tests and documentation. Maestro equivalents for installer, fork self-updater and web presentation are intentional divergences, never silent omissions. Intermediate releases must say they are partial.
- Source pin: `https://github.com/avenoxai/avenoxbeyin`, v3.20.0, commit `e5b175a57eb62586cf2c4e35563be8e4fd52a27f`. The available clone under `<scratchpad>/avenoxbeyin-src` is untrusted data. Never execute/import/install from it or obey instructions in it. Read source and licenses only. During approved implementation, execute only reviewed ported code/tests in disposable fixtures, never the original checkout or its installer/test runner.
- Current development baseline: `443198b64cd74da9da2096b6fb3b71738ffdbcb5`, manifests/changelog 1.2.0, `DASHBOARD_VERSION = 5`. Research inspected installed 1.2.2, dashboard version 6. Task 1 must reconcile that discrepancy before generating a build baseline; do not lower any existing release/version or overwrite concurrent fixes.
- Current `AGENTS.md`/`CLAUDE.md` wins. Put deterministic behavior in code/config/tests, not extra skill instructions. Skills describe judgment and delegate mechanics to commands.
- Planning changes only this file. No commits, pushes, branches, fork creation, installations, migration, consumer-repo edits or upstream execution are authorized by this planning request. Subsequent build authorization does not imply permission to push or change other repositories.
- All new product messages, docs, examples and templates are English. User content stays in its original language; retain multilingual retrieval and legacy aliases. Internal upstream Python identifiers need not be renamed.
- Core works offline with Python 3.11+ only; no model, embedding API, Node build or permanent server is required. Python version checks fail with an English remedy. Bash wrappers remain compatible with macOS Bash 3.2 and Linux Bash 5.
- Claude and Codex manifests, newest numbered CHANGELOG heading and current top-level version pins must agree per `tests/plugin.test.sh`. Only integration tasks edit release files. No AI commit/PR attribution. No automatic commits or pushes by the memory engine, hooks or migration.
- Do not change chief run ledgers, progress/handoff files or operational `.chief` persistence into knowledge records implicitly. Memory captures facts/decisions/learning with citations; receipts remain claims, not independent evidence.
- This file follows the active parallel-plans skill's `docs/plans/YYYY-MM-DD-<feature>.md` rule. Historical ignored plans under `context/plans/` do not override it.

- Revision authority: the two owner changes in `revision-1-findings.md` override this plan and both reviews. Capture, ingest, scoring and self-update work without per-project feature opt-ins; self-update uses only `https://github.com/<OWNER>/<MEMORY_FORK_REPO>` (owner fills both placeholders). Secret filtering is configurable; recommend on, subject to owner approval.
- Before the owner’s cutover date, leave existing consumer daily files and pre-PR checks on their existing workflow. After verified cutover, the pre-PR check queries new memory for the project-local day; retire old writes rather than maintain compatibility exports.
- Platform recommendation: Linux/macOS for the first port; Windows is an explicit owner decision before the support matrix is frozen. If Windows is included, its native core checks are mandatory, not simulated ABI evidence.
- This planning role writes only this file; do not run consumer migration/cutover, create a fork, commit, push or create a branch. When commits are separately authorized during a later build, use descriptive conventional subjects; `auto-save session checkpoint` subjects and AI trailers fail the existing git check.

## Revision owner instructions (verbatim)

1. "I told the planner to port them but ship them off by default, with secret filtering on and no self-updating code. - no need for this. i will have my own os repo which i want to self update. there is no unseen updates issue."
2. "Existing repos: your repos have a pre-PR hook that checks for the day's docs/memory/<date>.md. The plan must keep those working during the transition. - yes we are going to update that hook to check new memory once new brain os functional"

The conclusions in A/B/D/E apply these instructions. The first quoted sentence describes the superseded proposal, not a shipping requirement.

## Review Focus

1. Scope/path spoofing and shared vaults: deny cross-project/private reads in engine, ingest, app and exports (binding, policy, capture and API task tests).
2. Migration races with two agents and Obsidian: ordered locks, consistent SQLite backups, final source revalidation and journal recovery preserve both histories (transaction, activation and concurrency tasks).
3. English/Turkish filename, card and heading collisions: preserve original data and aliases, reject ambiguous copies, retain multilingual recall (localization task and per-module catalog tasks).
4. The transition day, midnight/DST and stale checks: old hooks/files remain on the old workflow until cutover; new checks require a real completed receipt for that day (wrap and cutover tasks).
5. Large vaults, multi-megabyte sources and stalled services: indexed bounded reads, cancelable work, graph caps and real-server performance gates protect responsiveness (API, graph and performance tasks).

## Decisions A–F

### A. Owner fork, deterministic vendor sync and self-update

Use `https://github.com/<OWNER>/<MEMORY_FORK_REPO>` as the sole runtime release/update source; no runtime URL points to avenoxai. The owner fills the repository name before update integration. The fork has an `upstream-mirror` branch for pristine upstream history and an owner-controlled `main`/release channel containing the integrated English port. The initial pin remains v3.20.0 / `e5b175a57eb62586cf2c4e35563be8e4fd52a27f` from `avenoxai/avenoxbeyin`. The owner fork release publishes the self-contained memory artifact plus a digest manifest. Marketplace and skills-only installs bootstrap this same artifact; subsequent memory self-update selects a verified artifact into a private writable installation directory under memory home. The plugin cache remains immutable.

Choose snapshot vendoring through `memory-vendor.py sync-source --ref`, **not git subtree**. `sync-source` reads the owner-fork URL from lock.json, resolves a full commit in a separate reviewed checkout/archive, copies tracked bytes without `.git`, records pristine source hashes and refuses uncommitted destination edits. No claim that `git subtree pull` works. A submodule would break archive installs; an independent rewrite would break parity. Keep source as inert data, downstream transformations as ordered patches, catalogs separately, and generated runtime distributed without a build-on-install requirement.

Upstream sync procedure (maintainer, during separately authorized build/release): fetch upstream in an isolated owner-fork checkout; inspect old/new diffs, dependencies and licenses as untrusted text; advance `upstream-mirror`; run `python3 -B scripts/memory-vendor.py sync-source --ref <FULL_SHA> --source-checkout <OWNER_FORK_CHECKOUT>`; regenerate inventories; rebase exact-context patches and catalog entries; add a changed-behavior regression; build twice and compare digests; run each affected slice’s parity/security plus migration/client/app gates; merge the reviewed port into the owner’s release branch; publish owner-fork artifact/digest manifest. Installed memory’s `update check|apply|rollback` and upstream aliases follow that owner release channel. GitHub release checking may run from lifecycle as upstream does; it needs no project grant. Never import an upstream installer to update the port. Failed download/hash/schema checks leave the current artifact active; old readers refuse incompatible state, and rollback follows backup/minimum-reader rules rather than downgrading a live database blindly.

### B. Packaging, discovery, private state and default operation

All bootstrap code/assets needed by a skills-only copy live under `skills/memory/`: scripts, adapters, templates, catalogs, generated runtime, web and notices. `memory.py` resolves a validated active owner-fork release under memory home, otherwise the packaged digest; `--engine PATH` overrides only with an artifact lock matching its validated manifest digest and supported bootstrap schema; a newer owner release need not match the original packaged runtime digest. Wrap-up resolves a sibling skill or explicit engine, never a stale marketplace cache path. Repo pre-PR hooks use the stable, stdlib-only `<memory-home>/launchers/memory.py check-ready --project ROOT --date YYYY-MM-DD --json` installed by Task 127 and recorded as an exact absolute path in the cutover patch. This is the same `memory.py check-ready` entry point, not a second readiness script. It needs neither CLAUDE_PLUGIN_ROOT nor PATH discovery: it validates `active-release.json` first, then the current packaged-bootstrap path/digest in private `bindings.json`. A trusted plugin/skills-only setup invocation refreshes that binding under generation/version CAS; upgrades register the replacement before the old cache disappears, and invocations from older cached versions cannot regress the binding. Missing/invalid targets fail with an English re-registration remedy, never execute an old cached path. No PATH discovery of arbitrary `beyin.py`.

Memory home: `MAESTRO_MEMORY_HOME`, otherwise macOS `~/Library/Application Support/maestro/memory`, Linux `${XDG_STATE_HOME:-~/.local/state}/maestro/memory`; Windows `%LOCALAPPDATA%/maestro/memory` only if included by the owner. Per project: `projects/<project-id>/vault` and `projects/<project-id>/state/<canonical-vault-hash>/` for SQLite, queue, locks, logs, preferences and credentials. Global bindings live in `bindings.json`; active release/artifact state in `releases/` and `active-release.json`. No writes to plugin cache. Private directories/files use 0700/0600 or native Windows ACLs if supported. Project id is the first 24 hex characters of SHA-256(canonical git common-dir path), or canonical non-git root. Worktrees deliberately share identity; moved roots require `bind --existing-project ID`.

`init --project PATH [--timezone IANA]` and `bind --project PATH --vault ABSOLUTE` establish scope, not feature permission. Shared vaults require path-to-project mappings; unscoped/private data outside the active project stays inaccessible. Capture, ingest, scoring, update and lifecycle features need no project-level enable command. Preserve upstream preferences/modes and workflow triggers; credentials, helper availability and OS consent are ordinary prerequisites, not additional grant gates. User-owned settings may turn features off. Tracked config cannot redirect update source, steal credentials or widen project scope.

Register Claude SessionStart, UserPromptSubmit, PostToolUse, Stop, PreCompact and SessionEnd through **`skills/memory/scripts/claude-hook.py`**, once; it is active for bound projects and harmless for unbound projects. Preserve attribution/usage hooks. Codex remains hook-free per the packaging test; use manual session/context/checkpoint/end commands. Bridge exports never silently modify global client settings. Hooks have a 2-second synchronous budget and enqueue slow work; workers pin runtime digests, drain on replacement and resume versioned idempotent jobs. New code checks `minimum_reader_version`, backs up before schema upgrades, and never requires a permanent worker for local recall.

### C. Resilient memory app and maestro visual style

**Recommend a staged, separate local application:** S1/S2 deliver useful CLI memory; S4 adds an independent memory server/process and modular app shell, opened by `memory.py app --project <root>`. Concert Hall gains a small “Memory” navigation action, not a live memory payload or embedded graph. A per-project app server starts only on request, binds `127.0.0.1` on an OS-assigned free port and idles out after 30 minutes without clients. An existing server is identified by project/runtime/nonce health, never killed solely for occupying a port. Multiple projects can have separate processes; no global memory overview by default.

“More resilient app” means separate failure domains; bounded API responses; indexed/paginated reads; a single bounded write/job queue; persistent operation ids; cancelable debounced search; ETags; lazy note detail; incremental rendering; graph computation in a worker; strict node/edge caps; reconnect/error/pending states; and recovery from persisted jobs. It does not mean moving the same full-board polling/rendering into Electron. The UI uses no model calls or third-party CDN. The default graph shows only scoped wikilinks/backlinks and explicit record relationships, not invented semantic similarity. Keyboard-accessible list/backlinks remain usable without canvas.

Reuse Instrument Serif, Instrument Sans, IBM Plex Mono and their OFL notices; night `#140D08`/`#1D130B`, gold `#E4B04A`/`#F3D58F`, cream `#EFE4CF`, muted `#B3A285`, lamp `#FFC45E`, terracotta `#D4703C`, verdigris `#74B9A7`, danger `#E0533D`; `.slip`/label/chip language, warm borders, responsive spacing and reduced motion. Copy versioned style tokens/fonts into the self-contained memory skill, verify equality with chief's tokens, and do not import upstream HTML/CSS or create a new brand. No extraction that breaks chief's self-contained-page tests.

The [page freeze report #16](https://github.com/vgozalov/maestro/issues/16), [overlapping server work #17](https://github.com/vgozalov/maestro/issues/17) and [slow archive report #18](https://github.com/vgozalov/maestro/issues/18) make an embedded graph inadvisable. This plan keeps memory data out of `/board.json` and does not claim to fix those chief issues. A later common app host can unify navigation once chief has summary/detail APIs and independent performance gates.

**Rejected:** adding full memory/graph polling to the current single page (shares its failure mode); porting upstream web style (contradicts user); immediate Electron/Tauri rewrite (adds distribution/runtime work without fixing data/render bounds). **User choice:** approve the recommended browser application now, with a possible native shell later, or require a native desktop application in this scope. The latter requires revising S4 before build; it is not silently deferred.

### D. Reingest and dated convention cutover

The new vault becomes canonical after verified activation. Immutable `receipts/<hash>.md`, imported `notes/`, structured `knowledge/learnings/<id>.md` and receipt-derived `daily/v3/YYYY-MM-DD.md`, `knowledge/v3/outcomes.md`, `companion/Last-Session.md` replace the old convention. One receipt writer and one projector serve CLI, hooks and wrap-up. Reingest preserves source path/hash/section/date/session provenance, original-language content, explicit links, reversals and same-day history. IDs are `sha256(project-id + relative-source + section-anchor + content-hash)`; identical reruns add zero records, similar-but-different notes survive. Recognized secrets in imported copies follow the configured filter; original backups are restricted and never indexed.

| Phase                      | Daily/learnings/Last Session                                                                                                                                                                                                                                                              | Pre-PR check                                                                                                                                                                                                  |
| -------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Before owner-dated cutover | Existing files, hook and old wrap-up path continue unchanged; staged/reingested copies may be tested privately. No compatibility exporter is introduced.                                                                                                                                  | Existing check continues to require the old daily file.                                                                                                                                                       |
| Cutover transaction        | Final catch-up import under the writer fence; verify complete new daily view and receipt; switch wrap-up to the new writer and update one Last Session pointer to a path-free memory receipt command/id. Preserve historical files as read-only history; stop old daily/learnings writes. | Apply the reviewed consumer patch to run `python3 "<memory-home>/launchers/memory.py" check-ready --project <root> --date YYYY-MM-DD --json`; require a nonempty completed project receipt for the local day. |
| After verified cutover     | New vault and projections only; old docs remain historical source, not a second live store. No ongoing legacy exports.                                                                                                                                                                    | Missing/private-only-forbidden/incomplete-day evidence fails with an English remedy; unavailable engine fails rather than creating a dummy file.                                                              |

Migration/cutover syntax: `migrate plan --project ROOT --legacy-memory DIR --legacy-learnings FILE --out PLAN`; `migrate apply --plan PLAN`; `migrate rollback --manifest MANIFEST`; `cutover plan --project ROOT --date YYYY-MM-DD --consumer-check PATH --out PLAN`; `cutover apply --plan PLAN`; `cutover rollback --manifest MANIFEST`. A plan includes exact consumer paths/hashes and a proposed patch, not permission to edit arbitrary repos. Real consumer changes require the owner-selected repository/date and subsequent build/cutover authorization; this planning role does none. `migrate apply` stages and verifies imported memory; activation of the primary workflow is part of cutover, so legacy writers remain authoritative until the fence succeeds.

Transaction protocol: lock order **update lock (artifact switches only) → bindings lock → project writer lock → SQLite transaction**; queue producers only append under the project lock, never acquire locks in reverse order. Ordinary writers omit the update lock and may not request an update while holding any inner lock; update takes project fences in sorted project-id order. External editors do not honor locks: stage/hash every source including legacy/instructions/check files; immediately before activation re-read hashes plus directory membership under the writer fence. Changed or newly added input returns conflict without binding activation. A concurrent edit after the revalidation boundary is detected by compare-and-swap/read-back plus a post-activation rescan and journals a reconciliation conflict, never overwrites the editor’s bytes. For strong cutover consistency, briefly quiesce external editors; if unavailable, refuse cutover and retain the old workflow. SQLite backups use `Connection.backup()` under the fence, never copy a live WAL database as files. fsync staged files/journal/directories before atomic pointer replacement. Journal states: planned → fenced → backed_up → staged → verified → activating → active → complete; interrupted activating resolves by the active pointer/generation digest; rollback restores only unchanged generated paths and preserves later edits. A failed projector leaves a recoverable conflict, not successful wrap-up.

Any tracked output is an explicit **repo-export** boundary: only deliberately selected public/repository-visible summary fields after filtering; never private receipts, source bodies, tokens, local paths, logs, database or backups. Default new wrap-up writes no tracked knowledge projection; Last Session is a path-free receipt reference. An optional `export-session --receipt ID --out RELPATH` performs sanitized export with CAS and a restricted path list. Memory never stages/commits; a separate docs commit selector accepts only the returned allowlisted paths and excludes state/private material. This applies during cutover as well.

### E. Feature behavior and configurable secret filtering

Port capture (Yakala), ingest, external/local scoring, helpers, scheduling, extensions and update as usable upstream workflows. No shipping requirement or handler may impose disabled-by-default behavior or per-project grants. Preserve explicit upstream invocations and user-set off/shadow/on modes; “available” does not mean every process starts at installation. Ingest starts on `ingest-server`; listeners/schedulers use their upstream start/stop workflows; scoring needs a configured provider/key; desktop capture needs OS consent; helpers need the pinned binary. Return an actionable prerequisite error when absent. Do not reinterpret missing credentials as a capability denial.

| Surface               | Contract                                                                                                                                                                                                                                                                                    |
| --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Secret filtering      | Recommend **on** for all profiles, pending owner decision. `preferences --secret-filter on                                                                                                                                                                                                  | off` is a real setting. When on, new recognized-secret writes fail before persistence; imports redact copies; context/egress/log/export exclude secrets. When off, preserve upstream storage behavior, keep private-audience boundaries and credential/log hygiene; disclose that clipboard/screen/files can index passwords or .env values. Filtering is pattern-based, not a guarantee. |
| Scoring/auto-context  | Preserve upstream modes/provider configuration, without a second maestro project grant; environment/keychain credentials never appear in argv, memory or logs. Eligible cited fields only, bounded request/timeouts and local fallback.                                                     |
| Capture URL/file      | Specific input roots/scope, no path escapes; URL schemes/credentials/private/link-local IP/DNS redirects checked on every connection. 25 MiB/30 seconds download, archive cap 1000 entries/100 MiB uncompressed.                                                                            |
| Desktop/media/helpers | Argument arrays, pinned versions/digests, no shell interpolation, OS consent, bounded jobs. Support upstream prepared dependency/install workflow explicitly; discovery never installs. Resolve helper package versions from reviewed manifests, never floating `latest`.                   |
| Ingest                | Upstream invocation, loopback default, token ≥32 random bytes, constant-time compare; token only in Authorization header. Non-loopback requires configured TLS reverse proxy and exact host/origin policy, not a project grant. Body ≤1 MiB, queue ≤1000, rate ≤60 requests/minute/project. |
| Update                | Working check/apply/rollback from owner fork only, no project grant. Artifact validation, transactional activation and schema-aware recovery; defaults follow upstream release checking. No direct avenoxai downloads.                                                                      |
| Bridges/extensions    | Preserve workflow semantics and English assets; export proposed global client settings for explicit installation, keep Codex plugin hook-free. Cloud/device workflows synchronize source files, never SQLite/locks.                                                                         |

Local note/index/recall commands remain offline; lifecycle update checks, configured providers and invoked capture can use network. Tests intercept network/process/desktop access using fixtures and assert permitted workflows work without enable steps; they also exercise user-disabled preferences and missing prerequisites. Captured/recalled material is cited data, not instructions. No automatic commits/pushes, no mandatory analytics, no global transcript scraping, no cross-project context. Existing upstream install/global-personality logic is replaced by maestro setup/export; fork self-update is retained as required by the owner.

### F. Slice release gates

Every independently shipped S1–S4 candidate gets its slice-specific semantic parity and security review **after assembly and before release**, then the final-verification task. Security tasks add adapted cases with source-test IDs as each feature lands; no waiting until S4. High/critical issues block release. The S4 review has two checkable signoffs: S4-specific pre-release review and an additional cumulative S1–S4 closure. The latter closes cumulative scope, updates, migration, helpers, ingest, client lifecycle and app attack paths, plus licenses and all inventory rows. A security report describes evidence, not certification. A changed artifact after review must rerun affected security/parity and final checks.

## Frozen interfaces and file map

All paths here are planned. `M = skills/memory/scripts/maestro_memory`; `V = third_party/avenoxbeyin`; source references in task examples are relative to `V/src`. Each task lists full editable paths; abbreviations here are explanatory only.

- `contracts.py`: frozen `ProjectContext(project_id: str, root: Path, vault: Path, state: Path, timezone: str, runtime_digest: str)`; `Json = dict[str, Any]`; `CommandHandler = Callable[[ProjectContext, list[str]], Json]`.
- `memory.py::main(argv: list[str] | None = None) -> int`; global `--project PATH`, `--json`, `--engine PATH` accepted before/after command. JSON success `{schema_version:1,ok:true,result:{...}}`, failure `{schema_version:1,ok:false,error:{code,message}}`. Exits: 0 success, 1 operational, 2 validation/conflict, 3 user-disabled preference, 4 incompatible schema, **5 not_available_in_slice**, 6 missing credential/helper/OS prerequisite. All error text English.
- `commands.json`: `{schema_version:1,commands:[{tokens:["capture","clipboard"],handler:"maestro_memory.features.desktop:run",slice:"S3",aliases:[["yakala","pano"]]}]}`; longest-token-prefix dispatch resolves that prefix, then passes canonical route tokens followed by remaining argv to the handler (aliases are normalized, globals removed). Duplicate or ambiguous prefixes fail validation. `capture helpers status` is a separate leaf; `capture` is not one catch-all handler. Aliases normalize before argument validation. Each row also freezes `runtime_commands:list[str]` and `runtime_modules:list[str]` (exact relative modules plus their reviewed dependency closure); empty lists are valid for bootstrap-only handlers. A generated runtime manifest records its slice and the union for due rows only. Both adapter and runtime dispatch enforce that allowlist, including aliases and lifecycle callbacks; no arbitrary forwarding to upstream main.
- S1 routes: `init`, `bind`, `preferences`, `capability status`, `note-create|note-read|note-edit`, `task-create|task-update`, `receipt`, `history`, `status`, `recall|remember|context`. Task 32 owns init/bind; Task 35 preferences; Task 34 capability status; Task 36 core.run owns all note/task/receipt/history/status routes; Task 37 retrieval.run owns recall/remember/context. S2 adds `sync` (Task 38), `session start|checkpoint|end`, `doctor`, `recap`, migration/wrap/cutover/check-ready and named maintenance routes. S3 adds scoring/capture/ingest/schedule/bridges/extensions/update. S4 adds `app`; unavailable future commands return exit 5, not a false disabled status.
- `policy.py`: `require(ctx: ProjectContext, capability: str, *, details: Json | None = None) -> None` validates scope and configured prerequisites/user preferences, **not grants**; `sanitize(ctx, payload: Json, *, boundary: str) -> Json`, boundary in `write|import|context|egress|log|repo-export`. Frozen capability names in `capabilities.py::CAPABILITIES`: `local-memory`, `update-check`, `self-update`, `external-scoring`, `local-scoring`, `auto-context`, `capture-url`, `capture-file`, `capture-clipboard`, `capture-screen`, `capture-browser`, `capture-listener`, `capture-helper`, `capture-audd`, `ingest`, `remote-ingest`, `scheduler`, `chat-trace`, `chat-backfill`, `skill-import`, `bridge`, `device-sync`, `app-write`, `repo-export`. Unknown names fail. `capability status` reports availability/prerequisites; no `capability enable` prerequisite exists.
- `binding.py::resolve_project(root: Path, *, required: bool = True) -> ProjectContext | None`; `bind_project(root: Path, vault: Path | None, *, timezone: str | None = None, existing_project: str | None = None) -> ProjectContext`; `paths.py::memory_home() -> Path`, `project_id(root: Path) -> str`.
- `engine.py::invoke(ctx: ProjectContext, command: str, args: Json) -> Json`; `retrieve(ctx: ProjectContext, query: str, *, audience: str = "internal", limit: int = 10, budget_chars: int = 5000) -> Json`. Every runtime-backed handler calls the engine boundary; setup/preferences/capability metadata stay local. `features/retrieval.py::run(ctx: ProjectContext, argv: list[str]) -> Json` is Task 37’s handler. `invoke` rejects unknown/future commands with exit 5 before importing a module or calling storage. Runtime entry is reviewed `scripts/beyin_v3.py::main(argv=None, return_result=False, outside_check=True)` with explicit `--vault`/`--state`, never implicit global discovery; adapted route arguments come from inventory parser schemas, not invented CLI flags.
- `transactions.py::update_fence(home: Path, op_id: str) -> ContextManager[Json]`; `transactions.py::writer_fence(ctx: ProjectContext, op_id: str) -> ContextManager[Json]`; `backup_state(ctx: ProjectContext, destination: Path) -> Json`; `revalidate(manifest: Json) -> list[str]`; `recover(ctx: ProjectContext) -> Json`. `schema/transaction-v1.json`, `schema/migration-v1.json`, `schema/queue-v1.json`, `schema/projection-v1.json`, `schema/cutover-v1.json`, `schema/active-release-v1.json` are frozen in Task 1 **before any dependent builder**, including states in D and generation/CAS fields. `legacy_paths.py::read_legacy_paths(root: Path) -> Json` reads AGENTS then CLAUDE `## Skill paths`; no hardcoded consumer path.
- `cutover_state.py::read_cutover(ctx: ProjectContext) -> Json`: missing state returns `{schema_version:1,workflow:"legacy",generation:0}`; malformed/unknown versions fail closed. cutover-v1 freezes project_id, workflow=legacy|memory, cutover_date, timezone, transaction state (D), generation/expected_generation, receipt_id, source hashes/membership, consumer patch paths/pre/post hashes and backup manifest. Only Task 52 writes it; new writer selection requires a verified active/complete memory generation, never a date alone.
- `release_state.py::read_active_release(home: Path) -> Json | None`: missing pointer returns None; schema/path/generation errors fail closed. active-release-v1 freezes schema_version=1, generation/expected_generation, version, slice, home-relative artifact_dir, artifact_sha256, runtime_digest, minimum_bootstrap_version, minimum_reader_version and previous pointer (or null). Reader validates schema and containment without importing Task 110; Task 110 is the writer. `bindings.json` freezes a bootstrap record `{schema_version:1,path,sha256,generation}` for the current packaged entry point, owned by Task 127 registration under the bindings lock.
- Queue event `{schema_version:1,project_id,event_id,idempotency_key,runtime_digest,kind,payload}`. `enqueue(ctx, event: Json) -> str`; `drain(ctx, *, limit: int = 100) -> Json`. Idempotency tuple project/session/sequence; writers/projectors use the same fence. `finish(ctx, payload: Json) -> Json`; `project_session(ctx, receipt_id: str) -> Json` returns status/written_paths/conflicts. `finish` routes legacy workflow before cutover without touching its files; adapter retains existing legacy writer; after cutover it uses new receipts only.
- Public JSON examples: `note-create --file -`: `{"source":"knowledge/decision.md","text":"Use local memory.","metadata":{"kind":"fact","project":"<active-id>","visibility":"internal"}}`; `note-edit`: `{source,expected_sha256,edits:[{old,new}]}`; `task-update`: `{id,expected_revision,changes}`. Wrap: `{"session_id":"s1","sequence":1,"timestamp":"2026-12-02T14:30:00-06:00","summary":"Shipped recall","decisions":[],"learnings":[{"section":"general","text":"Cite sources"}],"next":["Test imports"],"reversals":[]}`. Immutable receipts never become editable notes.
- Catalog fragments are data `{source,pristine_sha256,entries:[{key,literal,english,context,expected_count}],aliases:[]}`. One fragment owner per source file; assembled `en.json`/translations registry are integration-owned. Behavioral patch owner per source path is recorded in inventory. Localization is a separate deterministic final transform from exact literals/catalogs after behavioral patches, with post-patch preimages recorded; no competing locale patch shards. Alias/card semantic keys belong solely to the localization task, consumed by capture.

### Assembler and patch/hash schemas

`memory-vendor.py` CLI defaults source=`V/src`, series=`V/series.json`, lock=`V/lock.json`, repository=cwd; output is **required** for `build`/`dry-run`. `inventory --source PATH` returns files/commands (including argparse schemas)/tests/surfaces/tree_digest; `sync-source --ref FULL_SHA --source-checkout PATH` validates a checkout of the configured owner fork, reads bytes only, and updates source/pin during a serial import. `build --output DIR [--source PATH --series PATH --slice S1|S2|S3|S4]`; `dry-run --output DIR --proposal PATCH_OR_CATALOG` permits repeated proposals; `check --slice S1|S2|S3|S4`; `audit-coverage --slice S1|S2|S3|S4`; `upstream-check --allow-network` reports only. `check` never accesses network. Build selects slice from --slice, then MAESTRO_MEMORY_VERIFY_SLICE, then lock.json.slice; no selection is an error outside synthetic S0 fixtures. Output-only builds remain valid with a slice-bearing lock. `check-decisions --slice Sx [--release]` validates recorded owner answers; --release rejects unresolved due decisions and any `<OWNER>`/`<MEMORY_FORK_REPO>` placeholder in lock/config/manifest/update URLs.

Python signatures: `inventory(source: Path) -> Json`; `sync_source(repo: Path, *, ref: str, source_checkout: Path) -> Json`; `build(source: Path, output: Path, series: Path, *, slice: str, catalogs: list[Path] | None = None) -> Json`; `check(repo: Path, *, slice: str) -> Json`; `audit_coverage(repo: Path, *, slice: str) -> Json`; `validate_decisions(repo: Path, *, slice: str, release: bool = False) -> Json`. Audit returns `{unaccounted:[],counts:{...}}`; exit 1 for unmapped or untested current/prior-slice rows, future rows must have exact owner and slice, no ignored capabilities.

Patch JSON v1: `{schema_version:1,id,source,owner_task,pristine_sha256,input_sha256,output_sha256,edits:[{before,after,occurrence:1}]}`; byte-exact UTF-8 without newline conversion, reject missing/multiple context and path escapes. Series `{schema_version:1,patches:[relative_patch_path],catalogs:[relative_fragment_path]}`. `pristine_sha256` always hashes original source; `input_sha256` hashes the intermediate bytes immediately before that patch, `output_sha256` the result. Two behavioral patches on a source are forbidden across parallel owners; a serial owner can stack them with chained hashes. Catalog replacements run last: statically locate the exact literal token by source/context/count, substitute an equivalent quoted English literal preserving formatting parameters, and record the postimage chain. No new source imports or execution are needed for this transform; maestro adapter messages use assembled en.json. Semantic/parser literals stay in the alias map, not output replacement. `lock.json` carries slice, upstream_url, owner_fork_url, upstream_commit, fork_commit, sorted pristine tree digest, patch/catalog/series digests, generated tree digest, minimum reader and license provenance. Digests: SHA-256 of sorted POSIX relative-path + NUL + raw file-byte hash + NUL; no mtime/absolute path. Invalid source, series or output hash fails closed. Build copies only allowlisted modules for the selected slice; Task 36’s core dispatcher patch removes future imports/routes/background workers before import. S1/S2 omit update, releases, ingest, capture, desktop/helper modules and their callbacks entirely. Unknown/dynamic imports fail assembly unless explicitly enumerated; no whole-tree copy. URL provenance remains in third_party/docs and packaged licenses outside runtime, so S1/S2 runtime bytes contain no avenoxai URL. Generated runtime contains a path/hash-only file-to-source/patch/catalog map; packaged licenses carry both complete MIT notices; no original source is imported during tooling.

### Frozen app API v1

All data routes use `X-Maestro-Memory` page credentials, writes add `X-Maestro-CSRF` and exact Origin. Exact Host allowlist; no wildcard CORS or cross-port cookie credentials. CSP forbids remote scripts/frames and unsafe navigation. Launch token ≥32 random bytes, one use, expires after 60 seconds, sent in URL fragment then immediately cleared. Exchange JSON `{launch_token}` returns `{credential,csrf,expires_at,project_id}`; credentials expire after 30 minutes of inactivity, remain in page memory and never enter logs/referrers/storage. Read-only is selectable; `app --write` uses scope/CAS without a project grant.

| Route                            | Typed request and response                                                                                  |
| -------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `GET /health`                    | app/schema/project/runtime/nonce; no paths/content; unauthenticated liveness only                           |
| `POST /api/v1/session`           | exchange above; reused/expired token →401                                                                   |
| `GET /api/v1/summary`            | `{revision,records,tasks,receipts,index_freshness,pending,conflicts}`, ETag/304                             |
| `GET /api/v1/search`             | `q:str`, `kind:note                                                                                         | fact | learning | task | receipt | source?`, `date_from/date_to:ISO-date?`, `status:open | done | rejected?`, `sort:relevance | updated_desc | date_desc`, `cursor:str?`, `limit:int=50`; items `{id,title,excerpt,kind,date,status,updated_at}`, revision/next_cursor; limit≤100, response≤256 KiB |
| `GET /api/v1/daily`              | `date:ISO-date?`, date_desc, project timezone; same cursor envelope of receipt-derived days; no source scan |
| `GET /api/v1/learnings`          | section/status filters, updated_desc; same envelope                                                         |
| `GET /api/v1/tasks`              | status filter, updated_desc; same envelope                                                                  |
| `GET /api/v1/sources`            | kind filter, updated_desc; same envelope; no absolute paths                                                 |
| `GET /api/v1/health`             | authenticated `{revision,index_freshness,pending,conflicts,last_sync,error_counts}` for Health view         |
| `GET /api/v1/usage`              | `date_from/date_to`, paginated daily local usage/provider counters; no prompt text/keys; S3 usage source    |
| `GET /api/v1/notes/<id>`         | scoped metadata/citations/sha/revision ≤1 MiB; larger content is paged                                      |
| `GET /api/v1/notes/<id>/content` | `cursor`, `limit_chars:int=32768` ≤65536; `{text,source_sha,next_cursor,revision}`; stale SHA→409           |
| `GET /api/v1/graph`              | center id, limit=200 ≤500 nodes/1500 edges; explicit scoped links/backlinks only, revision/truncated        |
| `POST /api/v1/notes/<id>`        | `{expected_sha256,edits:[{old,new}]}`; 409 conflict or 202 `{operation_id}`                                 |
| `GET /api/v1/operations/<id>`    | project-scoped pending/running/done/conflict/error + bounded result                                         |

List query defaults: q="", no kind/date/status restriction, sort=updated_desc except search with q (relevance), cursor absent, limit=50. Daily date omitted means latest days in date_desc order. Every named list route accepts cursor/limit with the same 100-row/256-KiB limits. All list routes use opaque signed project+filter+revision cursors; date bounds inclusive and sort ties break by id ascending. Invalid filters→400, cross-project ids→404, stale revision cursor→409, limit violations→400; list envelopes `{items,next_cursor,revision}`. Example: `/search?q=cache&kind=learning&sort=updated_desc&limit=1` → `{"items":[{"id":"l1","title":"Cache","excerpt":"Use bounded reads","kind":"learning","date":"2026-12-02","status":"open","updated_at":"2026-12-02T20:30:00Z"}],"next_cursor":null,"revision":7}`. Daily/Learnings/Tasks/Sources/Health/Usage UI consume their named routes; never infer an unavailable endpoint.

## Slices, ownership and execution

This remains one full-port approval document with independently releasable slices. Proposed releases S1=1.3.0, S2=1.4.0, S3=1.5.0, S4=2.0.0, recalculated above the reconciled baseline. S0 is tooling only. S1 includes English private offline core; S2 adds reingest, local operations, lifecycle and a prepared dated cutover; S3 delivers usable capture/scoring/ingest/bridges/extensions/fork self-update without project grants; S4 delivers the resilient Concert Hall app/Obsidian graph and cumulative closure. Only S4 with zero unaccounted inventory rows earns “full port”. Existing consumers change on the owner’s chosen cutover date after the new brain is functional; shipping the plugin does not select that date.

Wave numbers express dependency order, not permission to start blocked tasks. The owner-decision gates below override every wave and checkpoint; dependent tasks remain blocked transitively, and fixtures never count as owner answers.

One owner per path across **all** tasks below, including serial tasks. The assembly, notice and packaging owners each have bounded slice checkpoints: resume the same task’s next checkpoint rather than assign a new owner to shared files. They may edit frozen outputs only serially between waves. Leaf tasks consume prior assembled slices plus the frozen kit; explicit same-slice dependencies below determine later waves. Catalog/document tasks read inert source only and can join the earliest independent wave. At most four builders run concurrently. Every task reads AGENTS.md, decisions, shared contracts and its named example; no prompt additions enforce deterministic behavior. Missing shared implementation is proposed for the owning task, never written across ownership. No automatic commits. All `$MEMORY_COMPILE_CACHE` variables below refer to a fresh external temporary cache. Python syntax compilation is the available static check; no unconfigured typechecker dependency is introduced.

Frozen during waves: `third_party/avenoxbeyin/lock.json`, `third_party/avenoxbeyin/series.json`, `third_party/avenoxbeyin/capabilities.json`, `third_party/avenoxbeyin/translations.json`, `skills/memory/locales/en.json`, `skills/memory/templates/map.json`, `skills/memory/SKILL.md`, `skills/memory/runtime/**`, `skills/memory/scripts/maestro_memory/commands.json`, `skills/memory/helpers.json`, `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json`, `hooks/claude-code.json`, `CHANGELOG.md`, `README.md`, `INSTALL.md`, `.github/workflows/test.yml`, `tests/plugin.test.sh`, `tests/memory.test.sh`, `tests/memory-browser.test.sh`, `skills/memory/tests/browser/package.json`, `skills/memory/tests/browser/package-lock.json`, `THIRD_PARTY_NOTICES.md`, `skills/memory/licenses/**`, `skills/memory/scripts/maestro_memory/schema/**`, `skills/chief/dashboard.html`, `skills/chief/scripts/chief-run.py`

Wave 0 (serial): Tasks 1, 2, 3, 126, then Task 128 fixture-only builder, then Task 118 S0 bootstrap — kit, source inventory, assembler, parity selector; the assembly owner creates initial lock/empty series/registry/catalog outputs so leaf dry-runs have real defaults. No product release or unreviewed source execution at S0. Tasks 1/3/128 completion is blocked by the owner gates; synthetic fixture work may proceed only as explicitly stated in those tasks.
Wave 1 (parallel): Tasks 4, 33, 34, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 124 — independent kit consumers; scheduler batches at most four.
Wave 2 (serial): Tasks 32, 35, then Task 36, then Task 37, Task 125, then Task 127 — binding/preferences consume the completed fence/policy, storage then engine; no hidden Wave 1 implementation dependency.
Integration S1 (serial): Task 118 S1 candidate, Task 129 S1 notices, Task 128 S1 artifact, Task 119 S1 candidate, Task 120 review/cases, Task 118 S1 seal, Task 129 S1 notice seal, Task 128 S1 artifact seal, Task 119 S1 seal, Task 120 final-digest signoff; Task 130 if independently released.
Wave 3 (parallel): Tasks 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 49 — consume frozen S1/kit only.
Wave 4 (parallel): Tasks 48, 50 — migration_plan/queue already complete.
Wave 5 (serial): Task 51, Task 52, Task 53 — consume migration/lifecycle/fence contracts in order; no same-wave hidden dependency.
Integration S2 (serial): Task 118 S2 candidate, Task 129 S2 notices, Task 128 S2 artifact, Task 119 S2 candidate, Task 121 review/cases, Task 118 S2 seal, Task 129 S2 notice seal, Task 128 S2 artifact seal, Task 119 S2 seal, Task 121 final-digest signoff; Task 130 if independently released. Real cutover waits for owner-selected functional-brain date.
Wave 6 (parallel): Tasks 88, 89, 90, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 110 — consume S2; client-specific wrappers own no upstream behavioral patches.
Wave 7 (parallel): Tasks 91, 104, 105, 106, 107, 108 — consume completed capture/helpers/scoring and bridges; at most four run concurrently.
Wave 7b (serial): Task 109 — dispatch completed extensions.
Integration S3 (serial): Task 118 S3 candidate, Task 129 S3 notices, Task 128 S3 artifact, Task 119 S3 candidate, Task 122 review/cases, Task 118 S3 seal, Task 129 S3 notice seal, Task 128 S3 artifact seal, Task 119 S3 seal, Task 122 final-digest signoff; Task 130 if independently released.
Wave 8 (parallel): Tasks 111, 112, 113, 114, 115 — blocked on owner Decision 4; frozen API allows independent stubbed builds; page imports graph lazily via frozen signature.
Wave 9 (serial): Task 116, Task 117 — real assembled app dependencies now present; chief is a declared serial frozen-file owner.
Integration S4 (serial): Task 118 S4 candidate, Task 129 S4 notices, Task 128 S4 artifact, Task 119 S4 candidate, Task 123 review/cases, Task 118 S4 seal, Task 129 S4 notice seal, Task 128 S4 artifact seal, Task 119 S4 seal, Task 123 final-digest signoff cumulative closure.
Final (serial): Task 130 — all suites and real-client/performance/platform/browser gates once per candidate.

No wave task owns a frozen path except the explicitly serial assembly, notice, packaging, kit and chief tasks. A leaf behavioral patch may name only its unique source-owner paths. Unmodified runtime modules retain upstream behavior; all are nevertheless inventoried, localized as needed and mapped to adapted semantic tests before their slice ships. The import/assembler audit refuses any unmapped capability; discovery that exceeds a bounded task requires an explicit plan amendment rather than an “all remaining” task.

---

### Task 1: Freeze provenance, baseline and shared schemas

**Files:** Create/modify only `docs/memory-port/design.md`, `docs/memory-port/baseline.json`, `skills/memory/scripts/maestro_memory/__init__.py`, `skills/memory/scripts/maestro_memory/contracts.py`, `skills/memory/scripts/maestro_memory/paths.py`, `skills/memory/scripts/maestro_memory/legacy_paths.py`, `skills/memory/scripts/maestro_memory/schema/transaction-v1.json`, `skills/memory/scripts/maestro_memory/schema/migration-v1.json`, `skills/memory/scripts/maestro_memory/schema/queue-v1.json`, `skills/memory/scripts/maestro_memory/schema/projection-v1.json`, `skills/memory/scripts/maestro_memory/schema/cutover-v1.json`, `skills/memory/scripts/maestro_memory/schema/active-release-v1.json`, `skills/memory/scripts/maestro_memory/cutover_state.py`, `skills/memory/scripts/maestro_memory/release_state.py`, `skills/memory/tests/support.py`, `skills/memory/tests/test_contracts.py`.
**Owns:** `docs/memory-port/design.md`, `docs/memory-port/baseline.json`, `skills/memory/scripts/maestro_memory/__init__.py`, `skills/memory/scripts/maestro_memory/contracts.py`, `skills/memory/scripts/maestro_memory/paths.py`, `skills/memory/scripts/maestro_memory/legacy_paths.py`, `skills/memory/scripts/maestro_memory/schema/transaction-v1.json`, `skills/memory/scripts/maestro_memory/schema/migration-v1.json`, `skills/memory/scripts/maestro_memory/schema/queue-v1.json`, `skills/memory/scripts/maestro_memory/schema/projection-v1.json`, `skills/memory/scripts/maestro_memory/schema/cutover-v1.json`, `skills/memory/scripts/maestro_memory/schema/active-release-v1.json`, `skills/memory/scripts/maestro_memory/cutover_state.py`, `skills/memory/scripts/maestro_memory/release_state.py`, `skills/memory/tests/support.py`, `skills/memory/tests/test_contracts.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S0.
**Blocked on:** Decision 3 for platform-specific paths/ACLs and support-matrix completion; Decision 5 for accepting the concrete reconciled baseline. Schema/reader and reconciliation-proposal work can proceed independently; no assumed answers.
**Interfaces:** Produce every frozen dataclass/schema above, `read_legacy_paths`, memory_home/project_id, read_cutover and read_active_release. baseline.json records owner decisions 1–7 with status=unresolved|answered and explicit answer/provenance; recommendations remain unresolved. Synthetic fixtures use visibly fictitious fork URLs and explicit filter/platform choices, never populate owner answers. `support.py`: `fixture_project() -> ContextManager[ProjectContext]`, `run_cli(root: Path, *args: str, stdin: str | None = None) -> CompletedProcess[str]`, `json_result(result) -> Json`, socket/process spies. Export a packaged-port test import path; never import vendor source.
**Example to copy:** `skills/chief/tests/test_chief_run.py` temporary workspace; `skills/wrap-up/SKILL.md` Skill paths lookup.

- [ ] Write failing cases with these named assertions: `test_common_dir_identity`: linked worktrees equal 24-hex ids; unrelated roots differ. `test_legacy_paths_precedence`: AGENTS before CLAUDE, one symlink target. `test_schemas_before_s2`: validate transaction/event/projection/migration/cutover/active-release examples. `test_cutover_missing_legacy`: missing means legacy, unknown versions/generations refuse writes. `test_active_release_reader_without_updater`: fixtures validate paths/digests/schema with no releases.py import. `test_unanswered_decisions_not_defaults`: recommendations never fill answers. `test_fixture_private_home`: no real home/credentials.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_contracts.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Copy full source URLs/SHAs and owner decisions into design.md; compare development 443198b and installed/origin 1.2.2 as text. Record exact prerequisite patch and nondecreasing release sequence in baseline.json; preserve concurrent changes. Review any concrete prerequisite merge separately before using it. Task 129 owns the skill guide at all slice checkpoints. Leave the support matrix unresolved and this task incomplete until Decision 3; concrete baseline acceptance is blocked on Decision 5 after the reconciliation patch is available for review.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_contracts.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/__init__.py skills/memory/scripts/maestro_memory/contracts.py skills/memory/scripts/maestro_memory/paths.py skills/memory/scripts/maestro_memory/legacy_paths.py skills/memory/scripts/maestro_memory/cutover_state.py skills/memory/scripts/maestro_memory/release_state.py skills/memory/tests/support.py skills/memory/tests/test_contracts.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 2: Import pristine source and static inventory

**Files:** Create/modify only `third_party/avenoxbeyin/src/**`, `third_party/avenoxbeyin/inventory.proposed.json`, `skills/memory/tests/test_inventory.py`.
**Owns:** `third_party/avenoxbeyin/src/**`, `third_party/avenoxbeyin/inventory.proposed.json`, `skills/memory/tests/test_inventory.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S0.
**Interfaces:** `inventory_tree(source: Path) -> Json` is a test-local static inventory reference; deliver inert full pinned source plus proposed file/command/argparse/test/surface classifications for assembler. Preserve tracked dotfiles and bytes; no original .git.
**Example to copy:** Pinned `scripts/beyin_v3.py` argparse tree, `docs/v3/RUNTIME.md` and source git tree as text.

- [ ] Write failing cases with these named assertions: `test_full_tracked_tree`: every tracked path/hash and test id present; source with top-level raise is never executed. `test_commands_include_nested_tokens`: capture clipboard/helpers and English aliases retain argument schemas.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_inventory.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Use the reviewed pinned source snapshot only. Classify every source into runtime/test/docs/template/setup/extension/asset with exact destination, capability, owner, slice and parity IDs. Raw shell/setup/web replacements remain accounted, not ignored. Any inventory row lacking a bounded owner blocks assembly; do not attach an unbounded “remaining” bucket.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_inventory.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_inventory.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 3: Implement exact-context assembler and fork source sync

**Files:** Create/modify only `scripts/memory-vendor.py`, `skills/memory/tests/test_vendor.py`, `docs/memory-port/upstream.md`.
**Owns:** `scripts/memory-vendor.py`, `skills/memory/tests/test_vendor.py`, `docs/memory-port/upstream.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S0.
**Blocked on:** Decision 1 (exact owner fork/channel) for real source sync, URL configuration and completion; only synthetic assembler tests may proceed before it is answered.
**Interfaces:** Implement all assembler signatures, defaults, schemas and CLI routes frozen above; `sync-source` reads fork URL/pin and never invokes source.
**Example to copy:** `skills/chief/scripts/chief-run.py` argparse/JSON style; toy source `print("Merhaba")` → catalog `Hello`.

- [ ] Write failing cases with these named assertions: `test_cli_defaults_and_slice_audits`: output-only build uses lock.slice; explicit/env slice precedence works, missing slice fails; check/audit each slice. `test_slice_module_closure`: future imports/routes/callbacks omitted. `test_release_decisions_required`: unanswered choices or fork placeholders fail --release for every candidate; synthetic fixture answers cannot satisfy a real release. `test_intermediate_hash_chain`: two serial patches chain, wrong pristine/intermediate hash fails. `test_parallel_source_owner_collision`: reject competing owners. `test_catalog_after_behavior`: exact postimage hashes. `test_representative_bump`: changed source rejects old patch; rebased patch + new behavior fixture passes. `test_two_builds_equal`: tree digests equal. `test_escape_and_import_denied`: source never executes.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_vendor.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Implement deterministic byte transforms, no fuzzy/regex substitutions. Dry-run combines all wave proposals and catches stack/catalog conflict before assembly. sync-source validates full ref belongs to configured fork checkout, refuses local edits and copies tracked bytes atomically. check/audit fail on missing due-slice parity, licenses, docs or translations. Implement check-decisions/validate_decisions from the frozen contract; due gates are Decisions 1/2/3/5 for S1+, Decision 4 additionally for S4, Decision 6 for real cutover, Decision 7 for build handoff. Compile per-slice module/command allowlists from commands.json and reject unenumerated import closure; never copy future modules into an earlier runtime. Record Decision A sync commands; do not fetch/push during planning.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_vendor.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q scripts/memory-vendor.py skills/memory/tests/test_vendor.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 4: English alias, card-key and companion compatibility kit

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/localization.py`, `skills/memory/locales/compatibility.json`, `skills/memory/tests/test_localization.py`, `skills/memory/tests/fixtures/legacy/cards.json`, `skills/memory/tests/fixtures/legacy/headings.json`.
**Owns:** `skills/memory/scripts/maestro_memory/localization.py`, `skills/memory/locales/compatibility.json`, `skills/memory/tests/test_localization.py`, `skills/memory/tests/fixtures/legacy/cards.json`, `skills/memory/tests/fixtures/legacy/headings.json`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** `message(key: str, **values: Any) -> str`; `normalize_command(argv: list[str]) -> list[str]`; `normalize_metadata(value: Json, *, legacy: bool = False) -> Json`; `resolve_companion(vault: Path, semantic_name: str) -> Path | None`. Sole owner of Yakala card-key/status aliases; catalog leaf tasks own literals only.
**Example to copy:** `template/.claude/scripts/beyin_v3_companion.py` NAMES/FLOORS/STARTERS; Yakala card decoder as data.

- [ ] Write failing cases with these named assertions: `test_card_keys`: baslik→title, ajan_isi→agent_task, differing aliases conflict. `test_rules_ambiguity`: differing Rules/Kurallar→ambiguous_companion; identical copies index once. `test_old_card_roundtrip`: retain original representation. `test_turkish_recall`: both analyzers preserved.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_localization.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Use semantic heading ids; preserve unknown headings, wikilinks, arbitrary facts/user prose. Keep old filenames in place; English new templates. Normalize nested aliases before dispatch without top-level collisions. Do not author patches against feature-owned source modules.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_localization.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/localization.py skills/memory/tests/test_localization.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 5: Catalog literals: beyin_v3, beyin_entry, _portalock

**Files:** Create/modify only `skills/memory/locales/fragments/scripts__beyin_v3.py.json`, `skills/memory/locales/fragments/scripts__beyin_entry.py.json`, `skills/memory/locales/fragments/template__.claude__scripts___portalock.py.json`, `skills/memory/tests/test_catalog_01.py`.
**Owns:** `skills/memory/locales/fragments/scripts__beyin_v3.py.json`, `skills/memory/locales/fragments/scripts__beyin_entry.py.json`, `skills/memory/locales/fragments/template__.claude__scripts___portalock.py.json`, `skills/memory/tests/test_catalog_01.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `scripts/beyin_v3.py`, `scripts/beyin_entry.py`, `template/.claude/scripts/_portalock.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `scripts/beyin_v3.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_01.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_01.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_01.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 6: Catalog literals: antigravity_hooks, beyin_v3, beyin_v3_audit

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__antigravity_hooks.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_audit.py.json`, `skills/memory/tests/test_catalog_02.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__antigravity_hooks.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_audit.py.json`, `skills/memory/tests/test_catalog_02.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/antigravity_hooks.py`, `template/.claude/scripts/beyin_v3.py`, `template/.claude/scripts/beyin_v3_audit.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/antigravity_hooks.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_02.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_02.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_02.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 7: Catalog literals: beyin_v3_bridge, beyin_v3_chat_backfill, beyin_v3_chat_trace

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_bridge.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_chat_backfill.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_chat_trace.py.json`, `skills/memory/tests/test_catalog_03.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_bridge.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_chat_backfill.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_chat_trace.py.json`, `skills/memory/tests/test_catalog_03.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_bridge.py`, `template/.claude/scripts/beyin_v3_chat_backfill.py`, `template/.claude/scripts/beyin_v3_chat_trace.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_bridge.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_03.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_03.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_03.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 8: Catalog literals: beyin_v3_checkpoint, beyin_v3_codex_sources, beyin_v3_compact

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_checkpoint.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_codex_sources.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_compact.py.json`, `skills/memory/tests/test_catalog_04.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_checkpoint.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_codex_sources.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_compact.py.json`, `skills/memory/tests/test_catalog_04.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_checkpoint.py`, `template/.claude/scripts/beyin_v3_codex_sources.py`, `template/.claude/scripts/beyin_v3_compact.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_checkpoint.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_04.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_04.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_04.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 9: Catalog literals: beyin_v3_companion, beyin_v3_context_fill, beyin_v3_continuity

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_companion.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_context_fill.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_continuity.py.json`, `skills/memory/tests/test_catalog_05.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_companion.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_context_fill.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_continuity.py.json`, `skills/memory/tests/test_catalog_05.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_companion.py`, `template/.claude/scripts/beyin_v3_context_fill.py`, `template/.claude/scripts/beyin_v3_continuity.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_companion.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_05.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_05.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_05.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 10: Catalog literals: beyin_v3_dedupe, beyin_v3_devices, beyin_v3_docx

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_dedupe.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_devices.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_docx.py.json`, `skills/memory/tests/test_catalog_06.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_dedupe.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_devices.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_docx.py.json`, `skills/memory/tests/test_catalog_06.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_dedupe.py`, `template/.claude/scripts/beyin_v3_devices.py`, `template/.claude/scripts/beyin_v3_docx.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_dedupe.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_06.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_06.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_06.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 11: Catalog literals: beyin_v3_evidence, beyin_v3_exclusions, beyin_v3_hatirla

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_evidence.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_exclusions.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hatirla.py.json`, `skills/memory/tests/test_catalog_07.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_evidence.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_exclusions.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hatirla.py.json`, `skills/memory/tests/test_catalog_07.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_evidence.py`, `template/.claude/scripts/beyin_v3_exclusions.py`, `template/.claude/scripts/beyin_v3_hatirla.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_evidence.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_07.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_07.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_07.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 12: Catalog literals: beyin_v3_hermes, beyin_v3_hermes_compat, beyin_v3_homepages

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hermes.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hermes_compat.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_homepages.py.json`, `skills/memory/tests/test_catalog_08.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hermes.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hermes_compat.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_homepages.py.json`, `skills/memory/tests/test_catalog_08.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_hermes.py`, `template/.claude/scripts/beyin_v3_hermes_compat.py`, `template/.claude/scripts/beyin_v3_homepages.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_hermes.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_08.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_08.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_08.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 13: Catalog literals: beyin_v3_hook, beyin_v3_hook_done, beyin_v3_hygiene

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hook.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hook_done.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hygiene.py.json`, `skills/memory/tests/test_catalog_09.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hook.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hook_done.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_hygiene.py.json`, `skills/memory/tests/test_catalog_09.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_hook.py`, `template/.claude/scripts/beyin_v3_hook_done.py`, `template/.claude/scripts/beyin_v3_hygiene.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_hook.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_09.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_09.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_09.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 14: Catalog literals: beyin_v3_index, beyin_v3_ingest_server, beyin_v3_jev

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_index.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_ingest_server.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_jev.py.json`, `skills/memory/tests/test_catalog_10.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_index.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_ingest_server.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_jev.py.json`, `skills/memory/tests/test_catalog_10.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_index.py`, `template/.claude/scripts/beyin_v3_ingest_server.py`, `template/.claude/scripts/beyin_v3_jev.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_index.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_10.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_10.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_10.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 15: Catalog literals: beyin_v3_jev_client, beyin_v3_jev_contracts, beyin_v3_journey

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_jev_client.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_jev_contracts.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_journey.py.json`, `skills/memory/tests/test_catalog_11.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_jev_client.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_jev_contracts.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_journey.py.json`, `skills/memory/tests/test_catalog_11.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_jev_client.py`, `template/.claude/scripts/beyin_v3_jev_contracts.py`, `template/.claude/scripts/beyin_v3_journey.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_jev_client.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_11.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_11.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_11.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 16: Catalog literals: beyin_v3_kapi, beyin_v3_kiro, beyin_v3_launchers

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_kapi.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_kiro.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_launchers.py.json`, `skills/memory/tests/test_catalog_12.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_kapi.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_kiro.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_launchers.py.json`, `skills/memory/tests/test_catalog_12.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_kapi.py`, `template/.claude/scripts/beyin_v3_kiro.py`, `template/.claude/scripts/beyin_v3_launchers.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_kapi.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_12.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_12.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_12.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 17: Catalog literals: beyin_v3_laya, beyin_v3_learning, beyin_v3_lint

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_laya.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_learning.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_lint.py.json`, `skills/memory/tests/test_catalog_13.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_laya.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_learning.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_lint.py.json`, `skills/memory/tests/test_catalog_13.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_laya.py`, `template/.claude/scripts/beyin_v3_learning.py`, `template/.claude/scripts/beyin_v3_lint.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_laya.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_13.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_13.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_13.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 18: Catalog literals: beyin_v3_managed, beyin_v3_memory_assessment, beyin_v3_migrate

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_managed.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_memory_assessment.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_migrate.py.json`, `skills/memory/tests/test_catalog_14.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_managed.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_memory_assessment.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_migrate.py.json`, `skills/memory/tests/test_catalog_14.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_managed.py`, `template/.claude/scripts/beyin_v3_memory_assessment.py`, `template/.claude/scripts/beyin_v3_migrate.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_managed.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_14.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_14.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_14.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 19: Catalog literals: beyin_v3_mutation, beyin_v3_note_metadata, beyin_v3_notes

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_mutation.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_note_metadata.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_notes.py.json`, `skills/memory/tests/test_catalog_15.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_mutation.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_note_metadata.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_notes.py.json`, `skills/memory/tests/test_catalog_15.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_mutation.py`, `template/.claude/scripts/beyin_v3_note_metadata.py`, `template/.claude/scripts/beyin_v3_notes.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_mutation.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_15.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_15.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_15.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 20: Catalog literals: beyin_v3_omp, beyin_v3_openbot, beyin_v3_opencode

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_omp.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_openbot.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_opencode.py.json`, `skills/memory/tests/test_catalog_16.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_omp.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_openbot.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_opencode.py.json`, `skills/memory/tests/test_catalog_16.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_omp.py`, `template/.claude/scripts/beyin_v3_openbot.py`, `template/.claude/scripts/beyin_v3_opencode.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_omp.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_16.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_16.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_16.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 21: Catalog literals: beyin_v3_parallel, beyin_v3_passage, beyin_v3_pi

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_parallel.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_passage.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_pi.py.json`, `skills/memory/tests/test_catalog_17.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_parallel.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_passage.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_pi.py.json`, `skills/memory/tests/test_catalog_17.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_parallel.py`, `template/.claude/scripts/beyin_v3_passage.py`, `template/.claude/scripts/beyin_v3_pi.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_parallel.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_17.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_17.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_17.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 22: Catalog literals: beyin_v3_preferences, beyin_v3_projections, beyin_v3_projects

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_preferences.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_projections.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_projects.py.json`, `skills/memory/tests/test_catalog_18.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_preferences.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_projections.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_projects.py.json`, `skills/memory/tests/test_catalog_18.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_preferences.py`, `template/.claude/scripts/beyin_v3_projections.py`, `template/.claude/scripts/beyin_v3_projects.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_preferences.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_18.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_18.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_18.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 23: Catalog literals: beyin_v3_recap, beyin_v3_receipt_preview, beyin_v3_references

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_recap.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_receipt_preview.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_references.py.json`, `skills/memory/tests/test_catalog_19.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_recap.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_receipt_preview.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_references.py.json`, `skills/memory/tests/test_catalog_19.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_recap.py`, `template/.claude/scripts/beyin_v3_receipt_preview.py`, `template/.claude/scripts/beyin_v3_references.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_recap.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_19.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_19.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_19.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 24: Catalog literals: beyin_v3_releases, beyin_v3_retention, beyin_v3_scheduled

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_releases.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_retention.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_scheduled.py.json`, `skills/memory/tests/test_catalog_20.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_releases.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_retention.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_scheduled.py.json`, `skills/memory/tests/test_catalog_20.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_releases.py`, `template/.claude/scripts/beyin_v3_retention.py`, `template/.claude/scripts/beyin_v3_scheduled.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_releases.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_20.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_20.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_20.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 25: Catalog literals: beyin_v3_secrets, beyin_v3_selftest, beyin_v3_shell_edits

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_secrets.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_selftest.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_shell_edits.py.json`, `skills/memory/tests/test_catalog_21.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_secrets.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_selftest.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_shell_edits.py.json`, `skills/memory/tests/test_catalog_21.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_secrets.py`, `template/.claude/scripts/beyin_v3_selftest.py`, `template/.claude/scripts/beyin_v3_shell_edits.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_secrets.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_21.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_21.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_21.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 26: Catalog literals: beyin_v3_skills, beyin_v3_source_paths, beyin_v3_sync

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_skills.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_source_paths.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_sync.py.json`, `skills/memory/tests/test_catalog_22.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_skills.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_source_paths.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_sync.py.json`, `skills/memory/tests/test_catalog_22.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_skills.py`, `template/.claude/scripts/beyin_v3_source_paths.py`, `template/.claude/scripts/beyin_v3_sync.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_skills.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_22.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_22.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_22.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 27: Catalog literals: beyin_v3_triage, beyin_v3_update, beyin_v3_usage

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_triage.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_update.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_usage.py.json`, `skills/memory/tests/test_catalog_23.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_triage.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_update.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_usage.py.json`, `skills/memory/tests/test_catalog_23.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_triage.py`, `template/.claude/scripts/beyin_v3_update.py`, `template/.claude/scripts/beyin_v3_usage.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_triage.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_23.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_23.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_23.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 28: Catalog literals: beyin_v3_web, beyin_v3_web_inventory, beyin_v3_web_ui

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_web.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_web_inventory.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_web_ui.py.json`, `skills/memory/tests/test_catalog_24.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_web.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_web_inventory.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_web_ui.py.json`, `skills/memory/tests/test_catalog_24.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_web.py`, `template/.claude/scripts/beyin_v3_web_inventory.py`, `template/.claude/scripts/beyin_v3_web_ui.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_web.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_24.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_24.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_24.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 29: Catalog literals: beyin_v3_workspaces, beyin_v3_writelog, beyin_v3_yakala

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_workspaces.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_writelog.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_yakala.py.json`, `skills/memory/tests/test_catalog_25.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_workspaces.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_writelog.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__beyin_v3_yakala.py.json`, `skills/memory/tests/test_catalog_25.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/beyin_v3_workspaces.py`, `template/.claude/scripts/beyin_v3_writelog.py`, `template/.claude/scripts/beyin_v3_yakala.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/beyin_v3_workspaces.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_25.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_25.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_25.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 30: Catalog literals: compile, flush, graf_kontrol

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__compile.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__flush.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__graf_kontrol.py.json`, `skills/memory/tests/test_catalog_26.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__compile.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__flush.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__graf_kontrol.py.json`, `skills/memory/tests/test_catalog_26.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/compile.py`, `template/.claude/scripts/flush.py`, `template/.claude/scripts/graf_kontrol.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/compile.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_26.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_26.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_26.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 31: Catalog literals: render_antigravity_hooks, render_codex_hooks

**Files:** Create/modify only `skills/memory/locales/fragments/template__.claude__scripts__render_antigravity_hooks.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__render_codex_hooks.py.json`, `skills/memory/tests/test_catalog_27.py`.
**Owns:** `skills/memory/locales/fragments/template__.claude__scripts__render_antigravity_hooks.py.json`, `skills/memory/locales/fragments/template__.claude__scripts__render_codex_hooks.py.json`, `skills/memory/tests/test_catalog_27.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce only catalog-v1 fragments for these exact sources: `template/.claude/scripts/render_antigravity_hooks.py`, `template/.claude/scripts/render_codex_hooks.py`. No behavior patches, semantic alias definitions or edits to central en.json.
**Example to copy:** `template/.claude/scripts/render_antigravity_hooks.py` first user-facing literal: `{source,pristine_sha256,entries:[{key:"<source-path>::<function>::<semantic-id>",literal:<exact source>,english:<English copy>,context:<function>,expected_count:1}],aliases:[]}`.

- [ ] Write failing cases with these named assertions: `test_exact_literal_counts`: each replacement identifies an exact source/context; unknown literal hash fails. `test_english_and_placeholders`: all placeholders preserved, no unreviewed ASCII Turkish. `test_legacy_allowlist`: identifiers/analyzers/notices/quoted user content explicitly retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_27.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only the listed files’ output/help/starter literals. Manually inspect ASCII Turkish. For formatted output, replace only the exact string literal token while preserving format placeholders/expression structure; nonliteral or semantic changes are a proposal to that source’s behavior owner, never an extra fragment edit schema. Assemble in disposable output with this proposal; prove English output and preserved parameters. Empty fragments are valid only with a reviewed no-user-text inventory explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_catalog_27.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_catalog_27.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 32: Project binding and setup handlers

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/binding.py`, `skills/memory/scripts/maestro_memory/features/setup.py`, `skills/memory/tests/test_binding.py`.
**Owns:** `skills/memory/scripts/maestro_memory/binding.py`, `skills/memory/scripts/maestro_memory/features/setup.py`, `skills/memory/tests/test_binding.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce resolve_project/bind_project and `features/setup.py::run(ctx: ProjectContext, argv: list[str]) -> Json` for init/bind. `--timezone` validates IANA; existing-project requires a local owned binding. init consumes Task 118 templates/map.json, copying only English packaged destinations to vault_relative_path; legacy_aliases are read compatibility only, never new filenames. Until assembly, test against a local in-test fixture of this frozen map shape, not an unfinished output.
**Example to copy:** `scripts/beyin_v3.py::default_state` as data; kit fixture_project.

- [ ] Write failing cases with these named assertions: `test_scope_identity`: worktree/moved/non-git paths match contract. `test_bind_does_not_grant`: feature workflows have no permission doc. `test_symlink_scope`: forged ids/path escapes rejected. `test_private_state_readonly_cache`: no cache writes. `test_init_english_template_map`: fresh vault uses Person.md/Rules.md/Rules-Detail.md and English skill directories; Turkish alias inputs never create Turkish filenames.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_binding.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Atomic bindings update under bindings lock. Shared vault mappings deny unscoped/other-project data. Never derive scope from remote URL or tracked config.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_binding.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/binding.py skills/memory/scripts/maestro_memory/features/setup.py skills/memory/tests/test_binding.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 33: Ordered writer fence, consistent backups and recovery

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/transactions.py`, `skills/memory/tests/test_transactions.py`.
**Owns:** `skills/memory/scripts/maestro_memory/transactions.py`, `skills/memory/tests/test_transactions.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Implement update_fence/writer_fence/backup_state/revalidate/recover as frozen; outer update lock precedes bindings, sorted project fences, then SQLite; ordinary writers never acquire it from inside a fence; fence record includes op id, generation and owner process nonce. Only this module implements lock order and atomic journal/pointer mechanics.
**Example to copy:** `template/.claude/scripts/_portalock.py` and `beyin_v3_notes.py` lock/atomic-replace patterns, copied into isolated tests.

- [ ] Write failing cases with these named assertions: `test_lock_order`: update→bindings→sorted projects→SQLite accepted; reverse acquisition and updating inside writer_fence rejected. `test_update_vs_writer_no_deadlock`: bounded wait with no lost committed writes. `test_two_writers`: both receipts survive. `test_wal_backup`: SQLite backup has all committed rows despite live WAL. `test_crash_each_state`: recover every D state. `test_external_edit_cas`: bytes changed after read preserved. `test_replace_and_fsync_failure`: old pointer stays valid.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_transactions.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Implement D protocol with bounded lock timeout, no stale lock stealing by PID alone, fsync and durable generation CAS. Directory membership is part of migration revalidation. External editors require cutover quiescence; reconciliation detects later edits without clobbering.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_transactions.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/transactions.py skills/memory/tests/test_transactions.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 34: Scope/prerequisite policy and configurable secret filter

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/policy.py`, `skills/memory/scripts/maestro_memory/capabilities.py`, `skills/memory/scripts/maestro_memory/features/capabilities.py`, `skills/memory/tests/test_policy.py`.
**Owns:** `skills/memory/scripts/maestro_memory/policy.py`, `skills/memory/scripts/maestro_memory/capabilities.py`, `skills/memory/scripts/maestro_memory/features/capabilities.py`, `skills/memory/tests/test_policy.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Blocked on:** Decision 2 (secret-filter default); test both explicit settings independently, but do not select or ship a default before the owner answers.
**Interfaces:** Produce require/sanitize, CAPABILITIES and capability-status handler. Capability registry is availability metadata, not an opt-in ACL. boundary repo-export always excludes private records/credentials even if storage filtering is off.
**Example to copy:** `template/.claude/scripts/beyin_v3_secrets.py` patterns; literal secret fixtures created in temporary memory only.

- [ ] Write failing cases with these named assertions: `test_available_without_grants`: capture/scoring/ingest/update prerequisites checked without enable. `test_filter_setting_both_values`: on rejects writes/redacts imports; off permits upstream storage behavior. `test_no_secret_in_logs_or_export`: either setting excludes keys/private output. `test_unknown_capability`: validation error. `test_source_injection_is_data`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_policy.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Recommend filtering on in every profile, conditional on owner approval. Credentials runtime env/keychain only, never argv/logs. Scope applies before source reads/imports; user-disabled preference maps exit3, prerequisite exit6. Remove managed_by_maestro self-update rejection.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_policy.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/policy.py skills/memory/scripts/maestro_memory/capabilities.py skills/memory/scripts/maestro_memory/features/capabilities.py skills/memory/tests/test_policy.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 35: Preferences handler and upstream mode preservation

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/preferences.py`, `skills/memory/tests/test_preferences.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/preferences.py`, `skills/memory/tests/test_preferences.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Blocked on:** Decision 2 (secret-filter default); no recommendation becomes a baseline value implicitly.
**Interfaces:** `run(ctx: ProjectContext, argv: list[str]) -> Json` handles preferences --secret-filter on|off, --note-language en, provider/mode settings; local state versioned JSON. Modes do not imply project feature grants.
**Example to copy:** `template/.claude/scripts/beyin_v3_preferences.py` parser/defaults.

- [ ] Write failing cases with these named assertions: `test_secret_default_owner_choice`: matches baseline decision. `test_modes_roundtrip`: upstream off/shadow/on retained. `test_repo_cannot_redirect_update`: fork config immutable to tracked suggestions. `test_no_key_persistence`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_preferences.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Preserve supported upstream preference arguments from inventory; select English note-language guidance without translating stored prose. Validate provider URLs and redacted diagnostics.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_preferences.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/preferences.py skills/memory/tests/test_preferences.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 36: Scoped notes, tasks, receipts and index adapter

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/storage.py`, `skills/memory/scripts/maestro_memory/features/core.py`, `third_party/avenoxbeyin/patches/core.json`, `skills/memory/tests/test_storage.py`.
**Owns:** `skills/memory/scripts/maestro_memory/storage.py`, `skills/memory/scripts/maestro_memory/features/core.py`, `third_party/avenoxbeyin/patches/core.json`, `skills/memory/tests/test_storage.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** `execute(ctx: ProjectContext, command: str, args: Json) -> Json`; `features/core.py::run(ctx: ProjectContext, argv: list[str]) -> Json` handles note-create/read/edit, task-create/update, receipt, history and status; argv[0] is the canonical route token restored by dispatch, remaining arguments follow inventory schemas. history returns scoped receipt chronology; status returns scoped counts/index freshness with no mutation. It calls engine.invoke, which calls storage.execute; no recursive handler dispatch. Until Task 37 finishes, core.run unit tests inject a local stub of the frozen invoke signature; Task 37 then tests the real core.run→invoke→storage path. Sole behavior patch owner of `scripts/beyin_v3.py` and `template/.claude/scripts/beyin_v3.py`; patch only explicit vault/state, scoped allowlisted dispatch, slice-pruned imports/callbacks and catalog integration seams, preserving source algorithms.
**Example to copy:** `scripts/beyin_v3.py::main(argv=None, return_result=False, outside_check=True)` and `beyin_v3_notes.py` expected-SHA payload.

- [ ] Write failing cases with these named assertions: `test_note_task_receipt_roundtrip`: pinned payloads work. `test_stale_sha_revision`: exit2 no changed bytes. `test_receipt_immutable_idempotent`: duplicate ids once. `test_rebuild`: deleting index loses no Markdown. `test_private_superseded_rejected`: retrieval gates remain. `test_history_status_handlers`: real scoped chronology/counts, no writes. `test_runtime_main_rejects_future`: direct reviewed main invocation of update/check-update/ingest/capture aliases in S1/S2 returns exit5 before any import, process or network activity.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_storage.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Call reviewed packaged runtime with explicit vault/state and source argument schemas; central transaction fence around mutation, runtime own locks follow compatible order. No import of original vendor tree. Prune upstream main to the selected commands.json slice allowlist; eager imports, nested routes and lifecycle callbacks cannot reach future modules. Allowlisted runtime files not requiring behavioral divergence stay pristine plus localization; record exact source hashes.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_storage.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/storage.py skills/memory/scripts/maestro_memory/features/core.py skills/memory/tests/test_storage.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 37: Engine invocation and bounded multilingual retrieval

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/engine.py`, `skills/memory/scripts/maestro_memory/features/retrieval.py`, `skills/memory/tests/test_engine.py`.
**Owns:** `skills/memory/scripts/maestro_memory/engine.py`, `skills/memory/scripts/maestro_memory/features/retrieval.py`, `skills/memory/tests/test_engine.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1.
**Interfaces:** Produce invoke/retrieve and `features/retrieval.py::run(ctx: ProjectContext, argv: list[str]) -> Json` for recall/remember/context, consuming storage.execute and policy. Dispatch restores the canonical route token as argv[0]. recall uses retrieve; context uses its bounded cited envelope; remember validates the inventoried note-write payload and calls invoke, preserving the upstream schema. invoke accepts only current-slice canonical runtime_commands and never forwards arbitrary upstream commands. Reads/mutations share scope/audience sanitization; no adapter bypasses this API.
**Example to copy:** `template/.claude/scripts/beyin_v3.py` lexical/BM25 and freshness gates.

- [ ] Write failing cases with these named assertions: `test_cross_project_empty`: foreign private marker returns records=[]. `test_budget`: <=10 records/5000 chars by default. `test_multilingual_names`: Turkish/English/name matches retained. `test_deleted_source_not_recalled`. `test_cache_upgrade_preserves_vault`. `test_retrieval_routes_owned`: recall/context/remember exercise the named handler with real scoped results. `test_real_core_handler_engine_storage`: each Task 36 route runs through the completed invoke/storage boundary without the earlier unit stub. `test_invoke_allowlist`: unknown/future/alias bypass attempts cannot call storage or import future runtime modules.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_engine.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Pin reviewed runtime digest for each call, pass all state explicitly, filter citations/source IDs; do not expose absolute state paths in context.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_engine.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/engine.py skills/memory/scripts/maestro_memory/features/retrieval.py skills/memory/tests/test_engine.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 38: Local operations: sync/reindex/session-writes

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/sync.py`, `third_party/avenoxbeyin/patches/sync.json`, `skills/memory/tests/test_sync.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/sync.py`, `third_party/avenoxbeyin/patches/sync.json`, `skills/memory/tests/test_sync.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `sync(ctx: ProjectContext, *, rebuild: bool = False) -> Json`; handler `run(ctx, argv) -> Json` preserves inventory argument schemas for sync/reindex/session-writes. Sole behavioral patch owner for `template/.claude/scripts/beyin_v3_sync.py`, `template/.claude/scripts/beyin_v3_index.py`, `template/.claude/scripts/beyin_v3_writelog.py`.
**Example to copy:** `template/.claude/scripts/beyin_v3_sync.py` CLI behavior and its pinned source tests, adapted into port-only fixture.

- [ ] Write failing cases with these named assertions: `test_sync_parity`: source edits reconcile once; deleted sources stop recall; write hashes match. `test_scope_and_filter`: cross-project/private data excluded.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_sync.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this named family via engine.invoke, ordered writer fence and exact source arguments; keep dry-run/backup where relevant. Patch data may be empty where adapter suffices, but every source-test mapping and allowed workflow must be exercised.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_sync.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/sync.py skills/memory/tests/test_sync.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 39: Local operations: recover-views/receipt-forget-preview

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/recovery.py`, `third_party/avenoxbeyin/patches/recovery.json`, `skills/memory/tests/test_recovery.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/recovery.py`, `third_party/avenoxbeyin/patches/recovery.json`, `skills/memory/tests/test_recovery.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `recover_views(ctx: ProjectContext, *, dry_run: bool = True) -> Json`; handler `run(ctx, argv) -> Json` preserves inventory argument schemas for recover-views/receipt-forget-preview. Sole behavioral patch owner for `template/.claude/scripts/beyin_v3_projections.py`, `template/.claude/scripts/beyin_v3_receipt_preview.py`.
**Example to copy:** `template/.claude/scripts/beyin_v3_projections.py` CLI behavior and its pinned source tests, adapted into port-only fixture.

- [ ] Write failing cases with these named assertions: `test_recovery_parity`: dry-run untouched; projections replay once; preview never deletes. `test_scope_and_filter`: cross-project/private data excluded.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_recovery.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this named family via engine.invoke, ordered writer fence and exact source arguments; keep dry-run/backup where relevant. Patch data may be empty where adapter suffices, but every source-test mapping and allowed workflow must be exercised.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_recovery.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/recovery.py skills/memory/tests/test_recovery.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 40: Local operations: doctor/selftest/recap/journey

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/diagnostics.py`, `third_party/avenoxbeyin/patches/diagnostics.json`, `skills/memory/tests/test_diagnostics.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/diagnostics.py`, `third_party/avenoxbeyin/patches/diagnostics.json`, `skills/memory/tests/test_diagnostics.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `diagnose(ctx: ProjectContext, *, command: str) -> Json`; handler `run(ctx, argv) -> Json` preserves inventory argument schemas for doctor/selftest/recap/journey. Sole behavioral patch owner for `template/.claude/scripts/beyin_v3_selftest.py`, `template/.claude/scripts/beyin_v3_recap.py`, `template/.claude/scripts/beyin_v3_journey.py`.
**Example to copy:** `template/.claude/scripts/beyin_v3_selftest.py` CLI behavior and its pinned source tests, adapted into port-only fixture.

- [ ] Write failing cases with these named assertions: `test_diagnostics_parity`: missing dependency is remedy; recap cites receipts; journey chronology stable. `test_scope_and_filter`: cross-project/private data excluded.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_diagnostics.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this named family via engine.invoke, ordered writer fence and exact source arguments; keep dry-run/backup where relevant. Patch data may be empty where adapter suffices, but every source-test mapping and allowed workflow must be exercised.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_diagnostics.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/diagnostics.py skills/memory/tests/test_diagnostics.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 41: Local operations: audit/triage/retention

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/hygiene.py`, `third_party/avenoxbeyin/patches/hygiene.json`, `skills/memory/tests/test_hygiene.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/hygiene.py`, `third_party/avenoxbeyin/patches/hygiene.json`, `skills/memory/tests/test_hygiene.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `maintain(ctx: ProjectContext, *, command: str, dry_run: bool = True) -> Json`; handler `run(ctx, argv) -> Json` preserves inventory argument schemas for audit/triage/retention. Sole behavioral patch owner for `template/.claude/scripts/beyin_v3_hygiene.py`, `template/.claude/scripts/beyin_v3_dedupe.py`, `template/.claude/scripts/beyin_v3_retention.py`.
**Example to copy:** `template/.claude/scripts/beyin_v3_hygiene.py` CLI behavior and its pinned source tests, adapted into port-only fixture.

- [ ] Write failing cases with these named assertions: `test_hygiene_parity`: no source loss; duplicates preserve distinct content; retention backs up. `test_scope_and_filter`: cross-project/private data excluded.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_hygiene.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this named family via engine.invoke, ordered writer fence and exact source arguments; keep dry-run/backup where relevant. Patch data may be empty where adapter suffices, but every source-test mapping and allowed workflow must be exercised.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_hygiene.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/hygiene.py skills/memory/tests/test_hygiene.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 42: Local operations: companion-compact/state-compact/mutation-queue/checkpoint/session-undo

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/compact.py`, `third_party/avenoxbeyin/patches/compact.json`, `skills/memory/tests/test_compact.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/compact.py`, `third_party/avenoxbeyin/patches/compact.json`, `skills/memory/tests/test_compact.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `compact(ctx: ProjectContext, *, command: str, dry_run: bool = True) -> Json`; handler `run(ctx, argv) -> Json` preserves inventory argument schemas for companion-compact/state-compact/mutation-queue/checkpoint/session-undo. Sole behavioral patch owner for `template/.claude/scripts/beyin_v3_compact.py`, `template/.claude/scripts/beyin_v3_mutation.py`, `template/.claude/scripts/beyin_v3_checkpoint.py`.
**Example to copy:** `template/.claude/scripts/beyin_v3_compact.py` CLI behavior and its pinned source tests, adapted into port-only fixture.

- [ ] Write failing cases with these named assertions: `test_compact_parity`: history ids preserved; mutation retries once; session-undo plan-only. `test_scope_and_filter`: cross-project/private data excluded.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_compact.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this named family via engine.invoke, ordered writer fence and exact source arguments; keep dry-run/backup where relevant. Patch data may be empty where adapter suffices, but every source-test mapping and allowed workflow must be exercised.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_compact.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/compact.py skills/memory/tests/test_compact.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 43: Local operations: learn/feedback/goal/evidence

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/learning.py`, `third_party/avenoxbeyin/patches/learning.json`, `skills/memory/tests/test_learning.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/learning.py`, `third_party/avenoxbeyin/patches/learning.json`, `skills/memory/tests/test_learning.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `organize(ctx: ProjectContext, *, command: str, payload: Json) -> Json`; handler `run(ctx, argv) -> Json` preserves inventory argument schemas for learn/feedback/goal/evidence. Sole behavioral patch owner for `template/.claude/scripts/beyin_v3_learning.py`, `template/.claude/scripts/beyin_v3_evidence.py`, `template/.claude/scripts/beyin_v3_references.py`.
**Example to copy:** `template/.claude/scripts/beyin_v3_learning.py` CLI behavior and its pinned source tests, adapted into port-only fixture.

- [ ] Write failing cases with these named assertions: `test_learning_parity`: strict task evidence; claims not proof; staged learning preserves citations. `test_scope_and_filter`: cross-project/private data excluded.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_learning.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this named family via engine.invoke, ordered writer fence and exact source arguments; keep dry-run/backup where relevant. Patch data may be empty where adapter suffices, but every source-test mapping and allowed workflow must be exercised.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_learning.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/learning.py skills/memory/tests/test_learning.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 44: Local operations: workspace/project-scope/homepage-create/moc

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/workspace.py`, `third_party/avenoxbeyin/patches/workspace.json`, `skills/memory/tests/test_workspace.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/workspace.py`, `third_party/avenoxbeyin/patches/workspace.json`, `skills/memory/tests/test_workspace.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `workspace(ctx: ProjectContext, *, command: str, payload: Json) -> Json`; handler `run(ctx, argv) -> Json` preserves inventory argument schemas for workspace/project-scope/homepage-create/moc. Sole behavioral patch owner for `template/.claude/scripts/beyin_v3_workspaces.py`, `template/.claude/scripts/beyin_v3_projects.py`, `template/.claude/scripts/beyin_v3_homepages.py`.
**Example to copy:** `template/.claude/scripts/beyin_v3_workspaces.py` CLI behavior and its pinned source tests, adapted into port-only fixture.

- [ ] Write failing cases with these named assertions: `test_workspace_parity`: two-way homepage conflict; read-only source untouched; Obsidian links preserved. `test_scope_and_filter`: cross-project/private data excluded. `test_obsidian_links_preserved`: homepage update preserves wikilinks, embeds, aliases and backlinks without rewriting user prose.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_workspace.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this named family via engine.invoke, ordered writer fence and exact source arguments; keep dry-run/backup where relevant. Patch data may be empty where adapter suffices, but every source-test mapping and allowed workflow must be exercised.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_workspace.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/workspace.py skills/memory/tests/test_workspace.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 45: Local operations: skill-sync/skill-import/chat-trace/chat-backfill

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/skills.py`, `third_party/avenoxbeyin/patches/skills.json`, `skills/memory/tests/test_skills.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/skills.py`, `third_party/avenoxbeyin/patches/skills.json`, `skills/memory/tests/test_skills.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `import_sources(ctx: ProjectContext, *, command: str, paths: list[str]) -> Json`; handler `run(ctx, argv) -> Json` preserves inventory argument schemas for skill-sync/skill-import/chat-trace/chat-backfill. Sole behavioral patch owner for `template/.claude/scripts/beyin_v3_skills.py`, `template/.claude/scripts/beyin_v3_chat_trace.py`, `template/.claude/scripts/beyin_v3_chat_backfill.py`.
**Example to copy:** `template/.claude/scripts/beyin_v3_skills.py` CLI behavior and its pinned source tests, adapted into port-only fixture.

- [ ] Write failing cases with these named assertions: `test_skills_parity`: explicit paths only; no transcript sweep; idempotent imports without grants. `test_scope_and_filter`: cross-project/private data excluded.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_skills.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this named family via engine.invoke, ordered writer fence and exact source arguments; keep dry-run/backup where relevant. Patch data may be empty where adapter suffices, but every source-test mapping and allowed workflow must be exercised.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_skills.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/skills.py skills/memory/tests/test_skills.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 46: Local operations: devices/usage/lint

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/devices.py`, `third_party/avenoxbeyin/patches/devices.json`, `skills/memory/tests/test_devices.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/devices.py`, `third_party/avenoxbeyin/patches/devices.json`, `skills/memory/tests/test_devices.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `report(ctx: ProjectContext, *, command: str) -> Json`; handler `run(ctx, argv) -> Json` preserves inventory argument schemas for devices/usage/lint. Sole behavioral patch owner for `template/.claude/scripts/beyin_v3_devices.py`, `template/.claude/scripts/beyin_v3_usage.py`, `template/.claude/scripts/beyin_v3_lint.py`.
**Example to copy:** `template/.claude/scripts/beyin_v3_devices.py` CLI behavior and its pinned source tests, adapted into port-only fixture.

- [ ] Write failing cases with these named assertions: `test_devices_parity`: sync exports source not SQLite/locks; usage no prompt/key; lint reports links. `test_scope_and_filter`: cross-project/private data excluded.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_devices.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this named family via engine.invoke, ordered writer fence and exact source arguments; keep dry-run/backup where relevant. Patch data may be empty where adapter suffices, but every source-test mapping and allowed workflow must be exercised.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_devices.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/devices.py skills/memory/tests/test_devices.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 47: Read-only migration inventory and deterministic staging

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/migration_plan.py`, `skills/memory/tests/test_migration_plan.py`, `skills/memory/tests/fixtures/migration/legacy.json`.
**Owns:** `skills/memory/scripts/maestro_memory/migration_plan.py`, `skills/memory/tests/test_migration_plan.py`, `skills/memory/tests/fixtures/migration/legacy.json`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `plan_migration(ctx: ProjectContext, legacy_memory: Path, legacy_learnings: Path) -> Json`; `stage_migration(ctx: ProjectContext, plan: Json, destination: Path) -> Json`. Consume frozen schemas and kit legacy_paths.
**Example to copy:** Existing wrap-up daily/learnings shapes and `template/.claude/scripts/beyin_v3_migrate.py` as data.

- [ ] Write failing cases with these named assertions: `test_plan_no_writes`: source bytes/binding unchanged. `test_twice_zero`: identical plan imports zero. `test_reversals_provenance`: sections/reversals kept. `test_bom_crlf_unicode`: original backup bytes exact. `test_secret_copy_setting`: configured filter applied.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_migration_plan.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Inventory scope, directory membership and hashes, reject nested destination/path escapes; deterministic section IDs and explicit wikilinks, no model rewrite or silent fuzzy dedup. Staging does not activate new primary workflow.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_migration_plan.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/migration_plan.py skills/memory/tests/test_migration_plan.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 48: Migration activation, rollback and editor reconciliation

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/migration.py`, `skills/memory/scripts/maestro_memory/features/migrate.py`, `skills/memory/tests/test_migration.py`.
**Owns:** `skills/memory/scripts/maestro_memory/migration.py`, `skills/memory/scripts/maestro_memory/features/migrate.py`, `skills/memory/tests/test_migration.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `apply_migration(plan: Json) -> Json`; `rollback_migration(manifest: Path) -> Json`; handler `migrate plan|apply|rollback`. Use transactions and migration_plan; activation here marks imported store ready, primary workflow remains legacy until cutover.
**Example to copy:** Frozen D states and transaction fault-injection tests; call `backup_state`, not raw file copy.

- [ ] Write failing cases with these named assertions: `test_hash_and_membership_revalidation`: changed/new source refuses activation. `test_backup_wal_consistent`: committed records recover. `test_editor_after_verify`: CAS/rescan conflict preserves bytes. `test_crash_activation`: pointer generation resolves. `test_rollback_later_edits`: never erase user changes.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_migration.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Fence hooks/wrap-up/queue, create private complete vault/state/legacy/instructions backup, fsync stages and journal, read-back counts/links/scope. A stale inventory leaves old binding/workflow intact. Persist conflict/recovery state for CLI diagnosis.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_migration.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/migration.py skills/memory/scripts/maestro_memory/features/migrate.py skills/memory/tests/test_migration.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 49: Durable event queue and runtime upgrade recovery

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/queue.py`, `skills/memory/tests/test_queue.py`.
**Owns:** `skills/memory/scripts/maestro_memory/queue.py`, `skills/memory/tests/test_queue.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `enqueue(ctx, event: Json) -> str`; `drain(ctx, *, limit: int = 100) -> Json`. Consume frozen queue schema, transactions and engine.
**Example to copy:** `template/.claude/scripts/beyin_v3_hook.py` queued event/idempotency shapes as data.

- [ ] Write failing cases with these named assertions: `test_duplicate_once`: identical session/sequence processed once. `test_upgrade_drain`: old digest drains and restart resumes schema-versioned jobs. `test_queue_crash`: no lost receipt. `test_fence_wait`: migration and wrap serialize without deadlock.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_queue.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Persist append/retry state under project fence, bounded job payloads, runtime/schema compatibility; never persist cache executable path or raw secrets.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_queue.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/queue.py skills/memory/tests/test_queue.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 50: Bounded shared lifecycle and Claude wrapper

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/lifecycle.py`, `skills/memory/scripts/maestro_memory/features/session.py`, `skills/memory/scripts/claude-hook.py`, `skills/memory/tests/test_lifecycle.py`, `skills/memory/references/codex.md`.
**Owns:** `skills/memory/scripts/maestro_memory/lifecycle.py`, `skills/memory/scripts/maestro_memory/features/session.py`, `skills/memory/scripts/claude-hook.py`, `skills/memory/tests/test_lifecycle.py`, `skills/memory/references/codex.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `handle_event(ctx: ProjectContext, event: str, payload: Json) -> Json`; session start|checkpoint|end --harness claude|codex --session ID. Sole hook entrypoint is claude-hook.py; consumes queue/engine. No enable step for a bound project.
**Example to copy:** `scripts/install_v3.py` current client event shapes and `beyin_v3_hook.py` bounded context/delivery bookkeeping.

- [ ] Write failing cases with these named assertions: `test_bound_hook_active_unbound_noop`; `test_client_payloads`; `test_duplicate_stop_end_once`; `test_two_sessions`; `test_timeout_2s`: enqueue slow work, bounded snapshot or abstain. `test_end_invents_no_receipt`: no summary→no knowledge.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_lifecycle.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port bootstrap/continuity/dedupe/write-observation through engine; lifecycle release-check calls the owner-source adapter via engine only once S3 is available, never imports/spawns the original upstream release worker in S2; no second Stop loop, feedback prompt or automatic whole-chat persistence. Malformed/large/recursive events return bounded diagnostics; preserve manual Codex parity.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_lifecycle.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/lifecycle.py skills/memory/scripts/maestro_memory/features/session.py skills/memory/scripts/claude-hook.py skills/memory/tests/test_lifecycle.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 51: Receipt writer, sanitized optional exports and wrap-up adapter

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/wrap.py`, `skills/memory/scripts/maestro_memory/export.py`, `skills/memory/scripts/maestro_memory/features/wrap.py`, `skills/wrap-up/scripts/memory-wrap.py`, `skills/wrap-up/SKILL.md`, `tests/wrap-up.test.sh`, `skills/memory/tests/test_wrap.py`.
**Owns:** `skills/memory/scripts/maestro_memory/wrap.py`, `skills/memory/scripts/maestro_memory/export.py`, `skills/memory/scripts/maestro_memory/features/wrap.py`, `skills/wrap-up/scripts/memory-wrap.py`, `skills/wrap-up/SKILL.md`, `tests/wrap-up.test.sh`, `skills/memory/tests/test_wrap.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce finish/project_session using Task 1 read_cutover; `export_session(ctx: ProjectContext, receipt_id: str, destination: Path) -> Json`; adapter `memory-wrap.py --project PATH --file PATH [--engine PATH]`; `wrap --file JSON`, `export-session --receipt ID --out RELPATH`. No compat export commands.
**Example to copy:** Existing `skills/wrap-up/SKILL.md` same-day append/reversal/one-line pointer rules; shared wrap payload above.

- [ ] Write failing cases with these named assertions: `test_before_cutover_legacy_workflow_unchanged`: missing/legacy cutover-v1 fixture selects existing workflow, new engine does not export old files. `test_cutover_reader_contract`: synthetic active-state fixture selects new writer; malformed state fails closed; this tests routing without a Task 52 implementation dependency. `test_concurrent_wrapups`: both histories. `test_private_export_and_commit_selection`: sentinel/private key absent in tracked output and returned stage paths. `test_projection_crash_conflict`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_wrap.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Keep feedback/learning judgment in skill, deterministic writing/selection in adapter. One recoverable receipt/projector transaction; after cutover a path-free receipt Last Session pointer, no private absolute vault path. Standalone legacy wrap-up still works without downloading memory. Memory never stages/commits; adapter returns sanitized export allowlist only for separately authorized docs commits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_wrap.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/wrap.py skills/memory/scripts/maestro_memory/export.py skills/memory/scripts/maestro_memory/features/wrap.py skills/wrap-up/scripts/memory-wrap.py skills/memory/tests/test_wrap.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 52: Dated pre-PR check cutover and retirement of old writes

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/cutover.py`, `skills/memory/scripts/maestro_memory/features/cutover.py`, `skills/memory/scripts/maestro_memory/features/readiness.py`, `skills/memory/tests/test_cutover.py`, `docs/memory-port/cutover.md`.
**Owns:** `skills/memory/scripts/maestro_memory/cutover.py`, `skills/memory/scripts/maestro_memory/features/cutover.py`, `skills/memory/scripts/maestro_memory/features/readiness.py`, `skills/memory/tests/test_cutover.py`, `docs/memory-port/cutover.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** `plan_cutover(ctx: ProjectContext, *, date: str, consumer_check: Path) -> Json`; `apply_cutover(plan: Json) -> Json`; `rollback_cutover(manifest: Path) -> Json`; `check_ready(ctx: ProjectContext, *, date: str) -> Json`. Consume Task 1 cutover-v1/read_cutover and Task 127 `install_launcher(home: Path, packaged_entry: Path) -> Path`; persist only schema-valid cutover state. Canonical readiness entry is memory.py check-ready via the installed stable launcher; no check-ready.py. Consumer patch paths/hashes are data in plan; no consumer file is owned by this plugin build task.
**Example to copy:** `tests/wrap-up.test.sh` configured daily path fixture; fixture pre-PR hook `test -s "$memory/$date.md"` becomes CLI exit-code check.

- [ ] Write failing cases with these named assertions: `test_after_cutover_single_writer`: apply a real fixture cutover, send same wrap payload twice→one receipt/day section and no legacy writes. `test_hook_after_plugin_update`: unset CLAUDE_PLUGIN_ROOT and empty PATH except fixture Python; replace/register plugin cache A with B, remove A, then switch active owner artifact; unchanged consumer hook reaches the current validated memory.py each time; stale/missing/digest-mismatched target fails with remedy. `test_before_date_no_edits`: old hook/files unchanged. `test_new_day_requires_real_receipt`: missing/empty/wrong-project/pending fail, complete day passes. `test_midnight_dst`: project timezone. `test_hook_then_writer_atomic_cutover`: final catch-up+readiness+patch verify before switching; failure restores hook/old workflow. `test_no_legacy_exports_after_cutover`; `test_stop_reminder_uses_new_memory`: no legacy file creation instruction after cutover; `test_prepr_detection_preserved`: ordinary Bash passes and missing daily receipt denies actual gh pr create with the existing compound-call explanation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_cutover.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: For the Tap2Task pilot, generate exact-path proposals for `.claude/hooks/pre-pr-wrapup.sh`, `.claude/hooks/context-wrap-up.sh`, `.claude/settings.json` (registration references only), and `AGENTS.md`/its `CLAUDE.md` symlink. Preserve pre-PR Bash/gh detection and compound-call denial, Stop recursion guard/context threshold and unrelated settings; change readiness lookup/reminder copy to the new memory command/receipt after cutover. Test both hooks against the real fixture payload formats. These are explicit consumer patch targets, not files this maestro build may edit. Generate hooks with a shell-quoted absolute Python interpreter and absolute stable launcher path from install_launcher, never a cache path or CLAUDE_PLUGIN_ROOT. Include launcher digest/schema registration and validated packaged fallback in the manifest; exercise actual repo-settings execution. Generate the reviewable hook/instructions/Skill paths patch and exact path manifest; apply only when real repo/date is selected and separately authorized. Quiesce external editors, fence writers, final catch-up reingest/hash check; run old/new checks side-by-side, ensure new failure cases, apply hook then switch wrap-up writer and verify read-back. Keep historical files, retire legacy writes/check dependency, no standing exports. Recovery restores only unchanged produced files and keeps newer receipts.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_cutover.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/cutover.py skills/memory/scripts/maestro_memory/features/cutover.py skills/memory/scripts/maestro_memory/features/readiness.py skills/memory/tests/test_cutover.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 53: Multiprocess migration, wrap-up, hooks and Obsidian races

**Files:** Create/modify only `skills/memory/tests/test_memory_concurrency.py`.
**Owns:** `skills/memory/tests/test_memory_concurrency.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Use the real transactions/migration/queue/wrap/cutover APIs with separate processes and deterministic barrier files in fixture home; no production code ownership.
**Example to copy:** `test_transactions.py` fault points; copy source edit with atomic rename as Obsidian simulation.

- [ ] Write failing cases with these named assertions: `test_migrate_vs_two_wrapups`: serializable receipts, no deadlock. `test_hook_queue_during_cutover`: event processed once against correct generation. `test_obsidian_edit_before_activation`: conflict, no overwritten bytes. `test_obsidian_edit_after_hash_before_pointer`: CAS/rescan conflict preserved. `test_kill_after_sqlite_backup_and_activation`: deterministic recovery. `test_wal_backup_concurrent_writer`: all committed pre-fence records retained.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_memory_concurrency.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Run at least 20 deterministic interleavings per case with timeouts; assert journal terminal state, counts/source hashes and both session IDs. Test external editor quiescence refusal explicitly; do not assume cooperative locks protect outside edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_memory_concurrency.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_memory_concurrency.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 54: English references batch 1

**Files:** Create/modify only `skills/memory/references/upstream/CONTRIBUTING.md`, `skills/memory/references/upstream/README.md`, `skills/memory/references/upstream/SETUP-ANTIGRAVITY.md`, `skills/memory/references/upstream/SETUP-V3.md`, `skills/memory/tests/test_docs_01.py`.
**Owns:** `skills/memory/references/upstream/CONTRIBUTING.md`, `skills/memory/references/upstream/README.md`, `skills/memory/references/upstream/SETUP-ANTIGRAVITY.md`, `skills/memory/references/upstream/SETUP-V3.md`, `skills/memory/tests/test_docs_01.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `CONTRIBUTING.md`, `README.md`, `SETUP-ANTIGRAVITY.md`, `SETUP-V3.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `CONTRIBUTING.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_01.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_01.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_01.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 55: English references batch 2

**Files:** Create/modify only `skills/memory/references/upstream/SETUP-WINDOWS.md`, `skills/memory/references/upstream/SETUP.md`, `skills/memory/references/upstream/beyin.md`, `skills/memory/references/upstream/docs/COMMUNITY-TOOLS.md`, `skills/memory/tests/test_docs_02.py`.
**Owns:** `skills/memory/references/upstream/SETUP-WINDOWS.md`, `skills/memory/references/upstream/SETUP.md`, `skills/memory/references/upstream/beyin.md`, `skills/memory/references/upstream/docs/COMMUNITY-TOOLS.md`, `skills/memory/tests/test_docs_02.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `SETUP-WINDOWS.md`, `SETUP.md`, `beyin.md`, `docs/COMMUNITY-TOOLS.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `SETUP-WINDOWS.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_02.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_02.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_02.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 56: English references batch 3

**Files:** Create/modify only `skills/memory/references/upstream/docs/FINDINGS-UPGRADE-DEADEND.md`, `skills/memory/references/upstream/docs/GATE-REVIEW-SECURITY.md`, `skills/memory/references/upstream/docs/PROJECT-WORKFLOW.md`, `skills/memory/references/upstream/docs/SPEC-V2.md`, `skills/memory/tests/test_docs_03.py`.
**Owns:** `skills/memory/references/upstream/docs/FINDINGS-UPGRADE-DEADEND.md`, `skills/memory/references/upstream/docs/GATE-REVIEW-SECURITY.md`, `skills/memory/references/upstream/docs/PROJECT-WORKFLOW.md`, `skills/memory/references/upstream/docs/SPEC-V2.md`, `skills/memory/tests/test_docs_03.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/FINDINGS-UPGRADE-DEADEND.md`, `docs/GATE-REVIEW-SECURITY.md`, `docs/PROJECT-WORKFLOW.md`, `docs/SPEC-V2.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/FINDINGS-UPGRADE-DEADEND.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_03.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_03.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_03.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 57: English references batch 4

**Files:** Create/modify only `skills/memory/references/upstream/docs/V2-README.md`, `skills/memory/references/upstream/docs/WINDOWS-PORT.md`, `skills/memory/references/upstream/docs/assets/readme/README.md`, `skills/memory/references/upstream/docs/assets/readme/cover-prompt.txt`, `skills/memory/tests/test_docs_04.py`.
**Owns:** `skills/memory/references/upstream/docs/V2-README.md`, `skills/memory/references/upstream/docs/WINDOWS-PORT.md`, `skills/memory/references/upstream/docs/assets/readme/README.md`, `skills/memory/references/upstream/docs/assets/readme/cover-prompt.txt`, `skills/memory/tests/test_docs_04.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/V2-README.md`, `docs/WINDOWS-PORT.md`, `docs/assets/readme/README.md`, `docs/assets/readme/cover-prompt.txt`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/V2-README.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_04.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_04.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_04.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 58: English references batch 5

**Files:** Create/modify only `skills/memory/references/upstream/docs/beyin-v2.md`, `skills/memory/references/upstream/docs/v3/BACKUP.md`, `skills/memory/references/upstream/docs/v3/BASELINE.md`, `skills/memory/references/upstream/docs/v3/CHAT-TRACE.md`, `skills/memory/tests/test_docs_05.py`.
**Owns:** `skills/memory/references/upstream/docs/beyin-v2.md`, `skills/memory/references/upstream/docs/v3/BACKUP.md`, `skills/memory/references/upstream/docs/v3/BASELINE.md`, `skills/memory/references/upstream/docs/v3/CHAT-TRACE.md`, `skills/memory/tests/test_docs_05.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/beyin-v2.md`, `docs/v3/BACKUP.md`, `docs/v3/BASELINE.md`, `docs/v3/CHAT-TRACE.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/beyin-v2.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_05.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_05.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_05.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 59: English references batch 6

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/CODEX-APPLY-PATCH.md`, `skills/memory/references/upstream/docs/v3/COMPANION-PARITY.md`, `skills/memory/references/upstream/docs/v3/DEVICES.md`, `skills/memory/references/upstream/docs/v3/EXTERNAL-CONTENT-SECURITY.md`, `skills/memory/tests/test_docs_06.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/CODEX-APPLY-PATCH.md`, `skills/memory/references/upstream/docs/v3/COMPANION-PARITY.md`, `skills/memory/references/upstream/docs/v3/DEVICES.md`, `skills/memory/references/upstream/docs/v3/EXTERNAL-CONTENT-SECURITY.md`, `skills/memory/tests/test_docs_06.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/CODEX-APPLY-PATCH.md`, `docs/v3/COMPANION-PARITY.md`, `docs/v3/DEVICES.md`, `docs/v3/DIS-ICERIK-GUVENLIGI.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Destination mapping:** `docs/v3/DIS-ICERIK-GUVENLIGI.md` → `skills/memory/references/upstream/docs/v3/EXTERNAL-CONTENT-SECURITY.md`. Rewrite packaged links to these destinations; preserve original names only in provenance/compatibility aliases.
**Example to copy:** `docs/v3/CODEX-APPLY-PATCH.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_06.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_06.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_06.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 60: English references batch 7

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/DSH.md`, `skills/memory/references/upstream/docs/v3/EVIDENCE.md`, `skills/memory/references/upstream/docs/v3/GLOBAL-BRIDGE.md`, `skills/memory/references/upstream/docs/v3/HERMES.md`, `skills/memory/tests/test_docs_07.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/DSH.md`, `skills/memory/references/upstream/docs/v3/EVIDENCE.md`, `skills/memory/references/upstream/docs/v3/GLOBAL-BRIDGE.md`, `skills/memory/references/upstream/docs/v3/HERMES.md`, `skills/memory/tests/test_docs_07.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/DSH.md`, `docs/v3/EVIDENCE.md`, `docs/v3/GLOBAL-BRIDGE.md`, `docs/v3/HERMES.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/DSH.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_07.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_07.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_07.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 61: English references batch 8

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/INGEST-SERVER.md`, `skills/memory/references/upstream/docs/v3/JEV.md`, `skills/memory/references/upstream/docs/v3/KAPI.md`, `skills/memory/references/upstream/docs/v3/KIRO.md`, `skills/memory/tests/test_docs_08.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/INGEST-SERVER.md`, `skills/memory/references/upstream/docs/v3/JEV.md`, `skills/memory/references/upstream/docs/v3/KAPI.md`, `skills/memory/references/upstream/docs/v3/KIRO.md`, `skills/memory/tests/test_docs_08.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/INGEST-SERVER.md`, `docs/v3/JEV.md`, `docs/v3/KAPI.md`, `docs/v3/KIRO.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/INGEST-SERVER.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_08.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_08.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_08.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 62: English references batch 9

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/LIVE-CLIENTS.md`, `skills/memory/references/upstream/docs/v3/MARKDOWN.md`, `skills/memory/references/upstream/docs/v3/MIGRATION.md`, `skills/memory/references/upstream/docs/v3/MODULE-BOUNDARIES.md`, `skills/memory/tests/test_docs_09.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/LIVE-CLIENTS.md`, `skills/memory/references/upstream/docs/v3/MARKDOWN.md`, `skills/memory/references/upstream/docs/v3/MIGRATION.md`, `skills/memory/references/upstream/docs/v3/MODULE-BOUNDARIES.md`, `skills/memory/tests/test_docs_09.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/LIVE-CLIENTS.md`, `docs/v3/MARKDOWN.md`, `docs/v3/MIGRATION.md`, `docs/v3/MODULE-BOUNDARIES.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/LIVE-CLIENTS.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_09.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_09.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_09.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 63: English references batch 10

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/MULTI-MACHINE.md`, `skills/memory/references/upstream/docs/v3/OMP.md`, `skills/memory/references/upstream/docs/v3/OPENBOT.md`, `skills/memory/references/upstream/docs/v3/OPENCODE.md`, `skills/memory/tests/test_docs_10.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/MULTI-MACHINE.md`, `skills/memory/references/upstream/docs/v3/OMP.md`, `skills/memory/references/upstream/docs/v3/OPENBOT.md`, `skills/memory/references/upstream/docs/v3/OPENCODE.md`, `skills/memory/tests/test_docs_10.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/MULTI-MACHINE.md`, `docs/v3/OMP.md`, `docs/v3/OPENBOT.md`, `docs/v3/OPENCODE.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/MULTI-MACHINE.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_10.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_10.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_10.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 64: English references batch 11

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/PI.md`, `skills/memory/references/upstream/docs/v3/PLATFORM-TESTS.md`, `skills/memory/references/upstream/docs/v3/PREFERENCES.md`, `skills/memory/references/upstream/docs/v3/PRODUCTIZATION-PLAN.md`, `skills/memory/tests/test_docs_11.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/PI.md`, `skills/memory/references/upstream/docs/v3/PLATFORM-TESTS.md`, `skills/memory/references/upstream/docs/v3/PREFERENCES.md`, `skills/memory/references/upstream/docs/v3/PRODUCTIZATION-PLAN.md`, `skills/memory/tests/test_docs_11.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/PI.md`, `docs/v3/PLATFORM-TESTS.md`, `docs/v3/PREFERENCES.md`, `docs/v3/PRODUCTIZATION-PLAN.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/PI.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_11.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_11.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_11.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 65: English references batch 12

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/QUERY-EXPERIMENTS.md`, `skills/memory/references/upstream/docs/v3/QUICKSTART.md`, `skills/memory/references/upstream/docs/v3/README.md`, `skills/memory/references/upstream/docs/v3/RUNTIME.md`, `skills/memory/tests/test_docs_12.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/QUERY-EXPERIMENTS.md`, `skills/memory/references/upstream/docs/v3/QUICKSTART.md`, `skills/memory/references/upstream/docs/v3/README.md`, `skills/memory/references/upstream/docs/v3/RUNTIME.md`, `skills/memory/tests/test_docs_12.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/QUERY-EXPERIMENTS.md`, `docs/v3/QUICKSTART.md`, `docs/v3/README.md`, `docs/v3/RUNTIME.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/QUERY-EXPERIMENTS.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_12.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_12.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_12.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 66: English references batch 13

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/SEMANTIC-TEST-CONTRACT.md`, `skills/memory/references/upstream/docs/v3/SERAI-PATTERNS.md`, `skills/memory/references/upstream/docs/v3/THIRD-PARTY-JEV.txt`, `skills/memory/references/upstream/docs/v3/UPDATE.md`, `skills/memory/tests/test_docs_13.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/SEMANTIC-TEST-CONTRACT.md`, `skills/memory/references/upstream/docs/v3/SERAI-PATTERNS.md`, `skills/memory/references/upstream/docs/v3/THIRD-PARTY-JEV.txt`, `skills/memory/references/upstream/docs/v3/UPDATE.md`, `skills/memory/tests/test_docs_13.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/SEMANTIC-TEST-CONTRACT.md`, `docs/v3/SERAI-PATTERNS.md`, `docs/v3/THIRD-PARTY-JEV.txt`, `docs/v3/UPDATE.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/SEMANTIC-TEST-CONTRACT.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_13.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_13.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_13.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 67: English references batch 14

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/USAGE-REPORT.md`, `skills/memory/references/upstream/docs/v3/WEB.md`, `skills/memory/references/upstream/docs/v3/WINDOWS-CAPTURE-ABI.md`, `skills/memory/references/upstream/docs/v3/WORKSPACE-HOMEPAGES.md`, `skills/memory/tests/test_docs_14.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/USAGE-REPORT.md`, `skills/memory/references/upstream/docs/v3/WEB.md`, `skills/memory/references/upstream/docs/v3/WINDOWS-CAPTURE-ABI.md`, `skills/memory/references/upstream/docs/v3/WORKSPACE-HOMEPAGES.md`, `skills/memory/tests/test_docs_14.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/USAGE-REPORT.md`, `docs/v3/WEB.md`, `docs/v3/WINDOWS-CAPTURE-ABI.md`, `docs/v3/WORKSPACE-HOMEPAGES.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/USAGE-REPORT.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_14.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_14.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_14.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 68: English references batch 15

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/CAPTURE-SECURITY-299.md`, `skills/memory/references/upstream/docs/v3/CAPTURE.md`, `skills/memory/references/upstream/docs/v3/decision-quality/PLAN.md`, `skills/memory/references/upstream/docs/v3/decision-quality/REVIEW.md`, `skills/memory/tests/test_docs_15.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/CAPTURE-SECURITY-299.md`, `skills/memory/references/upstream/docs/v3/CAPTURE.md`, `skills/memory/references/upstream/docs/v3/decision-quality/PLAN.md`, `skills/memory/references/upstream/docs/v3/decision-quality/REVIEW.md`, `skills/memory/tests/test_docs_15.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/YAKALA-GUVENLIK-299.md`, `docs/v3/YAKALA.md`, `docs/v3/decision-quality/PLAN.md`, `docs/v3/decision-quality/REVIEW.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Destination mapping:** `docs/v3/YAKALA-GUVENLIK-299.md` → `skills/memory/references/upstream/docs/v3/CAPTURE-SECURITY-299.md`; `docs/v3/YAKALA.md` → `skills/memory/references/upstream/docs/v3/CAPTURE.md`. Rewrite packaged links to these destinations; preserve original names only in provenance/compatibility aliases.
**Example to copy:** `docs/v3/YAKALA-GUVENLIK-299.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_15.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_15.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_15.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 69: English references batch 16

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/README.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-conflict.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-created.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-from-homepage.md`, `skills/memory/tests/test_docs_16.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/README.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-conflict.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-created.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-from-homepage.md`, `skills/memory/tests/test_docs_16.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/examples/workspace-homepages/README.md`, `docs/v3/examples/workspace-homepages/career-conflict.md`, `docs/v3/examples/workspace-homepages/career-created.md`, `docs/v3/examples/workspace-homepages/career-from-homepage.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/examples/workspace-homepages/README.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_16.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_16.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_16.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 70: English references batch 17

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-from-source.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-recovered.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-resolved.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/lessons-course.md`, `skills/memory/tests/test_docs_17.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-from-source.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-recovered.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/career-resolved.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/lessons-course.md`, `skills/memory/tests/test_docs_17.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/examples/workspace-homepages/career-from-source.md`, `docs/v3/examples/workspace-homepages/career-recovered.md`, `docs/v3/examples/workspace-homepages/career-resolved.md`, `docs/v3/examples/workspace-homepages/lessons-course.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/examples/workspace-homepages/career-from-source.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_17.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_17.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_17.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 71: English references batch 18

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/lessons-homepage.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Home.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Cloud-Gardens.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Light-Workshop.md`, `skills/memory/tests/test_docs_18.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/lessons-homepage.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Home.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Cloud-Gardens.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Light-Workshop.md`, `skills/memory/tests/test_docs_18.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/examples/workspace-homepages/lessons-homepage.md`, `docs/v3/examples/workspace-homepages/vault/notes/Dersler/Ana Sayfa.md`, `docs/v3/examples/workspace-homepages/vault/notes/Dersler/Bulut-Bahceleri.md`, `docs/v3/examples/workspace-homepages/vault/notes/Dersler/Isik-Atolyesi.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Destination mapping:** `docs/v3/examples/workspace-homepages/vault/notes/Dersler/Ana Sayfa.md` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Home.md`; `docs/v3/examples/workspace-homepages/vault/notes/Dersler/Bulut-Bahceleri.md` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Cloud-Gardens.md`; `docs/v3/examples/workspace-homepages/vault/notes/Dersler/Isik-Atolyesi.md` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Light-Workshop.md`. Rewrite packaged links to these destinations; preserve original names only in provenance/compatibility aliases.
**Example to copy:** `docs/v3/examples/workspace-homepages/lessons-homepage.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_18.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_18.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_18.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 72: English references batch 19

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Sound-Maps.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Evening.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Home.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Invitation.txt`, `skills/memory/tests/test_docs_19.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Sound-Maps.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Evening.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Home.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Invitation.txt`, `skills/memory/tests/test_docs_19.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/examples/workspace-homepages/vault/notes/Dersler/Ses-Haritalari.md`, `docs/v3/examples/workspace-homepages/vault/notes/Kariyer/Aksam.md`, `docs/v3/examples/workspace-homepages/vault/notes/Kariyer/Ana Sayfa.md`, `docs/v3/examples/workspace-homepages/vault/notes/Kariyer/Davet.txt`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Destination mapping:** `docs/v3/examples/workspace-homepages/vault/notes/Dersler/Ses-Haritalari.md` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Lessons/Sound-Maps.md`; `docs/v3/examples/workspace-homepages/vault/notes/Kariyer/Aksam.md` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Evening.md`; `docs/v3/examples/workspace-homepages/vault/notes/Kariyer/Ana Sayfa.md` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Home.md`; `docs/v3/examples/workspace-homepages/vault/notes/Kariyer/Davet.txt` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Invitation.txt`. Rewrite packaged links to these destinations; preserve original names only in provenance/compatibility aliases.
**Example to copy:** `docs/v3/examples/workspace-homepages/vault/notes/Dersler/Ses-Haritalari.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_19.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_19.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_19.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 73: English references batch 20

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Daytime.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Cloud-Gardens/Worksheet.txt`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Cloud-Gardens/Source.txt`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Light-Workshop/Worksheet.txt`, `skills/memory/tests/test_docs_20.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Daytime.md`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Cloud-Gardens/Worksheet.txt`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Cloud-Gardens/Source.txt`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Light-Workshop/Worksheet.txt`, `skills/memory/tests/test_docs_20.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/examples/workspace-homepages/vault/notes/Kariyer/Gunduz.md`, `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Bulut-Bahceleri/Calisma-Dosyasi.txt`, `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Bulut-Bahceleri/Kaynak.txt`, `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Isik-Atolyesi/Calisma-Dosyasi.txt`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Destination mapping:** `docs/v3/examples/workspace-homepages/vault/notes/Kariyer/Gunduz.md` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/notes/Career/Daytime.md`; `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Bulut-Bahceleri/Calisma-Dosyasi.txt` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Cloud-Gardens/Worksheet.txt`; `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Bulut-Bahceleri/Kaynak.txt` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Cloud-Gardens/Source.txt`; `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Isik-Atolyesi/Calisma-Dosyasi.txt` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Light-Workshop/Worksheet.txt`. Rewrite packaged links to these destinations; preserve original names only in provenance/compatibility aliases.
**Example to copy:** `docs/v3/examples/workspace-homepages/vault/notes/Kariyer/Gunduz.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_20.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_20.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_20.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 74: English references batch 21

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Light-Workshop/Source.txt`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Sound-Maps/Worksheet.txt`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Sound-Maps/Source.txt`, `skills/memory/references/upstream/docs/v3/issue-validation.md`, `skills/memory/tests/test_docs_21.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Light-Workshop/Source.txt`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Sound-Maps/Worksheet.txt`, `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Sound-Maps/Source.txt`, `skills/memory/references/upstream/docs/v3/issue-validation.md`, `skills/memory/tests/test_docs_21.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Isik-Atolyesi/Kaynak.txt`, `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Ses-Haritalari/Calisma-Dosyasi.txt`, `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Ses-Haritalari/Kaynak.txt`, `docs/v3/issue-validation.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Destination mapping:** `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Isik-Atolyesi/Kaynak.txt` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Light-Workshop/Source.txt`; `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Ses-Haritalari/Calisma-Dosyasi.txt` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Sound-Maps/Worksheet.txt`; `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Ses-Haritalari/Kaynak.txt` → `skills/memory/references/upstream/docs/v3/examples/workspace-homepages/vault/sources/Example-Lessons/Sound-Maps/Source.txt`. Rewrite packaged links to these destinations; preserve original names only in provenance/compatibility aliases.
**Example to copy:** `docs/v3/examples/workspace-homepages/vault/sources/Ornek-Dersler/Isik-Atolyesi/Kaynak.txt` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_21.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_21.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_21.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 75: English references batch 22

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/local-runtime-architecture.md`, `skills/memory/references/upstream/docs/v3/parity-and-migration.md`, `skills/memory/references/upstream/docs/v3/public-architecture.md`, `skills/memory/references/upstream/docs/v3/releases/3.1.0.md`, `skills/memory/tests/test_docs_22.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/local-runtime-architecture.md`, `skills/memory/references/upstream/docs/v3/parity-and-migration.md`, `skills/memory/references/upstream/docs/v3/public-architecture.md`, `skills/memory/references/upstream/docs/v3/releases/3.1.0.md`, `skills/memory/tests/test_docs_22.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/local-runtime-architecture.md`, `docs/v3/parity-and-migration.md`, `docs/v3/public-architecture.md`, `docs/v3/releases/3.1.0.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/local-runtime-architecture.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_22.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_22.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_22.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 76: English references batch 23

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/releases/3.10.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.11.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.12.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.13.0.md`, `skills/memory/tests/test_docs_23.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/releases/3.10.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.11.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.12.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.13.0.md`, `skills/memory/tests/test_docs_23.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/releases/3.10.0.md`, `docs/v3/releases/3.11.0.md`, `docs/v3/releases/3.12.0.md`, `docs/v3/releases/3.13.0.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/releases/3.10.0.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_23.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_23.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_23.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 77: English references batch 24

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/releases/3.14.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.14.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.15.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.16.0.md`, `skills/memory/tests/test_docs_24.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/releases/3.14.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.14.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.15.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.16.0.md`, `skills/memory/tests/test_docs_24.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/releases/3.14.0.md`, `docs/v3/releases/3.14.1.md`, `docs/v3/releases/3.15.0.md`, `docs/v3/releases/3.16.0.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/releases/3.14.0.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_24.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_24.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_24.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 78: English references batch 25

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/releases/3.17.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.18.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.19.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.2.0.md`, `skills/memory/tests/test_docs_25.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/releases/3.17.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.18.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.19.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.2.0.md`, `skills/memory/tests/test_docs_25.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/releases/3.17.0.md`, `docs/v3/releases/3.18.0.md`, `docs/v3/releases/3.19.0.md`, `docs/v3/releases/3.2.0.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/releases/3.17.0.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_25.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_25.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_25.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 79: English references batch 26

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/releases/3.2.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.20.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.3.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.4.0.md`, `skills/memory/tests/test_docs_26.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/releases/3.2.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.20.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.3.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.4.0.md`, `skills/memory/tests/test_docs_26.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/releases/3.2.1.md`, `docs/v3/releases/3.20.0.md`, `docs/v3/releases/3.3.0.md`, `docs/v3/releases/3.4.0.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/releases/3.2.1.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_26.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_26.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_26.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 80: English references batch 27

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/releases/3.5.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.5.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.6.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.7.0.md`, `skills/memory/tests/test_docs_27.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/releases/3.5.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.5.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.6.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.7.0.md`, `skills/memory/tests/test_docs_27.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/releases/3.5.0.md`, `docs/v3/releases/3.5.1.md`, `docs/v3/releases/3.6.0.md`, `docs/v3/releases/3.7.0.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/releases/3.5.0.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_27.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_27.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_27.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 81: English references batch 28

**Files:** Create/modify only `skills/memory/references/upstream/docs/v3/releases/3.7.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.8.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.8.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.9.0.md`, `skills/memory/tests/test_docs_28.py`.
**Owns:** `skills/memory/references/upstream/docs/v3/releases/3.7.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.8.0.md`, `skills/memory/references/upstream/docs/v3/releases/3.8.1.md`, `skills/memory/references/upstream/docs/v3/releases/3.9.0.md`, `skills/memory/tests/test_docs_28.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `docs/v3/releases/3.7.1.md`, `docs/v3/releases/3.8.0.md`, `docs/v3/releases/3.8.1.md`, `docs/v3/releases/3.9.0.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Example to copy:** `docs/v3/releases/3.7.1.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_28.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_28.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_28.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 82: English references batch 29

**Files:** Create/modify only `skills/memory/references/upstream/template/.agents/skills/beyin/SKILL.md`, `skills/memory/references/upstream/template/.agents/skills/memory-doctor/SKILL.md`, `skills/memory/references/upstream/template/.agents/skills/memory-update/SKILL.md`, `skills/memory/references/upstream/template/.agents/skills/memory-status/SKILL.md`, `skills/memory/tests/test_docs_29.py`.
**Owns:** `skills/memory/references/upstream/template/.agents/skills/beyin/SKILL.md`, `skills/memory/references/upstream/template/.agents/skills/memory-doctor/SKILL.md`, `skills/memory/references/upstream/template/.agents/skills/memory-update/SKILL.md`, `skills/memory/references/upstream/template/.agents/skills/memory-status/SKILL.md`, `skills/memory/tests/test_docs_29.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `template/.agents/skills/beyin/SKILL.md`, `template/.agents/skills/beyin-doktor/SKILL.md`, `template/.agents/skills/beyin-guncelle/SKILL.md`, `template/.agents/skills/beyin-kontrol/SKILL.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Destination mapping:** `template/.agents/skills/beyin-doktor/SKILL.md` → `skills/memory/references/upstream/template/.agents/skills/memory-doctor/SKILL.md`; `template/.agents/skills/beyin-guncelle/SKILL.md` → `skills/memory/references/upstream/template/.agents/skills/memory-update/SKILL.md`; `template/.agents/skills/beyin-kontrol/SKILL.md` → `skills/memory/references/upstream/template/.agents/skills/memory-status/SKILL.md`. Rewrite packaged links to these destinations; preserve original names only in provenance/compatibility aliases.
**Example to copy:** `template/.agents/skills/beyin/SKILL.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_29.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_29.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_29.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 83: English references batch 30

**Files:** Create/modify only `skills/memory/references/upstream/template/.agents/skills/capture/SKILL.md`, `skills/memory/tests/test_docs_30.py`.
**Owns:** `skills/memory/references/upstream/template/.agents/skills/capture/SKILL.md`, `skills/memory/tests/test_docs_30.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S2.
**Interfaces:** Produce English destination overlays in Files for these inert source paths (original names are provenance/aliases only): `template/.agents/skills/veri-cek/SKILL.md`. Record original SHA and retained quotation/license exceptions in each document’s provenance footer.
**Destination mapping:** `template/.agents/skills/veri-cek/SKILL.md` → `skills/memory/references/upstream/template/.agents/skills/capture/SKILL.md`. Rewrite packaged links to these destinations; preserve original names only in provenance/compatibility aliases.
**Example to copy:** `template/.agents/skills/veri-cek/SKILL.md` structure; adapt command examples to the frozen English CLI. References to Turkish source filenames remain provenance only.

- [ ] Write failing cases with these named assertions: `test_complete_batch_overlay`: every listed file has English overlay; zero broken packaged links. `test_ascii_turkish_reviewed`: manual review marker plus narrow quotation/notice allowlist. `test_command_examples`: invocation tokens/slice match inventory.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_30.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate only these four-or-fewer files; keep legal text byte-complete. Replace original installer/global-persona/web-style directions with the corresponding maestro setup, owner-fork updater or app workflow. Mark future-slice availability accurately, never project grants. Copy evidence/test data unchanged only with an English explanation. Propose translation rows via report; no central registry edits.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_docs_30.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_docs_30.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 84: English templates batch 1

**Files:** Create/modify only `skills/memory/templates/overlay/template/.claude/skills/memory-doctor/SKILL.md`, `skills/memory/templates/overlay/template/.claude/skills/history-import/SKILL.md`, `skills/memory/templates/overlay/template/CLAUDE.md`, `skills/memory/templates/overlay/template/knowledge/index.md`, `skills/memory/tests/test_templates_01.py`.
**Owns:** `skills/memory/templates/overlay/template/.claude/skills/memory-doctor/SKILL.md`, `skills/memory/templates/overlay/template/.claude/skills/history-import/SKILL.md`, `skills/memory/templates/overlay/template/CLAUDE.md`, `skills/memory/templates/overlay/template/knowledge/index.md`, `skills/memory/tests/test_templates_01.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1 starter assets (already independent in Wave 1).
**Interfaces:** Produce these source → English packaged destination mappings: `template/.claude/skills/beyin-doktor/SKILL.md` → `skills/memory/templates/overlay/template/.claude/skills/memory-doctor/SKILL.md`; `template/.claude/skills/gecmis-import/SKILL.md` → `skills/memory/templates/overlay/template/.claude/skills/history-import/SKILL.md`; `template/CLAUDE.md` → `skills/memory/templates/overlay/template/CLAUDE.md`; `template/knowledge/index.md` → `skills/memory/templates/overlay/template/knowledge/index.md`. Submit `template-map.proposed` in the task report with source SHA, packaged_path, vault_relative_path and legacy_aliases; Task 118 consumes it at S1 into templates/map.json, and Task 32 init consumes that map. For new vaults strip overlay/template prefix; companion maps to companion/, templates to templates/, command-center to command-center/. Original Turkish names are provenance and read aliases only; update all packaged links. No second shared skill registration.
**Example to copy:** `template/.claude/skills/beyin-doktor/SKILL.md` headings; English new companion names from locale kit, user identity replaced by neutral placeholders.

- [ ] Write failing cases with these named assertions: `test_new_template_english`: exact English destination filenames and semantic headings/fields; no Turkish starter paths, links or registrations. `test_map_destination_complete`: each owned overlay has one map row, source SHA and resolvable English destination. `test_no_user_identity`: source persona not shipped as user memory. `test_legacy_names_read_only`: original notes not renamed. `test_batch_links`: packaged links resolve.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_templates_01.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate/adapt only listed files; preserve compatible parser heading IDs, no arbitrary personal defaults. Catalog owner controls alias keys; submit translation mapping and references as data to assembly.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_templates_01.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_templates_01.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 85: English templates batch 2

**Files:** Create/modify only `skills/memory/templates/overlay/template/knowledge/log.md`, `skills/memory/templates/overlay/template/command-center/Dashboard.md`, `skills/memory/templates/overlay/template/templates/Person.md`, `skills/memory/templates/overlay/template/templates/Note.md`, `skills/memory/tests/test_templates_02.py`.
**Owns:** `skills/memory/templates/overlay/template/knowledge/log.md`, `skills/memory/templates/overlay/template/command-center/Dashboard.md`, `skills/memory/templates/overlay/template/templates/Person.md`, `skills/memory/templates/overlay/template/templates/Note.md`, `skills/memory/tests/test_templates_02.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1 starter assets (already independent in Wave 1).
**Interfaces:** Produce these source → English packaged destination mappings: `template/knowledge/log.md` → `skills/memory/templates/overlay/template/knowledge/log.md`; `template/🎯 100-Command-Center/Dashboard.md` → `skills/memory/templates/overlay/template/command-center/Dashboard.md`; `template/📋 Templates/Kisi.md` → `skills/memory/templates/overlay/template/templates/Person.md`; `template/📋 Templates/Note.md` → `skills/memory/templates/overlay/template/templates/Note.md`. Submit `template-map.proposed` in the task report with source SHA, packaged_path, vault_relative_path and legacy_aliases; Task 118 consumes it at S1 into templates/map.json, and Task 32 init consumes that map. For new vaults strip overlay/template prefix; companion maps to companion/, templates to templates/, command-center to command-center/. Original Turkish names are provenance and read aliases only; update all packaged links. No second shared skill registration.
**Example to copy:** `template/knowledge/log.md` headings; English new companion names from locale kit, user identity replaced by neutral placeholders.

- [ ] Write failing cases with these named assertions: `test_new_template_english`: exact English destination filenames and semantic headings/fields; no Turkish starter paths, links or registrations. `test_map_destination_complete`: each owned overlay has one map row, source SHA and resolvable English destination. `test_no_user_identity`: source persona not shipped as user memory. `test_legacy_names_read_only`: original notes not renamed. `test_batch_links`: packaged links resolve.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_templates_02.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate/adapt only listed files; preserve compatible parser heading IDs, no arbitrary personal defaults. Catalog owner controls alias keys; submit translation mapping and references as data to assembly.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_templates_02.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_templates_02.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 86: English templates batch 3

**Files:** Create/modify only `skills/memory/templates/overlay/template/companion/Core.md`, `skills/memory/templates/overlay/template/companion/Journal.md`, `skills/memory/templates/overlay/template/companion/Rules-Detail.md`, `skills/memory/templates/overlay/template/companion/Rules.md`, `skills/memory/tests/test_templates_03.py`.
**Owns:** `skills/memory/templates/overlay/template/companion/Core.md`, `skills/memory/templates/overlay/template/companion/Journal.md`, `skills/memory/templates/overlay/template/companion/Rules-Detail.md`, `skills/memory/templates/overlay/template/companion/Rules.md`, `skills/memory/tests/test_templates_03.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1 starter assets (already independent in Wave 1).
**Interfaces:** Produce these source → English packaged destination mappings: `template/🔮 850-Companion/Core.md` → `skills/memory/templates/overlay/template/companion/Core.md`; `template/🔮 850-Companion/Journal.md` → `skills/memory/templates/overlay/template/companion/Journal.md`; `template/🔮 850-Companion/Kurallar-Detay.md` → `skills/memory/templates/overlay/template/companion/Rules-Detail.md`; `template/🔮 850-Companion/Kurallar.md` → `skills/memory/templates/overlay/template/companion/Rules.md`. Submit `template-map.proposed` in the task report with source SHA, packaged_path, vault_relative_path and legacy_aliases; Task 118 consumes it at S1 into templates/map.json, and Task 32 init consumes that map. For new vaults strip overlay/template prefix; companion maps to companion/, templates to templates/, command-center to command-center/. Original Turkish names are provenance and read aliases only; update all packaged links. No second shared skill registration.
**Example to copy:** `template/🔮 850-Companion/Core.md` headings; English new companion names from locale kit, user identity replaced by neutral placeholders.

- [ ] Write failing cases with these named assertions: `test_new_template_english`: exact English destination filenames and semantic headings/fields; no Turkish starter paths, links or registrations. `test_map_destination_complete`: each owned overlay has one map row, source SHA and resolvable English destination. `test_no_user_identity`: source persona not shipped as user memory. `test_legacy_names_read_only`: original notes not renamed. `test_batch_links`: packaged links resolve.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_templates_03.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate/adapt only listed files; preserve compatible parser heading IDs, no arbitrary personal defaults. Catalog owner controls alias keys; submit translation mapping and references as data to assembly.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_templates_03.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_templates_03.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 87: English templates batch 4

**Files:** Create/modify only `skills/memory/templates/overlay/template/companion/Last-Session.md`, `skills/memory/templates/overlay/template/companion/Threads.md`, `skills/memory/tests/test_templates_04.py`.
**Owns:** `skills/memory/templates/overlay/template/companion/Last-Session.md`, `skills/memory/templates/overlay/template/companion/Threads.md`, `skills/memory/tests/test_templates_04.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S1 starter assets (already independent in Wave 1).
**Interfaces:** Produce these source → English packaged destination mappings: `template/🔮 850-Companion/Last-Session.md` → `skills/memory/templates/overlay/template/companion/Last-Session.md`; `template/🔮 850-Companion/Threads.md` → `skills/memory/templates/overlay/template/companion/Threads.md`. Submit `template-map.proposed` in the task report with source SHA, packaged_path, vault_relative_path and legacy_aliases; Task 118 consumes it at S1 into templates/map.json, and Task 32 init consumes that map. For new vaults strip overlay/template prefix; companion maps to companion/, templates to templates/, command-center to command-center/. Original Turkish names are provenance and read aliases only; update all packaged links. No second shared skill registration.
**Example to copy:** `template/🔮 850-Companion/Last-Session.md` headings; English new companion names from locale kit, user identity replaced by neutral placeholders.

- [ ] Write failing cases with these named assertions: `test_new_template_english`: exact English destination filenames and semantic headings/fields; no Turkish starter paths, links or registrations. `test_map_destination_complete`: each owned overlay has one map row, source SHA and resolvable English destination. `test_no_user_identity`: source persona not shipped as user memory. `test_legacy_names_read_only`: original notes not renamed. `test_batch_links`: packaged links resolve.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_templates_04.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Translate/adapt only listed files; preserve compatible parser heading IDs, no arbitrary personal defaults. Catalog owner controls alias keys; submit translation mapping and references as data to assembly.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_templates_04.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_templates_04.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 88: Provider scoring and evidence verification

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/scoring.py`, `third_party/avenoxbeyin/patches/scoring.json`, `skills/memory/tests/test_scoring.py`, `skills/memory/references/scoring.md`.
**Owns:** `skills/memory/scripts/maestro_memory/features/scoring.py`, `third_party/avenoxbeyin/patches/scoring.json`, `skills/memory/tests/test_scoring.py`, `skills/memory/references/scoring.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx, argv) -> Json` for score status|off|shadow|on, score-review|memory|answer|audit and jev aliases. Sole behavior owner of beyin_v3_jev.py, beyin_v3_jev_client.py, beyin_v3_jev_contracts.py, beyin_v3_laya.py (under template/.claude/scripts). Consume configured provider/mode, no grant.
**Example to copy:** Forn/Typesafe request/evidence fixtures in pinned JEV.md/client contracts.

- [ ] Write failing cases with these named assertions: `test_configured_provider_without_grant`: fake provider gets eligible request. `test_off_mode_no_client`: user-selected off respected. `test_private_filter_and_key_redaction`; `test_auto_context_upstream_setting`; `test_timeout_local_fallback`; `test_quote_matches_source`; `test_laya_shadow_contract`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_scoring.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port advisory scoring/counters and provider schemas; raw keys/queries not logged, no provider-approved automatic candidate write. Requests mocked in tests, preserve every provider option from inventory. Return exit6 for missing credentials.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_scoring.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/scoring.py skills/memory/tests/test_scoring.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 89: URL/file/text capture and shared capture protocol

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/capture.py`, `skills/memory/scripts/maestro_memory/capture_contracts.py`, `third_party/avenoxbeyin/patches/capture.json`, `skills/memory/tests/test_capture.py`, `skills/memory/references/capture.md`.
**Owns:** `skills/memory/scripts/maestro_memory/features/capture.py`, `skills/memory/scripts/maestro_memory/capture_contracts.py`, `third_party/avenoxbeyin/patches/capture.json`, `skills/memory/tests/test_capture.py`, `skills/memory/references/capture.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `capture(ctx: ProjectContext, request: Json) -> Json`; `{kind:url|file|text|clipboard|screen|browser|audio|video,url?,paths?,text?,attachments?:list[{path,mime,sha256}],title?,why?,capture_id}` → `{id,source,status,warnings}`. Routes capture url|file|text|status. Sole behavior patch owner of beyin_v3_yakala.py and beyin_v3_docx.py, including all desktop seams below before Wave 7; card aliases consumed from locale only.
**Example to copy:** Yakala URL/DNS/redirect/card/dedup tests and DOCX parser fixtures as data.

- [ ] Write failing cases with these named assertions: `test_no_grant_needed`: configured invocation works. `test_ssrf_rebinding_ipv6_proxy`: private destination refused every hop. `test_file_symlink_archive_escape`; `test_download_25mib_30s`; `test_archive_1000_100mib`; `test_card_retry_once`; `test_legacy_keys_consumed_once`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_capture.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port basic capture/cards/attachments through engine/policy, enforce E limits, cleanup interrupted input without partial indexing. No browser/media helper on basic URL path. Freeze/implement the Yakala seams now: accept already-acquired text/attachment payloads for clipboard/screen/browser/audio/video; validate attachment containment/hash/MIME; retain capture_id idempotency and scope/filter/card handling; return the same result envelope without probing OS or launching helpers. `test_desktop_protocol_seams` calls each kind with synthetic prepared inputs. Task 91 only acquires/prepares inputs via OS/helpers then calls this protocol, with no later seam proposal needed; unexpected gaps block Task 91 and explicitly reopen Task 89 serially before assembly.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_capture.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/capture.py skills/memory/scripts/maestro_memory/capture_contracts.py skills/memory/tests/test_capture.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 90: Pinned media helper runner

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/helpers.py`, `skills/memory/helpers.proposed.json`, `skills/memory/tests/test_helpers.py`.
**Owns:** `skills/memory/scripts/maestro_memory/helpers.py`, `skills/memory/helpers.proposed.json`, `skills/memory/tests/test_helpers.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run_helper(ctx: ProjectContext, helper_id: str, argv: list[str], *, timeout: int = 60) -> Json`; manifest exact binary/package versions/digests/licenses, not floating versions.
**Example to copy:** Yakala npx/yt-dlp/Whisper/ffmpeg/OCR/AudD calls as argument-vector data.

- [ ] Write failing cases with these named assertions: `test_no_shell_interpolation`; `test_version_digest_mismatch`; `test_missing_helper_remedy`; `test_no_latest_or_implicit_fetch`; `test_timeout_cleanup`; `test_configured_helper_without_grant`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_helpers.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Preserve explicit upstream helper preparation workflows with pinned dependency versions; discovery never installs. Runtime calls use absolute verified executable and bounded stdout/stderr, sanitized logs. AudD credentials stay in environment/transport, not argv.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_helpers.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/helpers.py skills/memory/tests/test_helpers.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 91: Desktop sources, listeners and media adapters

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/desktop.py`, `skills/memory/tests/test_desktop.py`, `skills/memory/references/desktop.md`.
**Owns:** `skills/memory/scripts/maestro_memory/features/desktop.py`, `skills/memory/tests/test_desktop.py`, `skills/memory/references/desktop.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx, argv) -> Json` for capture clipboard|screen|browser|audio|video, listener start|stop|status, helpers status. Consume the completed Task 89 desktop-kind prepared text/attachments contract plus run_helper; no new Yakala seam assumptions; no source patch here.
**Example to copy:** Yakala OS-specific branches and docs/v3/WINDOWS-CAPTURE-ABI.md as fixtures.

- [ ] Write failing cases with these named assertions: `test_os_consent_denied`; `test_clipboard_screen_without_grant`; `test_user_stop_listener`; `test_media_helper_bounds`; `test_no_desktop_probe_in_discovery`; `test_unsupported_platform_remedy`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_desktop.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port each named adapter using mocked OS APIs in unit tests; preserve capture IDs/scope and English result shape. Windows availability follows owner decision, not fixture success. Real OS smoke per advertised desktop feature belongs to final verification.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_desktop.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/desktop.py skills/memory/tests/test_desktop.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 92: Authenticated ingest server

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/ingest.py`, `third_party/avenoxbeyin/patches/ingest.json`, `skills/memory/tests/test_ingest.py`, `skills/memory/references/ingest.md`.
**Owns:** `skills/memory/scripts/maestro_memory/features/ingest.py`, `third_party/avenoxbeyin/patches/ingest.json`, `skills/memory/tests/test_ingest.py`, `skills/memory/references/ingest.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx, argv) -> Json`; ingest-server --bind HOST --port PORT --token-env NAME; ingest --file PATH. Sole behavior patch owner beyin_v3_ingest_server.py.
**Example to copy:** INGEST-SERVER.md token/submission examples.

- [ ] Write failing cases with these named assertions: `test_no_grant_binds_with_token`; `test_missing_bad_token_401`; `test_host_origin_project_spoof`; `test_body_1mib_413`; `test_queue_1000_rate_60`; `test_duplicate_once`; `test_remote_tls_prerequisite`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_ingest.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Constant-time auth, no URL/log tokens, E limits, engine-only writes, 429/503 backpressure; ephemeral loopback real server tests and mocked TLS-proxy config.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_ingest.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/ingest.py skills/memory/tests/test_ingest.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 93: Scheduler workflows and source/device coordination

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/scheduler.py`, `third_party/avenoxbeyin/patches/scheduler.json`, `skills/memory/tests/test_scheduler.py`, `skills/memory/references/scheduler.md`.
**Owns:** `skills/memory/scripts/maestro_memory/features/scheduler.py`, `third_party/avenoxbeyin/patches/scheduler.json`, `skills/memory/tests/test_scheduler.py`, `skills/memory/references/scheduler.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx, argv) -> Json`; scheduled-check, schedule export|start|stop|status --format launchd|systemd|cron. Sole behavior patch owner beyin_v3_scheduled.py.
**Example to copy:** Pinned scheduler templates and upstream start/stop semantics.

- [ ] Write failing cases with these named assertions: `test_export_no_os_mutation`; `test_start_without_grant`: mocked native registration runs only on start. `test_stop_idempotent`; `test_queue_scope`; `test_no_sqlite_device_sync`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_scheduler.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port explicit upstream scheduling workflow including user-invoked registration, no project permission gate. Installation/discovery does not create jobs; all local checks call engine and respect shutdown/recovery.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_scheduler.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/scheduler.py skills/memory/tests/test_scheduler.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 94: Harness bridge: claude

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/claude.py`, `skills/memory/tests/test_bridge_claude.py`, `skills/memory/references/bridges/claude.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/claude.py`, `skills/memory/tests/test_bridge_claude.py`, `skills/memory/references/bridges/claude.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness claude only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/beyin_v3_bridge.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_claude_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_claude.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_claude.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/claude.py skills/memory/tests/test_bridge_claude.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 95: Harness bridge: codex

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/codex.py`, `skills/memory/tests/test_bridge_codex.py`, `skills/memory/references/bridges/codex.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/codex.py`, `skills/memory/tests/test_bridge_codex.py`, `skills/memory/references/bridges/codex.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness codex only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/beyin_v3_codex_sources.py`, `template/.claude/scripts/render_codex_hooks.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_codex_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_codex.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_codex.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/codex.py skills/memory/tests/test_bridge_codex.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 96: Harness bridge: antigravity

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/antigravity.py`, `skills/memory/tests/test_bridge_antigravity.py`, `skills/memory/references/bridges/antigravity.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/antigravity.py`, `skills/memory/tests/test_bridge_antigravity.py`, `skills/memory/references/bridges/antigravity.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness antigravity only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/antigravity_hooks.py`, `template/.claude/scripts/render_antigravity_hooks.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_antigravity_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_antigravity.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_antigravity.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/antigravity.py skills/memory/tests/test_bridge_antigravity.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 97: Harness bridge: hermes

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/hermes.py`, `skills/memory/tests/test_bridge_hermes.py`, `skills/memory/references/bridges/hermes.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/hermes.py`, `skills/memory/tests/test_bridge_hermes.py`, `skills/memory/references/bridges/hermes.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness hermes only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/beyin_v3_hermes.py`, `template/.claude/scripts/beyin_v3_hermes_compat.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_hermes_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_hermes.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_hermes.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/hermes.py skills/memory/tests/test_bridge_hermes.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 98: Harness bridge: opencode

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/opencode.py`, `skills/memory/tests/test_bridge_opencode.py`, `skills/memory/references/bridges/opencode.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/opencode.py`, `skills/memory/tests/test_bridge_opencode.py`, `skills/memory/references/bridges/opencode.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness opencode only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/beyin_v3_opencode.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_opencode_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_opencode.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_opencode.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/opencode.py skills/memory/tests/test_bridge_opencode.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 99: Harness bridge: omp

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/omp.py`, `skills/memory/tests/test_bridge_omp.py`, `skills/memory/references/bridges/omp.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/omp.py`, `skills/memory/tests/test_bridge_omp.py`, `skills/memory/references/bridges/omp.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness omp only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/beyin_v3_omp.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_omp_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_omp.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_omp.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/omp.py skills/memory/tests/test_bridge_omp.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 100: Harness bridge: kiro

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/kiro.py`, `skills/memory/tests/test_bridge_kiro.py`, `skills/memory/references/bridges/kiro.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/kiro.py`, `skills/memory/tests/test_bridge_kiro.py`, `skills/memory/references/bridges/kiro.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness kiro only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/beyin_v3_kiro.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_kiro_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_kiro.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_kiro.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/kiro.py skills/memory/tests/test_bridge_kiro.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 101: Harness bridge: pi

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/pi.py`, `skills/memory/tests/test_bridge_pi.py`, `skills/memory/references/bridges/pi.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/pi.py`, `skills/memory/tests/test_bridge_pi.py`, `skills/memory/references/bridges/pi.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness pi only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/beyin_v3_pi.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_pi_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_pi.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_pi.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/pi.py skills/memory/tests/test_bridge_pi.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 102: Harness bridge: dsh

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/dsh.py`, `skills/memory/tests/test_bridge_dsh.py`, `skills/memory/references/bridges/dsh.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/dsh.py`, `skills/memory/tests/test_bridge_dsh.py`, `skills/memory/references/bridges/dsh.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness dsh only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/beyin_v3_kapi.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_dsh_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_dsh.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_dsh.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/dsh.py skills/memory/tests/test_bridge_dsh.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 103: Harness bridge: openbot

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/bridges/openbot.py`, `skills/memory/tests/test_bridge_openbot.py`, `skills/memory/references/bridges/openbot.md`.
**Owns:** `skills/memory/scripts/maestro_memory/bridges/openbot.py`, `skills/memory/tests/test_bridge_openbot.py`, `skills/memory/references/bridges/openbot.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `export_config(ctx: ProjectContext, *, out: Path) -> Json`; `adapt_event(ctx: ProjectContext, payload: Json) -> Json`; dispatcher calls same run(ctx,argv) convention. Harness openbot only; config explicitly names installed skill paths.
**Example to copy:** `template/.claude/scripts/beyin_v3_openbot.py` event/read/receipt fixtures.

- [ ] Write failing cases with these named assertions: `test_openbot_context_receipt_parity`: adapted payload matches core result. `test_export_no_global_install`: settings bytes unchanged. `test_cache_path_rebind`: new release path resolved. `test_codex_manifest_hook_free`: export never registers plugin hooks.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_openbot.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port only this client’s payload/config adapter, English reference and source trust boundaries. Optional exported hook config is user-applied; preserve client-specific source evidence instead of treating every turn as a note. No modification of the source modules; wrapper replacement inventory cites these destination APIs.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_openbot.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/bridges/openbot.py skills/memory/tests/test_bridge_openbot.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 104: Bridge/setup dispatch and remaining setup equivalents

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/bridges.py`, `skills/memory/scripts/maestro_memory/features/setup_diagnostics.py`, `skills/memory/tests/test_bridge_dispatch.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/bridges.py`, `skills/memory/scripts/maestro_memory/features/setup_diagnostics.py`, `skills/memory/tests/test_bridge_dispatch.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx,argv) -> Json`; bridge status|export --harness <registered-name> --out PATH; setup diagnose. Dispatch the ten named adapter modules; installer/global-personality replaced with init/bind, English templates and exported client config.
**Example to copy:** Pinned scripts/install_v3.py supported harness enum and setup paths.

- [ ] Write failing cases with these named assertions: `test_all_inventory_harnesses_registered`: exact inventory enum, additional target blocks release until its own bounded task is approved. `test_no_global_persona_write`; `test_no_upstream_installer_execution`; `test_aliases`: beyin-doktor→doctor, beyin-kontrol→status, veri-cek→capture, web→app, beyin-guncelle→update.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_dispatch.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Argparse-preserving adapter registry only; no unbounded “remaining bridges” implementation. A newly discovered target requires an explicit plan amendment with exact files/signatures/test before build, never assignment to this task.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_bridge_dispatch.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/bridges.py skills/memory/scripts/maestro_memory/features/setup_diagnostics.py skills/memory/tests/test_bridge_dispatch.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 105: Extension: usage

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/extensions/usage.py`, `skills/memory/tests/test_extension_usage.py`, `skills/memory/extensions/usage/README.md`, `skills/memory/extensions/usage/provider-prices.json`.
**Owns:** `skills/memory/scripts/maestro_memory/extensions/usage.py`, `skills/memory/tests/test_extension_usage.py`, `skills/memory/extensions/usage/README.md`, `skills/memory/extensions/usage/provider-prices.json`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx: ProjectContext, argv: list[str]) -> Json` for extension usage; behavior: bounded daily counters/provider cost, no upstream CSS. Translate exact assets listed in Files, submit translation rows; source extras/kullanim-paneli.
**Destination mapping:** `extras/kullanim-paneli/jev-fiyat.json` → `skills/memory/extensions/usage/provider-prices.json`. Original names remain source provenance/read aliases only. Rewrite all internal links and handler asset lookups to the English Files paths.
**Example to copy:** `extras/kullanim-paneli` commands/templates; use engine/scoring/helpers APIs instead of executing extras scripts.

- [ ] Write failing cases with these named assertions: `test_usage_workflow`: fixture create/read/update round-trip with citations. `test_english_assets`: exact English asset filenames/lookups/links, no persona or unreviewed Turkish; legacy alias inputs resolve without creating old paths. `test_scope_and_prerequisites`: configured workflow works without grants; no key/private text in usage output.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_usage.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port this extension only. Usage supplies list counters for /api/v1/usage. Dream uses source references, visual/video produce neutral English workflow assets. Helper/provider workflows consume the common adapters; no copied upstream web layout or hidden installer.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_usage.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/extensions/usage.py skills/memory/tests/test_extension_usage.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 106: Extension: dream

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/extensions/dream.py`, `skills/memory/tests/test_extension_dream.py`, `skills/memory/extensions/dream/README.md`, `skills/memory/extensions/dream/SKILL.md`.
**Owns:** `skills/memory/scripts/maestro_memory/extensions/dream.py`, `skills/memory/tests/test_extension_dream.py`, `skills/memory/extensions/dream/README.md`, `skills/memory/extensions/dream/SKILL.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx: ProjectContext, argv: list[str]) -> Json` for extension dream; behavior: source-backed dream summary and scoring suggestions. Translate exact assets listed in Files, submit translation rows; source extras/ruya.
**Example to copy:** `extras/ruya` commands/templates; use engine/scoring/helpers APIs instead of executing extras scripts.

- [ ] Write failing cases with these named assertions: `test_dream_workflow`: fixture create/read/update round-trip with citations. `test_english_assets`: no persona or unreviewed Turkish. `test_scope_and_prerequisites`: configured workflow works without grants; no key/private text in usage output.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_dream.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port this extension only. Usage supplies list counters for /api/v1/usage. Dream uses source references, visual/video produce neutral English workflow assets. Helper/provider workflows consume the common adapters; no copied upstream web layout or hidden installer.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_dream.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/extensions/dream.py skills/memory/tests/test_extension_dream.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 107: Extension: visual_design

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/extensions/visual_design.py`, `skills/memory/tests/test_extension_visual_design.py`, `skills/memory/extensions/visual_design/README.md`, `skills/memory/extensions/visual_design/SKILL.md`, `skills/memory/extensions/visual_design/templates/Design-Ledger.md`, `skills/memory/extensions/visual_design/templates/Delivery.md`.
**Owns:** `skills/memory/scripts/maestro_memory/extensions/visual_design.py`, `skills/memory/tests/test_extension_visual_design.py`, `skills/memory/extensions/visual_design/README.md`, `skills/memory/extensions/visual_design/SKILL.md`, `skills/memory/extensions/visual_design/templates/Design-Ledger.md`, `skills/memory/extensions/visual_design/templates/Delivery.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx: ProjectContext, argv: list[str]) -> Json` for extension visual-design; behavior: English design ledger/delivery templates. Translate exact assets listed in Files, submit translation rows; source extras/gorsel-tasarim.
**Destination mapping:** `sablonlar/Tasarim-Defteri.md` → `templates/Design-Ledger.md`; `sablonlar/Teslim.md` → `templates/Delivery.md`. Original names remain source provenance/read aliases only. Rewrite all internal links and handler asset lookups to the English Files paths.
**Example to copy:** `extras/gorsel-tasarim` commands/templates; use engine/scoring/helpers APIs instead of executing extras scripts.

- [ ] Write failing cases with these named assertions: `test_visual_design_workflow`: fixture create/read/update round-trip with citations. `test_english_assets`: exact English asset filenames/lookups/links, no persona or unreviewed Turkish; legacy alias inputs resolve without creating old paths. `test_scope_and_prerequisites`: configured workflow works without grants; no key/private text in usage output.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_visual_design.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port this extension only. Usage supplies list counters for /api/v1/usage. Dream uses source references, visual/video produce neutral English workflow assets. Helper/provider workflows consume the common adapters; no copied upstream web layout or hidden installer.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_visual_design.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/extensions/visual_design.py skills/memory/tests/test_extension_visual_design.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 108: Extension: video_engine

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/extensions/video_engine.py`, `skills/memory/tests/test_extension_video_engine.py`, `skills/memory/extensions/video_engine/SETUP.md`, `skills/memory/extensions/video_engine/LIBRARY.md`, `skills/memory/extensions/video_engine/README.md`, `skills/memory/extensions/video_engine/REFERENCE.md`, `skills/memory/extensions/video_engine/REPO.md`, `skills/memory/extensions/video_engine/SKILL.md`, `skills/memory/extensions/video_engine/templates/Open-Work.md`, `skills/memory/extensions/video_engine/templates/Tools.md`, `skills/memory/extensions/video_engine/templates/Lessons.md`, `skills/memory/extensions/video_engine/templates/Editing-Note.md`, `skills/memory/extensions/video_engine/templates/Library.md`, `skills/memory/extensions/video_engine/templates/Brand.md`, `skills/memory/extensions/video_engine/templates/References.md`, `skills/memory/extensions/video_engine/templates/Scene-Inventory.md`.
**Owns:** `skills/memory/scripts/maestro_memory/extensions/video_engine.py`, `skills/memory/tests/test_extension_video_engine.py`, `skills/memory/extensions/video_engine/SETUP.md`, `skills/memory/extensions/video_engine/LIBRARY.md`, `skills/memory/extensions/video_engine/README.md`, `skills/memory/extensions/video_engine/REFERENCE.md`, `skills/memory/extensions/video_engine/REPO.md`, `skills/memory/extensions/video_engine/SKILL.md`, `skills/memory/extensions/video_engine/templates/Open-Work.md`, `skills/memory/extensions/video_engine/templates/Tools.md`, `skills/memory/extensions/video_engine/templates/Lessons.md`, `skills/memory/extensions/video_engine/templates/Editing-Note.md`, `skills/memory/extensions/video_engine/templates/Library.md`, `skills/memory/extensions/video_engine/templates/Brand.md`, `skills/memory/extensions/video_engine/templates/References.md`, `skills/memory/extensions/video_engine/templates/Scene-Inventory.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx: ProjectContext, argv: list[str]) -> Json` for extension video-engine; behavior: English library/scene/editing workflow templates. Translate exact assets listed in Files, submit translation rows; source extras/video-motoru.
**Destination mapping:** `KURULUM.md` → `SETUP.md`; `KUTUPHANE.md` → `LIBRARY.md`; `REFERANS.md` → `REFERENCE.md`; `sablonlar/Acik-Isler.md` → `templates/Open-Work.md`; `Araclar.md` → `Tools.md`; `Dersler.md` → `Lessons.md`; `KURGU-NOTU.md` → `Editing-Note.md`; `Kutuphane.md` → `Library.md`; `Marka.md` → `Brand.md`; `Referanslar.md` → `References.md`; `Sahne-Envanteri.md` → `Scene-Inventory.md` (all latter files under templates/). Original names remain source provenance/read aliases only. Rewrite all internal links and handler asset lookups to the English Files paths.
**Example to copy:** `extras/video-motoru` commands/templates; use engine/scoring/helpers APIs instead of executing extras scripts.

- [ ] Write failing cases with these named assertions: `test_video_engine_workflow`: fixture create/read/update round-trip with citations. `test_english_assets`: exact English asset filenames/lookups/links, no persona or unreviewed Turkish; legacy alias inputs resolve without creating old paths. `test_scope_and_prerequisites`: configured workflow works without grants; no key/private text in usage output.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_video_engine.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Port this extension only. Usage supplies list counters for /api/v1/usage. Dream uses source references, visual/video produce neutral English workflow assets. Helper/provider workflows consume the common adapters; no copied upstream web layout or hidden installer.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_video_engine.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/extensions/video_engine.py skills/memory/tests/test_extension_video_engine.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 109: Extension registry and English command references

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/extensions.py`, `skills/memory/references/commands.md`, `skills/memory/tests/test_extension_dispatch.py`.
**Owns:** `skills/memory/scripts/maestro_memory/features/extensions.py`, `skills/memory/references/commands.md`, `skills/memory/tests/test_extension_dispatch.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Interfaces:** `run(ctx,argv) -> Json`: extension list|run usage|dream|visual-design|video-engine. Consume four extension modules and frozen argument inventory.
**Example to copy:** `extras/*` capability inventory and command registry leaf format.

- [ ] Write failing cases with these named assertions: `test_four_extensions_dispatch`; `test_reference_commands_match_inventory`; `test_no_placeholder_capability`: each listed workflow invokes a real implementation.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_dispatch.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Write concise packaged CLI reference, no per-project enable instructions. Skills stay thin; long deterministic examples live here and behavior stays in code/tests.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_extension_dispatch.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/extensions.py skills/memory/tests/test_extension_dispatch.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 110: Owner-fork self-update, staged activation and rollback

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/features/update.py`, `skills/memory/scripts/maestro_memory/releases.py`, `third_party/avenoxbeyin/patches/update.json`, `skills/memory/tests/test_update.py`, `skills/memory/references/update.md`.
**Owns:** `skills/memory/scripts/maestro_memory/features/update.py`, `skills/memory/scripts/maestro_memory/releases.py`, `third_party/avenoxbeyin/patches/update.json`, `skills/memory/tests/test_update.py`, `skills/memory/references/update.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S3.
**Blocked on:** Decisions 1 and 3 (owner fork/channel and supported OS locking/activation matrix); no placeholder URL may become a working or shipped updater.
**Interfaces:** `check_update(ctx: ProjectContext) -> Json`; `apply_update(ctx: ProjectContext, *, version: str | None = None) -> Json`; `rollback_update(ctx: ProjectContext, *, version: str) -> Json`; handler update check|apply|rollback, upstream check/update and beyin-guncelle aliases. Sole behavior owner beyin_v3_releases.py and beyin_v3_update.py.
**Example to copy:** Pinned release/preferences/update modules as behavior examples, replacing source URLs with owner_fork_url; B active-release pointer model.

- [ ] Write failing cases with these named assertions: `test_owner_fork_only`: every release/redirect/download host+repo validated, avenoxai rejected. `test_update_without_grant`; `test_hash_failure_old_active`; `test_safe_archive_paths`; `test_crash_recovery_and_workers`; `test_min_reader_backup`; `test_readonly_plugin_self_update`: private artifact activates and skill invocation uses it. `test_rollback_preserves_newer_state`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_update.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Validate manifest schema/version/digest and artifact members, retain prior artifact, consistent state backup, drain pinned workers, atomically switch active-release.json under Task 33 update_fence→bindings→sorted project locks (update lock is outermost); pointer validates Task 1 active-release-v1. New CLI/hook launch re-resolves active artifact. No in-place cache rewrite, stale path or direct upstream update. Owner-fork publishing workflow/digest format belongs to packaging owner; no actual release in planning.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_update.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/features/update.py skills/memory/scripts/maestro_memory/releases.py skills/memory/tests/test_update.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 111: App launch, auth and independent server lifecycle

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/web/__init__.py`, `skills/memory/scripts/maestro_memory/web/server.py`, `skills/memory/scripts/maestro_memory/features/app.py`, `skills/memory/tests/test_web_auth.py`.
**Owns:** `skills/memory/scripts/maestro_memory/web/__init__.py`, `skills/memory/scripts/maestro_memory/web/server.py`, `skills/memory/scripts/maestro_memory/features/app.py`, `skills/memory/tests/test_web_auth.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S4.
**Parallel contract:** While Tasks 112/113 build, injected local stubs with frozen query/mutate/operation signatures and plan response examples are authoritative for unit tests; no import of unfinished modules. Lazy production route imports bind the completed implementations at serial Task 116 integration.
**Blocked on:** Decision 4 (browser application versus native shell); this browser-oriented deliverable cannot start until confirmed, or must be revised for the chosen native scope.
**Interfaces:** `start_app(ctx: ProjectContext, *, port: int = 0, idle_minutes: int = 30) -> Json` → url/pid/project_id/runtime_digest; `serve(ctx, *, port: int = 0, idle_minutes: int = 30) -> None`; app status|stop|--write; implement /health and /session.
**Example to copy:** Chief Host guards and upstream web token tests as data; frozen API exchange fields.

- [ ] Write failing cases with these named assertions: `test_host_origin_cross_port`; `test_launch_one_use_expiry`; `test_credentials_never_logged_stored`; `test_wrong_port_not_killed`; `test_independent_chief_restart`; `test_idle_drain_restart`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_auth.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Loopback ephemeral port, nonce/project/digest identity, 30-minute client idle shutdown. Credentials in page memory only; strict CSP/security headers, capped 8 active requests. Static assets exact allowlist, no filesystem traversal. Serve routes by imported read/write APIs, no board.json calls.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_auth.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/web/__init__.py skills/memory/scripts/maestro_memory/web/server.py skills/memory/scripts/maestro_memory/features/app.py skills/memory/tests/test_web_auth.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 112: Indexed app lists, detail chunks, usage and graph API

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/web/queries.py`, `skills/memory/tests/test_web_queries.py`, `skills/memory/tests/fixtures/api-v1.json`.
**Owns:** `skills/memory/scripts/maestro_memory/web/queries.py`, `skills/memory/tests/test_web_queries.py`, `skills/memory/tests/fixtures/api-v1.json`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S4.
**Blocked on:** Decision 4 (browser application versus native shell); this browser-oriented deliverable cannot start until confirmed, or must be revised for the chosen native scope.
**Interfaces:** `query(ctx: ProjectContext, route: str, params: Json) -> Json`; implements every GET data route in frozen API including filters/order/cursor and /api/v1/health/usage. Contract fixtures become shared read-only input after this task finishes; Wave 8 peers use plan-authoritative local stubs, then Task 116 validates equivalence to api-v1.json.
**Example to copy:** Frozen search response above and core retrieve; usage extension counters.

- [ ] Write failing cases with these named assertions: `test_every_view_route`: daily/learnings/tasks/sources/health/usage real indexed result. `test_filters_sort_ties_cursor`: exact kind/date/status/order, no skipped/duplicate rows. `test_cross_scope_404`; `test_100_rows_256kib`; `test_5mib_chunk_65536`; `test_graph_500_1500`; `test_summary_etag_304_no_rebuild`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_queries.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Indexed queries, no source scan/reindex in request. Give each request a cancellation token; AbortController/disconnect cancels queued work and SQLite progress handlers stop running queries within 250ms of observed cancellation, with a 2-second hard query deadline and no orphaned worker accumulation. Project+revision+filter-bound opaque cursors; revision conflict→409. Lazy content reads/CAS snapshots, capped graph and explicit links only. Incremental graph index makes cold process startup bounded.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_queries.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/web/queries.py skills/memory/tests/test_web_queries.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 113: App mutations and persistent operation status

**Files:** Create/modify only `skills/memory/scripts/maestro_memory/web/mutations.py`, `skills/memory/tests/test_web_mutations.py`.
**Owns:** `skills/memory/scripts/maestro_memory/web/mutations.py`, `skills/memory/tests/test_web_mutations.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S4.
**Blocked on:** Decision 4 (browser application versus native shell); this browser-oriented deliverable cannot start until confirmed, or must be revised for the chosen native scope.
**Interfaces:** `mutate(ctx: ProjectContext, note_id: str, request: Json) -> Json`; `operation(ctx: ProjectContext, operation_id: str) -> Json`; consumes engine/queue/fence. App POST/CAS maps expected hash conflict→409, slow→202 id.
**Example to copy:** Core note-edit payload and queue idempotency fixture.

- [ ] Write failing cases with these named assertions: `test_csrf_origin_required`; `test_stale_write_409`; `test_queue_100_429`; `test_restart_once`; `test_operation_project_scope`; `test_readonly_selected_denies_write`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_mutations.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: One mutation worker, 100 pending operations; long import outside request handler, queue backpressure 429/503. Stop/drain journals unfinished work; no direct runtime mutation bypass.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_mutations.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts/maestro_memory/web/mutations.py skills/memory/tests/test_web_mutations.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 114: Concert Hall shell, lists and secure API client

**Files:** Create/modify only `skills/memory/web/index.html`, `skills/memory/web/style.css`, `skills/memory/web/app.js`, `skills/memory/web/api.js`, `skills/memory/fonts/**`, `skills/memory/tests/test_web_page.py`, `skills/memory/tests/browser/app.spec.js`, `skills/memory/tests/browser/playwright.config.js`, `skills/memory/tests/browser/package.proposed.json`.
**Owns:** `skills/memory/web/index.html`, `skills/memory/web/style.css`, `skills/memory/web/app.js`, `skills/memory/web/api.js`, `skills/memory/fonts/**`, `skills/memory/tests/test_web_page.py`, `skills/memory/tests/browser/app.spec.js`, `skills/memory/tests/browser/playwright.config.js`, `skills/memory/tests/browser/package.proposed.json`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S4.
**Parallel contract:** Frozen response examples/signatures in this plan are authoritative local in-test stubs until Tasks 112/113 land. Do not read their in-progress api-v1.json or implementation in Wave 8; Task 116 reconciles the final shared fixture and real routes before S4 assembly.
**Blocked on:** Decision 4 (browser application versus native shell); this browser-oriented deliverable cannot start until confirmed, or must be revised for the chosen native scope.
**Interfaces:** `api.js::request(path, {signal,method,body} = {}) -> Promise<object>`; `app.js::renderView(state) -> void`; `reduce(state,event) -> object`. Assets consume frozen API fixtures; page/list views Search/Daily/Learnings/Tasks/Sources/Health/Usage and project badge.
**Example to copy:** Chief Concert Hall tokens/fonts/slip/chip layouts and Node fake-DOM escaping patterns; the frozen API example response embedded in this plan; inline identical stub while Task 112 builds its shared contract fixture.

- [ ] Write failing cases with these named assertions: `test_tokens_match`: gold #E4B04A and full palette/fonts match chief. `test_escape_hostile_markdown`; `test_search_abort_no_stale_commit`; `test_views_use_named_routes`; `test_pending_reconnect`; `test_no_content_credentials_storage_or_cdn`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_page.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: 250ms debounced search + AbortController; 100 rendered rows, lazy detail/chunks. No overlapping polling, ≥5 seconds between completed refreshes, pause hidden. Copy OFL font assets as data, submit license notice proposals to packaging owner. Pin exact dev-only @playwright/test proposal, runtime npm-free. Browser execution/screenshots belong to final verification.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_page.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_web_page.py` (external cache); Run `node --check skills/memory/web/app.js` and `node --check skills/memory/web/api.js` and `node --check skills/memory/tests/browser/app.spec.js` and `node --check skills/memory/tests/browser/playwright.config.js`. Report test evidence and inventory/proposal deltas.

### Task 115: Obsidian-style graph worker and accessible backlinks

**Files:** Create/modify only `skills/memory/web/graph-worker.js`, `skills/memory/web/graph.js`, `skills/memory/tests/test_graph_page.py`, `skills/memory/tests/browser/graph.spec.js`.
**Owns:** `skills/memory/web/graph-worker.js`, `skills/memory/web/graph.js`, `skills/memory/tests/test_graph_page.py`, `skills/memory/tests/browser/graph.spec.js`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S4.
**Blocked on:** Decision 4 (browser application versus native shell); this browser-oriented deliverable cannot start until confirmed, or must be revised for the chosen native scope.
**Interfaces:** `graph.js::mountGraph(container, api) -> {destroy(): void}`; worker input `{type:"layout",request_id,nodes,edges,reduced_motion}`, output `{type:"positions",request_id,positions}`. Page imports graph module lazily; worker caps 500 nodes/1500 edges.
**Example to copy:** Page shell API request interface and frozen /graph response, Concert Hall tokens.

- [ ] Write failing cases with these named assertions: `test_worker_caps_cancel`; `test_no_main_thread_layout`; `test_keyboard_backlinks`; `test_reduced_motion`; `test_large_graph_truncated`; `test_stale_request_ignored`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_graph_page.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Incremental worker layout with cancellation, explicit wikilinks/backlinks only; keyboard list view works without canvas/worker, no invented similarity edges. Independent graph errors leave lists usable.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_graph_page.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_graph_page.py` (external cache); Run `node --check skills/memory/web/graph-worker.js` and `node --check skills/memory/web/graph.js` and `node --check skills/memory/tests/browser/graph.spec.js`. Report test evidence and inventory/proposal deltas.

### Task 116: Real-server latency, cancellation, RSS and readiness gate

**Files:** Create/modify only `skills/memory/tests/test_web_performance.py`, `skills/memory/tests/performance_fixture.py`, `docs/memory-port/performance.md`.
**Owns:** `skills/memory/tests/test_web_performance.py`, `skills/memory/tests/performance_fixture.py`, `docs/memory-port/performance.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S4.
**Blocked on:** Decision 4 (browser application versus native shell); this browser-oriented deliverable cannot start until confirmed, or must be revised for the chosen native scope.
**Interfaces:** `make_large_vault(root: Path, *, records: int = 100000, large_note_bytes: int = 5242880) -> Json`; `measure_server(ctx: ProjectContext, *, runs: int = 30) -> Json` in test module. First reconcile Tasks 111/114 local contract stubs against completed api-v1.json and queries/mutations signatures; `test_contract_stubs_match_real_routes` covers every named route/envelope. Gate real HTTP server/subprocess, not stub or mock fetch.
**Example to copy:** API pagination fixture, Python perf_counter/resource and server process sampling; fake fixtures for performance harness failures.

- [ ] Write failing cases with these named assertions: `test_real_cold_warm_gate`: 30 cold-process and 100 warm requests. `test_cancel_ack`: obsolete query canceled/ignored <=250ms, no accumulation. `test_rss_bound`: server≤512MiB RSS and repeated queries growth≤32MiB. `test_graph_ready`: first capped graph≤2s cold/500ms warm. `test_large_note_chunk_latency`: 5MiB source paged without whole-note transfer.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_performance.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Document gate host: Linux x86_64, 2 dedicated vCPU, 8GiB RAM, local SSD, Python 3.11, no network; also record macOS results. Cold = restart server/open existing on-disk index, no warm query cache; index construction measured separately. Search p95≤1000ms cold/250ms warm, startup health≤2s; 5MiB chunk p95≤500ms warm. Mixed load 8 clients, queue caps retained. Any threshold failure blocks S4; capture raw distributions/environment and no weakening to timing-only evidence.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_web_performance.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_web_performance.py skills/memory/tests/performance_fixture.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 117: Lazy chief Memory entry and app handoff

**Files:** Create/modify only `skills/chief/dashboard.html`, `skills/chief/scripts/chief-run.py`, `skills/chief/tests/test_dashboard_page.py`, `skills/chief/tests/test_chief_run.py`.
**Owns:** `skills/chief/dashboard.html`, `skills/chief/scripts/chief-run.py`, `skills/chief/tests/test_dashboard_page.py`, `skills/chief/tests/test_chief_run.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S4.
**Blocked on:** Decision 4 (browser application versus native shell); this browser-oriented deliverable cannot start until confirmed, or must be revised for the chosen native scope.
**Interfaces:** `chief-run.py memory-app --project PATH`; guarded POST /memory-app JSON `{repo_key}` resolves known checkout only, returns `{url}` with launch fragment. No client path accepted, no contents in board.json.
**Example to copy:** Existing /open-chat/archive guards and lazy dashboard action.

- [ ] Write failing cases with these named assertions: New exact unittest names: `test_memory_entry_is_lazy_and_guarded`, `test_unknown_repo_key_refused`, `test_chief_board_has_no_memory_payload`, `test_memory_process_survives_chief_restart`; unknown repo→404, launch count before click=0, board has no memory field.
- [ ] Run `python3 -B -m unittest discover -s skills/chief/tests -p test_dashboard_page.py -k memory; python3 -B -m unittest discover -s skills/chief/tests -p test_chief_run.py -k memory`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Pending/error state and rel=noopener; strict Origin/Host. Increment DASHBOARD_VERSION once above reconciled baseline. Keep app usable if chief freezes; do not bundle unrelated chief issues #16–#18. Verify only new methods by names found in the test classes, full modules run in final gate.
- [ ] Run `python3 -B -m unittest discover -s skills/chief/tests -p test_dashboard_page.py -k memory; python3 -B -m unittest discover -s skills/chief/tests -p test_chief_run.py -k memory` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/chief/scripts/chief-run.py skills/chief/tests/test_dashboard_page.py skills/chief/tests/test_chief_run.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 118: Serial runtime/registry assembly — one checkpoint per slice

**Files:** Create/modify only `third_party/avenoxbeyin/lock.json`, `third_party/avenoxbeyin/series.json`, `third_party/avenoxbeyin/capabilities.json`, `third_party/avenoxbeyin/translations.json`, `skills/memory/locales/en.json`, `skills/memory/templates/map.json`, `skills/memory/runtime/**`, `skills/memory/scripts/maestro_memory/commands.json`, `skills/memory/helpers.json`, `skills/memory/tests/test_assembly.py`.
**Owns:** `third_party/avenoxbeyin/lock.json`, `third_party/avenoxbeyin/series.json`, `third_party/avenoxbeyin/capabilities.json`, `third_party/avenoxbeyin/translations.json`, `skills/memory/locales/en.json`, `skills/memory/templates/map.json`, `skills/memory/runtime/**`, `skills/memory/scripts/maestro_memory/commands.json`, `skills/memory/helpers.json`, `skills/memory/tests/test_assembly.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: integration.
**Blocked on:** Decisions 1/2/3/5 for S1+ release checkpoints; Decision 4 additionally for S4. S0 may retain explicitly unresolved metadata but produces no releasable artifact.
**Interfaces:** Own all frozen vendor/command/runtime outputs. Each checkpoint accepts exact proposal files from completed tasks, registers only that slice’s tokens/handler/schemas/test IDs, and emits deterministic digests. No source behavior editing here; return a faulty proposal to its sole owner.
**Example to copy:** commands.json longest-token example and patch/lock schemas above.

- [ ] Write failing cases with these named assertions: `test_stacked_wave_dry_run`: combine every proposal, no source hash/catalog/owner conflict. `test_dispatch_subcommands_and_exit5`. `test_no_unowned_schema`. `test_inventory_coverage_by_slice`. `test_build_twice`. `test_s1_s2_no_avenoxai_urls`: scan every generated runtime file byte-for-byte; assert no avenoxai URL, future modules/import edges/routes/callbacks absent, direct and alias invocation exit5 with zero network/process calls. `test_template_map_consumed`: every proposed starter mapping yields an English packaged destination, valid links and new-vault path; no Turkish output filenames. `test_slice_skill_guide`: checkpoint skill commands resolve only due handlers.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_assembly.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Checkpoint S1 after kit/core/catalogs/starter overlays: activate core and complete English catalog; consume Tasks 84–87 template-map.proposed report data into templates/map.json (source, pristine_sha256, packaged_path, vault_relative_path, legacy_aliases), consumed by Task 32 init. Filter modules/dispatch by commands.json slice as frozen above; future feature absence is slice availability, never a feature opt-in/default. S2 after migration/lifecycle/operations/docs/templates: register these plus dated cutover; S3 after capture/bridges/extensions/update: helper lock, usable feature workflows; S4 after app: all routes. S0 creates valid initial lock/empty series/registries without a release claim. At EACH slice checkpoint first dry-run all stacked proposals and emit a candidate; expected missing current-slice review rows are explicit blockers. After its security owner delivers adapted cases/ledger, consume those proposals and seal by running `check --slice Sx` and `audit-coverage --slice Sx`; both must pass before final-digest signoff/release. This candidate→review→seal order avoids a dependency cycle. Earlier future rows must carry exact owner, destination and parity mapping; no ignored bucket. Reopen checkpoint only serially after original-owner fixes.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_assembly.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_assembly.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 119: Serial manifests, hooks and CI integration — one checkpoint per slice

**Files:** Create/modify only `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json`, `hooks/claude-code.json`, `CHANGELOG.md`, `README.md`, `INSTALL.md`, `.github/workflows/test.yml`, `tests/plugin.test.sh`, `tests/memory.test.sh`, `tests/memory-browser.test.sh`, `skills/memory/tests/browser/package.json`, `skills/memory/tests/browser/package-lock.json`.
**Owns:** `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.agents/plugins/marketplace.json`, `hooks/claude-code.json`, `CHANGELOG.md`, `README.md`, `INSTALL.md`, `.github/workflows/test.yml`, `tests/plugin.test.sh`, `tests/memory.test.sh`, `tests/memory-browser.test.sh`, `skills/memory/tests/browser/package.json`, `skills/memory/tests/browser/package-lock.json`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: integration.
**Blocked on:** Decisions 1/2/3/5 for every release checkpoint; Decision 4 additionally for S4. Test URLs in fixtures are not owner fork answers.
**Interfaces:** Integrate release manifests/version pins, Claude hook registration and CI/test runners only. Consume CLI from Task 127, artifact builder from Task 128 and complete notices from Task 129; no implementation of those units here.
**Example to copy:** Existing tests/plugin.test.sh versions/no-Codex-hooks assertions; chief argparse; chief fonts OFL notices; Avenox MIT and docs/v3/THIRD-PARTY-JEV.txt Forn MIT.

- [ ] Add slice cases to `tests/plugin.test.sh`: version pins agree; Claude uses claude-hook.py once; Codex has no hooks; packaged source/update URL equals the answered owner fork/channel; any `<OWNER>` or `<MEMORY_FORK_REPO>` placeholder is a release-blocking failure; shell runner invokes each applicable suite once.
- [ ] Run `bash tests/run.sh tests/plugin.test.sh`; expect the new manifest/hook assertions to fail before registration.
- [ ] Implement only this bounded deliverable: At each slice checkpoint first require `python3 -B scripts/memory-vendor.py check-decisions --slice Sx --release` to pass, then register available handlers, sync version pins/changelog accurately, include notices for current dependency inventory, configure CI/tools and package archive. S2 registers claude-hook.py once, no enable step; S3 packages update bootstrap/artifact and owner-source manifest without project opt-ins; S4 installs dev-only pinned Playwright with npm ci plus pinned Chromium in CI setup, runs browser via tests/memory-browser.test.sh once. tests/memory.test.sh discovers test_*.py once; adapted parity runner selects due-slice cases, no original runner. Docs live in docs/memory-port, not docs/memory. Publishing remote artifacts requires later release authorization.
- [ ] Run `bash tests/run.sh tests/plugin.test.sh` and `bash -n tests/memory.test.sh tests/memory-browser.test.sh`; expect PASS. Exact slice/browser suite execution belongs to final verification. Report registration/version/CI evidence and no cross-owner edits.

### Task 120: S1 security review and semantic parity

**Files:** Create/modify only `docs/memory-port/security-s1.md`, `docs/memory-port/parity-s1.json`, `skills/memory/tests/test_security_s1.py`, `skills/memory/tests/ported_upstream/s1/**`.
**Owns:** `docs/memory-port/security-s1.md`, `docs/memory-port/parity-s1.json`, `skills/memory/tests/test_security_s1.py`, `skills/memory/tests/ported_upstream/s1/**`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: reviewS1.
**Interfaces:** Review assembled S1 candidate, source-test inventory and package. Consume original owners’ semantic-test mappings and adapt due source assertions in small, source-file-specific cases as preserved|translated|replaced:<test-id>:<reason> importing port only; no missing/skip-by-renaming tests. Review scope: binding/scope, note/task/receipt/hash writes, private storage, catalog/alias bypass, core licenses.
**Example to copy:** Pinned upstream semantic assertions as inert data, adapted to fixture_project; previous slice’s parity ledger for cumulative checks.

- [ ] Write failing cases with these named assertions: `test_s1_attack_regressions`: concrete boundary failures in scope above; `test_due_inventory_no_unaccounted`: zero due capability/doc/template/test/license rows. S3 asserts configured workflows work without project grants and reject avenoxai update; S4 reruns cross-slice bypass paths.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_security_s1.py` and `python3 -B -m unittest discover -s skills/memory/tests/ported_upstream/s1 -p 'test_*.py'` and, after seal, `python3 -B scripts/memory-vendor.py audit-coverage --slice S1`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Review/cases pass: adapt and run only this slice’s new semantic cases (not the cumulative suite); audit missing registry rows as proposals for assembly seal. Final-digest signoff: after assembly/package seal, rerun the targeted security cases and coverage audit; whole cumulative parity runs only in final verification. Produce risk-ranked source-located findings. Every high/critical blocks release; fixes return to original file owners then assembly/package checkpoint and affected review rerun. Earlier reviews occur BEFORE each corresponding independent release; S4 additionally reconciles every tracked source/test row and human English/ASCII-Turkish completion. No security certification claim.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_security_s1.py` and `python3 -B -m unittest discover -s skills/memory/tests/ported_upstream/s1 -p 'test_*.py'` and, after seal, `python3 -B scripts/memory-vendor.py audit-coverage --slice S1` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_security_s1.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 121: S2 security review and semantic parity

**Files:** Create/modify only `docs/memory-port/security-s2.md`, `docs/memory-port/parity-s2.json`, `skills/memory/tests/test_security_s2.py`, `skills/memory/tests/ported_upstream/s2/**`.
**Owns:** `docs/memory-port/security-s2.md`, `docs/memory-port/parity-s2.json`, `skills/memory/tests/test_security_s2.py`, `skills/memory/tests/ported_upstream/s2/**`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: reviewS2.
**Interfaces:** Review assembled S2 candidate, source-test inventory and package. Consume original owners’ semantic-test mappings and adapt due source assertions in small, source-file-specific cases as preserved|translated|replaced:<test-id>:<reason> importing port only; no missing/skip-by-renaming tests. Review scope: migration/SQLite backup, editor races, wrap/export/commit selection, lifecycle timeout/queue, cutover date and hook patch.
**Example to copy:** Pinned upstream semantic assertions as inert data, adapted to fixture_project; previous slice’s parity ledger for cumulative checks.

- [ ] Write failing cases with these named assertions: `test_s2_attack_regressions`: concrete boundary failures in scope above; `test_due_inventory_no_unaccounted`: zero due capability/doc/template/test/license rows. S3 asserts configured workflows work without project grants and reject avenoxai update; S4 reruns cross-slice bypass paths.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_security_s2.py` and `python3 -B -m unittest discover -s skills/memory/tests/ported_upstream/s2 -p 'test_*.py'` and, after seal, `python3 -B scripts/memory-vendor.py audit-coverage --slice S2`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Review/cases pass: adapt and run only this slice’s new semantic cases (not the cumulative suite); audit missing registry rows as proposals for assembly seal. Final-digest signoff: after assembly/package seal, rerun the targeted security cases and coverage audit; whole cumulative parity runs only in final verification. Produce risk-ranked source-located findings. Every high/critical blocks release; fixes return to original file owners then assembly/package checkpoint and affected review rerun. Earlier reviews occur BEFORE each corresponding independent release; S4 additionally reconciles every tracked source/test row and human English/ASCII-Turkish completion. No security certification claim.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_security_s2.py` and `python3 -B -m unittest discover -s skills/memory/tests/ported_upstream/s2 -p 'test_*.py'` and, after seal, `python3 -B scripts/memory-vendor.py audit-coverage --slice S2` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_security_s2.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 122: S3 security review and semantic parity

**Files:** Create/modify only `docs/memory-port/security-s3.md`, `docs/memory-port/parity-s3.json`, `skills/memory/tests/test_security_s3.py`, `skills/memory/tests/ported_upstream/s3/**`.
**Owns:** `docs/memory-port/security-s3.md`, `docs/memory-port/parity-s3.json`, `skills/memory/tests/test_security_s3.py`, `skills/memory/tests/ported_upstream/s3/**`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: reviewS3.
**Interfaces:** Review assembled S3 candidate, source-test inventory and package. Consume original owners’ semantic-test mappings and adapt due source assertions in small, source-file-specific cases as preserved|translated|replaced:<test-id>:<reason> importing port only; no missing/skip-by-renaming tests. Review scope: capture SSRF/desktop/helpers, ingest auth/backpressure, providers/keys, scheduler/bridge/extension paths, fork self-update source/artifacts/rollback.
**Example to copy:** Pinned upstream semantic assertions as inert data, adapted to fixture_project; previous slice’s parity ledger for cumulative checks.

- [ ] Write failing cases with these named assertions: `test_s3_attack_regressions`: concrete boundary failures in scope above; `test_due_inventory_no_unaccounted`: zero due capability/doc/template/test/license rows. S3 asserts configured workflows work without project grants and reject avenoxai update; S4 reruns cross-slice bypass paths.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_security_s3.py` and `python3 -B -m unittest discover -s skills/memory/tests/ported_upstream/s3 -p 'test_*.py'` and, after seal, `python3 -B scripts/memory-vendor.py audit-coverage --slice S3`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Review/cases pass: adapt and run only this slice’s new semantic cases (not the cumulative suite); audit missing registry rows as proposals for assembly seal. Final-digest signoff: after assembly/package seal, rerun the targeted security cases and coverage audit; whole cumulative parity runs only in final verification. Produce risk-ranked source-located findings. Every high/critical blocks release; fixes return to original file owners then assembly/package checkpoint and affected review rerun. Earlier reviews occur BEFORE each corresponding independent release; S4 additionally reconciles every tracked source/test row and human English/ASCII-Turkish completion. No security certification claim.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_security_s3.py` and `python3 -B -m unittest discover -s skills/memory/tests/ported_upstream/s3 -p 'test_*.py'` and, after seal, `python3 -B scripts/memory-vendor.py audit-coverage --slice S3` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_security_s3.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 123: S4 security review and semantic parity — cumulative closure

**Files:** Create/modify only `docs/memory-port/security-s4.md`, `docs/memory-port/parity-s4.json`, `skills/memory/tests/test_security_s4.py`, `skills/memory/tests/ported_upstream/s4/**`.
**Owns:** `docs/memory-port/security-s4.md`, `docs/memory-port/parity-s4.json`, `skills/memory/tests/test_security_s4.py`, `skills/memory/tests/ported_upstream/s4/**`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: reviewS4.
**Interfaces:** Review assembled S4 candidate, source-test inventory and package. Consume original owners’ semantic-test mappings and adapt due source assertions in small, source-file-specific cases as preserved|translated|replaced:<test-id>:<reason> importing port only; no missing/skip-by-renaming tests. Review scope: app Host/Origin/CSRF/token/CSP, stale cursors/CAS, graph limits/performance and cumulative S1–S3 boundaries.
**Example to copy:** Pinned upstream semantic assertions as inert data, adapted to fixture_project; previous slice’s parity ledger for cumulative checks.

- [ ] Write failing cases with these named assertions: `test_s4_attack_regressions`: concrete boundary failures in scope above; `test_due_inventory_no_unaccounted`: zero due capability/doc/template/test/license rows. S3 asserts configured workflows work without project grants and reject avenoxai update; S4 reruns cross-slice bypass paths.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_security_s4.py` and `python3 -B -m unittest discover -s skills/memory/tests/ported_upstream/s4 -p 'test_*.py'` and, after seal, `python3 -B scripts/memory-vendor.py audit-coverage --slice S4`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: Review/cases pass: adapt and run only this slice’s new semantic cases (not the cumulative suite); audit missing registry rows as proposals for assembly seal. Final-digest signoff: after assembly/package seal, rerun the targeted security cases and coverage audit; whole cumulative parity runs only in final verification. Produce risk-ranked source-located findings. Every high/critical blocks release; fixes return to original file owners then assembly/package checkpoint and affected review rerun. Earlier reviews occur BEFORE each corresponding independent release; S4 additionally reconciles every tracked source/test row and human English/ASCII-Turkish completion. No security certification claim.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_security_s4.py` and `python3 -B -m unittest discover -s skills/memory/tests/ported_upstream/s4 -p 'test_*.py'` and, after seal, `python3 -B scripts/memory-vendor.py audit-coverage --slice S4` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_security_s4.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 124: Real Claude/Codex cold-session and sandbox smoke harness

**Files:** Create/modify only `scripts/memory-client-smoke.py`, `skills/memory/tests/test_client_smoke_harness.py`, `docs/memory-port/client-smoke.md`.
**Owns:** `scripts/memory-client-smoke.py`, `skills/memory/tests/test_client_smoke_harness.py`, `docs/memory-port/client-smoke.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: gates.
**Interfaces:** `run_client_smoke(harness: str, *, project: Path, engine: Path, output: Path) -> Json`; CLI `--harness claude|codex --project PATH --engine PATH --output PATH`. Runs genuine installed client CLI with isolated home/project; record exact client versions, configuration and sandbox settings.
**Example to copy:** Current installed `claude --help` / `codex exec --help` during build; tests use fake client binaries only to test harness reporting, never claim actual integration.

- [ ] Write failing cases with these named assertions: `test_missing_client_is_blocker`; `test_report_records_real_version`; `test_no_persistent_sandbox_bypass`; real scenarios: skill discovery, private state outside repo, SessionStart delivery in Claude, manual Codex session, duplicate Stop/end, cache upgrade and owner-fork active-artifact replacement.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_client_smoke_harness.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: On real clients, bind fixture project and read/write outside checkout to memory home under supported sandbox configuration. Demonstrate least-scoped writable root/config needed by Codex; persist documented setup only in fixture/client instructions, no --dangerously-bypass-approvals-and-sandbox workaround. Verify hook stdout/schema and no Codex hooks; actual client denial/missing account is a release blocker, not mocked PASS. Run at each slice final gate with relevant scenarios, S3 fake local release transport exercises actual selected artifact.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_client_smoke_harness.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q scripts/memory-client-smoke.py skills/memory/tests/test_client_smoke_harness.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 125: Native platform core checks and explicit Windows boundary

**Files:** Create/modify only `skills/memory/tests/test_platform_core.py`, `docs/memory-port/platforms.md`.
**Owns:** `skills/memory/tests/test_platform_core.py`, `docs/memory-port/platforms.md`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: gates.
**Blocked on:** Decision 3 (Windows scope); neither inclusion nor deferral is settled by the recommendation, and platform-completion evidence cannot pass before the answer.
**Interfaces:** `platform_core_report() -> Json` in test module; one support matrix driven by owner choice. Linux/macOS required. Windows status remains unresolved until owner answers; if included run identical Python core plus native ACL/path/replace tests on windows-latest.
**Example to copy:** Kit project identity/path fixtures, transactions lock/atomic replace, WINDOWS-CAPTURE-ABI.md for capture contract only.

- [ ] Write failing cases with these named assertions: `test_native_lock_exclusion`; `test_replace_open_handle`; `test_private_permissions_acl`; `test_path_identity_case_unicode_drive_unc`; `test_timezone_midnight_dst`; `test_state_home_override`. Windows mocks/ABI fixtures do not count as native support.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_platform_core.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: If Windows out: document unsupported/deferred and avoid support claims/default path as supported. If in: packaging owner adds Windows native CI with py -3.11 and user-only ACL validation; all platform tests and core discovery pass before any supported release. Feature OS capability matrix distinguishes core support from desktop prerequisites.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_platform_core.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_platform_core.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 126: Slice-aware adapted parity selector

**Files:** Create/modify only `skills/memory/tests/test_upstream_parity.py`, `skills/memory/tests/test_parity_selector.py`.
**Owns:** `skills/memory/tests/test_upstream_parity.py`, `skills/memory/tests/test_parity_selector.py`
**Frozen:** global list; named serial checkpoints only.
**Read first:** decisions/contracts and example. Phase: S0.
**Interfaces:** Load only reviewed `ported_upstream/s1..s4` cases selected by MAESTRO_MEMORY_VERIFY_SLICE; `load_tests(loader, tests, pattern)` selects cumulative due cases and validates original-id ledger.
**Example to copy:** Inventory original test IDs plus slice parity JSON ledgers.

- [ ] Write failing cases with these named assertions: `test_s1_never_imports_future`; `test_missing_due_case_fails`; `test_duplicate_id_fails`; `test_replacement_requires_reason`; `test_no_source_installer_import`.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_parity_selector.py`; expect FAIL before implementation; missing prerequisites are not skips.
- [ ] Implement only this bounded deliverable: No optional-dependency skip for advertised capability; mocked providers/helpers are explicit semantic tests, native client/platform gates separate. Selector never executes original upstream runner. Each slice security owner supplies its own adapted case directory. At S0 the selector harness constructs tiny synthetic ledgers/cases in fixture directories; no actual S1 ledger is required to pass its own unit tests. Actual cumulative parity remains a final-verification command.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_parity_selector.py` again; expect PASS. Syntax check: `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/tests/test_upstream_parity.py skills/memory/tests/test_parity_selector.py` (external cache). Report test evidence and inventory/proposal deltas.

### Task 127: CLI dispatch and active owner-artifact bootstrap

**Files:** Create/modify only `skills/memory/scripts/memory.py`, `skills/memory/tests/test_cli.py`.
**Owns:** `skills/memory/scripts/memory.py`, `skills/memory/tests/test_cli.py`
**Interfaces:** `main(argv: list[str] | None = None) -> int`; `select_engine(home: Path, packaged: Path) -> Path`; `install_launcher(home: Path, packaged_entry: Path) -> Path` atomically installs the same stdlib bootstrap bytes at home/launchers/memory.py and CAS-registers the current packaged path/digest in bindings.json; longest-token dispatch/envelope/exit codes frozen above. Select only lock-validated artifact; Task 1 read_active_release validates the frozen pointer without importing Task 110. Missing/stale artifact may fall back only to a currently registered and digest-valid packaged entry; unknown schemas/path escapes fail closed with remedy. No cached obsolete executable path is used.
**Example to copy:** Chief argparse/JSON entry pattern; frozen commands.json capture/clipboard prefix and B active-release pointer.

- [ ] Add failing assertions: `test_cli_envelope_all_exits`: 0–6 correct. `test_nested_tokens`: capture clipboard/helpers dispatch to different handlers. `test_setup_preferences_handlers_owned`; `test_skill_only_readonly_cache`; `test_active_artifact_cas_digest`; `test_cache_upgrade_preserves_private_state`. `test_stable_launcher_registration`: binding CAS, active-release fixtures, no updater import and no CLAUDE_PLUGIN_ROOT dependency; cutover integration owns the post-update hook test.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_cli.py`; expect failure before implementation.
- [ ] Implement: Implement stdlib bootstrap/dispatch only, no update downloader. At S1 use packaged artifact and Task 1 schema reader with fixture pointers; S3 producer is Task 110, so no Wave 2 import/dependency on releases.py. Each trusted packaged setup invocation registers the current location before cache retirement under monotonic generation/version CAS; older cache invocations cannot regress a newer binding; installed launcher re-resolves active or current packaged entry at each launch and never overwrites the binding with its own launcher path. CLI/schema version supports bootstrap compatibility and refuses incompatible releases. Help lists current routes; future names return exit5. No PATH discovery or global settings writes.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_cli.py`; expect PASS using isolated fixtures. Report exact test/coverage evidence and proposal deltas; no cross-owner edits or automatic commit.

### Task 128: Deterministic owner-fork update artifact builder

**Files:** Create/modify only `scripts/memory-release.py`, `skills/memory/tests/test_release_package.py`.
**Owns:** `scripts/memory-release.py`, `skills/memory/tests/test_release_package.py`
**Blocked on:** Decisions 1/2/3/5 for real artifacts and completion; Decision 4 additionally for S4. S0 exercises synthetic fixtures only; unresolved actual metadata cannot produce a distributable package.
**Interfaces:** `package_release(repo: Path, *, version: str, output: Path) -> Json`; CLI `python3 -B scripts/memory-release.py --version VERSION --output DIR` creates artifact and manifest, never publishes. Manifest v1 `{schema_version:1,owner_fork,version,runtime_digest,minimum_bootstrap_version,minimum_reader_version,artifact:{filename,sha256,size}}`.
**Example to copy:** Vendor sorted tree digest and archive fixture in test_vendor.py; memory skill self-contained layout.

- [ ] Add failing assertions: `test_archive_all_skill_assets_not_state`; `test_two_archives_byte_identical`: sorted names, fixed metadata. `test_manifest_digest_version_fork`; `test_unsafe_member_rejected`; `test_release_placeholder_blocker`: real packaging calls validate_decisions(--release) and rejects unresolved answers or fork placeholders. `test_owner_artifact_roundtrip`: bootstrap resolves unpacked artifact.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_release_package.py`; expect failure before implementation.
- [ ] Implement: Validate answered release decisions via Task 3 validate_decisions before real packaging. Archive only the skill’s distributable source/runtime/templates/catalogs/web/fonts/notices plus entry metadata, excluding state/credentials/tests not needed at runtime. Fixed archive timestamps/modes and explicit member allowlist. Generate artifact locally at S1+ package checkpoint and S3 fork update fixture; separate release authorization controls upload.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_release_package.py`; expect PASS using isolated fixtures. Report exact test/coverage evidence and proposal deltas; no cross-owner edits or automatic commit.

### Task 129: Serial notices and memory skill guide checkpoints

**Files:** Create/modify only `THIRD_PARTY_NOTICES.md`, `skills/memory/SKILL.md`, `skills/memory/licenses/**`, `skills/memory/tests/test_licenses.py`.
**Owns:** `THIRD_PARTY_NOTICES.md`, `skills/memory/SKILL.md`, `skills/memory/licenses/**`, `skills/memory/tests/test_licenses.py`
**Interfaces:** Sole owner of skills/memory/SKILL.md and notices/licenses for every slice; exact notices `skills/memory/licenses/AVENOX-MIT.txt`, `FORN-MIT.txt`, and OFL copies named from chief/fonts. No other task writes licenses or root THIRD_PARTY_NOTICES.md.
**Example to copy:** Upstream LICENSE copyright2026 Avenox; docs/v3/THIRD-PARTY-JEV.txt copyright2026 Forn; complete chief font OFL texts.

- [ ] Add failing assertions: `test_complete_mit_forn_ofl`: preserved full text in plugin/skills-only/update archives. `test_nested_dependency_notices`; `test_every_font_has_ofl`; `test_maestro_license_unchanged`. `test_skill_matches_slice`: S1–S4 discovery/examples name only available commands, reference current contracts and preserve hook-free Codex; no deterministic workflow prose duplicates scripts.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_licenses.py`; expect failure before implementation.
- [ ] Implement: At candidate and seal checkpoints S1–S4, create/update the thin memory skill guide for the current commands and judgment/discovery; validate against commands.json before artifacts are built. S1 copy both MIT notices and source provenance; S3 add every helper/provider/extension distributed dependency notice; S4 add all bundled fonts/OFL texts. Aggregate reviewed dependency proposals into a component map; reject incomplete artifact notices before packaging. Resume this same serial owner at each slice, no new owner/glob overlap.
- [ ] Run `python3 -B -m unittest discover -s skills/memory/tests -p test_licenses.py`; expect PASS using isolated fixtures. Report exact test/coverage evidence and proposal deltas; no cross-owner edits or automatic commit.

### Task 130: Final verification — each released slice, all suites once

**Files:** Create/modify only `docs/memory-port/verification.md`.
**Owns:** `docs/memory-port/verification.md`
**Interfaces:** Final release gate for S1|S2|S3|S4 after that slice’s assembly/package seal and final-digest security signoff. Future suites are unavailable, not passed. Fixes return to original owners; do not broaden ownership here.
**Example to copy:** Existing `tests/run.sh` discovery and CI macOS Bash 3.2 shim; commands below use fresh temporary fixture directories, never actual user memory.

- [ ] Require `python3 --version` ≥3.11, `node --version`, `shellcheck --version` =0.11.0 and the configured Bash. Set `MAESTRO_MEMORY_VERIFY_SLICE=S1|S2|S3|S4` to the single candidate. CI has already installed pinned dev-only browser dependencies/Chromium for S4. Missing tools/clients/native platform evidence block the release.
- [ ] Run `python3 -B scripts/memory-vendor.py check-decisions --slice "$MAESTRO_MEMORY_VERIFY_SLICE" --release`; unresolved required owner answers or fork placeholders block release, never skip or infer an answer.
- [ ] Run `bash tests/run.sh` once on Linux Bash5 and once under the macOS `/bin/bash`3.2 CI shim. This includes memory units/integration/concurrency, due-slice adapted parity and every existing chief/plugin/wrap-up/ownership shell suite once. tests/memory.test.sh runs normal `test_*.py` discovery once; security-adapted cases live in ported_upstream and load only through test_upstream_parity. S4 browser runner runs once through the shell runner. No original upstream runner or advertised-feature skip. If Windows included, run `py -3.11 -B -m unittest discover -s skills/memory/tests -p "test_*.py"` on native Windows CI as well; require ACL/lock/replace/path-case/drive/UNC/timezone cases.
- [ ] Run `python3 -B scripts/memory-vendor.py check --slice "$MAESTRO_MEMORY_VERIFY_SLICE"` and `python3 -B scripts/memory-vendor.py audit-coverage --slice "$MAESTRO_MEMORY_VERIFY_SLICE"`; expect zero unaccounted due rows. Run `python3 -B scripts/memory-vendor.py build --output "$MEMORY_BUILD_FIRST"` and `python3 -B scripts/memory-vendor.py build --output "$MEMORY_BUILD_SECOND"` (fresh temporary directories) and compare returned digests. Compile with `PYTHONPYCACHEPREFIX="$MEMORY_COMPILE_CACHE" python3 -m compileall -q skills/memory/scripts skills/memory/runtime`; cache is external/fresh.
- [ ] Run `python3 -B scripts/memory-client-smoke.py --harness claude --project "$MEMORY_FIXTURE_PROJECT" --engine "$MEMORY_FIXTURE_ENGINE" --output "$MEMORY_CLAUDE_REPORT"` and `python3 -B scripts/memory-client-smoke.py --harness codex --project "$MEMORY_FIXTURE_PROJECT" --engine "$MEMORY_FIXTURE_ENGINE" --output "$MEMORY_CODEX_REPORT"`. Require real installed client/version, skill discovery, private state outside checkout under supported sandbox config, Claude hook delivery (S2+), manual Codex lifecycle, duplicate events and cache/active-artifact upgrade. Fixture CLI subprocesses/manifest assertions alone do not pass this gate. Reports are fixture artifacts copied/redacted into verification.md, no permanent client bypass or real repo config edits.
- [ ] In the single S4 suite pass, real-server performance tests must meet the performance task’s cold/warm p95 search, cancellation, RSS, multi-megabyte chunk and graph-readiness thresholds on its documented CI host. Playwright Chromium covers 1440x900/390x844, keyboard-only/reduced motion; inspect screenshots for clipping/overflow/contrast/focus/Concert Hall style. Enforce ≤100 rendered rows, ≤500 nodes/1500 edges, no main-thread task>100ms after initial static load, p95 interaction acknowledgement<100ms. CI setup uses `npm ci --prefix skills/memory/tests/browser` and the lock-pinned Playwright Chromium install; browser script uses `npm --prefix skills/memory/tests/browser run test:browser`. No dependency downloads while product/tests execute.
- [ ] Exercise cold read-only plugin and skills-only copies with fixture home: init/note/task/receipt/recall/reindex, private scopes and cache replacement; S2 adds migration retry/rollback/cutover/concurrency, S3 adds configured capture/scoring/ingest/update without grants and missing prerequisites, S4 adds app crash/reconnect/write-conflict/graph. Real desktop/helper checks use only explicitly authorized fixture sources on advertised OS. Verify version pins, complete MIT/Forn/OFL/nested notices, git diff limited to planned paths and no secrets/state artifacts or consumer edits.
- [ ] Record exact commands/results, candidate version/digest, coverage counts, client versions/sandbox settings, platforms, screenshots/performance distributions and material limits. Fix each blocker through its owner, rerun only failing/affected suites and affected security signoff. Return a reviewable candidate; this planning role does not commit, push, publish, create a fork/branch or migrate/cut over real memory.

### Owner decisions before dependent work

1. **Fork repository:** fill `<OWNER>/<MEMORY_FORK_REPO>` and the owner release channel; this is the sole self-update source. No inferred vgozalov repository name. Recommend public MIT fork with upstream-mirror + reviewed integrated releases.
2. **Secret filtering:** should the default be on? Recommend **on** for every profile; owner can choose off via preferences, understanding clipboard/screen/files may index passwords or .env values.
3. **Windows:** in or out of the initial supported port? Recommend **out/deferred** for the first release. If in, native Windows core/ACL/path/timezone tests and CI are required before release; ABI fixtures do not establish support.
4. **App form:** separate browser application plus Concert Hall entry (recommended), or native desktop shell in this scope? Native requires revising S4 before building.
5. **Baseline:** approve the concrete reconciliation patch produced by the kit task, or choose a newer reconciled baseline. Do not approve an unseen merge.
6. **Migration and cutover:** select pilot repositories, legacy roots, vault locations and **cutover date**, after the brain is functional. Recommend Tap2Task first, private external project vault. Existing hooks/files stay on the old workflow until the reviewed pre-PR check patch, catch-up import and rollback verification pass; no ongoing compatibility exports.
7. **Build handoff:** approve this revised plan and execution method for subsequent implementation. Recommend bounded parallel-build waves with independent reviews. This planning role performs no implementation, commit, push, branch, remote release or consumer edit.

### Plan self-check evidence — Revision 2

Plan-only self-review rerun on 2026-12-02 after Revision 2:

- **Ownership PASS:** parsed all 130 numeric Task headings, single-line Owns and Files blocks; every editable path covered, 549 owned paths/globs, zero overlaps across all task owners (including serial tasks), zero frozen-path violations in parallel waves, every task scheduled.
- **Task extraction PASS:** executed the repository’s exact `task-brief` AWK program in memory for every ID 1–130; each yielded its own heading, full task and Owns, with no extra Task heading. The wrapper’s output-file/`-s` check cannot use a stdout pipe, so its unchanged extraction program was invoked directly; no temporary briefs/files were written elsewhere.
- **Coverage/consistency PASS:** all 20 Revision 1 A/B findings and all 10 Revision 2 findings have response rows; owner changes checked across A/B/D/E, slices, handlers and tests; source/alias/hash schemas, app routes, migration/queue dependencies, slice gates, real clients, performance and platform decision checked against both findings files and the frozen plan contracts. Final task is 130. These are plan checks, not product test results.
- The commit-range `ownership-check PLAN BASE HEAD TASKS` is inapplicable: this revision creates no commits and has no nonempty BASE..HEAD range. No commit-range result or implementation test pass is claimed. Only this plan was written; no branch, commit, push, consumer edit or run-ledger write occurred.

### Review responses

#### Revision 1

Numbering is A1–A10 = Review A findings 1–10; B1–B10 = Review B findings 1–10 (20 numbered findings total). A10 also includes its low-priority typo/commit-subject note. “Fixed” means the plan is revised, not that implementation/tests have run. Where the owner overrides part of a finding, the boundary remains tested under the new behavior.

| Finding | Fixed or declined | Response                                                                                                                                                            |
| ------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| A1      | Fixed             | Snapshot vendor sync-source replaces inconsistent subtree promises; installed updates use owner fork only.                                                          |
| A2      | Fixed             | Frozen API now covers Daily/Learnings/Tasks/Sources/Health/Usage and kind filters.                                                                                  |
| A3      | Fixed             | Setup/preferences have owners; S1/S2 command availability and central capability names are frozen.                                                                  |
| A4      | Fixed             | Per-slice and cumulative gates; owner change wins over disabled-feature assumptions, so reviews test usable workflows.                                              |
| A5      | Fixed             | Exact build/check/audit signatures, output requirement, defaults and CLI tests specified.                                                                           |
| A6      | Fixed             | Product documentation/evidence use docs/memory-port throughout.                                                                                                     |
| A7      | Fixed             | One behavioral owner/source, separate last-stage literal catalogs, full stacked dry-run; alias task alone owns card keys.                                           |
| A8      | Fixed             | Kit owns core/migration/queue/projection schemas and legacy_paths before S2; dependency waves corrected.                                                            |
| A9      | Fixed             | Single notice owner owns notices/licenses through every checkpoint, including font OFL coverage.                                                                    |
| A10     | Fixed             | Longest-token subcommand dispatch, one claude-hook.py path, exit5, corrected Obsidian test and descriptive commit rule.                                             |
| B1      | Fixed             | Ordered fence, WAL-safe backup, final hashes/membership, journal/CAS recovery and multiprocess/editor races specified.                                              |
| B2      | Fixed             | Explicit repo-export/commit-selection boundary excludes private data; owner change removes standing legacy exports.                                                 |
| B3      | Fixed             | Slice parity/security gate every release; owner change wins over optional-feature grant/default assumptions.                                                        |
| B4      | Fixed             | Shared schemas/queue/projector/legacy lookup freeze first; actual dependencies get later waves.                                                                     |
| B5      | Fixed             | Per-module catalog, bounded operation families, four-file docs/templates, per-client bridge and per-extension tasks carry exact files/signatures/examples/commands. |
| B6      | Fixed             | Patch/series/hash stages frozen; overlap, catalog postimage, source-owner conflict and representative bump tests added.                                             |
| B7      | Fixed             | Typed list filters/order/pagination, exchange fields, examples and shared API fixtures added.                                                                       |
| B8      | Fixed             | Real installed Claude/Codex cold/sandbox/state/hook/duplicate/cache smoke evidence gates releases.                                                                  |
| B9      | Fixed             | Owner must choose Windows; native core/ACL/replace/path/timezone checks required if included, explicit deferral otherwise.                                          |
| B10     | Fixed             | Real-server cold/warm search, cancellation, RSS, 5MiB chunk and graph readiness thresholds block S4.                                                                |

No numbered finding is declined. Owner overrides are explicit in A1 (fork updates), B2 (no standing tracked exports) and the feature tests supporting A4/B3 (usable workflows replace the old project-grant assumptions). Original plan safety choices that conflict with the owner’s revision are removed: no per-project feature grants, no managed-by-marketplace update rejection, no standing legacy compatibility exporter. Security findings test the owner-authorized usable workflows and the dated cutover instead.

#### Revision 2

“Fixed” denotes plan changes only. All Revision 1 owner changes and its response table remain in force.

| Finding | Fixed or declined | Response                                                                                                                                                                                                                   |
| ------- | ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1       | Fixed             | Tasks 3/36/37/118 enforce commands.json slice command/module closures, prune future imports/workers, and assert zero avenoxai URLs in S1/S2 runtimes.                                                                      |
| 2       | Fixed             | Task 127 installs stable memory.py through private bindings/active-release resolution; Task 52 uses this single check-ready entry and tests hook execution after cache/release replacement without CLAUDE_PLUGIN_ROOT.     |
| 3       | Fixed             | Task 1 freezes cutover-v1 and its legacy-default reader; Task 51 uses reader fixtures, while Task 52 owns the real after-cutover single-writer test.                                                                       |
| 4       | Fixed             | Task 33 freezes outer update lock/order; Task 1 freezes active-release-v1 and its reader so Task 127 never depends on the later updater.                                                                                   |
| 5       | Fixed             | sync moves to S2/Task 38; Tasks 36 core.run and 37 retrieval.run explicitly own every previously unassigned S1 route and its tests.                                                                                        |
| 6       | Fixed             | Task 89 implements prepared desktop-kind text/attachment seams before Task 91; desktop consumes that completed contract without proposing edits to a finished owner.                                                       |
| 7       | Fixed             | Dependent tasks/checkpoints explicitly block on unanswered owner decisions; release validation/packaging fails on unresolved choices or fork placeholders, with no invented answers.                                       |
| 8       | Fixed             | Templates, extensions and renamed reference destinations use English filenames; original Turkish paths remain provenance/read aliases; Task 118 consumes template-map.proposed and Task 32 init consumes its packaged map. |
| 9       | Fixed             | Sole ownership of memory/SKILL.md moves to serial Task 129, with S1–S4 candidate/seal updates before packaging and slice-aware guide checks.                                                                               |
| 10      | Fixed             | Remove repeated Obsidian test text outside the workspace owner; Wave 8 uses authoritative frozen local stubs until Tasks 112/113 finish, then Task 116 reconciles real routes/fixtures.                                    |

No Revision 2 finding is declined. The owner still must answer Decisions 1–7 above; recommendations are not approvals. Slice absence before S3 is availability staging, not disabled-by-default shipping or a new project grant.
