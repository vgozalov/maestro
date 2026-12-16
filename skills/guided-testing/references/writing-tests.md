# Writing the tests

For the agent that writes them. The person's side is `running.md`; what you do with the answers
is `results.md`. A runnable suite is in `examples/`; copy its shape.

## What you write

In the project folder (the `guided-tests` folder, below `<folder>`):

- `<folder>/service.sh`: the service, its credential rules and how to read its replies. Start
  from `templates/service.sh`; every value has a comment.
- `<folder>/tests/NN-slug.sh`: one test per file, `NN` from 01 to 99, run as `gt N`. Start from
  `templates/test.sh`.

The runner files in `<folder>` are replaced every time `install-runner.sh` runs. Do not edit them.
If the runner lacks something, say so in your report; do not patch the copy.

## Check the requests first

Remember that practice mode does not prove a request is valid. Its replies are canned, and it
never reaches the service. A suite that passes in practice can still send a wrong path, a missing field or an old
API version, and the real run then answers with refusals that say nothing about the question.
Before you hand anything over:

1. Fetch the service's current documentation for every endpoint the test calls. Use the
   version the project uses.
2. For each request, compare: method, path, every body field (names, types, required or not),
   required headers, the API version or date header, the authentication scheme, and how the
   service marks a sandbox or test mode.
3. For each reply, compare the fields your `GT_SUMMARY_JQ`, `GT_ERROR_JQ`, `GT_MESSAGE_JQ` and
   `gt_json` expressions read. Copy the documentation's example responses into `practice_reply`.
4. Put the page and the date in `TEST_DOCS`: `https://docs.service.example/api/payments (checked
   2026-12-16)`. `check` fails when it is empty; it cannot tell whether it is true.
5. If you cannot fetch the documentation, stop and ask for the page. Never write a request, an
   error code or a status from memory.

## The test file

```bash
TEST_TITLE="Is a declined test payment method refused with a refusal code?"
TEST_ASSUMPTION="A payment made with the decline test method is refused with HTTP 402 and error code payment_refused."
TEST_SPEC_REF="payments spec, section Payment refusals"
TEST_FALLBACK="Treat any payment whose status is failed as refused, whatever the HTTP status."
TEST_DOCS="https://docs.payments.example/api/payments (checked 2026-12-16)"
TEST_MINUTES=5
TEST_ROWS=(
  "1.1|payment_ok|Payment with the success test method: status and id|"
  "1.2|payment_declined|Payment with the decline test method: HTTP status and error code|"
  "1.3|dashboard|Is the declined attempt listed in the dashboard?|1.2"
)
step_payment_ok() { ...; }   step_payment_declined() { ...; }   step_dashboard() { ...; }
test_verdict() { gt_verdict holds "..."; }
practice_reply() { case $1 in create-payment) gt_reply 201 '{"id":"pay_ex_1","status":"settled"}' ;; esac; }
```

- `TEST_TITLE`: the question as the person reads it. `TEST_MINUTES`: how long the person needs
  ("About 5 minutes").
- `TEST_ASSUMPTION`, `TEST_SPEC_REF`, `TEST_FALLBACK`: the three things every test must name. The
  assumption is what the spec relies on, stated so a result can contradict it. The spec reference
  says where (document and section) so the reader of `results.md` can find it. The fallback is what
  the spec does instead if the assumption fails; the results file prints it as TRIGGERED when the
  test does not hold. Write it as a change you would really make.
- `TEST_DOCS`: see the checklist above.
- Rows: `ID|STEP|QUESTION|DEPS`. `ID` is `N.M`, with `N` the file's number without padding. `STEP`
  names the function `step_<STEP>`. `DEPS` is a space-separated list of row ids (any test) whose
  values this row uses, or empty. Steps run in order of first appearance.
- `check` rejects: an empty title, assumption, spec reference, fallback or documentation; a
  malformed or duplicate id; an id whose `N` differs from the file's number; a missing step
  function; a dependency that names no row; a missing `test_verdict`; a step that calls `gt_wait`
  without `gt_limit`; `set -x`, `set -o xtrace` or `set -v` in a test file or `service.sh`
  (a trace prints what the runner handles, the credential included). It warns, without failing,
  about a step that sends a POST without `--idem`.
