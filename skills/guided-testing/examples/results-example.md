# Guided test results: Example Pay sandbox

- Built: 2026-12-11 15:23 UTC, runner v1
- Run tag: r20261211144000-4821
- Rows up to: #20, saved 2026-12-11 15:22 UTC
- Tests: 3 (2 holds, 1 does not hold, 0 inconclusive, 0 waiting, 0 incomplete, 0 not run)

## Summary

| Test | Assumption | Spec | Verdict | Fallback |
| --- | --- | --- | --- | --- |
| 1 | A payment made with the decline test method is refused with HTTP 402 and error code payment_refused, and the attempt shows in the dashboard. | payments spec, section Payment refusals | holds | not needed |
| 2 | The sandbox delivers payment.settled to the registered endpoint within 30 minutes of the event. | payments spec, section Webhook delivery | does not hold | **TRIGGERED**: Poll GET /api/v1/webhook-events every minute for events the endpoint missed. |
| 3 | The embedded card form shows a declined test card as a message inside the form, without opening a separate window or tab and without sending the page to another address. | checkout spec, section Card form | holds | not needed |

## Fallbacks triggered

- **Test 2** (payments spec, section Webhook delivery): Poll GET /api/v1/webhook-events every minute for events the endpoint missed. Why: the sandbox did not deliver payment.settled: not delivered 30 minutes after the test event was sent (rows 2.2)

## Needs attention

- Test 2, row 2.2 reached its wait limit: not delivered 30 minutes after the test event was sent
- Test 2, row 2.3 is inconclusive: nothing was delivered, so the signature could not be checked

## Test 1. Is a declined test payment method refused with a refusal code?

- Assumption: A payment made with the decline test method is refused with HTTP 402 and error code payment_refused, and the attempt shows in the dashboard.
- Spec: payments spec, section Payment refusals
- Fallback if it does not hold: Treat any payment whose status is failed as refused, whatever the HTTP status, and read the reason from the payment.
- Requests checked against: https://docs.payments.example/api/payments (checked 2026-12-10)
- Verdict: **holds**: the success method gave HTTP 201 | pay_ex_1 settled, the decline method gave HTTP 402 payment_refused, and the attempt is listed in the dashboard

| Row | Question | Outcome | Answer | Detail | Saved (UTC) |
| --- | --- | --- | --- | --- | --- |
| 1.1 | Payment with the success test method: status and id | observed | HTTP 201 \| pay_ex_1 settled |  | 2026-12-11 14:40 |
| 1.2 | Payment with the decline test method: HTTP status and error code | observed | refused: HTTP 402 payment_refused |  | 2026-12-11 14:42 |
| 1.3 | Is the declined attempt listed in the dashboard? | observed | listed |  | 2026-12-11 14:42 |

Earlier values:

| Row | Outcome | Answer | Saved (UTC) | Replaced (UTC) |
| --- | --- | --- | --- | --- |
| 1.2 | inconclusive | unexpected refusal: HTTP 400 invalid_input: the method field is required | 2026-12-11 14:40 | 2026-12-11 14:42 |
| 1.3 | inconclusive | no declined attempt was made, so there was nothing to look for | 2026-12-11 14:40 | 2026-12-11 14:42 |

## Test 2. Is payment.settled delivered to the endpoint within 30 minutes?

- Assumption: The sandbox delivers payment.settled to the registered endpoint within 30 minutes of the event.
- Spec: payments spec, section Webhook delivery
- Fallback if it does not hold: Poll GET /api/v1/webhook-events every minute for events the endpoint missed.
- Requests checked against: https://docs.payments.example/api/webhooks (checked 2026-12-10)
- Verdict: **does not hold**: the sandbox did not deliver payment.settled: not delivered 30 minutes after the test event was sent

| Row | Question | Outcome | Answer | Detail | Saved (UTC) |
| --- | --- | --- | --- | --- | --- |
| 2.1 | Test event sent for the payment from row 1.1: event id and status | observed | HTTP 202 \| wev_ex_1 queued |  | 2026-12-11 14:50 |
| 2.2 | Did the endpoint receive payment.settled within 30 minutes? | observed | not delivered 30 minutes after the test event was sent | limit reached: waited 0 h 31 min since 14:50 UTC | 2026-12-11 15:21 |
| 2.3 | Does the receiver accept the signature on the delivery? | inconclusive | nothing was delivered, so the signature could not be checked |  | 2026-12-11 15:21 |

Earlier values:

| Row | Outcome | Answer | Saved (UTC) | Replaced (UTC) |
| --- | --- | --- | --- | --- |
| 2.2 | waiting | the payment.settled delivery | 2026-12-11 14:50 | 2026-12-11 14:56 |
| 2.2 | waiting | the payment.settled delivery | 2026-12-11 14:56 | 2026-12-11 15:03 |
| 2.2 | waiting | the payment.settled delivery | 2026-12-11 15:03 | 2026-12-11 15:21 |

## Test 3. Does the embedded card form show a declined card inside the page?

- Assumption: The embedded card form shows a declined test card as a message inside the form, without opening a separate window or tab and without sending the page to another address.
- Spec: checkout spec, section Card form
- Fallback if it does not hold: Send the buyer to the hosted payment page and read the result from the payment, not from the form.
- Requests checked against: https://docs.payments.example/api/form-sessions and https://docs.payments.example/card-form (test mode accepts a page served from 127.0.0.1; checked 2026-12-10)
- Verdict: **holds**: the card form showed inside the page and showed the decline inside the form, with no separate window and without leaving the page (a box over the page: no)

| Row | Question | Outcome | Answer | Detail | Saved (UTC) |
| --- | --- | --- | --- | --- | --- |
| 3.1 | Card form session for a 10.00 payment: HTTP status and id | observed | HTTP 201 \| fs_ex_1 open |  | 2026-12-11 15:21 |
| 3.2 | Did the card form show inside the page? | observed | yes |  | 2026-12-11 15:21 |
| 3.3 | What did the form show after Pay with the decline test card? | observed | a declined message inside the form |  | 2026-12-11 15:21 |
| 3.4 | Did a separate window or tab open, asking to sign in or enter a code? | observed | no |  | 2026-12-11 15:21 |
| 3.5 | Did a box open over the page? | observed | no |  | 2026-12-11 15:21 |
| 3.6 | Did the page itself go to another address? | observed | no |  | 2026-12-11 15:21 |

## Notes

- 2026-12-11 15:22 UTC: The receiver log has no payment.settled for wev_ex_1 at 15:21 UTC; a test request to the receiver by hand was answered.
