"""Tests for scripts/cache-heartbeat.py, the decision rules of the cache heartbeat. Every case builds
fake transcript lines; time is plain numbers (T0 plus a number of units), nothing waits."""
import importlib.util
import json
import os
import tempfile
import unittest
import unittest.mock
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "cache-heartbeat.py"
spec = importlib.util.spec_from_file_location("cache_heartbeat", SCRIPT)
hb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hb)

T0 = 1_800_000_000.0
U = 1.0
NUM = {"heartbeat": True, "heartbeat_min_context_tokens": 50000, "heartbeat_idle_minutes": 50, "heartbeat_max_hours": 8}
_uuid = iter(range(1, 100000))


def iso(when):
    return datetime.fromtimestamp(when, timezone.utc).isoformat().replace("+00:00", "Z")


def req(ts, mid, read, write, w1h, model="claude-opus-5-5", tools=()):
    """An assistant line as Claude Code writes it while a response streams."""
    usage = {"input_tokens": 10, "cache_read_input_tokens": read, "cache_creation_input_tokens": write,
             "cache_creation": {"ephemeral_1h_input_tokens": w1h, "ephemeral_5m_input_tokens": write - w1h}}
    content = [{"type": "tool_use", "id": tool, "name": "Bash", "input": {}} for tool in tools] or [{"type": "text", "text": "ok"}]
    return {"type": "assistant", "uuid": f"u{next(_uuid)}", "timestamp": iso(ts),
            "message": {"id": mid, "model": model, "usage": usage, "content": content}}


def prompt(ts, text="go"):
    return {"type": "user", "uuid": f"u{next(_uuid)}", "timestamp": iso(ts), "message": {"role": "user", "content": text}}


def result(ts, tool):
    return {"type": "user", "uuid": f"u{next(_uuid)}", "timestamp": iso(ts),
            "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tool, "content": "done"}]}}


def warm(ts=T0, read=70000, write=500, w1h=500, mid="m1"):
    return req(ts, mid, read, write, w1h)


class ReadingTest(unittest.TestCase):
    def test_newest_request_skips_synthetic_queue_and_sidechain(self):
        side = req(T0 + 9 * U, "side", 1, 1, 1)
        side["isSidechain"] = True
        lines = [json.dumps(prompt(T0)), json.dumps(warm(T0 + 1 * U)), json.dumps(warm(T0 + 2 * U)), "not json",
                 json.dumps(req(T0 + 3 * U, "syn", 0, 0, 0, model="<synthetic>")),
                 json.dumps({"type": "queue-operation", "timestamp": iso(T0 + 4 * U)}), json.dumps(side)]
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "s.jsonl")
            Path(path).write_text("\n".join(lines))
            entries = hb.read_entries(path)
        self.assertEqual(len(entries), 5)  # the bad line and the sidechain line are dropped
        found = hb.newest_request(entries)
        self.assertEqual(found["id"], "m1")
        self.assertEqual(found["ts"], T0)  # the start is the prompt before the first m1 line
        self.assertEqual(found["usage"]["cache_read_input_tokens"], 70000)
        self.assertEqual(found["uuid"], entries[2]["uuid"])

    def test_missing_file_reads_as_no_entries(self):
        self.assertEqual(hb.read_entries("/nonexistent/s.jsonl"), [])
        self.assertIsNone(hb.newest_request([]))

    def test_a_request_with_no_line_before_it_starts_at_its_own_timestamp(self):
        self.assertEqual(hb.newest_request([warm(T0 + 3 * U)])["ts"], T0 + 3 * U)

    def test_parse_time_reads_iso_z_and_refuses_junk(self):
        self.assertEqual(hb.parse_time("2027-01-15T08:00:00.500Z"), datetime(2027, 1, 15, 8, 0, 0, 500000, timezone.utc).timestamp())
        self.assertIsNone(hb.parse_time("soon"))
        self.assertIsNone(hb.parse_time(None))

    def test_context_counts_input_read_and_write(self):
        self.assertEqual(hb.context_tokens({"input_tokens": 10, "cache_read_input_tokens": 60000, "cache_creation_input_tokens": 500}), 60510)

    def test_unit_from_env(self):
        for value, expected in (("0.5", 0.5), (None, 60.0), ("x", 60.0), ("0", 60.0), ("-3", 60.0), ("nan", 60.0)):
            env = {} if value is None else {"MAESTRO_HEARTBEAT_UNIT_SECONDS": value}
            with unittest.mock.patch.dict(os.environ, env, clear=False):
                if value is None:
                    os.environ.pop("MAESTRO_HEARTBEAT_UNIT_SECONDS", None)
                self.assertEqual(hb.unit_seconds(), expected, value)


