# Writing the tests

For the agent that writes them. The person's side is `running.md`; what you do with the answers
is `results.md`. A runnable suite is in `examples/`; copy its shape.

## What you write

In the project folder (the `guided-tests` folder, below `<folder>`):

- `<folder>/service.sh`: the service, its credential rules and how to read its replies. Start
  from `templates/service.sh`; every value has a comment.
- `<folder>/tests/NN-slug.sh`: one test per file, `NN` from 01 to 99, run as `gt N`. Start from
  `templates/test.sh`.
- `<folder>/pages/NAME.html`: only for a page step, the service's embedded component. Start from
  `templates/page.html` (see "Page steps").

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
TEST_DOCS="https://docs.payments.example/api/payments (checked 2026-12-10)"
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
- For page steps `check` also rejects what "Page steps" lists.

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

## Page steps: embedded components

Some answers show only inside a service's own UI component that stays in the page: an embedded
onboarding form, a payment element, a widget. A terminal cannot show that. A page step opens a
small local page in the person's browser that holds the component, says what to do in it, asks
what they saw, and saves the answers as the step's rows, the same as terminal answers.

A flow that sends the whole page to the service's own address (a hosted checkout, a sign-in
redirect) is not a page step. Test it with a terminal step: create the session with a return
address the person can recognize, print the hosted address for them to open (`gt_todo`), and
ask what they saw and where they landed ("Questions to the person"). A page step ends when its
page leaves (below).

```bash
TEST_ROWS=(
  "3.1|card_form|Card form session for a 10.00 payment: HTTP status and id|"
  "3.2|card_form|Did the card form show inside the page?|3.1"
  "3.3|card_form|What did the form say after Pay with the decline test card?|3.1"
  "3.4|card_form|Did the page itself go to another address?|3.1"
)
PAGE_card_form=(
  "page: card-form.html"
  "minutes: 15"
  "key: publishable"
  "do: In the card form below, type the Example Pay decline test card 9999 0000 0000 0402, then press Pay 10.00."
  "ask: 3.2|Did the card form show inside this page?|yes|no"
  "ask: 3.3|What did the form say after you pressed Pay?"
  "ask: 3.4|Did this page itself go to another address (look at the address bar)?|yes|no"
  "left: 3.4"
)
step_card_form() {
  gt_call --idem form-session --session .client_secret form-session POST /api/v1/form-sessions '{"amount_cents":1000}'
  gt_record_reply 3.1
  gt_page
}
```

`PAGE_<step>` declares the page of `step_<step>`, one line each:

- `page: NAME.html`: the component's file in `<folder>/pages/`, lowercase letters, digits and
  dashes. Copy `templates/page.html`.
- `minutes: N`: how long the page stays open, 1 to 240. Required: a page with no time limit is
  how a test never finishes.
- `do: TEXT`: what the person does in the component, one action per line, shown one at a time.
- `ask: ROW|QUESTION|CHOICE|CHOICE...`: the question that fills `ROW`, one per row. With choices
  the page shows them as options and adds `cannot tell` itself, and the server takes no other
  answer; with none it shows a text box and a Cannot tell button. A question cannot contain `|`.
- `key: publishable`: optional. Before the page opens, the person pastes the service's
  publishable key at a hidden prompt (see Secrets below).
- `left: ROW`: optional, one of the page's `ask:` rows. It says whether the page itself went to
  another address (below).

Ask about what happens around the page in separate questions, never one for two of them: did a
separate window or tab open asking to sign in or enter a code; did a box open over this page;
did this page itself go to another address. A box over the page asked as "a popup" reads as a
new window, and gives a false "does not hold". The three are ready to copy in
`templates/page.html`.

`gt_page` takes no arguments and shows the running step's `PAGE_` array. It counts as the step's
question, so a `gt_limit` goes before it. The terminal says that a page has opened, prints its
address in case it did not, and waits until the page is sent, its minutes pass, or Ctrl-C.

How the rows are saved. Each goes through `gt_record`, so every rule above applies: lateness
under `gt_limit`, redo and dependent rows, stale copies, `PARTIAL`.

