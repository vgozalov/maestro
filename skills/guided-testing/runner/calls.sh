# shellcheck shell=bash
# shellcheck disable=SC2034
# Secret detection and redaction, gt_call (practice replies or the real transport), the call
# log and the reply helpers. Sourced by engine.sh.

GT_DELIM=$'\001'
GT_BUILTIN_PATTERNS=('-----BEGIN [A-Z ]*PRIVATE KEY-----' '[Bb]earer [A-Za-z0-9._~+/=-]{12,}')

gt_patterns() {
  printf '%s\n' "${GT_BUILTIN_PATTERNS[@]}" ${GT_SECRET_PATTERNS[@]+"${GT_SECRET_PATTERNS[@]}"}
}

gt_grep_secret() {
  local p args=()
  while IFS= read -r p; do args+=(-e "$p"); done < <(gt_patterns)
  grep -E "$@" "${args[@]}"
}

gt_has_secret() {
  { set +x; } 2>/dev/null
  if [ -n "${GT_CREDENTIAL:-}" ]; then
    case $1 in *"$GT_CREDENTIAL"*) return 0 ;; esac
  fi
  if [ -n "${GT_PAGE_SESSION:-}" ]; then
    case $1 in *"$GT_PAGE_SESSION"*) return 0 ;; esac
  fi
  printf '%s\n' "$1" | gt_grep_secret -q
}

gt_file_has_secret() {
  { set +x; } 2>/dev/null
  local text
  gt_grep_secret -q "$1" && return 0
  [ -n "${GT_CREDENTIAL:-}${GT_PAGE_SESSION:-}" ] || return 1
  text=$(cat "$1")
  gt_has_secret "$text"
}

# Filter: every secret pattern, then the exact credential and page session, becomes REDACTED.
gt_redact() {
  local p args=()
  while IFS= read -r p; do args+=(-e "s${GT_DELIM}${p}${GT_DELIM}REDACTED${GT_DELIM}g"); done < <(gt_patterns)
  sed -E "${args[@]}" | gt_redact_credential
}

# Filter for a reply: a JSON reply is first written out again, so any escaping of the session value
# (\/, \uXXXX) reads as redact expects it.
gt_redact_reply() {
  local body json
  body=$(cat)
  if [[ -n ${GT_PAGE_SESSION:-} && $body == *\\* ]] && json=$(jq -c . <<< "$body" 2>/dev/null) && [ -n "$json" ]; then body=$json; fi
  printf '%s\n' "$body" | gt_redact
}

gt_redact_text() { printf '%s\n' "$1" | gt_redact; }

gt_run_tag() {
  local file="$GT_STATE/run-tag"
  if [ ! -s "$file" ]; then
    printf 'r%s-%04d\n' "$(gt_fmt "$(gt_now)" '%Y%m%d%H%M%S')" $((RANDOM % 10000)) > "$file"
  fi
  cat "$file"
}

# <run tag>-t<N>-<NAME>-<attempt>; attempt = 1 + discarded lines of the step's rows + new values
# of the rows they depend on, so a redo or a changed input sends anew and a rerun after a stop does not.
gt_idem_key() {
  local attempt
  attempt=$(awk -F '\t' -v t="$GT_TEST" -v s="$GT_STEP" '
    FNR == NR { if ($1 == t && $3 == s) { own[$2] = 1; n = split($4, d, " "); for (i = 1; i <= n; i++) dep[d[i]] = 1 } next }
    ($4 in own) && $5 == "discarded" { a++ }
    ($4 in dep) && !($4 in own) && $5 != "waiting" && seen[$4]++ { a++ }
    END { print a + 1 }' "$GT_CATALOG" "$GT_ROWS")
  printf '%s-t%s-%s-%s' "$(gt_run_tag)" "$GT_TEST" "$1" "$attempt"
}

gt_practice_outcome() {
  local all=";${GT_PRACTICE_FAIL:-};" rest
  case $all in *";$1="*) ;; *) return 1 ;; esac
  rest=${all#*";$1="}
  printf '%s' "${rest%%;*}"
}