class DecideTest(unittest.TestCase):
    def test_fires_after_idle_minutes(self):
        e = [warm()]
        self.assertEqual(hb.decide(e, T0 + 49 * U, NUM, U, {}), "wait")
        self.assertEqual(hb.decide(e, T0 + 50 * U, NUM, U, {}), "fire")

    def test_unarmed_at_or_below_min_context(self):
        at = [req(T0, "m1", 49490, 500, 500)]  # 10 + 49490 + 500 = 50000
        over = [req(T0, "m1", 49491, 500, 500)]
        self.assertEqual(hb.decide(at, T0 + 50 * U, NUM, U, {}), "unarmed")
        self.assertEqual(hb.decide(over, T0 + 50 * U, NUM, U, {}), "fire")

    def test_unarmed_without_any_request(self):
        self.assertEqual(hb.decide([prompt(T0)], T0 + 50 * U, NUM, U, {}), "unarmed")

    def test_unarmed_on_five_minute_cache(self):
        self.assertEqual(hb.decide([req(T0, "m1", 70000, 500, 0)], T0 + 50 * U, NUM, U, {}), "unarmed")

    def test_full_cache_hit_uses_earlier_write_to_tell_ttl(self):
        e = [req(T0 - 10 * U, "m0", 60000, 9000, 9000), prompt(T0), req(T0 + 1 * U, "m1", 70000, 0, 0)]
        self.assertEqual(hb.decide(e, T0 + 50 * U, NUM, U, {}), "fire")
        self.assertTrue(hb.uses_1h_cache(e))
        self.assertFalse(hb.uses_1h_cache([req(T0, "m1", 70000, 0, 0)]))  # nothing was ever written: cannot tell

    def test_stands_down_near_ttl(self):
        e = [warm()]
        self.assertEqual(hb.decide(e, T0 + 54 * U, NUM, U, {}), "fire")
        self.assertEqual(hb.decide(e, T0 + 55 * U, NUM, U, {}), "stand_down")

    def test_idle_anchors_on_request_start(self):
        e = [prompt(T0), warm(T0 + 1 * U), warm(T0 + 5 * U)]
        self.assertEqual(hb.decide(e, T0 + 50 * U, NUM, U, {}), "fire")
        self.assertEqual(hb.decide(e, T0 + 55 * U, NUM, U, {}), "stand_down")

    def test_parallel_tool_calls_on_two_lines(self):
        e = [prompt(T0), req(T0 + 1 * U, "m1", 70000, 500, 500, tools=("t1",)),
             req(T0 + 2 * U, "m1", 70000, 500, 500, tools=("t2",)), result(T0 + 3 * U, "t2")]
        self.assertTrue(hb.tool_running(e))
        self.assertEqual(hb.decide(e, T0 + 52 * U, NUM, U, {}), "busy")
        done = e + [result(T0 + 4 * U, "t1")]
        self.assertFalse(hb.tool_running(done))
        self.assertEqual(hb.decide(done, T0 + 52 * U, NUM, U, {}), "fire")

    def test_running_foreground_tool_is_busy(self):
        e = [prompt(T0), req(T0 + 1 * U, "m1", 70000, 500, 500, tools=("t1",))]
        self.assertEqual(hb.decide(e, T0 + 52 * U, NUM, U, {}), "busy")
        self.assertEqual(hb.decide(e, T0 + 56 * U, NUM, U, {}), "stand_down")  # past the margin the cache is as good as gone

    def test_only_the_newest_message_counts_for_running_tools(self):
        e = [prompt(T0), req(T0 + 1 * U, "m1", 70000, 500, 500, tools=("t1",)),
             prompt(T0 + 2 * U), req(T0 + 3 * U, "m2", 70000, 500, 500)]
        self.assertFalse(hb.tool_running(e))

    def test_background_task_with_immediate_result_is_not_busy(self):
        e = [warm(T0 + 0 * U), result(T0 + 1 * U, "t1")]
        e[0]["message"]["content"] = [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {}}]
        self.assertEqual(hb.decide(e, T0 + 50 * U, NUM, U, {}), "fire")

    def test_switch_and_state_turn_it_off(self):
        e = [warm()]
        self.assertEqual(hb.decide(e, T0 + 50 * U, dict(NUM, heartbeat=False), U, {}), "off")
        self.assertEqual(hb.decide(e, T0 + 50 * U, NUM, U, {"off": "expired"}), "off")

    def test_deadline_after_max_hours(self):
        e = [warm()]
        self.assertEqual(hb.decide(e, T0 + 479 * U, NUM, U, {"since": T0}), "stand_down")
        self.assertEqual(hb.decide(e, T0 + 480 * U, NUM, U, {"since": T0}), "deadline")
        self.assertEqual(hb.decide(e, T0 + 480 * U, NUM, U, {}), "stand_down")  # no start recorded: no deadline

    def test_off_outranks_deadline_and_deadline_outranks_the_rest(self):
        e = [warm()]
        self.assertEqual(hb.decide(e, T0 + 480 * U, NUM, U, {"since": T0, "off": "expired"}), "off")
        self.assertEqual(hb.decide([], T0 + 480 * U, NUM, U, {"since": T0}), "deadline")

    def test_a_longer_unit_scales_every_threshold(self):
        e = [warm()]
        self.assertEqual(hb.decide(e, T0 + 49 * 60, NUM, 60.0, {}), "wait")
        self.assertEqual(hb.decide(e, T0 + 50 * 60, NUM, 60.0, {}), "fire")