| What happened | Row |
| --- | --- |
| The person sent the answers | `observed`, the answer |
| The answer was `cannot tell`, or empty | `inconclusive`, `cannot tell` or `no answer` |
| The component reported an error while working (`gt.reported`) | as above, with `the component reported: ...` in the detail |
| The component did not load in the last page load (its script failed, or `gt.failed`) | `inconclusive`, `the component did not load: ...`, the answer given in the detail |
| The page was closed and not opened again within 30 seconds | `inconclusive`, `the page was closed before the answers were sent`, the last answer on the page in the detail |
| The page went to another address and did not come back within 30 seconds | the `left:` row `observed`, `yes, the page went to ADDRESS` (`another address` when the browser did not say); the other rows `inconclusive`, `the page went to another address before the answers were sent`. With no `left:` row, every row is `inconclusive`, `the page went to ADDRESS before ...` |
| The page's minutes passed | `inconclusive`, `the page's 15-minute limit passed before the answers were sent`, likewise |
| No session value, or no publishable key accepted | `inconclusive`, and no page opens |
| Ctrl-C, or the page did not start | nothing from the step is saved; `gt N` runs it again |

A page that closed, ran out of time or could not load its component never reads as a "no".

When the page itself goes to another address, the browser fires the page's exit, so the step
cannot ask anything more: it is saved as above, and the verdict can rest on the `left:` row
alone. The page knows where it went when the browser reports the navigation (browsers with the
Navigation API) or when the component calls `gt.left(address)` (for example from its own
redirect event). Otherwise a page that left reads as a page that was closed. Only the address's
origin and path are kept, never its query or fragment. If the person comes back within 30
seconds (the Back button, or a return address that is the page's own), the step carries on, and
they answer the `left:` question themselves.

### The component file

`templates/page.html` is a fragment: the runner's page around it shows the practice banner,
the `do:` lines and the questions, and sends the answers. The fragment registers two parts:

```html
<script>
gtPage.component({
  practice: function (gt) { /* a stand-in that looks like the component */ gt.loaded(); },
  real: function (gt) {
    gt.loadScript("https://js.service.example/v1/widget.js", function () {
      var widget = window.ServiceWidget.create({ publishableKey: gt.values.publishable, session: gt.values.session });
      widget.on("ready", gt.loaded);
      widget.on("error", function (e) { gt.reported("the widget reported " + e.code); });
      widget.mount(gt.mount);
    });
  }
});
</script>
```

- `gt.mount`: the element to mount in. `gt.values`: `publishable` and `session`.
- `gt.loadScript(url, fn)`: loads the service's script, then runs `fn`. A script that does not
  load, or an `fn` that throws, is a load failure: the page tells the person what to do next.
  Put the component's setup inside `fn`, not in a `.then` of your own, where an error would
  never reach the page.
- `gt.loaded()`: the component says it is ready.
- `gt.failed(why)`: only for a load failure, when the component could not load or mount. The
  rows become inconclusive. Each page load starts again, so a reload that works clears it.
- `gt.reported(what)`: an error the component reports while it works: a declined card, a wrong
  code, a field it refuses. That is something the person saw, not a load failure: it is kept in
  the rows' detail and the answers stand.
- `gt.left(address)`: the component is about to send the page to `address`.

Copy the script address, the call that mounts the component and its event names from the
service's current documentation.

### Check the service's page requirements first

An embedding page can fail for reasons that have nothing to do with the question. Before you
write a page step, find in the service's current documentation, and cite in `TEST_DOCS`:

- the script address and version, and how the component is created and mounted;
- which origins may embed it, and whether its test mode accepts a page served from
  `http://127.0.0.1` with no registration (if it does not, say so and do not write the page
  step: the run would show a refusal, not the behavior);
- what the embedding page must send or allow: headers, policies, popups, sign-in windows;
- whether the component ever sends the whole page elsewhere (then test that flow with a
  terminal step, above);
- how the session value is created, what it is called in the reply, and how long it lasts.

The page itself hides nothing: in a real run its server sends no `Content-Security-Policy`, no
`Cross-Origin-Opener-Policy` and no `X-Frame-Options`, so the service's scripts, frames, popups
and sign-in windows behave as they would in the product. A page that blocked a popup would give
a false "no popup". Its `Referrer-Policy` is `strict-origin-when-cross-origin`, the browsers'
default, so the random part of the page's address never leaves in a referrer.

