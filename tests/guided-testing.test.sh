# shellcheck shell=bash
# Pins the guided-testing skill's text: frontmatter, the rules an agent must follow, the references
# and the fictional vocabulary. The runner and the example suite have their own tests.

SKILL_DIR="$REPO_ROOT/skills/guided-testing"

test_frontmatter() {
  assert_skill_frontmatter "$SKILL_DIR"
}

test_no_hardcoded_paths() {
  assert_no_hardcoded_paths "$SKILL_DIR"
}

test_references_exist_and_are_linked() {
  local body ref
  body=$(cat "$SKILL_DIR/SKILL.md")
  for ref in references/writing-tests.md references/running.md references/results.md examples/results-example.md; do
    [ -f "$SKILL_DIR/$ref" ] || fail "$ref missing"
    assert_contains "$body" "$ref" "reference link"
  done
}

test_skill_md_is_short() {
  local lines
  lines=$(wc -l < "$SKILL_DIR/SKILL.md" | tr -d ' ')
  [ "$lines" -le 120 ] || fail "SKILL.md has $lines lines, the limit is 120"
}

test_says_when_not_to_use() {
  assert_contains "$(cat "$SKILL_DIR/SKILL.md")" "unattended" "when not to use"
}

test_agents_never_run_real_tests_or_touch_credentials() {
  local body
  body=$(cat "$SKILL_DIR/SKILL.md")
  assert_contains "$body" "never run a test in real mode" "real mode"
  assert_contains "$body" "rotate" "pasted credential"
}

test_practice_mode_is_not_proof() {
  assert_contains "$(cat "$SKILL_DIR/SKILL.md")" "practice mode does not prove" "SKILL.md"
  assert_contains "$(cat "$SKILL_DIR/references/writing-tests.md")" "practice mode does not prove" "writing-tests.md"
  assert_contains "$(cat "$SKILL_DIR/SKILL.md")" "current documentation" "documentation check"
}

test_refused_input_is_inconclusive() {
  assert_contains "$(cat "$SKILL_DIR/SKILL.md")" "inconclusive, never a no" "refused input"
}

test_reads_skill_paths_key() {
  local body
  body=$(cat "$SKILL_DIR/SKILL.md")
  assert_contains "$body" "## Skill paths" "skill paths block"
  assert_contains "$body" "\`guided-tests\`" "skill paths key"
}

test_waits_have_limits() {
  assert_contains "$(cat "$SKILL_DIR/SKILL.md")" "limit" "SKILL.md"
  assert_contains "$(cat "$SKILL_DIR/references/writing-tests.md")" "limit" "writing-tests.md"
  assert_contains "$(cat "$SKILL_DIR/references/running.md")" "PARTIAL" "running.md"
}

test_late_checks_and_at_limit_are_explained() {
  local body
  body=$(cat "$SKILL_DIR/references/writing-tests.md")
  assert_contains "$body" "last value seen" "AT_LIMIT"
  assert_contains "$body" "gt_limit [--since ROW] LIMIT" "the limit comes first"
  assert_contains "$body" "gt_past_limit" "late checks"
  assert_contains "$body" "gt_ask_time ROW Q" "the event time names its row"
  assert_contains "$body" "can change back" "a late no is honest only for things that stay"
  assert_not_contains "$body" "gt_ask_time Q" "the old form"
  assert_contains "$body" "only a practice walk" "wait errors"
  assert_not_contains "$body" "GT_WAIT_OVERDUE" "the old flag"
  assert_contains "$(cat "$SKILL_DIR/SKILL.md")" "after start" "late rows"
  assert_not_contains "$(cat "$SKILL_DIR/references/running.md")" "nothing is created twice" "only --idem calls are replayed"
}

test_refusals_are_matched_on_status_and_code() {
  local body
  body=$(cat "$SKILL_DIR/references/writing-tests.md")
  assert_contains "$body" "--expect-refusal" "expected refusal"
  assert_contains "$body" "status and code" "match rule"
  assert_contains "$body" "never match on message text" "message text"
  assert_contains "$(cat "$SKILL_DIR/SKILL.md")" "unexpected refusal" "unexpected refusal"
}

test_every_engine_command_is_documented() {
  local body item
  body=$(cat "$SKILL_DIR/references/running.md")
  for item in "gt status" "gt send" "gt redo" "gt note" "gt scrub" "gt forget" "--now" "GT_PRACTICE_FAIL"; do
    assert_contains "$body" "$item" "running.md"
  done
}

test_references_use_the_fictional_vocabulary() {
  local url host bad=""
  while IFS= read -r url; do
    url=${url%[.,;:]}
    host=${url#https://}
    host=${host%%/*}
    case $host in
      *.example) ;;
      *) bad="$bad $url" ;;
    esac
  done < <(grep -rhoE 'https://[^ )`"'\'']+' "$SKILL_DIR/SKILL.md" "$SKILL_DIR/references")
  [ -z "$bad" ] || fail "URLs not on a .example host:$bad"
}

test_page_steps_are_documented() {
  local skill body run
  skill=$(cat "$SKILL_DIR/SKILL.md")
  body=$(cat "$SKILL_DIR/references/writing-tests.md")
  run=$(cat "$SKILL_DIR/references/running.md")
  assert_contains "$skill" "embedded component (an onboarding form, a payment element) in a local page" "trigger phrase"
  assert_not_contains "$skill" "hosted widget" "a page step does not promise hosted flows that leave the page"
  assert_contains "$skill" "ends a page step: test it with a terminal step" "where a redirect flow goes"
  assert_contains "$skill" "templates/page.html" "template page"
  [ -f "$SKILL_DIR/templates/page.html" ] || fail "templates/page.html missing"
  assert_contains "$body" "## Page steps" "authoring section"
  assert_contains "$body" "minutes: N" "the time limit"
  assert_contains "$body" "gt_call --session" "the session value"
  assert_contains "$body" "http://127.0.0.1" "test mode and the local origin"
  assert_contains "$body" "cite in \`TEST_DOCS\`" "cite the service's page requirements"
  assert_contains "$body" "Cross-Origin-Opener-Policy" "no header hides a popup"
  assert_contains "$body" "never reads as a \"no\"" "honest results"
  assert_contains "$run" "### When a test opens a page" "what the person sees"
  assert_contains "$run" "If no page opened" "what to do when no page opened"
  assert_contains "$run" "GT_PAGE_SECONDS" "agent knobs"
  assert_contains "$body" "The runner needs \`python3\` only" "the runner's python3 dependency for page steps"
  assert_not_contains "$body" "gains no new dependency" "no claim that python3 is already needed"
  assert_not_contains "$body" "one-time token" "the token is per page load"
  assert_contains "$body" "stop a script from navigating the page or opening a window" "what the practice policy does not stop"
}
