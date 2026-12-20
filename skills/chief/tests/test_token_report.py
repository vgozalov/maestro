import importlib.util
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "token-report.py"
spec = importlib.util.spec_from_file_location("token_report", SCRIPT)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def message(when, mid, model, read, write=0, out=100):
    return json.dumps({"type": "assistant", "timestamp": when.isoformat().replace("+00:00", "Z"),
                       "message": {"id": mid, "model": model, "usage": {
                           "input_tokens": 10, "cache_creation_input_tokens": write,
                           "cache_read_input_tokens": read, "output_tokens": out}}})


class TokenReportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = Path(self.tmp.name)
        project = self.config / "projects" / "-repo"
        (project / "s1" / "subagents").mkdir(parents=True)
        now = datetime.now(timezone.utc)
        recent = now - timedelta(days=1)
        old = now - timedelta(days=30)
        (project / "s1.jsonl").write_text("\n".join([
            message(recent, "m1", "claude-opus-5-5", 60_000),
            message(recent, "m1", "claude-opus-5-5", 60_000),  # a streamed message written twice counts once
            message(recent, "m2", "claude-opus-5-5", 250_000),
            "not json",
        ]))
        (project / "s1" / "subagents" / "agent-a.jsonl").write_text(message(recent, "a1", "claude-sonnet-5-5", 44_000))
        (project / "s1" / "subagents" / "agent-a.meta.json").write_text(json.dumps({"agentType": "general-purpose"}))
        (project / "s1" / "subagents" / "agent-b.jsonl").write_text(message(recent, "b1", "claude-haiku-5-5", 20_000))
        (project / "s1" / "subagents" / "agent-b.meta.json").write_text(json.dumps({"agentType": "maestro:worker"}))
        (project / "s0.jsonl").write_text(message(old, "o1", "claude-unknown-9", 1_000))
        os.utime(project / "s0.jsonl", (old.timestamp(), old.timestamp()))

    def tearDown(self):
        self.tmp.cleanup()

    def run_report(self, *args):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(report.main(["--config-dir", str(self.config), "--json", *args]), 0)
        return json.loads(buffer.getvalue())["windows"]

    def test_current_window_splits_main_and_subagents(self):
        current = self.run_report("--days", "7")["current"]
        self.assertEqual(current["main"]["requests"], 2)
        self.assertEqual(current["main"]["prompts_over_200k"], 1)
        self.assertEqual(current["main"]["startup_median_tokens"]["main session"]["median"], 60_010)
        self.assertEqual(current["subagents"]["startup_median_tokens"]["general-purpose"]["median"], 44_010)
        self.assertEqual(current["subagents"]["startup_median_tokens"]["maestro:worker"]["median"], 20_010)
        self.assertGreater(current["main"]["cost_by_model"]["claude-opus-5-5"], 0)

    def test_compare_window_and_unpriced_models(self):
        windows = self.run_report("--days", "7", "--compare", "33")
        earlier = windows["earlier"]["main"]
        self.assertEqual(earlier["requests"], 1)
        self.assertEqual(earlier["unpriced_requests"], 1)
        self.assertEqual(earlier["cost_usd"], 0)

    def test_table_output_names_both_kinds(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            report.main(["--config-dir", str(self.config), "--days", "7"])
        self.assertIn("subagents", buffer.getvalue())
        self.assertIn("start-up context", buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
