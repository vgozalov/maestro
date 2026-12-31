# shellcheck shell=bash
# Runs the Python tests of scripts/cache-heartbeat.py, the plugin's Stop hook that keeps the main
# chat's 1-hour prompt cache warm while it sits idle.

test_cache_heartbeat_unit_tests() {
  local out
  command -v python3 >/dev/null || return 0
  out=$(python3 -B -m unittest discover -s "$REPO_ROOT/tests" -p 'test_cache_heartbeat.py' 2>&1) || fail "cache-heartbeat unit tests failed:
$out"
}
