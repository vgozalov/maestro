import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
spec = importlib.util.spec_from_file_location("run_codex_job", SCRIPTS / "run-codex-job.py")
job = importlib.util.module_from_spec(spec)
spec.loader.exec_module(job)

QUIET = "import time; time.sleep(30)"
BUSY = "import sys, time\nfor _ in range(8):\n    print('{}', flush=True); time.sleep(0.1)"


class WatchTest(unittest.TestCase):
    def run_child(self, code, stall, ceiling):
        with tempfile.TemporaryDirectory() as folder:
            log_path = os.path.join(folder, "events.jsonl")
            with open(log_path, "w") as log:
                process = subprocess.Popen([sys.executable, "-c", code], stdout=log)
                return job.watch(process, log_path, stall, ceiling, poll=0.05), process.returncode

    def test_a_silent_job_is_stopped_as_stalled(self):
        stopped, code = self.run_child(QUIET, stall=0.4, ceiling=60)
        self.assertEqual(stopped, "stalled")
        self.assertIsNotNone(code)

    def test_a_job_that_keeps_writing_runs_to_the_end(self):
        stopped, code = self.run_child(BUSY, stall=0.5, ceiling=60)
        self.assertIsNone(stopped)
        self.assertEqual(code, 0)

    def test_a_job_past_the_ceiling_is_timed_out_even_while_writing(self):
        stopped, _ = self.run_child("import time\nwhile True:\n    print('{}', flush=True); time.sleep(0.05)",
                                    stall=5, ceiling=0.4)
        self.assertEqual(stopped, "timed_out")

    def test_a_running_shell_command_gets_the_longer_limit(self):
        started = json.dumps({"type": "item.started", "item": {"type": "command_execution", "command": "npm test"}})
        code = f"import time; print({started!r}, flush=True); time.sleep(1.2)"
        with tempfile.TemporaryDirectory() as folder:
            log_path = os.path.join(folder, "events.jsonl")
            with open(log_path, "w") as log:
                process = subprocess.Popen([sys.executable, "-c", code], stdout=log)
                stopped = job.watch(process, log_path, 0.3, 60, poll=0.05, command_stall_seconds=5)
            self.assertTrue(job.command_running(log_path))
        self.assertIsNone(stopped)

    def test_a_stopped_status_wins_over_the_exit_code(self):
        self.assertEqual(job.classify(-15, None, "stalled"), "stalled")
        self.assertEqual(job.classify(0, None), "completed")


class SettingsTest(unittest.TestCase):
    def test_defaults_without_a_settings_file(self):
        with tempfile.TemporaryDirectory() as home:
            os.environ["CHIEF_HOME"] = home
            try:
                self.assertEqual(job.settings(), {"codex_stall_minutes": 20, "codex_command_stall_minutes": 60,
                                                  "codex_max_hours": 6})
            finally:
                del os.environ["CHIEF_HOME"]

    def test_the_settings_file_overrides_numbers_and_ignores_junk(self):
        with tempfile.TemporaryDirectory() as home:
            Path(home, "settings.json").write_text(json.dumps({"codex_stall_minutes": 30, "codex_max_hours": "x"}))
            os.environ["CHIEF_HOME"] = home
            try:
                self.assertEqual(job.settings(), {"codex_stall_minutes": 30, "codex_command_stall_minutes": 60,
                                                  "codex_max_hours": 6})
                args = job.parse_args(["--model", "gpt-6-luna"])
                self.assertEqual((args.stall_minutes, args.max_hours), (30, 6))
            finally:
                del os.environ["CHIEF_HOME"]


if __name__ == "__main__":
    unittest.main()
