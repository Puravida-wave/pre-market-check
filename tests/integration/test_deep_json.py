"""A file nested far deeper than JSON is ever written is not JSON. The agent may write findings.json, so the engine and Practice must meet a
file a thousand levels deep: the json module raises RecursionError for it, which is not a ValueError, and every reader that caught only
ValueError answered 500 or crashed. There is one way to read JSON (premarket/core/atomic.py `parse_json`, and `read_json` for a file), and
every reader of the engine and of Practice uses it. A file nested too deep is then a file that is not JSON: each reader says what it
says of any such file.

The App's side (the screens, and the readers of app/backend/desk) is app/backend/tests/test_deep_json.py."""
from __future__ import annotations

import ast
import json
import shutil
import tempfile
import types
import unittest
from pathlib import Path

import support
from server_support import ServerCase

from premarket.agent import record as agent_record, run as agent_run
from premarket.review import approve, board, gate, path, saved
from premarket.core import atomic, clocks, settings
from premarket.launch import claude_run, commands, lab, signin, skill_versions
from premarket.pipeline import diffing, runner, steps
from premarket.judge import judge
from premarket.days import remembered, score
from premarket.practice import wall

DEPTH = 1000
DEEP_LIST = "[" * DEPTH + "]" * DEPTH
DEEP_OBJECT = '{"a":' * DEPTH + "1" + "}" * DEPTH


class TheOneReader(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="premarket_deep_"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)

    def test_a_text_nested_too_deep_is_not_json(self):
        for text in (DEEP_LIST, DEEP_OBJECT):
            with self.assertRaises(ValueError):
                atomic.parse_json(text)

    def test_a_text_that_is_json_is_parsed_as_the_json_module_parses_it(self):
        for text in ('{"a": [1, 2.5, "x", null, true]}', "[]", "7", '"text"'):
            self.assertEqual(atomic.parse_json(text), json.loads(text))
        self.assertEqual(atomic.parse_json(b'{"a": 1}'), {"a": 1})

    def test_the_options_of_the_json_module_are_passed_on(self):
        def refuse(word):
            raise ValueError(word)
        self.assertEqual(atomic.parse_json("[1, 2]", parse_constant=refuse), [1, 2])
        with self.assertRaises(ValueError):
            atomic.parse_json("[NaN]", parse_constant=refuse)
        with self.assertRaises(ValueError):
            atomic.parse_json("[" * DEPTH + "NaN" + "]" * DEPTH, parse_constant=refuse)

    def test_a_text_that_is_not_json_is_a_value_error_as_before(self):
        for text in ("{", "", "nope", '{"a": }'):
            with self.assertRaises(ValueError):
                atomic.parse_json(text)

    def test_a_file_nested_too_deep_reads_as_none_like_a_file_that_is_not_json(self):
        deep, broken = self.folder / "deep.json", self.folder / "broken.json"
        deep.write_text(DEEP_LIST, encoding="utf-8")
        broken.write_text("{", encoding="utf-8")
        self.assertIsNone(atomic.read_json(broken))
        self.assertIsNone(atomic.read_json(deep))

    def test_a_file_nested_to_a_depth_it_can_read_is_still_read(self):
        shallow = self.folder / "shallow.json"
        shallow.write_text("[" * 50 + "]" * 50, encoding="utf-8")
        self.assertIsNotNone(atomic.read_json(shallow))


