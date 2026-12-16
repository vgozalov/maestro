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
# (an earlier shim, else the real one by absolute path). The jq shim also saves stdin to jq.stdin.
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
stdin=$([ "$name" = jq ] && echo 1)
for a in "\$@"; do case \$a in --*) ;; -*n*) stdin="" ;; esac; done
if [ -n "\$stdin" ]; then tee -a "$PWD/jq.stdin" | "$real" "\$@"; exit; fi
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