# A page session value is taken from the reply in memory, then redacted like the credential.
gt_session_from() {
  [ -n "${GT_CALL_SESSION_JQ:-}" ] || return 0
  GT_PAGE_SESSION=$(printf '%s\n' "$1" | jq -r "($GT_CALL_SESSION_JQ) | strings" 2>/dev/null | head -n 1)
  [[ ${#GT_PAGE_SESSION} -le 4096 && $GT_PAGE_SESSION != *[[:cntrl:]]* ]] || GT_PAGE_SESSION=""
}

gt_practice_call() {
  local fail err msg
  GT_PR_CODE="" GT_PR_BODY=""
  if fail=$(gt_practice_outcome "$1"); then
    case $fail in
      none) GT_PR_CODE=000 ;;
      [0-9][0-9][0-9]) GT_PR_CODE=$fail GT_PR_BODY='{}' ;;
      [0-9][0-9][0-9]:?*)
        err=${fail#*:} msg="practice refusal"
        case $err in *:*) msg=${err#*:} err=${err%%:*} ;; esac
        GT_PR_CODE=${fail%%:*}
        GT_PR_BODY=$(jq -cn --arg c "$err" --arg m "$msg" '{error: {code: $c, message: $m}}')
        ;;
      *) gt_author_error "GT_PRACTICE_FAIL: $1=$fail is not none, a status or STATUS:CODE[:MESSAGE]" ;;
    esac
  elif declare -F practice_reply >/dev/null; then
    GT_IN_PRACTICE_REPLY=1
    practice_reply "$@"
    GT_IN_PRACTICE_REPLY=0
  fi
  if [ -z "$GT_PR_CODE" ]; then
    gt_warn "no practice reply for $1"
    GT_PR_CODE=200 GT_PR_BODY='{}'
  fi
  GT_HTTP=$GT_PR_CODE
  case $GT_HTTP in 2[0-9][0-9]) gt_session_from "$GT_PR_BODY" ;; esac
  printf '%s\n' "$GT_PR_BODY" | gt_redact_reply > "$GT_REPLY"
}

gt_reply() {
  [ "${GT_IN_PRACTICE_REPLY:-0}" = 1 ] || gt_author_error "gt_reply is only allowed inside practice_reply"
  GT_PR_CODE=$1 GT_PR_BODY=$2
}

gt_jq() { jq -r "$1" < "$GT_REPLY" 2>/dev/null | head -n 1; }

gt_log_call() {
  local practice=""
  [ "$GT_PRACTICE" = 0 ] || practice=" (practice)"
  {
    printf '# %s test %s step %s label %s%s\n> %s %s\n' "$(gt_stamp)" "$GT_TEST" "$GT_STEP" "$1" "$practice" "$2" "$3"
    [ -z "$5" ] || printf '> %s: %s\n' "$GT_IDEMPOTENCY_HEADER" "$5"
    [ -z "$4" ] || printf '> %s\n' "$(gt_one_line "$4")"
    printf '< HTTP %s\n< %s\n' "$GT_HTTP" "$(gt_one_line "$(cat "$GT_REPLY")")"
  } | gt_redact >> "$GT_STATE/calls.log"
}

