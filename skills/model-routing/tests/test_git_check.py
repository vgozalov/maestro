import importlib.util
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


git_check = load_script("git-check")
usage = load_script("check-account-usage")

GIT = ["git", "-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]


class RepoTestCase(unittest.TestCase):
    """A throwaway repo on branch `feature`, branched from `main` after one commit."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.repo = Path(self.folder.name) / "repo"
        self.home = Path(self.folder.name) / "home"
        self.repo.mkdir()
        self.home.mkdir()
        self.git("init", "-q", "-b", "main")
        self.write("src/app.js", "export const url = 'https://api.example.com';\n")
        self.commit("feat: initial")
        self.git("checkout", "-q", "-b", "feature")

    def tearDown(self):
        self.folder.cleanup()

    def git(self, *args):
        return subprocess.run(GIT + list(args), cwd=self.repo, check=True, capture_output=True, text=True).stdout

    def write(self, relative, text, root=None):
        path = (root or self.repo) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def commit(self, subject):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", subject)

    def report(self):
        return git_check.report(str(self.repo), base="main", home=str(self.home))


class AutoSaveCommitsTest(RepoTestCase):
    def test_generic_checkpoint_commits_on_the_branch_are_listed(self):
        self.write("src/a.js", "1\n")
        self.commit("chore: auto-save session checkpoint")
        self.write("src/b.js", "2\n")
        self.commit("feat(log): show carried bit depth")
        self.write("src/c.js", "3\n")
        self.commit("WIP")
        subjects = [commit["subject"] for commit in self.report()["auto_save_commits"]]
        self.assertEqual(subjects, ["WIP", "chore: auto-save session checkpoint"])

    def test_commits_before_the_base_are_not_listed(self):
        self.git("checkout", "-q", "main")
        self.write("src/a.js", "1\n")
        self.commit("chore: auto-save session checkpoint")
        self.git("checkout", "-q", "-b", "other")
        self.assertEqual(self.report()["auto_save_commits"], [])


class SkipWorktreeTest(RepoTestCase):
    def test_a_skip_worktree_file_that_differs_from_head_is_flagged(self):
        self.git("update-index", "--skip-worktree", "src/app.js")
        self.write("src/app.js", "export const url = 'http://localhost:8080';\n")
        result = self.report()
        self.assertEqual(result["skip_worktree"], [{"path": "src/app.js", "flag": "skip-worktree", "differs_from_head": True}])
        self.assertTrue(any("src/app.js" in warning for warning in result["warnings"]))

    def test_an_unchanged_skip_worktree_file_is_listed_without_a_warning(self):
        self.git("update-index", "--skip-worktree", "src/app.js")
        result = self.report()
        self.assertEqual(result["skip_worktree"][0]["differs_from_head"], False)
        self.assertFalse(any("src/app.js" in warning for warning in result["warnings"]))


class StrayFilesTest(RepoTestCase):
    def test_untracked_and_newly_committed_backup_files_are_flagged(self):
        self.write("src/EditPanel.test.jsx-E", "backup\n")
        self.commit("chore: auto-save session checkpoint")
        self.write("src/app.js.orig", "backup\n")
        self.write("src/notes.bak", "backup\n")
        stray = self.report()["stray_files"]
        self.assertIn({"path": "src/EditPanel.test.jsx-E", "tracked": True}, stray)
        self.assertIn({"path": "src/app.js.orig", "tracked": False}, stray)
        self.assertIn({"path": "src/notes.bak", "tracked": False}, stray)

    def test_ordinary_files_are_not_stray(self):
        self.write("src/new-E.js", "fine\n")
        self.write("src/feature.js", "fine\n")
        self.assertEqual(self.report()["stray_files"], [])


class AutoCommitHookTest(RepoTestCase):
    def settings(self, command, root=None, name="settings.json"):
        hooks = {"hooks": {"Stop": [{"hooks": [{"type": "command", "command": command}]}]}}
        self.write(f".claude/{name}", json.dumps(hooks), root=root)

    def test_a_stop_hook_that_commits_is_found_in_project_settings(self):
        self.settings("git add -A && git commit -m 'chore: auto-save session checkpoint'")
        hooks = self.report()["auto_commit_hooks"]
        self.assertEqual(len(hooks), 1)
        self.assertEqual(hooks[0]["settings"], ".claude/settings.json")
        self.assertFalse(hooks[0]["honors_run_marker"])

    def test_a_hook_script_that_commits_is_found_through_its_path(self):
        self.write(".claude/hooks/auto-save.sh", "#!/bin/sh\ngit add -A\ngit commit -m checkpoint\n")
        self.settings('bash "$CLAUDE_PROJECT_DIR/.claude/hooks/auto-save.sh"', name="settings.local.json")
        hooks = self.report()["auto_commit_hooks"]
        self.assertEqual([hook["settings"] for hook in hooks], [".claude/settings.local.json"])

    def test_user_settings_are_checked(self):
        self.settings("git commit -am save", root=self.home)
        self.assertEqual([hook["settings"] for hook in self.report()["auto_commit_hooks"]], ["~/.claude/settings.json"])

    def test_a_hook_that_checks_the_run_marker_honors_it(self):
        self.settings('[ -e "$(git rev-parse --git-path chief-run)" ] && exit 0; git add -A && git commit -m save')
        result = self.report()
        self.assertTrue(result["auto_commit_hooks"][0]["honors_run_marker"])
        self.assertFalse(any("skip orchestrator runs" in warning for warning in result["warnings"]))

    def test_a_hook_that_ignores_the_marker_is_a_warning(self):
        self.settings("git add -A && git commit -m save")
        self.assertTrue(any("skip orchestrator runs" in warning for warning in self.report()["warnings"]))

    SKIP_BEAT = 'd="$(dirname "$(git rev-parse --git-path heartbeat-beat)")"; [ -n "$(find "$d" -maxdepth 1 -name \'heartbeat-beat-*\' -mmin -2 2>/dev/null)" ] && exit 0'

    def beat_warnings(self):
        return [warning for warning in self.report()["warnings"] if "heartbeat" in warning]

    def test_a_hook_without_the_beat_line_is_warned_about_with_the_settings_file_and_the_line(self):
        self.settings('[ -e "$(git rev-parse --git-path chief-run)" ] && exit 0; git add -A && git commit -m save')
        result = self.report()
        self.assertFalse(result["auto_commit_hooks"][0]["honors_beat_marker"])
        [warning] = self.beat_warnings()
        self.assertIn(".claude/settings.json", warning)
        self.assertIn(self.SKIP_BEAT, warning)
        self.assertFalse(any("skip orchestrator runs" in warning for warning in result["warnings"]))  # the run-marker warning is separate

    def test_a_hook_with_the_beat_line_is_not_warned_about(self):
        self.settings(self.SKIP_BEAT + '; git add -A && git commit -m save')
        result = self.report()
        self.assertTrue(result["auto_commit_hooks"][0]["honors_beat_marker"])
        self.assertEqual(self.beat_warnings(), [])

    def test_a_hook_that_lacks_both_lines_gets_both_warnings(self):
        self.settings("git add -A && git commit -m save")
        warnings = self.report()["warnings"]
        self.assertTrue(any("skip orchestrator runs" in warning for warning in warnings))
        self.assertEqual(len(self.beat_warnings()), 1)

    def test_the_documented_line_is_the_one_the_warning_gives(self):
        self.assertIn(self.SKIP_BEAT, git_check.__doc__)
        self.assertEqual(git_check.SKIP_BEAT_LINE, self.SKIP_BEAT)

    def skip_status(self, age_minutes):
        """Run the documented line under sh in the repo with a marker of the given age: its exit status."""
        marker = Path(self.git("rev-parse", "--path-format=absolute", "--git-path", "heartbeat-beat-s1").strip())
        marker.write_text("1\n")
        stamp = time.time() - age_minutes * 60
        os.utime(marker, (stamp, stamp))
        return subprocess.run(["sh", "-c", self.SKIP_BEAT + "; exit 7"], cwd=self.repo).returncode

    def test_the_line_skips_while_the_marker_is_fresh(self):
        self.assertEqual(self.skip_status(0), 0)
        self.assertEqual(self.skip_status(1), 0)

    def test_the_line_does_not_skip_an_old_marker_or_none(self):
        self.assertEqual(self.skip_status(3), 7)  # the hook goes on past the line
        os.remove(self.git("rev-parse", "--path-format=absolute", "--git-path", "heartbeat-beat-s1").strip())
        self.assertEqual(subprocess.run(["sh", "-c", self.SKIP_BEAT + "; exit 7"], cwd=self.repo).returncode, 7)

    def test_hooks_that_do_not_commit_are_ignored(self):
        self.settings("say done")
        self.assertEqual(self.report()["auto_commit_hooks"], [])


class RunMarkerTest(RepoTestCase):
    def test_start_and_end_toggle_a_marker_inside_the_git_dir(self):
        git_check.set_run_marker(str(self.repo), True)
        marker = Path(self.git("rev-parse", "--path-format=absolute", "--git-path", "chief-run").strip())
        self.assertTrue(marker.exists())
        self.assertTrue(self.report()["run_marker"])
        self.assertEqual(self.git("status", "--short"), "")
        git_check.set_run_marker(str(self.repo), False)
        self.assertFalse(marker.exists())
        self.assertFalse(self.report()["run_marker"])


class BranchStateTest(RepoTestCase):
    def test_the_branch_and_missing_upstream_are_reported(self):
        result = self.report()
        self.assertEqual(result["branch"], "feature")
        self.assertIsNone(result["upstream"])
        self.assertEqual(result["base"], "main")

    def test_a_clean_branch_has_no_warnings(self):
        self.assertEqual(self.report()["warnings"], [])


class AttributionTrailerTest(RepoTestCase):
    def commit_with(self, subject, body, name="a.js"):
        self.write(f"src/{name}", subject)
        self.commit(f"{subject}\n\n{body}")

    def warning(self):
        return [w for w in self.report()["warnings"] if "attribution" in w]

    def test_model_trailers_in_commits_since_the_base_are_warned_about(self):
        self.commit_with("feat: one", "Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>", "a.js")
        self.commit_with("feat: two", "co-authored-by: ChatGPT <noreply@openai.com>", "b.js")
        self.commit_with("feat: three", "\U0001F916 Generated with [Claude Code](https://claude.com/claude-code)", "c.js")
        self.commit_with("feat: four", "Co-authored-by: Codex <codex@openai.com>", "d.js")
        self.commit_with("feat: clean", "A plain body.", "e.js")
        found = self.report()["attribution_commits"]
        self.assertEqual(len(found), 4)
        warning = self.warning()
        self.assertEqual(len(warning), 1)
        self.assertIn("4 commit(s)", warning[0])
        self.assertIn("strip", warning[0])
        for commit in found[:3]:
            self.assertIn(commit["sha"], warning[0])
        self.assertNotIn(found[3]["sha"], warning[0])

    def test_a_human_co_author_and_ordinary_words_are_left_alone(self):
        self.commit_with("feat: one", "Co-Authored-By: Jane Doe <jane@example.com>", "a.js")
        self.commit_with("fix: claude desktop path", "Generated with the build script.\nMentions Claude in prose.", "b.js")
        self.assertEqual(self.report()["attribution_commits"], [])
        self.assertEqual(self.warning(), [])

    def test_commits_before_the_base_are_not_checked(self):
        self.git("checkout", "-q", "main")
        self.commit_with("feat: old", "Co-Authored-By: Claude <noreply@anthropic.com>", "a.js")
        self.git("checkout", "-q", "-b", "other")
        self.assertEqual(self.report()["attribution_commits"], [])

    def test_a_clean_branch_prints_nothing_extra_with_warnings_only(self):
        self.commit_with("feat: clean", "A plain body.", "a.js")
        self.assertEqual(self.report()["warnings"], [])
        out = subprocess.run(["python3", "-B", str(SCRIPTS / "git-check.py"), "--base", "main", "--warnings-only"],
                             cwd=self.repo, capture_output=True, text=True, env={**os.environ, "HOME": str(self.home)})
        self.assertEqual(json.loads(out.stdout), {"branch": "feature", "run_marker": False, "warnings": []})


class SpawnHookTest(unittest.TestCase):
    def test_the_usage_hook_is_found_in_project_or_user_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            project, home = Path(folder) / "p", Path(folder) / "h"
            (project / ".claude").mkdir(parents=True)
            (home / ".claude").mkdir(parents=True)
            no_plugin = Path(folder) / "none"
            self.assertFalse(usage.spawn_hook_registered(str(project), str(home), no_plugin))
            (home / ".claude" / "settings.json").write_text('{"hooks": {"PreToolUse": [{"hooks": [{"command": "python3 usage-before-spawn.py"}]}]}}')
            self.assertTrue(usage.spawn_hook_registered(str(project), str(home), no_plugin))

    def test_the_usage_hook_is_found_in_the_plugin_it_was_installed_with(self):
        with tempfile.TemporaryDirectory() as folder:
            project, home, plugin = Path(folder) / "p", Path(folder) / "h", Path(folder) / "plugin"
            (plugin / ".claude-plugin").mkdir(parents=True)
            (plugin / "hooks").mkdir()
            (plugin / ".claude-plugin" / "plugin.json").write_text('{"name": "maestro"}')
            self.assertFalse(usage.spawn_hook_registered(str(project), str(home), plugin))
            (plugin / "hooks" / "claude-code.json").write_text('{"hooks": {"PreToolUse": [{"hooks": [{"command": "python3 usage-before-spawn.py"}]}]}}')
            self.assertTrue(usage.spawn_hook_registered(str(project), str(home), plugin))

    def test_this_repo_registers_the_hook_as_a_plugin(self):
        self.assertTrue(usage.spawn_hook_registered("/nonexistent", "/nonexistent"))


class ChiefRunGateTest(RepoTestCase):
    def test_the_gate_follows_the_run_marker(self):
        spawn_hook = load_script("usage-before-spawn")
        self.assertFalse(spawn_hook.chief_run_active(str(self.repo)))
        git_check.set_run_marker(str(self.repo), True)
        self.assertTrue(spawn_hook.chief_run_active(str(self.repo)))

    def test_outside_git_the_gate_is_closed(self):
        spawn_hook = load_script("usage-before-spawn")
        with tempfile.TemporaryDirectory() as folder:
            self.assertFalse(spawn_hook.chief_run_active(folder))


if __name__ == "__main__":
    unittest.main()
