"""The guard hook's activity log: one JSON line per call it judges, and never a change to what it decides."""
from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import support
from server_support import ServerCase, is_posix, wait_for

HOOK = support.REPO_ROOT / ".claude" / "hooks" / "guard.py"


LIVE_LOG = support.REPO_ROOT / "runs" / ".activity.jsonl"


def snapshot(path):
    """What a file is now, to tell later whether anything wrote to it: its size and time, or None when it is not there."""
    try:
        info = path.stat()
    except OSError:
        return None
    return info.st_size, info.st_mtime_ns


LIVE_LOG_AT_START = snapshot(LIVE_LOG)   # taken when the tests are collected, before one of them runs. A log an earlier session left is not ours


def judge(project, call, **env):
    """Run the hook on one call. Returns (exit code, stdout, stderr). Activity logging is on unless told otherwise."""
    variables = dict(os.environ, CLAUDE_PROJECT_DIR=str(project), PYTHONDONTWRITEBYTECODE="1")
    variables.pop("PREMARKET_ACTIVITY", None)
    variables.update(env)
    text = call if isinstance(call, str) else json.dumps(call)
    done = subprocess.run([sys.executable, str(HOOK)], input=text, cwd=str(project), env=variables, capture_output=True,
                          text=True, timeout=60)
    return done.returncode, done.stdout, done.stderr


def bash(command, **extra):
    return dict({"tool_name": "Bash", "tool_input": {"command": command}}, **extra)


class HookCase(unittest.TestCase):
    def setUp(self):
        self.project = Path(tempfile.mkdtemp(prefix="premarket_hook_")).resolve()
        self.addCleanup(shutil.rmtree, str(self.project), True)
        self.log = self.project / "runs" / ".activity.jsonl"

    def lines(self):
        if not self.log.is_file():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]


