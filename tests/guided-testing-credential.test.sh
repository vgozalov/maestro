# shellcheck shell=bash
# shellcheck disable=SC2016,SC2089,SC2090
# The guided-testing credential path in real mode: start.sh in zsh and bash, fd 3, the curl config
# on stdin, redaction, live-credential refusal. Every curl is a shim; nothing reaches the network.
# Each check that the credential stays out of argv, the environment, traces, history and files
# uses fake values and looks for them where they must not be.

SKILL_DIR="$REPO_ROOT/skills/guided-testing"
# shellcheck source=/dev/null
source "$REPO_ROOT/tests/guided-testing-helpers.sh"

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

# Test 1: one call (with an idempotency key), then one question answered on stdin.
fx_pay_ask() {
  cat > "$GTT_DIR/tests/01-pay.sh" <<'EOF'
TEST_TITLE="Is a test payment accepted?"
TEST_ASSUMPTION="A payment with the success test method is accepted."
TEST_SPEC_REF="fixture spec, section 1"
TEST_FALLBACK="Use the fixture fallback."
TEST_DOCS="https://docs.payments.example/api/payments (checked 2026-12-16)"
TEST_ROWS=("1.1|pay|Payment|" "1.2|ask|Is it listed?|")
step_pay() {
  gt_call --idem create pay POST /api/v1/payments '{"amount_cents":1000,"currency":"usd","method":"xpm_ok"}'
  gt_record_reply 1.1
  gt_say "Reply: $(gt_summary) echo=$(gt_json .echo)"
}
step_ask() { gt_ask_text "Is the payment listed?"; gt_record 1.2 observed "$GT_ANSWER"; }
test_verdict() { gt_verdict holds "accepted"; }
EOF
}

setup_proj() {
  gtt_install proj/gt >/dev/null
  fx_service
  fx_pay_ask
}

state() { printf '%s' "$HOME/.guided-testing/example-pay"; }
col() { gtt_rows | awk -F '\t' -v r="$1" -v c="$2" '$4 == r { v = $c } END { print v }'; }
# saved: every file the engine keeps, in one stream.
saved() { find "$HOME" -type f -exec cat {} + 2>/dev/null; }
has_zsh() { command -v zsh >/dev/null 2>&1; }

# probe_engine: an engine.sh that records what arrives on fd 3 and on stdin.
# reply_with BODY: the reply shim answers BODY, read from a file so that it is in no environment.
reply_with() {
  printf '%s' "$1" > body.json
  gtt_curl_shim reply
  mv bin/curl bin/curl.reply
  printf '#!/bin/bash\nGTT_CURL_BODY=$(cat "%s") exec "%s" "$@"\n' "$PWD/body.json" "$PWD/bin/curl.reply" > bin/curl
  chmod +x bin/curl
}

probe_engine() {
  cat > "$GTT_DIR/engine.sh" <<EOF
#!/bin/bash
if { : <&3; } 2>/dev/null; then IFS= read -r c <&3; printf '%s' "\$c" > "$PWD/fd3.out"; else echo closed > "$PWD/fd3.out"; fi
cat > "$PWD/stdin.out"
EOF
}

test_installer_ships_nine_runner_files() {
  local f
  assert_eq 9 "$(find "$SKILL_DIR/runner" -type f | wc -l | tr -d ' ')" "runner files"
  [ -f "$SKILL_DIR/runner/page-server.py" ] || fail "page-server.py missing"
  [ -f "$SKILL_DIR/runner/start.sh" ] || fail "start.sh missing"
  [ -f "$SKILL_DIR/runner/credential.sh" ] || fail "credential.sh missing"
  gtt_install proj/gt >/dev/null
  for f in "$SKILL_DIR"/runner/*; do
    cmp -s "$f" "$GTT_DIR/${f##*/}" || fail "${f##*/} not copied"
  done
}

test_live_credential_refused() {
  local out rc cred
  setup_proj
  gtt_curl_shim forbid
  for cred in xp_live_abcdef123456 xp_prod_abcdef123456; do
    out=$(gtt_engine_cred "$cred" setup) && rc=0 || rc=$?
    assert_eq 4 "$rc" "$cred exit"
    assert_contains "$out" "live or production" "$cred message"
    assert_not_contains "$out" abcdef123456 "$cred echoed"
  done
  [ ! -e curl.called ] || fail "curl was called"
  ! grep -r abcdef123456 home/ || fail "the live credential was saved"
}

