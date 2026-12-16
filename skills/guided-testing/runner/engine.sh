#!/usr/bin/env bash
# shellcheck source-path=SCRIPTDIR
set +x
# The guided-testing engine: runs a test's steps, records rows, derives each test's state and
# builds results.md. Usage: bash engine.sh [--practice] COMMAND [ARGS] (the person types gt COMMAND).
# Test files are author code, so -e, -u and pipefail stay off.
set +a +C +e +f +u
set +o pipefail
umask 077

GT_RUNNER_VERSION=1
GT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=ask.sh
. "$GT_DIR/ask.sh"
# shellcheck source=calls.sh
. "$GT_DIR/calls.sh"
# shellcheck source=rows.sh
. "$GT_DIR/rows.sh"
# shellcheck source=credential.sh
. "$GT_DIR/credential.sh"
# shellcheck source=page.sh
. "$GT_DIR/page.sh"

gt_help() {
  cat <<'HELP'
Guided testing (source start.sh once per terminal, then):
  gt status        what is done, what is waiting, what to run next
  gt 1             run test 1 (gt 2, gt 3 ...): it says what it does, asks you, records answers
  gt 1 --now       run a waiting step of test 1 before it is due
  gt redo 2 2.3    answer one row again: says what it discards, asks, then runs test 2 again
  gt redo 2        run test 2 again from the start (asks first)
  gt note TEXT     add a note to the results
  gt send          build results.md, checked for secrets, and print its path
  gt scrub         replace anything secret-shaped in the saved files with REDACTED
  gt check         check service.sh and the test files
  gt forget        remove the credential from this terminal
If the service does not answer, nothing from the running step is recorded: run the same test again.
HELP
}

gt_load_service() {
  [ -f "$GT_DIR/service.sh" ] || { gt_bad "No service.sh in $GT_DIR: run install-runner.sh again."; exit 1; }
  # shellcheck source=/dev/null
  . "$GT_DIR/service.sh"
  { set +xv; } 2>/dev/null
  case ${GT_SUITE:-} in "" | *[!a-z0-9-]*) gt_bad "service.sh: GT_SUITE must be lowercase letters, digits and dashes."; exit 1 ;; esac
}

gt_open_state() {
  GT_STATE="${GT_STATE_HOME:-$HOME/.guided-testing}/$GT_SUITE"
  [ "$GT_PRACTICE" = 0 ] || GT_STATE="$GT_STATE-practice"
  GT_RUN="$GT_STATE/run" GT_ROWS="$GT_STATE/rows.tsv"
  GT_PENDING="$GT_RUN/pending.tsv" GT_CATALOG="$GT_RUN/catalog.tsv" GT_DERIVED="$GT_RUN/derived.tsv"
  GT_FILES="$GT_RUN/files.tsv" GT_TESTS="$GT_RUN/tests.tsv" GT_PROBLEMS="$GT_RUN/problems.txt" GT_VERDICTS="$GT_RUN/verdicts.tsv"
  GT_WARNINGS="$GT_RUN/warnings.txt"
  mkdir -p "$GT_STATE" && chmod 700 "$GT_STATE" || exit 1
  rm -rf "$GT_RUN"
  mkdir "$GT_RUN"
  [ -s "$GT_ROWS" ] || printf '%s\n' "$GT_ROWS_HEADER" > "$GT_ROWS"
  touch "$GT_STATE/notes.tsv" "$GT_STATE/calls.log"
}

# Tracing prints what the runner handles, the credential included: check refuses set -x and set -v.
gt_traces() {
  grep -qE '^[^#]*(^|[;&|({[:space:]])set([[:space:]]+-[A-Za-z]+)*[[:space:]]+(-[A-Za-z]*[xv]|-o[[:space:]]*(xtrace|verbose))' "$1" &&
    echo "$2: tracing (set -x or set -v) would print what the runner handles, the credential included; remove it"
}

gt_service_problems() {
  local v
  for v in GT_SERVICE_NAME GT_BASE_URL GT_CREDENTIAL_TEST_PATTERNS; do
    [ -n "${!v:-}" ] || echo "service.sh: $v is missing or empty"
  done
  [ -z "${GT_BASE_URL:-}" ] || gt_url_problem | sed 's/^/service.sh: /'
  gt_traces "$GT_DIR/service.sh" service.sh
  case " ${GT_CREDENTIAL_TEST_PATTERNS:-} " in
    *" * "*) declare -F service_confirm_sandbox >/dev/null || echo "service.sh: a test pattern of * needs service_confirm_sandbox" ;;
  esac
}

