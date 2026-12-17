# shellcheck shell=bash
# shellcheck disable=SC2016,SC2034
# Page steps: the local page server's lifecycle, token, Host and Origin checks, the file
# allow-list, the time limit, Ctrl-C, the secret rules, practice, and gt check on page
# declarations. No browser and no network: every page is driven over plain HTTP on 127.0.0.1,
# and every curl the engine runs is a shim.

SKILL_DIR="$REPO_ROOT/skills/guided-testing"
EXAMPLES="$SKILL_DIR/examples"
# shellcheck source=/dev/null
source "$REPO_ROOT/tests/guided-testing-helpers.sh"

T=1797000000
CRED=xp_test_CRED0001SECRET
SESSION=xpcs_SESSION0001VALUE
PUBLIC=xp_pub_test_PUBLIC0001
TAB=$'\t'

# A practice suite: the example service and card form page, plus one page test.
setup_page() {
  export TMPDIR="$PWD/tmp"
  mkdir -p "$TMPDIR"
  gtt_install proj/gt >/dev/null
  cp "$EXAMPLES/service.sh" "$GTT_DIR/service.sh"
  mkdir -p "$GTT_DIR/pages"
  cp "$EXAMPLES/pages/card-form.html" "$GTT_DIR/pages/"
  fx_page_test "${1:-}"
  gtt_curl_shim forbid
  gtt_python_pids
}

# fx_page_test [STEP_PREFIX]: test 1, rows 1.1 and 1.2 filled by a page; STEP_PREFIX runs first.
fx_page_test() {
  cat > "$GTT_DIR/tests/01-page.sh" <<EOF
TEST_TITLE="Does the card form show a decline inside the page?"
TEST_ASSUMPTION="The card form shows a decline inside the page."
TEST_SPEC_REF="fixture spec, section 1"
TEST_FALLBACK="Use the hosted page."
TEST_DOCS="https://docs.payments.example/card-form (checked 2026-12-16)"
TEST_ROWS=("1.1|form|Did the form show?|" "1.2|form|What did it say?|")
PAGE_form=(
  "page: card-form.html"
  "minutes: 15"
  "do: Type the decline test card, then press Pay."
  "ask: 1.1|Did the form show inside this page?|yes|no"
  "ask: 1.2|What did the form say?"
)
step_form() { $1 gt_page; }
test_verdict() { gt_verdict holds "the form showed the decline" 1.1 1.2; }
EOF
}

state() { printf '%s' "$HOME/.guided-testing/example-pay-practice"; }
real_state() { printf '%s' "$HOME/.guided-testing/example-pay"; }
col() { gtt_rows | awk -F '\t' -v r="$1" -v c="$2" '$4 == r { v = $c } END { print v }'; }
saved() { find "$HOME" -type f -exec cat {} + 2>/dev/null; }
answers() { gtt_page_post answers "{\"answers\":$1}" "${2:-}"; }
row_lines() { gtt_rows | grep -vc '^#'; }

# No page server left, no page output left, nothing left in TMPDIR.
assert_clean() {
  local pid
  while read -r pid; do
    ! kill -0 "$pid" 2>/dev/null || fail "page server $pid is still running"
  done < python3.pids
  [ -z "$(find "$HOME" -name 'page.out')" ] || fail "page.out was left"
  [ -z "$(ls -A "$TMPDIR")" ] || fail "temporary files were left: $(ls -A "$TMPDIR")"
  assert_eq 000 "$(gtt_http GET "$GTT_URL")" "nothing listens at the page address"
}

test_page_answers_are_saved_as_rows() {
  local rc
  setup_page
  gtt_page_start GT_NOW=$T -- --practice 1 || fail "no page address: $(cat page-run.out)"
  case $GTT_URL in http://127.0.0.1:[0-9]*/[0-9a-f]*/) ;; *) fail "not a loopback address: $GTT_URL" ;; esac
  assert_eq 200 "$(answers '{"1.1":"yes","1.2":"Declined: this card was declined."}')" "answers accepted"
  gtt_page_wait && rc=0 || rc=$?
  assert_eq 0 "$rc" "engine exit: $(cat page-run.out)"
  assert_eq "observed|yes" "$(col 1.1 5)|$(col 1.1 6)" "1.1"
  assert_eq "observed|Declined: this card was declined." "$(col 1.2 5)|$(col 1.2 6)" "1.2"
  assert_contains "$(cat page-run.out)" "copy this address into Safari, Chrome or Firefox: $GTT_URL" "the terminal names the address"
  assert_contains "$(cat page-run.out)" "Ctrl-C here stops it" "the terminal says how to stop"
  assert_contains "$(cat page-run.out)" "The answers from the page are saved." "saved"
  assert_contains "$(cat page-run.out)" "Verdict: holds" "verdict"
  assert_clean
}

test_page_needs_no_hostname_resolution() {
  local real
  setup_page
  real="$PWD/bin/python3.inner"
  mv bin/python3 bin/python3.inner
  cat > bin/python3 <<SHIM
#!/bin/sh
[ "\$1" != -I ] || shift
exec "$real" -I -c '
import runpy, socket, sys, time
def slow_lookup(*args):
    time.sleep(3)
    return "fixture.invalid"
socket.getfqdn = slow_lookup
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
' "\$@"
SHIM
  chmod +x bin/python3
  gtt_page_start GT_PAGE_SECONDS=2 -- --practice 1 || fail "no page address: $(cat page-run.out)"
  assert_eq 200 "$(answers '{"1.1":"yes","1.2":"declined"}')" "answers while hostname resolution is slow"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq observed "$(col 1.1 5)" "the page was usable before its limit"
}

test_slow_bind_or_activation_preserves_the_page_time_limit() {
  local real phase GTT_JAR
  setup_page
  real="$PWD/bin/python3.inner"
  mv bin/python3 bin/python3.inner
  for phase in server_bind server_activate; do
    GTT_JAR="$phase.cookies"
    cat > bin/python3 <<SHIM
#!/bin/sh
[ "\$1" != -I ] || shift
exec "$real" -I -c '
import runpy, socketserver, sys, time
original = socketserver.TCPServer.$phase
def slow_start(self):
    time.sleep(3)
    return original(self)
socketserver.TCPServer.$phase = slow_start
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
' "\$@"
SHIM
    chmod +x bin/python3
    gtt_page_start GT_PAGE_SECONDS=2 -- --practice 1 || fail "no page address: $(cat page-run.out)"
    sleep 1
    assert_eq 200 "$(answers '{"1.1":"yes","1.2":"declined"}')" "answers a second after slow $phase"
    gtt_page_wait || fail "engine: $(cat page-run.out)"
    assert_eq observed "$(col 1.1 5)" "slow $phase did not consume the page time limit"
    assert_clean
    rm -rf "$(state)"
  done
}

