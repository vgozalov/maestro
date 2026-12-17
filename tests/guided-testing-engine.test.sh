# shellcheck shell=bash
# The guided-testing runner in practice mode: install, check, rows, waits and their limits,
# redo and staleness, refusals, results.md, and the seam real mode goes through.

SKILL_DIR="$REPO_ROOT/skills/guided-testing"
# shellcheck source=/dev/null
source "$REPO_ROOT/tests/guided-testing-helpers.sh"

T=1797000000
# Terminal times are local with the zone name, files stay UTC: a fixed zone that is not UTC.
export TZ=America/New_York

fx_service() {
  cat > "$GTT_DIR/service.sh" <<'EOF'
# shellcheck shell=bash
# shellcheck disable=SC2034
GT_SERVICE_NAME="Example Pay sandbox"
GT_SUITE="example-pay"
GT_BASE_URL="https://sandbox.payments.example"
GT_CREDENTIAL_LABEL="the sandbox secret key (it starts with xp_test_)"
GT_CREDENTIAL_HELP="Dashboard, Developers, API keys, with Test mode on"
GT_CREDENTIAL_TEST_PATTERNS="xp_test_*"
GT_CREDENTIAL_LIVE_PATTERNS="xp_live_* xp_prod_*"
GT_AUTH="bearer"
GT_CONTENT_TYPE="application/json"
GT_IDEMPOTENCY_HEADER="Idempotency-Key"
GT_SECRET_PATTERNS=('xp_(test|live)_[A-Za-z0-9]{6,}' 'xpwh_[A-Za-z0-9]{6,}')
GT_SUMMARY_JQ='[.id, .status] | map(select(. != null) | tostring) | join(" ")'
GT_ERROR_JQ='.error.code // empty'
GT_MESSAGE_JQ='.error.message // empty'
EOF
}

# fx_test FILE: the header fields, then the rest of the test file from stdin.
fx_test() {
  {
    printf '%s\n' 'TEST_TITLE="Fixture question?"' 'TEST_ASSUMPTION="Fixture assumption."' \
      'TEST_SPEC_REF="fixture spec, section 1"' 'TEST_FALLBACK="Use the fixture fallback."' \
      'TEST_DOCS="https://docs.payments.example/api/payments (checked 2026-12-16)"' 'TEST_MINUTES=1'
    cat
  } > "$GTT_DIR/tests/$1"
}

setup_proj() {
  gtt_install proj/gt >/dev/null
  fx_service
}

state() { printf '%s' "$HOME/.guided-testing/example-pay-practice"; }
reset_state() { rm -rf "$(state)"; }
eng() { gtt_engine --practice "$@"; }

# col ROW N: column N of ROW's current line in rows.tsv
col() { gtt_rows | awk -F '\t' -v r="$1" -v c="$2" '$4 == r { v = $c } END { print v }'; }
results() { cat "$(state)/results.md"; }
section() { awk -v h="$1" '$0 == h { on = 1; next } on && /^## / { exit } on' "$(state)/results.md"; }

fx_wait_test() {
  fx_test 01-wait.sh <<'EOF'
TEST_ROWS=("1.1|first|First value|" "1.2|second|Seen?|")
step_first() { gt_record 1.1 observed "one"; }
step_second() {
  gt_limit 60
  gt_ask_yes_no "Seen?"
  if [ "$GT_ANSWER" = yes ]; then gt_record 1.2 observed yes; else gt_wait 1.2 10 "x" "not seen after 60 minutes"; fi
}
test_verdict() { gt_verdict holds "seen"; }
EOF
}

fx_pay_test() {
  fx_test 01-pay.sh <<EOF
TEST_ROWS=("1.1|pay|Payment refusal|")
step_pay() { gt_call ${1:---expect-refusal 402:payment_refused} pay POST /api/v1/payments '{}'; gt_record_reply 1.1; }
test_verdict() { gt_verdict does-not-hold "refused"; }
EOF
}

test_install_copies_runner_and_keeps_user_files() {
  local out rc f expected got
  gtt_install proj/guided-tests > install.out
  assert_contains "$(cat install.out)" "runner version 1" "first install"
  printf '# edited\n' >> "$GTT_DIR/service.sh"
  printf 'x\n' > "$GTT_DIR/tests/01-x.sh"
  cp "$GTT_DIR/service.sh" saved-service.sh
  gtt_install proj/guided-tests > install.out
  assert_contains "$(cat install.out)" "runner version 1" "second install"
  for f in "$SKILL_DIR"/runner/*; do
    cmp -s "$f" "$GTT_DIR/${f##*/}" || fail "${f##*/} differs from the skill's runner"
  done
  expected=$({ (cd "$SKILL_DIR/runner" && ls); printf 'service.sh\ntests\n'; } | sort)
  got=$(cd "$GTT_DIR" && ls | sort)
  assert_eq "$expected" "$got" "installed folder"
  cmp -s saved-service.sh "$GTT_DIR/service.sh" || fail "service.sh was replaced"
  assert_eq x "$(cat "$GTT_DIR/tests/01-x.sh")" "user test kept"
  out=$(bash "$SKILL_DIR/scripts/install-runner.sh" 2>&1) && rc=0 || rc=$?
  assert_eq 2 "$rc" "no argument"
  assert_contains "$out" "usage:" "usage line"
  out=$(bash "$SKILL_DIR/scripts/install-runner.sh" "$SKILL_DIR/runner" 2>&1) && rc=0 || rc=$?
  assert_eq 2 "$rc" "own runner folder"
}

test_install_into_path_with_spaces() {
  local out rc
  gtt_install "my proj/guided tests" >/dev/null
  export HOME="$PWD/my home"
  mkdir -p "$HOME"
  out=$(gtt_engine --practice status) && rc=0 || rc=$?
  assert_eq 0 "$rc" "status exit: $out"
  [ -d "$HOME/.guided-testing" ] || fail "no state folder under a HOME with spaces"
}

test_check_reports_missing_fields() {
  local out rc
  setup_proj
  cat > "$GTT_DIR/tests/01-x.sh" <<'EOF'
TEST_TITLE="t"
TEST_ASSUMPTION="a"
TEST_SPEC_REF="s"
TEST_DOCS="d"
TEST_ROWS=("3.1|a|Q|" "1.2|a|Q|9.9")
step_a() { :; }
test_verdict() { gt_verdict holds "x"; }
EOF
  out=$(eng check) && rc=0 || rc=$?
  assert_eq 1 "$rc" "check exit"
  assert_contains "$out" "TEST_FALLBACK" "missing field"
  assert_contains "$out" "3.1" "row of another test"
  assert_contains "$out" "9.9" "unknown dependency"
}

