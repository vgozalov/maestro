# shellcheck shell=bash
# shellcheck disable=SC2034
# A fictional service for the examples: Example Pay, a payments API with a sandbox.
# Copy this file's shape for your own service (templates/service.sh explains every value).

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
GT_SECRET_PATTERNS=('xp_(test|live)_[A-Za-z0-9]{6,}' 'xpwh_[A-Za-z0-9]{6,}' 'xpcs_[A-Za-z0-9]{6,}')
GT_SUMMARY_JQ='[.id, .status] | map(select(. != null) | tostring) | join(" ")'
GT_ERROR_JQ='.error.code // empty'
GT_MESSAGE_JQ='.error.message // empty'
# Page steps with "key: publishable": the key the page may use. It is public by design.
GT_PUBLIC_KEY_LABEL="the sandbox publishable key (it starts with xp_pub_test_)"
GT_PUBLIC_KEY_HELP="Dashboard, Developers, API keys, with Test mode on"
GT_PUBLIC_KEY_TEST_PATTERNS="xp_pub_test_*"
GT_PUBLIC_KEY_LIVE_PATTERNS="xp_pub_live_*"
