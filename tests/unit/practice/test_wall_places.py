"""The places that teach the agent, and the wall around each: memory/, feedback/, evals/reference/, a skill's schema.json and examples,
the judge's definition, the switch for the agent stage and the stop check. The agent writes none of them, at the keyboard or not, and
reads only memory/. The settings say the same, for the day the hook cannot start (the second wall)."""
from __future__ import annotations

import json
import unittest

import support
from guard_support import bash_rule_matches, decide, edit_rule_matches

SETTINGS = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
DENY = SETTINGS["permissions"]["deny"]
WRITING = ("Write", "Edit", "MultiEdit", "NotebookEdit")
# (a file in the place, why the agent is told it may not write it)
PLACES = (
    ("memory/practice.json", "Memory holds the open issues a person approved"),
    ("memory/another_day.json", "Memory holds the open issues a person approved"),
    ("feedback/practice/example-broker-rejected.json", "What the desk said of past drafts"),
    ("feedback/proposals/2026-11-30-escalation-draft.md", "What the desk said of past drafts"),
    ("evals/reference/practice.agent.json", "The reference answers of each day are the test of the agent"),
    ("evals/reference/worst_case_t2.agent.json", "The reference answers of each day are the test of the agent"),
    (".claude/agents/judge.md", "The judge's definition is a person's"),
    (".claude/skills/borrow-followup/schema.json", "A skill's output format and its examples are what the agent is held to"),
    (".claude/skills/premarket-run/schema.json", "A skill's output format and its examples are what the agent is held to"),
    (".claude/skills/escalation-draft/examples/ubs-and-jp-morgan-to-broker.json", "A skill's output format and its examples"),
    (".claude/skills/alerts-triage/SKILL.md", "is not on the list of files the agent may write"),
    ("config/flags.json", "Whether the agent stage runs at all is the desk's decision"),
    (".claude/hooks/stop.py", "is not on the list of files the agent may write"),
    ("examples/loop/memory/practice.json", "is not on the list of files the agent may write"),
)


class NoWriter(unittest.TestCase):
    def test_no_tool_writes_any_of_them_at_the_keyboard_or_with_nobody_watching(self):
        for relative, reason in PLACES:
            for tool in WRITING:
                for headless in (False, True):
                    key = {"notebook_path": relative} if tool == "NotebookEdit" else {"file_path": relative}
                    code, message = decide(tool, headless=headless, **key)
                    self.assertEqual(code, 2, (tool, relative, headless))
                    self.assertIn(reason, message, (tool, relative))

    def test_the_agents_own_files_are_still_its_own(self):
        for relative in ("runs/practice/findings.json", "runs/practice/readiness_pack.md", "runs/practice/drafts/Broker.md"):
            self.assertEqual(decide("Write", headless=True, file_path=relative)[0], 0, relative)
        for relative in ("runs/practice/drafts/Broker.marks.json", "runs/practice/agent_status.json", "runs/practice/evidence/prices-positions.json",
                         "runs/agent.log.jsonl"):
            self.assertEqual(decide("Write", file_path=relative)[0], 2, relative)            # the engine's and the judge's files

    def test_the_names_cannot_be_spelled_round_the_wall(self):
        for relative in ("MEMORY/practice.json", "Feedback/practice/x.json", "memory/../memory/practice.json", "./memory/practice.json",
                         "evals/Reference/practice.agent.json", ".CLAUDE/agents/judge.md", "config/FLAGS.json", "memory\\practice.json"):
            self.assertEqual(decide("Write", file_path=relative)[0], 2, relative)

    def test_a_shell_cannot_write_them_either(self):
        for command in ("echo x > memory/practice.json", "cp x config/flags.json", "python3 -c 'open(\"config/flags.json\",\"w\")'",
                        "sed -i s/true/false/ config/flags.json", "rm -r memory"):
            self.assertEqual(decide("Bash", command=command)[0], 2, command)


class OnlyMemoryIsRead(unittest.TestCase):
    def test_approved_memory_is_read_and_so_is_what_a_skill_and_the_judge_and_the_switch_say(self):
        for relative in ("memory/practice.json", ".claude/skills/borrow-followup/schema.json", ".claude/skills/borrow-followup/SKILL.md",
                         ".claude/skills/borrow-followup/examples/ubs-no-answer.json", ".claude/agents/judge.md", "config/flags.json",
                         "evals/rubric.json"):
            self.assertEqual(decide("Read", file_path=relative)[0], 0, relative)
        self.assertEqual(decide("Glob", pattern="memory/*.json")[0], 0)
        self.assertEqual(decide("Grep", pattern="UBS", path="memory")[0], 0)

    def test_the_feedback_the_reference_answers_and_the_pristine_copies_are_not_read_by_any_tool(self):
        for relative in ("feedback/practice/example-broker-rejected.json", "feedback/proposals/2026-11-30-escalation-draft.md",
                         "evals/reference/practice.agent.json", "evals/reference/sample_day.agent.json", "examples/loop/feedback/practice/x.json",
                         "Feedback/practice/x.json", "EVALS/REFERENCE/practice.agent.json", "evals/rubric.json/../reference/practice.agent.json"):
            self.assertEqual(decide("Read", file_path=relative)[0], 2, relative)
        for tool in ("Grep", "Glob"):
            for path in ("feedback", "feedback/practice", "evals/reference", "examples/loop"):
                self.assertEqual(decide(tool, pattern="*", path=path)[0], 2, (tool, path))
        self.assertEqual(decide("Glob", pattern="feedback/**/*.json")[0], 2)
        self.assertEqual(decide("Glob", pattern="evals/reference/*")[0], 2)
        self.assertEqual(decide("Grep", pattern="x", glob="feedback/**")[0], 2)
        self.assertEqual(decide("Glob", pattern="evals/*/practice.agent.json")[0], 2)

    def test_the_refusal_says_why_and_leaves_the_other_evals_alone(self):
        code, message = decide("Read", file_path="evals/reference/practice.agent.json")
        self.assertIn("holds answers", message)
        self.assertEqual(decide("Read", file_path="evals/rubric.json")[0], 0)


