#!/usr/bin/env python3
"""Run the project's checks as the gate before a review, without a model turn.

    run-gate.py [--base <ref>] [--run <run dir>] -- "<command>" ["<command>" ...]

Runs each command in order from the repository root (all of them, even after one fails, so
the fixer sees every failure at once) and prints one JSON summary: pass or fail, each
command's exit code and seconds, and the last 40 lines of each failing command. The full
output goes to a log file whose path is printed.

It also lists the test files the branch changed since --base (default: the merge base with
main or master) with the assertions each one lost and the skips it gained; when the base
cannot be found, `changed_tests` is null and `changed_tests_error` says why. Green checks do
not prove the work is right: that list goes into the reviewer's brief, so the review starts
where a test may have been bent to pass.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time

TAIL_LINES = 40
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|e2e)/|(^|/)test_[^/]+$|[._-](test|spec)\.[^/]+$|_test\.[^/]+$")
ASSERTION = re.compile(r"\b(assert\w*|expect|should|must|t\.(Error|Fatal)\w*|require\.\w+|verify)\b")
SKIP = re.compile(r"\.(skip|only)\s*\(|\bx(it|describe|test)\s*\(|@(unittest\.)?skip|pytest\.mark\.(skip|xfail)|\bt\.Skip\w*\(|#\[ignore\]")


def git(repo, *args):
    done = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, errors="replace")
    return done.stdout if done.returncode == 0 else None


def default_base(repo):
    for branch in ("origin/main", "main", "origin/master", "master"):
        base = git(repo, "merge-base", "HEAD", branch)
        if base:
            return base.strip()
    return None


def changed_tests(repo, base):
    """Test files changed since base, each with the assertion lines it lost and the skip markers it gained."""
    if not base:
        return []
    names = git(repo, "diff", "--name-status", "--no-renames", f"{base}...HEAD") or ""
    found = []
    for line in names.splitlines():
        status, _, path = line.partition("\t")
        if not TEST_PATH.search(path):
            continue
        diff = git(repo, "diff", "--unified=0", f"{base}...HEAD", "--", path) or ""
        removed = [l[1:] for l in diff.splitlines() if l.startswith("-") and not l.startswith("---")]
        added = [l[1:] for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++")]
        lost = sum(1 for l in removed if ASSERTION.search(l)) - sum(1 for l in added if ASSERTION.search(l))
        row = {"file": path, "status": {"A": "added", "D": "deleted", "M": "modified"}.get(status[:1], status),
               "assertions_lost": max(lost, 0), "skips_added": sum(1 for l in added if SKIP.search(l))}
        found.append(row)
    return found


def run_commands(repo, commands, log):
    results = []
    for command in commands:
        started = time.monotonic()
        done = subprocess.run(command, shell=True, cwd=repo, capture_output=True, text=True, errors="replace",
                              stdin=subprocess.DEVNULL)
        output = (done.stdout or "") + (done.stderr or "")
        log.write(f"$ {command}\n{output}\n[exit {done.returncode}]\n\n")
        row = {"command": command, "exit": done.returncode, "seconds": round(time.monotonic() - started, 1)}
        if done.returncode != 0:
            row["tail"] = "\n".join(output.rstrip().splitlines()[-TAIL_LINES:])
        results.append(row)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", help="the ref the branch started from (default: merge base with main or master)")
    parser.add_argument("--run", help="the chief run folder; the log goes there instead of the temp folder")
    parser.add_argument("commands", nargs="+", help="the check commands, each one quoted")
    args = parser.parse_args(argv)
    repo = (git(".", "rev-parse", "--show-toplevel") or "").strip()
    if not repo:
        print(json.dumps({"status": "error", "error": "run it inside the project's git repository"}))
        return 2
    folder = args.run if args.run and os.path.isdir(args.run) else tempfile.gettempdir()
    log_path = os.path.join(folder, f"gate-{time.strftime('%Y%m%d-%H%M%S')}.log")
    with open(log_path, "w", encoding="utf-8") as log:
        results = run_commands(repo, args.commands, log)
    base = args.base or default_base(repo)
    base_error = None
    if not base:
        base_error = "no base: pass --base, or have a main or master branch"
    elif not git(repo, "rev-parse", "--verify", "--quiet", f"{base}^{{commit}}"):
        base_error, base = f"base {base} is not a commit here", None
    summary = {"status": "pass" if all(row["exit"] == 0 for row in results) else "fail",
               "head": (git(repo, "rev-parse", "--short", "HEAD") or "").strip(),
               "commands": results, "log": log_path,
               "changed_tests": changed_tests(repo, base) if base else None, "base": base}
    if base_error:
        summary["changed_tests_error"] = base_error
    print(json.dumps(summary, indent=1))
    return 0 if summary["status"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
