# Running the tests

This part is for you, the person at the keyboard. You do not need to be a developer. You will
paste a few lines into a terminal, answer some questions, and send one file back.

In the commands below the folder is called `guided-tests`. If the agent told you a different
folder name, use that name instead.

## What this is

Small scripts that talk to the service's test area (its "sandbox"), show you what to look at,
and ask you what only you can see: a dashboard, an inbox, a log. Every answer is saved, and at
the end you send one results file back. Nothing here touches real money, real customers or live
data, and you never type your credential anywhere except the one hidden prompt below.

You need:

- Your own terminal: the Terminal app on a Mac, or any terminal on Linux. Not the terminal inside
  a chat or an editor panel: the credential prompt needs a terminal that is really yours.
- The project folder on your computer, and the sandbox credential. The prompt tells you its name
  and where to find it. It must be the sandbox or test-mode one.
- `bash`, `curl` and `jq`, which a Mac or Linux machine normally has. If a command says
  `jq: command not found`, ask the agent or your administrator to install `jq`.
- For a test that opens a page in your browser: `python3` (a Mac asks to install it the first
  time; say yes) and a browser such as Safari, Chrome or Firefox.
- Time: each test says "About N minutes". Some tests wait, and you can leave them and come back.

## 1. Open the project folder

```
cd /path/to/your/project
```

Replace the path with where the project is on your computer.

## 2. Try it first, without the service (practice)

```
source guided-tests/start.sh practice
```

You will see a list of the tests, each "not run", and a line saying what to type next. Practice
sends nothing and asks for no credential: the replies are canned. Run a test to see what it
feels like:

```
gt 1
```

Practice proves only that the scripts run. It cannot show that the service accepts the requests,
and its results say nothing about the service. When you are done, go to step 3. Practice answers
are kept apart from the real ones.

## 3. The real run: start and give the credential

```
source guided-tests/start.sh
```

It tells you what to paste and where to find it, then waits:

```
  The credential is the sandbox secret key (it starts with xp_test_).
  Where to find it: Dashboard, Developers, API keys, with Test mode on

  Paste it, then press Enter (nothing will show):
```

Paste it and press Enter. Nothing appears on the screen while you type or paste; that is on
purpose. If it is accepted you see:

```
  ✓ Run tag: r20261216150400-4821
  Next: gt 1
```

If it is refused you see one of these, and nothing was kept. Run the same `source` line again:

- "That looks like a live or production credential." You pasted the wrong key. Use the sandbox or
  test-mode one.
- "That is not a sandbox or test-mode credential." Same: it must be the one named in the prompt.
- "start.sh: the credential prompt needs your own terminal." You are not in your own terminal.
  Open the Terminal app, and start again from step 1.

Never paste the credential into a chat, a ticket or a file. If you do by mistake, rotate it at the
service (make a new one and delete the old one) and tell the agent that you did.

## 4. Run each test

```
gt status
gt 1
```

`gt status` lists every test: not run, waiting, partly done, or done with its verdict. Its last
line, `Next:`, is the command to type. `gt 1` runs test 1, then `gt 2`, and so on.

A test says what it is about to do ("Sending a 10.00 test payment..."), sends it, and may print:

```
  Look at: the Payments list in the dashboard, newest first
  Is that attempt in the list? (listed, not listed, cannot tell)
  >
```

Go and look, then type one of the choices exactly as shown and press Enter. If you are not sure,
pick the "cannot tell" kind of choice. A guess is worse than a gap: "cannot tell" is saved as
inconclusive and the agent will ask again. A test ends with a verdict line and a `Next:` line.

Times in the terminal are in your own time zone. The results file uses UTC.

### When a test opens a page

Some tests check something that shows only inside the service's own form or widget. They open a
small page in your browser that holds it. First, some ask for the service's publishable key, a
key that is meant to be public, at the same kind of hidden prompt as step 3. A live key, or the
secret credential pasted here by mistake, is refused. Then the terminal shows:

```
  ✓ A page has opened in your browser. Do what it says there, one step at a time, then press Send answers.
  If no page opened, copy this address into Safari, Chrome or Firefox: http://127.0.0.1:52341/9f3c.../
  The page stops at Dec 16 10:58 CST. Ctrl-C here stops it, and nothing from this step is saved.
  The address opens the page once. If it says it is already open in another tab or browser and you did not open it there, press Ctrl-C: someone else may have opened it first.
```