test_record_appends_rows_with_seq_and_timestamp() {
  local line saved
  setup_proj
  fx_test 01-one.sh <<'EOF'
TEST_ROWS=("1.1|one|One|")
step_one() { gt_record 1.1 observed "value"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  GT_NOW=$T eng 1 >/dev/null
  assert_eq '#guided-testing rows v1' "$(gtt_rows | sed -n 1p)" "header"
  line=$(gtt_rows | sed -n 2p)
  assert_eq 12 "$(printf '%s\n' "$line" | awk -F '\t' '{ print NF }')" "fields"
  assert_eq 1 "$(printf '%s\n' "$line" | cut -f1)" "seq"
  saved=$(printf '%s\n' "$line" | cut -f2)
  printf '%s\n' "$saved" | grep -Eq '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$' || fail "saved_at [$saved]"
  assert_eq 2026-12-11T14:40:00Z "$saved" "saved_at from GT_NOW"
}

test_answer_with_tab_and_pipe_stays_one_row() {
  setup_proj
  fx_test 01-text.sh <<'EOF'
TEST_ROWS=("1.1|text|Text|")
step_text() { gt_ask_text "Type it"; gt_record 1.1 observed "$GT_ANSWER"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  printf 'a\tb | c\n' | eng 1 >/dev/null
  assert_eq 2 "$(gtt_rows | wc -l | tr -d ' ')" "one row line"
  assert_eq 12 "$(gtt_rows | sed -n 2p | awk -F '\t' '{ print NF }')" "fields"
  eng send >/dev/null
  assert_contains "$(grep '^| 1.1 |' "$(state)/results.md")" 'a b \| c' "markdown row"
}

test_state_is_derived_from_rows() {
  local out
  setup_proj
  fx_wait_test
  printf 'n\n' | GT_NOW=$T eng 1 >/dev/null
  out=$(GT_NOW=$T eng status)
  assert_contains "$out" "waiting until" "status"
  assert_not_contains "$out" "done" "status"
  GT_NOW=$T eng send >/dev/null
  assert_contains "$(section '## Summary')" "| waiting | open until settled |" "summary row"
}

test_wait_resumes_when_due() {
  local out first second before
  setup_proj
  fx_wait_test
  out=$(printf 'n\n' | GT_NOW=$T eng 1)
  first=$(printf '%s\n' "$out" | grep 'Waiting:')
  [ -n "$first" ] || fail "no Waiting line: $out"
  before=$(gtt_rows | wc -l)
  out=$(GT_NOW=$((T + 5)) eng 1 </dev/null)
  second=$(printf '%s\n' "$out" | grep 'Waiting:')
  assert_eq "$first" "$second" "same waiting line"
  assert_eq "$before" "$(gtt_rows | wc -l)" "no new row before due"
  out=$(printf 'y\n' | GT_NOW=$((T + 11)) eng 1)
  assert_eq observed "$(col 1.2 5)" "1.2 outcome"
  assert_contains "$out" "Already done" "step 1 skipped"
  assert_eq 1 "$(col 1.1 1)" "1.1 seq unchanged"
}

test_terminal_times_are_local_and_files_utc() {
  local out
  setup_proj
  fx_wait_test
  out=$(printf 'n\n' | GT_NOW=$T eng 1)
  assert_contains "$out" "until Dec 11 09:40 EST (limit Dec 11 09:41 EST)" "Waiting line"
  assert_contains "$out" "Next: gt 1 after Dec 11 09:40 EST" "Next line"
  assert_contains "$(GT_NOW=$T eng status)" "waiting until Dec 11 09:40 EST (x, limit Dec 11 09:41 EST)" "status"
  assert_contains "$(GT_NOW=$T TZ=Asia/Tokyo eng status)" "waiting until Dec 11 23:40 JST" "another zone"
  assert_contains "$(GT_NOW=$T LC_ALL=fr_FR.UTF-8 TZ=Asia/Tokyo eng status)" "waiting until Dec 11 23:40 JST" "English month names"
  GT_NOW=$T eng send >/dev/null
  assert_contains "$(results)" "1.2 waiting until Dec 11 14:40 UTC (limit Dec 11 14:41 UTC)" "results file"
  assert_not_contains "$(results)" "EST" "no local time in the results file"
  assert_eq 2026-12-11T14:40:00Z "$(col 1.1 2)" "saved row"
}

test_now_runs_a_waiting_step_before_it_is_due() {
  setup_proj
  fx_wait_test
  printf 'n\n' | GT_NOW=$T eng 1 >/dev/null
  printf 'n\n' | GT_NOW=$((T + 2)) eng 1 --now >/dev/null
  assert_eq 2 "$(gtt_rows | awk -F '\t' '$5 == "waiting"' | wc -l | tr -d ' ')" "two waiting lines"
  assert_eq $((T + 60)) "$(col 1.2 10)" "deadline kept"
}

test_wait_requires_a_limit() {
  local call out rc
  setup_proj
  for call in 'gt_wait 1.2 10 "x" "y"' 'gt_limit 0; gt_wait 1.2 10 "x" "y"' 'gt_limit 10; gt_wait 1.2 20 "x" "y"' \
    'gt_limit 60; gt_wait 1.2 10 "x" ""' 'gt_limit 60; gt_wait 1.2 10 60 "x" "y"' 'gt_limit 60; gt_wait --since 1.1 1.2 10 "x" "y"' \
    'gt_limit 20161; gt_wait 1.2 10 "x" "y"' 'gt_limit 1x; gt_wait 1.2 10 "x" "y"'; do
    reset_state
    fx_test 01-w.sh <<EOF
TEST_ROWS=("1.1|first|First|" "1.2|second|Second|")
step_first() { gt_record 1.1 observed one; }
step_second() { $call; }
test_verdict() { gt_verdict holds "ok"; }
EOF
    out=$(GT_NOW=$T eng 1) && rc=0 || rc=$?
    assert_eq 1 "$rc" "exit for [$call]"
    case $out in *gt_wait* | *gt_limit*) ;; *) fail "message for [$call]: $out" ;; esac
    if gtt_rows | awk -F '\t' '$5 == "waiting"' | grep -q .; then fail "waiting line for [$call]"; fi
  done
}

test_wait_limit_is_measured_from_the_start() {
  local out at
  setup_proj
  fx_test 01-w.sh <<'EOF'
TEST_ROWS=("1.1|w|Settled?|" "1.2|after|After|")
step_w() {
  gt_limit 30
  gt_ask_choice "Settled?" yes "not yet"
  if [ "$GT_ANSWER" = yes ]; then gt_record 1.1 observed settled; else gt_wait 1.1 10 "the thing to settle" "not settled 30 minutes after it started"; fi
}
step_after() { gt_record 1.2 observed after; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  for at in 0 11 22; do
    printf 'not yet\n' | GT_NOW=$((T + at)) eng 1 >/dev/null
  done
  gtt_rows | awk -F '\t' '$5 == "waiting"' > waits
  assert_eq 3 "$(wc -l < waits | tr -d ' ')" "three waiting lines"
  assert_eq "$((T + 30))" "$(cut -f10 waits | sort -u)" "deadline"
  assert_eq "$T" "$(cut -f11 waits | sort -u)" "started"
  assert_eq "$((T + 30))" "$(sed -n 3p waits | cut -f8)" "last due is capped"
  out=$(printf 'not yet\n' | GT_NOW=$((T + 31)) eng 1)
  assert_eq observed "$(col 1.1 5)" "outcome at the limit"
  assert_eq "not settled 30 minutes after it started" "$(col 1.1 6)" "AT_LIMIT answer"
  case $(col 1.1 7) in "limit reached: waited 0 h 31 min"*) ;; *) fail "detail [$(col 1.1 7)]" ;; esac
  assert_eq observed "$(col 1.2 5)" "next step ran"
  assert_contains "$out" "Verdict:" "test finished"
  if gtt_rows | awk -F '\t' '$5 == "inconclusive"' | grep -q .; then fail "inconclusive row"; fi
}

