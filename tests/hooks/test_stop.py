"""The stop check as a whole: the entry (.claude/hooks/stop.py), the code it calls (.claude/hooks/hooklib/stop_*.py) and the way it is wired. What it
decides for a day's findings, and its loop guard, are in test_stop_hook.py. This file holds the entry to hold the run when it cannot do its
job, tries the command the README gives, and asks the small functions that read the guard's log."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Tuple

import support

HOOKS = support.HOOKS
README = HOOKS / "README.md"


def ask(call: object, hooks: Path = HOOKS, project: Path = support.REPO_ROOT) -> Tuple[int, str]:
    """(exit code, standard error) of the entry in `hooks`, started the way Claude Code starts it. The log is off: the repo's runs/ is never written."""
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(project), PYTHONDONTWRITEBYTECODE="1", PREMARKET_ACTIVITY="off")
    done = subprocess.run([sys.executable, str(hooks / "stop.py")], input=call if isinstance(call, str) else json.dumps(call),
                          cwd=str(project), env=env, capture_output=True, text=True, timeout=60)
    return done.returncode, done.stderr


class TheEntryHoldsTheRunWhenItCannotRun(unittest.TestCase):
    """The stop check is the wall behind the number check: a check that cannot run must not wave the run through (exit code 1 would)."""

    def setUp(self):
        base = Path(tempfile.mkdtemp(prefix="premarket_stop_entry_")).resolve()
        self.addCleanup(shutil.rmtree, str(base), True)
        self.base = base
        self.hooks = base / "hooks"
        shutil.copytree(str(HOOKS), str(self.hooks), ignore=shutil.ignore_patterns("__pycache__"))
        self.project = base / "project"
        (self.project / "runs").mkdir(parents=True)

    def test_a_run_that_wrote_nothing_is_let_end(self):
        self.assertEqual(ask({"session_id": "s", "stop_hook_active": False}, self.hooks, self.project), (0, ""))

    def test_the_command_the_readme_gives_is_the_one_that_runs(self):
        done = subprocess.run("""echo '{"session_id":"s","stop_hook_active":false}' | python3 %s""" % (self.hooks / "stop.py"), shell=True, cwd=str(self.project),
                              env=dict(os.environ, CLAUDE_PROJECT_DIR=str(self.project), PYTHONDONTWRITEBYTECODE="1", PREMARKET_ACTIVITY="off"),
                              capture_output=True, text=True, timeout=60)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "", ""))
        self.assertIn("""echo '{"session_id":"s","stop_hook_active":false}' | python3 .claude/hooks/stop.py""", README.read_text(encoding="utf-8"))

    def test_a_stop_check_without_its_code_holds_the_run_and_says_why(self):
        shutil.rmtree(str(self.hooks / "hooklib"))
        code, said = ask({"session_id": "s"}, self.hooks, self.project)
        self.assertEqual(code, 2)
        self.assertEqual(said, "Not finished. the stop check could not run (ModuleNotFoundError), so the run is held. Say so, and stop.\n")

    def test_a_stop_check_whose_code_fails_as_it_loads_holds_the_run(self):
        (self.hooks / "hooklib" / "stop_decision.py").write_text('raise RuntimeError("boom")\n', encoding="utf-8")
        code, said = ask({"session_id": "s"}, self.hooks, self.project)
        self.assertEqual((code, "RuntimeError" in said), (2, True))

    def test_a_decision_that_crashes_holds_the_run(self):
        (self.hooks / "hooklib" / "stop_findings.py").write_text("def finding_problems(*arguments):\n    raise ZeroDivisionError\n"
                                                                 "def read_json(*arguments):\n    return None\n", encoding="utf-8")
        log = self.project / "runs" / ".activity.jsonl"
        log.write_text(json.dumps({"session": "s", "tool": "Write", "blocked": False, "resolved": "runs/practice/findings.json"}) + "\n", encoding="utf-8")
        code, said = ask({"session_id": "s"}, self.hooks, self.project)
        self.assertEqual(code, 2, said)
        self.assertIn("the stop check could not run", said)


