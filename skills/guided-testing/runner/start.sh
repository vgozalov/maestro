# shellcheck shell=bash
# shellcheck disable=SC2016,SC2296
# Source this in zsh or bash: source start.sh (asks for the credential), source start.sh practice,
# or source start.sh --no-prompt. It defines gt; the engine runs in bash as a child process.

if [ -n "${ZSH_VERSION:-}" ]; then
  GT_DIR=$(eval 'cd "${${(%):-%x}:A:h}" && pwd -P')
else
  GT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
fi
GT_START_MODE=real
[ "${1:-}" != practice ] || GT_START_MODE=practice

# Both functions turn off xtrace and allexport, and put back the person's own setting at the end.
gt() {
  [ -z "${ZSH_VERSION:-}" ] || eval 'setopt localoptions noxtrace nomultios noallexport'
  local gt_x=$- gt_rc=0
  set +xa
  if [ "${1:-}" = forget ]; then
    unset GT_CREDENTIAL
    builtin printf '  The credential is removed from this terminal.\n'
  elif [ "$GT_START_MODE" = practice ]; then
    "${GT_BASH:-bash}" "$GT_DIR/engine.sh" --practice "$@" || gt_rc=$?
  elif [ -n "${GT_CREDENTIAL:-}" ]; then
    "${GT_BASH:-bash}" "$GT_DIR/engine.sh" "$@" 3< <(builtin printf '%s\n' "$GT_CREDENTIAL") || gt_rc=$?
  else
    "${GT_BASH:-bash}" "$GT_DIR/engine.sh" "$@" 3<&- || gt_rc=$?
  fi
  case $gt_x in *a*) set -a ;; esac
  case $gt_x in *x*) set -x ;; esac
  return "$gt_rc"
}

gt_start_prompt() {
  [ -z "${ZSH_VERSION:-}" ] || eval 'setopt localoptions noxtrace noallexport'
  local gt_x=$- gt_rc=0
  set +xa
  if [ ! -t 0 ]; then
    builtin printf 'start.sh: the credential prompt needs your own terminal\n' >&2
    gt_rc=1
  else
    "${GT_BASH:-bash}" -c '. "$1/service.sh" && printf "\n  The credential is %s.\n  Where to find it: %s\n\n" "$GT_CREDENTIAL_LABEL" "$GT_CREDENTIAL_HELP"' _ "$GT_DIR"
    builtin printf '  Paste it, then press Enter (nothing will show): '
    IFS= read -rs GT_CREDENTIAL
    builtin printf '\n'
    GT_CREDENTIAL=${GT_CREDENTIAL#"${GT_CREDENTIAL%%[![:space:]]*}"}
    GT_CREDENTIAL=${GT_CREDENTIAL%"${GT_CREDENTIAL##*[![:space:]]}"}
    if [ -n "${ZSH_VERSION:-}" ]; then typeset -g +x GT_CREDENTIAL; else export -n GT_CREDENTIAL; fi
    gt setup || gt_rc=$?
    [ "$gt_rc" != 4 ] || unset GT_CREDENTIAL
  fi
  case $gt_x in *a*) set -a ;; esac
  case $gt_x in *x*) set -x ;; esac
  return "$gt_rc"
}

case ${1:-} in
  practice) gt status ;;
  --no-prompt) : ;;
  *) gt_start_prompt ;;
esac