test_wait_limit_counts_from_since_row() {
  local rc
  setup_proj
  fx_test 01-s.sh <<'EOF'
TEST_ROWS=("1.1|one|Sent|" "1.2|two|Arrived?|1.1")
step_one() { gt_record 1.1 observed sent; }
step_two() { gt_limit --since 1.1 30; gt_call probe GET /api/v1/webhook-events; gt_wait 1.2 10 "the event" "not arrived"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  GT_PRACTICE_FAIL='probe=none' GT_NOW=$T eng 1 >/dev/null && rc=0 || rc=$?
  assert_eq 3 "$rc" "stopped at the probe"
  GT_NOW=$((T + 20)) eng 1 >/dev/null
  assert_eq waiting "$(col 1.2 5)" "waiting"
  assert_eq "$((T + 30))" "$(col 1.2 10)" "deadline from 1.1"
}

test_redo_restarts_the_wait_clock() {
  local t2=$((T + 100))
  setup_proj
  fx_test 01-r.sh <<'EOF'
TEST_ROWS=("1.1|w|Settled?|")
step_w() { gt_limit 30; gt_wait 1.1 10 "the thing" "not settled"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  GT_NOW=$T eng 1 >/dev/null
  GT_NOW=$((T + 31)) eng 1 >/dev/null
  assert_eq observed "$(col 1.1 5)" "limit reached"
  printf 'y\n' | GT_NOW=$t2 eng redo 1 1.1 >/dev/null
  assert_eq waiting "$(col 1.1 5)" "waiting again"
  assert_eq "$((t2 + 30))" "$(col 1.1 10)" "new deadline"
}

fx_late_test() {
  fx_test 01-late.sh <<'EOF'
TEST_ROWS=("1.1|seen|Delivered?|")
step_seen() {
  gt_limit 30
  if gt_past_limit; then echo PAST_LIMIT=1; else echo PAST_LIMIT=0; fi
  gt_ask_choice "Delivered?" yes "not yet"
  if [ "$GT_ANSWER" = yes ]; then gt_record 1.1 observed seen; else gt_wait 1.1 10 "x" "not seen"; fi
}
test_verdict() { gt_verdict holds "ok"; }
EOF
}

test_check_after_the_limit_is_marked() {
  local out
  setup_proj
  fx_late_test
  printf 'not yet\n' | GT_NOW=$T eng 1 >/dev/null
  out=$(printf 'yes\n' | GT_NOW=$((T + 2820)) eng 1)
  assert_contains "$out" "PAST_LIMIT=1" "late flag"
  assert_eq observed "$(col 1.1 5)" "outcome"
  assert_eq seen "$(col 1.1 6)" "answer"
  assert_eq "checked 47 h 0 min after start, limit 30 min" "$(col 1.1 7)" "late marker"
  GT_NOW=$((T + 2820)) eng send >/dev/null
  assert_contains "$(section '## Needs attention')" "checked after its wait limit" "listed"

  reset_state
  printf 'not yet\n' | GT_NOW=$T eng 1 >/dev/null
  out=$(printf 'yes\n' | GT_NOW=$((T + 20)) eng 1)
  assert_contains "$out" "PAST_LIMIT=0" "in time"
  assert_eq - "$(col 1.1 7)" "no marker in time"
  GT_NOW=$((T + 20)) eng send >/dev/null
  assert_not_contains "$(section '## Needs attention')" "checked after its wait limit" "not listed"

  reset_state
  printf 'not yet\n' | GT_NOW=$T eng 1 >/dev/null
  printf 'not yet\n' | GT_NOW=$((T + 40)) eng 1 >/dev/null
  case $(col 1.1 7) in "limit reached: "*) ;; *) fail "at-limit detail [$(col 1.1 7)]" ;; esac
  assert_not_contains "$(col 1.1 7)" "checked " "no second marker"
}