test_token_belongs_to_the_last_page_load() {
  local first second
  setup_page
  gtt_page_start -- --practice 1 || fail "no page address"
  first=$(gtt_page_token)
  second=$(gtt_page_token)
  [ -n "$first" ] && [ "$first" != "$second" ] || fail "each page load gets its own token"
  assert_eq 409 "$(answers '{"1.1":"yes"}' "$first")" "the token of an earlier load"
  assert_contains "$(cat http.body)" '"replaced"' "the older tab learns it was replaced"
  assert_contains "$(cat "$SKILL_DIR/runner/page.html")" "opened again in another tab" "and says so, not that the terminal stopped"
  assert_eq 403 "$(answers '{"1.1":"yes"}' 0123456789abcdef0123456789abcdef)" "a made-up token"
  assert_eq 403 "$(gtt_http POST "${GTT_URL}answers" -H "Origin: $GTT_ORIGIN" -H 'Content-Type: application/json' --data-binary '{"answers":{}}')" "no token"
  assert_eq 200 "$(answers '{"1.1":"yes","1.2":"declined"}' "$second")" "the current token"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq 000 "$(answers '{"1.1":"no"}' "$second")" "the server is gone"
  assert_eq yes "$(col 1.1 6)" "the first answers stand"
}

# The address alone opens the page once. After that it needs the browser's cookie from that load.
test_first_load_wins_and_the_address_alone_gives_nothing_after_it() {
  local tok head
  setup_page
  sed -i.bak 's/"minutes: 15"/"minutes: 15" "key: publishable"/' "$GTT_DIR/tests/01-page.sh"
  gtt_page_start -- --practice 1 || fail "no page address"
  assert_eq 200 "$(gtt_http GET "$GTT_URL")" "the first load"
  head=$(tr -d '\r' < http.head)
  assert_contains "$head" "Set-Cookie: " "the first load gets a cookie"
  for t in HttpOnly "SameSite=Strict" "Path=${GTT_URL#"$GTT_ORIGIN"}"; do assert_contains "$head" "$t" "cookie $t"; done
  tok=$(gtt_page_token)
  [ -n "$tok" ] || fail "a reload in the same browser gets the page"
  for jar in other.cookies third.cookies; do
    assert_eq 409 "$(GTT_JAR=$jar gtt_http GET "$GTT_URL")" "another browser: $jar"
    assert_contains "$(cat http.body)" "already open in another tab or browser" "the second browser is told"
    for t in '"token"' practice-publishable-key gtConfig; do assert_not_contains "$(cat http.body)" "$t" "no $t"; done
    assert_not_contains "$(tr -d '\r' < http.head)" "Set-Cookie" "no cookie for a later load"
  done
  assert_eq 403 "$(GTT_JAR=other.cookies gtt_page_post answers '{"answers":{"1.1":"no","1.2":"forged"}}' "$tok")" "a token without the cookie"
  assert_eq 403 "$(GTT_JAR=other.cookies gtt_page_post event '{"kind":"draft","answers":{"1.2":"forged"}}' "$tok")" "an event without the cookie"
  assert_eq 403 "$(gtt_http POST "${GTT_URL}answers" -H 'Content-Type: application/json' --data-binary "{\"token\":\"$tok\",\"answers\":{}}")" "the cookie and token without Origin"
  assert_eq 200 "$(gtt_page_post answers '{"answers":{"1.1":"yes","1.2":"declined"}}' "$tok")" "the first browser sends"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq "yes|declined" "$(col 1.1 6)|$(col 1.2 6)" "only the first browser's answers"
  assert_contains "$(cat page-run.out)" "already open in another tab or browser" "the terminal says what that message means"
}