# In a subshell: catalog lines (N ID STEP DEPS QUESTION), one tests.tsv line, problems on stdout.
gt_scan_test() {
  local e id step q deps front rest v bars where="Test $1 (${2##*/})" re='^[0-9]+\.[0-9]+$' list
  # shellcheck source=/dev/null
  . "$2" >/dev/null 2>&1
  { set +xv; } 2>/dev/null
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$(gt_one_line "${TEST_TITLE:--}")" "$(gt_one_line "${TEST_ASSUMPTION:--}")" \
    "$(gt_one_line "${TEST_SPEC_REF:--}")" "$(gt_one_line "${TEST_FALLBACK:--}")" "$(gt_one_line "${TEST_DOCS:--}")" "${TEST_MINUTES:--}" >> "$GT_TESTS"
  for v in TEST_TITLE TEST_ASSUMPTION TEST_SPEC_REF TEST_FALLBACK TEST_DOCS; do
    [ -n "${!v:-}" ] || echo "$where: $v is missing or empty"
  done
  declare -F test_verdict >/dev/null || echo "$where: test_verdict is missing"
  [ -n "${TEST_ROWS[*]:-}" ] || echo "$where: TEST_ROWS is empty"
  for e in ${TEST_ROWS[@]+"${TEST_ROWS[@]}"}; do
    bars=${e//[!|]/}
    if [ ${#bars} -lt 3 ]; then echo "$where: row \"$e\" is not ID|STEP|QUESTION|DEPS"; continue; fi
    deps=${e##*|} front=${e%|*}
    id=${front%%|*} rest=${front#*|}
    step=${rest%%|*} q=${rest#*|}
    read -r -a list <<< "$deps"
    [[ $id =~ $re ]] || echo "$where: row id $id is not N.M"
    [ "${id%%.*}" = "$1" ] || echo "$where: row $id does not start with $1, the file's number"
    declare -F "step_$step" >/dev/null || echo "$where: row $id names step_$step, which is not defined"
    printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$id" "$step" "${list[*]:-}" "$(gt_one_line "${q:--}")" >> "$GT_CATALOG"
  done
  gt_traces "$2" "$where"
  while read -r step; do
    v=$(declare -f "step_$step") || continue
    case $v in *gt_wait*) case $v in *gt_limit*) ;; *) echo "$where: step_$step calls gt_wait without gt_limit" ;; esac ;; esac
    if printf '%s\n' "$v" | grep -E 'gt_call .*[[:space:]]POST[[:space:]]' | grep -qv -- --idem; then
      echo "$where: step_$step sends a POST without --idem, so a rerun after a stop may create it twice" >> "$GT_WARNINGS"
    fi
  done < <(awk -F '\t' -v t="$1" '$1 == t && !seen[$3]++ { print $3 }' "$GT_CATALOG")
  gt_page_scan "$1" "$where"
}

gt_build_catalog() {
  local f b n
  : > "$GT_CATALOG"
  : > "$GT_TESTS"
  : > "$GT_WARNINGS"
  gt_service_problems > "$GT_PROBLEMS"
  for f in "$GT_DIR"/tests/*.sh; do
    [ -f "$f" ] || continue
    b=${f##*/} n=${f##*/}
    n=${n%%[!0-9]*}
    case $n in
      "" | 0 | 00 | [0-9][0-9][0-9]*) echo "tests/$b: the name must start with the test number, 01 to 99 (01-slug.sh)" >> "$GT_PROBLEMS" ;;
      *) printf '%s\t%s\n' $((10#$n)) "$f" ;;
    esac
  done | sort -n -k 1,1 > "$GT_FILES"
  while IFS=$GT_TAB read -r n f; do
    (gt_scan_test "$n" "$f") >> "$GT_PROBLEMS"
  done < "$GT_FILES"
  awk -F '\t' '{ if ($2 in seen) print "Test " $1 ": row " $2 " is declared twice"; seen[$2] = 1; t[NR] = $1; id[NR] = $2; dp[NR] = $4 }
    END { for (i = 1; i <= NR; i++) { m = split(dp[i], d, " "); for (j = 1; j <= m; j++) if (!(d[j] in seen)) print "Test " t[i] ": row " id[i] " depends on " d[j] ", which names no row" } }' \
    "$GT_CATALOG" >> "$GT_PROBLEMS"
}

gt_test_file() { awk -F '\t' -v n="$1" '$1 == n { print $2; exit }' "$GT_FILES"; }
gt_tfield() { awk -F '\t' -v n="$1" -v c="$2" '$1 == n { print $c; exit }' "$GT_TESTS"; }
gt_vfield() { awk -F '\t' -v n="$1" -v c="$2" '$1 == n { print $c; exit }' "$GT_VERDICTS"; }
gt_dfield() { awk -F '\t' -v k="$1" -v r="$2" -v c="$3" '$1 == k && ($1 == "T" ? $2 : $3) == r { print $c; exit }' "$GT_DERIVED"; }
gt_plural() { if [ "$1" = 1 ]; then printf '1 %s was' "$2"; else printf '%s %ss were' "$1" "$2"; fi; }

gt_load_test() {
  GT_TEST=$1 GT_TEST_FILE=$2
  # shellcheck source=/dev/null
  . "$2"
  { set +xv; } 2>/dev/null
  GT_DEPS=" $(awk -F '\t' -v t="$1" '$1 == t && $4 != "" { printf "%s ", $4 }' "$GT_CATALOG")"
}

# STATE DUE WAIT_ROW of a step's rows (STATE done|todo|waiting).
gt_step_info() {
  awk -F '\t' -v t="$GT_TEST" -v s="$1" '
    FNR == NR { if ($1 == t && $3 == s) want[$2] = 1; next }
    { cur[$4] = $0 }
    END {
      st = "done"; due = wr = "-"
      for (r in want) {
        if (!(r in cur) || split(cur[r], f, "\t") && f[5] == "discarded") { if (st == "done") st = "todo" }
        else if (f[5] == "waiting") { st = "waiting"; if (wr == "-" || f[8] + 0 < due + 0) { wr = r; due = f[8] } }
      }
      print st, due, wr
    }' "$GT_CATALOG" "$GT_ROWS"
}

gt_print_wait() {
  printf '\n  %s %s until %s (limit %s). Run gt %s again after that.\n' "$(gt_paint 1 'Waiting:')" "$(gt_col "$1" 6)" \
    "$(gt_dclock "$(gt_col "$1" 8)")" "$(gt_dclock "$(gt_col "$1" 10)")" "$GT_TEST"
}

gt_run() {
  local n=$((10#$1)) flag=${2:-} file steps step st due wr now waited=""
  gt_build_catalog
  file=$(gt_test_file "$n")
  [ -n "$file" ] || { gt_bad "There is no test $n. See: gt status"; exit 1; }
  if grep -E "^(Test ${n}[ :]|service.sh)" "$GT_PROBLEMS" > "$GT_RUN/p"; then
    gt_bad "Fix these first (gt check lists every problem):"
    sed 's/^/    /' "$GT_RUN/p"
    exit 1
  fi
  gt_load_test "$n" "$file"
  printf '\n%s\n  About %s minutes.\n\n' "$(gt_paint 1 "Test $n. $TEST_TITLE")" "${TEST_MINUTES:-a few}"
  trap 'gt_page_end; rm -f "$GT_PENDING"' EXIT
  trap 'gt_page_end; rm -f "$GT_PENDING"; exit 130' INT
  trap 'gt_page_end; rm -f "$GT_PENDING"; exit 143' TERM HUP
  steps=$(awk -F '\t' -v t="$n" '$1 == t && !seen[$3]++ { print $3 }' "$GT_CATALOG")
  for step in $steps; do
    now=$(gt_now)
    read -r st due wr <<EOF
$(gt_step_info "$step")
EOF
    if [ "$st" = "done" ]; then gt_say "Already done: step $step."; continue; fi
    if [ "$st" != waiting ] || [ "$due" -le "$now" ] || [ "$flag" = --now ]; then
      GT_STEP=$step GT_ASKED="" GT_LIMIT_END="" GT_EVENT_AT="" GT_EVENT_ROW="" GT_PAGE_SESSION="" GT_PAGE_SESSION_JQ=""
      : > "$GT_PENDING"
      "step_$step"
      [ ! -f "$GT_RUN/author-error" ] || exit 1
      [ -z "$GT_EVENT_ROW" ] || gt_author_error "gt_ask_time $GT_EVENT_ROW: step $step ended without saving $GT_EVENT_ROW, so the time was not used"
      wr=$(awk -F '\t' '$5 == "waiting" { r = $4 } END { print r }' "$GT_PENDING")
      cat "$GT_PENDING" >> "$GT_ROWS"
      rm -f "$GT_PENDING"
      GT_STEP=""
    fi
    if [ -n "$wr" ] && [ "$wr" != - ]; then
      gt_print_wait "$wr"
      waited=1
      break
    fi
  done
  gt_derive
  if [ -z "$waited" ]; then
    gt_compute_verdict
    printf '\n  %s %s%s\n' "$(gt_paint 1 'Verdict:')" "$V_WORD" "${V_TEXT:+: $V_TEXT}"
    [ "$V_WORD" != "does not hold" ] || printf '  %s %s\n' "$(gt_paint 1 'Fallback TRIGGERED:')" "$TEST_FALLBACK"
  fi
  printf '  %s %s\n' "$(gt_paint 1 'Next:')" "$(gt_next)"
}

# gt_evidence_row COLUMN WORDS: the first evidence row whose derived COLUMN is one of WORDS.
gt_evidence_row() {
  awk -F '\t' -v rows=" $V_ROWS " -v c="$1" -v w=" $2 " '$1 == "R" && index(rows, " " $3 " ") && index(w, " " $c " ") { print $3; exit }' "$GT_DERIVED"
}

# Sets V_WORD, V_TEXT and V_ROWS for the loaded test from derived.tsv and its test_verdict.
gt_compute_verdict() {
  local st miss r l
  st=$(gt_dfield T "$GT_TEST" 3) miss=$(gt_dfield T "$GT_TEST" 4)
  V_TEXT="" V_ROWS=""
  case $st in
    notrun) V_WORD="not run"; return 0 ;;
    waiting) V_WORD=waiting; return 0 ;;
    partial) V_WORD=incomplete V_TEXT="$miss not run"; return 0 ;;
  esac
  GT_VERDICT="" GT_VERDICT_TEXT="" GT_VERDICT_ROWS=""
  GT_IN_VERDICT=1
  ! declare -F test_verdict >/dev/null || test_verdict >/dev/null
  GT_IN_VERDICT=0
  V_ROWS=${GT_VERDICT_ROWS:-$(awk -F '\t' -v n="$GT_TEST" '$1 == "R" && $2 == n { printf "%s%s", s, $3; s = " " }' "$GT_DERIVED")}
  V_TEXT=$(gt_one_line "$GT_VERDICT_TEXT")
  case $GT_VERDICT in
    "") V_WORD=inconclusive V_TEXT="test_verdict gave no verdict" ;;
    does-not-hold)
      V_WORD="does not hold" r=$(gt_evidence_row 4 inconclusive)
      [ -z "$r" ] || V_WORD=inconclusive V_TEXT="$V_TEXT (row $r is inconclusive, so this is not a no)"
      ;;
    holds)
      V_WORD=holds r=$(gt_evidence_row 4 inconclusive) l=$(gt_evidence_row 13 "late event-late event-early")
      if [ -n "$r" ]; then V_WORD=inconclusive V_TEXT="$V_TEXT (row $r is inconclusive, so this is not a yes)"
      elif [ -n "$l" ]; then V_WORD=inconclusive V_TEXT="$V_TEXT (row $l was not shown to be within its limit, so this is not a yes)"; fi
      ;;
    *) V_WORD=$GT_VERDICT ;;
  esac
}

