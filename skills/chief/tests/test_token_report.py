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


def stamp(when):
    return when.isoformat().replace("+00:00", "Z")


def user(when, text, origin=None, sidechain=False):
    entry = {"type": "user", "timestamp": stamp(when), "isSidechain": sidechain,
             "message": {"role": "user", "content": [{"type": "text", "text": text}]}}
    if origin:
        entry["origin"] = {"kind": origin}
    return json.dumps(entry)


def request(when, mid, read, write, sidechain=False, model="claude-opus-5-5"):
    entry = json.loads(message(when, mid, model, read, write))
    entry["isSidechain"] = sidechain
    return json.dumps(entry)


class ColdReturnsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config = Path(self.tmp.name)
        self.project = self.config / "projects" / "-repo"
        (self.project / "s1" / "subagents").mkdir(parents=True)
        self.now = datetime.now(timezone.utc)
        self.t = self.now - timedelta(days=1)
        chief = report.load_chief_run()
        self.prices, self.price = chief.load_prices(), chief.price_claude

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, lines, name="s1.jsonl"):
        (self.project / name).write_text("\n".join(lines))

    def scan(self):
        return report.scan_cold(str(self.config), self.now - timedelta(days=7), self.now + timedelta(minutes=1),
                                self.price, self.prices)

    def test_cold_buckets_by_gap_and_cause(self):
        t = self.t
        self.write([
            request(t, "r1", 60_000, 0),
            user(t + timedelta(minutes=69), "hello again", "human"),
            request(t + timedelta(minutes=70), "r2", 1_000, 90_000),
            user(t + timedelta(minutes=249), "<task-notification>done</task-notification>", "task-notification"),
            request(t + timedelta(minutes=250), "r3", 0, 90_000),
            request(t + timedelta(minutes=251), "r4", 100_000, 30_000),
            request(t + timedelta(minutes=300), "r5", 0, 10_000),
        ])
        cold = self.scan()
        self.assertEqual(cold["buckets"]["55m-2h"]["count"], 1)
        self.assertEqual(cold["buckets"]["2h-8h"]["count"], 1)
        self.assertEqual(cold["buckets"]["<55m"]["count"], 0)
        self.assertEqual(cold["causes_55m_8h"]["typed"]["count"], 1)
        self.assertEqual(cold["causes_55m_8h"]["background task"]["count"], 1)
        self.assertLess(cold["buckets"]["55m-2h"]["warm_cost_usd"], cold["buckets"]["55m-2h"]["cost_usd"])

    def test_cold_gap_boundaries_and_first_request(self):
        t = self.t
        self.write([
            request(t, "r1", 0, 50_000),
            request(t + timedelta(minutes=54), "r2", 0, 50_000),
            request(t + timedelta(minutes=109), "r3", 0, 50_000),
            request(t + timedelta(minutes=229), "r4", 0, 50_000),
            request(t + timedelta(minutes=709), "r5", 0, 50_000),
            request(t + timedelta(minutes=1189), "r6", 0, 50_000),
        ])
        counts = {name: bucket["count"] for name, bucket in self.scan()["buckets"].items()}
        self.assertEqual(counts, {"first": 1, "<55m": 1, "55m-2h": 1, "2h-8h": 1, ">8h": 2})

    def test_cold_ignores_subagents_and_counts_beats(self):
        t = self.t
        self.write([
            request(t, "r1", 60_000, 0),
            user(t + timedelta(minutes=50), report.BEAT_MARKER + " Reply with exactly . and nothing else; no tools."),
            request(t + timedelta(minutes=51), "r2", 60_000, 0),
            user(t + timedelta(minutes=110), "do the maestro heartbeat thing please", "human"),
            request(t + timedelta(minutes=111), "r3", 0, 60_000),
            user(t + timedelta(minutes=200), "maestro heartbeat: off for this session, the cache expired"),
            request(t + timedelta(minutes=201), "r4", 0, 60_000),
        ])
        (self.project / "s1" / "subagents" / "agent-a.jsonl").write_text(
            request(t + timedelta(minutes=300), "a1", 0, 90_000))
        self.write([request(t, "x1", 0, 90_000, sidechain=True)], "s2.jsonl")
        cold = self.scan()
        self.assertEqual(cold["beats"]["count"], 1)
        self.assertGreater(cold["beats"]["cost_usd"], 0)
        self.assertEqual(cold["causes_55m_8h"]["typed"]["count"], 1)
        self.assertEqual(cold["causes_55m_8h"]["other"]["count"], 1)
        self.assertEqual(cold["causes_55m_8h"]["heartbeat"]["count"], 0)
        self.assertEqual(sum(bucket["count"] for bucket in cold["buckets"].values()), 2)

    def test_cold_beat_that_rebuilt_the_cache_is_a_heartbeat_cause(self):
        t = self.t
        self.write([
            request(t, "r1", 60_000, 0),
            user(t + timedelta(minutes=59), report.BEAT_MARKER),
            request(t + timedelta(minutes=60), "r2", 0, 60_000),
        ])
        cold = self.scan()
        self.assertEqual(cold["causes_55m_8h"]["heartbeat"]["count"], 1)
        self.assertEqual(cold["beats"]["count"], 1)

    def test_cold_hook_cause_and_window(self):
        t = self.t
        hook = json.dumps({"type": "attachment", "timestamp": stamp(t + timedelta(minutes=99)), "isSidechain": False,
                           "attachment": {"type": "hook_success"}})
        self.write([request(t, "r1", 60_000, 0), hook, request(t + timedelta(minutes=100), "r2", 0, 60_000)])
        self.assertEqual(self.scan()["causes_55m_8h"]["hook"]["count"], 1)
        late = report.scan_cold(str(self.config), self.now - timedelta(days=7), t + timedelta(minutes=50),
                                self.price, self.prices)
        self.assertEqual(sum(bucket["count"] for bucket in late["buckets"].values()), 0)

    def test_cold_queued_command_counts_as_typed_and_peer_as_background_task(self):
        t = self.t
        queued = json.dumps({"type": "attachment", "timestamp": stamp(t + timedelta(minutes=69)), "isSidechain": False,
                             "attachment": {"type": "queued_command"}})
        self.write([
            request(t, "r1", 60_000, 0),
            queued,
            request(t + timedelta(minutes=70), "r2", 0, 60_000),
            user(t + timedelta(minutes=139), "handed back", "peer"),
            request(t + timedelta(minutes=140), "r3", 0, 60_000),
        ])
        causes = self.scan()["causes_55m_8h"]
        self.assertEqual(causes["typed"]["count"], 1)
        self.assertEqual(causes["background task"]["count"], 1)
        self.assertEqual(causes["other"]["count"], 0)

    def test_cold_beat_delivered_as_queued_command_is_a_heartbeat(self):
        t = self.t
        queued = json.dumps({"type": "attachment", "timestamp": stamp(t + timedelta(minutes=69)), "isSidechain": False,
                             "attachment": {"type": "queued_command", "prompt": report.BEAT_MARKER + " Reply with exactly ."}})
        self.write([request(t, "r1", 60_000, 0), queued, request(t + timedelta(minutes=70), "r2", 0, 60_000)])
        cold = self.scan()
        self.assertEqual(cold["causes_55m_8h"]["heartbeat"]["count"], 1)
        self.assertEqual(cold["causes_55m_8h"]["typed"]["count"], 0)
        self.assertEqual(cold["beats"]["count"], 1)

    def test_cold_wrapped_beat_line_is_still_a_heartbeat(self):
        t = self.t
        wrapped = json.dumps({"type": "attachment", "timestamp": stamp(t + timedelta(minutes=69)), "isSidechain": False,
                              "attachment": {"type": "queued_command",
                                             "prompt": "<system-reminder>Stop hook feedback: " + report.BEAT_MARKER + " Reply with exactly .</system-reminder>"}})
        self.write([
            request(t, "r1", 60_000, 0), wrapped, request(t + timedelta(minutes=70), "r2", 0, 60_000),
            user(t + timedelta(minutes=139), "Stop hook feedback: " + report.BEAT_MARKER + " Reply with exactly .", None),
            request(t + timedelta(minutes=140), "r3", 0, 60_000),
        ])
        cold = self.scan()
        self.assertEqual(cold["causes_55m_8h"]["heartbeat"]["count"], 2)
        self.assertEqual(cold["causes_55m_8h"]["typed"]["count"], 0)
        self.assertEqual(cold["beats"]["count"], 2)

    def test_cold_a_typed_message_that_quotes_the_beat_line_stays_typed(self):
        t = self.t
        self.write([
            request(t, "r1", 60_000, 0),
            user(t + timedelta(minutes=69), "what is this: " + report.BEAT_MARKER, "human"),
            request(t + timedelta(minutes=70), "r2", 0, 60_000),
        ])
        cold = self.scan()
        self.assertEqual(cold["causes_55m_8h"]["typed"]["count"], 1)
        self.assertEqual(cold["causes_55m_8h"]["heartbeat"]["count"], 0)

    def test_cold_the_real_interactive_wake_is_a_heartbeat_not_a_background_task(self):
        t = self.t
        text = ('<task-notification>\n<summary>Stop hook feedback</summary>\n</task-notification>\n<system-reminder>\n'
                'Stop hook blocking error from command "Stop": ' + report.BEAT_MARKER + ' Reply with exactly . and nothing else; no tools.\n\n</system-reminder>')
        enqueue = json.dumps({"type": "queue-operation", "operation": "enqueue", "timestamp": stamp(t + timedelta(minutes=69)), "content": text})
        self.write([
            request(t, "r1", 60_000, 0), enqueue,
            user(t + timedelta(minutes=69), text, "task-notification"),
            request(t + timedelta(minutes=70), "r2", 0, 60_000),
        ])
        cold = self.scan()
        self.assertEqual(cold["causes_55m_8h"]["heartbeat"]["count"], 1)
        self.assertEqual(cold["causes_55m_8h"]["background task"]["count"], 0)
        self.assertEqual(cold["beats"]["count"], 1)

    def test_cold_cli_prints_the_section(self):
        t = self.t
        self.write([request(t, "r1", 60_000, 0), request(t + timedelta(minutes=70), "r2", 1_000, 90_000)])
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(report.main(["--cold", "--config-dir", str(self.config)]), 0)
        self.assertIn("cold returns", buffer.getvalue())
        self.assertIn("55m-2h", buffer.getvalue())
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            report.main(["--cold", "--json", "--config-dir", str(self.config)])
        self.assertEqual(json.loads(buffer.getvalue())["buckets"]["55m-2h"]["count"], 1)


if __name__ == "__main__":
    unittest.main()