The page shows one thing at a time in a box: first "Do this" (what to do in the form or widget
below the box), then each question, then "Check your answers, then send them". Choose what you
actually saw; if you are not sure, choose "cannot tell". Back goes to the previous box. Tab,
the arrow keys and Enter work everywhere, and the page fits a phone-sized window. After "Send
answers" the page says "Saved"; go back to the terminal, where the test carries on.

- If the form or widget does not load, the page says so and what to do: check that the computer
  is online, turn off any ad or content blocker for the page, reload it. If it still does not
  load, answer with what you see and send: those answers are saved as inconclusive, not as a no.
- If you close the page by mistake, open the address again in the same browser within 30
  seconds and carry on. Otherwise, and when the page's time runs out, the test saves what you
  had answered as inconclusive. The agent may ask you for `gt redo N ROW`.
- If the page itself goes to another address while you use the form, the step ends there: press
  Back within 30 seconds to carry on, or the test saves that the page left, and where to.
- If the page says it is already open in another tab or browser, use the tab where it first
  opened. If you did not open it anywhere else, press Ctrl-C in the terminal.
- If an older tab says the page was opened again in another tab, use the newest tab.
- If the page says an answer looks like a key or a secret, type it again without it.
- In practice the page says PRACTICE at the top and shows a stand-in instead of the service's
  form. It loads nothing from outside your computer.

The page runs only on your computer (the address starts with `http://127.0.0.1`) and only while
the test waits for it. Your secret credential never reaches the page. The address works once:
the browser that opens it first keeps the page, and anyone who opens it after that sees only
"already open". Another account on this computer that reads the address before your browser
opens it could get there first, so run page steps when no one else is using the computer.

## 5. When a test waits

Some answers take time, such as an event the service should send within 30 minutes. The test
asks you, and if the answer is "not yet" it prints:

```
  Waiting: the payment.settled delivery until Dec 16 10:58 CST (limit Dec 16 11:23 CST). Run gt 2 again after that.
  Next: gt 2 after Dec 16 10:58 CST (or gt send now, and again later)
```

The first time is when to look again. The limit is the latest it will wait. The
limit counts from when the thing started, not from when you look, so running the test again does
not extend it. You can close the terminal and come back.

- Come back at the time: if you closed the terminal, do step 3 again (paste the credential again),
  then type the `gt` command it named: `gt 2`. If the answer is still "not yet", it waits again.