class TheSecondWall(unittest.TestCase):
    """.claude/settings.json refuses the same, so that the day the hook cannot start (no python3) the rules still stand."""

    def test_every_place_has_an_edit_rule_and_the_read_rules_are_there(self):
        for relative, _ in PLACES:
            self.assertTrue(any(edit_rule_matches(rule, relative) for rule in DENY if rule.startswith("Edit(")), relative)
        for rule in ("Read(/feedback/**)", "Read(/evals/reference/**)", "Read(/examples/loop/**)", "Read(/evals/golden/**)"):
            self.assertIn(rule, DENY)
        for rule in ("Edit(/memory/**)", "Edit(/feedback/**)", "Edit(/config/**)", "Edit(/evals/**)", "Edit(/.claude/hooks/**)",
                     "Edit(/.claude/agents/judge.md)", "Edit(/.claude/skills/*/schema.json)", "Edit(/.claude/skills/*/examples/**)"):
            self.assertIn(rule, DENY)
        self.assertNotIn("Read(/memory/**)", DENY)

    def test_the_agent_may_still_write_the_helpers_and_the_chiefs_skill_in_the_keyboard_build(self):
        for relative in (".claude/skills/premarket-run/SKILL.md", ".claude/agents/prices-positions.md", "runs/practice/findings.json"):
            self.assertFalse(any(edit_rule_matches(rule, relative) for rule in DENY if rule.startswith("Edit(")), relative)

    def test_the_copy_of_the_settings_the_workshop_puts_back_says_the_same_about_the_stage(self):
        live = (support.REPO_ROOT / ".claude" / "settings.json").read_bytes()
        self.assertEqual(live, (support.REPO_ROOT / "workshop/start/.claude/settings.json").read_bytes())

    def test_nothing_that_a_person_runs_to_set_the_switch_is_open_to_the_agent(self):
        for command in ("./pm set agent_enabled false --by Ana", "python3 -m premarket set agent_enabled false --by Ana"):
            self.assertTrue(any(bash_rule_matches(rule, command) for rule in DENY if rule.startswith("Bash(")), command)


class TheHistoryIsWalledOff(unittest.TestCase):
    """history/ (the folder config/history.json names) holds the history database and its sealed files, and may hold what the desk said of
    past drafts (KEEP_FEEDBACK_TEXT in premarket/ledger/sources.py). The agent reads none of it and writes none of it, at the keyboard or
    not, and the settings say the same."""

    DATABASE = "history/history.db"
    SEALED = "history/sealed/0000000001-0000000020.jsonl"

    def test_no_tool_reads_or_searches_the_history_database_or_its_sealed_files(self):
        for headless in (False, True):
            for tool, tool_input in (("Read", {"file_path": self.DATABASE}), ("Read", {"file_path": self.SEALED}),
                                     ("Read", {"file_path": "History/HISTORY.db"}), ("Read", {"file_path": "inputs/../history/history.db"}),
                                     ("Grep", {"pattern": "x", "path": self.DATABASE}), ("Grep", {"pattern": "x", "path": "history"}),
                                     ("Grep", {"pattern": "x", "glob": self.DATABASE}),
                                     ("Glob", {"pattern": self.DATABASE}), ("Glob", {"pattern": "*", "path": "history"})):
                self.assertEqual(decide(tool, headless=headless, **tool_input)[0], 2, (tool, tool_input, headless))
        self.assertEqual(decide("Read", helper=True, file_path=self.DATABASE)[0], 2)

    def test_a_shell_reads_and_writes_none_of_it(self):
        for command in ("cat history/history.db", "sqlite3 history/history.db .dump", "echo x > history/history.db"):
            for headless in (False, True):
                self.assertEqual(decide("Bash", headless=headless, command=command)[0], 2, command)

    def test_no_tool_writes_it(self):
        for relative in (self.DATABASE, self.SEALED, "History/new.db"):
            for tool in WRITING:
                for headless in (False, True):
                    key = {"notebook_path": relative} if tool == "NotebookEdit" else {"file_path": relative}
                    code, message = decide(tool, headless=headless, **key)
                    self.assertEqual(code, 2, (tool, relative, headless))
                    self.assertIn("is not on the list of files the agent may write", message)

    def test_the_settings_refuse_a_read_of_it_at_any_depth_and_an_edit_of_it(self):
        for name in (".claude/settings.json", "workshop/start/.claude/settings.json"):
            deny = json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))["permissions"]["deny"]
            for rule in ("Read(/history/**)", "Read(**/history/**)", "Edit(/history/**)"):
                self.assertIn(rule, deny, "%s lacks %s" % (name, rule))
            for relative in (self.DATABASE, self.SEALED):
                self.assertTrue(any(edit_rule_matches(rule, relative) for rule in deny if rule.startswith("Edit(")), (name, relative))


if __name__ == "__main__":
    unittest.main()