gt_verdicts() {
  local n f
  : > "$GT_VERDICTS"
  while IFS=$GT_TAB read -r n f; do
    (
      gt_load_test "$n" "$f" >/dev/null 2>&1
      gt_compute_verdict 2>/dev/null
      printf '%s\t%s\t%s\t%s\n' "$n" "$V_WORD" "${V_TEXT:--}" "${V_ROWS:--}"
    ) >> "$GT_VERDICTS"
  done < "$GT_FILES"
}

gt_next() {
  local kind n x
  read -r kind n x <<EOF
$(awk -F '\t' -v now="$(gt_now)" '
  $1 == "R" && $11 != "-" && stale == "" { stale = $2 " " $3 }
  $1 == "T" && $3 == "waiting" && $6 + 0 <= now + 0 && due == "" { due = $2 }
  $1 == "T" && $3 == "waiting" && $6 + 0 > now + 0 && later == "" { later = $2 " " $6 }
  $1 == "T" && $3 == "notrun" && notrun == "" { notrun = $2 }
  $1 == "T" && $3 == "partial" && partial == "" { partial = $2 }
  END {
    if (due != "") print "run", due; else if (stale != "") print "redo", stale
    else if (notrun != "") print "run", notrun; else if (partial != "") print "run", partial
    else if (later != "") print "later", later; else print "send"
  }' "$GT_DERIVED")
EOF
  case $kind in
    run) printf 'gt %s' "$n" ;;
    redo) printf 'gt redo %s %s' "$n" "$x" ;;
    later) printf 'gt %s after %s (or gt send now, and again later)' "$n" "$(gt_dclock "$x")" ;;
    *) printf 'gt send' ;;
  esac
}

