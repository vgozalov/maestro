# shellcheck shell=bash
# shellcheck disable=SC2254
# The credential path. Sourced by engine.sh. The credential arrives only on fd 3, lives only in
# the unexported GT_CREDENTIAL, reaches curl only in a config on stdin, and is removed from text
# only by parameter expansion: never in argv, the environment, a file or a trace.

unset GT_CREDENTIAL

# gt_cred_load CMD: read, trim and check the credential from fd 3; exit 4 when it is refused.
gt_cred_load() {
  { set +x; } 2>/dev/null
  local c="" p ok="" any="" run="source $GT_DIR/start.sh"
  [ ! -t 3 ] || gt_stop 4 "Credential input must not be a terminal. Run: $run"
  { IFS= read -r c <&3 || :; } 2>/dev/null
  exec 3<&-
  c=${c#"${c%%[![:space:]]*}"}
  c=${c%"${c##*[![:space:]]}"}
  [ -n "$c" ] || gt_stop 4 "No credential in this terminal. Run: $run"
  case ${GT_AUTH:-bearer} in bearer | header:?*) ;; *) gt_author_error "GT_AUTH is bearer or header:NAME, not $GT_AUTH" ;; esac
  set -f
  for p in ${GT_CREDENTIAL_LIVE_PATTERNS:-}; do
    case $c in $p) set +f; gt_stop 4 "That looks like a live or production credential. It was refused and not kept; use the sandbox or test-mode credential." ;; esac
  done
  for p in ${GT_CREDENTIAL_TEST_PATTERNS:-}; do
    case $c in $p) ok=1 ;; esac
    [ "$p" != "*" ] || any=1
  done
  set +f
  [ -z "$any" ] || declare -F service_confirm_sandbox >/dev/null || gt_author_error "a test pattern of * needs service_confirm_sandbox"
  [ -n "$ok" ] || gt_stop 4 "That is not a sandbox or test-mode credential (expected ${GT_CREDENTIAL_LABEL:-the sandbox credential}). It was refused and not kept."
  GT_CREDENTIAL=$c
  if { [ "$1" = setup ] || [ -n "$any" ]; } && declare -F service_confirm_sandbox >/dev/null && ! service_confirm_sandbox; then
    unset GT_CREDENTIAL
    gt_stop 4 "service_confirm_sandbox did not confirm that this credential belongs to a sandbox. It was refused and not kept."
  fi
}

# Escapes a value for a double-quoted curl config string.
gt_cq() {
  local s=${1//\\/\\\\}
  s=${s//\"/\\\"}
  s=${s//$'\n'/\\n}
  s=${s//$'\r'/\\r}
  printf '%s' "${s//$'\t'/\\t}"
}

# gt_transport METHOD URL FORM BODY IDEMKEY REPLYFILE: prints the HTTP status (000: no answer),
# then on a 2xx under gt_call --session the session value on a second line, and returns curl's
# exit status. curl writes into a private file that is read into memory, redacted into REPLYFILE
# and removed; the session value leaves only through this output, which gt_call holds in memory.
gt_transport() {
  { set +x; } 2>/dev/null
  local raw="$6.raw" auth type=${GT_CONTENT_TYPE:-application/json} code body rc=0
  umask 077
  rm -f "$6" "$raw"
  : > "$raw"
  trap 'rm -f "$raw"; exit 130' INT TERM HUP
  auth="Authorization: Bearer $GT_CREDENTIAL"
  case ${GT_AUTH:-bearer} in header:*) auth="${GT_AUTH#header:}: $GT_CREDENTIAL" ;; esac
  [ -z "$3" ] || type=application/x-www-form-urlencoded
  code=$({
    printf 'header = "%s"\n' "$(gt_cq "$auth")"
    [ -z "$5" ] || printf 'header = "%s: %s"\n' "$(gt_cq "$GT_IDEMPOTENCY_HEADER")" "$(gt_cq "$5")"
    [ -z "$4" ] || printf 'header = "Content-Type: %s"\ndata-raw = "%s"\n' "$(gt_cq "$type")" "$(gt_cq "$4")"
  } | curl -q -sS -g --proto =https --connect-timeout 20 --max-time 90 -K - -X "$1" -o "$raw" -w '%{http_code}' "$2") || rc=$?
  body=$(< "$raw")
  rm -f "$raw"
  body=${body//"$GT_CREDENTIAL"/REDACTED}
  case $code in 2[0-9][0-9]) gt_session_from "$body" ;; esac
  printf '%s\n' "$body" | gt_redact_reply > "$6"
  printf '%s' "${code:-000}"
  [ -z "$GT_PAGE_SESSION" ] || printf '\n%s' "$GT_PAGE_SESSION"
  return "$rc"
}

# Filter: the exact credential and page session (also as a JSON string holds it) become REDACTED;
# the identity when neither is loaded.
gt_redact_credential() {
  { set +x; } 2>/dev/null
  local line c=${GT_CREDENTIAL:-} s=${GT_PAGE_SESSION:-} j
  if [ -z "$c$s" ]; then cat; return; fi
  j=${s//\\/\\\\} && j=${j//\"/\\\"}
  while IFS= read -r line; do gt_redact_line; printf '%s\n' "$line"; done
  [ -z "$line" ] || { gt_redact_line; printf '%s' "$line"; }
}

gt_redact_line() {
  [ -z "$c" ] || line=${line//"$c"/REDACTED}
  [ -z "$s" ] || { line=${line//"$j"/REDACTED} && line=${line//"$s"/REDACTED}; }
}