test_host_and_origin_are_checked() {
  local port tok
  setup_page
  gtt_page_start -- --practice 1 || fail "no page address"
  port=${GTT_ORIGIN##*:}
  assert_eq 403 "$(gtt_http GET "$GTT_URL" -H "Host: localhost:$port")" "GET with another host name"
  assert_eq 403 "$(gtt_http GET "$GTT_URL" -H "Host: attacker.example:$port")" "GET with a rebound host"
  assert_eq 403 "$(gtt_http GET "$GTT_URL" -H "Origin: https://attacker.example")" "GET from another origin"
  tok=$(gtt_page_token)
  assert_eq 403 "$(gtt_http POST "${GTT_URL}answers" -H 'Content-Type: application/json' --data-binary "{\"token\":\"$tok\",\"answers\":{}}")" "POST without Origin"
  assert_eq 403 "$(gtt_http POST "${GTT_URL}answers" -H "Origin: http://localhost:$port" -H 'Content-Type: application/json' --data-binary "{\"token\":\"$tok\",\"answers\":{}}")" "POST from another origin"
  assert_eq 403 "$(gtt_http POST "${GTT_URL}answers" -H "Host: localhost:$port" -H "Origin: $GTT_ORIGIN" -H 'Content-Type: application/json' --data-binary "{\"token\":\"$tok\",\"answers\":{}}")" "POST with another host"
  assert_eq 415 "$(gtt_http POST "${GTT_URL}answers" -H "Origin: $GTT_ORIGIN" -H 'Content-Type: text/plain' --data-binary "{\"token\":\"$tok\",\"answers\":{}}")" "a form-style POST"
  assert_eq 400 "$(gtt_http POST "${GTT_URL}event" -H "Origin: $GTT_ORIGIN" -H 'Content-Type: application/json' --data-binary '{not json')" "malformed JSON"
  assert_eq 400 "$(gtt_page_post event '{"kind":"mystery"}' "$tok")" "unknown event"
  head -c 20000 /dev/zero | tr '\0' 'a' > big.txt
  assert_eq 413 "$(gtt_http POST "${GTT_URL}event" -H "Origin: $GTT_ORIGIN" -H 'Content-Type: application/json' --data-binary @big.txt)" "a body over 16 KB"
  kill -TERM "$GTT_PID"
  gtt_page_wait >/dev/null || :
  assert_eq 1 "$(gtt_rows | wc -l | tr -d ' ')" "nothing was recorded"
}

test_only_the_page_is_served() {
  local base path
  setup_page
  gtt_page_start -- --practice 1 || fail "no page address"
  base=${GTT_URL#"$GTT_ORIGIN"}
  for path in / /etc/passwd "${base}page.html" "${base}card-form.html" "${base}page-server.py" "${base}../service.sh" \
    "${base}../../proj/gt/service.sh" "${base}event" "${base}answers" "${base}?x=1" "${base%/}" /pages/card-form.html; do
    assert_eq 404 "$(gtt_http GET "$GTT_ORIGIN$path")" "GET $path"
  done
  assert_eq 200 "$(gtt_http GET "$GTT_URL")" "the page itself"
  assert_not_contains "$(cat http.body)" "GT_SECRET_PATTERNS" "service.sh is not in the page"
  [ "$(gtt_http PUT "$GTT_URL")" != 200 ] || fail "PUT is not served"
  kill -TERM "$GTT_PID"
  gtt_page_wait >/dev/null || :
  assert_clean
}

test_time_limit_records_inconclusive_with_what_was_seen() {
  local out
  setup_page
  gtt_page_start GT_PAGE_SECONDS=2 -- --practice 1 || fail "no page address"
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.1":"yes"}}')" "draft"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  out=$(cat page-run.out)
  assert_contains "$out" "The page's time ran out before the answers were sent" "terminal"
  assert_eq "inconclusive|the page's 15-minute limit passed before the answers were sent|answer on the page: yes" \
    "$(col 1.1 5)|$(col 1.1 6)|$(col 1.1 7)" "1.1 keeps what was seen"
  assert_eq "inconclusive|no answer on the page" "$(col 1.2 5)|$(col 1.2 7)" "1.2"
  assert_contains "$out" "Verdict: inconclusive" "never a no"
  assert_clean
}

test_closed_page_records_inconclusive_and_a_reopened_page_carries_on() {
  local tok
  setup_page
  gtt_page_start GT_PAGE_GRACE=1 -- --practice 1 || fail "no page address"
  tok=$(gtt_page_token)
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.2":"Declined"}}' "$tok")" "draft"
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}' "$tok")" "closed"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_contains "$(cat page-run.out)" "The page was closed before the answers were sent" "terminal"
  assert_eq "inconclusive|the page was closed before the answers were sent|answer on the page: Declined" \
    "$(col 1.2 5)|$(col 1.2 6)|$(col 1.2 7)" "1.2"
  rm -rf "$(state)"
  gtt_page_start GT_PAGE_GRACE=2 -- --practice 1 || fail "no page address"
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}')" "closed"
  gtt_page_token >/dev/null
  sleep 3
  kill -0 "$GTT_PID" 2>/dev/null || fail "a page opened again within the grace time must keep the step open"
  assert_eq 200 "$(answers '{"1.1":"yes","1.2":"Declined"}')" "answers after reopening"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq observed "$(col 1.1 5)" "saved"
}

test_component_that_did_not_load_is_inconclusive_never_a_no() {
  local out tok
  setup_page
  gtt_page_start -- --practice 1 || fail "no page address"
  tok=$(gtt_page_token)
  assert_eq 200 "$(gtt_page_post event '{"kind":"failed","reason":"its script did not load from js.payments.example"}' "$tok")" "failed"
  assert_eq 200 "$(answers '{"1.1":"no","1.2":"nothing showed"}' "$tok")" "answers from the same load"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  out=$(cat page-run.out)
  assert_eq "inconclusive|the component did not load: its script did not load from js.payments.example|answer on the page: no, so this does not answer the question" \
    "$(col 1.1 5)|$(col 1.1 6)|$(col 1.1 7)" "1.1"
  assert_contains "$out" "Verdict: inconclusive" "verdict"
  assert_contains "$(cat "$SKILL_DIR/runner/page.html")" "reload the page" "the page says what to do next"
  assert_contains "$(cat "$SKILL_DIR/runner/page.html")" "loadScript" "the script loader reports a failure"
}

test_cannot_tell_and_empty_answers_are_inconclusive() {
  setup_page
  gtt_page_start -- --practice 1 || fail "no page address"
  assert_eq 200 "$(answers '{"1.1":"cannot tell","1.2":""}')" "answers"
  gtt_page_wait || fail "engine"
  assert_eq "inconclusive|cannot tell|the person could not tell" "$(col 1.1 5)|$(col 1.1 6)|$(col 1.1 7)" "1.1"
  assert_eq "inconclusive|no answer" "$(col 1.2 5)|$(col 1.2 6)" "1.2"
}

interrupt_page() {
  local target=$1 sig=$2 rc
  setup_page
  set -m
  gtt_page_start -- --practice 1 || { set +m; fail "no page address"; }
  gtt_page_post event '{"kind":"draft","answers":{"1.1":"yes"}}' > /dev/null
  if [ "$target" = group ]; then kill "-$sig" -- "-$GTT_PID"; else kill "-$sig" "$GTT_PID"; fi
  gtt_page_wait && rc=0 || rc=$?
  set +m
  [ "$rc" -ge 128 ] || fail "the run was not stopped by $sig: rc $rc, $(cat page-run.out)"
  assert_eq 0 "$(row_lines)" "nothing from the step was saved"
  assert_clean
}

test_ctrl_c_in_the_terminal_stops_the_page_and_saves_nothing() { interrupt_page group INT; }
test_interrupt_to_the_engine_alone_stops_the_page() { interrupt_page engine INT; }
test_closing_the_terminal_stops_the_page() { interrupt_page engine HUP; }

test_page_server_stops_when_the_engine_is_killed() {
  setup_page
  gtt_page_start -- --practice 1 || fail "no page address"
  kill -KILL "$GTT_PID"
  wait "$GTT_PID" 2>/dev/null || :
  sleep 1
  assert_eq 000 "$(gtt_http GET "$GTT_URL")" "the server saw its parent go and stopped"
}

test_answers_that_look_like_secrets_are_refused_and_drafts_redacted() {
  setup_page
  gtt_page_start GT_PAGE_SECONDS=3 -- --practice 1 || fail "no page address"
  assert_eq 422 "$(answers '{"1.1":"yes","1.2":"key xp_test_LEAK12345678"}')" "a secret-looking answer"
  assert_contains "$(cat http.body)" '"1.2"' "the page is told which answer"
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.2":"key xp_test_LEAK12345678"}}')" "draft"
  gtt_page_wait || fail "engine"
  assert_eq "answer on the page: key REDACTED" "$(col 1.2 7)" "the draft was redacted"
  assert_not_contains "$(saved)" LEAK12345678 "saved files"
  assert_not_contains "$(cat page-run.out)" LEAK12345678 "terminal"
}