class EveryReaderSaysWhatItSaysOfAFileThatIsNotJson(unittest.TestCase):
    """Each reader of the engine, given a file nested a thousand deep, answers as it answers for a file that is not JSON (its own word
    for that: None, a refusal, its sentence), and never raises RecursionError."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="premarket_deep_"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)

    def deep(self, *parts, text=DEEP_LIST):
        """The file at `parts` under the test's folder, holding `text`: its path."""
        target = self.folder.joinpath(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text + "\n", encoding="utf-8")
        return target

    def says(self, label, call, expected):
        """`call()` answers `expected` (a value), or raises it (an exception class)."""
        with self.subTest(label):
            if isinstance(expected, type) and issubclass(expected, BaseException):
                with self.assertRaises(expected) as caught:
                    call()
                self.assertNotIsInstance(caught.exception, RecursionError)
            else:
                self.assertEqual(call(), expected)

    def test_the_readers_of_one_file(self):
        folder = self.folder
        self.says("agent.json of a repo", lambda: agent_run.read_json_file(self.deep("agent.json").parent, "agent.json"), agent_run.RunConfigError)
        self.says("approvals", lambda: approve.read_approvals(self.deep("approvals.json")), ValueError)
        self.says("board decisions", lambda: board.read_decisions(self.deep(board.DECISIONS).parent), board.BoardError)
        self.says("confirmations", lambda: gate.read_confirmations(self.deep(gate.CONFIRMATIONS).parent), ValueError)
        self.says("the settings", lambda: settings.read_settings_file(self.deep("thresholds.json")), settings.SettingError)
        self.says("the judge's own config", lambda: judge.read_json_file(self.deep("judge.json"), folder), judge.JudgeError)
        self.says("the judge's calibration", lambda: judge.read_calibration(self.deep(judge.CALIBRATION_FILE).parent), None)
        self.says("the path's own config", lambda: path.read_json_file(self.deep("path.json"), folder), path.PathError)
        self.says("the markets' hours", lambda: clocks.read_hours(self.deep(clocks.CONFIG_FILE).parent)[0], None)
        self.says("a config file", lambda: runner.load_config(self.deep("thresholds.json")), ValueError)
        self.says("the run on record", lambda: runner.recorded_at(self.deep("day", "run.json").parent.parent, "day"), None)
        self.says("what a run recorded", lambda: diffing.recorded_run(self.deep("run.json")), (None, None, None))
        self.says("the archived evidence", lambda: diffing.history_evidence(self.deep("h", "history", "r1", "evidence.json").parents[2]),
                  (None, None))
        self.says("a file of the golden kind", lambda: score.load_json(self.deep("key.json")), ValueError)
        self.says("the reference answer", lambda: score.reference_key(self.deep("evals", "reference", "d.agent.json").parents[2], "d"),
                  None)
        self.says("a feedback file", lambda: remembered.is_example(self.deep("case.json")), False)
        self.says("the memory of a day", lambda: remembered.open_issues_of(self.deep("memory", "d.json").parents[1], "d"),
                  remembered.Unreadable)
        self.says("the file of a decision, in a saved run", lambda: saved.holds_a_decision(self.deep("approvals.json")), True)
        self.says("the file of a decision, in the lab", lambda: lab.holds_a_decision(self.deep("approvals.json")), True)

    def test_the_readers_of_one_line(self):
        self.says("the saved calls", lambda: saved.saved_session(self.deep("docs", "example-runs", "d", saved.SAVED_LOG, text=DEEP_OBJECT)
                                                                 .parents[3], "d"), None)
        self.says("the log of the agent's runs", lambda: agent_record.records_in(DEEP_OBJECT + "\n"), [])
        self.says("the guard's log", lambda: path.read_log(self.deep(path.LOG_FILE, text=DEEP_OBJECT)), [])
        self.says("a line Claude Code printed", lambda: claude_run.parse(DEEP_OBJECT), None)
        self.says("a line the app shows of the agent", lambda: commands.agent_lines(DEEP_OBJECT, {}), [])
        self.says("when the agent last acted", lambda: lab.seconds_since_the_agent_acted(self.deep(*lab.ACTIVITY_LOG, text=DEEP_OBJECT)
                                                                                          .parents[1]), None)
        self.says("the accepted skill versions", lambda: skill_versions.read_accepted(self.deep(skill_versions.LOG, text=DEEP_OBJECT)
                                                                                      .parents[1]), skill_versions.SkillVersionError)

    def test_what_a_program_printed(self):
        printed = types.SimpleNamespace(stdout=DEEP_LIST, stderr="", returncode=0)
        self.says("Claude Code's answer to the judge", lambda: judge.claude_answer(printed), judge.CallFailed)
        self.says("who is signed in", lambda: signin.claude_signed_in("claude", run=lambda *a, **k: printed), None)
        self.says("the verdicts the judge got", lambda: judge.read_verdicts({"stop_reason": "end_turn", "text": DEEP_LIST}, []),
                  judge.CallFailed)

    def test_the_findings_of_the_example_run_cannot_be_read_and_it_is_said(self):
        folder = self.deep("findings.json").parent
        said = lab.reference_line(self.folder, "practice", folder)
        self.assertEqual(said, "The findings of the example could not be read, so it was not scored against the reference answer.")

    def test_a_run_record_nested_too_deep_is_moved_to_history_under_a_time_not_a_run_id(self):
        day = self.deep("run.json").parent
        self.assertIsNotNone(steps.archive_previous(day))
        self.assertFalse((day / "run.json").exists())

    def test_a_request_body_nested_too_deep_is_refused_as_not_json(self):
        with self.assertRaises(wall.ApiError) as caught:
            wall.json_body(DEEP_LIST.encode("utf-8"))
        self.assertEqual((caught.exception.status, caught.exception.code), (400, "bad_json"))


