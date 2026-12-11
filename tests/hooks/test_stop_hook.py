"""The stop hook: the run cannot end while a finding lacks an outcome or a source, or while the number check is older than the last
write to the findings or a draft. Each test runs the real script, the way Claude Code starts it, in a temporary project."""
from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import support
from premarket.core import states

sys.path.insert(0, str(support.REPO_ROOT / ".claude" / "hooks"))

HOOK = support.REPO_ROOT / ".claude" / "hooks" / "stop.py"
STATES_FILE = support.REPO_ROOT / ".claude" / "hooks" / "hooklib" / "stop_findings.py"      # where the stop check lists the seven states
SESSION = "session-1"
GOOD = {"finding_id": "F-1", "state": "discrepancy", "item_ids": ["3:UBS"],
        "citations": [{"file": "borrow_check.csv", "line": 5, "field": "BorrowUtilisationStats.ApprovedBorrowDollars", "value": ""}]}


class Project(unittest.TestCase):
    """A project folder with the activity log of one session, and the run's files, in the order the test makes them."""

    def setUp(self):
        self.project = Path(tempfile.mkdtemp(prefix="premarket_stop_")).resolve()
        self.addCleanup(shutil.rmtree, str(self.project), True)
        (self.project / "runs").mkdir()
        self.clock = 1_700_000_000.0

    # ---- what the agent did, as the guard logs it -----------------------------------------------------------
    def log(self, **record):
        entry = dict({"ts": "2026-11-30T07:00:00Z", "session": SESSION, "session_id": SESSION, "blocked": False, "reason": None}, **record)
        with open(str(self.project / "runs" / ".activity.jsonl"), "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")

    def tick(self):
        self.clock += 10
        return self.clock

    def write(self, relative, document="x", session=SESSION, blocked=False, logged=True):
        """The agent writes a file of its own: the file appears, and the guard logs the call."""
        path = self.project / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(document if isinstance(document, str) else json.dumps(document), encoding="utf-8")
        os.utime(str(path), (self.tick(), self.clock))
        if logged:      # the guard logs the path as the agent spelled it, and as it resolved it: inside the project, relative, folded
            self.log(tool="Write", path=relative, resolved=relative.casefold(), summary=relative, session=session, session_id=session,
                     blocked=blocked)

    def cite(self, day="practice", session=SESSION, logged=True, file=True):
        """The number check runs: its file is written, and the guard logs the command."""
        if file:
            self.write("runs/%s/citation_check.json" % day, {"ok": True}, logged=False)
        if logged:
            self.log(tool="Bash", summary="python3 -m premarket cite %s" % day, session=session, session_id=session)

    def findings(self, *findings, day="practice"):
        self.write("runs/%s/findings.json" % day, {"scenario": day, "findings": list(findings), "reviewed": []})

    def stop(self, session=SESSION, active=False, text=None, **env):
        """Run the hook. Returns (exit code, what it said to the agent)."""
        call = {"session_id": session, "stop_hook_active": active, "hook_event_name": "Stop", "cwd": str(self.project)}
        variables = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.project), PYTHONDONTWRITEBYTECODE="1")
        variables.pop("PREMARKET_ACTIVITY", None)
        variables.update(env)
        done = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(call) if text is None else text, env=variables,
                              cwd=str(self.project), capture_output=True, text=True, timeout=60)
        return done.returncode, done.stderr

    def forget_holds(self):
        """For a test that asks again and again: the loop guard lets a session go after three holds, and these are separate asks."""
        path = self.project / "runs" / ".activity.jsonl"
        kept = [line for line in path.read_text(encoding="utf-8").splitlines() if json.loads(line).get("tool") != "Stop"]
        path.write_text("".join(line + "\n" for line in kept), encoding="utf-8")

    def stops(self):
        path = self.project / "runs" / ".activity.jsonl"
        lines = []
        for text in (path.read_text(encoding="utf-8", errors="replace").splitlines() if path.is_file() else []):
            try:
                lines.append(json.loads(text))
            except ValueError:
                continue            # the filler of a log made full on purpose
        return [line for line in lines if line.get("tool") == "Stop"]