# Prints why GT_BASE_URL may not carry the credential, or nothing.
gt_url_problem() {
  local host=${GT_BASE_URL#https://}
  case $GT_BASE_URL in https://?*) ;; *) echo "GT_BASE_URL must start with https://"; return ;; esac
  case ${host%%[/?#]*} in *@*) echo "GT_BASE_URL must not name a user (user@host)" ;; esac
}

gt_call() {
  local form="" expect="" idem="" key="" label method path body again="" rc=0 why="" p out
  GT_CALL_SESSION_JQ=""
  while :; do
    case ${1:-} in
      --form) form=1; shift ;;
      --expect-refusal) expect=${2:-}; shift 2 ;;
      --idem) idem=${2:-}; shift 2 ;;
      --session) GT_CALL_SESSION_JQ=${2:-}; shift 2; [ -n "$GT_CALL_SESSION_JQ" ] || gt_author_error "gt_call --session wants a jq path such as .client_secret" ;;
      *) break ;;
    esac
  done
  [ $# -ge 3 ] || gt_author_error "gt_call needs LABEL METHOD PATH [BODY]"
  [ -z "$GT_CALL_SESSION_JQ" ] || GT_PAGE_SESSION_JQ=$GT_CALL_SESSION_JQ GT_PAGE_SESSION="" GT_PAGE_SESSION_NOTE=""
  case $expect in "" | [0-9][0-9][0-9] | [0-9][0-9][0-9]:?*) ;; *) gt_author_error "gt_call --expect-refusal wants STATUS[:CODE], not $expect" ;; esac
  label=$1 method=$2 path=$3 body=${4:-}
  case $path in /*) ;; *) gt_author_error "gt_call $label: PATH must start with /, not $path" ;; esac
  if [ -n "$idem" ]; then
    [ -n "${GT_IDEMPOTENCY_HEADER:-}" ] || gt_author_error "gt_call --idem needs GT_IDEMPOTENCY_HEADER in service.sh"
    key=$(gt_idem_key "$idem")
    again=": it sends this request again under the same idempotency key"
  fi
  GT_REPLY="$GT_RUN/reply.json"
  rm -f "$GT_REPLY"
  if [ "$GT_PRACTICE" = 1 ]; then
    gt_practice_call "$label" "$method" "$path" "$body"
  else
    p=$(gt_url_problem)
    [ -z "$p" ] || gt_author_error "service.sh: $p"
    out=$(gt_transport "$method" "$GT_BASE_URL$path" "$form" "$body" "$key" "$GT_REPLY") || rc=$?
    GT_HTTP=${out%%"$GT_NL"*}
    [ "$out" = "$GT_HTTP" ] || GT_PAGE_SESSION=${out#*"$GT_NL"}
    touch "$GT_REPLY"
    gt_redact < "$GT_REPLY" > "$GT_REPLY.tmp"
    cat "$GT_REPLY.tmp" > "$GT_REPLY"
    rm -f "$GT_REPLY.tmp"
  fi
  gt_log_call "$label" "$method" "$path" "$body" "$key"
  if [ "$rc" != 0 ]; then
    case $rc in 6) why=", the host name did not resolve" ;; 7) why=", no connection" ;; 28) why=", timed out" ;; 35 | 60) why=", the secure connection failed" ;; esac
    gt_stop 3 "The call $label did not finish (curl exit $rc$why). Nothing from this step was recorded. Run gt $GT_TEST again$again."
  fi
  case $GT_HTTP in
    2[0-9][0-9]) GT_RESULT=accepted ;;
    3[0-9][0-9]) gt_stop 3 "The service redirected $label (HTTP $GT_HTTP), and redirects are not followed. Nothing from this step was recorded. Tell the agent: the path or GT_BASE_URL needs to change." ;;
    401) gt_stop 4 "The service refused the credential (HTTP 401) at $label. Nothing from this step was recorded. Run: source $GT_DIR/start.sh, then gt $GT_TEST again." ;;
    429) gt_stop 3 "The service did not answer (HTTP 429, too many requests) to $label. Nothing from this step was recorded. Run gt $GT_TEST again$again." ;;
    4[0-9][0-9]) GT_RESULT=refused ;;
    5[0-9][0-9]) gt_stop 3 "The service did not answer (HTTP $GT_HTTP, a server error) to $label. Nothing from this step was recorded. Run gt $GT_TEST again$again." ;;
    *) gt_stop 3 "The service did not answer (no HTTP answer: ${GT_HTTP:-none}) to $label. Nothing from this step was recorded. Run gt $GT_TEST again$again." ;;
  esac
  if [ "$GT_RESULT" = accepted ] && [ -n "$(tr -d '[:space:]' < "$GT_REPLY")" ] && ! jq empty < "$GT_REPLY" >/dev/null 2>&1; then
    GT_RESULT=unreadable
  fi
  GT_ERROR=$(gt_jq "${GT_ERROR_JQ:-empty}")
  GT_ERROR_MESSAGE=$(gt_jq "${GT_MESSAGE_JQ:-empty}")
  if [ -n "$GT_CALL_SESSION_JQ" ] && [ -z "$GT_PAGE_SESSION" ]; then
    GT_PAGE_SESSION_NOTE="the reply had no value at $GT_CALL_SESSION_JQ"
    [ "$GT_RESULT" != refused ] || GT_PAGE_SESSION_NOTE="refused: HTTP $GT_HTTP${GT_ERROR:+ $GT_ERROR}"
  fi
  GT_EXPECTED=0
  if [ "$GT_RESULT" = refused ] && [ -n "$expect" ] && [ "$GT_HTTP" = "${expect%%:*}" ]; then
    case $expect in
      *:*) [ "$GT_ERROR" != "${expect#*:}" ] || GT_EXPECTED=1 ;;
      *) GT_EXPECTED=1 ;;
    esac
  fi
}

gt_json() { gt_jq "($1) | if . == null then empty else . end"; }

gt_summary() {
  local s=$GT_ERROR
  [ "$GT_RESULT" = refused ] || s=$(gt_jq "${GT_SUMMARY_JQ:-empty}")
  printf 'HTTP %s%s' "$GT_HTTP" "${s:+ | $s}"
}

gt_record_reply() {
  local row=$1 what
  [ -n "${GT_RESULT:-}" ] || gt_author_error "gt_record_reply $row comes before any gt_call"
  if [ "$GT_RESULT" = unreadable ]; then
    gt_record "$row" inconclusive "unreadable reply: HTTP $GT_HTTP" "the reply was not JSON, so it could not be read"
  elif [ "$GT_RESULT" = accepted ]; then
    gt_record "$row" observed "${2:-$(gt_summary)}"
  elif [ "$GT_EXPECTED" = 1 ]; then
    gt_record "$row" observed "refused: HTTP $GT_HTTP${GT_ERROR:+ $GT_ERROR}"
  else
    what="HTTP $GT_HTTP${GT_ERROR:+ $GT_ERROR}${GT_ERROR_MESSAGE:+: $GT_ERROR_MESSAGE}"
    gt_record "$row" inconclusive "unexpected refusal: $what" "the input was not accepted, so this does not answer the question"
  fi
}
