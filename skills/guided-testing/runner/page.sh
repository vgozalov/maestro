# shellcheck shell=bash
# shellcheck disable=SC2034,SC2254
# Page steps. gt_page opens a local page holding a service's embedded component, tells the person
# what to do in it, asks what they saw, and records the answers as the step's rows through
# gt_record. The server is page-server.py (python3, standard library), the page around the
# component is page.html, and the component is the step's file in pages/. Sourced by engine.sh.

GT_PAGE_PID="" GT_PAGE_OUT="" GT_PAGE_PUBLIC=""
GT_PAGE_SESSION="" GT_PAGE_SESSION_JQ="" GT_PAGE_SESSION_NOTE="" GT_CALL_SESSION_JQ=""

# gt_page_decl TEST STEP: reads PAGE_<STEP> into GT_PD_* and prints one problem per line.
gt_page_decl() {
  local step=$2 decl=() line name value rows row seen=" " q
  GT_PD_FILE="" GT_PD_MINUTES="" GT_PD_KEY="" GT_PD_LEFT="" GT_PD_DO=() GT_PD_ASK=()
  case $step in "" | *[!A-Za-z0-9_]*) echo "step_$step: a page step's name has only letters, digits and _"; return ;; esac
  eval 'decl=(${PAGE_'"$step"'[@]+"${PAGE_'"$step"'[@]}"})'
  [ ${#decl[@]} -gt 0 ] || { echo "step_$step calls gt_page, but PAGE_$step is not declared"; return; }
  rows=" $(awk -F '\t' -v t="$1" -v s="$step" '$1 == t && $3 == s { printf "%s ", $2 }' "$GT_CATALOG")"
  for line in "${decl[@]}"; do
    name=${line%%:*} value=$(gt_trim "${line#*:}")
    [ "$name" != "$line" ] || name=""
    case $name in
      page)
        GT_PD_FILE=$value
        case $value in [a-z0-9]*.html) ;; *) echo "PAGE_$step: page $value is not a file name like card-form.html"; continue ;; esac
        case ${value%.html} in *[!a-z0-9-]*) echo "PAGE_$step: page $value is not a file name like card-form.html"; continue ;; esac
        [ -f "$GT_DIR/pages/$value" ] || echo "PAGE_$step: pages/$value is missing (copy templates/page.html)"
        ;;
      minutes)
        GT_PD_MINUTES=$value
        if ! gt_count "$value" || [ "$value" -gt 240 ]; then echo "PAGE_$step: minutes is whole minutes from 1 to 240, not $value"; fi
        ;;
      key)
        GT_PD_KEY=$value
        if [ "$value" != publishable ]; then
          echo "PAGE_$step: key is publishable, not $value"
        elif [ -z "${GT_PUBLIC_KEY_LABEL:-}" ] || [ -z "${GT_PUBLIC_KEY_TEST_PATTERNS:-}" ] || [ -z "${GT_PUBLIC_KEY_LIVE_PATTERNS:-}" ]; then
          echo "PAGE_$step: key: publishable needs GT_PUBLIC_KEY_LABEL, GT_PUBLIC_KEY_TEST_PATTERNS and GT_PUBLIC_KEY_LIVE_PATTERNS in service.sh"
        fi
        ;;
      do) if [ -n "$value" ]; then GT_PD_DO+=("$value"); else echo "PAGE_$step: a do: line is empty"; fi ;;
      ask)
        row=${value%%|*} q=${value#*|}
        q=${q%%|*}
        GT_PD_ASK+=("$value")
        case $rows in *" $row "*) ;; *) echo "PAGE_$step: ask $row is not a row of step $step (its rows:${rows% })"; continue ;; esac
        case $seen in *" $row "*) echo "PAGE_$step: ask $row is declared twice" ;; esac
        seen="$seen$row "
        [ "$value" != "$row" ] && [ -n "$(gt_trim "$q")" ] || echo "PAGE_$step: ask $row has no question (ask: ROW|QUESTION[|CHOICE...])"
        case "|${value#*|}|" in *"||"* | *"|cannot tell|"*) echo "PAGE_$step: ask $row has an empty choice or its own cannot tell (the page adds cannot tell)" ;; esac
        ;;
      left) GT_PD_LEFT=$value ;;
      *) echo "PAGE_$step: \"$line\" is not page:, minutes:, key:, do:, ask: or left:" ;;
    esac
  done
  case $seen in *" $GT_PD_LEFT "*) ;; *) [ -z "$GT_PD_LEFT" ] || echo "PAGE_$step: left: $GT_PD_LEFT is not one of this page's ask: rows" ;; esac
  [ -n "$GT_PD_FILE" ] || echo "PAGE_$step has no page: line (the component's file in pages/)"
  [ -n "$GT_PD_MINUTES" ] || echo "PAGE_$step has no minutes: line, and a page needs a time limit"
  [ ${#GT_PD_DO[@]} -gt 0 ] || echo "PAGE_$step has no do: line (what the person does in the page)"
  [ ${#GT_PD_ASK[@]} -gt 0 ] || echo "PAGE_$step has no ask: line (which question fills which row)"
}

# In gt_scan_test: the page steps of test $1 (where $2), and PAGE_ arrays no step uses; for gt check,
# the secret patterns the page server cannot use (python3 runs only then, and in the step itself).
gt_page_scan() {
  local step v pages=""
  while read -r step; do
    v=$(declare -f "step_$step") || continue
    case $v in *gt_page*) ;; *) continue ;; esac
    pages="$pages $step "
    gt_page_decl "$1" "$step" | while IFS= read -r v; do printf '%s: %s\n' "$2" "$v"; done
  done < <(awk -F '\t' -v t="$1" '$1 == t && !seen[$3]++ { print $3 }' "$GT_CATALOG")
  for v in $(compgen -A variable PAGE_); do
    case $pages in *" ${v#PAGE_} "*) ;; *) echo "$2: $v is declared, but no step_${v#PAGE_} of this test calls gt_page" ;; esac
  done
  [ -n "$pages" ] && [ -n "${GT_CHECKING:-}" ] || return 0
  if command -v python3 >/dev/null 2>&1; then
    gt_patterns | python3 -I "$GT_DIR/page-server.py" --patterns | while IFS= read -r v; do printf '%s: %s\n' "$2" "$v"; done
  else
    echo "$2: its page steps need python3, which is not installed here" >> "$GT_WARNINGS"
  fi
}

