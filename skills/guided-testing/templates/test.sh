# shellcheck shell=bash
# shellcheck disable=SC2034
# One test: copy to tests/NN-slug.sh (NN is the test number, 01 to 99) and fill it in.

# The question the test answers, as the person sees it.
TEST_TITLE="Is a refused payment method refused with a refusal code?"
# What the spec or plan assumes; the verdict says whether it holds.
TEST_ASSUMPTION="A payment with the refused test method gets HTTP 402 and a refusal code."
# Where the spec or plan relies on it.
TEST_SPEC_REF="spec name, section name"
# What the spec or plan does instead when the assumption does not hold.
TEST_FALLBACK="Treat any payment that is not settled as refused."
# The documentation page every request was checked against, and the date.
TEST_DOCS="https://docs.service.example/api/payments (checked YYYY-MM-DD)"
# How long the person needs, in minutes.
TEST_MINUTES=5
# ID|STEP|QUESTION|DEPS: ID is N.M, STEP names step_STEP, DEPS lists rows whose values this row uses.
TEST_ROWS=(
  "1.1|refused|Payment with the refused test method: HTTP status and error code|"
  "1.2|listed|Is the refused attempt listed in the dashboard?|1.1"
  "1.3|settled|Did a settled payment show up in the dashboard?|"
)

step_refused() {
  # Refusals are matched on status and code, never on message text.
  gt_call --expect-refusal 402:payment_refused --idem refused create-payment POST /api/v1/payments \
    '{"amount_cents":1000,"currency":"usd","method":"refused_method"}'
  gt_record_reply 1.1
}

step_listed() {
  gt_look "the Payments list in the dashboard, newest first"
  gt_ask_yes_no "Is the refused attempt for 10.00 listed?"
  gt_record 1.2 observed "$GT_ANSWER"
}

step_settled() {
  # The limit comes first, before any question: 60 minutes from the first check (or, with
  # --since ROW, from the saved time of the row that started the thing). A row saved after the
  # limit is marked late, and a holds verdict resting on it becomes inconclusive.
  gt_limit 60
  gt_ask_choice "Is a settled payment listed?" yes "not yet"
  if [ "$GT_ANSWER" = "not yet" ]; then
    # Look again every 10 minutes. AT_LIMIT can hold the last value seen: build it from the latest call.
    gt_wait 1.3 10 "a settled payment in the dashboard" "not listed 60 minutes after the first check"
  elif gt_past_limit; then
    # Past the limit, "yes" alone does not say it happened within it: ask when it happened.
    gt_ask_time 1.3 "What date and time does the dashboard show for the settled payment?"
    gt_record 1.3 observed "listed at $GT_ANSWER"
  else
    gt_record 1.3 observed "listed"
  fi
}

test_verdict() {
  case $(gt_outcome 1.1)$(gt_answer 1.1) in
    "observedrefused: HTTP 402 payment_refused") gt_verdict holds "refused with HTTP 402 payment_refused" 1.1 ;;
    *) gt_verdict does-not-hold "not refused as assumed: $(gt_answer 1.1)" 1.1 ;;
  esac
}

# Canned replies for practice mode, copied from the documentation's example responses.
practice_reply() {
  case $1 in
    create-payment) gt_reply 402 '{"error":{"code":"payment_refused","message":"The payment method was refused."}}' ;;
  esac
}