class WhatTheGuardsLogSaysOfASession(unittest.TestCase):
    def modules(self):
        support.load_guard()
        return support.hooklib("stop_session")

    def test_a_write_counts_by_the_path_the_guard_resolved_and_not_by_the_spelling(self):
        session = self.modules()
        entry = {"tool": "Write", "blocked": False, "path": "RUNS/Practice/Findings.json", "resolved": "runs/practice/findings.json"}
        self.assertEqual(session.written(entry), ("practice", "findings.json"))
        self.assertIsNone(session.written(dict(entry, blocked=True)))
        self.assertIsNone(session.written(dict(entry, resolved="runs/practice/evidence.json")))
        self.assertIsNone(session.written(dict(entry, tool="Read")))
        self.assertIsNone(session.written({key: value for key, value in entry.items() if key != "resolved"}))

    def test_days_come_in_the_order_the_session_first_wrote_them_and_once_each(self):
        session = self.modules()
        entries = [{"tool": "Write", "blocked": False, "resolved": "runs/%s/%s" % pair} for pair in
                   (("worst_case", "findings.json"), ("practice", "findings.json"), ("worst_case", "drafts/Broker.md"))]
        self.assertEqual(session.days_written(entries), ["worst_case", "practice"])

    def test_the_number_check_counts_only_when_it_ran_and_was_not_refused(self):
        session = self.modules()
        shell = {"tool": "Bash", "blocked": False, "summary": "python3 -m premarket cite practice"}
        self.assertEqual(session.cited_day(shell), "practice")
        self.assertEqual(session.cited_day(dict(shell, summary="python3 -m premarket verify practice")), "practice")
        self.assertIsNone(session.cited_day(dict(shell, blocked=True)))
        self.assertIsNone(session.cited_day(dict(shell, summary="python3 -m premarket steps")))
        self.assertIsNone(session.cited_day(dict(shell, tool="Read")))

    def test_a_session_is_found_by_either_name_of_its_id_and_only_by_it(self):
        session = self.modules()
        entries = [{"session": "a"}, {"session_id": "a"}, {"session": "b"}, {}]
        self.assertEqual(session.this_session(entries, "a"), entries[:2])
        self.assertEqual(session.this_session(entries, ""), [])

    def test_holds_are_the_stop_lines_that_were_blocked(self):
        session = self.modules()
        self.assertEqual(session.holds_so_far([{"tool": "Stop", "blocked": True}, {"tool": "Stop", "blocked": False}, {"tool": "Bash", "blocked": True}]), 1)

    def test_a_log_with_a_damaged_line_is_read_without_it(self):
        session = self.modules()
        with tempfile.TemporaryDirectory(prefix="premarket_log_") as folder:
            (Path(folder) / "runs").mkdir()
            (Path(folder) / "runs" / ".activity.jsonl").write_text('{"tool":"Stop"}\nnot json\n[1]\n{"tool":"Bash"}\n', encoding="utf-8")
            self.assertEqual(session.read_log(folder), [{"tool": "Stop"}, {"tool": "Bash"}])
            self.assertEqual(session.read_log(str(Path(folder) / "nowhere")), [])
            self.assertEqual(session.log_size(str(Path(folder) / "nowhere")), 0)


class Wiring(unittest.TestCase):
    def test_the_stop_check_runs_first_when_the_agent_is_about_to_stop_and_has_no_timeout_of_its_own(self):
        settings = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        first = settings["hooks"]["Stop"][0]["hooks"]
        self.assertEqual(len(first), 1)
        self.assertEqual((first[0]["type"], "timeout" in first[0]), ("command", False))
        self.assertEqual(first[0]["command"], 'python3 "$CLAUDE_PROJECT_DIR"/.claude/hooks/stop.py')
        self.assertNotIn("matcher", settings["hooks"]["Stop"][0])


if __name__ == "__main__":
    unittest.main()