class Logging(HookCase):
    def test_an_allowed_call_is_logged_with_the_fields_the_contract_names(self):
        code, out, err = judge(self.project, bash("python3 -m premarket run lab_day", session_id="s1"))
        self.assertEqual((code, out, err), (0, "", ""))
        (record,) = self.lines()
        self.assertEqual(record["tool"], "Bash")
        self.assertEqual(record["summary"], "python3 -m premarket run lab_day")
        self.assertEqual((record["blocked"], record["reason"], record["agent"]), (False, None, None))
        self.assertEqual((record["session"], record["session_id"]), ("s1", "s1"))
        self.assertRegex(record["ts"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_a_blocked_call_is_logged_with_its_reason_and_still_exits_two(self):
        code, out, err = judge(self.project, bash("curl example.com"))
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("Blocked by the guard hook: only the engine commands may run"))
        (record,) = self.lines()
        self.assertTrue(record["blocked"])
        self.assertEqual(record["summary"], "curl example.com")
        self.assertTrue(record["reason"].startswith("only the engine commands may run"))
        self.assertNotIn("Blocked by the guard hook", record["reason"])

    def test_every_kind_of_call_has_a_summary_and_the_blocked_ones_say_why(self):
        calls = [({"tool_name": "Read", "tool_input": {"file_path": "runs/lab_day/evidence.json"}}, False, "runs/lab_day/evidence.json"),
                 ({"tool_name": "Read", "tool_input": {"file_path": "evals/golden/x.json"}}, True, "evals/golden/x.json"),
                 ({"tool_name": "Grep", "tool_input": {"pattern": "UBS", "path": "inputs"}}, False, "inputs"),
                 ({"tool_name": "Glob", "tool_input": {"pattern": "**/*.md"}}, False, "**/*.md"),
                 ({"tool_name": "Write", "tool_input": {"file_path": "runs/lab_day/findings.json"}}, False, "runs/lab_day/findings.json"),
                 ({"tool_name": "Edit", "tool_input": {"file_path": "config/thresholds.json"}}, True, "config/thresholds.json"),
                 ({"tool_name": "Skill", "tool_input": {"skill": "premarket-run", "args": "lab_day"}}, False, "skill premarket-run lab_day"),
                 ({"tool_name": "TodoWrite", "tool_input": {"todos": []}}, False, "TodoWrite"),
                 ({"tool_name": "mcp__mail__send", "tool_input": {"to": "x"}}, True, "mcp__mail__send")]
        for call, blocked, summary in calls:
            judge(self.project, call)
        records = self.lines()
        self.assertEqual([(r["tool"], r["blocked"], r["summary"]) for r in records],
                         [(c["tool_name"], blocked, summary) for c, blocked, summary in calls])
        self.assertEqual(records[0]["path"], "runs/lab_day/evidence.json")
        self.assertEqual((records[2]["pattern"], records[2]["path"]), ("UBS", "inputs"))
        for record in records:
            self.assertEqual(bool(record["reason"]), record["blocked"])

    def test_a_delegation_says_who_the_work_went_to(self):
        for tool in ("Agent", "Task"):
            judge(self.project, {"tool_name": tool, "tool_input": {"subagent_type": "prices-positions",
                                                                   "description": "Look into the borrow items", "prompt": "long text " * 100}})
        for record in self.lines():
            self.assertEqual(record["summary"], "handed work to prices-positions")
            self.assertEqual((record["subagent_type"], record["description"]), ("prices-positions", "Look into the borrow items"))
            self.assertNotIn("long text", json.dumps(record))   # the brief is not logged

    def test_who_is_calling_is_logged_when_the_hook_input_says(self):
        judge(self.project, bash("python3 -m premarket checks", session_id="s9", agent_id="a-1", agent_type="prices-positions",
                                 tool_use_id="toolu_01"))
        judge(self.project, bash("python3 -m premarket steps"))
        first, second = self.lines()
        self.assertEqual((first["agent"], first["agent_id"], first["agent_type"], first["call_id"]),
                         ("prices-positions", "a-1", "prices-positions", "toolu_01"))
        self.assertIsNone(second["agent"])
        self.assertNotIn("agent_id", second)

    def test_a_command_that_is_long_or_has_many_lines_stays_one_short_line(self):
        judge(self.project, bash("python3 -m premarket run lab_day\n" + "x" * 5000))
        (record,) = self.lines()
        self.assertEqual(len(record["summary"]), 300)
        self.assertNotIn("\n", record["summary"])
        self.assertLess(len(self.log.read_text(encoding="utf-8")), 3000)

    def test_lines_pile_up_one_per_call_in_order(self):
        for number in range(1, 7):
            judge(self.project, bash("python3 -m premarket run lab_day --until %d" % number))
        self.assertEqual([r["summary"][-1] for r in self.lines()], list("123456"))

    def test_the_log_is_made_when_runs_is_missing(self):
        self.assertFalse((self.project / "runs").exists())
        judge(self.project, bash("python3 -m premarket steps"))
        self.assertTrue(self.log.is_file())

    def test_a_call_the_hook_cannot_read_fails_closed_and_is_logged(self):
        for text in ("not json", "[]", "", "null", "42"):
            self.assertEqual(judge(self.project, text)[0], 2, text)
        records = self.lines()
        self.assertEqual(len(records), 5)
        for record in records:
            self.assertTrue(record["blocked"])
            self.assertIn("refuses by default", record["reason"])


class Off(HookCase):
    def test_the_switch_turns_it_off(self):
        for value in ("off", "OFF", " off ", "0", "false", "False", "no"):
            judge(self.project, bash("python3 -m premarket steps"), PREMARKET_ACTIVITY=value)
            judge(self.project, bash("curl example.com"), PREMARKET_ACTIVITY=value)
        self.assertFalse((self.project / "runs").exists())

    def test_any_other_value_leaves_it_on(self):
        for value in ("", "on", "1", "yes"):
            judge(self.project, bash("python3 -m premarket steps"), PREMARKET_ACTIVITY=value)
        self.assertEqual(len(self.lines()), 4)

    def test_the_decisions_are_the_same_with_it_on_and_off(self):
        calls = [bash(c) for c in ("python3 -m premarket run lab_day", "curl example.com", "python3 -m premarket approve lab_day Broker.md --by Ana",
                                   "python3 -m premarket lab solve 4", "python3 -m premarket lab example lab_day", "ls", "")]
        calls += [{"tool_name": "Write", "tool_input": {"file_path": path}} for path in ("runs/lab_day/findings.json", "agent.json", "../x", "")]
        calls += [{"tool_name": "Read", "tool_input": {"file_path": path}} for path in ("evals/golden/x.json", "README.md")]
        calls += [{"tool_name": "mcp__x", "tool_input": {}}, {"tool_name": "Agent", "tool_input": {"subagent_type": "x"}}, "not json"]
        for call in calls:
            self.assertEqual(judge(self.project, call, PREMARKET_ACTIVITY="off"), judge(self.project, call), call)

    def test_the_live_repo_is_not_written_to_by_these_tests(self):
        self.assertEqual(snapshot(LIVE_LOG), LIVE_LOG_AT_START)


class NeverGetsInTheWay(HookCase):
    def expect_same_as_off(self, call):
        self.assertEqual(judge(self.project, call), judge(self.project, call, PREMARKET_ACTIVITY="off"), call)

    def test_when_runs_is_a_file_nothing_changes(self):
        (self.project / "runs").write_text("a file, not a folder")
        for call in (bash("python3 -m premarket steps"), bash("curl example.com"), "not json"):
            self.expect_same_as_off(call)
        self.assertEqual((self.project / "runs").read_text(), "a file, not a folder")

    def test_when_the_log_is_a_folder_nothing_changes(self):
        self.log.mkdir(parents=True)
        for call in (bash("python3 -m premarket steps"), bash("curl example.com")):
            self.expect_same_as_off(call)

    @unittest.skipUnless(is_posix() and os.geteuid() != 0, "needs permissions that are enforced")
    def test_when_the_folder_cannot_be_written_nothing_changes(self):
        (self.project / "runs").mkdir()
        (self.project / "runs").chmod(stat.S_IRUSR | stat.S_IXUSR)
        self.addCleanup((self.project / "runs").chmod, stat.S_IRWXU)
        for call in (bash("python3 -m premarket steps"), bash("curl example.com")):
            self.expect_same_as_off(call)

    @unittest.skipUnless(is_posix(), "links need a POSIX system")
    def test_a_link_in_place_of_the_log_is_not_followed(self):
        (self.project / "runs").mkdir()
        target = self.project / "elsewhere.txt"
        target.write_text("untouched")
        os.symlink(str(target), str(self.log))
        for call in (bash("python3 -m premarket steps"), bash("curl example.com")):
            self.expect_same_as_off(call)
        self.assertEqual(target.read_text(), "untouched")

    @unittest.skipUnless(is_posix(), "named pipes need a POSIX system")
    def test_a_named_pipe_in_place_of_the_log_never_makes_the_hook_wait(self):
        (self.project / "runs").mkdir()
        os.mkfifo(str(self.log))
        for call in (bash("python3 -m premarket steps"), bash("curl example.com")):
            self.expect_same_as_off(call)   # judge() has a timeout: a hang would fail here

    @unittest.skipUnless(is_posix(), "sparse files need a POSIX system")
    def test_a_log_that_has_grown_too_big_stops_growing(self):
        (self.project / "runs").mkdir()
        with open(str(self.log), "wb") as handle:
            handle.truncate(21 * 1024 * 1024)
        judge(self.project, bash("python3 -m premarket steps"))
        self.assertEqual(self.log.stat().st_size, 21 * 1024 * 1024)

    def test_the_hook_prints_nothing_extra_ever(self):
        for call in (bash("python3 -m premarket steps"), {"tool_name": "Agent", "tool_input": {"subagent_type": 5, "description": ["x"]}},
                     {"tool_name": 5, "tool_input": "x"}, {"tool_name": "Bash", "tool_input": {"command": {"a": 1}}, "session_id": 7}):
            code, out, err = judge(self.project, call)
            self.assertEqual(out, "")
            self.assertNotIn("Traceback", err)


class NoMachinePaths(HookCase):
    def test_the_project_folder_and_the_home_folder_never_reach_the_log(self):
        home = os.path.expanduser("~")
        judge(self.project, bash("cat %s/agent.json" % self.project))
        judge(self.project, bash("ls %s/Documents && cat %s" % (home, self.project / "runs")))
        judge(self.project, {"tool_name": "Write", "tool_input": {"file_path": str(self.project / "agent.json")}})
        judge(self.project, {"tool_name": "Write", "tool_input": {"file_path": home + "/notes.txt"}})
        judge(self.project, {"tool_name": "Read", "tool_input": {"file_path": str(self.project / "runs" / "lab_day" / "evidence.json")}})
        judge(self.project, {"tool_name": "Edit", "tool_input": {"file_path": "%s/../outside.txt" % self.project}})
        text = self.log.read_text(encoding="utf-8")
        self.assertEqual(len(self.lines()), 6)
        for form in {str(self.project), os.path.realpath(str(self.project))}:
            self.assertNotIn(form, text)
        if home not in ("/", ""):
            self.assertNotIn(home, text)
        records = self.lines()
        self.assertEqual(records[0]["summary"], "cat agent.json")
        self.assertEqual(records[2]["path"], "agent.json")
        self.assertEqual(records[4]["path"], "runs/lab_day/evidence.json")
        self.assertTrue(records[1]["summary"].startswith("ls ~/Documents"))

    def test_a_project_path_inside_another_longer_name_is_not_cut(self):
        judge(self.project, bash("cat %s-copy/agent.json" % self.project))
        self.assertIn("-copy/agent.json", self.lines()[0]["summary"])


class Whole(ServerCase):
    def test_a_call_the_hook_judges_shows_up_in_the_apps_feed(self):
        judge(self.repo, bash("python3 -m premarket run lab_day", session_id="s1"))
        judge(self.repo, bash("curl example.com", session_id="s1", agent_type="prices-positions"))
        judge(self.repo, {"tool_name": "Agent", "tool_input": {"subagent_type": "prices-positions", "description": "Borrow"}})
        events = wait_for(lambda: len([e for e in self.get("/api/activity").json["events"] if e["source"] == "hook"]) == 3
                          and [e for e in self.get("/api/activity").json["events"] if e["source"] == "hook"])
        self.assertEqual([(e["kind"], e["text"], e["actor"], e["blocked"], e["scenario"]) for e in events], [
            ("command", "ran python3 -m premarket run lab_day", "agent", False, "lab_day"),
            ("blocked", "was blocked from running curl example.com", "prices-positions", True, None),
            ("delegate", "handed work to prices-positions", "agent", False, None)])
        self.assertTrue(events[1]["detail"].startswith("only the engine commands may run"))
        self.assertEqual(events[0]["session"], "s1")
        self.assertNoMachinePaths(json.dumps(events))

    def test_the_stop_check_is_a_line_that_says_what_it_did_and_not_that_it_used_a_tool(self):
        def stop_line(blocked, summary, reason=None):
            return json.dumps({"ts": "2026-11-04T07:50:00Z", "session": "s1", "session_id": "s1", "tool": "Stop", "summary": summary,
                               "blocked": blocked, "reason": reason, "agent": None}) + "\n"
        reason = ("Not finished. F-1 has no outcome: its state must be one of the seven states. Give it one. "
                  "The last write (Broker.md) is later than the last number check.")
        (self.repo / "runs").mkdir(exist_ok=True)
        with open(str(self.repo / "runs" / ".activity.jsonl"), "a", encoding="utf-8") as handle:
            handle.write(stop_line(True, "held the run: 2 unfinished", reason))
            handle.write(stop_line(False, "findings checked for practice: every finding has an outcome and a source, and the number check is "
                                          "the last word"))
            handle.write(stop_line(False, "let the run end with 2 things unfinished after 3 holds: a person must read them",
                                   "let the run end with 2 things unfinished after 3 holds: a person must read them"))
        events = wait_for(lambda: len([e for e in self.get("/api/activity").json["events"] if e["source"] == "hook"]) == 3
                          and [e for e in self.get("/api/activity").json["events"] if e["source"] == "hook"])
        self.assertEqual([(e["kind"], e["text"], e["actor"], e["blocked"]) for e in events], [
            ("blocked", "held the run: F-1 has no outcome: its state must be one of the seven states.", "stop check", True),
            ("finish", "let the run end", "stop check", False),
            ("finish", "let the run end with 2 things unfinished after 3 holds: a person must read them", "stop check", False)])
        self.assertEqual(events[0]["detail"], reason)
        self.assertTrue(events[1]["detail"].startswith("findings checked for practice"))
        for event in events:
            self.assertNotIn("Stop tool", event["text"])
            self.assertNotIn("blocked from", event["text"])

    def test_the_reset_between_groups_clears_the_log_and_the_app_goes_on(self):
        judge(self.repo, bash("python3 -m premarket steps"))
        wait_for(lambda: self.get("/api/activity").json["events"])
        code, _ = support.run_cli("lab", "workshop", "--yes", "--root", str(self.repo))
        self.assertEqual(code, 0)
        self.assertFalse(self.repo.joinpath("runs", ".activity.jsonl").exists())
        # The watcher looks every half second. Linux gives a file made at once the inode of the one just removed, and a
        # first line one byte longer, so a look that missed the gap in between would read on from the old place in a new
        # file. Look now, as the watcher would have in the gap, so the test says what it means on every system.
        self.app.watcher.look_at_log()
        self.assertEqual(self.get("/api/activity").status, 200)
        judge(self.repo, bash("python3 -m premarket checks"))
        self.assertTrue(wait_for(lambda: any("checks" in e["text"] for e in self.get("/api/activity").json["events"])))

    def test_the_asks_of_the_hook_by_the_app_leave_nothing_in_runs(self):
        from premarket.launch import headless
        self.assertIsNone(headless.guard_trouble(self.repo))
        self.assertFalse(self.repo.joinpath("runs", ".activity.jsonl").exists())

    def test_the_copy_of_the_hook_the_workshop_puts_back_is_the_same_bytes(self):
        copy = support.REPO_ROOT / "workshop/start/.claude/hooks/guard.py"
        self.assertEqual(copy.read_bytes(), HOOK.read_bytes())
        self.assertEqual((self.repo / ".claude/hooks/guard.py").read_bytes(), HOOK.read_bytes())

    def test_the_hook_stays_standard_library_only_and_fast(self):
        import ast
        tree = ast.parse(HOOK.read_text(encoding="utf-8"))
        imports = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
        imports |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
        self.assertTrue(imports <= {"json", "os", "re", "stat", "sys", "time", "unicodedata", "hooklib"}, imports)
        import time
        started = time.monotonic()
        for _ in range(5):
            judge(self.repo, bash("python3 -m premarket steps"))
        self.assertLess((time.monotonic() - started) / 5, 1.0)


if __name__ == "__main__":
    unittest.main()
