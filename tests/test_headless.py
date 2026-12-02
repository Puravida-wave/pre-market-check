"""Before the agent starts with nobody at the keyboard: the guard hook must answer, and the run is marked."""
from __future__ import annotations

import json
import os
import unittest
from unittest import mock

import support
from premarket import agent_run, headless, lab, ready


class TheGuardIsAskedTheWayClaudeCodeStartsIt(support.TempCase):
    def setUp(self):
        super().setUp()
        self.root = support.copy_guard(self.tmp / "repo")

    def test_a_working_hook_gives_no_problem(self):
        self.assertIsNone(headless.guard_problem(self.root))

    def test_a_switched_off_agent_stage_is_a_reason_not_to_start_for_every_runner_the_app_included(self):
        (self.root / "config").mkdir(exist_ok=True)
        (self.root / "config" / "flags.json").write_text(json.dumps({"agent_enabled": False}), encoding="utf-8")
        problem = headless.guard_problem(self.root)
        self.assertTrue(problem.startswith("The agent was not started: The agent stage is switched off in config/flags.json"), problem)
        self.assertIsNone(headless.guard_trouble(self.root))       # the guard itself is fine: `ready` does not call it broken
        (self.root / "config" / "flags.json").write_text(json.dumps({"agent_enabled": True}), encoding="utf-8")
        self.assertIsNone(headless.guard_problem(self.root))

    def test_no_python3_is_a_hook_that_cannot_start_so_the_agent_does_not(self):
        problem = headless.guard_problem(self.root, which=lambda name: None)
        self.assertTrue(problem.startswith("The agent was not started: `python3` does not answer in this terminal"), problem)
        self.assertIn("Tell whoever runs the session.", problem)

    def test_it_asks_for_python3_and_nothing_else(self):
        asked = []
        headless.guard_problem(self.root, which=lambda name: asked.append(name))
        self.assertEqual(asked, ["python3"])

    def test_a_python3_that_does_not_start_is_not_a_guard(self):
        problem = headless.guard_problem(self.root, which=lambda name: str(self.tmp / "no-such-python"))
        self.assertTrue(problem.startswith("The agent was not started: The guard hook could not be started (FileNotFoundError)."), problem)

    def test_a_hook_that_exits_with_anything_but_2_for_a_call_it_must_refuse_is_not_a_guard(self):
        for code in (0, 1, 127):
            (self.root / ".claude/hooks/guard.py").write_text("import sys\nsys.exit(%d)\n" % code, encoding="utf-8")
            problem = headless.guard_problem(self.root)
            self.assertIn("did not refuse a test call to the web (exit %d)" % code, problem)

    def test_a_missing_hook_or_a_settings_file_that_does_not_run_it_is_not_a_guard(self):
        (self.root / ".claude/settings.json").write_text("{}", encoding="utf-8")
        self.assertIn("does not run the guard hook before: Bash, Write, Edit", headless.guard_problem(self.root))
        (self.root / ".claude/hooks/guard.py").unlink()
        self.assertIn(".claude/hooks/guard.py is missing", headless.guard_problem(self.root))

    def test_a_settings_file_that_does_not_run_the_stop_check_is_not_a_wall(self):
        settings = json.loads((self.root / ".claude/settings.json").read_text(encoding="utf-8"))
        del settings["hooks"]["Stop"]
        (self.root / ".claude/settings.json").write_text(json.dumps(settings), encoding="utf-8")
        self.assertIn("does not run .claude/hooks/stop.py when the agent is about to finish", headless.guard_problem(self.root))

    def test_a_stop_check_that_is_not_there_is_not_a_wall(self):
        (self.root / ".claude/hooks/stop.py").unlink()
        self.assertIn("or that file is missing", headless.guard_problem(self.root))

    def test_it_is_the_check_the_ready_command_makes(self):
        # one piece of logic: `ready` and the runners ask the same question
        (self.root / ".claude/hooks/guard.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        level, sentence, _ = ready.check_hook(lab.Lab(self.root))
        self.assertEqual(level, ready.FIX)
        self.assertEqual(headless.guard_problem(self.root), headless.NOT_STARTED + sentence)


class TheEnvironment(unittest.TestCase):
    def test_it_adds_the_stage_and_changes_nothing_else(self):
        with mock.patch.dict(os.environ, {"HOME_FOR_TEST": "x"}):
            environment = headless.environment()
            self.assertEqual(environment["PREMARKET_HEADLESS"], "1")
            self.assertEqual(environment["HOME_FOR_TEST"], "x")
        self.assertEqual(headless.environment({"A": "b"}), dict(agent_run.STAGE_ENVIRONMENT, A="b"))
        self.assertNotIn("PREMARKET_HEADLESS", os.environ)

    def test_the_activity_log_is_on_for_every_run_whatever_the_persons_shell_says(self):
        # The Stop check learns what a run wrote from that log: a shell that had switched the log off would leave it blind.
        import importlib.util
        spec = importlib.util.spec_from_file_location("guard_for_headless", str(support.REPO_ROOT / ".claude" / "hooks" / "guard.py"))
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        for text in ("off", "0", "false", "no", "OFF"):
            value = headless.environment({"PREMARKET_ACTIVITY": text})["PREMARKET_ACTIVITY"]
            self.assertNotIn(value.strip().lower(), guard.ACTIVITY_OFF, text)

    def test_a_persons_own_shell_cannot_loosen_the_stage(self):
        loosened = {"CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "9", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "0", "CLAUDE_CODE_DISABLE_WORKFLOWS": "0"}
        self.assertEqual({name: headless.environment(loosened)[name] for name in loosened},
                         {name: agent_run.STAGE_ENVIRONMENT[name] for name in loosened})


if __name__ == "__main__":
    unittest.main()
