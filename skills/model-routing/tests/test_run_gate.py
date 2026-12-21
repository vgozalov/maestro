import contextlib
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
spec = importlib.util.spec_from_file_location("run_gate", SCRIPTS / "run-gate.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def sh(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True)


class RunGateTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.repo = self.folder.name
        sh(self.repo, "init", "-q", "-b", "main")
        sh(self.repo, "config", "user.email", "t@example.com")
        sh(self.repo, "config", "user.name", "t")
        Path(self.repo, "tests").mkdir()
        Path(self.repo, "tests", "test_a.py").write_text("def test_a():\n    assert f() == 1\n    assert g() == 2\n")
        Path(self.repo, "app.py").write_text("x = 1\n")
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-qm", "base")
        self.base = subprocess.run(["git", "-C", self.repo, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        sh(self.repo, "checkout", "-qb", "feature")
        self.cwd = os.getcwd()
        os.chdir(self.repo)

    def tearDown(self):
        os.chdir(self.cwd)
        self.folder.cleanup()

    def run_gate(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = gate.main(list(argv))
        return code, json.loads(out.getvalue())

    def test_every_command_runs_and_a_failure_carries_its_tail(self):
        code, summary = self.run_gate("--run", self.repo, "echo ok", "echo broken >&2; exit 3", "echo after")
        self.assertEqual((code, summary["status"]), (1, "fail"))
        self.assertEqual([row["exit"] for row in summary["commands"]], [0, 3, 0])
        self.assertEqual(summary["commands"][1]["tail"], "broken")
        self.assertNotIn("tail", summary["commands"][0])
        self.assertTrue(summary["log"].startswith(self.repo))
        self.assertIn("$ echo after", Path(summary["log"]).read_text())

    def test_a_green_gate_passes(self):
        code, summary = self.run_gate("true")
        self.assertEqual((code, summary["status"]), (0, "pass"))

    def test_weakened_tests_are_listed_for_the_reviewer(self):
        Path(self.repo, "tests", "test_a.py").write_text("import pytest\n@pytest.mark.skip\ndef test_a():\n    assert f() == 1\n")
        Path(self.repo, "tests", "test_b.py").write_text("def test_b():\n    assert True\n")
        Path(self.repo, "app.py").write_text("x = 2\n")
        sh(self.repo, "add", "-A")
        sh(self.repo, "commit", "-qm", "change")
        _, summary = self.run_gate("--base", self.base, "true")
        rows = {row["file"]: row for row in summary["changed_tests"]}
        self.assertEqual(set(rows), {"tests/test_a.py", "tests/test_b.py"})
        self.assertEqual((rows["tests/test_a.py"]["assertions_lost"], rows["tests/test_a.py"]["skips_added"]), (1, 1))
        self.assertEqual(rows["tests/test_b.py"]["status"], "added")

    def test_the_default_base_is_the_merge_base_with_main(self):
        self.assertEqual(gate.default_base(self.repo), self.base)

    def test_test_paths(self):
        for path in ("tests/x.py", "src/a.test.ts", "pkg/b_test.go", "test_c.py", "app/__tests__/d.js", "e.spec.js"):
            self.assertTrue(gate.TEST_PATH.search(path), path)
        for path in ("src/testing.py", "contest/app.py", "README.md"):
            self.assertFalse(gate.TEST_PATH.search(path), path)


if __name__ == "__main__":
    unittest.main()