# Prints why KEY may not go to the page, or nothing.
gt_page_key_problem() {
  local k=$1 p ok=""
  [ -n "$k" ] || { echo "Nothing was pasted."; return; }
  set -f
  for p in $GT_PUBLIC_KEY_LIVE_PATTERNS; do
    case $k in $p) set +f; echo "That looks like a live key. It was refused and not kept; use the test-mode one."; return ;; esac
  done
  for p in $GT_PUBLIC_KEY_TEST_PATTERNS; do case $k in $p) ok=1 ;; esac; done
  set +f
  if gt_has_secret "$k"; then
    echo "That looks like the secret credential or another secret, not the publishable key. It was not kept."
  elif [ -z "$ok" ] || [[ $k == *[[:space:][:cntrl:]]* ]]; then
    echo "That is not $GT_PUBLIC_KEY_LABEL. It was not kept."
  fi
}

gt_page_ask_key() {
  { set +x; } 2>/dev/null
  local try=0 k why
  gt_say "This page needs $GT_PUBLIC_KEY_LABEL, which is meant to be public. The secret credential is never sent to the page."
  [ -z "${GT_PUBLIC_KEY_HELP:-}" ] || gt_say "Where to find it: $GT_PUBLIC_KEY_HELP"
  while [ "$try" -lt 3 ]; do
    try=$((try + 1)) k=""
    printf '  Paste it, then press Enter (nothing will show): '
    if ! IFS= read -rs k && [ -z "$k" ]; then
      printf '\n'
      gt_stop 3 "No answer: the input ended. Nothing from this step was recorded. Run gt $GT_TEST again."
    fi
    printf '\n'
    k=$(gt_trim "${k%"$GT_CR"}")
    why=$(gt_page_key_problem "$k")
    [ -n "$why" ] || { GT_PAGE_PUBLIC=$k; return 0; }
    gt_bad "$why"
  done
  return 1
}

