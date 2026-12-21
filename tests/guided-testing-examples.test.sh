# shellcheck shell=bash
# The example suite for a fictional payment sandbox, run in practice mode (canned replies), plus
# the committed results-example.md checked against the real runner's output. Every curl is a shim;
# nothing reaches the network.

SKILL_DIR="$REPO_ROOT/skills/guided-testing"
EXAMPLES="$SKILL_DIR/examples"
# shellcheck source=/dev/null
source "$REPO_ROOT/tests/guided-testing-helpers.sh"

# 2026-12-11T14:40:00Z. Terminal times are local, files are UTC: a fixed zone that is not UTC.
T=1797000000
export TZ=America/New_York

setup_proj() {
  gtt_install proj/gt >/dev/null
  gtt_suite_from "$EXAMPLES"
  cp -R "$EXAMPLES/pages" "$GTT_DIR/pages"
  gtt_curl_shim forbid
}

state() { printf '%s' "$HOME/.guided-testing/example-pay-practice"; }
eng() { gtt_engine --practice "$@"; }
col() { gtt_rows | awk -F '\t' -v r="$1" -v c="$2" '$4 == r { v = $c } END { print v }'; }
section() { awk -v h="$1" '$0 == h { on = 1; next } on && /^## / { exit } on' "$(state)/results.md"; }
no_curl() { [ ! -e curl.called ] || fail "curl was called"; }

test_examples_pass_check() {
  local out
  setup_proj
  out=$(eng check)
  assert_contains "$out" "3 test file(s) are valid" "check"
  no_curl
}

test_payment_decline_practice_holds() {
  local out
  setup_proj
  out=$(printf 'listed\n' | GT_NOW=$T eng 1)
  assert_contains "$out" "Verdict: holds" "verdict"
  assert_eq "refused: HTTP 402 payment_refused" "$(col 1.2 6)" "1.2 answer"
  assert_eq "HTTP 201 | pay_ex_1 settled" "$(col 1.1 6)" "1.1 answer"
  no_curl
}

test_payment_decline_failed_status_triggers_the_fallback() {
  local out
  setup_proj
  cat >> "$GTT_DIR/tests/01-payment-decline.sh" <<'EOF'
practice_reply() {
  case $1 in
    create-payment) gt_reply 201 '{"id":"pay_ex_1","status":"settled"}' ;;
    payment-declined) gt_reply 201 '{"id":"pay_ex_2","status":"failed"}' ;;
  esac
}
EOF
  out=$(printf 'listed\n' | GT_NOW=$T eng 1)
  assert_contains "$out" "Verdict: does not hold" "verdict"
  assert_contains "$out" "Fallback TRIGGERED: Treat any payment whose status is failed" "fallback"
  assert_eq observed "$(col 1.2 5)" "1.2 outcome"
}

test_refused_input_is_inconclusive() {
  local out
  setup_proj
  out=$(GT_PRACTICE_FAIL='payment-declined=404:not_found' GT_NOW=$T eng 1 </dev/null)
  assert_contains "$out" "Verdict: inconclusive" "verdict"
  assert_not_contains "$out" "does not hold" "never a no"
  assert_not_contains "$out" "Fallback TRIGGERED" "no fallback"
  assert_eq inconclusive "$(col 1.2 5)" "1.2 outcome"
  case $(col 1.2 6) in "unexpected refusal: HTTP 404 not_found"*) ;; *) fail "1.2 answer [$(col 1.2 6)]" ;; esac
  assert_eq inconclusive "$(col 1.3 5)" "1.3 asks nothing when nothing was refused"
  GT_NOW=$T eng send >/dev/null
  assert_contains "$(section '## Needs attention')" "Test 1, row 1.2 is inconclusive: unexpected refusal: HTTP 404 not_found" "needs attention"
  no_curl
}

test_webhook_waits_then_holds() {
  local out
  setup_proj
  printf 'listed\n' | GT_NOW=$T eng 1 >/dev/null
  out=$(printf 'not yet\n' | GT_NOW=$T eng 2)
  assert_contains "$out" "Waiting: the payment.settled delivery" "waiting"
  out=$(GT_NOW=$T eng status)
  assert_contains "$out" "waiting until Dec 11 09:40 EST (the payment.settled delivery, limit Dec 11 09:40 EST)" "status"
  out=$(printf 'yes\nvalid\n' | GT_NOW=$((T + 6)) eng 2)
  assert_contains "$out" "Verdict: holds" "verdict"
  assert_eq delivered "$(col 2.2 6)" "2.2 answer"
  no_curl
}