class WhenNothingIsWritten(Project):
    def test_a_session_that_wrote_nothing_for_any_day_may_end(self):
        self.log(tool="Read", path="inputs/practice/borrow_check.csv", summary="inputs/practice/borrow_check.csv")
        self.log(tool="Bash", summary="python3 -m premarket run practice")
        self.assertEqual(self.stop(), (0, ""))
        (line,) = self.stops()
        self.assertEqual((line["blocked"], line["session"]), (False, SESSION))
        self.assertIn("nothing written for any day", line["summary"])

    def test_with_no_log_at_all_there_is_nothing_to_hold(self):
        self.assertEqual(self.stop(), (0, ""))

    def test_a_write_the_guard_refused_is_not_a_write(self):
        self.findings(GOOD)
        self.log(tool="Write", path="runs/practice/findings.json", resolved="runs/practice/findings.json", blocked=True)   # a refused attempt changes nothing
        (self.project / "runs" / ".activity.jsonl").write_text("", encoding="utf-8")
        self.log(tool="Write", path="runs/practice/findings.json", resolved="runs/practice/findings.json", blocked=True)
        self.assertEqual(self.stop()[0], 0)

    def test_another_sessions_writes_are_not_this_sessions_to_finish(self):
        self.findings({"finding_id": "F-9"}, day="practice")             # unfinished, but written by someone else
        (self.project / "runs" / ".activity.jsonl").write_text("", encoding="utf-8")
        self.log(tool="Write", path="runs/practice/findings.json", resolved="runs/practice/findings.json", session="other", session_id="other")
        self.assertEqual(self.stop(), (0, ""))
        self.assertEqual(self.stop(session="other")[0], 2)

    def test_a_file_the_agent_may_not_write_does_not_make_a_day(self):
        self.write("runs/practice/evidence.json", {"x": 1})          # the engine's file: not one of the agent's three kinds
        self.write("runs/practice/approvals.json", {})
        self.assertEqual(self.stop(), (0, ""))


class WhatIsUnfinished(Project):
    def test_a_finding_without_an_outcome_holds_the_run_and_names_the_finding(self):
        self.findings(dict(GOOD, state=""), dict(GOOD, finding_id="F-2", state="fine"), dict(GOOD, finding_id="F-3"))
        self.cite()
        code, said = self.stop()
        self.assertEqual(code, 2)
        self.assertIn("F-1 has no outcome", said)
        self.assertIn("F-2 has no outcome", said)
        self.assertNotIn("F-3", said)
        self.assertTrue(said.startswith("Not finished. "))

    def test_a_finding_without_a_source_holds_the_run(self):
        no_source = dict(GOOD, finding_id="F-4", citations=[])
        no_line = dict(GOOD, finding_id="F-5", citations=[{"file": "borrow_check.csv", "field": "x", "value": "y"}])
        no_file = dict(GOOD, finding_id="F-6", citations=[{"line": 5, "field": "x", "value": "y"}])
        for finding in (no_source, no_line, no_file, dict(GOOD, finding_id="F-7", citations=None)):
            self.findings(finding)
            self.cite()
            code, said = self.stop()
            self.assertEqual(code, 2, finding)
            self.assertIn("%s has no source" % finding["finding_id"], said)
            self.forget_holds()

    def test_every_one_of_the_seven_states_is_an_outcome_and_the_list_is_the_engines(self):
        tree = ast.parse(STATES_FILE.read_text(encoding="utf-8"))
        listed = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign) and node.targets[0].id == "STATES")
        self.assertEqual(sorted(listed), sorted(states.ALL_STATES))
        for state in states.ALL_STATES:
            self.findings(dict(GOOD, state=state))
            self.cite()
            self.assertEqual(self.stop()[0], 0, state)

    def test_findings_that_are_missing_or_unreadable_or_not_a_list_hold_the_run(self):
        self.write("runs/practice/drafts/Broker.md", "# draft")
        code, said = self.stop()
        self.assertEqual(code, 2)
        self.assertIn("runs/practice/findings.json is missing or cannot be read", said)
        for text in ("not json", "[1]", '{"findings": "x"}', '{"findings": ["not an object"]}'):
            self.write("runs/practice/findings.json", text)
            self.cite()
            code, said = self.stop()
            self.assertEqual(code, 2, text)
            self.forget_holds()

    def test_a_finding_that_is_complete_and_checked_last_lets_the_run_end_and_the_pack_does_not_need_a_check(self):
        self.findings(GOOD)
        self.write("runs/practice/drafts/Broker.md", "# draft")
        self.write("runs/practice/readiness_pack.md", "# pack")      # the number check does not read the pack
        self.cite()
        self.write("runs/practice/readiness_pack.md", "# pack, again")
        code, said = self.stop()
        self.assertEqual((code, said), (0, ""))
        (line,) = self.stops()
        self.assertEqual(line["blocked"], False)
        self.assertIn("every finding has an outcome and a source", line["summary"])

    def test_a_failed_number_check_does_not_hold_the_run_the_agent_reports_what_still_fails(self):
        self.findings(GOOD)
        self.cite()
        (self.project / "runs/practice/citation_check.json").write_text(json.dumps({"ok": False}), encoding="utf-8")
        os.utime(str(self.project / "runs/practice/citation_check.json"), (self.tick(), self.clock))
        self.assertEqual(self.stop()[0], 0)


