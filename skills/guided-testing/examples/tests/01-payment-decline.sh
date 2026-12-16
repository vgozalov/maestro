# shellcheck shell=bash
# shellcheck disable=SC2034
# Example 1: calls the sandbox, expects a refusal, then asks the person what the dashboard shows.

TEST_TITLE="Is a declined test payment method refused with a refusal code?"
TEST_ASSUMPTION="A payment made with the decline test method is refused with HTTP 402 and error code payment_refused, and the attempt shows in the dashboard."
TEST_SPEC_REF="payments spec, section Payment refusals"
TEST_FALLBACK="Treat any payment whose status is failed as refused, whatever the HTTP status, and read the reason from the payment."
TEST_DOCS="https://docs.payments.example/api/payments (checked 2026-12-16)"
TEST_MINUTES=5
TEST_ROWS=(
  "1.1|payment_ok|Payment with the success test method: status and id|"
  "1.2|payment_declined|Payment with the decline test method: HTTP status and error code|"
  "1.3|dashboard|Is the declined attempt listed in the dashboard?|1.2"
)

step_payment_ok() {
  gt_say "Sending a 10.00 test payment with the success test method."
  gt_call --idem payment-ok create-payment POST /api/v1/payments \
    '{"amount_cents":1000,"currency":"usd","method":"xpm_ok"}'
  gt_record_reply 1.1
}

step_payment_declined() {
  gt_say "Sending a 10.00 test payment with the decline test method. The sandbox should refuse it."
  gt_call --expect-refusal 402:payment_refused --idem payment-declined payment-declined POST /api/v1/payments \
    '{"amount_cents":1000,"currency":"usd","method":"xpm_decline"}'
  # Any other refusal (400, 404, ...) is recorded as inconclusive, never as a no.
  gt_record_reply 1.2
}

step_dashboard() {
  if [ "$(gt_outcome 1.2)" != observed ]; then
    gt_record 1.3 inconclusive "no declined attempt was made, so there was nothing to look for"
    return
  fi
  gt_look "the Payments list in the dashboard, newest first: a 10.00 payment made with the decline method a moment ago"
  gt_ask_choice "Is that attempt in the list?" listed "not listed" "cannot tell"
  case $GT_ANSWER in
    "cannot tell") gt_record 1.3 inconclusive "the person could not tell" ;;
    *) gt_record 1.3 observed "$GT_ANSWER" ;;
  esac
}

test_verdict() {
  local declined
  declined=$(gt_answer 1.2)
  if [ "$(gt_outcome 1.1)" != observed ] || [ "$(gt_outcome 1.2)" != observed ]; then
    gt_verdict inconclusive "the payments did not both get a usable answer: 1.1 is $(gt_answer 1.1), 1.2 is $declined"
    return
  fi
  case $declined in
    "refused: HTTP 402 payment_refused")
      if [ "$(gt_answer 1.3)" = listed ]; then
        gt_verdict holds "the success method gave $(gt_answer 1.1), the decline method gave HTTP 402 payment_refused, and the attempt is listed in the dashboard"
      else
        gt_verdict inconclusive "the decline method gave HTTP 402 payment_refused, but the dashboard answer was: $(gt_answer 1.3)"
      fi
      ;;
    "HTTP 2"*" failed")
      gt_verdict does-not-hold "the decline method was not refused: it gave $declined" 1.2
      ;;
    *)
      gt_verdict inconclusive "the decline method gave: $declined"
      ;;
  esac
}

practice_reply() {
  case $1 in
    create-payment) gt_reply 201 '{"id":"pay_ex_1","status":"settled"}' ;;
    payment-declined) gt_reply 402 '{"error":{"code":"payment_refused","message":"The payment method was refused."}}' ;;
  esac
}