test_webhook_limit_records_observation_and_carries_on() {
  local out at
  setup_proj
  rm "$GTT_DIR/tests/03-card-form.sh"
  printf 'listed\n' | GT_NOW=$T eng 1 >/dev/null
  for at in 0 6 12 18 24; do
    printf 'not yet\n' | GT_NOW=$((T + at)) eng 2 >/dev/null
  done
  out=$(printf 'not yet\n' | GT_NOW=$((T + 31)) eng 2)
  assert_contains "$out" "Limit reached for 2.2" "limit"
  assert_eq observed "$(col 2.2 5)" "2.2 outcome"
  assert_eq "not delivered 30 minutes after the test event was sent" "$(col 2.2 6)" "2.2 answer"
  assert_eq inconclusive "$(col 2.3 5)" "2.3 outcome"
  assert_contains "$out" "Verdict: does not hold" "verdict"
  assert_contains "$out" "Fallback TRIGGERED: Poll GET /api/v1/webhook-events" "fallback"
  GT_NOW=$((T + 31)) eng send >/dev/null
  assert_contains "$(section '## Fallbacks triggered')" "**Test 2**" "fallbacks"
  assert_not_contains "$(cat "$(state)/results.md")" "PARTIAL" "nothing is open"
  no_curl
}

test_late_yes_asks_for_the_delivery_time() {
  local out
  setup_proj
  printf 'listed\n' | GT_NOW=$T eng 1 >/dev/null
  printf 'not yet\n' | GT_NOW=$T eng 2 >/dev/null
  out=$(printf 'yes\n2026-12-11 09:41\nvalid\n' | GT_NOW=$((T + 2820)) eng 2)
  assert_contains "$out" "What date and time does the receiver log show" "asks for the time"
  assert_eq "delivered at 2026-12-11 14:41 UTC" "$(col 2.2 6)" "2.2 answer"
  assert_contains "$(col 2.2 7)" "after the limit; checked 47 h 0 min after start, limit 30 min" "2.2 detail"
  assert_contains "$out" "Verdict: does not hold: payment.settled arrived after the 30-minute limit" "verdict"
  GT_NOW=$((T + 2820)) eng send >/dev/null
  assert_contains "$(section '## Needs attention')" "Test 2, row 2.2 was checked after its wait limit (checked 47 h 0 min after start, limit 30 min)" "needs attention"
  out=$(printf 'y\nyes\n2026-12-11 09:40\nvalid\n' | GT_NOW=$((T + 2880)) eng redo 2 2.2)
  assert_contains "$out" "Verdict: holds" "an event time inside the limit"
}

test_late_yes_after_a_stop_before_the_question_never_holds() {
  local out rc
  setup_proj
  printf 'listed\n' | GT_NOW=$T eng 1 >/dev/null
  GT_NOW=$T eng 2 </dev/null >/dev/null && rc=0 || rc=$?
  assert_eq "3|observed|" "$rc|$(col 2.1 5)|$(col 2.2 5)" "stopped after 2.1"
  out=$(printf 'yes\ncannot tell\nvalid\n' | GT_NOW=$((T + 2880)) eng 2)
  assert_contains "$out" "What date and time does the receiver log show" "asks for the time"
  assert_eq "delivered, time not known" "$(col 2.2 6)" "2.2 answer"
  assert_contains "$(col 2.2 7)" "checked 48 h 0 min after start, limit 30 min" "2.2 detail"
  assert_contains "$out" "Verdict: inconclusive" "verdict"
  assert_not_contains "$out" "Verdict: holds" "never holds"
}

test_trigger_reply_without_an_id_waits_for_nothing() {
  local out
  setup_proj
  cat >> "$GTT_DIR/tests/02-webhook-delivery.sh" <<'EOF'
practice_reply() { gt_reply 202 '{}'; }
EOF
  printf 'listed\n' | GT_NOW=$T eng 1 >/dev/null
  out=$(GT_NOW=$T eng 2 </dev/null)
  assert_eq "HTTP 202" "$(col 2.1 6)" "2.1 answer"
  assert_eq inconclusive "$(col 2.2 5)" "2.2 outcome"
  assert_not_contains "$out" "Did the receiver get" "nothing to ask about"
}

