import importlib.util
import io
import json
import subprocess
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def load_script(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tier = load_script("pick-tier")
hook = load_script("usage-before-spawn")


class PickTierTest(unittest.TestCase):
    def test_a_clean_implementer_is_tier_1_on_the_worker(self):
        result = tier.pick("implement", "opus", flags=0)
        self.assertEqual((result["tier"], result["claude"], result["agent"]), (1, "haiku", "maestro:worker"))

    def test_local_flags_make_tier_2_and_three_say_tighten_first(self):
        self.assertEqual(tier.pick("implement", "opus", flags=1)["tier"], 2)
        result = tier.pick("implement", "opus", flags=3)
        self.assertEqual(result["tier"], 2)
        self.assertIn("plan writer", " ".join(result["notes"]))

    def test_top_is_capped_at_3_even_on_fable(self):
        self.assertEqual(tier.pick("branch-review", "claude-fable-5-2")["tier"], 3)
        self.assertEqual(tier.pick("implement", "fable", spec_cannot_tighten=True)["claude"], "opus")

    def test_top_follows_a_sonnet_ceiling(self):
        result = tier.pick("branch-review", "sonnet")
        self.assertEqual((result["tier"], result["agent"], result["effort"]), (2, "maestro:reviewer", "high"))

    def test_a_role_above_the_ceiling_needs_a_higher_tier(self):
        self.assertTrue(tier.pick("web-research", "haiku").get("needs_higher_tier"))
        self.assertNotIn("needs_higher_tier", tier.pick("web-research", "sonnet"))

    def test_reviews_never_go_below_the_author_or_tier_2(self):
        self.assertEqual(tier.pick("task-review", "opus", author_tier=1)["tier"], 2)
        self.assertEqual(tier.pick("task-review", "opus", author_tier=3)["tier"], 3)
        self.assertEqual(tier.pick("fix-check", "opus")["tier"], 2)

    def test_substantial_plan_review_and_design_flaws_go_to_top(self):
        self.assertEqual(tier.pick("plan-review", "opus")["tier"], 2)
        self.assertEqual(tier.pick("plan-review", "opus", substantial=True)["tier"], 3)
        self.assertEqual(tier.pick("failing-check", "opus", design_flaw=True)["tier"], 3)

    def test_agents_by_role(self):
        self.assertEqual(tier.pick("broad-research", "opus")["agent"], "maestro:scout")
        self.assertEqual(tier.pick("plan-design", "opus")["agent"], "maestro:worker")
        self.assertEqual(tier.pick("triage", "opus")["agent"], "maestro:reviewer")
        for role in tier.ROLES:
            self.assertNotEqual(tier.pick(role, "opus")["agent"], "general-purpose")

    def test_chatgpt_models_match_the_tier(self):
        self.assertEqual(tier.pick("bug-fix", "astra")["chatgpt"], "gpt-6.1-sol")
        self.assertEqual(tier.pick("broad-research", "astra")["chatgpt"], "gpt-6-astra")

    def test_unknown_role_or_ceiling_is_an_error(self):
        with self.assertRaises(ValueError):
            tier.pick("implement", "gpt-2")
        out = subprocess.run([sys.executable, str(SCRIPTS / "pick-tier.py"), "--role", "git", "--ceiling", "nope"],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 2)
        self.assertIn("unknown ceiling", json.loads(out.stdout)["error"])

    def test_the_cli_prints_one_json_line(self):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            self.assertEqual(tier.main(["--role", "mechanical-fix", "--ceiling", "opus"]), 0)
        self.assertEqual(json.loads(buffer.getvalue())["claude"], "haiku")

    def test_roles_name_their_skill_files_as_absolute_paths(self):
        expected = {
            "plan-design": "parallel-plans/SKILL.md",
            "plan-settled": "parallel-plans/SKILL.md",
            "implement": "test-driven-development/SKILL.md",
            "bug-fix": "systematic-debugging/SKILL.md",
            "failing-check": "systematic-debugging/SKILL.md",
        }
        for role, name in expected.items():
            skills = tier.pick(role, "opus")["skills"]
            self.assertEqual(len(skills), 1, role)
            self.assertTrue(Path(skills[0]).is_absolute())
            self.assertTrue(skills[0].endswith(name), role)
            self.assertTrue(Path(skills[0]).is_file(), f"{skills[0]} is not shipped")

    def test_roles_without_a_skill_get_none(self):
        for role in ("narrow-research", "branch-review", "task-review", "git", "mechanical-fix", "triage"):
            self.assertEqual(tier.pick(role, "opus")["skills"], [], role)

    def test_waived_tests_drop_the_test_first_skill(self):
        self.assertEqual(tier.pick("implement", "opus", tests_waived=True)["skills"], [])
        self.assertEqual(len(tier.pick("bug-fix", "opus", tests_waived=True)["skills"]), 1)


class LeanAgentHookTest(unittest.TestCase):
    def test_general_purpose_and_untyped_spawns_are_heavy(self):
        self.assertTrue(hook.heavy_agent_spawn({"tool_name": "Agent", "tool_input": {"subagent_type": "general-purpose"}}))
        self.assertTrue(hook.heavy_agent_spawn({"tool_name": "Agent", "tool_input": {"prompt": "x"}}))

    def test_lean_and_other_typed_spawns_pass(self):
        for agent in ("maestro:worker", "maestro:reviewer", "maestro:scout", "Explore", "fork"):
            self.assertFalse(hook.heavy_agent_spawn({"tool_name": "Agent", "tool_input": {"subagent_type": agent}}))
        self.assertFalse(hook.heavy_agent_spawn({"tool_name": "Bash", "tool_input": {"command": "ls"}}))

    def test_the_denial_names_the_lean_agents(self):
        output = hook.deny_output(hook.heavy_agent_reason())["hookSpecificOutput"]
        self.assertEqual(output["permissionDecision"], "deny")
        for agent in ("maestro:worker", "maestro:reviewer", "maestro:scout"):
            self.assertIn(agent, output["permissionDecisionReason"])

    def test_without_the_flag_nothing_is_denied(self):
        payload = json.dumps({"tool_name": "Agent", "tool_input": {"subagent_type": "general-purpose"}, "cwd": "/nonexistent"})
        out = subprocess.run([sys.executable, str(SCRIPTS / "usage-before-spawn.py"), "--during-chief-run"],
                             input=payload, capture_output=True, text=True)
        self.assertNotIn("deny", out.stdout)

    def test_during_a_chief_run_a_general_purpose_spawn_is_denied(self):
        import tempfile
        with tempfile.TemporaryDirectory() as repo:
            subprocess.run(["git", "init", "-q", repo], check=True)
            marker = subprocess.run(["git", "-C", repo, "rev-parse", "--git-path", "chief-run"],
                                    capture_output=True, text=True, check=True).stdout.strip()
            Path(repo, marker).write_text("run")
            payload = json.dumps({"tool_name": "Agent", "tool_input": {"subagent_type": "general-purpose"}, "cwd": repo})
            out = subprocess.run([sys.executable, str(SCRIPTS / "usage-before-spawn.py"), "--during-chief-run",
                                  "--require-lean-agents"], input=payload, capture_output=True, text=True)
        self.assertEqual(json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")


class ModelRequiredHookTest(unittest.TestCase):
    def spawn(self, **tool_input):
        return {"tool_name": "Agent", "tool_input": tool_input}

    def test_a_spawn_without_a_model_is_modelless(self):
        self.assertTrue(hook.modelless_agent_spawn(self.spawn(subagent_type="maestro:worker")))
        self.assertTrue(hook.modelless_agent_spawn(self.spawn(subagent_type="maestro:reviewer", model=" ")))

    def test_a_named_model_a_fork_and_other_tools_pass(self):
        self.assertFalse(hook.modelless_agent_spawn(self.spawn(subagent_type="maestro:worker", model="sonnet")))
        self.assertFalse(hook.modelless_agent_spawn(self.spawn(subagent_type="fork")))
        self.assertFalse(hook.modelless_agent_spawn({"tool_name": "Bash", "tool_input": {"command": "ls"}}))

    def test_during_a_chief_run_a_modelless_spawn_is_denied(self):
        import tempfile
        with tempfile.TemporaryDirectory() as repo:
            subprocess.run(["git", "init", "-q", repo], check=True)
            marker = subprocess.run(["git", "-C", repo, "rev-parse", "--git-path", "chief-run"],
                                    capture_output=True, text=True, check=True).stdout.strip()
            Path(repo, marker).write_text("run")
            payload = json.dumps({"tool_name": "Agent", "tool_input": {"subagent_type": "maestro:worker"}, "cwd": repo})
            out = subprocess.run([sys.executable, str(SCRIPTS / "usage-before-spawn.py"), "--during-chief-run",
                                  "--require-lean-agents", "--require-model"], input=payload, capture_output=True, text=True)
        output = json.loads(out.stdout)["hookSpecificOutput"]
        self.assertEqual(output["permissionDecision"], "deny")
        self.assertIn("pick-tier.py", output["permissionDecisionReason"])


class AttemptCapTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.folder = tempfile.TemporaryDirectory()
        self.run_dir = Path(self.folder.name, "run")
        self.run_dir.mkdir()
        (self.run_dir / "run.json").write_text("{}")

    def tearDown(self):
        self.folder.cleanup()

    def agent(self, task="3", role="implement"):
        return {"tool_name": "Agent", "tool_input": {"prompt": f"Run: {self.run_dir}   Task: {task}   Role: {role}\nDo it."}}

    def test_the_fourth_implement_spawn_of_a_task_is_denied(self):
        reasons = [hook.count_attempt(self.agent(), 3) for _ in range(4)]
        self.assertEqual(reasons[:3], [None, None, None])
        self.assertIn("Task 3 has had 3 implement spawns", reasons[3])
        self.assertIn("--reset 3", reasons[3])
        self.assertEqual(json.loads((self.run_dir / "attempts.json").read_text()), {"3|implement": 3})

    def test_codex_jobs_count_and_reviews_and_untagged_spawns_do_not(self):
        codex = {"tool_name": "Bash", "tool_input": {"command": f"python3 run-codex-job.py --model gpt-6-luna <<'B'\nRun: {self.run_dir}   Task: 2   Role: fix\nB"}}
        hook.count_attempt(codex, 3)
        for spawn in (self.agent(role="review"), self.agent(task="-"), {"tool_name": "Agent", "tool_input": {"prompt": "no tag"}}):
            self.assertIsNone(hook.count_attempt(spawn, 1))
        self.assertEqual(json.loads((self.run_dir / "attempts.json").read_text()), {"2|fix": 1})

    def test_a_tag_naming_no_run_is_ignored(self):
        spawn = {"tool_name": "Agent", "tool_input": {"prompt": "Run: /nonexistent/run   Task: 1   Role: implement"}}
        self.assertIsNone(hook.count_attempt(spawn, 0))


if __name__ == "__main__":
    unittest.main()
