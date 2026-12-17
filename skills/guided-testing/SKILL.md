---
name: guided-testing
description: >
  Use when a spec or plan depends on how a real external service behaves (payments, email,
  webhooks, shipping, any API with a sandbox or test mode) and only a person with their own
  credentials can check it: writes small scripted tests the person runs in their own terminal,
  which make the calls, show what to look at, ask what only a person can see, wait and resume,
  and collect every answer into one results file the agent reads to update the spec or plan.
  Also when the user asks for sandbox tests, manual API checks, "a script I can run myself",
  "does the sandbox really do this", "check how the service behaves before we build", to test
  a service's embedded component (an onboarding form, a payment element) in a local page, or to
  read such a results file. Not for anything an agent or CI can run unattended; that belongs
  in ordinary automated tests.
---

# Guided testing

A spec can only assume how an outside service behaves: what its sandbox refuses, how long a
webhook takes, what its dashboard shows. You write small scripted tests. The person runs them
in their own terminal with their own credential. Every answer lands in one `results.md`, and
you read it and change the spec or plan. The runner holds everything repeatable; this file
holds the judgement. Paths below are relative to this skill's folder.

## When to use it, and when not

Use it when the answer needs a person: their credential, something only they can see (a
dashboard, an inbox, a receiver log), or a wait of minutes to days.

Do not use it for anything an agent or CI can run unattended, with a test key held in CI. That
belongs in ordinary automated tests. If you can write the check as one, do.

## Rules that never bend

- You never run a test in real mode. Use `--practice` only. The person runs `gt`.
- You never ask for, read, open, store or accept a credential, in any file, command or
  message. If one is pasted into the chat, do not repeat it, and tell the person to rotate it
  at the service now.
- Practice replies are canned, so practice mode does not prove the requests are valid. It
  shows only that the script runs. Validity comes from the service's current documentation
  (step 4).
- A refused or invalid input is inconclusive, never a no. Match an expected refusal on status
  and code, never on message text. Any other refusal is saved as an `unexpected refusal` with
  what was received; fix the request or ask for a rerun.
- A verdict says only what was observed. Test data is invented, never a real customer's.

## Procedure

1. **Folder.** Read the `## Skill paths` block of `AGENTS.md` (else `CLAUDE.md`) for the
   `guided-tests` key. If it is missing, ask once, suggest `guided-tests` as the default, and
   offer to add the line `- guided-tests: guided-tests` so it is not asked again.
2. **Install.** `bash scripts/install-runner.sh <folder>` copies the runner into the project,
   so the person never depends on this plugin's versioned path, and creates `service.sh` and
   `tests/` only when absent. Fill in `service.sh` from `templates/service.sh`. Run the same
   command later to update the runner; it never touches `service.sh` or `tests/`.
3. **Tests.** One test per assumption the spec rests on, from `templates/test.sh`. Each names
   its assumption, its place in the spec, its fallback, and the documentation page with the
   date. `references/writing-tests.md` has the contracts, the helpers and a walk-through.
   When the assumption is about a service's embedded component, one that stays in the page, use
   a page step: a local page holds the component, says what to do in it and asks what the
   person saw (`templates/page.html`, "Page steps" in `writing-tests.md`). Page steps need
   `python3` on the person's computer. A flow that sends the whole page to the service (a
   hosted checkout, a sign-in redirect) ends a page step: test it with a terminal step.
4. **Check the current documentation.** Fetch it. Check every request against it: method, path,
   every body field, required headers, API version. Cite the page and date in `TEST_DOCS`.
   Practice replies copy the documentation's example responses. If you cannot fetch the
   documentation, say so and ask for the page; never write a request from memory.
5. **Practice.** Run `bash <folder>/engine.sh --practice check`, then walk every test in
   practice mode with a throwaway state folder (`references/running.md`, "For the agent").
6. **Hand over.** Give the person the short command block from `references/running.md`:
   `cd` to the project, `source <folder>/start.sh`, `gt status`, `gt 1` and the rest, `gt send`,
   then paste the printed path. Say how long it takes and what they must look at. Do not ask
   for the credential, and do not wait on a result you cannot see.
7. **Read the results** and update the spec or plan (below).

## Reading results.md

What each part changes in the spec: `references/results.md`. The order:

1. The top of the file. `PARTIAL` means rows are open: act only on finished tests and give
   the person the open commands. `PRACTICE RUN` says nothing about the service. If the person
   ran or redid anything after the `Built:` time (or `gt status` warned that the file is older
   than the newest row), ask for `gt send` again.
2. `Needs attention`, first. It lists stale rows, waits, rows recorded at a wait limit, rows
   marked `checked ... after start`, every `unexpected refusal` and every inconclusive row.
3. `Fallbacks triggered`. Apply each fallback to the spec or plan, in the spec's own words.
4. A row recorded at a wait limit is an observation to design for ("not delivered 30 minutes
   after the event"). A row marked `checked ... after start` was seen late: it does not prove
   the limit held unless its detail gives an event time inside the limit.
5. Quote rows as evidence in the spec: test and row id, with the answer text.
6. Never upgrade an inconclusive row to a yes or a no. Fix the request against the
   documentation, or ask for a rerun with the exact command (`gt redo N ROW`).
7. Ask the person only for what is missing: a stale row, a waiting test, an unfinished test.

## Files

- `references/writing-tests.md`: how to write the tests (for you).
- `references/running.md`: what the person types, and what to do when a test waits, refuses or
  is interrupted.
- `references/results.md`: the results format and what each part changes in the spec.
- `examples/`: a runnable suite for a fictional payment sandbox, and
  `examples/results-example.md`.
- `templates/`, `runner/`, `scripts/install-runner.sh`: the files copied into the project.
