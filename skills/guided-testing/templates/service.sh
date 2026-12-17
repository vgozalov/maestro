# shellcheck shell=bash
# shellcheck disable=SC2034
# The service the tests in tests/ talk to. Sourced by engine.sh; fill in every value.

# Name shown in the results file.
GT_SERVICE_NAME="Service name sandbox"
# Names the state folder; lowercase letters, digits and dashes.
GT_SUITE="service-name"
# Every gt_call path (starting with /) is appended to this; https:// only, no user@ part.
GT_BASE_URL="https://sandbox.service.example"
# What start.sh asks for, and where the person finds it.
GT_CREDENTIAL_LABEL="the sandbox API key (it starts with test_)"
GT_CREDENTIAL_HELP="Dashboard, Developers, API keys, with test mode on"
# Space-separated globs: the credential must match one test pattern and no live pattern.
GT_CREDENTIAL_TEST_PATTERNS="test_*"
GT_CREDENTIAL_LIVE_PATTERNS="live_* prod_*"
# bearer, or header:NAME to send the credential in the NAME header.
GT_AUTH="bearer"
# Content type of request bodies (gt_call --form sends form fields instead).
GT_CONTENT_TYPE="application/json"
# Header for gt_call --idem; leave empty when the service has none.
GT_IDEMPOTENCY_HEADER="Idempotency-Key"
# Extended regular expressions for secrets the service issues; matches are redacted.
GT_SECRET_PATTERNS=('test_[A-Za-z0-9]{6,}' 'live_[A-Za-z0-9]{6,}')
# jq filters for the one-line summary of a reply, the error code and the error message.
GT_SUMMARY_JQ='[.id, .status] | map(select(. != null) | tostring) | join(" ")'
GT_ERROR_JQ='.error.code // empty'
GT_MESSAGE_JQ='.error.message // empty'

# Only for page steps with "key: publishable": the key the page may use, which is public by design.
# It is asked at a hidden prompt; a value matching a live pattern, the credential or a secret
# pattern is refused. Never name a secret key here.
GT_PUBLIC_KEY_LABEL="the sandbox publishable key (it starts with pub_test_)"
GT_PUBLIC_KEY_HELP="Dashboard, Developers, API keys, with test mode on"
GT_PUBLIC_KEY_TEST_PATTERNS="pub_test_*"
GT_PUBLIC_KEY_LIVE_PATTERNS="pub_live_*"

# Optional: prove the credential reaches the sandbox, not live data (exit non-zero to refuse).
# Required when a test pattern is "*".
# service_confirm_sandbox() { :; }
