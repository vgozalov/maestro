"""Tests for scripts/cache-heartbeat.py, the decision rules of the cache heartbeat. Every case builds
fake transcript lines; time is plain numbers (T0 plus a number of units), nothing waits."""
import contextlib
import fcntl
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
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
FAST = 0.5  # seconds per unit in script runs; 5 units (beat due to stand-down) must outlast a slow machine's script start
NUM = {"heartbeat": True, "heartbeat_min_context_tokens": 50000, "heartbeat_idle_minutes": 50, "heartbeat_max_hours": 8,
       "heartbeat_question_minutes": 45}
_uuid = iter(range(1, 100000))


def setUpModule():
    """The timer asks Claude Code whether a person is attending; fix the answer so a test run under
    claude -p (or inside a chat) behaves the same."""
    patcher = unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ATTENDED": "1"})
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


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


def real_wake(ts):
    """The beat's wake as the interactive session wrote it in the live trial: a queue-operation enqueue
    holding the text, then the user line with origin task-notification wrapping the beat line."""
    text = ('<task-notification>\n<summary>Stop hook feedback</summary>\n</task-notification>\n<system-reminder>\n'
            'Stop hook blocking error from command "Stop": ' + hb.BEAT_LINE + '\n\n</system-reminder>')
    return [{"type": "queue-operation", "operation": "enqueue", "timestamp": iso(ts), "content": text},
            {"type": "user", "uuid": f"u{next(_uuid)}", "timestamp": iso(ts + 0.0001), "message": {"role": "user", "content": text},
             "origin": {"kind": "task-notification", "producer": "session-task"}, "promptSource": "system"}]


def headless_wake(ts):
    """The same wake under claude -p: no origin, the hook's feedback with a lead-in and a trailer."""
    text = ('Stop hook feedback:\n[python3 -B "/x/scripts/cache-heartbeat.py"]: ' + hb.BEAT_LINE +
            '\n\nThis hook comes from the maestro@inline plugin.')
    return {"type": "user", "uuid": f"u{next(_uuid)}", "timestamp": iso(ts), "message": {"role": "user", "content": text}, "isMeta": True}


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
        self.assertEqual(hb.decide(done, T0 + 54 * U, NUM, U, {}), "fire")  # 50 units after the last result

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
        self.assertEqual(hb.decide(e, T0 + 50 * U, NUM, U, {}), "wait")  # the result is newer: its response is due
        self.assertEqual(hb.decide(e, T0 + 51 * U, NUM, U, {}), "fire")  # 50 units after the result

    def test_a_prompt_newer_than_the_last_response_restarts_the_idle_clock(self):
        e = [warm(), prompt(T0 + 51 * U)]  # typed late; the model has not written its first line yet
        self.assertEqual(hb.decide(e, T0 + 52 * U, NUM, U, {}), "wait")
        self.assertEqual(hb.decide(e, T0 + 101 * U, NUM, U, {}), "fire")  # 50 units after the prompt
        self.assertEqual(hb.decide(e, T0 + 106 * U, NUM, U, {}), "stand_down")

    def test_a_tool_result_newer_than_the_last_response_restarts_the_idle_clock(self):
        e = [prompt(T0), req(T0 + 1 * U, "m1", 70000, 500, 500, tools=("t1",)), result(T0 + 52 * U, "t1")]
        self.assertFalse(hb.tool_running(e))
        self.assertEqual(hb.decide(e, T0 + 53 * U, NUM, U, {}), "wait")

    def test_a_queued_command_newer_than_the_last_response_restarts_the_idle_clock(self):
        queued = {"type": "attachment", "timestamp": iso(T0 + 51 * U), "attachment": {"type": "queued_command", "prompt": "more"}}
        self.assertEqual(hb.decide([warm(), queued], T0 + 52 * U, NUM, U, {}), "wait")

    def test_local_command_output_does_not_restart_the_idle_clock(self):
        local = dict(prompt(T0 + 40 * U, "<local-command-stdout>x</local-command-stdout>"), isMeta=True)
        self.assertEqual(hb.decide([warm(), local], T0 + 50 * U, NUM, U, {}), "fire")

    def test_slash_command_lines_without_ismeta_do_not_restart_the_idle_clock(self):
        # the shapes Claude Code writes for /usage and for a local command's output: type user, no isMeta
        usage_command = prompt(T0 + 45 * U, "<command-name>/usage</command-name>\n            <command-message>usage</command-message>\n"
                                            "            <command-args></command-args>")
        stdout = prompt(T0 + 45 * U, "<local-command-stdout>Set model to `Fable 5.2` and saved as your default</local-command-stdout>")
        blocks = {"type": "user", "uuid": "ub", "timestamp": iso(T0 + 45 * U),
                  "message": {"role": "user", "content": [{"type": "text", "text": "<command-args>x</command-args>"}]}}
        for line in (usage_command, stdout, blocks, prompt(T0 + 45 * U, "<command-message>usage</command-message>")):
            self.assertNotIn("isMeta", line)
            self.assertEqual(hb.decide([warm(), line], T0 + 50 * U, NUM, U, {}), "fire", line)
            self.assertEqual(hb.decide([warm(), line], T0 + 55 * U, NUM, U, {}), "stand_down", line)
            self.assertIsNone(hb.pending_since([warm(), line]))
        self.assertEqual(hb.pending_since([warm(), usage_command, prompt(T0 + 46 * U, "a real prompt")]), T0 + 46 * U)

    def test_a_prompt_answered_by_a_later_response_changes_nothing(self):
        e = [warm(), prompt(T0 + 10 * U), warm(T0 + 11 * U, mid="m2")]
        self.assertEqual(hb.decide(e, T0 + 60 * U, NUM, U, {}), "fire")  # request m2 started at T0+10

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


class DecideQuestionTest(unittest.TestCase):
    def at(self, idle, entries=None, numbers=NUM, state=None, unit=U):
        entries = [prompt(T0), req(T0, "m1", 70000, 500, 500, tools=("q1",))] if entries is None else entries
        return hb.decide_question(entries, T0 + idle * unit, numbers, unit, state or {})

    def test_closes_after_the_question_minutes(self):
        self.assertEqual(self.at(44), "wait")
        self.assertEqual(self.at(45), "close")

    def test_leaves_the_question_open_once_the_cache_is_nearly_cold(self):
        """A machine that slept through the moment: closing would pay for the rebuild with nobody there."""
        self.assertEqual(self.at(54), "close")
        self.assertEqual(self.at(55), "stand_down")

    def test_the_switch_and_an_off_session_leave_the_question_open(self):
        self.assertEqual(self.at(45, numbers=dict(NUM, heartbeat=False)), "off")
        self.assertEqual(self.at(45, state={"off": "expired"}), "off")

    def test_a_small_or_five_minute_cache_chat_keeps_its_question(self):
        self.assertEqual(self.at(45, entries=[req(T0, "m1", 40000, 500, 500)]), "unarmed")
        self.assertEqual(self.at(45, entries=[req(T0, "m1", 70000, 500, 0)]), "unarmed")
        self.assertEqual(self.at(45, entries=[]), "unarmed")

    def test_only_a_request_moves_the_clock(self):
        """A parallel tool's result or an agent's report waiting in the queue does not refresh the cache."""
        entries = [prompt(T0), req(T0, "m1", 70000, 500, 500, tools=("q1", "t2")), result(T0 + 30, "t2")]
        self.assertEqual(self.at(45, entries=entries), "close")

    def test_a_longer_unit_scales_the_thresholds(self):
        self.assertEqual(self.at(44, unit=60), "wait")
        self.assertEqual(self.at(45, unit=60), "close")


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
        self.assertEqual(self.numbers({"heartbeat_question_minutes": 0})["heartbeat_question_minutes"], 5)
        self.assertEqual(self.numbers({"heartbeat_question_minutes": 90})["heartbeat_question_minutes"], 54)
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