gt_seq_saved() { awk -F '\t' -v s="$1" '$1 == s { print $2; exit }' "$GT_ROWS" "$GT_STATE/notes.tsv"; }

gt_status() {
  local _ n st miss wr due dl what stale label sent top line
  gt_build_catalog
  gt_derive
  gt_verdicts
  [ -s "$GT_FILES" ] || gt_say "No tests yet: add them to $GT_DIR/tests/."
  [ ! -s "$GT_PROBLEMS" ] || gt_warn "Some test files have problems: gt check lists them."
  printf '\n'
  while IFS=$GT_TAB read -r _ n st miss wr due dl what stale; do
    case $st in
      notrun) label="not run" ;;
      waiting) label="waiting until $(gt_dclock "$due") ($what, limit $(gt_dclock "$dl"))" ;;
      partial) label="partly done ($miss not run)" ;;
      *) label="done: $(gt_vfield "$n" 2)" ;;
    esac
    [ "$stale" = 0 ] || label="$label (stale)"
    printf '  %-3s %s\n      %s\n' "$n" "$(gt_tfield "$n" 3)" "$label"
  done < <(awk -F '\t' '$1 == "T"' "$GT_DERIVED")
  while IFS= read -r line; do gt_warn "$line"; done < <(gt_stale_lines)
  sent=$(cat "$GT_STATE/sent-seq" 2>/dev/null)
  top=$(gt_max_seq)
  if [ -n "$sent" ] && [ "$top" -gt "$sent" ]; then
    gt_warn "results.md is older than the newest saved row (saved $(gt_saved_clock "$(gt_seq_saved "$top")")). Run: gt send"
  fi
  printf '\n  Next: %s\n' "$(gt_next)"
}