test_redo_keeps_history_and_reruns_step() {
  setup_proj
  fx_test 01-h.sh <<'EOF'
TEST_ROWS=("1.1|ask|Value|")
step_ask() { gt_ask_text "Value?"; gt_record 1.1 observed "$GT_ANSWER"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  printf 'old value\n' | eng 1 >/dev/null
  printf 'y\nnew value\n' | eng redo 1 1.1 >/dev/null
  gtt_rows | awk -F '\t' '$4 == "1.1" { print $1, $5, $6 }' > lines
  assert_eq "1 observed old value
2 discarded -
3 observed new value" "$(cat lines)" "history"
  eng send >/dev/null
  assert_contains "$(results)" "Earlier values:" "earlier values"
  assert_contains "$(results)" "| 1.1 | observed | old value |" "old answer"
}

fx_dep_tests() {
  fx_test 01-a.sh <<'EOF'
TEST_ROWS=("1.1|a|Value|" "1.2|b|Copy|1.1")
step_a() { gt_ask_text "Value?"; gt_record 1.1 observed "$GT_ANSWER"; }
step_b() { gt_record 1.2 observed "copy $(gt_answer 1.1)"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  fx_test 02-b.sh <<'EOF'
TEST_ROWS=("2.1|c|Copy|1.1")
step_c() { gt_record 2.1 observed "copy $(gt_answer 1.1)"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
}

test_redo_names_dependents() {
  local out
  setup_proj
  fx_dep_tests
  printf 'a\n' | eng 1 >/dev/null
  eng 2 >/dev/null
  out=$(printf 'n\n' | eng redo 1 1.1)
  assert_contains "$out" '1.2 observed "copy a"' "dependent row in test 1"
  assert_contains "$out" "gt redo 2 2.1" "dependent row in test 2"
  assert_eq observed "$(col 1.1 5)" "nothing changed on no"
}

test_stale_copy_is_flagged_within_one_second() {
  local out
  setup_proj
  fx_dep_tests
  export GT_NOW=$T
  printf 'a\n' | eng 1 >/dev/null
  eng 2 >/dev/null
  printf 'y\nb\n' | eng redo 1 1.1 >/dev/null
  out=$(eng status)
  assert_contains "$out" "2.1 is stale" "status"
  assert_contains "$out" "Next: gt redo 2 2.1" "next"
  eng send >/dev/null
  assert_contains "$(section '## Needs attention')" "row 2.1 is stale" "needs attention"
  assert_contains "$(section '## Summary')" "| 2 | Fixture assumption. | fixture spec, section 1 | holds (stale) |" "verdict cell"
}

test_no_answer_records_nothing_from_running_step() {
  local out rc
  setup_proj
  fx_test 01-n.sh <<'EOF'
TEST_ROWS=("1.1|first|First|" "1.2|second|Before the call|" "1.3|second|The call|")
step_first() { gt_record 1.1 observed one; }
step_second() { gt_record 1.2 observed two; gt_call second POST /api/v1/payments '{}'; gt_record_reply 1.3; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  out=$(GT_PRACTICE_FAIL='second=none' eng 1) && rc=0 || rc=$?
  assert_eq 3 "$rc" "exit"
  assert_contains "$out" "gt 1" "rerun hint"
  assert_eq observed "$(col 1.1 5)" "step 1 kept"
  assert_eq "" "$(col 1.2 5)" "step 2 dropped"
  [ ! -e "$(state)/run/pending.tsv" ] || fail "pending.tsv left behind"
  eng 1 >/dev/null
  assert_eq observed "$(col 1.3 5)" "rerun completes"
}

test_refused_input_never_reads_as_no() {
  local out
  setup_proj
  fx_test 01-r.sh <<'EOF'
TEST_ROWS=("1.1|create|Create|")
step_create() { gt_call create POST /api/v1/payments '{}'; gt_record_reply 1.1; }
test_verdict() { gt_verdict does-not-hold "refused"; }
EOF
  out=$(GT_PRACTICE_FAIL='create=400:invalid_input' eng 1)
  assert_eq inconclusive "$(col 1.1 5)" "outcome"
  case $(col 1.1 6) in "unexpected refusal: HTTP 400 invalid_input"*) ;; *) fail "answer [$(col 1.1 6)]" ;; esac
  assert_contains "$out" "is not a no" "verdict"
  assert_not_contains "$out" "Fallback TRIGGERED" "no fallback"
}

test_unexpected_refusal_is_inconclusive_with_what_was_received() {
  local out
  setup_proj
  fx_pay_test
  out=$(GT_PRACTICE_FAIL='pay=404:not_found:no such payment' eng 1)
  assert_eq inconclusive "$(col 1.1 5)" "outcome"
  assert_eq "unexpected refusal: HTTP 404 not_found: no such payment" "$(col 1.1 6)" "answer"
  assert_contains "$(col 1.1 7)" "does not answer the question" "detail"
  assert_not_contains "$out" "Verdict: does not hold" "verdict"
  eng send >/dev/null
  assert_contains "$(section '## Needs attention')" "Test 1, row 1.1 is inconclusive: unexpected refusal: HTTP 404 not_found: no such payment" "listed"
  reset_state
  GT_PRACTICE_FAIL='pay=404:not_found' eng 1 >/dev/null
  assert_eq "unexpected refusal: HTTP 404 not_found: practice refusal" "$(col 1.1 6)" "default message"
}

test_expected_refusal_matches_status_and_code_only() {
  setup_proj
  fx_pay_test
  GT_PRACTICE_FAIL='pay=402:payment_refused:any wording at all' eng 1 >/dev/null
  assert_eq observed "$(col 1.1 5)" "match"
  assert_eq "refused: HTTP 402 payment_refused" "$(col 1.1 6)" "answer"
  reset_state
  GT_PRACTICE_FAIL='pay=402:other_code' eng 1 >/dev/null
  assert_eq inconclusive "$(col 1.1 5)" "code differs"
  reset_state
  fx_pay_test "--expect-refusal 402"
  GT_PRACTICE_FAIL='pay=402:other_code' eng 1 >/dev/null
  assert_eq observed "$(col 1.1 5)" "status only"
  reset_state
  fx_pay_test
  cat >> "$GTT_DIR/tests/01-pay.sh" <<'EOF'
practice_reply() { gt_reply 402 "{\"error\":{\"code\":\"payment_refused\",\"message\":\"wording $GT_NOW\"}}"; }
EOF
  GT_NOW=$T eng 1 >/dev/null
  assert_eq "observed|refused: HTTP 402 payment_refused" "$(col 1.1 5)|$(col 1.1 6)" "first wording"
  reset_state
  GT_NOW=$((T + 7)) eng 1 >/dev/null
  assert_eq "observed|refused: HTTP 402 payment_refused" "$(col 1.1 5)|$(col 1.1 6)" "second wording"
}

test_real_mode_calls_the_seam_as_specified() {
  local log="$PWD/seam.log" calls
  setup_proj
  cat > "$GTT_DIR/credential.sh" <<EOF
gt_cred_load() { GT_CREDENTIAL=fake_credential_1; printf 'load %s\n' "\$1" >> "$log"; }
gt_transport() {
  printf 'transport %s %s %s %s\n' "\$1" "\$2" "\$3" "\$5" >> "$log"
  printf '{"id":"x","echo":"fake_credential_1"}' > "\$6"
  printf '201'
}
gt_redact_credential() {
  local line
  while IFS= read -r line || [ -n "\$line" ]; do printf '%s\n' "\${line//fake_credential_1/REDACTED}"; done
}
EOF
  fx_test 01-real.sh <<'EOF'
TEST_ROWS=("1.1|pay|Payment|")
step_pay() { gt_call --form --idem pay pay POST /api/v1/payments 'amount_cents=1000'; gt_record_reply 1.1 "$(cat "$GT_REPLY")"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  gtt_engine setup >/dev/null
  gtt_engine 1 >/dev/null
  assert_contains "$(cat "$log")" "load setup" "setup loads"
  assert_contains "$(cat "$log")" "load 1" "test loads"
  assert_eq 1 "$(grep -c '^transport ' "$log")" "one transport call"
  case $(grep '^transport ' "$log") in
    "transport POST https://sandbox.payments.example/api/v1/payments 1 r"*"-t1-pay-1") ;;
    *) fail "transport line [$(grep '^transport ' "$log")]" ;;
  esac
  calls=$(cat "$HOME/.guided-testing/example-pay/calls.log")
  assert_contains "$calls" "HTTP 201" "call log"
  assert_contains "$calls" "REDACTED" "redacted reply"
  assert_not_contains "$calls$(gtt_rows)" "fake_credential_1" "credential stored"
}

test_secret_answer_refused() {
  local out rc
  setup_proj
  fx_test 01-t.sh <<'EOF'
TEST_ROWS=("1.1|t|Text|")
step_t() { gt_ask_text "Type it"; gt_record 1.1 observed "$GT_ANSWER"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  out=$(printf 'xp_test_abcdefgh\nfine\n' | eng 1)
  assert_contains "$out" "not kept" "refused"
  assert_not_contains "$out" "abcdefgh" "not echoed"
  assert_eq fine "$(col 1.1 6)" "answer"
  assert_not_contains "$(gtt_rows)" "abcdefgh" "rows"
  out=$(eng note xp_live_abcdefgh) && rc=0 || rc=$?
  assert_eq 1 "$rc" "note exit"
  assert_not_contains "$(cat "$(state)/notes.tsv")" "abcdefgh" "notes"
  reset_state
  out=$(printf -- '-----BEGIN RSA PRIVATE KEY-----\nfine\n' | eng 1)
  assert_contains "$out" "not kept" "private key refused"
  assert_eq fine "$(col 1.1 6)" "answer after private key"
}

test_send_writes_results_file() {
  local n last=0 marker header
  setup_proj
  fx_test 01-d.sh <<'EOF'
TEST_ROWS=("1.1|d|Value|")
step_d() { gt_record 1.1 observed "seen"; }
test_verdict() { gt_verdict does-not-hold "it did not hold"; }
EOF
  eng 1 >/dev/null
  eng send >/dev/null
  for marker in '# Guided test results:' '**PRACTICE RUN' '## Summary' '## Fallbacks triggered' '**Test 1**' \
    '## Needs attention' '## Test 1.' '## Notes'; do
    n=$(grep -nF -- "$marker" "$(state)/results.md" | head -1 | cut -d: -f1)
    [ -n "$n" ] || fail "missing [$marker]"
    [ "$n" -gt "$last" ] || fail "[$marker] out of order"
    last=$n
  done
  assert_contains "$(section '## Summary')" "**TRIGGERED**" "summary"
  header=$(awk '/^## Summary/ { exit } /^- / { sub(/:.*/, ""); print }' "$(state)/results.md")
  assert_eq "- Built
- Run tag
- Rows up to
- Tests" "$header" "header lines"
}

test_send_with_open_rows_is_marked_partial() {
  local out
  setup_proj
  fx_test 01-a.sh <<'EOF'
TEST_ROWS=("1.1|a|A|")
step_a() { gt_record 1.1 observed a; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  fx_test 02-b.sh <<'EOF'
TEST_ROWS=("2.1|a|A|" "2.2|w|Settled?|" "2.3|c|C|")
step_a() { gt_record 2.1 observed a; }
step_w() { gt_limit 60; gt_ask_yes_no "Settled?"; if [ "$GT_ANSWER" = yes ]; then gt_record 2.2 observed yes; else gt_wait 2.2 10 "x" "no"; fi; }
step_c() { gt_record 2.3 observed c; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  GT_NOW=$T eng 1 >/dev/null
  printf 'n\n' | GT_NOW=$T eng 2 >/dev/null
  out=$(GT_NOW=$T eng send)
  assert_contains "$out" "Partial" "send output"
  case $(sed -n 3p "$(state)/results.md") in '**PARTIAL RESULTS'*) ;; *) fail "line 3 [$(sed -n 3p "$(state)/results.md")]" ;; esac
  assert_contains "$(results)" "- Test 2: 2.2 waiting until" "open row"
  assert_contains "$(results)" "2.3 not run" "not run row"
  printf 'y\n' | GT_NOW=$((T + 11)) eng 2 >/dev/null
  GT_NOW=$((T + 11)) eng send >/dev/null
  assert_not_contains "$(results)" "PARTIAL" "final"
}

test_status_flags_results_older_than_newest_row() {
  local out
  setup_proj
  fx_test 01-a.sh <<'EOF'
TEST_ROWS=("1.1|a|A|")
step_a() { gt_record 1.1 observed a; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  fx_test 02-b.sh <<'EOF'
TEST_ROWS=("2.1|a|A|")
step_a() { gt_record 2.1 observed a; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  eng 1 >/dev/null
  eng send >/dev/null
  eng 2 >/dev/null
  out=$(eng status)
  assert_contains "$out" "results.md is older than the newest saved row" "after a run"
  assert_contains "$out" "Run: gt send" "command"
  eng send >/dev/null
  assert_not_contains "$(eng status)" "results.md is older" "after send"
  eng note hello >/dev/null
  assert_contains "$(eng status)" "results.md is older" "after a note"
}

test_verdict_evidence_rows_limit_the_downgrade() {
  local out
  setup_proj
  fx_test 01-e.sh <<'EOF'
TEST_ROWS=("1.1|a|A|" "1.2|b|B|")
step_a() { gt_record 1.1 observed a; }
step_b() { gt_record 1.2 inconclusive "unclear"; }
test_verdict() { gt_verdict does-not-hold "no" 1.1; }
EOF
  out=$(eng 1)
  assert_contains "$out" "Verdict: does not hold" "evidence 1.1 only"
  reset_state
  sed -i.bak 's/"no" 1.1;/"no";/' "$GTT_DIR/tests/01-e.sh"
  rm -f "$GTT_DIR/tests/01-e.sh.bak"
  out=$(eng 1)
  assert_contains "$out" "Verdict: inconclusive" "all rows"
}

test_send_refuses_file_with_secret() {
  local out rc
  setup_proj
  fx_test 01-a.sh <<'EOF'
TEST_ROWS=("1.1|a|A|")
step_a() { gt_record 1.1 observed a; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  eng 1 >/dev/null
  printf '99\t2026-12-16T14:20:00Z\t-\t-----BEGIN RSA PRIVATE KEY-----\n' >> "$(state)/notes.tsv"
  out=$(eng send) && rc=0 || rc=$?
  assert_eq 1 "$rc" "send exit"
  [ ! -e "$(state)/results.md" ] || fail "results.md kept"
  assert_contains "$out" "gt scrub" "hint"
  eng scrub >/dev/null
  out=$(eng send) && rc=0 || rc=$?
  assert_eq 0 "$rc" "send after scrub: $out"
}

test_practice_never_calls_curl() {
  local out
  setup_proj
  gtt_curl_shim forbid
  fx_pay_test
  out=$(eng 1)
  [ ! -e curl.called ] || fail "curl was called"
  assert_contains "$out" "practice cannot show that a request is valid" "banner"
}

test_idempotency_key_changes_after_redo_not_after_stop() {
  local keys
  setup_proj
  fx_test 01-i.sh <<'EOF'
TEST_ROWS=("1.1|create|Create|")
step_create() { gt_call --idem create create POST /api/v1/payments '{}'; gt_record_reply 1.1; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  GT_PRACTICE_FAIL='create=500' eng 1 >/dev/null || true
  eng 1 >/dev/null
  keys=$(grep '^> Idempotency-Key: ' "$(state)/calls.log")
  assert_eq 2 "$(printf '%s\n' "$keys" | wc -l | tr -d ' ')" "two calls"
  assert_eq 1 "$(printf '%s\n' "$keys" | sort -u | wc -l | tr -d ' ')" "same key"
  case $keys in *-t1-create-1) ;; *) fail "first key [$keys]" ;; esac
  printf 'y\n' | eng redo 1 >/dev/null
  case $(grep '^> Idempotency-Key: ' "$(state)/calls.log" | tail -1) in *-t1-create-2) ;; *) fail "key after redo" ;; esac
}

fx_since_test() {
  fx_test 01-since.sh <<'EOF'
TEST_ROWS=("1.1|send|Sent|" "1.2|ctx|Context|" "1.3|seen|Delivered?|1.1 1.2" "1.4|after|Uses 1.3|1.3")
step_send() { gt_ask_text "Sent what?"; gt_record 1.1 observed "$GT_ANSWER"; }
step_ctx() { gt_record 1.2 observed ctx; }
step_seen() {
  gt_limit --since 1.1 30
  if gt_past_limit; then echo PAST_LIMIT=1; else echo PAST_LIMIT=0; fi
  gt_ask_choice "Delivered?" yes "not yet"
  if [ "$GT_ANSWER" = yes ]; then gt_record 1.3 observed seen; else gt_wait 1.3 10 "x" "not seen"; fi
}
step_after() { gt_record 1.4 observed "after $(gt_answer 1.3)"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
}

# 1.1 sent at T, 1.3 waited and reached its limit at T + 40.
fx_since_past_limit() {
  setup_proj
  fx_since_test
  printf 'e1\nnot yet\n' | GT_NOW=$T eng 1 >/dev/null
  printf 'not yet\n' | GT_NOW=$((T + 40)) eng 1 >/dev/null
  case $(col 1.3 7) in "limit reached: "*) ;; *) fail "limit not reached [$(col 1.3 7)]" ;; esac
}

test_redo_of_a_late_wait_keeps_its_start_and_limit() {
  local out
  fx_since_past_limit
  out=$(printf 'y\nyes\n' | GT_NOW=$((T + 2820)) eng redo 1 1.3)
  assert_contains "$out" "PAST_LIMIT=1" "late after one redo"
  assert_eq seen "$(col 1.3 6)" "answer"
  assert_eq "checked 47 h 0 min after start, limit 30 min" "$(col 1.3 7)" "late marker after one redo"
  out=$(printf 'y\nyes\n' | GT_NOW=$((T + 2880)) eng redo 1 1.3)
  assert_contains "$out" "PAST_LIMIT=1" "late after two redos"
  assert_eq "checked 48 h 0 min after start, limit 30 min" "$(col 1.3 7)" "late marker after two redos"
  out=$(printf 'y\nnot yet\n' | GT_NOW=$((T + 2940)) eng redo 1 1.3)
  assert_eq observed "$(col 1.3 5)" "a not yet past the limit records the limit"
  case $(col 1.3 7) in "limit reached: waited 49 h 0 min since"*) ;; *) fail "limit from the old start [$(col 1.3 7)]" ;; esac
}

