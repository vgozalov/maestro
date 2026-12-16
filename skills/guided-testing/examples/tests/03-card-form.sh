# shellcheck shell=bash
# shellcheck disable=SC2034
# Example 3: a page step. The card form is the service's embedded component, so a local page
# holds it, tells the person what to do in it, and asks what they saw.

TEST_TITLE="Does the embedded card form show a declined card inside the page?"
TEST_ASSUMPTION="The embedded card form shows a declined test card as a message inside the form, with no popup, new tab or redirect."
TEST_SPEC_REF="checkout spec, section Card form"
TEST_FALLBACK="Send the buyer to the hosted payment page and read the result from the payment, not from the form."
TEST_DOCS="https://docs.payments.example/api/form-sessions and https://docs.payments.example/card-form (test mode accepts a page served from 127.0.0.1; checked 2026-12-16)"
TEST_MINUTES=10
TEST_ROWS=(
  "3.1|card_form|Card form session for a 10.00 payment: HTTP status and id|"
  "3.2|card_form|Did the card form show inside the page?|3.1"
  "3.3|card_form|What did the form show after Pay with the decline test card?|3.1"
  "3.4|card_form|Did a popup or new tab open, or did the page send you away?|3.1"
)

# A page step: which component page, how long it stays open, what the person does, which
# question fills which row. The page adds "cannot tell" to every choice.
PAGE_card_form=(
  "page: card-form.html"
  "minutes: 15"
  "key: publishable"
  "do: In the card form below, type the decline test card 4000 0000 0000 0002, any future date and any three digits, then press Pay 10.00."
  "ask: 3.2|Did the card form show inside this page?|yes|no"
  "ask: 3.3|What did the form show after you pressed Pay?|a declined message inside the form|a payment accepted message|nothing"
  "ask: 3.4|Did a popup or a new tab open, or did the page send you somewhere else?|no|popup or new tab|sent away"
)

step_card_form() {
  gt_say "Asking the sandbox for a card form session for a 10.00 payment."
  # --session keeps the reply's client_secret in memory for the page, never in a row or a log.
  gt_call --idem form-session --session .client_secret form-session POST /api/v1/form-sessions \
    '{"amount_cents":1000,"currency":"usd"}'
  gt_record_reply 3.1
  gt_page
}

test_verdict() {
  local away
  away=$(gt_answer 3.4)
  if [ "$(gt_outcome 3.2)" != observed ] || [ "$(gt_outcome 3.3)" != observed ] || [ "$(gt_outcome 3.4)" != observed ]; then
    gt_verdict inconclusive "the page did not give three answers: 3.2 $(gt_answer 3.2), 3.3 $(gt_answer 3.3), 3.4 $away"
  elif [ "$away" != no ]; then
    gt_verdict does-not-hold "the card form took the person out of the page: $away" 3.4
  elif [ "$(gt_answer 3.2)" = yes ] && [ "$(gt_answer 3.3)" = "a declined message inside the form" ]; then
    gt_verdict holds "the card form showed inside the page and showed the decline inside the form, with no popup, new tab or redirect"
  else
    gt_verdict inconclusive "the form showed: $(gt_answer 3.2), then $(gt_answer 3.3)"
  fi
}

practice_reply() {
  case $1 in
    form-session) gt_reply 201 '{"id":"fs_ex_1","status":"open","client_secret":"xpcs_practice0001"}' ;;
  esac
}