class LinearTest(unittest.TestCase):
    def test_requests_are_found_in_one_pass_per_message_id(self):
        entries = [req(T0 + n, f"m{n}", 70000, 10, 10) for n in range(400)]
        calls = []
        real = hb.is_request

        def counting(entry):
            calls.append(1)
            return real(entry)

        with unittest.mock.patch.object(hb, "is_request", counting):
            found = hb._requests(entries)
        self.assertEqual([r["id"] for r in found], [f"m{n}" for n in range(400)])
        self.assertLess(len(calls), 5 * len(entries))  # a scan per request would be 80000

    def test_a_streamed_response_still_starts_at_the_line_before_its_first_line(self):
        entries = [prompt(T0), warm(T0 + 1 * U, mid="m1"), warm(T0 + 2 * U, mid="m1"), prompt(T0 + 3 * U),
                   warm(T0 + 4 * U, mid="m2"), warm(T0 + 5 * U, mid="m2")]
        self.assertEqual([r["ts"] for r in hb._requests(entries)], [T0, T0 + 3 * U])


class StateTest(unittest.TestCase):
    def test_state_round_trips_and_a_damaged_file_reads_as_empty(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "sub", "s.json")
            self.assertEqual(hb.read_state(path), {})
            hb.write_state(path, {"pid": 5, "since": 1.5})
            self.assertEqual(hb.read_state(path), {"pid": 5, "since": 1.5})
            self.assertEqual(os.listdir(os.path.dirname(path)), ["s.json"])  # no temp file left behind
            Path(path).write_text("{not json")
            self.assertEqual(hb.read_state(path), {})

    def test_state_path_follows_chief_home(self):
        with unittest.mock.patch.dict(os.environ, {"CHIEF_HOME": "/x/home"}):
            self.assertEqual(hb.state_path("abc-1"), "/x/home/heartbeat/abc-1.json")
            self.assertEqual(os.path.dirname(hb.state_path("../../evil")), "/x/home/heartbeat")


class BeatTurnTest(unittest.TestCase):
    def wake(self, ts, text=None):
        return {"type": "user", "uuid": f"u{next(_uuid)}", "timestamp": iso(ts),
                "message": {"role": "user", "content": [{"type": "text", "text": text or hb.BEAT_LINE}]}}

    def origin(self, entry, kind):
        return dict(entry, origin={"kind": kind})

    def test_the_wake_entry_is_found_anywhere_in_the_entry(self):
        nested = {"type": "attachment", "timestamp": iso(T0 + 1 * U), "attachment": {"items": [{"prompt": hb.BEAT_LINE + " (x)"}]}}
        self.assertTrue(hb.beat_turn([nested], T0, "ok"))
        self.assertTrue(hb.beat_turn([self.wake(T0 + 1 * U)], T0, "ok"))

    def test_a_wrapped_wake_line_is_still_found(self):
        for text in ("Stop hook feedback: " + hb.BEAT_LINE, "<system-reminder>\n" + hb.BEAT_LINE + "\n</system-reminder>"):
            self.assertTrue(hb.beat_turn([self.wake(T0 + 1 * U, text)], T0, "ok"), text)
            later = self.origin(prompt(T0 + 2 * U), "human")
            self.assertFalse(hb.beat_turn([self.wake(T0 + 1 * U, text), later], T0, "."), text)
        queued = {"type": "attachment", "timestamp": iso(T0 + 1 * U),
                  "attachment": {"type": "queued_command", "prompt": "Stop hook feedback: " + hb.BEAT_LINE}}
        self.assertTrue(hb.beat_turn([queued], T0, "ok"))

    def test_a_typed_message_that_quotes_the_line_is_not_the_wake(self):
        quoted = self.origin(self.wake(T0 + 1 * U, "why does it say: " + hb.BEAT_LINE), "human")
        self.assertFalse(hb.beat_turn([quoted], T0, "ok"))
        self.assertTrue(hb.beat_turn([quoted, self.wake(T0 + 2 * U)], T0, "ok"))  # the real wake comes after the quote

    def test_a_wake_before_the_beat_does_not_count(self):
        self.assertFalse(hb.beat_turn([self.wake(T0 - 1 * U)], T0, "ok"))

    def test_a_typed_or_task_message_after_the_wake_ends_the_beat_turn(self):
        wake = self.wake(T0 + 1 * U)
        for kind in ("human", "task-notification"):
            later = self.origin(prompt(T0 + 2 * U), kind)
            self.assertFalse(hb.beat_turn([wake, later], T0, "."), kind)
        self.assertTrue(hb.beat_turn([wake, self.origin(prompt(T0 + 2 * U), "peer")], T0, "ok"))
        self.assertTrue(hb.beat_turn([self.origin(prompt(T0 + 0.5 * U), "human"), wake], T0, "ok"))  # before the wake

    def test_the_real_interactive_wake_is_the_beat_not_a_task_that_finished(self):
        wake = real_wake(T0 + 1 * U)
        self.assertFalse(hb._person_follows(wake))
        self.assertTrue(hb.beat_turn(wake, T0, "ok"))
        self.assertFalse(hb._person_before_beat(wake + [warm(T0 + 2 * U, mid="m2")], T0))
        self.assertTrue(hb.beat_turn([*wake, warm(T0 + 2 * U, mid="m2")], T0, "ok"))

    def test_a_real_task_notification_without_the_beat_line_still_ends_the_beat_turn(self):
        done = dict(prompt(T0 + 2 * U, "<task-notification>done</task-notification>"), origin={"kind": "task-notification"})
        self.assertTrue(hb._person_follows([done]))
        self.assertFalse(hb.beat_turn([*real_wake(T0 + 1 * U), done], T0, "."))
        self.assertTrue(hb._person_before_beat([done, *real_wake(T0 + 3 * U)], T0))

    def test_the_headless_wake_form_is_the_beat(self):
        wake = headless_wake(T0 + 1 * U)
        self.assertFalse(hb._person_follows([wake]))
        self.assertTrue(hb.beat_turn([wake], T0, "ok"))
        self.assertFalse(hb.beat_turn([wake, self.origin(prompt(T0 + 2 * U), "human")], T0, "."))

    def test_the_dot_reply_counts_only_when_there_is_no_wake_entry(self):
        self.assertTrue(hb.beat_turn([prompt(T0 + 1 * U)], T0, " .\n"))
        self.assertFalse(hb.beat_turn([prompt(T0 + 1 * U)], T0, "ok"))


class ParentTest(unittest.TestCase):
    def test_permission_error_means_alive(self):
        with unittest.mock.patch.object(os, "kill", side_effect=PermissionError), unittest.mock.patch.object(os, "getppid", return_value=100):
            self.assertFalse(hb.parent_gone(1))

    def test_a_missing_process_or_a_reparented_timer_means_gone(self):
        with unittest.mock.patch.object(os, "kill", side_effect=ProcessLookupError), unittest.mock.patch.object(os, "getppid", return_value=100):
            self.assertTrue(hb.parent_gone(12345))
        with unittest.mock.patch.object(os, "kill", return_value=None), unittest.mock.patch.object(os, "getppid", return_value=1):
            self.assertTrue(hb.parent_gone(12345))
        with unittest.mock.patch.object(os, "kill", return_value=None), unittest.mock.patch.object(os, "getppid", return_value=100):
            self.assertFalse(hb.parent_gone(12345))

    def test_claude_pid_walks_up_from_the_given_start(self):
        pid, chain = hb.claude_pid(os.getpid())
        self.assertEqual(pid, os.getpid())  # the test runner is no shell
        self.assertEqual(chain[0][0], os.getpid())
        self.assertIn("python", chain[0][1].lower())


