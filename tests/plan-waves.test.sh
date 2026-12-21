# shellcheck shell=bash
# Behaviour of scripts/plan-waves: keep the plan's layout, split a wave only where it is unsafe.

PW="$REPO_ROOT/skills/parallel-build/scripts/plan-waves"

write_plan() {
  cat > plan.md <<'PLAN'
## Parallel layout

Frozen during waves: `registry.ts`, `gen/**`
- Wave 0 (serial): Task 1 (the kit), Task 2 (contracts)
- **Wave 1 (parallel):** Tasks 3, 4, 5, 6, 7, 9 (Task 12 is prose here)
Integration (serial): Task 8
Final (serial): Task 10 — final verification, every suite once

### Task 1: Kit
**Owns:** `kit/**`
### Task 2: Contracts
**Owns:** `contracts.ts`
### Task 3: A
**Owns:** `app/(app)/jobs/[id]/a.tsx`
### Task 4: B
**Owns:** `app/(app)/jobs/[id]/b.tsx`
### Task 5: C
**Owns:** `app/c/**`
### Task 6: D
**Owns:** `app/c/d.ts`
### Task 7: E
**Owns:** `gen/e.ts`
### Task 8: Registry
**Owns:** `registry.ts`
### Task 9: Docs
**Owns:** the docs above
### Task 10: Final verification
**Owns:** `none.txt`
### Task 11: Forgotten
**Owns:** `f.ts`
PLAN
}

run_pw() {
  RC=0
  OUT=$(python3 "$PW" "$@" 2>&1) || RC=$?
}

test_layout_is_kept_and_unsafe_waves_split() {
  write_plan
  run_pw plan.md
  assert_eq 1 "$RC" "exit code"
  assert_contains "$OUT" "Wave 3 (parallel): Tasks 3, 4, 5" "brackets in paths are literal"
  assert_contains "$OUT" "Wave 4 (serial): Task 6" "the overlapping task waits"
  assert_contains "$OUT" "Task 6 waits: overlaps Task 5" "note"
  assert_contains "$OUT" "Task 7 runs alone: owns a frozen path" "frozen"
  assert_contains "$OUT" "Task 9 runs alone: no backticked path on an Owns line" "no Owns"
  assert_contains "$OUT" "Task 11 is not in the plan's layout; it runs alone" "unlisted"
}

test_the_wave_size_cap() {
  write_plan
  run_pw plan.md --max 2 --json
  assert_contains "$OUT" '"plan_has_layout": true' "layout found"
  assert_contains "$OUT" "its wave already holds 2 tasks" "cap note"
}

test_a_safe_layout_exits_0_and_no_layout_is_serial() {
  printf '%s\n' 'Wave 1 (parallel): Tasks 1, 2' '### Task 1: A' '**Owns:** `a/**`' '### Task 2: B' '**Owns:** `b/**`' > ok.md
  run_pw ok.md
  assert_eq 0 "$RC" "safe layout"
  assert_eq "Wave 1 (parallel): Tasks 1, 2" "$OUT" "one wave"
  printf '%s\n' '### Task 1: A' '**Owns:** `a/**`' '### Task 2: B' '**Owns:** `b/**`' > serial.md
  run_pw serial.md
  assert_eq 0 "$RC" "no layout"
  assert_contains "$OUT" "Wave 2 (serial): Task 2" "serial"
}

test_a_plan_without_tasks_is_a_usage_error() {
  echo "# nothing" > empty.md
  run_pw empty.md
  assert_eq 2 "$RC" "exit code"
}