gt_redo() {
  local n=${1:-} row=${2:-} file seed="" kind t r o others=""
  case $n in [0-9] | [0-9][0-9]) n=$((10#$n)) ;; *) gt_bad "Usage: gt redo N (the whole test) or gt redo N ROW (one row and what depends on it)"; exit 1 ;; esac
  gt_build_catalog
  file=$(gt_test_file "$n")
  [ -n "$file" ] || { gt_bad "There is no test $n. See: gt status"; exit 1; }
  if [ -n "$row" ]; then
    seed=$(awk -F '\t' -v t="$n" -v r="$row" '$1 == t && $2 == r { print $3 }' "$GT_CATALOG")
    [ -n "$seed" ] || { gt_bad "$row is not a row of test $n. Its rows: $(awk -F '\t' -v t="$n" '$1 == t { printf "%s ", $2 }' "$GT_CATALOG")"; exit 1; }
  fi
  gt_derive
  awk -F '\t' -v n="$n" -v seed="$seed" -v OFS='\t' '
    { t[NR] = $1; id[NR] = $2; st[NR] = $3; dp[NR] = " " $4 " " }
    END {
      for (i = 1; i <= NR; i++) if (t[i] == n && (seed == "" || st[i] == seed)) sel[id[i]] = 1
      do {
        ch = 0
        for (i = 1; i <= NR && !ch; i++) if (t[i] == n && !(id[i] in sel)) for (r in sel) if (index(dp[i], " " r " ")) {
          for (j = 1; j <= NR; j++) if (t[j] == n && st[j] == st[i]) sel[id[j]] = 1
          ch = 1
          break
        }
      } while (ch)
      for (i = 1; i <= NR; i++) {
        if (t[i] == n) { if (id[i] in sel) print "D", t[i], id[i]; continue }
        for (r in sel) if (index(dp[i], " " r " ")) { print "O", t[i], id[i]; break }
      }
    }' "$GT_CATALOG" > "$GT_RUN/redo"
  : > "$GT_RUN/discard"
  printf '\n  gt redo %s%s discards:\n' "$n" "${row:+ $row}"
  while IFS=$GT_TAB read -r kind t r; do
    o=$(gt_dfield R "$r" 4)
    [ "$o" != notrun ] || continue
    if [ "$kind" = O ]; then others="$others    gt redo $t $r$GT_NL"; continue; fi
    printf '%s\n' "$r" >> "$GT_RUN/discard"
    printf '    %s %s "%s" saved %s\n' "$r" "$o" "$(gt_dfield R "$r" 7)" "$(gt_saved_clock "$(gt_dfield R "$r" 6)")"
  done < "$GT_RUN/redo"
  [ -s "$GT_RUN/discard" ] || { gt_say "nothing: no row of it is recorded. Run: gt $n"; return 0; }
  [ -z "$others" ] || printf '  Rows in other tests that used these must run again afterwards:\n%s' "$others"
  gt_ask_yes_no "Discard these and run gt $n again now?"
  [ "$GT_ANSWER" = yes ] || { gt_say "Nothing was changed."; return 0; }
  while IFS= read -r r; do gt_save "$r" discarded - - - - - - "$GT_ROWS"; done < "$GT_RUN/discard"
  gt_ok "Discarded (the earlier answers stay in the history). Running gt $n again."
  gt_run "$n"
  [ -z "$others" ] || printf '\n  Rows in other tests that used these must run again:\n%s' "$others"
}

gt_note() {
  local text
  text=$(gt_trim "$(gt_one_line "$*")")
  [ -n "$text" ] || { gt_bad "Usage: gt note TEXT"; exit 1; }
  ! gt_has_secret "$text" || { gt_bad "That looks like a credential or secret, so the note was not kept."; exit 1; }
  printf '%s\t%s\t-\t%s\n' "$(($(gt_max_seq) + 1))" "$(gt_stamp)" "$(gt_tsv "$text")" >> "$GT_STATE/notes.tsv"
  gt_ok "Note saved."
}

gt_md() {
  local s=$1 bar='\|'
  [ "$s" != - ] || s=""
  printf '%s' "${s//|/$bar}"
}

gt_open_rows() {
  local _ n id o due dl cur="" acc=""
  while IFS=$GT_TAB read -r _ n id o due dl; do
    if [ "$n" != "$cur" ]; then
      [ -z "$acc" ] || printf -- '- Test %s: %s\n' "$cur" "$acc"
      cur=$n acc=""
      [ "$(gt_dfield T "$n" 3)" != notrun ] || acc="not run"
    fi
    case $acc:$o in
      "not run:"*) ;;
      *:notrun) acc="${acc:+$acc, }$id not run" ;;
      *:waiting) acc="${acc:+$acc, }$id waiting until $(gt_dclock "$due") (limit $(gt_dclock "$dl"))" ;;
    esac
  done < <(awk -F '\t' -v OFS='\t' '$1 == "R" { print $1, $2, $3, $4, $9, $10 }' "$GT_DERIVED")
  [ -z "$acc" ] || printf -- '- Test %s: %s\n' "$cur" "$acc"
}