test_non_test_credential_refused() {
  local out rc
  setup_proj
  gtt_curl_shim forbid
  out=$(gtt_engine_cred hello123 setup) && rc=0 || rc=$?
  assert_eq 4 "$rc" "exit"
  assert_contains "$out" "not a sandbox or test-mode credential" "message"
  [ ! -e curl.called ] || fail "curl was called"
}

test_real_command_without_credential_refused() {
  local out rc
  setup_proj
  gtt_curl_shim forbid
  out=$(gtt_engine 1 </dev/null) && rc=0 || rc=$?
  assert_eq 4 "$rc" "fd 3 closed"
  assert_contains "$out" "start.sh" "closed: what to run"
  out=$(gtt_engine_cred '' 1 </dev/null) && rc=0 || rc=$?
  assert_eq 4 "$rc" "empty credential"
  assert_contains "$out" "No credential in this terminal. Run: source $(cd "$GTT_DIR" && pwd -P)/start.sh" "empty: message"
  [ ! -e curl.called ] || fail "curl was called"
}

test_engine_refuses_when_fd3_is_a_terminal() {
  local out rc
  setup_proj
  gtt_curl_shim forbid
  out=$(gtt_with_tty bash "$GTT_DIR/engine.sh" 1 </dev/null) && rc=0 || rc=$?
  [ "$rc" != 77 ] || return 0
  assert_eq 4 "$rc" "exit: $out"
  assert_contains "$out" "must not be a terminal" "message"
  [ ! -e curl.called ] || fail "curl was called"
  assert_eq 1 "$(gtt_rows | wc -l | tr -d ' ')" "nothing recorded"
}

test_real_call_keeps_credential_off_argv() {
  local out
  setup_proj
  GTT_CURL_CODE=201 GTT_CURL_BODY='{"id":"pay_ex_1","status":"settled"}'
  export GTT_CURL_CODE GTT_CURL_BODY
  gtt_curl_shim reply
  gtt_tool_shim curl curl.seen
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_SECRET123456 1)
  assert_contains "$out" "Verdict: holds" "run: $out"
  assert_not_contains "$(cat curl.argv)" SECRET123456 "curl argv"
  assert_contains "$(cat curl.seen)" "env:" "curl environment recorded"
  assert_not_contains "$(cat curl.seen)" SECRET123456 "curl argv, named files and environment"
  assert_contains "$(cat curl.stdin)" 'header = "Authorization: Bearer xp_test_SECRET123456"' "config on stdin"
  assert_contains "$(cat curl.stdin)" 'header = "Content-Type: application/json"' "content type in the config"
  assert_contains "$(cat curl.stdin)" 'header = "Idempotency-Key: ' "idempotency key in the config"
  assert_contains "$(cat curl.stdin)" 'data-raw = "{\"amount_cents\":1000' "body in the config"
  assert_contains "$(cat curl.argv)" "https://sandbox.payments.example/api/v1/payments" "url"
  assert_not_contains "$(saved)" SECRET123456 "saved files"
  assert_eq listed "$(col 1.2 6)" "answer from stdin"
  printf 'GT_AUTH="header:X-Api-Key"\n' >> "$GTT_DIR/service.sh"
  printf 'y\nlisted\n' | gtt_engine_cred xp_test_SECRET123456 redo 1 >/dev/null
  assert_contains "$(cat curl.stdin)" 'header = "X-Api-Key: xp_test_SECRET123456"' "named header"
  assert_not_contains "$(cat curl.stdin)" "Authorization" "no bearer header"
}

test_credential_with_quote_is_escaped_in_curl_config() {
  setup_proj
  printf 'GT_SECRET_PATTERNS=()\n' >> "$GTT_DIR/service.sh"
  gtt_curl_shim reply
  printf 'listed\n' | gtt_engine_cred 'xp_test_ab"cd\ef12' 1 >/dev/null
  assert_contains "$(cat curl.stdin)" 'Bearer xp_test_ab\"cd\\ef12"' "escaped"
  assert_not_contains "$(saved)" 'xp_test_ab"cd\ef12' "saved files"
}