test_practice_page_is_marked_and_stays_on_this_computer() {
  local head
  setup_page
  sed -i.bak 's/"minutes: 15"/"minutes: 15" "key: publishable"/' "$GTT_DIR/tests/01-page.sh"
  gtt_page_start -- --practice 1 || fail "no page address"
  assert_eq 200 "$(gtt_http GET "$GTT_URL")" "page"
  head=$(tr -d '\r' < http.head)
  assert_contains "$(cat http.body)" "PRACTICE PAGE" "banner"
  assert_contains "$(cat http.body)" '"practice": true' "practice config"
  assert_contains "$(cat http.body)" '"publishable": "practice-publishable-key"' "a stand-in key, no prompt"
  assert_contains "$head" "Content-Security-Policy: default-src 'self';" "practice policy"
  assert_contains "$head" "connect-src 'self'" "no outside connection"
  assert_not_contains "$head" "Cross-Origin-Opener-Policy" "no COOP"
  assert_contains "$(cat page-run.out)" "PRACTICE PAGE: a stand-in takes the place of the component" "terminal"
  answers '{"1.1":"yes","1.2":"declined"}' > /dev/null
  gtt_page_wait || fail "engine"
  [ ! -e curl.called ] || fail "practice called curl"
  if grep -E '^(import|from) ' "$SKILL_DIR/runner/page-server.py" | grep -vE '^import (hmac|json|os|re|secrets|signal|sys|threading|time|warnings)$|^from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer$|^from socketserver import TCPServer$' > imports.txt; then
    fail "the page server imports more than it needs to serve: $(cat imports.txt)"
  fi
}

test_unattended_runs_never_open_a_browser() {
  local rc
  setup_page
  printf '#!/bin/sh\necho "$@" >> "%s/opened"\n' "$PWD" > bin/open
  cp bin/open bin/xdg-open
  chmod +x bin/open bin/xdg-open
  gtt_page_start GT_PAGE_SECONDS=1 -- --practice 1 || fail "no page address"
  gtt_page_wait || fail "engine"
  [ ! -e opened ] || fail "a run with no terminal opened a browser"
  rm -rf "$(state)"
  CI=1 gtt_with_tty env GT_PAGE_SECONDS=1 bash "$GTT_DIR/engine.sh" --practice 1 < /dev/null > tty-ci.out 2>&1 && rc=0 || rc=$?
  [ "$rc" != 77 ] || return 0
  [ ! -e opened ] || fail "a CI run opened a browser"
  rm -rf "$(state)"
  (unset CI; gtt_with_tty env GT_PAGE_SECONDS=1 bash "$GTT_DIR/engine.sh" --practice 1 < /dev/null > tty.out 2>&1) || :
  assert_contains "$(cat opened 2>/dev/null)" "http://127.0.0.1:" "a person at a terminal gets the page opened: $(cat tty.out)"
  assert_contains "$(cat tty.out)" "A page has opened in your browser" "the terminal says so"
}