gt_attention() {
  local _ n id o seq sav ans det due dl st miss wr what re='checked [0-9]+ h [0-9]+ min after start, limit [0-9]+ min'
  gt_stale_lines | sed 's/^/- /'
  while IFS=$GT_TAB read -r _ n st miss wr due dl what _; do
    [ "$st" != waiting ] || printf -- '- Test %s is waiting for %s (next check %s, limit %s). Run: gt %s after that.\n' "$n" "$what" "$(gt_dclock "$due")" "$(gt_dclock "$dl")" "$n"
  done < <(awk -F '\t' '$1 == "T"' "$GT_DERIVED")
  while IFS=$GT_TAB read -r _ n id o seq sav ans det _; do
    case $det in "limit reached:"*) printf -- '- Test %s, row %s reached its wait limit: %s\n' "$n" "$id" "$ans" ;; esac
    if [[ $det =~ $re ]]; then printf -- '- Test %s, row %s was checked after its wait limit (%s): %s\n' "$n" "$id" "${BASH_REMATCH[0]}" "$ans"; fi
    [ "$o" != inconclusive ] || printf -- '- Test %s, row %s is inconclusive: %s\n' "$n" "$id" "$ans"
  done < <(awk -F '\t' '$1 == "R"' "$GT_DERIVED")
  while IFS=$GT_TAB read -r _ n st miss _; do
    case $st in
      notrun) printf -- '- Test %s not run. Run: gt %s\n' "$n" "$n" ;;
      partial) printf -- '- Test %s is partly done (%s not run). Run: gt %s\n' "$n" "$miss" "$n" ;;
    esac
  done < <(awk -F '\t' '$1 == "T"' "$GT_DERIVED")
}

gt_test_section() {
  local n=$1 word text _ id o sav ans det due dl q
  word=$(gt_vfield "$n" 2) text=$(gt_vfield "$n" 3)
  [ "$text" != - ] || text=""
  printf '\n## Test %s. %s\n\n' "$n" "$(gt_tfield "$n" 3)"
  printf -- '- Assumption: %s\n- Spec: %s\n- Fallback if it does not hold: %s\n- Requests checked against: %s\n- Verdict: **%s**%s\n\n' \
    "$(gt_tfield "$n" 4)" "$(gt_tfield "$n" 5)" "$(gt_tfield "$n" 6)" "$(gt_tfield "$n" 7)" "$word" "${text:+: $text}"
  printf '| Row | Question | Outcome | Answer | Detail | Saved (UTC) |\n| --- | --- | --- | --- | --- | --- |\n'
  while IFS=$GT_TAB read -r _ _ id o _ sav ans det due dl _ q _; do
    case $o in
      notrun) o="not run" ;;
      waiting) det="next check $(gt_dclock "$due"), limit $(gt_dclock "$dl")" ;;
    esac
    printf '| %s | %s | %s | %s | %s | %s |\n' "$id" "$(gt_md "$q")" "$o" "$(gt_md "$ans")" "$(gt_md "$det")" "$(gt_md "$(gt_saved "$sav")")"
  done < <(awk -F '\t' -v n="$n" '$1 == "R" && $2 == n' "$GT_DERIVED")
  awk -F '\t' -v n="$n" -v OFS='\t' '
    $3 == n { k++; L[k] = $0; r[k] = $4 }
    END {
      for (i = 1; i <= k; i++) {
        split(L[i], f, "\t")
        if (f[5] == "discarded") continue
        for (j = i + 1; j <= k; j++) if (r[j] == r[i]) { split(L[j], g, "\t"); print f[4], f[5], f[6], f[2], g[2]; break }
      }
    }' "$GT_ROWS" > "$GT_RUN/history"
  [ -s "$GT_RUN/history" ] || return 0
  printf '\nEarlier values:\n\n| Row | Outcome | Answer | Saved (UTC) | Replaced (UTC) |\n| --- | --- | --- | --- | --- |\n'
  while IFS=$GT_TAB read -r id o ans sav due; do
    printf '| %s | %s | %s | %s | %s |\n' "$id" "$o" "$(gt_md "$ans")" "$(gt_saved "$sav")" "$(gt_saved "$due")"
  done < "$GT_RUN/history"
}

