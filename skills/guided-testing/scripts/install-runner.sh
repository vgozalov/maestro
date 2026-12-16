#!/usr/bin/env bash
# Copy the guided-testing runner into a project folder, so the person's terminal never
# depends on the plugin's versioned path. Re-running it updates the runner files only.
#
# Usage: install-runner.sh FOLDER
# Copies every file of runner/ (always replaced), templates/service.sh to FOLDER/service.sh
# (only when missing) and creates FOLDER/tests/ (only when missing). Prints one line per
# action and "runner version N". Exit 0, or 2 on a missing argument or when FOLDER is the
# skill's own runner/.
set -euo pipefail

usage() {
  echo "usage: install-runner.sh FOLDER" >&2
  exit 2
}

[ $# -eq 1 ] && [ -n "$1" ] || usage
skill=$(cd "$(dirname "$0")/.." && pwd -P)
dest=$1
if [ -d "$dest" ] && [ "$(cd "$dest" && pwd -P)" = "$skill/runner" ]; then
  echo "install-runner.sh: $dest is the skill's own runner folder; name a folder in the project" >&2
  usage
fi

mkdir -p "$dest"
for f in "$skill"/runner/*; do
  cp "$f" "$dest/"
  echo "copied ${f##*/}"
done
if [ -e "$dest/service.sh" ]; then
  echo "kept service.sh"
else
  cp "$skill/templates/service.sh" "$dest/service.sh"
  echo "created service.sh from the template"
fi
if [ -d "$dest/tests" ]; then
  echo "kept tests/"
else
  mkdir "$dest/tests"
  echo "created tests/"
fi
version=$(sed -n 's/^GT_RUNNER_VERSION=\([0-9][0-9]*\)$/\1/p' "$skill/runner/engine.sh")
echo "runner version ${version:-unknown}"