test_page_answers_follow_the_limit_and_redo_rules() {
  local rc
  setup_page
  fx_page_test 'gt_limit --since 2.1 1;'
  cat > "$GTT_DIR/tests/02-start.sh" <<'EOF'
TEST_TITLE="t"
TEST_ASSUMPTION="a"
TEST_SPEC_REF="s"
TEST_FALLBACK="f"
TEST_DOCS="d"
TEST_ROWS=("2.1|start|Started|")
step_start() { gt_record 2.1 observed started; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  sed -i.bak 's/TEST_ROWS=("1.1|form|Did the form show?|"/TEST_ROWS=("1.1|form|Did the form show?|2.1"/' "$GTT_DIR/tests/01-page.sh"
  GT_NOW=$T gtt_engine --practice 2 > /dev/null
  gtt_page_start GT_NOW=$((T + 30)) -- --practice 1 || fail "no page address: $(cat page-run.out)"
  answers '{"1.1":"yes","1.2":"declined"}' > /dev/null
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq late "$(col 1.1 12)" "saved after the limit"
  assert_contains "$(col 1.1 7)" "checked 0 h 30 min after start, limit 1 min" "late detail"
  assert_contains "$(cat page-run.out)" "Verdict: inconclusive" "a late holds is not a yes"
  printf 'y\nanother\n' | GT_NOW=$((T + 40)) gtt_engine --practice redo 2 2.1 > /dev/null
  assert_contains "$(GT_NOW=$((T + 40)) gtt_engine --practice status)" "row 1.1 is stale" "a page row that used 2.1 is stale"
  printf 'y\n' > page.in
  gtt_page_start GT_NOW=$((T + 41)) -- --practice redo 1 1.2 || fail "redo opens the page again: $(cat page-run.out)"
  answers '{"1.1":"no","1.2":"accepted"}' > /dev/null
  gtt_page_wait && rc=0 || rc=$?
  assert_eq 0 "$rc" "redo: $(cat page-run.out)"
  assert_eq accepted "$(col 1.2 6)" "the redo saved the new answer"
  gtt_engine --practice send > /dev/null
  assert_contains "$(cat "$(state)/results.md")" "Earlier values:" "the first page answers stay in the history"
}

test_page_counts_as_the_question_for_the_limit() {
  local out rc
  setup_page
  sed -i.bak 's/^step_form() {.*/step_form() { gt_page; gt_limit 5; }/' "$GTT_DIR/tests/01-page.sh"
  gtt_page_start -- --practice 1 || fail "no page address"
  answers '{"1.1":"yes","1.2":"declined"}' > /dev/null
  gtt_page_wait && rc=0 || rc=$?
  out=$(cat page-run.out)
  assert_eq 1 "$rc" "author error: $out"
  assert_contains "$out" "gt_limit comes before the step's first question" "message"
  assert_eq 0 "$(row_lines)" "nothing saved"
}

test_page_text_is_escaped_into_the_page() {
  setup_page
  sed -i.bak 's#"do: Type the decline test card, then press Pay."#"do: Type </script><script>alert(1)</script> then press Pay."#' "$GTT_DIR/tests/01-page.sh"
  gtt_page_start -- --practice 1 || fail "no page address"
  gtt_http GET "$GTT_URL" > /dev/null
  assert_not_contains "$(cat http.body)" "<script>alert(1)" "the do: line cannot end the script"
  assert_contains "$(cat http.body)" '\u003c/script\u003e\u003cscript\u003ealert(1)' "escaped"
  kill -TERM "$GTT_PID"
  gtt_page_wait > /dev/null || :
}

test_check_catches_wrongly_declared_page_steps() {
  local out rc
  setup_page
  cat > "$GTT_DIR/tests/02-bad.sh" <<'EOF'
TEST_TITLE="t"
TEST_ASSUMPTION="a"
TEST_SPEC_REF="s"
TEST_FALLBACK="f"
TEST_DOCS="d"
TEST_ROWS=("2.1|one|Q|" "2.2|one|Q|" "2.3|two|Q|" "2.4|three|Q|" "2.5|four|Q|")
PAGE_one=(
  "page: missing-form.html"
  "do: Press Pay."
  "ask: 2.1|Did it show?|yes|no|cannot tell"
  "ask: 2.3|Is 2.3 here?|yes|no"
  "ask: 2.2|Did it show?|yes|no"
  "ask: 2.2|Again?"
  "left: 2.9"
  "colour: blue"
)
PAGE_two=("page: Card Form.html" "minutes: 0" "key: secret")
PAGE_unused=("page: card-form.html" "minutes: 5" "do: x" "ask: 2.5|Q")
step_one() { gt_page; }
step_two() { gt_page; }
step_three() { gt_page; }
step_four() { gt_record 2.5 observed x; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  out=$(gtt_engine --practice check) && rc=0 || rc=$?
  assert_eq 1 "$rc" "check fails: $out"
  for line in \
    "PAGE_one: pages/missing-form.html is missing (copy templates/page.html)" \
    "PAGE_one has no minutes: line, and a page needs a time limit" \
    "PAGE_one: ask 2.3 is not a row of step one (its rows: 2.1 2.2)" \
    "PAGE_one: ask 2.2 is declared twice" \
    "PAGE_one: ask 2.1 has an empty choice or its own cannot tell (the page adds cannot tell)" \
    "PAGE_one: left: 2.9 is not one of this page's ask: rows" \
    "PAGE_one: \"colour: blue\" is not page:, minutes:, key:, do:, ask: or left:" \
    "PAGE_two: page Card Form.html is not a file name like card-form.html" \
    "PAGE_two: minutes is whole minutes from 1 to 240, not 0" \
    "PAGE_two: key is publishable, not secret" \
    "PAGE_two has no do: line (what the person does in the page)" \
    "PAGE_two has no ask: line (which question fills which row)" \
    "step_three calls gt_page, but PAGE_three is not declared" \
    "PAGE_unused is declared, but no step_unused of this test calls gt_page"; do
    assert_contains "$out" "Test 2 (02-bad.sh): $line" "check"
  done
  assert_not_contains "$out" "Test 1 (" "the valid page test passes"
  sed -i.bak '/GT_PUBLIC_KEY_LIVE_PATTERNS/d' "$GTT_DIR/service.sh"
  rm "$GTT_DIR/tests/02-bad.sh"
  sed -i.bak 's/"minutes: 15"/"minutes: 15" "key: publishable"/' "$GTT_DIR/tests/01-page.sh"
  out=$(gtt_engine --practice check) && rc=0 || rc=$?
  assert_eq 1 "$rc" "check fails"
  assert_contains "$out" "key: publishable needs GT_PUBLIC_KEY_LABEL, GT_PUBLIC_KEY_TEST_PATTERNS and GT_PUBLIC_KEY_LIVE_PATTERNS" "service.sh"
}

# Real mode, the example's test 3: a session from the call path and a publishable key at the prompt.
real_suite() {
  export TMPDIR="$PWD/tmp"
  mkdir -p "$TMPDIR"
  gtt_install proj/gt >/dev/null
  gtt_suite_from "$EXAMPLES"
  mkdir -p "$GTT_DIR/pages"
  cp "$EXAMPLES/pages/card-form.html" "$GTT_DIR/pages/"
  printf '{"id":"fs_ex_1","status":"open","client_secret":"%s"}' "$SESSION" > body.json
  mkdir -p bin
  printf '#!/bin/bash\nfor a in "$@"; do [ "$p" = -o ] && cat "%s" > "$a"; p=$a; done\ncat > /dev/null\nprintf 201\n' "$PWD/body.json" > bin/curl
  chmod +x bin/curl
  export PATH="$PWD/bin:$PATH"
  GTT_CRED=$CRED
}

test_secrets_stay_off_the_page_server_and_out_of_rows() {
  local t head sent
  real_suite
  for t in curl jq sed awk grep python3; do gtt_tool_shim "$t" "$t.seen"; done
  printf '%s\n' "$PUBLIC" > page.in
  gtt_page_start GT_NOW=$T -- 3 || fail "no page address: $(cat page-run.out)"
  assert_eq 200 "$(gtt_http GET "$GTT_URL")" "page"
  head=$(tr -d '\r' < http.head)
  assert_not_contains "$(cat http.body)" CRED0001SECRET "the credential is not in the page"
  assert_contains "$(cat http.body)" "\"session\": \"$SESSION\"" "the session value is for the page"
  assert_contains "$(cat http.body)" "\"publishable\": \"$PUBLIC\"" "the publishable key is for the page"
  assert_contains "$(cat http.body)" '"practice": false' "real config"
  for t in Content-Security-Policy Cross-Origin-Opener-Policy Cross-Origin-Embedder-Policy X-Frame-Options Permissions-Policy; do
    assert_not_contains "$head" "$t" "a real page sends no $t"
  done
  assert_contains "$head" "Referrer-Policy: strict-origin-when-cross-origin" "the address's secret part stays out of referrers"
  sent='{"3.2":"yes","3.3":"it said '"$SESSION"'","3.4":"no"}'
  assert_eq 422 "$(answers "$sent")" "the session sent back is refused"
  assert_eq 200 "$(gtt_page_post event '{"kind":"loaded"}')" "loaded"
  assert_eq 200 "$(answers '{"3.2":"yes","3.3":"a declined message inside the form","3.4":"no","3.5":"no","3.6":"no"}')" "answers"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_contains "$(cat page-run.out)" "Verdict: holds" "verdict: $(cat page-run.out)"
  gtt_engine_cred "$CRED" send > /dev/null
  for t in curl jq sed awk grep python3; do
    [ -s "$t.seen" ] || fail "$t was never called, so the check proves nothing"
    assert_not_contains "$(cat "$t.seen")" CRED0001SECRET "$t argv, named files and environment"
    assert_not_contains "$(cat "$t.seen")" SESSION0001VALUE "$t argv, named files and environment"
  done
  assert_contains "$(cat python3.seen)" "page-server.py" "the server ran"
  assert_not_contains "$(cat python3.stdin)" CRED0001SECRET "the server's settings"
  assert_contains "$(cat python3.stdin)" "$SESSION" "the session reaches the server on its standard input"
  assert_not_contains "$(cat page-run.out)" SESSION0001VALUE "terminal"
  assert_not_contains "$(cat page-run.out)" PUBLIC0001 "the key prompt does not echo"
  assert_not_contains "$(saved)" SESSION0001VALUE "rows, calls.log and results.md"
  assert_not_contains "$(saved)" CRED0001SECRET "saved files"
  assert_contains "$(cat "$(real_state)/calls.log")" '"client_secret":"REDACTED"' "the call log"
  assert_eq "HTTP 201 | fs_ex_1 open" "$(col 3.1 6)" "the session row"
}

test_publishable_key_prompt_refuses_live_and_secret_values() {
  local out
  real_suite
  printf '%s\n' xp_pub_live_ABCDEF123456 "$CRED" "not a key" > page.in
  gtt_python_pids
  out=$(bash "$GTT_DIR/engine.sh" 3 < page.in 2>&1 3< <(printf '%s\n' "$CRED"))
  assert_contains "$out" "That looks like a live key. It was refused and not kept" "live"
  assert_contains "$out" "That looks like the secret credential or another secret" "the credential"
  assert_contains "$out" "That is not the sandbox publishable key" "neither"
  assert_not_contains "$out" CRED0001SECRET "nothing typed is echoed"
  [ ! -e python3.pids ] || fail "no page was started"
  assert_eq "inconclusive|no publishable key was given, so the page was not opened" "$(col 3.2 5)|$(col 3.2 6)" "3.2"
  assert_contains "$out" "Verdict: inconclusive" "verdict"
}

test_refused_session_call_records_inconclusive_and_opens_no_page() {
  local out
  setup_page
  cp "$EXAMPLES/tests/03-card-form.sh" "$GTT_DIR/tests/"
  out=$(GT_PRACTICE_FAIL='form-session=400:invalid_amount' gtt_engine --practice 3 < /dev/null)
  [ ! -e python3.pids ] || fail "no page was started"
  assert_eq "inconclusive|unexpected refusal: HTTP 400 invalid_amount: practice refusal" "$(col 3.1 5)|$(col 3.1 6)" "3.1"
  assert_eq "inconclusive|no session for the page, so it was not opened|the session call: refused: HTTP 400 invalid_amount" \
    "$(col 3.3 5)|$(col 3.3 6)|$(col 3.3 7)" "3.3"
  assert_contains "$out" "Verdict: inconclusive" "verdict"
}

test_a_reload_after_a_failed_load_starts_clean() {
  local tok
  setup_page
  gtt_page_start -- --practice 1 || fail "no page address"
  assert_eq 200 "$(gtt_page_post event '{"kind":"failed","reason":"its script did not load from js.payments.example"}')" "failed"
  tok=$(gtt_page_token)
  assert_eq 200 "$(gtt_page_post event '{"kind":"loaded"}' "$tok")" "the reload loaded"
  assert_eq 200 "$(answers '{"1.1":"yes","1.2":"Declined"}' "$tok")" "answers"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq "observed|yes" "$(col 1.1 5)|$(col 1.1 6)" "the reload's answers stand"
  assert_not_contains "$(gtt_rows)" "did not load" "no trace of the earlier load's failure"
}

test_an_error_the_component_reports_is_a_note_not_a_load_failure() {
  local tok
  setup_page
  gtt_page_start -- --practice 1 || fail "no page address"
  tok=$(gtt_page_token)
  assert_eq 200 "$(gtt_page_post event '{"kind":"loaded"}' "$tok")" "loaded"
  assert_eq 200 "$(gtt_page_post event '{"kind":"reported","what":"card_declined: the card was declined"}' "$tok")" "reported"
  assert_eq 200 "$(gtt_page_post event '{"kind":"reported","what":"key xp_test_LEAK12345678"}' "$tok")" "a report with a secret in it"
  assert_eq 200 "$(answers '{"1.1":"yes","1.2":"Declined"}' "$tok")" "answers"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq "observed|yes|the component reported: card_declined: the card was declined; key REDACTED" \
    "$(col 1.1 5)|$(col 1.1 6)|$(col 1.1 7)" "1.1 is what was seen, with the report as a note"
  assert_eq observed "$(col 1.2 5)" "1.2"
  assert_contains "$(cat page-run.out)" "Verdict: holds" "a reported error is not a load failure"
  assert_not_contains "$(saved)" LEAK12345678 "saved files"
}

test_choice_answers_must_be_a_declared_choice() {
  setup_page
  gtt_page_start -- --practice 1 || fail "no page address"
  assert_eq 422 "$(answers '{"1.1":"maybe","1.2":"Declined"}')" "an undeclared choice"
  assert_contains "$(cat http.body)" '"choice": ["1.1"]' "the page is told which answer"
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.1":"yes please","1.2":"Declined"}}')" "a draft"
  kill -TERM "$GTT_PID"
  gtt_page_wait > /dev/null || :
  rm -rf "$(state)"
  gtt_page_start GT_PAGE_SECONDS=2 -- --practice 1 || fail "no page address"
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.1":"yes please","1.2":"Declined"}}')" "a draft"
  gtt_page_wait || fail "engine"
  assert_eq "inconclusive|no answer on the page" "$(col 1.1 5)|$(col 1.1 7)" "an undeclared choice in a draft is dropped"
  assert_eq "answer on the page: Declined" "$(col 1.2 7)" "the text answer stays"
  rm -rf "$(state)"
  gtt_page_start -- --practice 1 || fail "no page address"
  assert_eq 200 "$(answers '{"1.1":"no","1.2":"nothing"}')" "a declared choice"
  gtt_page_wait || fail "engine"
  assert_eq "observed|no" "$(col 1.1 5)|$(col 1.1 6)" "saved"
}

test_an_idle_connection_stalls_neither_send_nor_the_time_limit() {
  local port start code
  setup_page
  gtt_page_start GT_PAGE_SECONDS=4 -- --practice 1 || fail "no page address"
  port=${GTT_ORIGIN##*:}
  start=$SECONDS
  exec 7<> "/dev/tcp/127.0.0.1/$port"
  code=$(gtt_http GET "$GTT_URL" --max-time 3)
  assert_eq 200 "$code" "a page load next to an idle connection"
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.1":"yes"}}')" "a draft next to an idle connection"
  gtt_page_wait || fail "engine"
  exec 7>&-
  [ $((SECONDS - start)) -le 7 ] || fail "the 4-second limit fired after $((SECONDS - start)) seconds"
  assert_eq "inconclusive|answer on the page: yes" "$(col 1.1 5)|$(col 1.1 7)" "the limit"
}

test_a_page_that_left_for_another_address_says_where() {
  local out
  setup_page
  gtt_page_start GT_PAGE_GRACE=1 -- --practice 1 || fail "no page address"
  tok=$(gtt_page_token)
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.1":"yes"}}' "$tok")" "draft"
  assert_eq 200 "$(gtt_page_post event '{"kind":"left","to":"https://checkout.payments.example/challenge?s=xp_test_LEAK12345678#top"}' "$tok")" "left"
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}' "$tok")" "closed"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  out=$(cat page-run.out)
  assert_contains "$out" "The page went to another address before the answers were sent" "terminal"
  assert_eq "inconclusive|the page went to https://checkout.payments.example/challenge before the answers were sent|answer on the page: yes" \
    "$(col 1.1 5)|$(col 1.1 6)|$(col 1.1 7)" "without a left: row every row is inconclusive"
  assert_not_contains "$(saved)" LEAK12345678 "the address's query is not kept"
  rm -rf "$(state)"
  gtt_page_start GT_PAGE_GRACE=2 -- --practice 1 || fail "no page address"
  assert_eq 200 "$(gtt_page_post event '{"kind":"left","to":"https://checkout.payments.example/challenge"}')" "left"
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}')" "closed"
  assert_eq 200 "$(answers '{"1.1":"yes","1.2":"Declined"}')" "the person came back and sent"
  gtt_page_wait || fail "engine"
  assert_eq "observed|yes" "$(col 1.1 5)|$(col 1.1 6)" "a page loaded again after leaving carries on"
}

# fx_left_row: the page test's row 1.2 says whether the page went to another address.
fx_left_row() { sed -i.bak 's/"ask: 1.2|What did the form say?"/"ask: 1.2|Did the page go to another address?|yes|no"\n  "left: 1.2"/' "$GTT_DIR/tests/01-page.sh"; }

LEFT_TO='{"kind":"left","to":"https://help.example/terms"}'
PLAIN_CLOSE="inconclusive|the page was closed before the answers were sent"

test_a_left_signal_the_page_did_not_follow_is_forgotten() {
  local tok
  setup_page
  fx_left_row
  gtt_page_start GT_PAGE_GRACE=1 -- --practice 1 || fail "no page address"
  tok=$(gtt_page_token)
  assert_eq 200 "$(gtt_page_post event "$LEFT_TO" "$tok")" "left"
  sleep 3
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.1":"yes"}}' "$tok")" "draft"
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}' "$tok")" "closed"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq "$PLAIN_CLOSE" "$(col 1.2 5)|$(col 1.2 6)" "a navigation that never happened"
  assert_not_contains "$(saved)" "help.example" "the address is not kept"
  rm -rf "$(state)"
  gtt_page_start GT_PAGE_GRACE=1 -- --practice 1 || fail "no page address"
  tok=$(gtt_page_token)
  assert_eq 200 "$(gtt_page_post event "$LEFT_TO" "$tok")" "left"
  sleep 3
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}' "$tok")" "closed long after left"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq "$PLAIN_CLOSE" "$(col 1.2 5)|$(col 1.2 6)" "a close long after the left signal"
}