test_late_wait_survives_a_stop_after_the_redo() {
  local out rc
  fx_since_past_limit
  printf 'y\n' | GT_NOW=$((T + 2820)) eng redo 1 1.3 >/dev/null && rc=0 || rc=$?
  assert_eq 3 "$rc" "stopped before the answer"
  assert_eq discarded "$(col 1.3 5)" "discarded"
  out=$(printf 'yes\n' | GT_NOW=$((T + 2820)) eng 1)
  assert_contains "$out" "PAST_LIMIT=1" "late after the stop"
  assert_eq "checked 47 h 0 min after start, limit 30 min" "$(col 1.3 7)" "late marker after the stop"
}

test_wait_discarded_as_a_dependent_keeps_its_start() {
  local out
  fx_since_past_limit
  out=$(printf 'y\nyes\n' | GT_NOW=$((T + 2820)) eng redo 1 1.2)
  assert_contains "$out" "PAST_LIMIT=1" "late when discarded with 1.2"
  assert_eq "checked 47 h 0 min after start, limit 30 min" "$(col 1.3 7)" "late marker"
  assert_eq "after seen" "$(col 1.4 6)" "the row that uses the wait row"
}

test_redo_of_the_starting_step_gives_a_fresh_wait() {
  local out t2=$((T + 2820)) rc
  fx_since_past_limit
  out=$(printf 'y\ne2\nnot yet\n' | GT_NOW=$t2 eng redo 1 1.1)
  assert_contains "$out" "PAST_LIMIT=0" "fresh after a new start"
  assert_eq waiting "$(col 1.3 5)" "waiting again"
  assert_eq "$((t2 + 30))" "$(col 1.3 10)" "new deadline"
  printf 'yes\n' | GT_NOW=$((t2 + 10)) eng 1 >/dev/null
  assert_eq seen "$(col 1.3 6)" "answered"
  assert_eq - "$(col 1.3 7)" "in time after the new start"

  printf 'y\n' | GT_NOW=$((t2 + 100)) eng redo 1 1.1 >/dev/null && rc=0 || rc=$?
  assert_eq 3 "$rc" "stopped before the new start"
  out=$(printf 'e3\nyes\n' | GT_NOW=$((t2 + 200)) eng 1)
  assert_contains "$out" "PAST_LIMIT=0" "fresh after a stop"
  assert_eq - "$(col 1.3 7)" "no marker"
}