# The server's settings, on its standard input: never an argument, the environment or a file.
gt_page_settings() {
  { set +x; } 2>/dev/null
  local a
  printf 'practice\t%s\nshell\t%s\npage\t%s\ntitle\t%s\nseconds\t%s\ngrace\t%s\n' "$GT_PRACTICE" "$GT_DIR/page.html" \
    "$GT_DIR/pages/$GT_PD_FILE" "$(gt_one_line "Test $GT_TEST. $TEST_TITLE")" "$1" "${GT_PAGE_GRACE:-30}"
  for a in "${GT_PD_DO[@]}"; do printf 'do\t%s\n' "$(gt_one_line "$a")"; done
  for a in "${GT_PD_ASK[@]}"; do printf 'ask\t%s\n' "$(gt_one_line "$a")"; done
  gt_patterns | while IFS= read -r a; do printf 'pattern\t%s\n' "$a"; done
  [ -z "$GT_PAGE_PUBLIC" ] || printf 'value\tpublishable\t%s\n' "$GT_PAGE_PUBLIC"
  [ -z "$GT_PAGE_SESSION" ] || printf 'value\tsession\t%s\n' "$GT_PAGE_SESSION"
}

# Stops the server and removes its output: on every way out of gt_run.
gt_page_end() {
  if [ -n "$GT_PAGE_PID" ]; then
    kill -TERM "$GT_PAGE_PID" 2>/dev/null
    wait "$GT_PAGE_PID" 2>/dev/null
    GT_PAGE_PID=""
  fi
  [ -z "$GT_PAGE_OUT" ] || rm -f "$GT_PAGE_OUT"
}

# Opens URL only for a person at a terminal, never in tests or CI.
gt_page_open() {
  [ -t 0 ] && [ -t 1 ] && [ -z "${CI:-}" ] || return 1
  if [ "$(uname)" = Darwin ]; then
    open "$1" >/dev/null 2>&1
  elif command -v xdg-open >/dev/null 2>&1; then
    (xdg-open "$1" >/dev/null 2>&1 &)
  else
    return 1
  fi
}

gt_page_all() {
  local a
  for a in "${GT_PD_ASK[@]}"; do gt_record "${a%%|*}" inconclusive "$1" "$2"; done
}

# gt_page_row ROW STATE COMPONENT REASON VALUE REPORTED LEFT_TO
gt_page_row() {
  local seen="no answer on the page" note="" said=${6:+; the component reported: $6} to=${7:-another address}
  [ -z "$5" ] || seen="answer on the page: $5"
  [ "$3" != failed ] || note="; the component did not load: $4"
  case $2 in
    closed) gt_record "$1" inconclusive "the page was closed before the answers were sent" "$seen$note$said"; return ;;
    limit) gt_record "$1" inconclusive "the page's $GT_PD_MINUTES-minute limit passed before the answers were sent" "$seen$note$said"; return ;;
    left)
      if [ "$1" = "$GT_PD_LEFT" ]; then gt_record "$1" observed "yes, the page went to $to" "the page left before the answers were sent$note$said"
      elif [ -n "$GT_PD_LEFT" ]; then gt_record "$1" inconclusive "the page went to another address before the answers were sent" "$seen$note$said"
      else gt_record "$1" inconclusive "the page went to $to before the answers were sent" "$seen$note$said"; fi
      return ;;
  esac
  [ "$3" != unknown ] || [ "$GT_PRACTICE" = 1 ] || note="; the page did not report that the component loaded"
  if [ "$3" = failed ]; then
    gt_record "$1" inconclusive "the component did not load: $4" "$seen, so this does not answer the question$said"
  elif [ "$(gt_lower "$5")" = "cannot tell" ]; then
    gt_record "$1" inconclusive "cannot tell" "the person could not tell$said"
  elif [ -z "$5" ]; then
    gt_record "$1" inconclusive "no answer" "the question was left empty on the page$said"
  else
    note=$note$said
    gt_record "$1" observed "$5" "${note#; }"
  fi
}