test_yes_after_a_redo_past_the_limit_never_holds() {
  local out
  setup_proj
  printf 'listed\n' | GT_NOW=$T eng 1 >/dev/null
  printf 'not yet\n' | GT_NOW=$T eng 2 >/dev/null
  printf 'not yet\n' | GT_NOW=$((T + 31)) eng 2 >/dev/null
  out=$(printf 'y\nyes\ncannot tell\nvalid\n' | GT_NOW=$((T + 2820)) eng redo 2 2.2)
  assert_eq "delivered, time not known" "$(col 2.2 6)" "2.2 answer"
  assert_contains "$(col 2.2 7)" "checked 47 h 0 min after start, limit 30 min" "2.2 detail"
  assert_not_contains "$out" "Verdict: holds" "never holds"
  out=$(printf 'y\nyes\ncannot tell\nvalid\n' | GT_NOW=$((T + 2880)) eng redo 2 2.2)
  assert_contains "$(col 2.2 7)" "checked 48 h 0 min after start, limit 30 min" "2.2 detail after a second redo"
  assert_not_contains "$out" "Verdict: holds" "never holds after a second redo"
  GT_NOW=$((T + 2880)) eng send >/dev/null
  assert_not_contains "$(section '## Summary' | grep '^| 2 |')" "| holds |" "summary"
  assert_contains "$(section '## Needs attention')" "Test 2, row 2.2 was checked after its wait limit" "needs attention"
}

test_early_send_is_partial() {
  local first
  setup_proj
  printf 'listed\n' | GT_NOW=$T eng 1 >/dev/null
  printf 'not yet\n' | GT_NOW=$T eng 2 >/dev/null
  GT_NOW=$T eng send >/dev/null
  first=$(sed -n 3p "$(state)/results.md")
  assert_contains "$first" "PARTIAL RESULTS" "top of the file"
  assert_contains "$(cat "$(state)/results.md")" "2.2 waiting until" "waiting row"
  assert_contains "$(cat "$(state)/results.md")" "2.3 not run" "not run row"
}

test_card_form_page_practice_holds() {
  local out
  setup_proj
  gtt_page_start GT_NOW=$T -- --practice 3 || fail "no page address: $(cat page-run.out)"
  gtt_http GET "$GTT_URL" > /dev/null
  assert_contains "$(cat http.body)" "Example Pay's embedded card form" "the example's component page"
  assert_contains "$(cat http.body)" '"session": "xpcs_practice0001"' "the practice session value"
  assert_eq 200 "$(gtt_page_post answers '{"answers":{"3.2":"yes","3.3":"a declined message inside the form","3.4":"no","3.5":"no","3.6":"no"}}')" "answers"
  gtt_page_wait || fail "engine: $(cat page-run.out)"
  out=$(cat page-run.out)
  assert_contains "$out" "PRACTICE PAGE: a stand-in takes the place of the component" "practice"
  assert_contains "$out" "Verdict: holds" "verdict"
  assert_eq "HTTP 201 | fs_ex_1 open" "$(col 3.1 6)" "the session row"
  assert_not_contains "$(cat "$(state)/calls.log")" xpcs_practice0001 "the session value is redacted from the call log"
  no_curl
}

test_card_form_separate_window_triggers_the_fallback() {
  local out
  setup_proj
  gtt_page_start GT_NOW=$T -- --practice 3 || fail "no page address"
  gtt_page_post answers '{"answers":{"3.2":"yes","3.3":"a declined message inside the form","3.4":"yes","3.5":"no","3.6":"no"}}' > /dev/null
  gtt_page_wait || fail "engine"
  out=$(cat page-run.out)
  assert_contains "$out" "Verdict: does not hold" "verdict"
  assert_contains "$out" "Fallback TRIGGERED: Send the buyer to the hosted payment page" "fallback"
}

test_card_form_box_over_the_page_is_not_a_separate_window() {
  local out
  setup_proj
  gtt_page_start GT_NOW=$T -- --practice 3 || fail "no page address"
  gtt_page_post answers '{"answers":{"3.2":"yes","3.3":"a declined message inside the form","3.4":"no","3.5":"yes","3.6":"no"}}' > /dev/null
  gtt_page_wait || fail "engine"
  out=$(cat page-run.out)
  assert_contains "$out" "Verdict: holds" "a box over the page does not break the assumption: $out"
  assert_contains "$out" "a box over the page: yes" "but the verdict says it opened"
}