test_left_then_closed_within_the_limit_is_recorded_and_a_draft_between_clears_it() {
  local tok
  setup_page
  fx_left_row
  gtt_page_start GT_PAGE_GRACE=1 -- --practice 1 || fail "no page address"
  tok=$(gtt_page_token)
  assert_eq 200 "$(gtt_page_post event "$LEFT_TO" "$tok")" "left"
  sleep 1
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}' "$tok")" "closed"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq "observed|yes, the page went to https://help.example/terms" "$(col 1.2 5)|$(col 1.2 6)" "left then closed"
  rm -rf "$(state)"
  gtt_page_start GT_PAGE_GRACE=1 -- --practice 1 || fail "no page address"
  tok=$(gtt_page_token)
  assert_eq 200 "$(gtt_page_post event "$LEFT_TO" "$tok")" "left"
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.1":"yes"}}' "$tok")" "draft"
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}' "$tok")" "closed"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq "$PLAIN_CLOSE" "$(col 1.2 5)|$(col 1.2 6)" "left, a draft, then closed"
}

test_page_html_never_reports_a_download_as_leaving() {
  assert_contains "$(cat "$SKILL_DIR/runner/page.html")" "!e.downloadRequest" "a download stays on the page"
}

test_posix_classes_in_secret_patterns_work_on_the_page() {
  setup_page
  printf "GT_SECRET_PATTERNS+=('xpq_[[:alnum:]]{8,}' 'xpr_[[:digit:][:upper:]]{6,}')\n" >> "$GTT_DIR/service.sh"
  gtt_page_start GT_PAGE_SECONDS=3 -- --practice 1 || fail "no page address"
  assert_eq 422 "$(answers '{"1.1":"yes","1.2":"key xpq_ABCdef123"}')" "a POSIX class"
  assert_eq 422 "$(answers '{"1.1":"yes","1.2":"key xpr_AB12CD"}')" "two POSIX classes in one bracket"
  assert_eq 200 "$(gtt_page_post event '{"kind":"draft","answers":{"1.2":"key xpq_ABCdef123"}}')" "draft"
  gtt_page_wait || fail "engine"
  assert_eq "answer on the page: key REDACTED" "$(col 1.2 7)" "the draft was redacted"
}

