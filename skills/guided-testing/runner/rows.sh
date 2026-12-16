# shellcheck shell=bash
# shellcheck disable=SC2034
# rows.tsv: append-only answers with a seq and a UTC time; the row helpers tests call, and the
# state derived from the rows. Sourced by engine.sh.

GT_ROWS_HEADER='#guided-testing rows v1'

# The date form is chosen once: GNU date reads -r as a file name, BSD date has no -d @EPOCH.
if date -u -d @0 +%s >/dev/null 2>&1; then GT_GNU_DATE=1; else GT_GNU_DATE=0; fi
GT_MONTHS=(Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec)

gt_now() { printf '%s' "${GT_NOW:-$(date +%s)}"; }
# gt_date EPOCH FORMAT and gt_parse_time "YYYY-MM-DD HH:MM:SS" (empty when invalid) use the local
# zone; TZ=UTC0 before either gives UTC.
gt_date() { if [ "$GT_GNU_DATE" = 1 ]; then date -d "@$1" "+$2"; else date -r "$1" "+$2"; fi; }
gt_parse_time() { if [ "$GT_GNU_DATE" = 1 ]; then date -d "$1" +%s; else date -j -f '%Y-%m-%d %H:%M:%S' "$1" +%s; fi 2>/dev/null; }
gt_fmt() { TZ=UTC0 gt_date "$1" "$2"; }
# Terminal times are local with the zone name; GT_UTC=1 (files) gives UTC.
gt_lfmt() { if [ "${GT_UTC:-0}" = 1 ]; then gt_fmt "$1" "$2 UTC"; else gt_date "$1" "$2 %Z"; fi; }
gt_clock() { gt_lfmt "$1" '%H:%M'; }
# Dec 16 10:58 CST: English month names whatever the locale.
gt_dclock() {
  local m d rest
  read -r m d rest <<< "$(gt_lfmt "$1" '%m %d %H:%M')"
  printf '%s %d %s' "${GT_MONTHS[10#$m - 1]}" "$((10#$d))" "$rest"
}
gt_stamp() { gt_fmt "$(gt_now)" '%Y-%m-%dT%H:%M:%SZ'; }
gt_epoch() { local s=${1%Z}; TZ=UTC0 gt_parse_time "${s/T/ }"; }
gt_saved() { local s=${1%:*}; printf '%s' "${s/T/ }"; }
gt_saved_clock() { gt_clock "$(gt_epoch "$1")"; }

gt_dur() {
  local m=$(($1 / GT_SECONDS_PER_MINUTE))
  printf '%d h %d min' $((m / 60)) $((m % 60))
}

gt_all_rows() {
  cat "$GT_ROWS"
  [ ! -f "${GT_PENDING:-}" ] || cat "$GT_PENDING"
}

gt_max_seq() {
  { gt_all_rows; cat "$GT_STATE/notes.tsv"; } | awk -F '\t' '$1 ~ /^[0-9]+$/ && $1 + 0 > m { m = $1 + 0 } END { print m + 0 }'
}

# gt_col ROW N: column N of ROW's current line (empty when the row has none).
gt_col() { gt_all_rows | awk -F '\t' -v r="$1" -v c="$2" '$4 == r { v = $c } END { print v }'; }
gt_cat() { awk -F '\t' -v r="$1" -v c="$2" '$2 == r { print $c; exit }' "$GT_CATALOG"; }

gt_tsv() {
  local v
  v=$(gt_redact_text "$(gt_one_line "$1")")
  printf '%s' "${v:--}"
}

# gt_save ROW OUTCOME ANSWER DETAIL DUE DEADLINE STARTED TIMING [FILE]
gt_save() {
  local seq sources=- deps
  if [ -n "${GT_EVENT_ROW:-}" ]; then
    [ "$1" = "$GT_EVENT_ROW" ] || gt_author_error "gt_ask_time $GT_EVENT_ROW: $1 was saved before $GT_EVENT_ROW, so the time would be used by the wrong row"
    GT_EVENT_ROW="" GT_EVENT_AT=""
  fi
  seq=$(($(gt_max_seq) + 1))
  deps=$(gt_cat "$1" 4)
  if [ "$2" != discarded ] && [ -n "$deps" ]; then
    sources=$(gt_all_rows | awk -F '\t' -v deps="$deps" '{ s[$4] = $1 }
      END { n = split(deps, d, " "); for (i = 1; i <= n; i++) printf "%s%s@%d", (i > 1 ? " " : ""), d[i], s[d[i]] }')
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$seq" "$(gt_stamp)" "${1%%.*}" "$1" "$2" \
    "$(gt_tsv "$3")" "$(gt_tsv "$4")" "$5" "$sources" "$6" "$7" "$8" >> "${9:-$GT_PENDING}"
}

gt_own_row() {
  [ -n "${GT_STEP:-}" ] && [ "$(awk -F '\t' -v t="$GT_TEST" -v r="$2" '$1 == t && $2 == r { print $3 }' "$GT_CATALOG")" = "$GT_STEP" ] ||
    gt_author_error "$1 ${2:-}: the row is not a row of the running step ${GT_STEP:-(none)}"
}

# Under gt_limit, lateness is decided when the row is saved: TIMING is in-time or late, or, when
# gt_ask_time gave this row's event time, event-in-time, event-late or event-early (before the start).
gt_record() {
  local detail=${4:-} timing=- now late="" where=""
  gt_own_row gt_record "$1"
  case ${2:-} in observed | inconclusive) ;; *) gt_author_error "gt_record $1: OUTCOME is observed or inconclusive, not ${2:-nothing}" ;; esac
  if [ -n "${GT_LIMIT_END:-}" ]; then
    now=$(gt_now) timing=in-time
    [ "$now" -le "$GT_LIMIT_END" ] || timing=late late="checked $(gt_dur $((now - GT_LIMIT_START))) after start, limit $GT_LIMIT_MIN min"
    if [ -n "${GT_EVENT_AT:-}" ]; then
      if [ "$GT_EVENT_AT" -lt "$GT_LIMIT_START" ]; then timing=event-early where="before the start"
      elif [ "$GT_EVENT_AT" -gt "$GT_LIMIT_END" ]; then timing=event-late where="after the limit"
      else timing=event-in-time where="inside the limit"; fi
      detail="${detail:+$detail; }event at $(GT_UTC=1 gt_dclock "$GT_EVENT_AT"), $where"
    fi
    [ -z "$late" ] || detail="${detail:+$detail; }$late"
  fi
  gt_save "$1" "$2" "${3:-}" "$detail" - - - "$timing"
}