class TheNumberCheckIsTheLastWord(Project):
    """The first live run wrote a draft at 20:59:46, after its last cite check at 20:57:11. That must now be refused."""

    def test_a_draft_written_after_the_last_check_holds_the_run(self):
        self.findings(GOOD)
        self.write("runs/practice/drafts/Broker.md", "# draft")
        self.cite()
        self.write("runs/practice/drafts/Senior Execution.md", "# a late draft")
        code, said = self.stop()
        self.assertEqual(code, 2)
        self.assertIn("The last write (Senior Execution.md) is later than the last number check", said)
        self.assertIn("python3 -m premarket cite practice", said)

    def test_findings_rewritten_after_the_last_check_hold_the_run(self):
        self.findings(GOOD)
        self.cite()
        self.findings(dict(GOOD, finding_id="F-2"))
        code, said = self.stop()
        self.assertEqual(code, 2)
        self.assertIn("The last write (findings.json) is later than the last number check", said)

    def test_no_number_check_at_all_holds_the_run(self):
        self.findings(GOOD)
        code, said = self.stop()
        self.assertEqual(code, 2)
        self.assertIn("is later than the last number check, or there was none", said)

    def test_running_the_check_again_after_the_last_write_lets_the_run_end(self):
        self.findings(GOOD)
        self.cite()
        self.write("runs/practice/drafts/Broker.md", "# late")
        self.assertEqual(self.stop()[0], 2)
        self.cite()
        self.assertEqual(self.stop()[0], 0)

    def test_a_check_for_another_day_is_not_a_check_of_this_one(self):
        self.findings(GOOD)
        self.cite(day="held_out")
        self.assertEqual(self.stop()[0], 2)

    def test_a_check_the_guard_blocked_is_not_a_check(self):
        self.findings(GOOD)
        self.cite(logged=False)
        self.log(tool="Bash", summary="python3 -m premarket cite practice", blocked=True)
        self.assertEqual(self.stop()[0], 2)

    def test_the_files_must_agree_with_the_log_a_check_that_wrote_nothing_is_not_a_check(self):
        # The log says the check ran after the last write, but its own file is older than the findings: it never finished.
        self.cite()
        self.findings(GOOD)
        self.log(tool="Bash", summary="python3 -m premarket cite practice")
        code, said = self.stop()
        self.assertEqual(code, 2)
        self.assertIn("citation_check.json is older than your last write", said)

    def test_a_check_that_left_no_file_is_not_a_check(self):
        self.findings(GOOD)
        self.cite(file=False)
        code, said = self.stop()
        self.assertEqual(code, 2)
        self.assertIn("There is no number check for practice yet", said)