test_check_and_the_server_refuse_a_pattern_they_cannot_use() {
  local out rc
  setup_page
  printf "GT_SECRET_PATTERNS+=('xpz_[[:nope:]]+')\n" >> "$GTT_DIR/service.sh"
  out=$(gtt_engine --practice check) && rc=0 || rc=$?
  assert_eq 1 "$rc" "check fails: $out"
  assert_contains "$out" "the page server cannot use the secret pattern xpz_[[:nope:]]+" "check names the pattern"
  out=$(printf 'shell\t%s\npage\t%s\npattern\txpz_[[:nope:]]+\n' "$GTT_DIR/page.html" "$GTT_DIR/pages/card-form.html" |
    python3 -I "$GTT_DIR/page-server.py") || :
  assert_contains "$out" "error${TAB}the page server cannot use the secret pattern xpz_[[:nope:]]+" "the server refuses to start"
  assert_not_contains "$out" "url${TAB}" "and listens nowhere"
}

test_component_files_report_errors_through_the_runner() {
  local f
  for f in "$SKILL_DIR/templates/page.html" "$EXAMPLES/pages/card-form.html"; do
    assert_not_contains "$(cat "$f")" ".then(" "${f##*/}: an error inside then() never reaches the page"
    assert_contains "$(cat "$f")" 'gt.reported(' "${f##*/}: an error while working is reported, not a load failure"
    assert_not_contains "$(cat "$f")" '4000 0000' "${f##*/}: no real provider's test card"
  done
  assert_contains "$(cat "$SKILL_DIR/runner/page.html")" "loadScript: function (src, then)" "loadScript takes the code to run"
  assert_not_contains "$(cat "$SKILL_DIR/runner/page.html")" "pageshow" "no handler that no-store makes dead"
  assert_not_contains "$(cat "$SKILL_DIR/runner/page-server.py")" '"opened"' "no event that never comes"
  for f in "$SKILL_DIR/templates/page.html" "$EXAMPLES/tests/03-card-form.sh"; do
    for q in "separate window or tab" "box open over this page" "page itself go to another address"; do
      assert_contains "$(cat "$f")" "$q" "${f##*/}: its own question: $q"
    done
  done
}