- Come back after the limit: `gt 2` records what was seen at the limit (for example "not delivered
  30 minutes after the test event was sent") and finishes the test. That is a result, not an error.
  If the thing did arrive after all, answer yes: the test then asks for the date and time the log
  shows, typed as `2026-12-16 10:55` in your own time zone, or ending in `UTC` if the log shows
  UTC. Type `cannot tell` if the log shows no time. A "yes" given after the limit, without a time
  inside it, never counts as "within the limit".
  You can also add a note (step 9).
- Cannot wait: `gt 2 --now` runs the waiting step before it is due. The limit does not move.
- Want to send what you have: see step 8. Open rows are marked PARTIAL.

## 6. When something goes wrong

| You see | It means | You do |
| --- | --- | --- |
| `The service did not answer (HTTP 500, ...)` or `(no HTTP answer ...)` or `HTTP 429`, or `The call ... did not finish (curl exit 28, timed out)` | The service is down, slow or busy, or the connection broke. Nothing from the running step was saved. | Wait a minute, then type the same `gt N` again. A request the test sends with an idempotency key (the message then says so) is sent again under the same key, so the service does not create it twice. A request without one is sent again as new and may create a second item; tell the agent if that matters. |
| `The service redirected ... (HTTP 302)` | The test asks for an address the service moves elsewhere. Running it again cannot help. | Tell the agent, with the line. |
| `The service refused the credential (HTTP 401)` | The credential is wrong, expired or for another account. | Do step 3 again with the right one, then the same `gt N`. |
| `No credential in this terminal. Run: source ...` | This terminal has no credential, for example a new tab. | Do step 3, then the same `gt N`. |
| `gt: command not found` | This terminal has not run start.sh. | Do step 3. |
| `No answer: the input ended.` or you pressed Ctrl-C | The test was interrupted. Steps finished before it are kept; the step that was running was not saved. | Type the same `gt N` again. |
| `Fix these first` and a list | The agent's test file has a problem. | Tell the agent, with the lines. Not your mistake. |
| `This step opens a page, and that needs python3` | `python3` is not installed. | Install it (on a Mac, run `python3` once and accept the install), then the same `gt N`. |
| `The page did not start` | The local page could not start. Nothing from the step was saved. | Type the same `gt N` again; if it says the same, tell the agent, with the line. |
| `inconclusive` rows, or `unexpected refusal: HTTP 400 ...` in the results | The service refused something the test did not expect. Usually the request is wrong. It does not mean the service "said no". | Nothing now. Send the results; the agent fixes the request and may ask for `gt redo N ROW`. |
| `Limit reached for 2.2: ...` | The wait ran out. This is the recorded answer. | Nothing. |

Nothing in this list needs you to edit a file. A refusal by the test itself is not your fault and
does not break anything.

## 7. Answering again: redo

If you gave a wrong answer, or the agent asks for a rerun:

```
gt redo 2 2.3
```

It lists what it will discard, which rows in other tests used them (those show as `stale` and
need their own `gt redo`), then asks `[y/n]`. On `y` it discards and runs that test again. The
earlier answers stay in the history, so nothing is lost, and the results file shows both. `gt redo
2` redoes the whole of test 2. Answer `n` to change nothing. Redoing a row that waited keeps its
limit when the thing it waits for is not sent again, so an answer after the limit is still marked
as late.

## 8. Send the results

```
gt send
```

It builds `results.md`, checks it for credentials and secrets, and prints its path:

```
  ✓ Checked: no credential or secret in the file.
  ✓ Results file: /Users/you/.guided-testing/example-pay/results.md
  Paste this path to the agent.
```

Paste that path to the agent. You may send before everything is done; the file then says PARTIAL
at the top and lists what is still open, and the agent acts only on finished tests. Run `gt send`
again after you record more: `gt status` tells you when the file is older than your newest answer.
If `gt send` says it found something that looks like a secret, it removes the file: run `gt
scrub`, then `gt send` again.

## 9. Add a note

```
gt note The receiver log shows the delivery at 15:21, after I looked.
```

Notes go into the results file. They are refused if they look like a credential.

## 10. Finish

```
gt forget
```

This removes the credential from the terminal. Closing the terminal does the same. Your answers
stay saved; start again from step 3 to continue another day.

## What is kept, and the honest limit on the credential

- Answers: `~/.guided-testing/<suite>/` (`<suite>-practice` for practice), made only for you:
  `rows.tsv` (every answer, with a time), `calls.log` (each request and reply, redacted), `notes.tsv`,
  `results.md`. Test data is invented. Nothing is sent anywhere except to the service's sandbox.
- The credential lives only in this terminal's memory, in a variable that is not exported. It is
  passed to the script on a private channel, and to `curl` through its standard input. It is never
  in a command line, an environment variable, a file, the shell history or any log. Before saving
  or printing anything, the script replaces the exact credential with `REDACTED`, and anything
  shaped like the service's keys.
- A page step's answers travel from the page to its local server in memory, then through a
  private file in the state folder that is deleted at once. The page gets only the publishable
  key and the short-lived session value it needs, never the credential, and the session value
  is never saved.
- One limit: each raw reply from the service sits briefly in a private file (readable only by you)
  inside the state folder, until it has been checked and redacted, then it is deleted. If the
  computer loses power or the terminal is killed at that moment, the file stays until the next
  `gt` command clears it. A service that puts your credential into a reply in some other form
  than it was typed is caught only if its shape is known. `gt scrub` re-checks every saved file.
- To remove everything, delete the folder `~/.guided-testing/<suite>`. Your project is untouched.

## For the agent, and for the curious

Shells: `start.sh` is sourced in zsh 5+ or bash 3.2+ (the Mac's built-in bash is fine). The engine
runs as a child process in bash 3.2 or newer; `GT_BASH` picks a different bash for it. The
credential prompt needs a real terminal on standard input.

Commands (`gt` calls `bash <folder>/engine.sh`):

```
gt status        what is done, waiting or stale, and the next command
gt N [--now]     run test N; --now runs a waiting step before it is due
gt redo N [ROW]  discard a row (and what depends on it), ask y/n, run test N again
gt note TEXT     add a note
gt send          write results.md, refuse it if it holds a secret, print the path
gt scrub         replace anything secret-shaped in every saved file
gt check         validate service.sh and the test files (no credential needed)
gt forget        remove the credential from this terminal
```

`gt status`, `check`, `note`, `send`, `scrub` and `help` need no credential. `gt N` and `gt redo`
always do, even to resume a wait, because they may call the service.

Practice mode is `source <folder>/start.sh practice` for the person, or `--practice` on the engine
(`bash <folder>/engine.sh --practice N`). It never reads the credential, never runs `curl`, and
prints "PRACTICE MODE: nothing is sent" on every command. Waits run on seconds: a 30-minute limit
passes in 30 seconds, so the wait and limit paths can be walked. To make a practice call fail,
set `GT_PRACTICE_FAIL='LABEL=OUTCOME;LABEL=OUTCOME'` where `LABEL` is the first argument of the
`gt_call` and `OUTCOME` is one of:

- `none`: no answer at all (the step stops, as it would in real mode)
- `500`, `429`, `401`: that HTTP status with an empty body
- `CODE:ERROR` or `CODE:ERROR:MESSAGE`: a refusal, for example
  `GT_PRACTICE_FAIL='payment-declined=404:not_found:no such payment' gt 1`

Environment the engine reads, none of it secret: `GT_STATE_HOME` (default `$HOME/.guided-testing`),
`GT_NOW` (epoch seconds, for tests), `GT_PRACTICE_FAIL`, `GT_BASH`, `CI` (set: no browser opens),
and for page steps `GT_PAGE_SECONDS` (the page's limit in seconds instead of its minutes) and
`GT_PAGE_GRACE` (seconds a closed page may be reopened, default 30).

### For the agent: a practice run

You never run a test in real mode. Give practice its own state folder so the person's practice
answers are not touched, feed the answers on standard input (a question echoes what it read when
input is not a terminal), and remove the folder afterwards:

```
state=$(mktemp -d)
GT_STATE_HOME=$state bash <folder>/engine.sh --practice check
printf 'listed\n' | GT_STATE_HOME=$state bash <folder>/engine.sh --practice 1
GT_STATE_HOME=$state bash <folder>/engine.sh --practice send
fresh=$(mktemp -d)
GT_PRACTICE_FAIL='payment-declined=404:not_found:no such payment' GT_STATE_HOME=$fresh \
  bash <folder>/engine.sh --practice 1 </dev/null
rm -r "$state" "$fresh"
```

Walk every test, every refusal path (`GT_PRACTICE_FAIL`), and the wait path (answer "not yet",
sleep past the limit, run again), and read the practice `results.md`.

A page step opens no browser without a terminal. The engine prints the page's address and waits;
drive the page over HTTP from a second command, as the page itself would:

```
url=http://127.0.0.1:PORT/RANDOM/          # from the engine's output
jar=$(mktemp)                              # the page's cookie, as a browser keeps it
token=$(curl -s -c "$jar" -b "$jar" "$url" | sed -n 's/.*"token": "\([0-9a-f]*\)".*/\1/p')
curl -s -b "$jar" -H "Origin: ${url%/*/}" -H 'Content-Type: application/json' \
  -d '{"token":"'"$token"'","answers":{"3.2":"yes","3.3":"cannot tell"}}' "${url}answers"
rm "$jar"
```

Use the same jar for every request and the token of the last load: the address alone opens the
page only once, and a reload gives a new token. Walk the other page paths too:
`GT_PAGE_SECONDS=5` for a page whose time runs out, and events posted to `${url}event` with the
same token: `{"token":...,"kind":"failed","reason":"..."}` for a component that did not load,
`"kind":"reported","what":"..."` for an error it reported while working, and
`"kind":"left","to":"https://checkout.payments.example/verify"` then `"kind":"closed"`, with
`GT_PAGE_GRACE=1`, for a page that went to another address. A person checks the page itself in a browser in practice mode before the real run. Steps already done are not
repeated, so use a fresh state folder, or `redo`, for each walk.

### Updating the runner

After the plugin is updated, run `bash <skill folder>/scripts/install-runner.sh <folder>` again.
It replaces the runner files and keeps `service.sh` and `tests/`. A terminal that already has the
credential picks up the new runner with `source <folder>/start.sh --no-prompt`, which defines `gt`
again and asks for nothing.