class AuditTest(unittest.TestCase):
    def test_audit(self):
        beat = [warm(), prompt(T0 + 50 * U, hb.BEAT_LINE)]
        expired = req(T0 + 51 * U, "m2", 1000, 90000, 90000)
        fine = req(T0 + 51 * U, "m2", 90000, 100, 100)
        self.assertEqual(hb.audit(beat + [expired], T0 + 50 * U - 0.1), ("expired", expired["message"]["usage"]))
        self.assertEqual(hb.audit(beat + [fine], T0 + 50 * U - 0.1), ("ok", fine["message"]["usage"]))
        self.assertEqual(hb.audit(beat, T0 + 50 * U - 0.1), ("none", None))

    def test_a_request_before_the_beat_is_not_the_beats(self):
        self.assertEqual(hb.audit([warm()], T0 + 50 * U), ("none", None))

    def test_compact_boundary_between_beat_and_request_skips_the_audit(self):
        boundary = {"type": "system", "subtype": "compact_boundary", "uuid": "c1", "timestamp": iso(T0 + 50.5 * U)}
        e = [warm(), prompt(T0 + 50 * U), boundary, req(T0 + 51 * U, "m2", 0, 90000, 90000)]
        self.assertEqual(hb.audit(e, T0 + 49.9 * U)[0], "skip")
        old = dict(boundary, timestamp=iso(T0 + 10 * U))
        e = [warm(), old, prompt(T0 + 50 * U), req(T0 + 51 * U, "m2", 0, 90000, 90000)]
        self.assertEqual(hb.audit(e, T0 + 49.9 * U)[0], "expired")


class NumbersTest(unittest.TestCase):
    def numbers(self, stored=None):
        with tempfile.TemporaryDirectory() as home, unittest.mock.patch.dict(os.environ, {"CHIEF_HOME": home}):
            if stored is not None:
                Path(home, "settings.json").write_text(json.dumps(stored))
            return hb.load_numbers()

    def test_settings_defaults_carry_the_heartbeat(self):
        found = self.numbers()
        for key, value in NUM.items():
            self.assertEqual(found[key], value, key)
        self.assertIs(found["heartbeat"], True)

    def test_settings_file_can_switch_it_off(self):
        self.assertFalse(self.numbers({"heartbeat": False})["heartbeat"])

    def test_out_of_range_settings_are_clamped(self):
        self.assertEqual(self.numbers({"heartbeat_idle_minutes": 0})["heartbeat_idle_minutes"], 5)
        self.assertEqual(self.numbers({"heartbeat_idle_minutes": 70})["heartbeat_idle_minutes"], 54)
        self.assertEqual(self.numbers({"heartbeat_idle_minutes": 30})["heartbeat_idle_minutes"], 30)
        self.assertEqual(self.numbers({"heartbeat_max_hours": 0})["heartbeat_max_hours"], 0.5)
        self.assertEqual(self.numbers({"heartbeat_max_hours": 100})["heartbeat_max_hours"], 24)
        self.assertEqual(self.numbers({"heartbeat_min_context_tokens": -5})["heartbeat_min_context_tokens"], 0)


class ConstantsTest(unittest.TestCase):
    def test_the_contract_values(self):
        self.assertEqual((hb.TTL_UNITS, hb.STAND_DOWN_UNITS), (60, 55))
        self.assertEqual(hb.SHELLS, {"sh", "bash", "zsh", "dash", "env"})
        self.assertEqual(hb.BEAT_LINE, "maestro heartbeat: keeping the prompt cache warm. Reply with exactly . and nothing else; no tools.")
        self.assertEqual(hb.OFF_LINE.format(write=90, read=1),
                         "maestro heartbeat: off for this session, the cache had expired before the beat (wrote 90k, read 1k). "
                         "Reply with exactly this line and nothing else: maestro heartbeat is off for this session because the cache had expired.")


if __name__ == "__main__":
    unittest.main()
