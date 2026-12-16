# shellcheck shell=bash
# Shared helpers for tests/guided-testing-*.test.sh (not a test file: run.sh only runs *.test.sh).
# bash 3.2 compatible. REPO_ROOT is exported by the runner.

GTT_SKILL_DIR="$REPO_ROOT/skills/guided-testing"

gtt_install() {
  local dest=$1
  case $dest in /*) ;; *) dest="$PWD/$dest" ;; esac
  bash "$GTT_SKILL_DIR/scripts/install-runner.sh" "$dest"
  GTT_DIR=$dest
  export HOME="$PWD/home"
  mkdir -p "$HOME"
}

gtt_suite_from() {
  cp "$1/service.sh" "$GTT_DIR/service.sh"
  cp "$1"/tests/* "$GTT_DIR/tests/"
}

gtt_engine() {
  bash "$GTT_DIR/engine.sh" "$@" 3<&- 2>&1
}

gtt_engine_cred() {
  local cred=$1
  shift
  bash "$GTT_DIR/engine.sh" "$@" 3< <(printf '%s\n' "$cred") 2>&1
}

gtt_curl_shim() {
  mkdir -p "$PWD/bin"
  case $1 in
    forbid)
      printf '#!/bin/sh\n: > "$(dirname "$0")/../curl.called"\nexit 99\n' > "$PWD/bin/curl"
      ;;
    reply)
      cat > "$PWD/bin/curl" <<'SHIM'
#!/bin/bash
d=$(cd "$(dirname "$0")/.." && pwd)
printf '%s\n' "$@" > "$d/curl.argv"
cat > "$d/curl.stdin"
out="" prev=""
for a in "$@"; do
  [ "$prev" = -o ] && out=$a
  prev=$a
done
if [ -n "$out" ]; then
  if [ -e "$out" ]; then if [ "$(uname)" = Darwin ]; then stat -f %Lp "$out"; else stat -c %a "$out"; fi; else echo absent; fi > "$d/curl.mode"
  body=${GTT_CURL_BODY-}
  [ -n "$body" ] || body='{}'
  printf '%s' "$body" > "$out"
fi
printf '%s' "${GTT_CURL_CODE:-200}"
SHIM
      ;;
  esac
  chmod +x "$PWD/bin/curl"
  export PATH="$PWD/bin:$PATH"
}

gtt_rows() {
  cat "$HOME"/.guided-testing/*/rows.tsv 2>/dev/null
}

# gtt_tool_shim NAME [LOG]: $PWD/bin/NAME appends each call to $PWD/LOG (default NAME.argv): its
# argv, the contents of every file its argv names, its environment. It then runs the tool it wraps
# (an earlier shim, else the real one by absolute path). The jq and python3 shims also save their
# stdin to NAME.stdin.
gtt_tool_shim() {
  local name=$1 log="$PWD/${2:-$1.argv}" bin="$PWD/bin" real="" d
  mkdir -p "$bin"
  if [ -e "$bin/$name" ]; then
    mv "$bin/$name" "$bin/$name.inner"
    real="$bin/$name.inner"
  else
    while IFS= read -r d; do
      if [ "$d" != "$bin" ] && [ -x "$d/$name" ]; then real="$d/$name" && break; fi
    done < <(printf '%s\n' "$PATH" | tr ':' '\n')
  fi
  [ -n "$real" ] || return 1
  cat > "$bin/$name" <<SHIM
#!/bin/bash
{
  printf 'argv:'; printf ' %s' "\$@"; printf '\n'
  for a in "\$@"; do [ ! -f "\$a" ] || { printf 'file %s:\n' "\$a"; cat "\$a"; printf '\n'; }; done
  printf 'env:\n'; env
} >> "$log"
stdin=$([ "$name" = jq ] || [ "$name" = python3 ] && echo 1)
[ "$name" != jq ] || for a in "\$@"; do case \$a in --*) ;; -*n*) stdin="" ;; esac; done
if [ -n "\$stdin" ]; then tee -a "$PWD/$name.stdin" | "$real" "\$@"; exit; fi
exec "$real" "\$@"
SHIM
  chmod +x "$bin/$name"
  case ":$PATH:" in *":$bin:"*) ;; *) export PATH="$bin:$PATH" ;; esac
}