# gt_page: the running step's page, declared in PAGE_<step>. It counts as the step's question.
gt_page() {
  local p a i=0 url="" line kind x y z state="" comp=unknown reason="" said="" to="" secs rows=() vals=()
  [ -n "${GT_STEP:-}" ] || gt_author_error "gt_page runs only inside a step"
  [ $# -eq 0 ] || gt_author_error "gt_page takes no arguments: it shows PAGE_$GT_STEP"
  p=$(gt_page_decl "$GT_TEST" "$GT_STEP")
  [ -z "$p" ] || gt_author_error "${p%%"$GT_NL"*}"
  gt_page_decl "$GT_TEST" "$GT_STEP" >/dev/null
  GT_ASKED=1
  if [ -n "$GT_PAGE_SESSION_JQ" ] && [ -z "$GT_PAGE_SESSION" ]; then
    gt_page_all "no session for the page, so it was not opened" "the session call: $GT_PAGE_SESSION_NOTE"
    return 0
  fi
  GT_PAGE_PUBLIC=""
  if [ "$GT_PD_KEY" = publishable ]; then
    if [ "$GT_PRACTICE" = 1 ]; then
      GT_PAGE_PUBLIC=practice-publishable-key
    elif ! gt_page_ask_key; then
      gt_page_all "no publishable key was given, so the page was not opened" "three keys were refused"
      return 0
    fi
  fi
  command -v python3 >/dev/null 2>&1 ||
    gt_stop 3 "This step opens a page, and that needs python3, which was not found. Nothing from this step was recorded. Install python3, then run gt $GT_TEST again."
  secs=$((GT_PD_MINUTES * 60))
  ! gt_count "${GT_PAGE_SECONDS:-}" || secs=$GT_PAGE_SECONDS
  GT_PAGE_OUT="$GT_RUN/page.out"
  : > "$GT_PAGE_OUT"
  python3 -I "$GT_DIR/page-server.py" < <(gt_page_settings "$secs") > "$GT_PAGE_OUT" 2>/dev/null &
  GT_PAGE_PID=$!
  while [ "$i" -lt 300 ] && kill -0 "$GT_PAGE_PID" 2>/dev/null; do
    IFS= read -r line < "$GT_PAGE_OUT"
    case $line in "url$GT_TAB"http://127.0.0.1:*/) url=${line#url"$GT_TAB"} && break ;; esac
    i=$((i + 1))
    sleep 0.1
  done
  if [ -z "$url" ]; then
    line=$(awk -F '\t' '$1 == "error" { print $2; exit }' "$GT_PAGE_OUT")
    gt_page_end
    gt_stop 3 "The page did not start${line:+ ($line)}. Nothing from this step was recorded. Run gt $GT_TEST again."
  fi
  [ "$GT_PRACTICE" = 0 ] || gt_say "PRACTICE PAGE: a stand-in takes the place of the component, and the page loads nothing from outside this computer."
  if gt_page_open "$url"; then
    gt_ok "A page has opened in your browser. Do what it says there, one step at a time, then press Send answers."
  else
    gt_say "Open the page below in your browser, do what it says, one step at a time, then press Send answers."
  fi
  gt_say "If no page opened, copy this address into Safari, Chrome or Firefox: $url"
  gt_say "The page stops at $(gt_dclock $(($(gt_now) + secs))). Ctrl-C here stops it, and nothing from this step is saved."
  gt_say "The address opens the page once. If it says it is already open in another tab or browser and you did not open it there, press Ctrl-C: someone else may have opened it first."
  wait "$GT_PAGE_PID"
  GT_PAGE_PID=""
  while IFS=$GT_TAB read -r kind x y z; do
    case $kind in
      state) state=$x ;;
      component) comp=$x reason=$y ;;
      reported) said="${said:+$said; }$x" ;;
      left) to=$x ;;
      answer) rows+=("$x") vals+=("$y${z:+ $z}") ;;
    esac
  done < "$GT_PAGE_OUT"
  gt_page_end
  case $state in finished | closed | left | limit) ;; *) gt_stop 3 "The page stopped before it could save anything. Nothing from this step was recorded. Run gt $GT_TEST again." ;; esac
  case $state in
    finished) gt_ok "The answers from the page are saved." ;;
    closed) gt_warn "The page was closed before the answers were sent: its rows are saved as inconclusive." ;;
    left) gt_warn "The page went to another address before the answers were sent${to:+ ($to)}: its rows say so." ;;
    limit) gt_warn "The page's time ran out before the answers were sent: its rows are saved as inconclusive." ;;
  esac
  for a in "${GT_PD_ASK[@]}"; do
    i=0 x=""
    while [ "$i" -lt ${#rows[@]} ]; do
      [ "${rows[$i]}" != "${a%%|*}" ] || x=${vals[$i]}
      i=$((i + 1))
    done
    gt_page_row "${a%%|*}" "$state" "$comp" "$reason" "$x" "$said" "$to"
  done
}
