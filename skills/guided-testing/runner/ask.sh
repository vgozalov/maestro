# shellcheck shell=bash
# shellcheck disable=SC2034
# Output helpers and the prompts a test uses. Sourced by engine.sh.

GT_TAB=$'\t'
GT_CR=$'\r'
GT_NL=$'\n'

gt_paint() { if [ -t 1 ]; then printf '\033[%sm%s\033[0m' "$1" "$2"; else printf '%s' "$2"; fi; }
gt_say() { printf '  %s\n' "$*"; }
gt_ok() { printf '  %s %s\n' "$(gt_paint 32 '✓')" "$*"; }
gt_bad() { printf '  %s %s\n' "$(gt_paint 31 '✗')" "$*"; }
gt_warn() { printf '  %s %s\n' "$(gt_paint 33 '!')" "$*"; }
gt_look() { printf '  %s %s\n' "$(gt_paint 1 'Look at:')" "$*"; }

gt_todo() {
  local n=0 item
  printf '  %s\n' "$(gt_paint 1 'Do this by hand:')"
  for item in "$@"; do n=$((n + 1)) && printf '    %d. %s\n' "$n" "$item"; done
}

gt_lower() { printf '%s' "$1" | tr '[:upper:]' '[:lower:]'; }

gt_one_line() {
  local s=${1//$GT_TAB/ }
  s=${s//$GT_CR/ }
  printf '%s' "${s//$GT_NL/ }"
}

gt_trim() {
  local s=$1
  s=${s#"${s%%[![:space:]]*}"}
  printf '%s' "${s%"${s##*[![:space:]]}"}"
}

# Stops the command: nothing from the running step is kept. CODE 3 (stopped) or 4 (credential).
gt_stop() {
  [ -z "${GT_PENDING:-}" ] || rm -f "$GT_PENDING"
  gt_bad "$2" >&2
  exit "$1"
}

gt_author_error() {
  printf '  Author error in %s: %s\n' "${GT_TEST_FILE:-service.sh}" "$*" >&2
  [ -z "${GT_RUN:-}" ] || : > "$GT_RUN/author-error"
  [ -z "${GT_PENDING:-}" ] || rm -f "$GT_PENDING"
  exit 1
}

# Reads one line into GT_LINE; echoes it when stdin is not a terminal, unless $1 is quiet.
gt_read() {
  GT_LINE="" GT_ASKED=1
  if ! IFS= read -r GT_LINE && [ -z "$GT_LINE" ]; then
    printf '\n'
    gt_stop 3 "No answer: the input ended. Nothing from this step was recorded.${GT_TEST:+ Run gt $GT_TEST again.}"
  fi
  GT_LINE=${GT_LINE%"$GT_CR"}
  [ -t 0 ] || [ "${1:-}" = quiet ] || printf '%s\n' "$GT_LINE"
}

gt_ask_yes_no() {
  while :; do
    printf '  %s [y/n] ' "$1"
    gt_read
    case $(gt_lower "$(gt_trim "$GT_LINE")") in
      y | yes) GT_ANSWER=yes; return 0 ;;
      n | no) GT_ANSWER=no; return 0 ;;
    esac
    gt_say "Please type y or n, then press Enter."
  done
}

gt_ask_choice() {
  local question=$1 typed choice listed=""
  shift
  for choice in "$@"; do listed="${listed:+$listed, }$choice"; done
  while :; do
    printf '  %s (%s)\n  > ' "$question" "$listed"
    gt_read
    typed=$(gt_lower "$(gt_trim "$GT_LINE")")
    case $typed in y) typed=yes ;; n) typed=no ;; esac
    for choice in "$@"; do
      if [ "$typed" = "$(gt_lower "$choice")" ]; then GT_ANSWER=$choice; return 0; fi
    done
    gt_say "Please type one of: $listed"
  done
}

gt_ask_text() {
  while :; do
    printf '  %s\n  > ' "$1"
    gt_read quiet
    GT_ANSWER=$(gt_trim "$(gt_one_line "$GT_LINE")")
    if gt_has_secret "$GT_ANSWER"; then
      [ -t 0 ] || printf '(hidden)\n'
      gt_bad "That looks like a credential or secret, so it was not kept. Type the answer again without it."
      continue
    fi
    [ -t 0 ] || printf '%s\n' "$GT_ANSWER"
    return 0
  done
}

# gt_ask_time ROW Q: the time of an event, as YYYY-MM-DD HH:MM[:SS] local or ending in UTC or Z. Sets
# GT_ANSWER (UTC text) and GT_EVENT_AT (epoch), which the save of ROW weighs against gt_limit and no
# other row's save may take; "cannot tell" sets GT_ANSWER to it and GT_EVENT_AT to nothing.
gt_ask_time() {
  local s u re='^([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2})(:[0-9]{2})?$' e
  [ $# -eq 2 ] || gt_author_error "gt_ask_time ROW Q: the row the time belongs to, then the question"
  gt_own_row gt_ask_time "$1"
  [ -z "${GT_EVENT_ROW:-}" ] || [ "$GT_EVENT_ROW" = "$1" ] || gt_author_error "gt_ask_time $1: the time asked for $GT_EVENT_ROW was not used by saving $GT_EVENT_ROW"
  GT_EVENT_ROW=$1
  while :; do
    gt_ask_text "$2 Type YYYY-MM-DD HH:MM in your time zone ($(gt_date "$(gt_now)" %Z)), or end it with UTC; or type: cannot tell"
    GT_EVENT_AT="" s=$GT_ANSWER u="" e=""
    [ "$(gt_lower "$s")" != "cannot tell" ] || { GT_ANSWER="cannot tell" && return 0; }
    case $s in *Z) s=${s%Z} u=1 ;; *" UTC" | *" utc") s=${s% ???} u=1 ;; esac
    s=${s/T/ }
    [[ ! $s =~ $re ]] || e=$([ -z "$u" ] || export TZ=UTC0; gt_parse_time "${BASH_REMATCH[1]}${BASH_REMATCH[2]:-:00}")
    if [ -z "$e" ]; then
      gt_say "Type the date and time as YYYY-MM-DD HH:MM, for example $(gt_date "$(gt_now)" '%Y-%m-%d %H:%M')."
    elif [ "$e" -gt "$(gt_now)" ]; then
      gt_say "That time is in the future. Type the time the log shows."
    else
      GT_EVENT_AT=$e GT_ANSWER=$(gt_fmt "$e" '%Y-%m-%d %H:%M UTC')
      return 0
    fi
  done
}

gt_ask_enter() {
  printf '  %s ' "${1:-Press Enter when done.}"
  gt_read
}