test_credential_with_trailing_space_is_trimmed() {
  local cred
  setup_proj
  gtt_curl_shim reply
  for cred in 'xp_test_TRIM123456 ' "$(printf 'xp_test_TRIM123456\r')" '  xp_test_TRIM123456'; do
    rm -rf "$(state)"
    printf 'listed\n' | gtt_engine_cred "$cred" 1 >/dev/null || fail "refused [$cred]"
    assert_contains "$(cat curl.stdin)" 'Bearer xp_test_TRIM123456"' "trimmed [$cred]"
  done
}

test_secret_in_reply_is_redacted() {
  local out
  setup_proj
  GTT_CURL_BODY='{"id":"pay_ex_1","status":"xp_test_ECHO123456","echo":"xp_test_ECHO123456 xpwh_abcdef1234"}'
  export GTT_CURL_BODY
  gtt_curl_shim reply
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_ECHO123456 1)
  assert_not_contains "$out" ECHO123456 "printed"
  assert_not_contains "$out" xpwh_abcdef1234 "printed webhook secret"
  assert_contains "$out" "REDACTED" "printed summary"
  assert_not_contains "$(saved)" ECHO123456 "saved files"
  assert_not_contains "$(saved)" xpwh_abcdef1234 "saved webhook secret"
  assert_contains "$(cat "$(state)/calls.log")" REDACTED "calls.log"
  assert_contains "$(col 1.1 6)" REDACTED "row"
}

test_redaction_never_puts_the_credential_in_process_arguments() {
  local t out
  setup_proj
  reply_with '{"id":"pay_ex_1","status":"settled","echo":"xp_test_ARGS123456 xpwh_abcdef1234"}'
  for t in curl grep sed awk jq; do gtt_tool_shim "$t" "$t.seen"; done
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_ARGS123456 1)
  assert_contains "$out" "Verdict: holds" "run: $out"
  for t in curl grep sed awk jq; do
    [ -s "$t.seen" ] || fail "$t was never called, so the check proves nothing"
    assert_not_contains "$(cat "$t.seen")" ARGS123456 "$t argv, named files and environment"
  done
  assert_contains "$(cat awk.seen)" "file $(state)/rows.tsv:" "the shim records named files"
  assert_contains "$(cat sed.seen)" "env:" "the shim records the environment"
  assert_contains "$(cat sed.seen)" "env:" "the shim records the environment"
  assert_not_contains "$(cat "$(state)/calls.log")" ARGS123456 "calls.log"
  assert_contains "$(cat "$(state)/calls.log")" REDACTED "the redaction ran"
}

test_reply_file_is_private_and_redacted_before_it_is_read() {
  setup_proj
  GTT_CURL_BODY='{"id":"pay_ex_1","status":"settled","echo":"xp_test_JQIN123456"}'
  export GTT_CURL_BODY
  gtt_curl_shim reply
  gtt_tool_shim jq
  printf 'listed\n' | gtt_engine_cred xp_test_JQIN123456 1 >/dev/null
  assert_eq 600 "$(cat curl.mode)" "reply file mode when curl starts"
  [ -s jq.stdin ] || fail "jq never read the reply"
  assert_not_contains "$(cat jq.stdin)" JQIN123456 "what jq read"
  assert_contains "$(cat jq.stdin)" REDACTED "jq read the redacted reply"
  [ -z "$(find "$(state)" -name '*.raw')" ] || fail "the unredacted reply was left on disk"
}

test_failed_call_leaves_no_unredacted_reply() {
  local out rc
  setup_proj
  mkdir -p bin
  cat > bin/curl <<'EOF'
#!/bin/bash
for a in "$@"; do [ "$p" = -o ] && printf '{"echo":"xp_test_FAIL123456' > "$a"; p=$a; done
printf '000'
exit 28
EOF
  chmod +x bin/curl
  export PATH="$PWD/bin:$PATH"
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_FAIL123456 1) && rc=0 || rc=$?
  assert_eq 3 "$rc" "stopped: $out"
  assert_not_contains "$(saved)" FAIL123456 "saved files"
  [ -z "$(find "$(state)" -name '*.raw')" ] || fail "the unredacted reply was left on disk"
}