class TheLoopGuard(Project):
    def hold_it(self):
        self.findings(dict(GOOD, state=""))
        self.cite()

    def test_each_hold_is_logged_like_a_guarded_call_with_its_reason(self):
        self.hold_it()
        self.assertEqual(self.stop()[0], 2)
        (line,) = self.stops()
        self.assertEqual((line["tool"], line["blocked"], line["session"], line["session_id"]), ("Stop", True, SESSION, SESSION))
        self.assertTrue(line["summary"].startswith("held the run"))
        self.assertTrue(line["reason"].startswith("Not finished. F-1 has no outcome"))
        self.assertRegex(line["ts"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertNotIn(str(self.project), json.dumps(line))      # no path of this machine in the log

    def test_after_three_holds_in_one_session_the_run_is_let_go_and_that_is_logged_for_a_person(self):
        self.hold_it()
        for number in (1, 2, 3):
            self.assertEqual(self.stop(active=number > 1)[0], 2, number)
        code, said = self.stop(active=True)
        self.assertEqual((code, said), (0, ""))
        last = self.stops()[-1]
        self.assertEqual(last["blocked"], False)
        self.assertIn("let the run end with 1 things unfinished after 3 holds: a person must read them", last["summary"])
        self.assertIn("a person must read them", last["reason"])

    def test_the_holds_of_another_session_do_not_count(self):
        self.hold_it()
        for number in range(3):
            self.log(tool="Stop", blocked=True, session="other", session_id="other")
        self.assertEqual(self.stop()[0], 2)

    def test_when_the_hook_is_asked_again_and_has_no_log_to_count_by_it_does_not_hold_for_ever(self):
        self.hold_it()
        (self.project / "runs" / ".activity.jsonl").unlink()
        self.assertEqual(self.stop(active=True), (0, ""))

    def test_the_log_is_not_written_when_it_is_off_and_then_there_is_nothing_to_hold(self):
        self.hold_it()
        self.assertEqual(self.stop(PREMARKET_ACTIVITY="off")[0], 2)           # it still sees the log that is there
        before = (self.project / "runs" / ".activity.jsonl").read_text(encoding="utf-8")
        self.stop(PREMARKET_ACTIVITY="off")
        self.assertEqual((self.project / "runs" / ".activity.jsonl").read_text(encoding="utf-8"), before)


class AnyWayOfSpellingAPathIsTheSameWrite(Project):
    """The guard logs the path as the agent spelled it, and as it resolved it. The Stop hook goes by the second, so a write is the write
    of that file whatever letters, dots or folders the agent used to name it."""

    GUARD = support.REPO_ROOT / ".claude" / "hooks" / "guard.py"

    def guard_sees(self, path, session=SESSION, tool="Write"):
        """The agent's call, judged by the real guard hook in this project, which logs it."""
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.project), PYTHONDONTWRITEBYTECODE="1", PREMARKET_HEADLESS="1")
        env.pop("PREMARKET_ACTIVITY", None)
        call = {"tool_name": tool, "tool_input": {"file_path": path, "content": "x"}, "session_id": session, "cwd": str(self.project)}
        done = subprocess.run([sys.executable, str(self.GUARD)], input=json.dumps(call), env=env, cwd=str(self.project),
                              capture_output=True, text=True, timeout=60)
        return done.returncode

    SPELLINGS = ("runs/practice/findings.json", "./runs/practice/findings.json", "runs/practice/../practice/findings.json",
                 "RUNS/practice/findings.json", "runs/practice/Findings.json", "Runs/Practice/FINDINGS.JSON", "runs//practice/findings.json")

    def test_the_log_keeps_the_path_as_spelled_and_the_path_as_resolved(self):
        self.assertEqual(self.guard_sees("./RUNS/practice/Findings.json"), 0)
        line = json.loads((self.project / "runs" / ".activity.jsonl").read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((line["path"], line["resolved"]), ("./RUNS/practice/Findings.json", "runs/practice/findings.json"))

    def test_a_write_in_any_spelling_holds_a_run_whose_findings_are_unfinished(self):
        for number, spelling in enumerate(self.SPELLINGS + (str(self.project) + "/runs/practice/findings.json",
                                                              str(self.project).upper() + "/runs/practice/findings.json")):
            session = "s%d" % number
            self.findings(dict(GOOD, state=""))
            (self.project / "runs" / ".activity.jsonl").write_text("", encoding="utf-8")
            self.assertEqual(self.guard_sees(spelling, session=session), 0, spelling)
            code, said = self.stop(session=session)
            self.assertEqual(code, 2, (spelling, said))
            self.assertIn("F-1 has no outcome", said, spelling)

    def test_a_draft_in_another_spelling_is_a_draft_that_the_number_check_must_cover(self):
        self.findings(GOOD)
        self.cite()
        self.write("runs/practice/drafts/Broker.md", "text")
        (self.project / "runs" / ".activity.jsonl").write_text("", encoding="utf-8")
        self.assertEqual(self.guard_sees("RUNS/practice/drafts/Broker.md"), 0)
        code, said = self.stop()
        self.assertEqual(code, 2, said)
        self.assertIn("number check", said)

    def test_a_refused_write_is_not_a_write_in_any_spelling(self):
        self.findings(dict(GOOD, state=""))
        (self.project / "runs" / ".activity.jsonl").write_text("", encoding="utf-8")
        self.assertEqual(self.guard_sees("RUNS/practice/approvals.json"), 2)
        self.assertEqual(self.stop(), (0, ""))

    def test_only_the_writing_tools_carry_a_resolved_path_and_a_path_outside_the_project_has_none(self):
        self.assertEqual(self.guard_sees("/tmp/x.txt"), 2)
        self.assertEqual(self.guard_sees("runs/practice/findings.json", tool="Edit"), 0)
        lines = [json.loads(line) for line in (self.project / "runs" / ".activity.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertNotIn("resolved", lines[0])
        self.assertEqual(lines[1]["resolved"], "runs/practice/findings.json")


class WhenTheLogIsFull(Project):
    """The guard writes no more lines once the log is 20 MB: the hook then cannot know what a session wrote, so it holds the run, a few
    times, and then lets it go with a line that says so. Its own lines may pass the limit by a little, so that it can count its holds."""

    def fill(self, size=None):
        from hooklib import activity as guard_module
        path = self.project / "runs" / ".activity.jsonl"
        size = size if size is not None else guard_module.ACTIVITY_MAX_BYTES
        with open(str(path), "wb") as handle:
            handle.truncate(size)           # a sparse file: no disk used
            handle.seek(size - 1)
            handle.write(b"\n")              # a log ends with a line
        return path

    def test_a_full_log_holds_a_run_that_has_no_lines_in_it(self):
        self.fill()
        code, said = self.stop()
        self.assertEqual(code, 2, said)
        self.assertIn("activity log", said)
        self.assertIn("full", said)
        self.assertIn("cite", said)

    def test_a_full_log_holds_a_run_that_wrote_nothing_the_guard_could_log(self):
        self.write("runs/practice/findings.json", {"findings": []}, logged=False)
        self.fill()
        self.assertEqual(self.stop()[0], 2)

    def test_the_run_is_let_go_after_three_holds_with_a_line_for_a_person(self):
        self.fill()
        for number in (1, 2, 3):
            self.assertEqual(self.stop(active=number > 1)[0], 2, number)
        self.assertEqual(self.stop(active=True), (0, ""))
        last = self.stops()[-1]
        self.assertFalse(last["blocked"])
        self.assertIn("after 3 holds", last["summary"])
        self.assertIn("a person must read them", last["reason"])

    def test_the_hooks_own_lines_pass_the_limit_but_only_by_a_little_so_the_log_stays_small(self):
        from hooklib import activity as guard_module
        path = self.fill()
        self.stop()
        grown = path.stat().st_size - guard_module.ACTIVITY_MAX_BYTES
        self.assertTrue(0 < grown < 2048, grown)
        self.fill(guard_module.ACTIVITY_MAX_BYTES + guard_module.ACTIVITY_ROOM)        # the room is used up: the hook writes no more
        before = path.stat().st_size
        self.assertEqual(self.stop(active=False)[0], 2)
        self.assertEqual(path.stat().st_size, before)
        self.assertEqual(self.stop(active=True), (0, ""))         # and the answer to being asked again is no longer a hold

    def test_a_log_just_below_the_limit_is_read_as_before(self):
        from hooklib import activity as guard_module
        self.fill(guard_module.ACTIVITY_MAX_BYTES - 10)
        self.assertEqual(self.stop(), (0, ""))

    def test_the_guard_still_writes_no_line_when_the_log_is_full_and_says_nothing_about_it(self):
        from hooklib import activity as guard_module
        path = self.fill()
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.project), PYTHONDONTWRITEBYTECODE="1")
        env.pop("PREMARKET_ACTIVITY", None)
        done = subprocess.run([sys.executable, str(support.REPO_ROOT / ".claude" / "hooks" / "guard.py")],
                              input=json.dumps({"tool_name": "Read", "tool_input": {"file_path": "inputs/x.csv"}, "session_id": SESSION}),
                              env=env, cwd=str(self.project), capture_output=True, text=True, timeout=60)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        self.assertEqual(path.stat().st_size, guard_module.ACTIVITY_MAX_BYTES)


class FailsClosed(Project):
    def test_input_the_hook_cannot_read_holds_the_run(self):
        for text in ("not json", "[]", ""):
            code, said = self.stop(text=text)
            self.assertEqual(code, 2, text)
            self.assertIn("the stop check could not run", said)

    def test_it_is_standard_library_only_and_blocks_with_exit_2_never_1(self):
        tree = ast.parse(HOOK.read_text(encoding="utf-8"))
        imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        imports |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
        self.assertTrue(imports <= {"json", "os", "re", "sys", "guard", "hooklib"}, imports)
        text = HOOK.read_text(encoding="utf-8")
        self.assertIn("sys.exit(2)", text)
        self.assertNotIn("sys.exit(1)", text)


class TheWiring(unittest.TestCase):
    COPIES = (".claude/settings.json", "workshop/start/.claude/settings.json")
    STOP_CHECK = {"hooks": [{"type": "command", "command": 'python3 "$CLAUDE_PROJECT_DIR"/.claude/hooks/stop.py'}]}
    # The dashboard's quality check comes second and only where its file is: the start state has the settings and not the file.
    QUALITY = 'test ! -f "$CLAUDE_PROJECT_DIR"/.claude/hooks/quality.py || python3 "$CLAUDE_PROJECT_DIR"/.claude/hooks/quality.py'
    QUALITY_CHECK = {"hooks": [{"type": "command", "timeout": 120, "command": QUALITY}]}

    def test_every_copy_of_the_settings_runs_the_stop_check_when_the_agent_is_about_to_finish(self):
        for name in self.COPIES:
            hooks = json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))["hooks"]
            self.assertEqual(hooks["Stop"], [self.STOP_CHECK, self.QUALITY_CHECK], name)
            self.assertIn("PreToolUse", hooks)

    def test_the_agent_cannot_change_the_stop_check_or_the_settings_that_run_it(self):
        from guard_support import decide
        for relative in (".claude/hooks/stop.py", ".claude/settings.json"):
            for tool in ("Write", "Edit", "MultiEdit"):
                self.assertEqual(decide(tool, file_path=relative)[0], 2, (tool, relative))
        deny = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
        self.assertIn("Edit(/.claude/hooks/**)", deny)

    def test_a_runner_does_not_start_the_agent_when_the_stop_check_is_not_wired_in(self):
        from premarket.launch import headless
        root = support.copy_guard(Path(tempfile.mkdtemp(prefix="premarket_wire_")))
        self.addCleanup(shutil.rmtree, str(root), True)
        self.assertIsNone(headless.guard_problem(root))
        (root / ".claude/hooks/stop.py").unlink()
        self.assertIn("Put the Stop hook back", headless.guard_problem(root))


if __name__ == "__main__":
    unittest.main()