class Screens(ServerCase):
    """Practice's pages, with the file the agent writes nested a thousand deep."""

    def test_no_page_answers_500_for_findings_nested_a_thousand_deep(self):
        self.run_day()
        (self.repo / "runs" / "lab_day" / "findings.json").write_text(DEEP_LIST, encoding="utf-8")
        for path_asked in ("/api/runs/lab_day", "/api/board?day=lab_day", "/api/today", "/api/desk", "/api/controls", "/api/meta"):
            with self.subTest(path_asked):
                answer = self.get(path_asked)
                self.assertLess(answer.status, 500, answer.text[:200])

    def test_the_cite_check_fails_the_findings_as_not_valid_JSON_and_does_not_crash(self):
        self.run_day()
        (self.repo / "runs" / "lab_day" / "findings.json").write_text(DEEP_LIST, encoding="utf-8")
        answer = self.post("/api/runs/lab_day/cite")
        self.assertEqual(answer.status, 200, answer.text[:300])
        self.assertFalse(answer.json["passed"])
        self.assertEqual([(failure["rule"], failure["where"]) for failure in answer.json["result"]["failures"]], [("structure", "findings.json")])


class TheCiteCommand(support.TempCase):
    def test_findings_nested_too_deep_fail_the_check_and_the_command_prints_a_report_not_a_traceback(self):
        self.copy_scenario("lab_day")
        self.assertEqual(self.cli("run", "lab_day")[0], 0)
        (self.runs / "lab_day" / "findings.json").write_text(DEEP_LIST, encoding="utf-8")
        code, printed = self.cli("cite", "lab_day")
        self.assertEqual(code, 1)
        self.assertIn("not valid JSON", printed)


class NoOtherWayToParse(unittest.TestCase):
    """One way to read JSON, used everywhere: no module of the engine, of Practice or of the App calls json.load or json.loads itself,
    but premarket/core/atomic.py (`parse_json`), which says a text nested too deep is not JSON."""

    ROOT = Path(support.REPO_ROOT)
    READERS = ("premarket", "app/backend/desk")
    # Files another piece of work is changing as this one is made; each is moved to parse_json when that work is done, and leaves this list.
    ELSEWHERE = frozenset()

    def calls(self, source, name):
        """The lines of `source` that call json.<name>."""
        return [node.lineno for node in ast.walk(ast.parse(source))
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == name
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "json"]

    def test_no_module_parses_json_by_itself(self):
        found = []
        for base in self.READERS:
            for source in sorted((self.ROOT / base).rglob("*.py")):
                shown = source.relative_to(self.ROOT).as_posix()
                if shown == "premarket/core/atomic.py" or shown in self.ELSEWHERE:
                    continue
                text = source.read_text(encoding="utf-8")
                found += ["%s:%d" % (shown, line) for name in ("load", "loads") for line in self.calls(text, name)]
        self.assertEqual(found, [], "These parse JSON with the json module: use atomic.parse_json (or atomic.read_json for a file).")


if __name__ == "__main__":
    unittest.main()