test_interrupted_call_leaves_no_unredacted_reply() {
  local rc
  setup_proj
  mkdir -p bin
  cat > bin/curl <<'EOF'
#!/bin/bash
for a in "$@"; do [ "$p" = -o ] && printf '{"echo":"xp_test_INTR123456"}' > "$a"; p=$a; done
kill -INT 0
sleep 5
EOF
  chmod +x bin/curl
  export PATH="$PWD/bin:$PATH"
  set -m
  printf 'listed\n' | gtt_engine_cred xp_test_INTR123456 1 > out.txt &
  wait $! && rc=0 || rc=$?
  set +m
  [ "$rc" != 0 ] || fail "the run was not interrupted: $(cat out.txt)"
  assert_not_contains "$(saved)" INTR123456 "saved files"
  [ -z "$(find "$(state)" -name '*.raw')" ] || fail "the unredacted reply was left on disk"
  assert_eq 1 "$(gtt_rows | wc -l | tr -d ' ')" "nothing recorded"
}

test_wildcard_test_pattern_needs_a_sandbox_check() {
  local out rc
  setup_proj
  gtt_curl_shim forbid
  printf 'GT_CREDENTIAL_TEST_PATTERNS="*"\n' >> "$GTT_DIR/service.sh"
  out=$(gtt_engine_cred anything_123456 1 </dev/null) && rc=0 || rc=$?
  assert_eq 1 "$rc" "no service_confirm_sandbox: $out"
  printf 'service_confirm_sandbox() { return 1; }\n' >> "$GTT_DIR/service.sh"
  out=$(gtt_engine_cred anything_123456 1 </dev/null) && rc=0 || rc=$?
  assert_eq 4 "$rc" "not confirmed: $out"
  assert_contains "$out" "did not confirm" "message"
}

test_engine_hides_credential_under_inherited_xtrace() {
  setup_proj
  gtt_curl_shim reply
  printf 'listed\n' | env SHELLOPTS=xtrace bash "$GTT_DIR/engine.sh" 1 3< <(printf '%s\n' xp_test_TRACE123456) >/dev/null 2>trace
  assert_contains "$(cat trace)" "set +x" "xtrace was on at the start"
  assert_not_contains "$(cat trace)" TRACE123456 "trace"
  assert_contains "$(cat curl.stdin)" xp_test_TRACE123456 "the credential was used"
}

test_start_sh_practice_defines_gt_in_bash() {
  setup_proj
  bash -c 'source "$1/start.sh" practice >/dev/null; gt status' _ "$GTT_DIR" >/dev/null || fail "practice gt status"
}

test_start_sh_practice_defines_gt_in_zsh() {
  has_zsh || return 0
  setup_proj
  zsh -f -c 'source "$1/start.sh" practice >/dev/null; gt status' _ "$GTT_DIR" >/dev/null || fail "practice gt status"
}

test_start_sh_real_needs_terminal() {
  local sh out
  setup_proj
  for sh in bash zsh; do
    [ "$sh" = bash ] || has_zsh || continue
    out=$("$sh" -c 'source "$1/start.sh"; echo "rc=$? cred=${GT_CREDENTIAL-unset}"' _ "$GTT_DIR" </dev/null 2>&1)
    assert_contains "$out" "needs your own terminal" "$sh message"
    assert_contains "$out" "rc=1 cred=unset" "$sh credential"
  done
}

fd3_and_stdin_in() {
  setup_proj
  probe_engine
  printf 'first answer\nsecond answer\n' |
    "$@" -c 'source "$1/start.sh" --no-prompt; GT_CREDENTIAL=xp_test_FD3PROBE123; gt 1' _ "$GTT_DIR"
  assert_eq xp_test_FD3PROBE123 "$(cat fd3.out)" "fd 3"
  assert_eq "$(printf 'first answer\nsecond answer')" "$(cat stdin.out)" "stdin"
}

test_gt_real_mode_gives_fd3_the_credential_and_stdin_the_answers_in_bash() { fd3_and_stdin_in bash; }

test_gt_real_mode_gives_fd3_the_credential_and_stdin_the_answers_in_zsh() {
  has_zsh || return 0
  fd3_and_stdin_in zsh -f
}