gt_results() {
  local top=$1 open=$2 n f word stale fb attention c_h=0 c_d=0 c_i=0 c_w=0 c_p=0 c_n=0 total=0
  printf '# Guided test results: %s\n\n' "$GT_SERVICE_NAME"
  if [ "$open" != 0 ]; then
    printf '**PARTIAL RESULTS: sent while %s open. Verdicts of the tests listed here are not final.**\n\n' "$(gt_plural "$open" row)"
    gt_open_rows
    printf '\n'
  fi
  [ "$GT_PRACTICE" = 0 ] || printf '**PRACTICE RUN: canned replies, nothing was sent. These results say nothing about the service, and practice does not prove the requests are valid.**\n\n'
  while IFS=$GT_TAB read -r n f; do
    total=$((total + 1))
    case $(gt_vfield "$n" 2) in
      holds) c_h=$((c_h + 1)) ;; "does not hold") c_d=$((c_d + 1)) ;; waiting) c_w=$((c_w + 1)) ;;
      incomplete) c_p=$((c_p + 1)) ;; "not run") c_n=$((c_n + 1)) ;; *) c_i=$((c_i + 1)) ;;
    esac
  done < "$GT_FILES"
  printf -- '- Built: %s UTC, runner v%s\n- Run tag: %s\n' "$(gt_fmt "$(gt_now)" '%Y-%m-%d %H:%M')" "$GT_RUNNER_VERSION" "$(cat "$GT_STATE/run-tag" 2>/dev/null || echo none)"
  if [ "$top" = 0 ]; then printf -- '- Rows up to: #0, nothing saved yet\n'; else printf -- '- Rows up to: #%s, saved %s UTC\n' "$top" "$(gt_saved "$(gt_seq_saved "$top")")"; fi
  printf -- '- Tests: %s (%s holds, %s does not hold, %s inconclusive, %s waiting, %s incomplete, %s not run)\n' "$total" "$c_h" "$c_d" "$c_i" "$c_w" "$c_p" "$c_n"
  printf '\n## Summary\n\n| Test | Assumption | Spec | Verdict | Fallback |\n| --- | --- | --- | --- | --- |\n'
  while IFS=$GT_TAB read -r n f; do
    word=$(gt_vfield "$n" 2) stale=""
    [ "$(gt_dfield T "$n" 9)" = 0 ] || stale=" (stale)"
    case $word in holds) fb="not needed" ;; "does not hold") fb="**TRIGGERED**: $(gt_tfield "$n" 6)" ;; *) fb="open until settled" ;; esac
    printf '| %s | %s | %s | %s | %s |\n' "$n" "$(gt_md "$(gt_tfield "$n" 4)")" "$(gt_md "$(gt_tfield "$n" 5)")" "${word:-inconclusive}$stale" "$(gt_md "$fb")"
  done < "$GT_FILES"
  printf '\n## Fallbacks triggered\n\n'
  awk -F '\t' '$2 == "does not hold" { print $1 }' "$GT_VERDICTS" > "$GT_RUN/fallbacks"
  [ -s "$GT_RUN/fallbacks" ] || printf 'None.\n'
  while IFS= read -r n; do
    f=$(gt_vfield "$n" 4)
    printf -- '- **Test %s** (%s): %s Why: %s (rows %s)\n' "$n" "$(gt_tfield "$n" 5)" "$(gt_tfield "$n" 6)" "$(gt_vfield "$n" 3)" "${f// /, }"
  done < "$GT_RUN/fallbacks"
  attention=$(gt_attention)
  printf '\n## Needs attention\n\n%s\n' "${attention:-Nothing.}"
  while IFS=$GT_TAB read -r n f; do gt_test_section "$n"; done < "$GT_FILES"
  printf '\n## Notes\n\n'
  [ -s "$GT_STATE/notes.tsv" ] || printf 'None.\n'
  while IFS=$GT_TAB read -r _ f _ word; do
    printf -- '- %s UTC: %s\n' "$(gt_saved "$f")" "$word"
  done < "$GT_STATE/notes.tsv"
}