test_card_form_that_left_the_page_records_where_and_does_not_hold() {
  local out
  setup_proj
  gtt_page_start GT_NOW=$T GT_PAGE_GRACE=1 -- --practice 3 || fail "no page address"
  tok=$(gtt_page_token)
  gtt_page_post event '{"kind":"draft","answers":{"3.2":"yes"}}' "$tok" > /dev/null
  gtt_page_post event '{"kind":"left","to":"https://checkout.payments.example/verify"}' "$tok" > /dev/null
  gtt_page_post event '{"kind":"closed"}' "$tok" > /dev/null
  gtt_page_wait || fail "engine"
  out=$(cat page-run.out)
  assert_eq "observed|yes, the page went to https://checkout.payments.example/verify" "$(col 3.6 5)|$(col 3.6 6)" "the left: row says where"
  assert_eq "inconclusive|the page went to another address before the answers were sent|answer on the page: yes" \
    "$(col 3.2 5)|$(col 3.2 6)|$(col 3.2 7)" "the rest are inconclusive"
  assert_contains "$out" "Verdict: does not hold" "verdict: $out"
  assert_contains "$out" "Fallback TRIGGERED" "fallback"
}

test_redo_names_webhook_dependent() {
  local out
  setup_proj
  printf 'listed\n' | GT_NOW=$T eng 1 >/dev/null
  printf 'not yet\n' | GT_NOW=$T eng 2 >/dev/null
  out=$(printf 'y\nlisted\n' | GT_NOW=$((T + 60)) eng redo 1 1.1)
  assert_contains "$out" "gt redo 2 2.1" "dependent row"
  assert_contains "$(GT_NOW=$((T + 60)) eng status)" "2.1 is stale" "status"
}

# The committed file is the real runner's output: the examples run in real mode against a curl
# shim with a fixed clock and fixed answers. GTT_REGENERATE=1 rewrites the file.
example_curl_shim() {
  mkdir -p bin
  cat > bin/curl <<'SHIM'
#!/bin/bash
cfg=$(cat)
out="" method="" url="" prev=""
for a in "$@"; do
  case $prev in -o) out=$a ;; -X) method=$a ;; esac
  prev=$a url=$a
done
code=404 body='{"error":{"code":"not_found","message":"No such route."}}'
case "$method $url" in
  "POST "*/api/v1/payments)
    case $cfg in
      *xpm_decline*)
        if [ -n "${GTT_BAD_METHOD:-}" ]; then
          code=400 body='{"error":{"code":"invalid_input","message":"the method field is required"}}'
        else
          code=402 body='{"error":{"code":"payment_refused","message":"The payment method was refused."}}'
        fi
        ;;
      *) code=201 body='{"id":"pay_ex_1","status":"settled"}' ;;
    esac
    ;;
  "POST "*/api/v1/webhook-tests) code=202 body='{"id":"wev_ex_1","status":"queued"}' ;;
  "POST "*/api/v1/form-sessions) code=201 body='{"id":"fs_ex_1","status":"open","client_secret":"xpcs_exampleSession01"}' ;;
esac
printf '%s' "$body" > "$out"
printf '%s' "$code"
SHIM
  chmod +x bin/curl
  export PATH="$PWD/bin:$PATH"
}