# gtt_with_tty CMD...: runs CMD with a terminal on stdin and fd 3; 77 when script is missing.
gtt_with_tty() {
  command -v script >/dev/null 2>&1 || return 77
  set -- bash -c 'exec 3<&0; exec "$@"' _ "$@"
  if [ "$(uname)" = Darwin ]; then
    script -q /dev/null "$@"
  else
    script -qec "$(printf '%q ' "$@")" /dev/null
  fi
}

# Page steps. The real curl drives the page server, whatever shim is on PATH later.
GTT_REAL_CURL=$(command -v curl)

# gtt_page_start [ENV=VALUE...] -- ENGINE ARGS...: the engine in the background, reading stdin
# from page.in (empty unless written), writing page-run.out, with GTT_CRED (if set) on fd 3.
# Waits for the page address and sets GTT_PID, GTT_URL (ends in /) and GTT_ORIGIN; returns 1
# when no address appears in 10 seconds.
gtt_page_start() {
  local envs=() i=0
  while [ "$1" != -- ]; do envs+=("$1") && shift; done
  shift
  [ -e page.in ] || : > page.in
  if [ -n "${GTT_CRED:-}" ]; then
    env ${envs[@]+"${envs[@]}"} bash "$GTT_DIR/engine.sh" "$@" < page.in > page-run.out 2>&1 3< <(printf '%s\n' "$GTT_CRED") &
  else
    env ${envs[@]+"${envs[@]}"} bash "$GTT_DIR/engine.sh" "$@" < page.in > page-run.out 2>&1 3<&- &
  fi
  GTT_PID=$!
  GTT_URL=""
  while [ "$i" -lt 300 ] && [ -z "$GTT_URL" ]; do
    GTT_URL=$(grep -o 'http://127\.0\.0\.1:[0-9]*/[0-9a-f]*/' page-run.out | head -n 1)
    [ -n "$GTT_URL" ] || { kill -0 "$GTT_PID" 2>/dev/null || break; sleep 0.1; i=$((i + 1)); }
  done
  GTT_ORIGIN=${GTT_URL%/*/}
  [ -n "$GTT_URL" ]
}

# gtt_http METHOD URL [CURL ARGS...]: prints the status; the body goes to http.body, the
# headers to http.head. Cookies live in GTT_JAR (default http.cookies), one jar per browser.
gtt_http() {
  local method=$1 url=$2 jar=${GTT_JAR:-http.cookies}
  shift 2
  "$GTT_REAL_CURL" -s -g --path-as-is -b "$jar" -c "$jar" -X "$method" -D http.head -o http.body -w '%{http_code}' "$@" "$url"
}

# gtt_page_token: loads the page as a browser would and prints the token of that load. No tool
# reads the page, so tool shims see only what the engine gives them.
gtt_page_token() {
  local page
  gtt_http GET "$GTT_URL" > /dev/null
  page=$(< http.body)
  page=${page#*'"token": "'}
  printf '%s' "${page%%'"'*}"
}

# gtt_page_post PATH JSON [TOKEN]: a same-origin JSON POST, as the page sends it; prints the status.
gtt_page_post() {
  local token=${3:-$(gtt_page_token)} body=$2
  gtt_http POST "$GTT_URL$1" -H "Origin: $GTT_ORIGIN" -H 'Content-Type: application/json' \
    --data-binary "{\"token\":\"$token\",${body#\{}"
}

# gtt_page_wait: the engine's exit status, within 15 seconds (then it is killed).
gtt_page_wait() {
  local i=0
  while kill -0 "$GTT_PID" 2>/dev/null && [ "$i" -lt 150 ]; do sleep 0.1 && i=$((i + 1)); done
  kill -0 "$GTT_PID" 2>/dev/null && kill -KILL "$GTT_PID"
  wait "$GTT_PID"
}

# gtt_python_pids: python3 on PATH records each pid it runs as (exec keeps the pid) to python3.pids.
gtt_python_pids() {
  local real
  real=$(command -v python3) || return 1
  mkdir -p "$PWD/bin"
  printf '#!/bin/sh\necho $$ >> "%s/python3.pids"\nexec "%s" "$@"\n' "$PWD" "$real" > "$PWD/bin/python3"
  chmod +x "$PWD/bin/python3"
  case ":$PATH:" in *":$PWD/bin:"*) ;; *) export PATH="$PWD/bin:$PATH" ;; esac
}
