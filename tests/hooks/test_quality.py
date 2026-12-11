"""The quality hook as a whole: the entry (.claude/hooks/quality.py) that never locks a session, the files it watches and the way it is wired. What it
says of one edit and of a stop is in test_quality_hook.py."""
from __future__ import annotations

import json
import shutil
import unittest

import support

from .quality_support import BARE, CLEAN, SERVER, THE_APPS_PYTHON, Project, Said

SETTINGS = support.REPO_ROOT / ".claude" / "settings.json"
COMMAND = 'test ! -f "$CLAUDE_PROJECT_DIR"/.claude/hooks/quality.py || python3 "$CLAUDE_PROJECT_DIR"/.claude/hooks/quality.py'


class TheEntryNeverLocksASession(Project):
    """Exit code 1 blocks nothing, but a quality check that cannot run must still say so and let the session go on: the opposite of the guard."""

    def test_a_check_without_its_code_says_so_in_one_line_and_exits_0(self):
        shutil.rmtree(str(self.root / ".claude" / "hooks" / "hooklib"))
        said = self.edit(SERVER)
        self.assertEqual((said.code, said.out), (0, ""))
        self.assertEqual(said.err, "The quality check could not run (could not load its own code: ModuleNotFoundError), so it checked nothing.\n")

    def test_a_check_whose_code_does_not_parse_says_so_and_exits_0_for_a_stop_as_for_an_edit(self):
        (self.root / ".claude" / "hooks" / "hooklib" / "quality_decision.py").write_text("def (:\n", encoding="utf-8")
        for said in (self.edit(SERVER), self.stop()):
            self.assertEqual((said.code, said.out, said.err.count("\n")), (0, "", 1))
            self.assertIn("SyntaxError", said.err)


class WhatItWatches(Project):
    def test_the_folders_of_the_old_dashboard_are_not_watched_any_more(self):
        for relative in ("premarket/dashboard/app.py", "premarket/dashboard/views/morning.py", "tests/dashboard_rules/judge.py"):
            self.put(relative, BARE)
            self.assertEqual(self.edit(relative), Said(0, "", ""), relative)
        self.assertEqual((self.stop(), self.ran("node.log"), self.ran("check.log")), (Said(0, "", ""), [], []))

    def test_the_places_practice_was_moved_from_are_not_watched_any_more(self):
        """Its server became premarket/practice and its page practice-web: an edit where they used to be is no edit of theirs."""
        for relative in ("premarket/server/child.py", "premarket/webapp/src/practice/App.tsx"):
            self.put(relative, "import desk\n")
            self.assertEqual(self.edit(relative), Said(0, "", ""), relative)
        self.assertEqual((self.stop(), self.ran("node.log"), self.ran("check.log")), (Said(0, "", ""), [], []))

    def test_the_file_that_starts_the_app_and_the_screens_of_practice_are_watched_where_they_are_now(self):
        app = support.hooklib("quality_app")
        for relative in ("premarket/practice/child.py", "practice-web/src/practice/App.tsx", "practice-web/src/shared/lib/format.ts"):
            self.assertEqual(app.dashboard_path(str(support.REPO_ROOT / relative), None), relative, relative)
        # the two names the tree is checked against are the two the pattern holds
        self.assertEqual(app.dashboard_path(str(support.REPO_ROOT / app.PRACTICE_CHILD), None), app.PRACTICE_CHILD)
        self.assertEqual(app.dashboard_path(str(support.REPO_ROOT / (app.PRACTICE_SCREENS + "x.ts")), None), app.PRACTICE_SCREENS + "x.ts")

    def test_the_shared_library_and_practices_screens_are_still_type_checked_before_a_stop(self):
        for session, relative in (("shared", "practice-web/src/shared/lib/format.ts"), ("practice", "practice-web/src/practice/App.tsx")):
            self.put(relative, "export const a = 1\n")
            self.assertEqual(self.edit(relative, session=session), Said(0, "", ""), relative)        # no rule judges one file of them after an edit
            self.assertEqual(self.stop(session=session), Said(0, "", ""), relative)
        self.assertEqual((self.ran("node.log"), self.ran("check.log")), ([], ["--only types --lines 25"] * 2))

    @THE_APPS_PYTHON
    def test_a_python_file_of_the_server_that_no_rule_judges_alone_still_gets_the_shape_gate(self):
        relative = "app/backend/desk_dev/machine.py"
        self.put(relative, CLEAN)
        self.assertEqual(self.edit(relative), Said(0, "", ""))
        self.assertEqual(self.stop(), Said(0, "", ""))
        self.assertEqual(self.ran("check.log"), ["--only shape --lines 25"])


class ThePlacesItNamesAreInTheTree(unittest.TestCase):
    """A rule that names a file that is not there checks nothing and says nothing: each place the check looks at is still where the repo has it."""

    def test_every_file_and_folder_the_check_names_is_there(self):
        app, rules, gates = (support.hooklib(name) for name in ("quality_app", "quality_rules", "quality_gates"))
        folders = (rules.RULES_FOLDER, rules.FRONTEND, rules.SCRIPTS, app.PRACTICE_SCREENS, "app/backend")
        files = (rules.RULES_FILE, rules.LOADER, gates.CHECK_FILE, app.PRACTICE_CHILD)
        self.assertEqual([path for path in folders if not (support.REPO_ROOT / path).is_dir()], [])
        self.assertEqual([path for path in files if not (support.REPO_ROOT / path).is_file()], [])


class Wiring(unittest.TestCase):
    def hooks_of(self, event: str) -> list:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))["hooks"][event]

    def test_it_runs_after_each_edit_tool_and_gets_30_seconds(self):
        group, = self.hooks_of("PostToolUse")
        hook, = group["hooks"]
        self.assertEqual((group["matcher"], hook["type"], hook["timeout"], hook["command"]), ("Edit|Write|MultiEdit|NotebookEdit", "command", 30, COMMAND))

    def test_it_runs_when_the_agent_or_a_helper_is_about_to_stop_and_gets_120_seconds(self):
        stop, = [group for group in self.hooks_of("Stop") if group["hooks"][0]["command"] == COMMAND]
        helper, = self.hooks_of("SubagentStop")
        for group in (stop, helper):
            hook, = group["hooks"]
            self.assertEqual((group.get("matcher"), hook["type"], hook["timeout"], hook["command"]), (None, "command", 120, COMMAND))


if __name__ == "__main__":
    unittest.main()