example_run() {
  local cred=xp_test_exampleKey0123456 st
  gtt_install proj/gt >/dev/null
  gtt_suite_from "$EXAMPLES"
  cp -R "$EXAMPLES/pages" "$GTT_DIR/pages"
  example_curl_shim
  st=$HOME/.guided-testing/example-pay
  mkdir -p "$st"
  chmod 700 "$st"
  printf 'r20261211144000-4821\n' > "$st/run-tag"
  # 14:40 UTC: test 1; the first decline attempt leaves out a required field.
  GTT_BAD_METHOD=1 GT_NOW=$T gtt_engine_cred "$cred" 1 < /dev/null > /dev/null || return 1
  # 14:42: the person redoes row 1.2 and sees the attempt in the dashboard.
  printf 'y\nlisted\n' | GT_NOW=$((T + 120)) gtt_engine_cred "$cred" redo 1 1.2 > /dev/null || return 1
  # 14:50 to 15:21: test 2; the webhook never arrives, and the last check is past the 30-minute limit.
  printf 'not yet\n' | GT_NOW=$((T + 600)) gtt_engine_cred "$cred" 2 > /dev/null || return 1
  printf 'not yet\n' | GT_NOW=$((T + 960)) gtt_engine_cred "$cred" 2 > /dev/null || return 1
  printf 'not yet\n' | GT_NOW=$((T + 1380)) gtt_engine_cred "$cred" 2 > /dev/null || return 1
  printf 'not yet\n' | GT_NOW=$((T + 2460)) gtt_engine_cred "$cred" 2 > /dev/null || return 1
  # 15:21:30: test 3; the person pastes the publishable key, uses the card form and sends the page.
  printf 'xp_pub_test_example0001\n' > page.in
  GTT_CRED=$cred gtt_page_start GT_NOW=$((T + 2490)) -- 3 || return 1
  tok=$(gtt_page_token)
  gtt_page_post event '{"kind":"loaded"}' "$tok" > /dev/null
  gtt_page_post answers '{"answers":{"3.2":"yes","3.3":"a declined message inside the form","3.4":"no","3.5":"no","3.6":"no"}}' "$tok" > /dev/null
  gtt_page_wait > /dev/null || return 1
  GT_NOW=$((T + 2520)) gtt_engine_cred "$cred" note "The receiver log has no payment.settled for wev_ex_1 at 15:21 UTC; a test request to the receiver by hand was answered." > /dev/null || return 1
  GT_NOW=$((T + 2580)) gtt_engine_cred "$cred" send > /dev/null || return 1
  EXAMPLE_RESULTS=$st/results.md
}

test_results_example_matches_engine_layout() {
  example_run || fail "the example run failed"
  if [ -n "${GTT_REGENERATE:-}" ]; then cp "$EXAMPLE_RESULTS" "$EXAMPLES/results-example.md"; fi
  diff "$EXAMPLES/results-example.md" "$EXAMPLE_RESULTS" > example.diff || fail "results-example.md differs from the runner's output (rerun with GTT_REGENERATE=1 to update it): $(cat example.diff)"
}

test_results_example_shows_each_case() {
  local f
  f=$(cat "$EXAMPLES/results-example.md")
  assert_contains "$f" "- Verdict: **holds**" "a confirmed assumption"
  assert_contains "$f" "**TRIGGERED**" "a triggered fallback"
  assert_contains "$f" "Earlier values:" "history"
  assert_contains "$f" "unexpected refusal: HTTP 400 invalid_input: the method field is required" "an unexpected refusal"
  assert_contains "$f" "| inconclusive |" "an inconclusive answer"
  assert_contains "$f" "limit reached: waited" "a wait that reached its limit"
  assert_not_contains "$f" "PRACTICE" "a real run"
  assert_not_contains "$f" "PARTIAL" "nothing open"
}

test_examples_pass_shellcheck() {
  command -v shellcheck >/dev/null 2>&1 || return 0
  shellcheck -s bash "$EXAMPLES"/service.sh "$EXAMPLES"/tests/*.sh
}

test_examples_use_only_the_fictional_service() {
  local hosts h prefixes
  hosts=$(grep -rhoE 'https?://[^/" )]+' "$EXAMPLES" | sed -E 's#https?://##' | sort -u)
  for h in $hosts; do
    case $h in *.example) ;; *) fail "host [$h] is not on a .example domain" ;; esac
  done
  prefixes=$(grep -rhoE '(^|[^A-Za-z0-9])xp[a-z]*_[a-z]*_?' "$EXAMPLES" | sed -E 's/^[^x]//' | sort -u)
  for h in $prefixes; do
    case $h in xp_ | xp_test_ | xp_live_ | xp_prod_ | xp_pub_ | xpwh_ | xpcs_ | xpcs_practice | xpm_ok | xpm_decline | xpm_) ;; *) fail "name [$h] is outside the fictional vocabulary" ;; esac
  done
  if grep -rniE 'stripe|(^|[^a-z])(sk|pk|rk)_(test|live)|whsec_|acct_' "$EXAMPLES" > leaked.txt; then fail "a real name is in the examples: $(cat leaked.txt)"; fi
}
