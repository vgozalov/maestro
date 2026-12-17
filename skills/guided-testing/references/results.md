# Reading the results

For the agent that receives a `results.md` path. A finished example is
`examples/results-example.md`: read it once, then use this page as the checklist. You read the
file; you never run a test in real mode and never ask for the credential.

## What the file holds, in order

```
# Guided test results: <service>
**PARTIAL RESULTS: sent while 3 rows were open. ...**     only when rows are open
**PRACTICE RUN: canned replies, nothing was sent. ...**   only for practice
- Built / Run tag / Rows up to: #42 / Tests: 2 (1 holds, 1 does not hold, ...)
## Summary                  one line per test: assumption, spec place, verdict, fallback
## Fallbacks triggered      each test that does not hold, with the fallback and why
## Needs attention          everything that is not a clean result
## Test N. <title>          assumption, spec, fallback, docs checked, verdict, rows, earlier values
## Notes                    what the person added with gt note
```

Verdict words: `holds`, `does not hold`, `inconclusive`, `waiting`, `incomplete`, `not run`;
`(stale)` after a verdict means a row used a value that was redone later. The Fallback cell is
`not needed`, `**TRIGGERED**: ...` or `open until settled`. Row outcomes: `observed`,
`inconclusive`, `waiting`, `not run`. Each row has an answer and a detail (the reason, such as
`limit reached: waited 0 h 31 min since 14:50 UTC`). Times are UTC.

## The order to read it

1. **Is it final?**
   - `PARTIAL RESULTS` at the top: rows are open (not run, or waiting). The list under it names
     them. Act only on tests that are finished and not listed there. Give the person the open
     commands from `Needs attention` and say that you will read the file again after `gt send`.
   - `PRACTICE RUN`: nothing was sent. These results say nothing about the service. Do not change
     the spec from it.
   - Older than the newest row: `Rows up to: #N` and `Built:` say how far the file reaches. If the
     person ran or redid anything after `Built:`, or `gt status` printed "results.md is older than
     the newest saved row", the file is out of date. Ask for `gt send` again and the new path.
2. **Needs attention.** Read it before the per-test tables; each line is something you must not
   treat as a plain yes or no. The lines, and what each means:

   | Line | Meaning | You |
   | --- | --- | --- |
   | `row X.Y is stale: it used A saved ..., and A was saved again ...` | The row used a value that changed after it was saved. | Do not rely on it. Ask for `gt redo N X.Y` (printed in the line). |
   | `Test N is waiting for <what> (next check ..., limit ...)` | The test is not finished. | Give the person the command: `gt N` after the time. |
   | `row X.Y reached its wait limit: <answer>` | The thing did not happen by the limit. The answer is what was seen. | An observation to design for: see "Wait limits". |
   | `row X.Y was checked after its wait limit (checked 47 h 3 min after start, limit 30 min): <answer>` | A late answer: saved after the limit, however the step got there. It does not show the limit held. | Do not write "within the limit". Use the event time in its detail, if any (`event at ..., inside the limit`). |
   | `row X.Y is inconclusive: <answer>` | The row could not answer the question. | See "Inconclusive rows". |
   | `Test N not run` / `partly done (X.Y not run)` | Unfinished. | Give the person `gt N`. |

3. **Fallbacks triggered.** Each entry is a test that does not hold, with the test's own fallback
   and the reason. Apply the fallback to the spec or plan, in the spec's wording. Apply them
   before anything else: they change the design.
4. **Summary and per-test sections** for tests that hold, then the rest.
5. **Earlier values.** The history of rows that were redone. Read it to see what the fix was.
   Never quote an earlier value as the current one.
6. **Notes.** The person's context. A note may explain a row (for example a late delivery); it is
   not a verdict and it does not turn an inconclusive row into a result.

## What to change for each verdict

- **holds**: write the assumption into the spec as observed, for the sandbox, on the date, with
  the rows as evidence. Remove the "assumed" or "to be confirmed" mark. Note the limits: a sandbox
  can differ from production, and a row proves only the inputs it used.
- **does not hold**: change the spec or plan to the test's fallback, and update any plan task
  that depended on the assumption. Name the test, the row and the answer in the change, so the
  reason is traceable. If the fallback has side effects the spec did not consider (cost, extra
  calls, ordering), say so and ask the owner.
- **inconclusive**: not a finding. The assumption stays open in the spec. See below.
- **waiting, incomplete, not run**: not final. Nothing changes in the spec; the person gets the
  commands.

## Wait limits

A row recorded at a limit reads "not delivered 30 minutes after the test event was sent": the
service was observed not to do it in that time. It is a result about the sandbox, not about the
test, and it does not say the thing never happens. Write it into the spec as a fact to design for
(a poll, a retry, a timeout, a manual check), with the number of minutes, and mark the fallback of
that test as applying. If the person's note says it arrived later, the later arrival is an
observation too: write both.

A row marked `checked ... after start` was saved after the limit. A "yes" there means "it
arrived at some time", not "within the limit". Its detail may carry the time the person read
from their log: `event at Dec 11 14:55 UTC, inside the limit` (the limit held, and the verdict
may hold), `after the limit` (it arrived late: an observation like a limit row) or `before the
start` (the time cannot be right). With no event time, treat the timing as unknown: the engine
never lets such a row make a test hold, and you ask for the time from the person's own log.

## Inconclusive rows

Never upgrade an inconclusive row to a yes or a no, and never write a verdict into the spec from
one. Find the cause:

- `unexpected refusal: HTTP 400 invalid_input: <message>`: the service refused something the
  test did not expect, so the input, not the assumption, is the suspect. Read the code and the
  message, find the field or state in the service's current documentation, fix the request in the
  test, run practice again, and ask for `gt redo N ROW`. The message is for you to read; a test
  never matches on it.
- `unexpected refusal: HTTP 404 not_found`: the request names something that does not exist yet
  or the wrong path. Same steps.
- "the person could not tell" or `cannot tell`: the question or where to look was unclear. Rewrite
  it (or ask a different source) and ask for a redo.
- "no ... was made, so there was nothing to look for": an earlier row failed; fix that first.
- A page step's row: `the component did not load: ...` (its script or the component failed:
  check the script address and the service's page requirements, such as allowed origins),
  `the page was closed before the answers were sent` or `the page's N-minute limit passed ...`
  (the detail has the last answer on the page, which is not a result), `the page went to
  another address before the answers were sent` (the page's `left:` row says where; if leaving
  is the flow itself, test it with a terminal step), `no session for the page` (fix the session
  call first). Ask for `gt redo N ROW` once fixed. `the component reported: ...` in a detail is
  something the person saw, not a failure: read it with the answer.
- A step that says a previous row was not observed: follow the chain back to the first
  inconclusive row.

Fix the test, rerun practice, hand over the exact commands. If the cause is a refusal and you
cannot tell whether the request or the assumption is wrong, say so and keep the assumption open.

## Evidence in the spec

Quote the row, not a summary: "Guided test 2, row 2.2: 'not delivered 30 minutes after the test
event was sent' (limit reached 14:50 to 15:21 UTC, 2026-12-11)". Give the test number, the row id,
the answer text and the run date. Do not copy the results file into the spec.

## Asking the person

Ask only for what the file shows is missing, with the exact command and the reason in one line:

> Test 3, row 3.1 is stale because row 2.3 was redone. Please run `gt redo 3 3.1`, then `gt send`
> and paste the new path.

Do not ask the person to re-run tests that are finished and consistent, to explain a verdict, or
for anything that looks like a credential. If a credential appears in a pasted file or message,
do not repeat it; tell the person to rotate it at the service.