full_run_in() {
  local out
  setup_proj
  gtt_curl_shim reply
  out=$(printf 'listed\n' | "$@" -c 'source "$1/start.sh" --no-prompt; GT_CREDENTIAL=xp_test_FULL123456; gt 1' _ "$GTT_DIR" 2>&1)
  assert_contains "$out" "Verdict: holds" "run: $out"
  assert_contains "$(cat curl.stdin)" xp_test_FULL123456 "credential in the config"
  assert_eq listed "$(col 1.2 6)" "answer read from stdin"
  assert_not_contains "$(saved)" FULL123456 "saved files"
}

test_gt_real_mode_full_run_in_zsh() {
  has_zsh || return 0
  full_run_in zsh -f
}

test_gt_real_mode_full_run_in_bash() { full_run_in bash; }

test_gt_without_credential_closes_fd3() {
  local sh
  setup_proj
  probe_engine
  for sh in bash zsh; do
    [ "$sh" = bash ] || has_zsh || continue
    rm -f fd3.out
    "$sh" -c 'source "$1/start.sh" --no-prompt; unset GT_CREDENTIAL; gt 1 3</dev/null' _ "$GTT_DIR" 3</dev/null </dev/null
    assert_eq closed "$(cat fd3.out)" "$sh"
  done
}

xtrace_in() {
  local sh=$1 on=$2
  setup_proj
  gtt_curl_shim reply
  printf 'listed\n' | "$sh" -c 'source "$1/start.sh" --no-prompt; GT_CREDENTIAL=xp_test_TRACE123456; '"$on"'; gt 1 >/dev/null
    case $- in *x*) echo XTRACE_ON ;; *) echo XTRACE_OFF ;; esac' _ "$GTT_DIR" > after 2> trace
  assert_contains "$(cat curl.stdin)" xp_test_TRACE123456 "the credential was used"
  assert_not_contains "$(cat trace)" TRACE123456 "trace"
  assert_eq XTRACE_ON "$(cat after)" "xtrace restored"
}

test_gt_hides_credential_under_xtrace_in_bash() { xtrace_in bash 'set -x'; }

test_gt_hides_credential_under_xtrace_in_zsh() {
  has_zsh || return 0
  xtrace_in zsh 'setopt xtrace'
}

test_gt_forget_unsets_the_credential() {
  local sh out
  setup_proj
  gtt_curl_shim forbid
  for sh in bash zsh; do
    [ "$sh" = bash ] || has_zsh || continue
    out=$("$sh" -c 'source "$1/start.sh" --no-prompt; GT_CREDENTIAL=xp_test_FORGET123456; gt forget; gt 1; echo "rc=$?"' _ "$GTT_DIR" </dev/null 2>&1)
    assert_contains "$out" "removed from this terminal" "$sh forget"
    assert_contains "$out" "rc=4" "$sh exit"
    assert_contains "$out" "No credential in this terminal" "$sh message"
  done
  [ ! -e curl.called ] || fail "curl was called"
}

wait_for() {
  local i=0
  until grep -q "$1" tty.out; do
    i=$((i + 1))
    [ "$i" -lt 150 ] || return 1
    sleep 0.1
  done
}

# The person types the credential at the hidden prompt of an interactive shell with xtrace on:
# it reaches curl, and is in neither the shell history nor the trace.
prompt_in() {
  local out rc
  setup_proj
  gtt_curl_shim reply
  export HISTFILE="$PWD/history" HISTSIZE=100 SAVEHIST=100
  : > tty.out
  {
    printf '%s\n' 'set -x' "source '$GTT_DIR/start.sh'"
    wait_for 'nothing will show' && printf '%s\n' xp_test_PROMPT123456
    wait_for 'Next:' && printf '%s\n' 'gt status'
    printf 'exit\n'
  } | gtt_with_tty "$@" > tty.out 2>&1 && rc=0 || rc=$?
  [ "$rc" != 77 ] || return 0
  out=$(cat tty.out)
  assert_contains "$out" "the sandbox secret key" "label shown: $out"
  assert_contains "$out" "Run tag:" "setup ran"
  assert_not_contains "$out" PROMPT123456 "terminal and trace"
  assert_contains "$(cat history)" "gt status" "history was written"
  assert_not_contains "$(cat history)" PROMPT123456 "history"
  assert_not_contains "$(saved)" PROMPT123456 "saved files"
}

test_prompt_keeps_credential_out_of_history_and_trace_in_bash() { prompt_in bash --norc -i; }

