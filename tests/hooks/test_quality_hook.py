"""The quality hook (.claude/hooks/quality.py): after an edit of the App's code (app/backend, app/frontend/src) it names what the rules that judge one
file find, and before a stop it refuses while the quick gates of what the session edited are red. It never locks a session: whatever it cannot do,
it says in one line and lets the session go on. Each test runs the real script, as Claude Code starts it, in a temporary project
(quality_support.py). The state is kept in a temporary folder of its own."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support
from .quality_support import (
    CLEAN, BARE, HOOKS, NO_ASSERT, RED_LINES, REPO, RULES_THAT_NOTE_THEIR_LOADING, SCREEN, SERVER, SHAPE, TABLE, TEST_FILE,
    THE_APPS_PYTHON, Project, Said, apps_rules)


@THE_APPS_PYTHON
class AfterAnEdit(Project):
    def test_a_server_file_that_breaks_a_rule_is_refused_with_its_file_its_line_and_the_sentence(self):
        self.put(SERVER, BARE)
        said = self.edit(SERVER)
        self.assertEqual(said.code, 2)
        self.assertIn("%s:6  %s  (except:)" % (SERVER, apps_rules().exceptions.NO_BARE_EXCEPT.sentence), said.err)
        self.assertIn("%s breaks the dashboard rules (1)" % SERVER, said.err)

    def test_a_clean_file_is_let_through_in_silence(self):
        self.put(SERVER, CLEAN)
        self.assertEqual(self.edit(SERVER), Said(0, "", ""))

    def test_a_test_file_is_held_to_the_rules_of_tests(self):
        self.put(TEST_FILE, NO_ASSERT)
        said = self.edit(TEST_FILE)
        self.assertEqual(said.code, 2)
        self.assertIn("%s:6  %s" % (TEST_FILE, apps_rules().honest_tests.EVERY_TEST_ASSERTS.sentence), said.err)

    def test_the_file_that_starts_the_engine_is_held_to_the_rule_that_the_engine_never_imports_the_app(self):
        child = "premarket/practice/child.py"
        self.put(child, "import desk\n")
        said = self.edit(child)
        self.assertEqual(said.code, 2)
        self.assertIn("%s:1  %s" % (child, apps_rules().layers.THE_ENGINE_IMPORTS_NOTHING_OF_THE_APP.sentence), said.err)

    def test_a_helper_of_the_tests_is_held_to_the_rules_of_tests(self):
        helper = "tests/app_support.py"
        self.put("app/backend/tests/test_sample.py", "import app_support\n")
        self.put(helper, CLEAN + "\n\ndef helper(one, two, three, four, five, six):\n    return one\n")
        said = self.edit(helper)
        self.assertEqual(said.code, 2)
        self.assertIn("%s:5  %s" % (helper, apps_rules().size.TEST_PARAMETER_COUNT.sentence), said.err)

    def test_the_workshops_own_helper_is_held_to_the_honesty_rules_and_not_to_the_size_limits(self):
        helper = "tests/support.py"
        self.put("app/backend/tests/test_sample.py", "import support\n")
        self.put(helper, CLEAN + "\n\ndef helper(one, two, three, four, five, six):\n    return one\n\n\ndef wait():\n    time.sleep(1)\n")
        said = self.edit(helper)
        self.assertEqual(said.code, 2)
        self.assertIn("%s:10  %s" % (helper, apps_rules().honest_tests.NO_SLEEP.sentence), said.err)
        self.assertNotIn(apps_rules().size.TEST_PARAMETER_COUNT.sentence, said.err)

    def test_a_helper_that_an_app_test_imports_is_judged_though_nobody_listed_it(self):
        helper = "tests/fresh_support.py"
        self.put("app/backend/tests/test_sample.py", "import fresh_support\n")
        self.put(helper, CLEAN + "\n\ndef wait():\n    time.sleep(1)\n")
        said = self.edit(helper)
        self.assertEqual(said.code, 2)
        self.assertIn("%s:6  %s" % (helper, apps_rules().honest_tests.NO_SLEEP.sentence), said.err)

    def test_a_helper_that_does_not_parse_is_named_by_the_syntax_sentence(self):
        helper = "tests/fresh_support.py"
        self.put("app/backend/tests/test_sample.py", "import fresh_support\n")
        self.put(helper, "def (:\n")
        said = self.edit(helper)
        self.assertEqual(said.code, 2)
        self.assertIn("%s:1  %s" % (helper, apps_rules().judge.syntax()), said.err)

    def test_a_module_that_no_app_test_imports_is_not_the_apps_code_and_runs_nothing(self):
        helper = "tests/fresh_support.py"
        self.put("app/backend/tests/test_sample.py", "import app_support\n")
        self.put(helper, CLEAN + "\n\ndef wait():\n    time.sleep(1)\n")
        said = self.edit(helper)
        self.assertEqual((said.code, said.err), (0, ""))
        self.assertEqual(self.stop().code, 0)
        self.assertEqual(self.ran("check.log"), [])

    def test_every_edit_tool_is_judged(self):
        self.put(SERVER, BARE)
        for tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
            with self.subTest(tool):
                self.assertEqual(self.edit(SERVER, tool=tool).code, 2)

    def test_a_long_list_of_offenders_is_cut_and_says_how_many_more(self):
        self.put(SERVER, CLEAN + "# TODO a\n" * 30)
        said = self.edit(SERVER)
        self.assertEqual((said.code, said.err.count("\n")), (2, 22))
        self.assertIn("... and 10 more", said.err)


class TheScreens(Project):
    def test_a_screens_file_is_judged_by_node_and_named_from_the_root_of_the_repo(self):
        text = "export const a = (n: number, m: number) => n - m\n"
        self.put(SCREEN, text)
        self.node(json.dumps(["lib/gap.ts:1  The page works out no number.  (n - m)"]))
        said = self.edit(SCREEN)
        self.assertEqual(said.code, 2)
        self.assertIn("%s:1  The page works out no number.  (n - m)" % SCREEN, said.err)
        self.assertEqual(self.ran("node.in"), text.splitlines())      # the file's text goes in on stdin
        self.assertTrue(self.ran("node.log")[0].endswith("judge.run.mjs lib/gap.ts"), self.ran("node.log"))

    def test_a_file_of_the_screens_is_judged_whatever_its_ending(self):
        stray = "app/frontend/src/lib/stray.mts"
        self.put(stray, "export const a = 1\n")
        self.node(json.dumps(["lib/stray.mts:1  Every file of src ends in .ts, .tsx, .css or .json  (ends in .mts)"]))
        said = self.edit(stray)
        self.assertEqual(said.code, 2)
        self.assertIn("%s:1  Every file of src ends in" % stray, said.err)
        self.assertTrue(self.ran("node.log")[0].endswith("judge.run.mjs lib/stray.mts"), self.ran("node.log"))

    def test_node_runs_in_the_apps_frontend_folder(self):
        self.put(SCREEN, "export const a = 1\n")
        self.node("[]", body='pwd >> %(marks)s/node.cwd\ncat %(marks)s/node.out')
        self.assertEqual(self.edit(SCREEN), Said(0, "", ""))
        self.assertEqual(self.ran("node.cwd"), [str((self.root / "app" / "frontend").resolve())])


class AnythingElseIsLetBy(Project):
    @THE_APPS_PYTHON
    def test_a_file_that_is_not_the_apps_code_exits_0_at_once_and_nothing_is_run(self):
        self.put("app/backend/tests/shape/rules/judge.py", RULES_THAT_NOTE_THEIR_LOADING % str(self.marks / "rules.log"))
        outside = Path(tempfile.mkdtemp(prefix="premarket_outside_")).resolve()
        self.addCleanup(shutil.rmtree, str(outside), True)
        for relative in ("docs/dashboard/contract.md", "premarket/practice/routes.py", "tests/test_other.py", "app/frontend/dist/index.js",
                         "app/backend/pyproject.toml", "app/contract/real/morning.json", "CLAUDE.md"):
            self.put(relative, BARE)
            self.assertEqual(self.edit(relative), Said(0, "", ""), relative)
        self.assertEqual(self.run_hook({"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": str(outside / SERVER)}}), Said(0, "", ""))
        self.assertEqual([self.ran("rules.log"), self.ran("node.log"), self.ran("check.log")], [[], [], []])

    def test_a_call_that_is_no_edit_is_let_by_and_so_is_an_event_that_is_not_ours(self):
        self.put(SERVER, BARE)
        call = {"hook_event_name": "PostToolUse", "tool_name": "Read", "tool_input": {"file_path": str(self.root / SERVER)}}
        self.assertEqual(self.run_hook(call), Said(0, "", ""))
        self.assertEqual(self.run_hook(dict(call, hook_event_name="PreToolUse", tool_name="Edit")), Said(0, "", ""))

    def test_a_session_that_edited_nothing_is_let_stop_and_no_check_runs(self):
        self.assertEqual(self.stop(), Said(0, "", ""))
        self.assertEqual(self.ran("check.log"), [])


class BeforeStopping(Project):
    def red_after_an_edit(self, relative: str = SERVER) -> None:
        self.put(relative, CLEAN)
        self.edit(relative)
        self.verdict(1, RED_LINES)

    def test_a_red_check_refuses_the_stop_with_its_last_lines_and_the_sentence(self):
        self.red_after_an_edit()
        said = self.stop()
        self.assertEqual(said.code, 2)
        self.assertIn("you may not say it is done while the check is red", said.err)
        self.assertIn(RED_LINES, said.err)
        self.assertEqual(self.ran("check.log"), ["--only shape --lines 25"])

    def test_the_gates_are_the_ones_for_what_the_session_edited(self):
        css = "app/frontend/src/styles/a.css"
        for session, edited in (("py", [SERVER]), ("ts", [SCREEN]), ("both", [SERVER, SCREEN]), ("css", [css])):
            for relative in edited:
                self.put(relative, CLEAN if relative.endswith(".py") else "a { color: red; }\n")
                self.edit(relative, session=session)
            self.stop(session=session)
        self.assertEqual(self.ran("check.log"), ["--only shape --lines 25", "--only types --lines 25", "--only shape,types --lines 25"])

    def test_a_green_check_lets_the_stop_through_and_is_not_asked_again_for_the_same_files(self):
        self.put(SERVER, CLEAN)
        self.edit(SERVER)
        self.assertEqual([self.stop().code, self.stop().code, self.stop().code], [0, 0, 0])
        self.assertEqual(len(self.ran("check.log")), 1)

    def test_the_loop_guard_holds_three_times_then_lets_go_red_with_one_line(self):
        self.red_after_an_edit()
        codes = []
        for _ in range(3):
            codes.append(self.stop(active=bool(codes)).code)
            self.change(SERVER)         # the agent went on and wrote again: the check is red still
        said = self.stop(active=True)
        self.assertEqual(codes + [said.code], [2, 2, 2, 0])
        self.assertEqual(said.err.splitlines(), ["The dashboard checks are still red after 3 of 3 holds, so the stop was let go red. "
                                                 "A person must read: python3 scripts/check_dashboard.py"])
        self.assertEqual(json.loads(said.out), {"systemMessage": said.err.strip()})
        self.assertEqual(self.stop().code, 0)       # let go for these files: it does not nag again until they change

    def test_an_agent_that_went_on_from_a_hold_and_changed_nothing_is_let_go_at_once(self):
        self.red_after_an_edit()
        self.assertEqual(self.stop().code, 2)
        said = self.stop(active=True)
        self.assertEqual(said.code, 0)
        self.assertIn("still red after 1 of 3 holds", said.err)
        self.assertEqual(len(self.ran("check.log")), 1)     # the files did not change: the check was not run again to say the same

    def test_a_check_that_turns_green_starts_the_count_again(self):
        self.red_after_an_edit()
        self.assertEqual([self.stop().code, self.stop().code], [2, 2])
        self.change(SERVER)
        self.verdict(0)
        self.assertEqual(self.stop().code, 0)
        self.change(SERVER)
        self.verdict(1, RED_LINES)
        codes = []
        for _ in range(4):
            codes.append(self.stop().code)
            self.change(SERVER)
        self.assertEqual(codes, [2, 2, 2, 0])

    def test_a_subagents_stop_is_judged_as_a_stop_and_shares_the_count(self):
        self.red_after_an_edit()
        codes = []
        for event in ("Stop", "SubagentStop", "Stop", "SubagentStop"):
            codes.append(self.stop(event=event).code)
            self.change(SERVER)
        self.assertEqual(codes, [2, 2, 2, 0])

    def test_another_session_is_not_held_for_the_edits_of_this_one(self):
        self.red_after_an_edit()
        self.assertEqual(self.stop(session="s2"), Said(0, "", ""))

    def test_a_busy_machine_leaves_the_gates_to_the_whole_run_and_says_so(self):
        self.red_after_an_edit()
        said = self.stop(QUALITY_MAX_LOAD_PER_CORE="0.000001")
        self.assertEqual((said.code, said.err), (0, "The machine is busy, so the quality check left the gates (shape) to the whole run.\n"))
        self.assertEqual(self.ran("check.log"), [])

    def test_a_hold_that_cannot_be_counted_is_not_made(self):
        self.red_after_an_edit()
        hook = self.hook_modules()
        call = {"hook_event_name": "Stop", "session_id": "s1", "stop_hook_active": True}
        with mock.patch.object(hook.state, "save_state", side_effect=OSError("disk full")), mock.patch.object(hook.decision, "busy", return_value=False):
            self.assertIsNone(hook.decision.before_stop(call))


class NeverLocksASession(Project):
    def assert_one_line(self, said: Said, *words: str) -> None:
        self.assertEqual(said.code, 0, said.err)
        self.assertEqual(len(said.err.splitlines()), 1, said.err)
        for word in words:
            self.assertIn(word, said.err)

    def test_a_rules_file_that_is_not_there_exits_0_and_says_which(self):
        self.put(SERVER, BARE)
        (self.root / SHAPE / "judge.py").unlink()
        self.assert_one_line(self.edit(SERVER), "could not run", "app/backend/tests/shape/rules/judge.py is not here")

    def test_a_rules_file_that_fails_by_itself_exits_0_and_says_what_failed(self):
        self.put(SERVER, BARE)
        self.put("app/backend/tests/shape/rules/judge.py", 'raise RuntimeError("boom")\n')
        self.assert_one_line(self.edit(SERVER), "could not run", "RuntimeError: boom")

    def test_rules_that_cannot_be_loaded_exit_0_and_leave_the_files_to_the_stop_check(self):
        self.put(SERVER, BARE)
        self.put("app/backend/tests/shape/rules/judge.py", "import a_module_nobody_has\n")
        self.assert_one_line(self.edit(SERVER), "could not run", "could not be loaded", "a_module_nobody_has")

    def test_node_that_is_not_there_exits_0_and_leaves_the_screens_to_the_stop_check(self):
        self.put(SCREEN, "export const a = 1\n")
        self.assert_one_line(self.edit(SCREEN, PATH=str(self.empty)), "node", "left to the check before stopping")

    def test_node_that_fails_exits_0_with_its_first_line(self):
        self.put(SCREEN, "export const a = 1\n")
        self.node("", code=1, body="echo 'Error: vite is broken' >&2\nexit 1")
        self.assert_one_line(self.edit(SCREEN), "the rules of the screens failed: Error: vite is broken")

    def test_node_that_answers_in_words_exits_0(self):
        self.put(SCREEN, "export const a = 1\n")
        self.node("not json")
        self.assert_one_line(self.edit(SCREEN), "could not run", "JSONDecodeError")

    def test_node_that_does_not_answer_in_time_is_left_to_the_stop_check(self):
        self.put(SCREEN, "export const a = 1\n")
        self.node("", body="exec sleep 20")
        hook = self.hook_modules()
        with mock.patch.object(hook.rules, "EDIT_SECONDS", 0.3), self.assertRaisesRegex(hook.base.CannotRun, "did not answer in 0 seconds"):
            hook.rules.judge_script(SCREEN)

    def test_a_check_script_that_is_not_there_exits_0_and_says_which(self):
        self.put(SERVER, CLEAN)
        self.edit(SERVER)
        (self.root / "scripts/check_dashboard.py").unlink()
        self.assert_one_line(self.stop(), "could not run", "scripts/check_dashboard.py is not here")

    def test_a_check_script_that_does_not_know_the_gate_exits_0_and_says_so(self):
        self.put(SERVER, CLEAN)
        self.edit(SERVER)
        self.verdict(2, "No gate is called shape. The gates: a, b")
        self.assert_one_line(self.stop(), "ended with 2: No gate is called shape")

    def test_gates_that_could_not_run_or_timed_out_are_no_red_check_and_exit_0(self):
        self.put(SERVER, CLEAN)
        self.edit(SERVER)
        self.verdict(1, TABLE % "The server's shape                 could not run")
        self.assert_one_line(self.stop(), "did not run to the end (The server's shape: could not run)")
        self.verdict(1, "Traceback (most recent call last):\nValueError: boom\n")
        self.assert_one_line(self.stop(), "no table of results")

    def test_a_check_that_takes_too_long_exits_0(self):
        self.put("scripts/check_dashboard.py", "import time\ntime.sleep(20)\n")
        hook = self.hook_modules()
        with mock.patch.object(hook.gates, "GATE_SECONDS", 0.3), self.assertRaisesRegex(hook.base.CannotRun, "took more than 0 seconds"):
            hook.gates.run_gates(["shape"])

    def test_an_event_that_is_not_json_or_not_an_object_exits_0(self):
        self.assert_one_line(self.run_hook("not json"), "could not run", "JSONDecodeError")
        self.assert_one_line(self.run_hook("[1]"), "could not run", "not a JSON object")

    def test_a_damaged_note_is_started_again(self):
        self.put(SERVER, CLEAN)
        self.edit(SERVER)
        for note in self.state.glob("premarket-quality-*.json"):
            note.write_text("{not json", encoding="utf-8")
        self.verdict(1, RED_LINES)
        self.assertEqual(self.stop(), Said(0, "", ""))      # the edit was forgotten: nothing was edited in this session as far as the note says
        self.assertEqual(self.edit(SERVER).code, 0)


class TheHookItself(Project):
    def test_nothing_is_written_in_the_project(self):
        self.put(SERVER, CLEAN)
        self.put(SCREEN, "export const a = 1\n")
        before = self.files()
        self.edit(SERVER)
        self.edit(SCREEN)
        self.verdict(1, RED_LINES)
        self.stop()
        self.assertEqual(self.files(), before)
        self.assertEqual(len(list(self.state.glob("premarket-quality-*.json"))), 1)      # the note is in the temporary folder, one for the session

    @THE_APPS_PYTHON
    def test_every_file_the_rules_judge_alone_is_a_file_the_hook_watches(self):
        rules = apps_rules()
        watched = support.hooklib("quality_app")
        judged = ["app/backend/desk/views/morning.py", "premarket/practice/child.py"] + ["tests/%s.py" % name for name in rules.files.repo_helpers()]
        judged += [path.relative_to(REPO).as_posix() for path in rules.files.server_files() + rules.files.app_test_files()]
        for relative in judged:
            self.assertTrue(rules.judge.rules_for(relative), "%s is judged by no rule" % relative)
            self.assertEqual(watched.dashboard_path(str(REPO / relative), None), relative, "the hook does not watch %s" % relative)

    @THE_APPS_PYTHON
    def test_the_hook_keeps_the_shape_rules_of_the_apps_server(self):
        rules = apps_rules()
        starts_processes = {"quality_rules.py", "quality_gates.py"}       # the one rule they break by their job: they run node and the gates
        for path in sorted(HOOKS.glob("hooklib/quality_*.py")):       # the entry, quality.py, only reads stdin and calls them: it holds no rule
            module = rules.reading.module_of(path.read_text(encoding="utf-8"), path.stem, "command", path.relative_to(REPO).as_posix())
            kept = [rule for rule in rules.judge.SERVER_RULES_ALONE if not (path.name in starts_processes and rule is rules.layers.ONE_MODULE_STARTS_PROCESSES)]
            self.assertEqual([line for rule in kept for line in rules.exceptions.offences(rule, [module])], [], path.name)

    @THE_APPS_PYTHON
    def test_the_files_of_these_tests_keep_the_rules_of_the_apps_own_tests(self):
        rules = apps_rules()
        for name in ("test_quality_hook.py", "test_quality.py", "quality_support.py"):
            source = (Path(__file__).resolve().parent / name).read_text(encoding="utf-8")
            module = rules.reading.module_of(source, name[:-3], None, "tests/hooks/" + name)
            kept = [rule for rule in rules.judge.TEST_FILE_RULES if not (name == "quality_support.py" and rule is rules.honest_tests.NO_SKIP)]
            self.assertEqual([line for rule in kept for line in rules.exceptions.offences(rule, [module])], [], name)       # the one skip is the version gate

    def test_the_header_says_it_never_locks_a_session_and_why_it_differs_from_the_guard(self):
        header = (HOOKS / "hooklib" / "quality_decision.py").read_text(encoding="utf-8").split('"""')[1]
        for words in ("never locks a session", "the opposite of the guard", "Exit code 2 refuses", "MAX_HOLDS", "A hold is counted before it is made"):
            self.assertIn(words, header)


if __name__ == "__main__":
    unittest.main()
