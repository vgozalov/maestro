# shellcheck shell=bash
# shellcheck disable=SC2034
# Example 2: a step that waits. The limit counts from the moment the test event was sent.

TEST_TITLE="Is payment.settled delivered to the endpoint within 30 minutes?"
TEST_ASSUMPTION="The sandbox delivers payment.settled to the registered endpoint within 30 minutes of the event."
TEST_SPEC_REF="payments spec, section Webhook delivery"
TEST_FALLBACK="Poll GET /api/v1/webhook-events every minute for events the endpoint missed."
TEST_DOCS="https://docs.payments.example/api/webhooks (checked 2026-12-10)"
TEST_MINUTES=35
TEST_ROWS=(
  "2.1|trigger|Test event sent for the payment from row 1.1: event id and status|1.1"
  "2.2|delivered|Did the endpoint receive payment.settled within 30 minutes?|2.1"
  "2.3|signature|Does the receiver accept the signature on the delivery?|2.2"
)

# The id in a saved answer such as "HTTP 201 | pay_ex_1 settled"; nothing for "HTTP 202" alone.
id_in_answer() {
  case $1 in "HTTP 2"??" | "*) ;; *) return 0 ;; esac
  local rest=${1#*" | "}
  printf '%s' "${rest%% *}"
}

step_trigger() {
  local payment=""
  [ "$(gt_outcome 1.1)" != observed ] || payment=$(id_in_answer "$(gt_answer 1.1)")
  if [ -z "$payment" ]; then
    gt_record 2.1 inconclusive "no payment from test 1, so no event could be sent"
    return
  fi
  gt_say "Asking the sandbox to send a payment.settled test event for $payment."
  gt_call --idem trigger send-test-event POST /api/v1/webhook-tests \
    '{"type":"payment.settled","payment":"'"$payment"'"}'
  gt_record_reply 2.1
}

step_delivered() {
  local event=""
  # The 30 minutes count from the saved time of row 2.1, when the event was sent. The limit comes
  # before the question, so an answer saved after it is marked late, however long the prompt sat.
  gt_limit --since 2.1 30
  [ "$(gt_outcome 2.1)" != observed ] || event=$(id_in_answer "$(gt_answer 2.1)")
  if [ -z "$event" ]; then
    gt_record 2.2 inconclusive "no test event was sent, so there was nothing to wait for"
    return
  fi
  gt_look "your webhook receiver log, for event $event"
  gt_ask_choice "Did the receiver get payment.settled for it?" yes "not yet"
  if [ "$GT_ANSWER" = "not yet" ]; then
    gt_wait 2.2 5 "the payment.settled delivery" "not delivered 30 minutes after the test event was sent"
  elif gt_past_limit; then
    # Past the limit, "yes" alone says nothing about when it arrived: ask for the time in the log.
    gt_ask_time 2.2 "What date and time does the receiver log show for the delivery?"
    case $GT_ANSWER in
      "cannot tell") gt_record 2.2 observed "delivered, time not known" ;;
      *) gt_record 2.2 observed "delivered at $GT_ANSWER" ;;
    esac
  else
    gt_record 2.2 observed delivered
  fi
}

step_signature() {
  case $(gt_detail 2.2) in
    "limit reached:"*)
      gt_record 2.3 inconclusive "nothing was delivered, so the signature could not be checked"
      return
      ;;
  esac
  if [ "$(gt_outcome 2.2)" != observed ]; then
    gt_record 2.3 inconclusive "there was no delivery to check"
    return
  fi
  gt_look "the receiver's own check of the signature on that delivery"
  gt_ask_choice "Did the receiver accept the signature?" valid invalid "not checked"
  case $GT_ANSWER in
    "not checked") gt_record 2.3 inconclusive "the person did not check the signature" ;;
    *) gt_record 2.3 observed "$GT_ANSWER" ;;
  esac
}

test_verdict() {
  local delivered
  delivered=$(gt_answer 2.2)
  case $(gt_detail 2.2) in
    "limit reached:"*)
      gt_verdict does-not-hold "the sandbox did not deliver payment.settled: $delivered" 2.2
      return
      ;;
  esac
  # gt_timing says when 2.2 was saved against its limit; a late row can never hold.
  case $(gt_timing 2.2) in
    event-late)
      gt_verdict does-not-hold "payment.settled arrived after the 30-minute limit: $delivered" 2.2
      return
      ;;
    late | event-early)
      gt_verdict inconclusive "the delivery was seen after the limit, and the log time given does not place it inside: $delivered"
      return
      ;;
  esac
  case $delivered in
    delivered | "delivered at "*)
      if [ "$(gt_answer 2.3)" = valid ]; then
        gt_verdict holds "payment.settled was delivered within 30 minutes of the test event and the signature was valid"
      else
        gt_verdict inconclusive "payment.settled was delivered, but the signature answer was: $(gt_answer 2.3)"
      fi
      ;;
    *)
      gt_verdict inconclusive "the delivery answer was: ${delivered:-none}"
      ;;
  esac
}

practice_reply() {
  case $1 in
    send-test-event) gt_reply 202 '{"id":"wev_ex_1","status":"queued"}' ;;
  esac
}