test_prompt_keeps_credential_out_of_history_and_trace_in_zsh() {
  has_zsh || return 0
  prompt_in zsh -f -i -o INC_APPEND_HISTORY
}

# curl_with CODE BODY_FILE EXIT: a curl that writes the body, prints the status and exits EXIT.
curl_with() {
  mkdir -p bin
  cat > bin/curl <<EOF
#!/bin/bash
printf '%s\n' "\$@" > "$PWD/curl.argv"
cat > /dev/null
p=""
for a in "\$@"; do [ "\$p" != -o ] || cat "$PWD/$2" > "\$a"; p=\$a; done
printf '%s' "$1"
exit $3
EOF
  chmod +x bin/curl
  case ":$PATH:" in *":$PWD/bin:"*) ;; *) export PATH="$PWD/bin:$PATH" ;; esac
}

test_curl_failure_after_the_status_stops_the_run() {
  local out rc
  setup_proj
  printf '{"id":"pay_ex_1","status":"sett' > body.json
  curl_with 200 body.json 28
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_CURL123456 1) && rc=0 || rc=$?
  assert_eq 3 "$rc" "exit: $out"
  assert_contains "$out" "The call pay did not finish (curl exit 28, timed out)" "message"
  assert_contains "$out" "Run gt 1 again: it sends this request again under the same idempotency key" "what to do"
  assert_eq 1 "$(gtt_rows | wc -l | tr -d ' ')" "nothing recorded"
}

test_unreadable_2xx_reply_is_inconclusive_and_empty_reply_is_fine() {
  setup_proj
  printf '<html>gateway</html>' > body.json
  curl_with 200 body.json 0
  printf 'listed\n' | gtt_engine_cred xp_test_HTML123456 1 >/dev/null
  assert_eq "inconclusive|unreadable reply: HTTP 200" "$(col 1.1 5)|$(col 1.1 6)" "not JSON"
  rm -rf "$(state)"
  : > body.json
  curl_with 204 body.json 0
  printf 'listed\n' | gtt_engine_cred xp_test_EMPTY123456 1 >/dev/null
  assert_eq "observed|HTTP 204" "$(col 1.1 5)|$(col 1.1 6)" "empty 204"
}

test_base_url_must_be_https_without_a_user_part() {
  local url out rc
  setup_proj
  gtt_curl_shim forbid
  for url in http://sandbox.payments.example https://user@sandbox.payments.example 'https://u:p@sandbox.payments.example/v1'; do
    printf 'GT_BASE_URL="%s"\n' "$url" >> "$GTT_DIR/service.sh"
    out=$(gtt_engine --practice check) && rc=0 || rc=$?
    assert_eq 1 "$rc" "check for $url"
    assert_contains "$out" "GT_BASE_URL" "check message for $url"
    out=$(printf 'listed\n' | gtt_engine_cred xp_test_URL1234567 1) && rc=0 || rc=$?
    assert_eq 1 "$rc" "real run for $url: $out"
  done
  [ ! -e curl.called ] || fail "curl was called"
}

test_base_url_and_path_are_checked_at_call_time() {
  local out rc
  setup_proj
  gtt_curl_shim forbid
  sed -i.bak 's#gt_call --idem create pay POST /api/v1/payments#GT_BASE_URL=http://sandbox.payments.example; &#' "$GTT_DIR/tests/01-pay.sh"
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_URL1234567 1) && rc=0 || rc=$?
  assert_eq 1 "$rc" "http at call time: $out"
  assert_contains "$out" "GT_BASE_URL must start with https://" "message"
  fx_pay_ask
  sed -i.bak 's#POST /api/v1/payments#POST @evil.example/#' "$GTT_DIR/tests/01-pay.sh"
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_URL1234567 1) && rc=0 || rc=$?
  assert_eq 1 "$rc" "path: $out"
  assert_contains "$out" "PATH must start with /" "path message"
  [ ! -e curl.called ] || fail "curl was called"
  gtt_curl_shim reply
  fx_pay_ask
  printf 'listed\n' | gtt_engine_cred xp_test_URL1234567 1 >/dev/null
  assert_contains "$(cat curl.argv)" "$(printf -- '--proto\n=https')" "curl refuses other protocols"
}