### Secrets

- The credential never reaches the page. The page's server gets no credential in its arguments,
  its environment, its files or its settings. It reads its settings, including the two values
  below, on its standard input.
- `gt_call --session JQ ...` takes a short-lived session value (the client secret the service
  returns for its component) from a 2xx reply, at the jq path `JQ`. It is kept in memory only,
  and becomes `REDACTED` in the saved reply (also where the reply holds it as a JSON string),
  the call log, every row and the terminal. Make the session call in the page step itself: the
  value lasts only for this run of the step. When the call gives no value, the page's rows are
  saved `inconclusive` with what the call gave.
- `key: publishable` asks for the key meant to be public, at a hidden prompt, every time the page
  opens. It needs, in `service.sh`, `GT_PUBLIC_KEY_LABEL`, `GT_PUBLIC_KEY_TEST_PATTERNS` and
  `GT_PUBLIC_KEY_LIVE_PATTERNS` (`GT_PUBLIC_KEY_HELP` optional). A value that matches a live
  pattern, the credential or a secret pattern is refused, three times at most. Never use it for
  a secret key.
- What the page sends back is checked against `GT_SECRET_PATTERNS` and the exact session value:
  an answer that matches is refused on the page and asked again, and a draft, a reported error
  and an address are redacted. The server reads the patterns as `grep -E` does, POSIX classes
  such as `[[:alnum:]]` included; `check` fails on a pattern it cannot use, and the server
  refuses to start on one.

### The server, and who can open the page

The server is `runner/page-server.py`, standard library only. The runner needs `python3` only
for page steps; a suite without them runs without it. It listens on `127.0.0.1` at a free port
and a random address, serves only that page, and handles each connection on its own thread, so
an idle connection holds up neither the answers nor the time limit.

The address opens the page once. The first load gets a cookie (`HttpOnly`, `SameSite=Strict`,
for that address only), and every later load and every answer needs it. Any other browser, or a
tool given only the address, gets a page that says the test page is already open in another tab
or browser, with no token, no key and no session value. Each load gets its own token, and an
answer needs the cookie, the token of the last load and a `Host` and `Origin` that are the
page's own. A tab of the same browser opened later takes over; the older tab then says so when
it tries to send.

What remains: the address is on the terminal and, for a moment or for the browser's lifetime,
in the arguments of `open`, `xdg-open` or the browser, where another account on the same
computer can read it. Whoever loads it first gets the publishable key and the session value and
can send answers; the person's browser then shows "already open in another tab or browser", and
the terminal tells them to press Ctrl-C if they did not open it twice. Run page steps on a
computer no one else uses at the same time. A program running as the person can read the
browser's cookies anyway, and nothing here defends against that.

The server stops when the answers are saved, when its minutes pass, on Ctrl-C, or when the
engine goes away, and leaves no process and no file.

In practice mode the same page opens, marked PRACTICE, and the component file's `practice` part
runs instead of `real`. The server then sends a policy that lets the page load scripts, styles,
images and frames, and fetch, only from `127.0.0.1`, and post forms nowhere else. It does not
stop a script from navigating the page or opening a window, so a stand-in must do neither.
Without a terminal (an agent, a test, CI) no browser opens: drive the page over HTTP
(`running.md`, "For the agent").

`check` rejects: a step that calls `gt_page` with no `PAGE_` array, a `PAGE_` array no step
uses, a missing page file, an `ask:` row that is not a row of the step or is declared twice, a
`left:` row that is not one of the page's `ask:` rows, no `minutes:` or one outside 1 to 240, no
`do:` or `ask:` line, an unknown line, a choice of its own `cannot tell`, `key: publishable`
without its `service.sh` values, and a secret pattern the page server cannot use. It warns when
`python3` is missing.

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
- `examples/tests/03-card-form.sh` shows a page step: one call for the session (`--session`),
  then `gt_page` for the fictional card form in `examples/pages/card-form.html`. A separate
  window or tab, or the page going to another address (`left: 3.6`), is `does-not-hold`; a box
  over the page is recorded but does not decide it; a page that closed or a form that did not
  load is inconclusive.