test_idempotency_key_changes_when_any_row_of_the_step_was_discarded() {
  setup_proj
  fx_test 01-i.sh <<'EOF'
TEST_ROWS=("1.1|create|Created?|" "1.2|create|Reply|")
step_create() { gt_call --idem create create POST /api/v1/payments '{}'; gt_record_reply 1.2; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  eng 1 >/dev/null
  printf 'y\n' | eng redo 1 >/dev/null
  assert_eq 2 "$(grep '^> Idempotency-Key: ' "$(state)/calls.log" | sort -u | wc -l | tr -d ' ')" "a new key after the redo"
}

test_idempotency_key_changes_when_a_dependency_changed_after_a_stop() {
  local keys
  setup_proj
  fx_test 01-d.sh <<'EOF'
TEST_ROWS=("1.1|a|Value|" "1.2|b|Created|1.1")
step_a() { gt_ask_text "Value?"; gt_record 1.1 observed "$GT_ANSWER"; }
step_b() { gt_call --idem b create POST /api/v1/payments "{\"v\":\"$(gt_answer 1.1)\"}"; gt_record_reply 1.2; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  fx_test 02-d.sh <<'EOF'
TEST_ROWS=("2.1|c|Created|1.1")
step_c() { gt_call --idem c create POST /api/v1/payments "{\"v\":\"$(gt_answer 1.1)\"}"; gt_record_reply 2.1; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  printf 'a\n' | GT_PRACTICE_FAIL='create=500' eng 1 >/dev/null || true
  GT_PRACTICE_FAIL='create=500' eng 2 >/dev/null || true
  printf 'y\nb\n' | eng redo 1 1.1 >/dev/null
  eng 2 >/dev/null
  keys=$(grep '^> Idempotency-Key: ' "$(state)/calls.log")
  assert_eq 4 "$(printf '%s\n' "$keys" | sort -u | wc -l | tr -d ' ')" "a new key once the value used changed"
}

# A limited step that asks, then answers when the fixture moves the clock: the answer is late when
# it is saved after the limit, whenever the step started.
fx_timed_test() {
  fx_test 01-timed.sh <<EOF
TEST_ROWS=("1.1|send|Sent|" "1.2|seen|Delivered within 30 minutes?|1.1")
step_send() { gt_record 1.1 observed sent; }
step_seen() {
  gt_limit --since 1.1 30
  gt_ask_choice "Delivered?" yes "not yet"
  ${1:-}
  if [ "\$GT_ANSWER" = "not yet" ]; then gt_wait 1.2 10 "x" "not seen"; return; fi
  ${2:-gt_record 1.2 observed delivered}
}
test_verdict() { gt_verdict holds "delivered within 30 minutes"; }
EOF
}

test_answer_saved_after_the_limit_is_late_with_no_earlier_wait() {
  local out rc
  setup_proj
  fx_timed_test
  GT_NOW=$T eng 1 </dev/null >/dev/null && rc=0 || rc=$?
  assert_eq 3 "$rc" "stopped at the question"
  assert_eq observed "$(col 1.1 5)" "1.1 saved"
  out=$(printf 'yes\n' | GT_NOW=$((T + 2880)) eng 1)
  assert_eq delivered "$(col 1.2 6)" "answer"
  assert_eq "checked 48 h 0 min after start, limit 30 min" "$(col 1.2 7)" "late marker"
  assert_eq late "$(col 1.2 12)" "timing"
  assert_contains "$out" "Verdict: inconclusive" "verdict: $out"
  assert_contains "$out" "row 1.2 was not shown to be within its limit, so this is not a yes" "reason"
}

test_answer_saved_after_the_limit_is_late_when_the_prompt_sat_open() {
  local out
  setup_proj
  fx_timed_test 'GT_NOW=$((GT_NOW + 2880))'
  out=$(printf 'yes\n' | GT_NOW=$T eng 1)
  assert_eq late "$(col 1.2 12)" "timing"
  assert_eq "checked 48 h 0 min after start, limit 30 min" "$(col 1.2 7)" "late marker"
  assert_contains "$out" "Verdict: inconclusive" "verdict: $out"
  reset_state
  fx_timed_test
  out=$(printf 'yes\n' | GT_NOW=$T eng 1)
  assert_eq in-time "$(col 1.2 12)" "timing in time"
  assert_eq - "$(col 1.2 7)" "no marker in time"
  assert_contains "$out" "Verdict: holds" "verdict in time"
}

test_late_answer_with_an_event_time_inside_the_limit_holds() {
  local out
  setup_proj
  fx_timed_test 'gt_past_limit && echo PAST_LIMIT=1' 'gt_ask_time 1.2 "When?"; gt_record 1.2 observed "delivered at $GT_ANSWER"'
  GT_NOW=$T eng 1 </dev/null >/dev/null || true
  out=$(printf 'yes\n2026-12-11 9:40\n2026-12-12 09:40\nsoon\n2026-12-11 09:40\n' | GT_NOW=$((T + 2880)) eng 1)
  assert_contains "$out" "PAST_LIMIT=1" "past the limit when asked"
  assert_contains "$out" "YYYY-MM-DD HH:MM" "format hint"
  assert_contains "$out" "in the future" "future time refused"
  assert_eq "delivered at 2026-12-11 14:40 UTC" "$(col 1.2 6)" "answer in UTC"
  assert_eq event-in-time "$(col 1.2 12)" "timing"
  assert_eq "event at Dec 11 14:40 UTC, inside the limit; checked 48 h 0 min after start, limit 30 min" "$(col 1.2 7)" "detail"
  assert_contains "$out" "Verdict: holds" "verdict: $out"
  printf 'y\nyes\n2026-12-11 14:41 UTC\n' | GT_NOW=$((T + 2900)) eng redo 1 1.2 >/dev/null
  assert_eq event-late "$(col 1.2 12)" "timing after the limit"
  assert_contains "$(col 1.2 7)" "event at Dec 11 14:41 UTC, after the limit" "detail after the limit"
  assert_contains "$(GT_NOW=$((T + 2900)) eng 1)" "Verdict: inconclusive" "an event after the limit is not a yes"
  printf 'y\nyes\n2026-12-11T14:39:00Z\n' | GT_NOW=$((T + 2900)) eng redo 1 1.2 >/dev/null
  assert_eq event-early "$(col 1.2 12)" "an event before the start"
  printf 'y\nyes\ncannot tell\n' | GT_NOW=$((T + 2900)) eng redo 1 1.2 >/dev/null
  assert_eq "delivered at cannot tell|late" "$(col 1.2 6)|$(col 1.2 12)" "no time given"
}

fx_event_time_test() {
  fx_test 01-ev.sh <<EOF
TEST_ROWS=("1.1|a|Sent|" "1.2|b|Seen|" "1.3|b|Listed|")
step_a() { gt_record 1.1 observed sent; }
step_b() { gt_limit 30; $1; }
test_verdict() { gt_verdict holds "ok"; }
EOF
}

test_event_time_belongs_to_the_row_it_names() {
  local out rc
  setup_proj
  fx_event_time_test 'gt_ask_time 1.2 "When?"; gt_record 1.3 observed other'
  out=$(printf '2026-12-11 14:41 UTC\n' | GT_NOW=$((T + 60)) eng 1) && rc=0 || rc=$?
  assert_eq 1 "$rc" "exit: $out"
  assert_contains "$out" "gt_ask_time 1.2: 1.3 was saved before 1.2" "message"
  assert_eq "" "$(col 1.3 5)" "nothing saved"
  reset_state
  fx_event_time_test 'gt_ask_time 1.2 "When?"; gt_record 1.2 observed one; gt_record 1.3 observed two'
  out=$(printf '2026-12-11 14:41 UTC\n' | GT_NOW=$((T + 60)) eng 1)
  assert_eq "event-in-time|in-time" "$(col 1.2 12)|$(col 1.3 12)" "the second row has no event time"
}

test_event_time_must_name_a_row_of_the_step() {
  local out rc
  setup_proj
  fx_event_time_test 'gt_ask_time 1.1 "When?"; gt_record 1.2 observed one'
  out=$(printf '2026-12-11 14:41 UTC\n' | GT_NOW=$((T + 60)) eng 1) && rc=0 || rc=$?
  assert_eq 1 "$rc" "exit: $out"
  assert_contains "$out" "gt_ask_time 1.1: the row is not a row of the running step b" "other step's row"
  assert_eq "" "$(col 1.2 5)" "nothing saved"
  reset_state
  fx_event_time_test 'gt_ask_time "When?"; gt_record 1.2 observed one'
  out=$(GT_NOW=$((T + 60)) eng 1 </dev/null) && rc=0 || rc=$?
  assert_eq 1 "$rc" "old form: $out"
  assert_contains "$out" "gt_ask_time ROW Q" "old form message"
}

test_event_time_must_be_used_before_the_step_ends() {
  local out rc
  setup_proj
  fx_event_time_test 'gt_ask_time 1.2 "When?"; gt_say done'
  out=$(printf '2026-12-11 14:41 UTC\n' | GT_NOW=$((T + 60)) eng 1) && rc=0 || rc=$?
  assert_eq 1 "$rc" "exit: $out"
  assert_contains "$out" "step b ended without saving 1.2" "message"
  assert_eq "" "$(col 1.2 5)" "nothing saved"
  reset_state
  fx_event_time_test 'gt_ask_time 1.2 "When?"; gt_ask_time 1.3 "And?"; gt_record 1.3 observed one'
  out=$(printf '2026-12-11 14:41 UTC\n2026-12-11 14:42 UTC\n' | GT_NOW=$((T + 60)) eng 1) && rc=0 || rc=$?
  assert_eq 1 "$rc" "two pending: $out"
  assert_contains "$out" "the time asked for 1.2 was not used" "second ask"
}

test_a_wait_clears_the_event_time_and_reply_rows_take_it() {
  local out
  setup_proj
  fx_event_time_test 'gt_ask_time 1.2 "When?"; gt_wait 1.3 10 x y; gt_record 1.2 observed one'
  out=$(printf '2026-12-11 14:41 UTC\n' | GT_NOW=$((T + 60)) eng 1)
  assert_eq in-time "$(col 1.2 12)" "no stale time after a wait: $out"
  reset_state
  fx_event_time_test 'gt_call create POST /api/v1/payments "{}"; gt_ask_time 1.2 "When?"; gt_record_reply 1.2'
  out=$(printf '2026-12-11 14:41 UTC\n' | GT_NOW=$((T + 60)) eng 1)
  assert_eq event-in-time "$(col 1.2 12)" "gt_record_reply uses it: $out"
}

test_limit_must_come_before_the_question() {
  local out rc
  setup_proj
  fx_test 01-l.sh <<'EOF'
TEST_ROWS=("1.1|w|Seen?|")
step_w() { gt_ask_yes_no "Seen?"; gt_limit 30; gt_wait 1.1 10 "x" "not seen"; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  out=$(printf 'n\n' | GT_NOW=$T eng 1) && rc=0 || rc=$?
  assert_eq 1 "$rc" "exit: $out"
  assert_contains "$out" "gt_limit comes before the step's first question" "message"
  assert_eq "" "$(col 1.1 5)" "nothing recorded"
}

test_check_finds_a_wait_without_a_limit() {
  local out rc
  setup_proj
  fx_test 01-l.sh <<'EOF'
TEST_ROWS=("1.1|w|Seen?|")
step_w() {
  gt_ask_yes_no "Seen?"
  if [ "$GT_ANSWER" = yes ]; then gt_record 1.1 observed yes; else gt_wait 1.1 10 "x" "not seen"; fi
}
test_verdict() { gt_verdict holds "ok"; }
EOF
  out=$(eng check) && rc=0 || rc=$?
  assert_eq 1 "$rc" "check exit"
  assert_contains "$out" "step_w calls gt_wait without gt_limit" "message"
}

test_holds_resting_on_an_inconclusive_row_is_inconclusive() {
  local out
  setup_proj
  fx_test 01-e.sh <<'EOF'
TEST_ROWS=("1.1|a|A|" "1.2|b|B|")
step_a() { gt_record 1.1 observed a; }
step_b() { gt_record 1.2 inconclusive "unclear"; }
test_verdict() { gt_verdict holds "yes" ${EVIDENCE:-}; }
EOF
  out=$(eng 1)
  assert_contains "$out" "Verdict: inconclusive: yes (row 1.2 is inconclusive, so this is not a yes)" "all rows"
  reset_state
  out=$(EVIDENCE=1.1 eng 1)
  assert_contains "$out" "Verdict: holds" "evidence 1.1 only"
}

test_redirect_is_named_and_not_retried() {
  local out rc
  setup_proj
  fx_pay_test
  out=$(GT_PRACTICE_FAIL='pay=302' eng 1) && rc=0 || rc=$?
  assert_eq 3 "$rc" "exit"
  assert_contains "$out" "The service redirected pay (HTTP 302)" "message"
  assert_contains "$out" "Tell the agent" "who acts"
  assert_not_contains "$out" "Run gt 1 again" "no rerun hint"
}

test_times_ignore_a_file_named_like_the_clock() {
  setup_proj
  fx_wait_test
  touch -t 200101010000 "$T" "$((T + 10))" "$((T + 60))"
  printf 'n\n' | GT_NOW=$T eng 1 >/dev/null
  assert_eq 2026-12-11T14:40:00Z "$(col 1.1 2)" "saved time"
  assert_contains "$(GT_NOW=$T eng status)" "waiting until Dec 11 09:40 EST" "terminal time"
}

test_check_warns_about_a_post_without_an_idempotency_key() {
  local out rc
  setup_proj
  fx_test 01-p.sh <<'EOF'
TEST_ROWS=("1.1|a|A|" "1.2|b|B|")
step_a() {
  gt_call create POST /api/v1/payments \
    '{"amount_cents":1000}'
  gt_record_reply 1.1
}
step_b() { gt_call --idem b create POST /api/v1/payments '{}'; gt_call list GET /api/v1/payments; gt_record_reply 1.2; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  out=$(eng check) && rc=0 || rc=$?
  assert_eq 0 "$rc" "a warning does not fail check: $out"
  assert_contains "$out" "step_a sends a POST without --idem" "warning"
  assert_not_contains "$out" "step_b" "a POST with --idem"
}

test_check_rejects_tracing_in_test_files_and_service() {
  local line out rc
  setup_proj
  for line in 'set -x' 'set -o xtrace' 'set -v' '  set -eux' 'step_a() { set -o verbose; gt_record 1.1 observed a; }'; do
    fx_test 01-t.sh <<EOF
TEST_ROWS=("1.1|a|A|")
step_a() { gt_record 1.1 observed a; }
$line
test_verdict() { gt_verdict holds "ok"; }
EOF
    out=$(eng check) && rc=0 || rc=$?
    assert_eq 1 "$rc" "check exit for [$line]"
    assert_contains "$out" "tracing (set -x or set -v)" "message for [$line]"
  done
  fx_test 01-t.sh <<'EOF'
TEST_ROWS=("1.1|a|A|")
# never set -x here
step_a() { set +x; set -e; gt_record 1.1 observed a; }
test_verdict() { gt_verdict holds "ok"; }
EOF
  out=$(eng check) && rc=0 || rc=$?
  assert_eq 0 "$rc" "set +x, set -e and a comment pass: $out"
  printf 'set -x\n' >> "$GTT_DIR/service.sh"
  out=$(eng check) && rc=0 || rc=$?
  assert_eq 1 "$rc" "service.sh with set -x"
  assert_contains "$out" "service.sh: tracing (set -x or set -v)" "service message"
}

# The bash runner and the page server (page-server.py and page.html) are counted apart.
test_runner_stays_small() {
  local n
  n=$(cat "$SKILL_DIR"/runner/*.sh | wc -l | tr -d ' ')
  [ "$n" -le 1600 ] || fail "the bash runner is $n lines (cap 1600)"
  n=$(cat "$SKILL_DIR"/runner/page-server.py "$SKILL_DIR"/runner/page.html | wc -l | tr -d ' ')
  [ "$n" -le 638 ] || fail "the page server is $n lines (cap 638)"
}

test_runner_and_templates_pass_shellcheck() {
  command -v shellcheck >/dev/null 2>&1 || return 0
  shellcheck -x "$SKILL_DIR"/runner/*.sh "$SKILL_DIR"/templates/*.sh
}