gt_may_read() {
  case $1 in "$GT_TEST".*) return 0 ;; esac
  case $GT_DEPS in *" $1 "*) return 0 ;; esac
  gt_author_error "test $GT_TEST may read only its own rows and the rows its DEPS name, not ${1:-nothing}"
}

gt_outcome() {
  gt_may_read "$1"
  case $(gt_col "$1" 5) in "" | discarded) printf 'not run' ;; *) gt_col "$1" 5 ;; esac
}

gt_value() {
  local v
  gt_may_read "$1"
  case $(gt_col "$1" 5) in observed | inconclusive) v=$(gt_col "$1" "$2"); [ "$v" = - ] || printf '%s' "$v" ;; esac
}
gt_answer() { gt_value "$1" 6; }
gt_detail() { gt_value "$1" 7; }
gt_timing() { gt_value "$1" 12; }

gt_count() { case $1 in "" | *[!0-9]* | 0*) return 1 ;; esac; }

# gt_limit [--since ROW] LIMIT: the step's limit, before its first question. It counts from the
# saved time of ROW, else the step's first wait since its rows were last discarded, else now.
gt_limit() {
  local since="" start=""
  if [ "${1:-}" = --since ]; then since=${2:-} && shift 2; fi
  [ -n "${GT_STEP:-}" ] || gt_author_error "gt_limit runs only inside a step"
  [ -z "${GT_ASKED:-}" ] || gt_author_error "gt_limit comes before the step's first question (step $GT_STEP), so that a late answer is marked"
  if [ $# -ne 1 ] || ! gt_count "$1" || [ "$1" -gt 20160 ]; then
    gt_author_error "gt_limit [--since ROW] LIMIT: LIMIT is whole minutes from 1 to 20160 (14 days), not ${1:-nothing}"
  fi
  if [ -n "$since" ]; then
    gt_may_read "$since"
    case $(gt_col "$since" 5) in observed | inconclusive) start=$(gt_epoch "$(gt_col "$since" 2)") ;; esac
  fi
  [ -n "$start" ] || start=$(awk -F '\t' -v t="$GT_TEST" -v s="$GT_STEP" 'FNR == NR { if ($1 == t && $3 == s) own[$2] = 1; next }
    ($4 in own) && $5 == "discarded" { w = "" } ($4 in own) && $5 == "waiting" && w == "" { w = $11 } END { print w }' "$GT_CATALOG" "$GT_ROWS")
  GT_LIMIT_START=${start:-$(gt_now)} GT_LIMIT_MIN=$1
  GT_LIMIT_END=$((GT_LIMIT_START + $1 * GT_SECONDS_PER_MINUTE))
}

gt_past_limit() {
  [ -n "${GT_LIMIT_END:-}" ] || gt_author_error "gt_past_limit needs gt_limit earlier in the step"
  [ "$(gt_now)" -gt "$GT_LIMIT_END" ]
}

# gt_wait ROW EVERY WHAT AT_LIMIT: waits within the step's gt_limit; at the limit records AT_LIMIT.
gt_wait() {
  local row=${1:-} every=${2:-} now due s
  GT_EVENT_ROW="" GT_EVENT_AT=""
  gt_own_row gt_wait "$row"
  [ -n "${GT_LIMIT_END:-}" ] || gt_author_error "gt_wait $row needs gt_limit [--since ROW] LIMIT at the top of step_$GT_STEP, before its question"
  if [ $# -ne 4 ] || ! gt_count "$every" || [ "$every" -gt "$GT_LIMIT_MIN" ] || [ -z "$3" ] || [ -z "$4" ]; then
    gt_author_error "gt_wait ROW EVERY WHAT AT_LIMIT: EVERY in whole minutes above 0 and not above the limit, then WHAT and the AT_LIMIT answer"
  fi
  now=$(gt_now)
  if [ "$now" -ge "$GT_LIMIT_END" ]; then
    s="limit reached: waited $(gt_dur $((now - GT_LIMIT_START))) since $(GT_UTC=1 gt_clock "$GT_LIMIT_START")"
    gt_save "$row" observed "$4" "$s" - - - -
    gt_say "Limit reached for $row: recorded \"$4\"."
    return 0
  fi
  due=$((now + every * GT_SECONDS_PER_MINUTE))
  [ "$due" -le "$GT_LIMIT_END" ] || due=$GT_LIMIT_END
  gt_save "$row" waiting "$3" - "$due" "$GT_LIMIT_END" "$GT_LIMIT_START" -
}

gt_verdict() {
  [ "${GT_IN_VERDICT:-0}" = 1 ] || gt_author_error "gt_verdict is only allowed inside test_verdict"
  case ${1:-} in holds | does-not-hold | inconclusive) ;; *) gt_author_error "gt_verdict: holds, does-not-hold or inconclusive, not ${1:-nothing}" ;; esac
  GT_VERDICT=$1 GT_VERDICT_TEXT=${2:-}
  shift
  [ $# -eq 0 ] || shift
  GT_VERDICT_ROWS="$*"
}

# derived.tsv from rows.tsv and the catalog:
#   R N ID OUTCOME SEQ SAVED ANSWER DETAIL DUE DEADLINE STALE QUESTION TIMING  (OUTCOME notrun when none)
#   T N STATE MISSING WAIT_ROW DUE DEADLINE WHAT STALE                  (STATE notrun|waiting|partial|done)
# STALE on an R line is "DEP OLD_SAVED NEW_SAVED NEW_OUTCOME" for the first dependency redone since.
gt_derive() {
  awk -F '\t' -v OFS='\t' '
    FNR == NR { if ($1 ~ /^[0-9]+$/) { cur[$4] = $0; sv[$1] = $2 } next }
    {
      n = $1; id = $2
      if (!(n in nr)) order[++k] = n
      nr[n]++
      o = "notrun"; seq = sav = ans = det = due = dl = st = tm = "-"
      if ((id in cur) && split(cur[id], f, "\t") && f[5] != "discarded") {
        o = f[5]; seq = f[1]; sav = f[2]; ans = f[6]; det = f[7]; due = f[8]; dl = f[10]; tm = f[12] == "" ? "-" : f[12]
        m = split(f[9] == "-" ? "" : f[9], src, " ")
        for (i = 1; i <= m; i++) {
          split(src[i], p, "@"); cs = 0; co = "missing"; cv = "-"
          if (p[1] in cur) { split(cur[p[1]], g, "\t"); cs = g[1]; co = g[5]; cv = g[2] }
          if (cs + 0 != p[2] + 0) { st = p[1] " " (p[2] in sv ? sv[p[2]] : "-") " " cv " " co; stale[n] = 1; break }
        }
      }
      if (o == "notrun") { cn[n]++; miss[n] = miss[n] (miss[n] == "" ? "" : ", ") id }
      if (o == "waiting") { cw[n]++; if (wr[n] == "" || due + 0 < wd[n] + 0) { wr[n] = id; wd[n] = due; wl[n] = dl; ww[n] = ans } }
      print "R", n, id, o, seq, sav, ans, det, due, dl, st, ($5 == "" ? "-" : $5), tm
    }
    END {
      for (i = 1; i <= k; i++) {
        n = order[i]
        s = cn[n] + 0 == nr[n] ? "notrun" : cw[n] + 0 ? "waiting" : cn[n] + 0 ? "partial" : "done"
        print "T", n, s, (miss[n] == "" ? "-" : miss[n]), (wr[n] == "" ? "-" : wr[n]), (wr[n] == "" ? "-" : wd[n]), (wr[n] == "" ? "-" : wl[n]), (wr[n] == "" ? "-" : ww[n]), stale[n] + 0
      }
    }' "$GT_ROWS" "$GT_CATALOG" > "$GT_DERIVED"
}

# gt_stale_text N ROW DEP OLD_SAVED NEW_SAVED NEW_OUTCOME
gt_stale_text() {
  local used="it was saved before $3 had a value" verb="was saved again at"
  [ "$4" = - ] || used="it used $3 saved $(gt_saved_clock "$4")"
  [ "$6" != discarded ] || verb="was discarded at"
  printf 'Test %s, row %s is stale: %s, and %s %s %s. Run: gt redo %s %s' "$1" "$2" "$used" "$3" "$verb" "$(gt_saved_clock "$5")" "$1" "$2"
}

gt_stale_lines() {
  local n id d old new o
  while read -r n id d old new o; do
    printf '%s\n' "$(gt_stale_text "$n" "$id" "$d" "$old" "$new" "$o")"
  done < <(awk -F '\t' '$1 == "R" && $11 != "-" { print $2, $3, $11 }' "$GT_DERIVED")
}