# The credential matches no GT_SECRET_PATTERNS entry, so only the exact-credential redaction hides it.
test_exact_credential_in_a_reply_body_is_redacted() {
  local out
  setup_proj
  reply_with '{"id":"pay_ex_1","status":"key=xp_test_ab-c","echo":"xp_test_ab-c"}'
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_ab-c 1 2>&1)
  assert_contains "$out" "Verdict: holds" "run: $out"
  assert_not_contains "$out" "xp_test_ab-c" "printed"
  assert_contains "$(col 1.1 6)" "key=REDACTED" "row"
  assert_not_contains "$(saved)" "xp_test_ab-c" "saved files"
}

test_exact_credential_in_an_error_message_is_redacted() {
  local out
  setup_proj
  printf '{"error":{"code":"invalid_key","message":"key xp_test_ab-c is not allowed"}}' > body.json
  curl_with 400 body.json 0
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_ab-c 1 2>&1)
  assert_eq "unexpected refusal: HTTP 400 invalid_key: key REDACTED is not allowed" "$(col 1.1 6)" "row"
  assert_not_contains "$out" "xp_test_ab-c" "printed"
  assert_not_contains "$(saved)" "xp_test_ab-c" "saved files"
}

test_tracing_turned_on_by_a_test_file_never_shows_the_credential() {
  local out
  setup_proj
  reply_with '{"id":"pay_ex_1","status":"settled","echo":"xp_test_ab-c"}'
  # set -$(printf x) slips past check, so the runner itself must stop the trace.
  cat > "$GTT_DIR/tests/01-pay.sh" <<'EOF'
set -$(printf x)
TEST_TITLE="Is a test payment accepted?"
TEST_ASSUMPTION="A payment with the success test method is accepted."
TEST_SPEC_REF="fixture spec, section 1"
TEST_FALLBACK="Use the fixture fallback."
TEST_DOCS="https://docs.payments.example/api/payments (checked 2026-12-16)"
TEST_ROWS=("1.1|pay|Payment|" "1.2|ask|Is it listed?|")
step_pay() {
  set -$(printf x)
  gt_call --idem create pay POST /api/v1/payments '{"amount_cents":1000}'
  gt_record_reply 1.1
  gt_say "Reply: $(gt_summary) echo=$(gt_json .echo)"
}
step_ask() { set -$(printf x); gt_ask_text "Is the payment listed?"; gt_record 1.2 observed "$GT_ANSWER"; }
test_verdict() { gt_verdict holds "accepted"; }
EOF
  out=$(printf 'listed\n' | gtt_engine_cred xp_test_ab-c 1 2>&1)
  assert_contains "$out" "Verdict: holds" "run: $out"
  assert_contains "$out" "+ gt_call" "the step was traced"
  assert_not_contains "$out" "xp_test_ab-c" "trace"
}

allexport_prompt_in() {
  local out rc
  setup_proj
  gtt_curl_shim reply
  : > tty.out
  {
    printf '%s\n' "$1" "source '$GTT_DIR/start.sh'"
    wait_for 'nothing will show' && printf '%s\n' ' xp_test_EXPORT123456 '
    wait_for 'Next:' && printf '%s\n' 'echo "CRED_$(printenv GT_CREDENTIAL >/dev/null && echo EXPORTED || echo HIDDEN)"'
    printf '%s\n' 'gt status >/dev/null; echo "ALLEXPORT_$([[ -o allexport ]] && echo KEPT || echo LOST)"'
    wait_for 'ALLEXPORT_[KL]' && printf 'exit\n'
  } | gtt_with_tty "${@:2}" > tty.out 2>&1 && rc=0 || rc=$?
  [ "$rc" != 77 ] || return 0
  out=$(cat tty.out)
  assert_contains "$out" "Run tag:" "setup ran: $out"
  assert_contains "$out" "CRED_HIDDEN" "not exported after the prompt"
  assert_contains "$out" "ALLEXPORT_KEPT" "the person's allexport restored"
}

test_prompt_never_exports_the_credential_under_allexport_in_bash() { allexport_prompt_in 'set -a' bash --norc -i; }

test_prompt_never_exports_the_credential_under_allexport_in_zsh() {
  has_zsh || return 0
  allexport_prompt_in 'setopt allexport' zsh -f -i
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