class MarkerDocumentationTest(unittest.TestCase):
    def test_documented_json_command_skips_only_a_fresh_marker(self):
        for relative in ("README.md", "skills/model-routing/scripts/git-check.py"):
            text = (ROOT / relative).read_text()
            example = re.search(r'"command": ("(?:\\.|[^"\\])*")', text)
            self.assertIsNotNone(example, "missing JSON command example")
            command = json.loads(example[1])
            prefix, separator, _ = command.rpartition(" ; ")
            self.assertTrue(separator, "prefix must be separated from the existing command")
            shell = re.search(r'(?:d|m)="\$\(.*?&& exit 0', text)[0]
            self.assertEqual(prefix, shell)
            for linked in (False, True):
                with self.subTest(document=relative, linked_worktree=linked), tempfile.TemporaryDirectory() as tmp:
                    repo = Path(tmp) / "repo"
                    subprocess.run(["git", "init", "-q", str(repo)], check=True)
                    if linked:
                        subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c",
                                        "user.email=test@example.com", "commit", "-q", "--allow-empty", "-m", "init"], check=True)
                        worktree = Path(tmp) / "linked"
                        subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "--detach", str(worktree)], check=True)
                        repo = worktree
                    git_path = subprocess.run(["git", "rev-parse", "--git-path", "heartbeat-beat-s1"],
                                              cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
                    marker = repo / git_path
                    for age, expected in ((None, "saved"), (0, ""), (180, "saved")):
                        if age is not None:
                            marker.write_text("beat")
                            os.utime(marker, (time.time() - age, time.time() - age))
                        done = subprocess.run(["sh", "-c", prefix + " ; printf saved"], cwd=repo,
                                              capture_output=True, text=True, check=True)
                        self.assertEqual((done.stdout, done.stderr), (expected, ""))


class TimerTest(unittest.TestCase):
    """Runs the script as Claude Code's hooks do. A unit is FAST seconds unless a test needs more room."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = os.path.join(self.tmp.name, "chief")
        os.makedirs(os.path.join(self.home, "heartbeat"))
        self.procs = []
        self.addCleanup(self.reap)
        self.count = 0

    def reap(self):
        for proc in self.procs:
            if proc.poll() is None:
                proc.kill()
            proc.communicate()

    def env(self, unit):
        return dict(os.environ, CHIEF_HOME=self.home, MAESTRO_HEARTBEAT_UNIT_SECONDS=str(unit),
                    GIT_CEILING_DIRECTORIES=os.path.dirname(self.tmp.name))

    def transcript(self, entries):
        self.count += 1
        path = os.path.join(self.tmp.name, f"t{self.count}.jsonl")
        Path(path).write_text("\n".join(json.dumps(entry) for entry in entries))
        return path

    def idle_transcript(self, idle, unit):
        start = time.time() - idle * unit
        return self.transcript([prompt(start), warm(start + 0.001)])

    def hook_file(self, hook):
        self.count += 1
        path = os.path.join(self.tmp.name, f"hook{self.count}.json")
        Path(path).write_text(hook if isinstance(hook, str) else json.dumps(hook))
        return path

    def hook(self, transcript, last="done", session="s1", cwd=None):
        """The Stop hook's stdin; its cwd is a folder that is no git repo unless a test says otherwise, so a
        beat never leaves a marker in the repo these tests run from."""
        return {"session_id": session, "transcript_path": transcript, "last_assistant_message": last,
                "cwd": cwd or self.tmp.name}

    def start(self, hook, unit=FAST, args=()):
        with open(self.hook_file(hook)) as stdin:
            proc = subprocess.Popen([sys.executable, "-B", str(SCRIPT), *args], stdin=stdin, stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE, text=True, env=self.env(unit))
        self.procs.append(proc)
        return proc

    def finish(self, proc, timeout=20):
        out, err = proc.communicate(timeout=timeout)
        self.assertEqual(out, "")  # stdout is never used
        return proc.returncode, err

    def run_script(self, hook, unit=FAST, args=()):
        return self.finish(self.start(hook, unit, args))

    def state_file(self, session="s1"):
        return os.path.join(self.home, "heartbeat", f"{session}.json")

    def state(self, session="s1"):
        return json.loads(Path(self.state_file(session)).read_text())

    def put_state(self, **fields):
        Path(self.state_file()).write_text(json.dumps(fields))

    def wait_for(self, check, seconds=10):
        end = time.time() + seconds
        while time.time() < end:
            value = check()
            if value:
                return value
            time.sleep(0.02)
        self.fail("timed out waiting")

    def audit_lines(self):
        path = os.path.join(self.home, "heartbeat", "audit.log")
        return Path(path).read_text().splitlines() if os.path.exists(path) else []

    def wake(self, ts, kind=None, content=None):
        entry = {"type": "user", "uuid": f"u{next(_uuid)}", "timestamp": iso(ts),
                 "message": {"role": "user", "content": content or hb.BEAT_LINE}}
        if kind:
            entry["origin"] = {"kind": kind}
        return entry

    def typed(self, ts, kind):
        return dict(prompt(ts), origin={"kind": kind})

    def test_a_headless_session_is_never_armed_by_the_attended_flag(self):
        """Live: claude -p gives its hooks CLAUDE_CODE_SESSION_ATTENDED=0, a chat gives 1."""
        transcript = self.idle_transcript(49.5, FAST)  # would beat at once if armed
        env = dict(self.env(FAST), CLAUDE_CODE_SESSION_ATTENDED="0")
        with open(self.hook_file(self.hook(transcript))) as stdin:
            done = subprocess.run([sys.executable, "-B", str(SCRIPT)], stdin=stdin, capture_output=True, text=True, env=env, timeout=20)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))
        self.assertFalse(os.path.exists(self.state_file()))
        self.assertEqual(self.audit_lines(), [])

    def test_a_headless_session_is_never_armed_by_the_command_line(self):
        """Without the flag the claude process's own command line says -p or --print."""
        transcript = self.idle_transcript(49.5, FAST)
        for command in ("claude -p Reply only: ok --resume abc", "/x/native-binary/claude --print hi", "node /x/claude-code/cli.js -p hi"):
            env = {"CHIEF_HOME": self.home, "MAESTRO_HEARTBEAT_UNIT_SECONDS": str(FAST)}
            with unittest.mock.patch.dict(os.environ, env), unittest.mock.patch.object(hb, "claude_pid", return_value=(7, [[7, command]])), \
                    contextlib.redirect_stderr(io.StringIO()) as err:
                os.environ.pop("CLAUDE_CODE_SESSION_ATTENDED", None)
                self.assertEqual(hb.arm(self.hook(transcript)), 0, command)
            self.assertEqual(err.getvalue(), "", command)
            self.assertFalse(os.path.exists(self.state_file()), command)

    def test_the_headless_rule(self):
        for environ, command, expected in (
                ({"CLAUDE_CODE_SESSION_ATTENDED": "0"}, "claude --model haiku", True),
                ({"CLAUDE_CODE_SESSION_ATTENDED": "1"}, "claude -p hi", False),  # the flag is the answer when there is one
                ({}, "claude -p hi", True),
                ({}, "claude --print hi", True),
                ({}, "claude --model haiku", False),
                ({}, "claude --output-format stream-json --input-format stream-json", False),  # the VS Code extension
                ({}, "python3 -B -m unittest -p x", False),  # not claude
                ({}, "", False)):
            self.assertEqual(hb.is_headless(environ, [[1, command]]), expected, (environ, command))
        self.assertFalse(hb.is_headless({}, []))

    def test_beats_after_idle_with_exact_line(self):
        unit = FAST
        transcript = self.idle_transcript(49.5, unit)
        code, err = self.run_script(self.hook(transcript))
        self.assertEqual((code, err), (2, hb.BEAT_LINE + "\n"))
        state = self.state()
        self.assertIn("beat_fired_at", state)
        self.assertEqual(state["beats"], 1)
        self.assertEqual(state["transcript"], transcript)

    def test_each_beat_writes_a_log_line(self):
        self.run_script(self.hook(self.idle_transcript(49.5, FAST)))
        lines = self.audit_lines()
        self.assertEqual(len(lines), 1)
        self.assertIn(" s1 beat prev_write=- prev_read=-", lines[0])

    def repo(self, name="repo"):
        path = os.path.join(self.tmp.name, name)
        os.makedirs(path)
        subprocess.run(["git", "init", "-q", path], check=True)
        return path

    def beat_marker(self, repo, session="s1"):
        done = subprocess.run(["git", "-C", repo, "rev-parse", "--git-path", "heartbeat-beat-" + session], capture_output=True, text=True, check=True)
        return os.path.join(repo, done.stdout.strip())

    def test_a_beat_leaves_the_marker_in_the_git_dir_with_the_beat_time(self):
        repo = self.repo()
        sub = os.path.join(repo, "sub")
        os.makedirs(sub)  # the session's cwd may be below the work tree's root
        code, err = self.run_script(self.hook(self.idle_transcript(49.5, FAST), cwd=sub))
        self.assertEqual((code, err), (2, hb.BEAT_LINE + "\n"))
        marker = self.beat_marker(repo)
        self.assertEqual(json.loads(Path(marker).read_text()),
                         {"session_id": "s1", "beat_fired_at": self.state()["beat_fired_at"]})

    def test_a_beat_outside_a_git_repo_leaves_no_marker(self):
        code, err = self.run_script(self.hook(self.idle_transcript(49.5, FAST)))
        self.assertEqual((code, err), (2, hb.BEAT_LINE + "\n"))
        found = [name for _, _, names in os.walk(self.tmp.name) for name in names if "heartbeat-beat" in name]
        self.assertEqual(found, [])

    def test_a_beat_removes_only_foreign_markers_older_than_one_hour(self):
        unit = FAST
        repo = self.repo()
        old = Path(self.beat_marker(repo, "old"))
        recent = Path(self.beat_marker(repo, "recent"))
        unrelated = old.with_name("other-marker")
        now = time.time()
        for marker, age in ((old, 120 * unit), (recent, unit), (unrelated, 120 * unit)):
            marker.write_text("keep unless expired heartbeat marker")
            os.utime(marker, (now - age, now - age))
        self.assertEqual(self.run_script(self.hook(self.idle_transcript(49.5, unit), cwd=repo), unit),
                         (2, hb.BEAT_LINE + "\n"))
        self.assertFalse(old.exists())
        self.assertTrue(recent.exists())
        self.assertTrue(unrelated.exists())
        self.assertTrue(Path(self.beat_marker(repo)).is_file())

    def test_a_marker_sweep_error_still_sends_the_beat(self):
        unit = FAST
        repo = self.repo()
        blocker = Path(self.beat_marker(repo, "blocked"))
        blocker.mkdir()  # unlinking a directory fails, even when running as root
        old = Path(self.beat_marker(repo, "old"))
        old.write_text("expired")
        when = time.time() - 120 * unit
        for marker in (blocker, old):
            os.utime(marker, (when, when))
        self.assertEqual(self.run_script(self.hook(self.idle_transcript(49.5, unit), cwd=repo), unit),
                         (2, hb.BEAT_LINE + "\n"))
        self.assertFalse(old.exists())
        self.assertTrue(blocker.is_dir())
        self.assertTrue(Path(self.beat_marker(repo)).is_file())

    def test_the_marker_is_left_without_a_cwd_in_the_hook_input_too(self):
        repo = self.repo()
        hook = self.hook(self.idle_transcript(49.5, FAST))
        del hook["cwd"]
        with open(self.hook_file(hook)) as stdin:
            done = subprocess.run([sys.executable, "-B", str(SCRIPT)], stdin=stdin, capture_output=True, text=True,
                                  env=self.env(FAST), cwd=repo, timeout=20)
        self.assertEqual((done.returncode, done.stderr), (2, hb.BEAT_LINE + "\n"))
        self.assertTrue(os.path.isfile(self.beat_marker(repo)))

    def test_a_marker_that_cannot_be_written_still_sends_the_beat(self):
        repo = self.repo()
        os.makedirs(self.beat_marker(repo))  # a folder where the marker file belongs
        code, err = self.run_script(self.hook(self.idle_transcript(49.5, FAST), cwd=repo))
        self.assertEqual((code, err), (2, hb.BEAT_LINE + "\n"))
        self.assertEqual(self.state()["beats"], 1)

    def test_the_expired_cache_wake_leaves_the_marker_too(self):
        unit = FAST
        now = time.time()
        fired = now - 50 * unit
        repo = self.repo()
        transcript = self.transcript([prompt(now - 100 * unit), warm(now - 99.9 * unit), self.wake(fired + 0.5 * unit),
                                      req(fired + 1 * unit, "m2", 1000, 90000, 90000)])
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=1)
        self.assertEqual(self.run_script(self.hook(transcript, last="ok", cwd=repo), unit)[0], 2)
        self.assertTrue(os.path.isfile(self.beat_marker(repo)))

    def test_the_marker_goes_when_a_later_turn_is_not_the_beats(self):
        unit = FAST
        now = time.time()
        fired = now - 45 * unit
        repo = self.repo()
        marker = self.beat_marker(repo)
        Path(marker).write_text(json.dumps({"session_id": "s1", "beat_fired_at": fired}))
        transcript = self.beat_turn_transcript(unit, now, fired, [self.typed(fired + 0.8 * unit, "human")])
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=1, off="expired")  # off: this arm does not beat again
        self.assertEqual(self.run_script(self.hook(transcript, last="ok", cwd=repo), unit), (0, ""))
        self.assertFalse(os.path.exists(marker))

    def test_a_real_turn_keeps_another_sessions_marker(self):
        repo = self.repo()
        self.put_state(beat_fired_at=time.time() - 5, off="expired")
        self.assertEqual(self.run_script(self.hook(self.idle_transcript(49.5, FAST),
                                                 session="s2", cwd=repo))[0], 2)
        marker = Path(self.beat_marker(repo, "s2"))
        other_marker = marker.read_text()
        self.assertEqual(self.run_script(self.hook(self.idle_transcript(1, FAST), cwd=repo)), (0, ""))
        self.assertTrue(marker.exists())
        self.assertEqual(marker.read_text(), other_marker)

    def test_the_marker_stays_through_the_beat_turns_own_arm(self):
        unit = FAST
        now = time.time()
        fired = now - 45 * unit
        repo = self.repo()
        marker = self.beat_marker(repo)
        Path(marker).write_text(json.dumps({"session_id": "s1", "beat_fired_at": fired}))
        self.put_state(since=now - 479 * unit, beat_fired_at=fired, beats=1)
        self.run_script(self.hook(self.beat_turn_transcript(unit, now, fired), last="ok", cwd=repo), unit)
        self.assertTrue(os.path.exists(marker))

    def test_a_real_turn_removes_marker_after_the_beat_turn_replaced_state(self):
        unit = FAST
        repo = self.repo()
        self.assertEqual(self.run_script(self.hook(self.idle_transcript(49.5, unit), cwd=repo))[0], 2)
        fired = self.state()["beat_fired_at"]
        now = time.time()
        beat_transcript = self.beat_turn_transcript(unit, now, fired)
        beat_arm = self.start(self.hook(beat_transcript, last=".", cwd=repo), unit)
        self.wait_for(lambda: "beat_fired_at" not in self.state())
        marker = Path(self.beat_marker(repo))
        self.assertTrue(marker.exists())
        beat_arm.terminate()
        self.finish(beat_arm)
        entries = hb.read_entries(beat_transcript)
        entries += [self.typed(time.time(), "human"), warm(time.time() + 0.001, mid="real")]
        real_transcript = self.transcript(entries)
        real_arm = self.start(self.hook(real_transcript, cwd=repo), unit)
        self.wait_for(lambda: self.state().get("transcript") == real_transcript)
        self.assertFalse(marker.exists())
        real_arm.terminate()
        self.finish(real_arm)

    def test_two_beats_then_b_real_turn_keeps_a_protected(self):
        unit = FAST
        repo = self.repo()
        for session in ("s1", "s2"):
            self.assertEqual(self.run_script(self.hook(self.idle_transcript(49.5, unit),
                                                      session=session, cwd=repo))[0], 2)
        marker_a = Path(self.beat_marker(repo, "s1"))
        marker_b = Path(self.beat_marker(repo, "s2"))
        fired = self.state("s2")["beat_fired_at"]
        beat_transcript = self.beat_turn_transcript(unit, time.time(), fired)
        beat_arm = self.start(self.hook(beat_transcript, last=".", session="s2", cwd=repo), unit)
        self.wait_for(lambda: "beat_fired_at" not in self.state("s2"))
        beat_arm.terminate()
        self.finish(beat_arm)
        for session, removed, remaining in (("s2", marker_b, marker_a), ("s1", marker_a, None)):
            transcript = self.transcript([self.typed(time.time(), "human"), warm(time.time() + 0.001)])
            real_arm = self.start(self.hook(transcript, session=session, cwd=repo), unit)
            self.wait_for(lambda: self.state(session).get("transcript") == transcript)
            self.assertFalse(removed.exists())
            if remaining is not None:
                self.assertTrue(remaining.exists())
                example = re.search(r'"command": ("(?:\\.|[^"\\])*")', (ROOT / "README.md").read_text())
                prefix = json.loads(example[1]).rpartition(" ; ")[0]
                done = subprocess.run(["sh", "-c", prefix + " ; exit 7"], cwd=repo)
                self.assertEqual(done.returncode, 0)
            real_arm.terminate()
            self.finish(real_arm)

    def test_marker_reuses_state_path_session_sanitization(self):
        repo = self.repo()
        self.assertEqual(self.run_script(self.hook(self.idle_transcript(49.5, FAST),
                                                 session="a/b:c", cwd=repo))[0], 2)
        self.assertTrue(Path(self.beat_marker(repo, "a_b_c")).is_file())

    def test_a_beat_after_an_audited_beat_logs_the_previous_usage(self):
        unit = FAST
        now = time.time()
        fired = now - 100 * unit
        entries = [prompt(now - 150 * unit), warm(now - 149.9 * unit), self.wake(fired + 0.5 * unit),
                   req(fired + 1 * unit, "m2", 90000, 123, 123), prompt(now - 49.5 * unit), warm(now - 49.4 * unit, mid="m3")]
        self.put_state(beat_fired_at=fired, since=now - 150 * unit, beats=1)
        self.assertEqual(self.run_script(self.hook(self.transcript(entries), last="."))[0], 2)
        self.assertIn(" s1 beat prev_write=123 prev_read=90000", self.audit_lines()[0])

    def test_newest_timer_wins(self):
        unit = 0.3
        transcript = self.idle_transcript(44, unit)  # the beat is due about 1.8 s after this
        first = self.start(self.hook(transcript), unit)
        self.wait_for(lambda: os.path.exists(self.state_file()))
        second = self.start(self.hook(transcript), unit)
        self.assertEqual(self.finish(first), (0, ""))
        self.assertEqual(self.finish(second), (2, hb.BEAT_LINE + "\n"))
        self.assertEqual(self.state()["pid"], second.pid)

    def test_disarm_removes_state_and_timer_exits_without_beat(self):
        unit = 0.2
        timer = self.start(self.hook(self.idle_transcript(40, unit)), unit)  # due in about 2 s
        self.wait_for(lambda: os.path.exists(self.state_file()))
        began = time.time()
        disarm = self.start({"session_id": "s1"}, unit, ["--disarm"])
        self.assertEqual(self.finish(disarm), (0, ""))
        self.assertLess(time.time() - began, 1.5)
        self.assertEqual(list(self.state()), ["ended"])  # a tombstone: the timer's state is gone
        self.assertEqual(self.finish(timer), (0, ""))
        self.assertEqual(self.audit_lines(), [])

    def test_disarm_without_state_or_with_bad_input_is_quiet(self):
        self.assertEqual(self.run_script({"session_id": "never"}, args=["--disarm"]), (0, ""))
        self.assertEqual(self.run_script("x", args=["--disarm"]), (0, ""))
        self.assertEqual(self.run_script({}, args=["--disarm"]), (0, ""))

    def test_disarm_leaves_a_process_that_is_not_the_timer_alone(self):
        bystander = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.procs.append(bystander)
        self.put_state(pid=bystander.pid)
        self.assertEqual(self.run_script({"session_id": "s1"}, args=["--disarm"]), (0, ""))
        self.assertEqual(list(self.state()), ["ended"])
        self.assertIsNone(bystander.poll())

    def lock(self):
        """Hold the session's lock the way a disarm or a firing timer does; close the fd to let go."""
        fd = os.open(os.path.join(self.home, "heartbeat", "s1.lock"), os.O_RDWR | os.O_CREAT, 0o600)
        self.addCleanup(lambda: os.path.exists(f"/dev/fd/{fd}") and os.close(fd))
        fcntl.flock(fd, fcntl.LOCK_EX)
        return fd

    def tombstone(self):
        Path(self.state_file()).write_text(json.dumps({"ended": time.time()}))

    def test_disarm_during_the_settle_wait_stops_a_timer_that_has_no_state_yet(self):
        unit = 90  # the timer settles for 3 s before it writes anything; its beat would be due at once
        timer = self.start(self.hook(self.idle_transcript(51, unit)), unit)
        time.sleep(0.8)
        self.assertEqual(self.run_script({"session_id": "s1"}, unit, ["--disarm"]), (0, ""))
        self.assertEqual(self.finish(timer), (0, ""))
        self.assertEqual(list(self.state()), ["ended"])

    def test_a_disarm_before_the_expired_audit_wake_stops_it(self):
        unit = FAST
        now = time.time()
        fired = now - 50 * unit
        transcript = self.transcript([prompt(now - 100 * unit), warm(now - 99.9 * unit), self.wake(fired + 0.5 * unit),
                                      req(fired + 1 * unit, "m2", 1000, 90000, 90000)])
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=1)
        fd = self.lock()
        timer = self.start(self.hook(transcript, last="ok"), unit)
        time.sleep(0.6)
        self.assertIsNone(timer.poll())  # it has read the old state, found the beat expired, and waits for the lock
        self.tombstone()
        os.close(fd)
        self.assertEqual(self.finish(timer), (0, ""))
        self.assertEqual(self.audit_lines(), [])

    def test_a_stop_after_a_disarm_arms_again(self):
        self.assertEqual(self.run_script({"session_id": "s1"}, args=["--disarm"]), (0, ""))
        self.assertEqual(self.run_script(self.hook(self.idle_transcript(49.5, FAST))), (2, hb.BEAT_LINE + "\n"))

    def test_disarm_waits_for_the_lock(self):
        fd = self.lock()
        disarm = self.start({"session_id": "s1"}, args=["--disarm"])
        time.sleep(0.5)
        self.assertIsNone(disarm.poll())
        self.assertFalse(os.path.exists(self.state_file()))
        os.close(fd)
        self.assertEqual(self.finish(disarm), (0, ""))
        self.assertEqual(list(self.state()), ["ended"])

    def test_a_timer_checks_for_a_disarm_under_the_lock_before_its_first_write(self):
        fd = self.lock()
        timer = self.start(self.hook(self.idle_transcript(49.5, FAST)))
        time.sleep(0.6)
        self.assertIsNone(timer.poll())  # held back at its first write
        self.assertFalse(os.path.exists(self.state_file()))
        self.tombstone()  # what a disarm leaves
        os.close(fd)
        self.assertEqual(self.finish(timer), (0, ""))

    def test_the_beat_is_decided_under_the_lock(self):
        unit = 0.1
        timer = self.start(self.hook(self.idle_transcript(40, unit)), unit)  # due about 1 s after the transcript
        self.wait_for(lambda: os.path.exists(self.state_file()))
        fd = self.lock()
        time.sleep(1.8)
        self.assertIsNone(timer.poll())  # due, and waiting for the lock
        self.tombstone()
        os.close(fd)
        self.assertEqual(self.finish(timer), (0, ""))
        self.assertEqual(self.audit_lines(), [])

    def test_disarm_loads_only_what_it_needs(self):
        hook = self.hook_file({"session_id": "never"})
        code = (f"import sys\nsys.stdin = open({hook!r})\nsys.argv = ['x', '--disarm']\n"
                f"try:\n    exec(compile(open({str(SCRIPT)!r}).read(), 'script', 'exec'), {{'__name__': '__main__'}})\n"
                "except SystemExit:\n    pass\n"
                "print(sorted({'datetime', 'pathlib', 'importlib.util', 'tempfile'} & set(sys.modules)))\n")
        done = subprocess.run([sys.executable, "-B", "-I", "-S", "-c", code], capture_output=True, text=True,
                              env=self.env(FAST), timeout=20)
        self.assertEqual(done.stdout.strip(), "[]", done.stderr)

    def test_exits_when_parent_is_gone(self):
        probe = os.path.join(self.tmp.name, "probe")
        code = f"import os,time; time.sleep(0.5); open({probe!r}, 'w').write(str(os.getppid()))"
        orphan = ["sh", "-c", '( exec "$@" ) & exit 0', "sh"]
        subprocess.run(orphan + [sys.executable, "-c", code], check=True)
        self.wait_for(lambda: os.path.exists(probe) and Path(probe).read_text())
        if Path(probe).read_text() != "1":
            self.skipTest("an orphan is not reparented to pid 1 here (a subreaper owns it)")
        unit = 0.3
        errors = os.path.join(self.tmp.name, "orphan.err")
        hook = self.hook_file(self.hook(self.idle_transcript(5, unit)))  # a beat would come 13 s from now
        env = dict(self.env(unit), HOOK=hook, ERRORS=errors)
        subprocess.run(["sh", "-c", '( exec "$@" < "$HOOK" 2> "$ERRORS" ) & exit 0', "sh", sys.executable, "-B", str(SCRIPT)],
                       check=True, env=env)
        pid = self.wait_for(lambda: os.path.exists(self.state_file()) and self.state().get("pid"))

        def gone():
            try:
                os.kill(pid, 0)  # signal 0 only looks; the timer is the process started just above
            except ProcessLookupError:
                return True
            return False

        self.wait_for(gone, 6)
        self.assertNotIn("beat_fired_at", self.state())
        self.assertEqual(Path(errors).read_text(), "")

    def test_parent_chain_skips_a_shell_wrapper(self):
        unit = FAST
        hook = self.hook_file(self.hook(self.idle_transcript(49.5, unit)))
        wrapper = subprocess.Popen(["sh", "-c", f'"$0" -B "$1" < {hook}; true', sys.executable, str(SCRIPT)],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=self.env(unit))
        self.procs.append(wrapper)
        wrapper.communicate(timeout=20)
        state = self.state()
        self.assertEqual(state["claude_pid"], os.getpid())
        self.assertIn("sh", state["chain"][0][1])
        self.assertEqual(state["chain"][-1][0], os.getpid())

    def beat_turn_transcript(self, unit, now, fired, extra=()):
        """A request long ago, the beat's wake line, what else came in, then the reply to the beat."""
        entries = [prompt(now - 100 * unit), warm(now - 99.9 * unit), self.wake(fired + 0.5 * unit, content=[{"type": "text", "text": hb.BEAT_LINE}])]
        entries += list(extra)
        entries.append(warm(fired + 1.0 * unit, mid="m2"))
        return self.transcript(entries)

    def test_beat_turn_keeps_since_and_deadline_stops(self):
        unit = FAST
        now = time.time()
        fired = now - 45 * unit
        transcript = self.beat_turn_transcript(unit, now, fired)
        self.put_state(since=now - 479 * unit, beat_fired_at=fired, beats=1)
        code, err = self.run_script(self.hook(transcript, last="ok"), unit)  # 480 units is one unit away
        self.assertEqual((code, err), (0, ""))
        state = self.state()
        self.assertAlmostEqual(state["since"], now - 479 * unit, places=3)
        self.assertEqual(state["beats"], 1)
        self.assertNotIn("beat_fired_at", state)
        self.assertEqual(len(self.audit_lines()), 1)
        self.assertIn(" s1 deadline ", self.audit_lines()[0])

    def test_typed_message_after_beat_resets_since(self):
        unit = FAST
        now = time.time()
        fired = now - 45 * unit
        typed = self.typed(fired + 0.8 * unit, "human")
        transcript = self.beat_turn_transcript(unit, now, fired, [typed])
        self.put_state(since=now - 479 * unit, beat_fired_at=fired, beats=4)
        self.run_script(self.hook(transcript, last="ok"), unit)
        state = self.state()
        self.assertAlmostEqual(state["since"], hb.parse_time(typed["timestamp"]), places=3)
        self.assertEqual(state["beats"], 1)  # reset to 0, then this timer's own beat

    def test_task_notification_after_beat_resets_since(self):
        unit = FAST
        now = time.time()
        fired = now - 45 * unit
        done = self.typed(fired + 0.8 * unit, "task-notification")
        transcript = self.beat_turn_transcript(unit, now, fired, [done])
        self.put_state(since=now - 479 * unit, beat_fired_at=fired, beats=3)
        self.run_script(self.hook(transcript, last="ok"), unit)
        state = self.state()
        self.assertAlmostEqual(state["since"], hb.parse_time(done["timestamp"]), places=3)
        self.assertEqual(state["beats"], 1)  # reset to 0, then this timer's own beat

    def real_chain_transcript(self, unit, now, fired):
        entries = [prompt(now - 100 * unit), warm(now - 99.9 * unit), *real_wake(fired + 0.5 * unit), warm(fired + 1.0 * unit, mid="m2")]
        return self.transcript(entries)

    def test_beats_count_up_through_the_real_wake_entries(self):
        unit = FAST
        now = time.time()
        fired = now - 45 * unit
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=3)
        self.assertEqual(self.run_script(self.hook(self.real_chain_transcript(unit, now, fired), last="."), unit)[0], 2)
        state = self.state()
        self.assertEqual(state["beats"], 4)
        self.assertAlmostEqual(state["since"], now - 100 * unit, places=3)

    def test_the_cap_stops_a_chain_of_real_wakes(self):
        unit = FAST
        now = time.time()
        fired = now - 45 * unit
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=11)  # ceil(8 * 60 / 50) + 1
        self.assertEqual(self.run_script(self.hook(self.real_chain_transcript(unit, now, fired), last="."), unit), (0, ""))
        self.assertIn(" s1 cap ", self.audit_lines()[0])

    def test_the_deadline_stops_a_chain_of_real_wakes(self):
        unit = FAST
        now = time.time()
        fired = now - 45 * unit
        self.put_state(since=now - 479 * unit, beat_fired_at=fired, beats=2)
        self.assertEqual(self.run_script(self.hook(self.real_chain_transcript(unit, now, fired), last="."), unit), (0, ""))
        self.assertIn(" s1 deadline ", self.audit_lines()[0])
        self.assertEqual(self.state()["beats"], 2)

    def test_the_headless_wake_chain_counts_too(self):
        unit = FAST
        now = time.time()
        fired = now - 45 * unit
        transcript = self.transcript([prompt(now - 100 * unit), warm(now - 99.9 * unit), headless_wake(fired + 0.5 * unit),
                                      warm(fired + 1.0 * unit, mid="m2")])
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=3)
        self.assertEqual(self.run_script(self.hook(transcript, last="."), unit)[0], 2)
        self.assertEqual(self.state()["beats"], 4)

    def test_no_earlier_beat_means_a_fresh_since_and_zero_beats(self):
        unit = FAST
        start = time.time() - 49.5 * unit
        transcript = self.transcript([prompt(start), warm(start + 0.001)])
        self.put_state(since=time.time() - 400 * unit, beats=7)
        self.assertEqual(self.run_script(self.hook(transcript), unit)[0], 2)
        state = self.state()
        self.assertEqual(state["beats"], 1)
        self.assertAlmostEqual(state["since"], start, places=3)

    def test_beat_counter_caps_without_wake_evidence(self):
        unit = FAST
        now = time.time()
        fired = now - 49.6 * unit
        transcript = self.transcript([prompt(now - 100 * unit), warm(now - 99.9 * unit), prompt(fired + 0.01),
                                      warm(now - 49.5 * unit, mid="m2")])
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=11)  # ceil(8 * 60 / 50) + 1
        self.assertEqual(self.run_script(self.hook(transcript, last="ok"), unit), (0, ""))
        self.assertEqual(len(self.audit_lines()), 1)
        self.assertIn(" s1 cap ", self.audit_lines()[0])

    def test_expired_beat_turns_session_off_once(self):
        unit = FAST
        now = time.time()
        fired = now - 50 * unit
        transcript = self.transcript([prompt(now - 100 * unit), warm(now - 99.9 * unit), self.wake(fired + 0.5 * unit),
                                      req(fired + 1 * unit, "m2", 1000, 90000, 90000)])
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=1)
        code, err = self.run_script(self.hook(transcript, last="ok"), unit)
        self.assertEqual(code, 2)
        self.assertTrue(err.startswith("maestro heartbeat: off for this session"), err)
        self.assertIn("wrote 90k, read 1k", err)
        self.assertEqual(self.state()["off"], "expired")
        lines = [line for line in self.audit_lines() if "expired" in line]
        self.assertEqual(len(lines), 1)
        self.assertIn(" s1 expired write=90000 read=1000", lines[0])
        self.assertEqual(self.run_script(self.hook(transcript, last="ok"), unit), (0, ""))
        self.assertEqual(len(self.log_lines("expired")), 1)  # the later turn is logged as off; the expiry is logged once

    def log_lines(self, word):
        return [line for line in self.audit_lines() if f" s1 {word}" in line]

    def test_the_stand_down_is_logged_with_the_parent_chain(self):
        unit = FAST
        transcript = self.idle_transcript(56, unit)
        self.assertEqual(self.run_script(self.hook(transcript), unit), (0, ""))
        lines = self.log_lines("stand_down")
        self.assertEqual(len(lines), 1, self.audit_lines())
        self.assertIn(f" claude_pid={os.getpid()} chain=[[{os.getpid()},", lines[0])
        self.assertEqual(len(self.audit_lines()), 1)

    def test_the_deadline_is_logged(self):
        unit = FAST
        start = time.time() - 49 * unit
        transcript = self.transcript([prompt(start), warm(start + 0.001)])
        self.put_state(since=time.time() - 479.5 * unit, beat_fired_at=start - 1, beats=1)
        self.assertEqual(self.run_script(self.hook(transcript, last="."), unit), (0, ""))
        self.assertEqual(len(self.log_lines("deadline")), 1, self.audit_lines())

    def test_the_beat_cap_is_logged(self):
        unit = FAST
        now = time.time()
        fired = now - 49.6 * unit
        transcript = self.transcript([prompt(now - 100 * unit), warm(now - 99.9 * unit), prompt(fired + 0.01),
                                      warm(now - 49.5 * unit, mid="m2")])
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=11)
        self.assertEqual(self.run_script(self.hook(transcript, last="ok"), unit), (0, ""))
        self.assertEqual(len(self.log_lines("cap")), 1, self.audit_lines())

    def test_a_session_that_is_off_logs_it(self):
        self.put_state(off="expired")
        self.assertEqual(self.run_script(self.hook(self.idle_transcript(10, FAST))), (0, ""))
        self.assertEqual(len(self.log_lines("off")), 1, self.audit_lines())

    def test_a_vanished_parent_is_logged(self):
        unit = FAST
        stderr = io.StringIO()
        env = {"CHIEF_HOME": self.home, "MAESTRO_HEARTBEAT_UNIT_SECONDS": str(unit)}
        with unittest.mock.patch.dict(os.environ, env), unittest.mock.patch.object(hb, "parent_gone", return_value=True), \
                contextlib.redirect_stderr(stderr):
            self.assertEqual(hb.arm(self.hook(self.idle_transcript(5, unit))), 0)
        self.assertEqual(len(self.log_lines("parent_gone")), 1, self.audit_lines())
        self.assertEqual(stderr.getvalue(), "")

    def ask(self, transcript, unit=FAST, **fields):
        hook = dict(self.hook(transcript), hook_event_name="PermissionRequest", tool_name="AskUserQuestion", tool_input={"questions": []})
        return self.start(dict(hook, **fields), unit, ("--question",))

    def test_an_unanswered_question_is_closed_without_an_answer(self):
        proc = self.ask(self.idle_transcript(44, FAST))
        out, err = proc.communicate(timeout=20)
        self.assertEqual((proc.returncode, err), (0, ""))
        reply = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(reply["hookEventName"], "PermissionRequest")
        self.assertEqual(reply["decision"], {"behavior": "deny", "message": hb.QUESTION_LINE})
        self.assertIn("not an approval", hb.QUESTION_LINE)
        self.assertEqual(len(self.log_lines("question_closed")), 1)
        self.assertFalse(os.path.exists(self.state_file()))  # the timer's state is not the question's to write

    def test_a_question_waits_for_its_minutes(self):
        proc = self.ask(self.idle_transcript(0, 1), unit=1)
        time.sleep(1.5)
        self.assertIsNone(proc.poll())

    def test_a_question_that_is_left_open_prints_nothing(self):
        transcript = self.idle_transcript(44, FAST)
        cold = self.idle_transcript(56, FAST)
        for name, proc in (("cold", self.ask(cold)), ("another tool", self.ask(transcript, tool_name="Bash")),
                           ("a subagent", self.ask(transcript, agent_id="a1")), ("no transcript", self.ask(None))):
            self.assertEqual(self.finish(proc), (0, ""), name)

    def test_a_headless_question_is_left_alone(self):
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ATTENDED": "0"}):
            self.assertEqual(self.finish(self.ask(self.idle_transcript(44, FAST))), (0, ""))

    def test_an_error_in_the_question_timer_leaves_the_question_open(self):
        with unittest.mock.patch.object(hb, "_question", side_effect=RuntimeError("boom")), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(hb.question({}), 0)
        self.assertEqual((out.getvalue(), err.getvalue()), ("", ""))

    def test_an_unarmed_session_logs_nothing(self):
        small = self.transcript([prompt(time.time() - 0.2), warm(time.time() - 0.1, read=100)])
        self.assertEqual(self.run_script(self.hook(small)), (0, ""))
        self.assertEqual(self.audit_lines(), [])

    def test_an_error_in_the_timer_is_silent_and_exits_zero(self):
        blocker = os.path.join(self.tmp.name, "blocker")
        Path(blocker).write_text("a file where the chief home should be")
        env = dict(self.env(FAST), CHIEF_HOME=os.path.join(blocker, "home"))
        with open(self.hook_file(self.hook(self.idle_transcript(49.5, FAST)))) as stdin:
            done = subprocess.run([sys.executable, "-B", str(SCRIPT)], stdin=stdin, capture_output=True, text=True,
                                  env=env, timeout=20)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))

    def test_an_error_while_loading_the_numbers_is_silent(self):
        stderr = io.StringIO()
        env = {"CHIEF_HOME": self.home, "MAESTRO_HEARTBEAT_UNIT_SECONDS": str(FAST)}
        with unittest.mock.patch.dict(os.environ, env), unittest.mock.patch.object(hb, "load_numbers", side_effect=ImportError("x")), \
                contextlib.redirect_stderr(stderr):
            self.assertEqual(hb.arm(self.hook(self.idle_transcript(49.5, FAST))), 0)
        self.assertEqual(stderr.getvalue(), "")

    def test_a_log_that_cannot_be_written_still_sends_the_beat(self):
        os.makedirs(os.path.join(self.home, "heartbeat", "audit.log"))  # a folder where the log file belongs
        code, err = self.run_script(self.hook(self.idle_transcript(49.5, FAST)))
        self.assertEqual((code, err), (2, hb.BEAT_LINE + "\n"))
        self.assertEqual(self.state()["beats"], 1)
        self.assertIn("beat_fired_at", self.state())

    def test_a_person_before_the_wake_line_stops_the_audit_judging_their_message(self):
        unit = FAST
        now = time.time()
        fired = now - 50 * unit
        entries = [prompt(now - 100 * unit), warm(now - 99.9 * unit), self.typed(fired + 0.4 * unit, "human"),
                   self.wake(now - 49.55 * unit), req(now - 49.5 * unit, "m2", 1000, 90000, 90000)]  # a big paste, written cold
        self.put_state(since=now - 100 * unit, beat_fired_at=fired, beats=1)
        code, err = self.run_script(self.hook(self.transcript(entries), last="ok"), unit)
        self.assertEqual((code, err), (2, hb.BEAT_LINE + "\n"))  # a new beat, not the off line
        self.assertIsNone(self.state().get("off"))
        self.assertEqual(self.log_lines("expired"), [])

    def test_a_task_before_the_wake_line_also_stops_the_audit(self):
        entries = [prompt(T0), warm(T0 + 0.1 * U), self.typed(T0 + 1 * U, "task-notification"), self.wake(T0 + 2 * U),
                   req(T0 + 3 * U, "m2", 1000, 90000, 90000)]
        self.assertTrue(hb._person_before_beat(entries, T0 + 0.5 * U))
        entries = [prompt(T0), warm(T0 + 0.1 * U), self.wake(T0 + 1 * U), self.typed(T0 + 2 * U, "human"),
                   req(T0 + 3 * U, "m2", 1000, 90000, 90000)]
        self.assertFalse(hb._person_before_beat(entries, T0 + 0.5 * U))
        self.assertFalse(hb._person_before_beat([prompt(T0), warm(T0 + 0.1 * U), req(T0 + 3 * U, "m2", 1, 1, 1)], T0 + 0.5 * U))

    def test_bad_stdin_exits_zero(self):
        self.assertEqual(self.run_script("x"), (0, ""))
        self.assertEqual(os.listdir(os.path.join(self.home, "heartbeat")), [])

    def test_missing_session_or_transcript_exits_zero(self):
        self.assertEqual(self.run_script({"transcript_path": "/x"}), (0, ""))
        self.assertEqual(self.run_script({"session_id": "s1"}), (0, ""))
        self.assertEqual(os.listdir(os.path.join(self.home, "heartbeat")), [])

    def test_state_files_older_than_two_days_are_removed(self):
        folder = os.path.join(self.home, "heartbeat")
        for name in ("old.json", "fresh.json", "audit.log"):
            Path(folder, name).write_text("{}")
        long_ago = time.time() - 49 * 3600
        for name in ("old.json", "audit.log"):
            os.utime(os.path.join(folder, name), (long_ago, long_ago))
        small = self.transcript([prompt(time.time() - 60), warm(time.time() - 59, read=100)])  # too small to arm
        self.assertEqual(self.run_script(self.hook(small)), (0, ""))
        self.assertEqual(sorted(os.listdir(folder)), ["audit.log", "fresh.json", "s1.json", "s1.lock"])

    def test_the_numbers_are_loaded_once_per_timer(self):
        unit = 0.02
        loads = []
        real = hb.load_numbers
        hook = self.hook(self.idle_transcript(40, unit))  # about 10 units, so ~20 poll ticks, before the beat
        env = {"CHIEF_HOME": self.home, "MAESTRO_HEARTBEAT_UNIT_SECONDS": str(unit)}
        stderr = io.StringIO()
        with unittest.mock.patch.dict(os.environ, env), unittest.mock.patch.object(hb, "load_numbers", lambda: loads.append(1) or real()), \
                unittest.mock.patch.object(hb, "parent_gone", return_value=False), contextlib.redirect_stderr(stderr):
            self.assertEqual(hb.arm(hook), 2)
        self.assertEqual(len(loads), 1)
        self.assertEqual(stderr.getvalue(), hb.BEAT_LINE + "\n")


if __name__ == "__main__":
    unittest.main()