- `check` does not run the steps, so only a practice walk catches wait errors: a `gt_limit` after
  the question, a wrong `EVERY` or `LIMIT`, an empty `AT_LIMIT`. Walk every wait path in practice.

## Rows, steps and dependencies

A row is one answer the spec needs. A step is the function that records it.

- One step per call or per question. A step that records a row is saved only when the step
  function returns; if it stops half way (the service does not answer, the person closes the
  terminal), nothing from that step is kept and `gt N` runs it again. Steps already finished are
  not repeated ("Already done: step ...").
- Put a wait in its own step. A step that waits ends the run, so anything after it runs on the
  next `gt N`.
- Values travel between steps and tests only through saved rows: `gt_answer ROW`, `gt_outcome
  ROW`, `gt_detail ROW`. Shell variables do not survive; each `gt N` is a new process. Parse what
  you need out of the saved answer (the example's `id_in_answer` does).
- You may read only the test's own rows and rows named in DEPS; anything else is an author error.
  A row that is not run reads as `not run` with an empty answer, so a step must handle it (record
  `inconclusive` with the reason; see `step_dashboard` in the example).
- DEPS drive staleness. When a row you depend on is redone, your row is marked stale and
  `results.md` says to redo it. List every row whose value you use, and no others.

## Calls

```bash
gt_call [--form] [--expect-refusal STATUS[:CODE]] [--idem NAME] LABEL METHOD PATH [BODY]
```

`PATH` starts with `/` and is appended to `GT_BASE_URL`, which must be `https://` with no user
part (`check` refuses anything else, and so does every call). `LABEL` names the call in the log,
and is the name `practice_reply` and `GT_PRACTICE_FAIL` use. `--form` sends form fields instead
of the `GT_CONTENT_TYPE`. After a call: `GT_HTTP`, `GT_RESULT` (`accepted` for a 2xx with a JSON
or empty body, `unreadable` for a 2xx whose body is not JSON, else `refused`),
`GT_REPLY` (the redacted body file), `GT_ERROR` (from `GT_ERROR_JQ`), `GT_ERROR_MESSAGE` (from
`GT_MESSAGE_JQ`), `GT_EXPECTED`, and `gt_json EXPR` (jq on the reply, empty for null) and
`gt_summary` (`HTTP 201 | pay_ex_1 settled`).

A call that gets no answer (curl fails or times out, even after a status arrived; HTTP 000, a
5xx, 429) stops the run: nothing from the running step is recorded and the person is told to run
the same test again. HTTP 401 stops it with a message about the credential. A 3xx stops it too:
redirects are never followed, and the person is told to tell you, because the path or
`GT_BASE_URL` is wrong. Every other 4xx is a refusal your step must interpret.

### Refusals: status and code only

`--expect-refusal 402:payment_refused` says which refusal the test expects. The engine compares
the HTTP status and the error code, status and code only; with `402` alone it compares just the
status. Messages are written for people and change without notice, so
never match on message text, and never copy a guessed message into a test.

`gt_record_reply ROW` then records by itself:

| What came back | Recorded |
| --- | --- |
| 2xx | `observed`, answer `gt_summary` (or the answer you pass) |
| 2xx whose body is not JSON | `inconclusive`, `unreadable reply: HTTP 200` |
| refusal that matches `--expect-refusal` | `observed`, `refused: HTTP 402 payment_refused` |
| any other refusal, even with no `--expect-refusal` | `inconclusive`, `unexpected refusal: HTTP 404 not_found: <message>`, detail "the input was not accepted, so this does not answer the question" |

A refusal you did not expect usually means the request is wrong (a field, a path, a state the
test did not set up). It tells you nothing about the assumption, so it must never read as a "no".
The message stays in the answer so you can read it; no code branches on it. When you record a
row yourself with `gt_record`, apply the same rule: a refused or invalid input is `inconclusive`.

### Idempotency keys

`--idem NAME` sends a key in the header named by `GT_IDEMPOTENCY_HEADER`: `<run tag>-t<N>-<NAME>-<attempt>`.
Use it on every call that creates something. Running the same test again after a stop reuses
the key, so the service replays the first answer instead of creating a second thing. A call
without `--idem` is sent again as new after a stop, and may create a second thing. A redo of
any row of the step gets a new key, so it really sends again, and so does a new value of a row
the step's DEPS name (the request body has changed, so the old key must not be reused). Leave `GT_IDEMPOTENCY_HEADER` empty only for a service with none;
`--idem` then is an author error.

## Questions to the person

- `gt_look TEXT` prints `Look at: TEXT`. Always say where to look, in the person's words, before
  you ask: the dashboard page, the list, the log, and what the item looks like.
- `gt_ask_yes_no Q` (sets `GT_ANSWER` to `yes` or `no`), `gt_ask_choice Q OPT...`, `gt_ask_text Q`
  (refuses and asks again when the text looks like a secret), `gt_ask_enter [TEXT]`,
  `gt_ask_time ROW Q` (see Waits).
- Offer a way out in every choice: `"cannot tell"`, `"not checked"`. Record that as `inconclusive`.
  A forced yes or no turns a guess into evidence.
- `gt_todo ITEM...` prints "Do this by hand:" and a numbered list, for steps only the person can do.
- Output: `gt_say`, `gt_ok`, `gt_bad`, `gt_warn`. Say what the step is about to do before it
  does it ("Sending a 10.00 test payment with the decline test method.").

## Waits and time limits

```bash
gt_limit [--since ROW] LIMIT          # first, before the step asks anything
gt_wait ROW EVERY WHAT AT_LIMIT       # on the "not yet" answer
gt_past_limit                         # true once the limit has passed
gt_ask_time ROW Q                     # the time the thing happened, for ROW, from a log or a page
```

`LIMIT` and `EVERY` are whole minutes; `LIMIT` is at most 20160 (14 days). `WHAT` is what is
awaited; `AT_LIMIT` is the answer to record when the limit passes.

- A step that asks whether something happened in time starts with `gt_limit`, before its first
  question; `gt_limit` after a question is an author error, and so is `gt_wait` without
  `gt_limit` in the step. A wait that can wait forever is how a test never finishes.
- The limit is counted from when the awaited thing started: the saved time of the `--since` row
  (the call that sent the event), else the step's first wait since its rows were last discarded,
  else the moment `gt_limit` runs. Running the test again never moves it, so "within 30 minutes"
  is measured from the event, not from when the person next looked. When another step starts the
  awaited thing, always name it with `--since`.
- Lateness is decided when a row is saved, not when the step starts. Every row a limited step
  saves after the limit gets `checked 47 h 3 min after start, limit 30 min` in its detail, whether
  the step ran days later (the run stopped after the `--since` row) or the prompt sat open past
  the limit. `results.md` lists it under Needs attention.
- A late "yes" does not show that the thing happened within the limit, so when `gt_past_limit` is
  true ask for the time with `gt_ask_time ROW Q` and record that (`examples/tests/02-webhook-delivery.sh`).
  The person types `YYYY-MM-DD HH:MM` in their own zone, or ending in `UTC`, or `cannot tell`.
  `GT_ANSWER` becomes `2026-12-11 14:55 UTC`, and the save of `ROW` (`gt_record`,
  `gt_record_reply` or any other) saves the event time with the row: `event at Dec 11 14:55 UTC,
  inside the limit` (or `after the limit`, or `before the start`). The time belongs to `ROW`
  alone. It is an author error, and nothing is saved, when `ROW` is not a row of the step, when
  another row is saved before `ROW`, or when the step ends without saving `ROW`. `gt_wait`
  clears a pending time.
- A late `does-not-hold` is honest only for a thing that appears once and stays: a delivery, a
  created record. For a state that can change back, such as "still pending", being absent at the
  late check does not show it was absent inside the limit, so record that check as `inconclusive`.
- `gt_timing ROW` reads how a row was saved against its limit: `in-time`, `late` (saved after
  the limit, no event time), `event-in-time`, `event-late` or `event-early`; empty when the step
  had no limit. A verdict of `holds` that rests on a `late`, `event-late` or `event-early` row
  becomes `inconclusive` (see Verdicts). An `event-late` row is a real observation: the example
  turns it into `does-not-hold`.
- Before the limit `gt_wait` saves the row as `waiting`, with the time of the next check, and the
  run ends after that step. At the limit it saves the row `observed` with `AT_LIMIT` as the
  answer and the detail `limit reached: waited 0 h 31 min since 14:50 UTC`. It is not a failure
  and not a "no": it records what was seen when the time ran out. The test then carries on with
  its other rows.
- Write `AT_LIMIT` as the observation, with the number: "not delivered 30 minutes after the test
  event was sent". It can hold the last value seen, so build the string from the step's latest
  call: `"still processing 48 hours after the debit was sent (last status: $(gt_json .status))"`.
- A `--since` limit keeps its start through `gt redo` of the waiting row (or of a row it depends
  on), through any number of redos and through a stop after one, as long as the `--since` row
  itself is unchanged: a late answer after a redo is still marked late. Redoing the `--since` row
  (a new call, a new event) gives a fresh start. Without `--since` the limit starts at the step's
  own first check, so a redo of its rows starts it again.

## Verdicts

```bash
test_verdict() { gt_verdict holds|does-not-hold|inconclusive TEXT [EVIDENCE_ROW...]; }
```

- `holds` and `does-not-hold` only when the rows say it. If a row the verdict rests on is
  `inconclusive`, the engine turns either into `inconclusive` and adds "(row X.Y is inconclusive,
  so this is not a no)" or "... not a yes". A `holds` that rests on a row saved after its limit
  without an event time inside it (`gt_timing` `late`, `event-late`, `event-early`) becomes
  `inconclusive` too: "(row X.Y was not shown to be within its limit, so this is not a yes)".
  Name only the rows the verdict rests on as evidence; they default to all of the test's rows.