gt_secret_lines() {
  { set +x; } 2>/dev/null
  local i=0 line
  {
    gt_grep_secret -n "$1" | cut -d: -f1
    if [ -n "${GT_CREDENTIAL:-}" ]; then
      while IFS= read -r line; do
        i=$((i + 1))
        case $line in *"$GT_CREDENTIAL"*) echo "$i" ;; esac
      done < "$1"
    fi
  } | sort -nu | tr '\n' ' '
}

gt_send() {
  local out="$GT_RUN/results.md" final="$GT_STATE/results.md" top open hits
  gt_build_catalog
  gt_derive
  gt_verdicts
  top=$(gt_max_seq)
  open=$(awk -F '\t' '$1 == "R" && ($4 == "notrun" || $4 == "waiting") { k++ } END { print k + 0 }' "$GT_DERIVED")
  GT_UTC=1 gt_results "$top" "$open" > "$out"
  hits=$(gt_secret_lines "$out")
  if [ -n "$hits" ]; then
    rm -f "$out" "$final"
    gt_bad "The results file held something that looks like a credential or secret (line(s) ${hits% }), so it was removed. Run gt scrub, then gt send again."
    exit 1
  fi
  mv "$out" "$final"
  printf '%s\n' "$top" > "$GT_STATE/sent-seq"
  gt_ok "Checked: no credential or secret in the file."
  [ "$open" = 0 ] || gt_warn "Partial results: $(gt_plural "$open" row) still open, and the file says so at the top. Send again once they are recorded."
  gt_ok "Results file: $final"
  gt_say "Paste this path to the agent."
}

gt_scrub() {
  local f found=""
  while IFS= read -r f; do
    gt_file_has_secret "$f" || continue
    gt_redact < "$f" > "$GT_RUN/scrub" && cat "$GT_RUN/scrub" > "$f"
    found="${found:+$found, }${f#"$GT_STATE"/}"
  done < <(find "$GT_STATE" -type f ! -path "$GT_RUN/*")
  [ -n "$found" ] || gt_ok "Nothing that looks like a credential or secret is in the saved files ($GT_STATE)."
  [ -z "$found" ] || gt_ok "Replaced what looked like a credential or secret with REDACTED in: $found. Run gt send again."
}

gt_setup() {
  gt_ok "Run tag: $(gt_run_tag)"
  gt_build_catalog
  gt_derive
  [ ! -s "$GT_PROBLEMS" ] || gt_warn "Some test files have problems: gt check lists them."
  printf '  Next: %s\n' "$(gt_next)"
}

gt_check() {
  local line
  GT_CHECKING=1 gt_build_catalog
  while IFS= read -r line; do gt_warn "$line"; done < "$GT_WARNINGS"
  if [ -s "$GT_PROBLEMS" ]; then
    gt_bad "Problems:"
    sed 's/^/    - /' "$GT_PROBLEMS"
    exit 1
  fi
  gt_ok "service.sh and $(wc -l < "$GT_FILES" | tr -d ' ') test file(s) are valid."
}

gt_main() {
  local cmd=${1:-help}
  GT_PRACTICE=0 GT_SECONDS_PER_MINUTE=60
  if [ "$cmd" = --practice ]; then
    GT_PRACTICE=1 GT_SECONDS_PER_MINUTE=1
    shift
    cmd=${1:-help}
  fi
  [ $# -eq 0 ] || shift
  [ "$GT_PRACTICE" = 0 ] || gt_say "PRACTICE MODE: nothing is sent and no credential is used. Replies are canned, so practice cannot show that a request is valid: check every request against the service's current documentation."
  case $cmd in help | -h | --help) gt_help; return 0 ;; esac
  gt_load_service
  gt_open_state
  case $cmd in
    setup) [ "$GT_PRACTICE" = 1 ] || gt_cred_load setup; gt_setup ;;
    check) gt_check ;;
    status) gt_status ;;
    note) gt_note "$@" ;;
    send) gt_send ;;
    scrub) gt_scrub ;;
    redo) [ "$GT_PRACTICE" = 1 ] || gt_cred_load redo; gt_redo "$@" ;;
    [0-9] | [0-9][0-9]) [ "$GT_PRACTICE" = 1 ] || gt_cred_load "$cmd"; gt_run "$cmd" "$@" ;;
    *) gt_bad "Unknown command: $cmd"; gt_help; exit 1 ;;
  esac
}

gt_main "$@"
