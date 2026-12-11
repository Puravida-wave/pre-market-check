"""`./pm skill accept|versions`: the short command builds the real command and needs a person's name, and the guard keeps the agent from
running it or from writing the record by hand. The guard is loaded from its own file and only asked: nothing here changes it."""
from __future__ import annotations

import contextlib
import io
import json
import os
import unittest
from unittest import mock

import support
from premarket.cli import shortcuts
from premarket.cli.shortcuts import UsageError, plan_for
from premarket.core.textutil import PM

PROPOSAL = "feedback/proposals/2026-12-10-borrow-followup.md"
ACCEPT = ["accept", "borrow-followup", "--because", PROPOSAL, "--by", "Ana Silva"]


class TheShortCommand(unittest.TestCase):
    def test_accept_is_the_real_command_with_the_skill_the_proposal_and_the_name(self):
        (command,) = plan_for("skill", ACCEPT).commands()
        self.assertEqual(command.words, ["skill", "accept", "borrow-followup", "--because", PROPOSAL, "--by", "Ana Silva"])
        self.assertEqual(command.shown(), 'python3 -m premarket skill accept borrow-followup --because %s --by "Ana Silva"' % PROPOSAL)

    def test_versions_is_the_real_command_with_or_without_a_skill(self):
        self.assertEqual(plan_for("skill", ["versions"]).shown(), ["python3 -m premarket skill versions"])
        self.assertEqual(plan_for("skill", ["versions", "borrow-followup"]).shown(), ["python3 -m premarket skill versions borrow-followup"])

    def test_no_name_means_no_command_and_the_word_name_is_not_a_name(self):
        without = [word for word in ACCEPT if word not in ("--by", "Ana Silva")]
        for rest in (without, without + ["--by", " "], without + ["--by", ""]):
            with self.subTest(rest=rest):
                with self.assertRaises(UsageError) as stopped:
                    plan_for("skill", rest)
                self.assertIn("Nothing was recorded", str(stopped.exception))
        for placeholder in ("NAME", "name", "<name>", "Your Name", "your_name"):
            with self.subTest(placeholder=placeholder):
                with self.assertRaises(UsageError):
                    plan_for("skill", without + ["--by", placeholder])

    def test_accept_needs_a_skill_and_a_proposal(self):
        for rest in (["accept", "--because", PROPOSAL, "--by", "Ana"], ["accept", "borrow-followup", "--by", "Ana"],
                     ["accept", "borrow-followup", "--because", " ", "--by", "Ana"], ["accept", "-x", "--because", PROPOSAL, "--by", "Ana"],
                     ["accept", "borrow-followup", "--because", "--by", "Ana"]):
            with self.subTest(rest=rest):
                with self.assertRaises(UsageError):
                    plan_for("skill", rest)

    def test_what_to_do_must_be_said_and_versions_takes_no_decision(self):
        for rest in ([], ["approve"], ["versions", "--by", "Ana"], ["versions", "--because", PROPOSAL], ["versions", "a", "b"]):
            with self.subTest(rest=rest):
                with self.assertRaises(UsageError):
                    plan_for("skill", rest)

    def test_it_is_in_the_menu_under_a_person_decides_and_help_shows_the_full_command(self):
        self.assertIn("skill", dict(shortcuts.GROUPS)["A person decides"])
        self.assertIn("skill accept|versions ...", shortcuts.menu_text())
        text = shortcuts.help_text("skill")
        self.assertIn("%s skill accept|versions ..." % PM, text)
        self.assertIn("python3 -m premarket skill accept borrow-followup --because %s" % PROPOSAL, text)
        self.assertNotIn("!", text)
        self.assertNotIn(chr(0x2014), text)

    def test_the_short_command_runs_the_real_one_and_stops_at_its_exit_code(self):
        asked = []

        def runner(command, root):
            asked.append(command.shown())
            return 2

        self.assertEqual(support.capture(shortcuts.main, ["skill"] + ACCEPT, runner=runner)[0], 2)
        self.assertEqual(asked, ['python3 -m premarket skill accept borrow-followup --because %s --by "Ana Silva"' % PROPOSAL])


class TheAgentCannotRunIt(unittest.TestCase):
    """The guard allows an exact list of engine commands, and `skill` is not on it. It is asked here as the hook asks itself: the same
    `check` the hook's main runs, with the log of what it is asked switched off."""

    COMMANDS = ("python3 -m premarket skill accept borrow-followup --because %s --by Ana" % PROPOSAL,
                "python -m premarket skill accept borrow-followup --because %s --by Ana" % PROPOSAL,
                "./pm skill accept borrow-followup --because %s --by Ana" % PROPOSAL,
                "python3 -m premarket skill versions", "python3 -m premarket skill versions borrow-followup",
                "python3 -m premarket skill accept borrow-followup --because %s --by Ana --root /tmp/x" % PROPOSAL)

    def setUp(self):
        self.guard = support.load_guard()
        patch = mock.patch.dict(os.environ, {"PREMARKET_ACTIVITY": "off", "CLAUDE_PROJECT_DIR": str(support.REPO_ROOT)})
        patch.start()
        self.addCleanup(patch.stop)
        os.environ.pop("PREMARKET_HEADLESS", None)       # a suite the agent runs itself is headless: this test asks as a person's session

    def ask(self, tool, **tool_input):
        """(exit code, what the guard said on the error stream) for one call. (0, "") when the guard lets it on to the permission rules."""
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            try:
                self.guard.check({"tool_name": tool, "tool_input": tool_input})
            except SystemExit as stopped:
                return stopped.code, said.getvalue()
        return 0, said.getvalue()

    def test_the_command_that_accepts_a_skill_is_not_on_the_guards_list_of_commands(self):
        for command in self.COMMANDS:
            with self.subTest(command=command):
                self.assertIsNone(self.guard.ALLOWED_SHELL.fullmatch(command))

    def test_the_guard_refuses_each_spelling_of_it_and_says_only_the_engine_commands_may_run(self):
        for command in self.COMMANDS:
            with self.subTest(command=command):
                code, said = self.ask("Bash", command=command)
                self.assertEqual(code, 2)
                self.assertIn("Blocked by the guard hook: only the engine commands may run", said)

    def test_the_commands_the_agent_does_run_still_pass_so_the_refusal_is_about_skill_and_nothing_wider(self):
        for command in ("python3 -m premarket run practice", "python3 -m premarket cite practice", "python3 -m premarket checks"):
            with self.subTest(command=command):
                self.assertEqual(self.ask("Bash", command=command), (0, ""))

    def test_the_agent_cannot_write_the_record_by_hand_either(self):
        path = str(support.REPO_ROOT / "runs" / "skill_versions.jsonl")
        for tool in ("Write", "Edit"):
            with self.subTest(tool=tool):
                code, said = self.ask(tool, file_path=path, content=json.dumps({"skill": "x"}), old_string="", new_string="x")
                self.assertEqual(code, 2)
                self.assertIn("inside runs/ the agent writes only findings.json, readiness_pack.md and drafts/<owner>.md", said)


if __name__ == "__main__":
    unittest.main()