- Write the text as an observation: "the decline method gave HTTP 402 payment_refused", not "the
  API works". A person reads it later with no memory of the run.
- A test that gives no verdict is `inconclusive`. A test with rows still waiting or not run shows
  `waiting` or `incomplete` and `test_verdict` is not asked.
- `does-not-hold` prints the fallback as TRIGGERED, so make the fallback concrete.

## Practice replies

`practice_reply` returns canned replies per call label: `gt_reply CODE BODY`. Copy the
documentation's example responses, including its error bodies. A label with no reply gets `200 {}`
and a warning. `GT_PRACTICE_FAIL` in `running.md` makes a practice call refuse or not answer, so
walk each refusal path and the wait path once. Practice waits run on seconds, not minutes.

## Walk-through: `examples/tests/01-payment-decline.sh`

- Rows 1.1 and 1.2 are two calls, so two steps. 1.1 sends a payment with the success test method
  and records `gt_record_reply 1.1`: `HTTP 201 | pay_ex_1 settled`. 1.2 sends the decline method
  with `--expect-refusal 402:payment_refused`, so a 402 with that code records `refused: HTTP 402
  payment_refused`, and a 400 or 404 records `unexpected refusal ...` as inconclusive.
- Both calls carry `--idem`, because they create payments.
- Row 1.3 asks the person what the dashboard shows. It depends on 1.2. If 1.2 was not observed, it
  records `inconclusive` ("no declined attempt was made") without asking. Otherwise it says where
  to look, offers `listed`, `not listed` and `cannot tell`, and records `cannot tell` as
  inconclusive.
- `test_verdict` returns `holds` only when 1.2 refused as expected and 1.3 says listed. A decline
  that was accepted with HTTP 2xx and a `failed` status is `does-not-hold` naming row 1.2, which
  triggers the fallback. Anything else is `inconclusive`, with what was seen.
- The fallback is a change to the spec: read the payment's status and ignore the HTTP code.
- `examples/tests/02-webhook-delivery.sh` shows the wait: `gt_limit --since 2.1 30` at the top
  of the step counts the 30 minutes from the saved time of row 2.1, before the question;
  `gt_wait 2.2 5 ...` checks every 5 minutes; past the limit it asks for the delivery time with
  `gt_ask_time 2.2 Q`, and its verdict reads `gt_timing 2.2`.
