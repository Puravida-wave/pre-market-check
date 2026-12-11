"""The settings are a second wall. Claude Code treats a hook that fails to start (no python3 on the PATH) as a hook that said nothing. The permission
rules in .claude/settings.json are the wall then, so they must refuse by themselves what the hook refuses. What every test of the guard asks through is in
tests/guard_support.py."""
from __future__ import annotations

import json
import unittest

import support
from guard_support import bash_rule_matches, decide, edit_rule_matches

LIVE_SETTINGS = support.REPO_ROOT / ".claude" / "settings.json"


class TheSettingsAreASecondWall(unittest.TestCase):
    """Claude Code treats a hook that fails to start (no python3 on the PATH) as a hook that said nothing. The permission
    rules in .claude/settings.json are the wall then, so they must refuse by themselves what the hook refuses.

    The rules are read from the settings in use, which are the ones `lab workshop` puts in place."""

    SETTINGS = json.loads(LIVE_SETTINGS.read_text(encoding="utf-8"))["permissions"]
    DENY_BASH = [rule for rule in SETTINGS["deny"] if rule.startswith("Bash(")]
    DENY_EDIT = [rule for rule in SETTINGS["deny"] if rule.startswith("Edit(")]
    PERSON_ONLY = ("approve practice Broker.md --by Ana", "confirm practice 3:UBS --by Ana", "set borrow.min_approval_ratio 0.5 --by Ana",
                   "schedule start", "export practice --json", "score practice", "judge practice", "judge label practice Broker.md x pass",
                   "path practice", "app --port 8766", "lab example practice", "lab workshop --yes", "lab solve 3")
    THE_SKILL_RUNS = ("python3 -m premarket steps", "python3 -m premarket checks",
                      "python3 -m premarket run practice", "python3 -m premarket run practice --until 3 --phase post-open",
                      "python3 -m premarket cite practice", "python3 -m premarket recheck practice",
                      "python3 -m premarket recheck worst_case worst_case_t2", "python3 -m premarket naive practice",
                      "python3 -m premarket usage", "python3 -m premarket handover",
                      "python3 -m unittest discover -s tests -p test_borrow_rule.py", "python3 -m unittest discover -s tests")

    def denied(self, command):
        return any(bash_rule_matches(rule, command) for rule in self.DENY_BASH)

    @staticmethod
    def example_path(rule):
        """A file a rule names, so the hook can be asked about it: Edit(/runs/*/approvals.json) is runs/x/approvals.json."""
        return rule[rule.index("(") + 1:-1].lstrip("/").replace("**", "x").replace("*", "x")

    DENY_READ = [rule for rule in SETTINGS["deny"] if rule.startswith("Read(")]

    def test_the_hook_refuses_a_file_of_every_edit_rule_the_settings_deny_to_every_writing_tool(self):
        for rule in self.DENY_EDIT:
            for tool in ("Write", "Edit", "MultiEdit"):
                self.assertEqual(decide(tool, file_path=self.example_path(rule))[0], 2, (tool, rule))

    def test_the_hook_refuses_to_read_a_file_of_every_read_rule_the_settings_deny(self):
        for rule in self.DENY_READ:
            self.assertEqual(decide("Read", file_path=self.example_path(rule))[0], 2, rule)

    def test_every_command_only_a_person_runs_is_denied_in_both_spellings_of_python(self):
        for command in self.PERSON_ONLY:
            for python in ("python", "python3"):
                self.assertTrue(self.denied("%s -m premarket %s" % (python, command)), (python, command))
        for command in ("./pm approve Broker.md --by Ana", "./pm set borrow.min_approval_ratio 0.5 --by Ana", "./pm schedule show",
                        "./pm run practice", "./pm"):
            self.assertTrue(self.denied(command), command)

    def test_nothing_the_skill_runs_is_denied(self):
        for command in self.THE_SKILL_RUNS:
            self.assertFalse(self.denied(command), command)
            self.assertTrue(any(bash_rule_matches(rule, command) for rule in self.SETTINGS["allow"] if rule.startswith("Bash(")), command)

    def test_the_hook_refuses_every_command_the_settings_deny_and_says_why_before_the_rules_are_looked_at(self):
        # A PreToolUse hook that exits 2 stops the call before any permission rule is evaluated, so with python3 present
        # the block, and its line in the activity log, always come from the hook, in the desk's words.
        for rule in self.DENY_BASH:
            command = rule[len("Bash("):-len(" *)")] + " practice"
            code, message = decide("Bash", command=command)
            self.assertEqual(code, 2, command)
            self.assertIn("Blocked by the guard hook", message)

    def test_the_files_nobody_but_a_person_changes_are_denied_to_every_editing_tool(self):
        for relative in ("config/thresholds.json", "config/routing.json", "config/schedule.json", "inputs/practice/alerts_check.csv",
                         "inputs/practice/context/handover.md", "evals/golden/practice.agent.json", "runs/practice/approvals.json",
                         "runs/practice/confirmations.json", "runs/practice/confirmations.json.tmp", "CLAUDE.md",
                         ".claude/settings.json", ".claude/hooks/guard.py", "workflow.json", "workshop/workshop.json",
                         "workshop/start/CLAUDE.md", "workshop/finished/chapter-3/tests/test_borrow_rule.py"):
            self.assertTrue(any(edit_rule_matches(rule, relative) for rule in self.DENY_EDIT), relative)
            for tool in ("Write", "Edit", "MultiEdit"):
                self.assertEqual(decide(tool, file_path=relative)[0], 2, (tool, relative))

    def test_nothing_the_agent_writes_is_denied(self):
        for relative in ("runs/practice/findings.json", "runs/practice/readiness_pack.md", "runs/practice/drafts/Platform Support.md",
                         "premarket/checks/check_03_borrow.py", "tests/test_borrow_rule.py", ".claude/skills/premarket-run/SKILL.md",
                         ".claude/agents/prices-positions.md"):
            self.assertFalse(any(edit_rule_matches(rule, relative) for rule in self.DENY_EDIT), relative)

    def test_the_settings_the_workshop_puts_in_place_are_the_settings_in_use_so_the_reset_opens_no_door(self):
        self.assertEqual(LIVE_SETTINGS.read_bytes(), (support.REPO_ROOT / "workshop/start/.claude/settings.json").read_bytes())

    def test_the_wall_follows_the_files_to_the_workshop_folder(self):
        for rule in ("Edit(/workshop/**)", "Read(/workshop/finished/**)"):
            self.assertIn(rule, self.SETTINGS["deny"])
        for rule in self.SETTINGS["deny"]:
            self.assertNotIn("/parts", rule)

    def test_every_command_the_settings_deny_is_a_command_that_exists(self):
        # No rule is kept for a command that has been removed: it would only say that the command is still there.
        for rule in self.DENY_BASH:
            words = rule[len("Bash("):-len(" *)")].split()
            if words[0] == "./pm":
                continue
            asked = words[3:]            # python3 -m premarket <command> [<action>]
            self.assertEqual(support.run_cli(*asked, "--help")[0], 0, rule)


if __name__ == "__main__":
    unittest.main()