# A session value no secret pattern matches, with characters that break naive quoting.
ODD_SESSION='fs "odd" \ 100% done'
odd_json() { local v=${1//\\/\\\\}; printf '%s' "${v//\"/\\\"}"; }

# The reply holds the session value tok/abc def under a JSON escaping other than the plain one.
session_in_reply_as() {
  real_suite
  printf '{"id":"fs_ex_1","status":"open","client_secret":"%s","echo":"%s"}' "$1" "$1" > body.json
  printf '%s\n' "$PUBLIC" > page.in
  gtt_page_start GT_NOW=$T GT_PAGE_GRACE=1 -- 3 || fail "no page address: $(cat page-run.out)"
  gtt_page_token > /dev/null
  assert_contains "$(cat http.body)" '"session": "tok/abc def"' "the page gets the decoded value"
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}')" "closed"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_contains "$(cat "$(real_state)/calls.log")" '"client_secret":"REDACTED","echo":"REDACTED"' "calls.log"
  assert_eq '{"id":"fs_ex_1","status":"open","client_secret":"REDACTED","echo":"REDACTED"}' "$(cat "$(real_state)/run/reply.json")" "reply.json"
  for v in "abc def" 'abc\u0020' 'tok\/' 'tok\u002f'; do
    assert_not_contains "$(saved)" "$v" "saved files: $v"
    assert_not_contains "$(cat page-run.out)" "$v" "terminal: $v"
  done
}

test_a_slash_escaped_session_value_is_redacted() { session_in_reply_as 'tok\/abc def'; }
test_a_unicode_escaped_session_value_is_redacted() { session_in_reply_as 'tok\u002fabc\u0020def'; }
test_a_partly_unicode_escaped_session_value_is_redacted() { session_in_reply_as 'tok/abc\u0020def'; }

test_a_non_json_reply_is_still_redacted_as_before() {
  local out
  out=$(bash -c '
    GT_STATE=$PWD; source "$1/calls.sh"; source "$1/credential.sh"
    GT_PAGE_SESSION="tok/abc def" GT_CREDENTIAL=xp_test_CRED1
    printf "%s\n" "failed: tok/abc def, xp_test_CRED1 and a \\ backslash" | gt_redact_reply' _ "$SKILL_DIR/runner")
  assert_eq 'failed: REDACTED, REDACTED and a \ backslash' "$out" "plain text"
}

test_an_odd_session_value_is_protected_by_exact_match() {
  local j said reported draft
  j=$(odd_json "$ODD_SESSION")
  said="{\"answers\":{\"3.2\":\"yes\",\"3.3\":\"it said $j\"}}"
  reported="{\"kind\":\"reported\",\"what\":\"rejected $j\"}"
  draft="{\"kind\":\"draft\",\"answers\":{\"3.3\":\"it said $j\"}}"
  real_suite
  sed -i.bak 's/"ask: 3.3|What did the form show after you pressed Pay?|.*"/"ask: 3.3|What did the form show after you pressed Pay?"/' "$GTT_DIR/tests/03-card-form.sh"
  printf '{"id":"fs_ex_1","status":"open","client_secret":"%s"}' "$j" > body.json
  printf '%s\n' "$PUBLIC" > page.in
  gtt_page_start GT_NOW=$T GT_PAGE_GRACE=1 -- 3 || fail "no page address: $(cat page-run.out)"
  assert_eq 200 "$(gtt_http GET "$GTT_URL")" "page"
  assert_contains "$(cat http.body)" "\"session\": \"$j\"" "the exact session value reaches the page"
  tok=$(gtt_page_token)
  assert_eq 422 "$(gtt_page_post answers "$said" "$tok")" "the session in an answer"
  assert_contains "$(cat http.body)" '"secret": ["3.3"]' "the page is told which answer"
  assert_eq 200 "$(gtt_page_post event '{"kind":"loaded"}' "$tok")" "loaded"
  assert_eq 200 "$(gtt_page_post event "$reported" "$tok")" "the session in a reported error"
  assert_eq 200 "$(gtt_page_post event "$draft" "$tok")" "the session in a draft"
  assert_eq 200 "$(gtt_page_post event '{"kind":"closed"}' "$tok")" "closed"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  assert_eq "inconclusive|answer on the page: it said REDACTED; the component reported: rejected REDACTED" "$(col 3.3 5)|$(col 3.3 7)" "3.3"
  assert_contains "$(cat "$(real_state)/calls.log")" '"client_secret":"REDACTED"' "the call log, where the reply holds the value JSON-escaped"
  gtt_engine_cred "$CRED" send > /dev/null
  for v in "$ODD_SESSION" "$j" 'odd\" \\'; do
    assert_not_contains "$(saved)" "$v" "rows, calls.log and results.md: $v"
    assert_not_contains "$(cat page-run.out)" "$v" "terminal: $v"
  done
}
