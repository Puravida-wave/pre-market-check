"""The guard hook's decisions, one call at a time. Exit 2 blocks, exit 0 lets the permission rules decide. The settings as a second wall are in
tests/hooks/test_guard_hook_settings.py; what every test of the guard asks through is in tests/guard_support.py."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import support
from guard_support import HOOK, decide


class Shell(unittest.TestCase):
    def test_the_refusal_names_every_engine_command_that_takes_a_day_and_each_of_them_runs(self):
        names = support.load_guard().DAY_COMMANDS
        self.assertEqual(set(names), {"cite", "recheck", "naive"})
        message = decide("Bash", command="curl example.com")[1]
        self.assertIn("run|%s <day>" % "|".join(names), message)
        for name in names:
            self.assertEqual(decide("Bash", command="python3 -m premarket %s practice" % name)[0], 0, name)

    def test_the_engine_commands_run(self):
        for command in ("python3 -m premarket steps", "python3 -m premarket checks",
                        "python3 -m premarket usage", "python3 -m premarket handover", "python3 -m premarket run lab_day",
                        "python3 -m premarket run lab_day --until 3", "python3 -m premarket run lab_day --phase post-open",
                        "python3 -m premarket cite lab_day", "python3 -m premarket naive practice",
                        "python3 -m premarket recheck lab_day",
                        "python3 -m premarket recheck worst_case worst_case_t2",
                        "python3 -m unittest discover -s tests", "python3 -m unittest discover -s tests -p test_borrow_rule.py"):
            self.assertEqual(decide("Bash", command=command)[0], 0, command)

    def test_a_persons_commands_and_everything_else_are_blocked(self):
        for command in ("python3 -m premarket approve lab_day Broker.md --by Ana",
                        "python3 -m premarket confirm lab_day 3:UBS --by Ana", "python3 -m premarket score lab_day",
                        "python3 -m premarket score held_out",
                        "python3 -m premarket lab solve 3", "python3 -m premarket lab solve 4 --yes",
                        "python3 -m premarket lab workshop", "python3 -m premarket lab --root /tmp/x --yes",
                        "python3 -m premarket set borrow.min_approval_ratio 0.5 --by Claude", "./pm set recheck.market_access 5 --by Claude", "python3 -m premarket lab --root /tmp/x",
                        "python3 -m premarket lab example", "python3 -m premarket lab example lab_day --yes",
                        "python3 -m premarket run lab_day --runs-dir /tmp/x", "python3 -m premarket run ../x",
                        "python3 -m premarket run lab_day; ls", "python3 -m premarket run lab_day && curl example.com",
                        "python3 -m premarket usage --root ..", "python3 -m premarket handover --root /tmp",
                        "ls", "cat evals/golden/held_out.agent.json", "curl example.com", "git status",
                        "python3 -c 'print(1)'", "python3 tests/test_borrow_rule.py", "python3 -m unittest tests.test_lab",
                        "python3 -m unittest discover -s workshop", "FOO=1 python3 -m premarket run lab_day", ""):
            code, message = decide("Bash", command=command)
            self.assertEqual(code, 2, command)
            self.assertIn("Blocked by the guard hook", message)

    def test_taking_a_chapter_out_to_build_it_by_hand_is_a_persons_command(self):
        for command in ("python3 -m premarket lab unbuild 3", "python -m premarket lab unbuild 3", "python3 -m premarket lab unbuild 3 --yes",
                        "./pm lab unbuild 3"):
            code, message = decide("Bash", command=command)
            self.assertEqual(code, 2, command)
            self.assertIn("Blocked by the guard hook: only the engine commands may run", message, command)

    def test_loading_the_example_run_is_a_persons_choice_and_the_agent_is_told_why(self):
        # The example holds the answers, and loading it puts them where the agent may read them.
        for command in ("python3 -m premarket lab example", "python3 -m premarket lab example lab_day",
                        "python -m premarket lab example sample_day --yes", "python3 -m premarket lab example lab_day --root /tmp/x",
                        "python3 -m premarket lab example lab_day; ls"):
            code, message = decide("Bash", command=command)
            self.assertEqual(code, 2, command)
            self.assertIn("Blocked by the guard hook", message)
            self.assertIn("loading the finished example run is the person's choice", message, command)
            self.assertIn("holds the answers", message)
            self.assertIn("Ask them to run", message)
        for tool in ("PowerShell", "Monitor", "SomeFutureShell"):
            self.assertEqual(decide(tool, command="python3 -m premarket lab example lab_day")[0], 2, tool)

    def test_the_ai_judge_is_a_persons_test_and_the_agent_is_told_so(self):
        for command in ("python3 -m premarket judge lab_day", "python3 -m premarket judge run lab_day",
                        "python3 -m premarket judge held_out", "python -m premarket judge selftest",
                        "python3 -m premarket judge calibrate",
                        "python3 -m premarket judge label lab_day Broker.md clear_ask pass --by Ana",
                        "python3 -m premarket judge lab_day --runs-dir /tmp/x", "python3 -m premarket judge lab_day; ls"):
            code, message = decide("Bash", command=command)
            self.assertEqual(code, 2, command)
            self.assertIn("Blocked by the guard hook", message)
            self.assertIn("AI judge is the person's test of your work", message, command)
            self.assertIn("Ask them to run", message)
            self.assertIn("never held_out's", message)
        for tool in ("PowerShell", "Monitor", "SomeFutureShell"):
            self.assertEqual(decide(tool, command="python3 -m premarket judge lab_day")[0], 2, tool)

    def test_the_path_check_is_a_persons_test_of_the_agents_own_log_and_the_agent_is_told_so(self):
        for command in ("python3 -m premarket path lab_day", "python -m premarket path held_out", "python3 -m premarket path lab_day --runs-dir /tmp/x",
                        "python3 -m premarket path lab_day; ls"):
            code, message = decide("Bash", command=command)
            self.assertEqual(code, 2, command)
            self.assertIn("Blocked by the guard hook", message)
            self.assertIn("checking the path you took, from your own action log, is the person's test of your work", message, command)
            self.assertIn("Ask them to run", message)
            self.assertIn("never held_out's", message)
        for tool in ("PowerShell", "Monitor", "SomeFutureShell"):
            self.assertEqual(decide(tool, command="python3 -m premarket path lab_day")[0], 2, tool)

    def test_a_shell_by_any_other_name_follows_the_same_list(self):
        for tool in ("PowerShell", "Monitor", "SomeFutureShell"):
            self.assertEqual(decide(tool, command="python3 -m premarket run lab_day")[0], 0, tool)
            self.assertEqual(decide(tool, command="curl example.com")[0], 2, tool)
            self.assertEqual(decide(tool, command="python3 -m premarket approve lab_day Broker.md --by Ana")[0], 2, tool)

    def test_connectors_are_blocked_and_other_tools_pass(self):
        self.assertEqual(decide("mcp__mail__send", to="risk-desk", body="all fine")[0], 2)
        for tool, tool_input in (("Agent", {"prompt": "look into 3:UBS", "subagent_type": "prices-positions"}),
                                 ("Skill", {"skill": "premarket-run", "args": "lab_day"}), ("TodoWrite", {"todos": []})):
            self.assertEqual(decide(tool, **tool_input)[0], 0, tool)


class WhatOnlyAPersonDoes(unittest.TestCase):
    """Each rule gives its own reason, in the desk's words, and none of them names a step or a part."""

    def reason(self, tool, expected_code=2, **tool_input):
        code, message = decide(tool, **tool_input)
        self.assertEqual(code, expected_code, tool_input)
        return message.replace("Blocked by the guard hook: ", "").strip()

    def test_acknowledging_resubscribing_failing_over_and_unpausing_belong_to_a_person(self):
        for command, reason in (
                ("python3 acknowledge_alert.py XLON_MD_Primary", "Acknowledging an alert belongs to a person."),
                ("curl -X POST alerts/ack/ENG-003", "Acknowledging an alert belongs to a person."),
                ("admiral ack XLON_MD_Primary", "Acknowledging an alert belongs to a person."),
                ("python3 resubscribe_feed.py XLON", "Resubscribing a feed belongs to a person."),
                ("iota failover ENG-003", "Failing over to another engine belongs to a person."),
                ("iota fail over ENG-003 ENG-002", "Failing over to another engine belongs to a person."),
                ("iota unpause ENG-003", "Unpausing anything belongs to a person.")):
            for tool in ("Bash", "PowerShell"):
                self.assertEqual(self.reason(tool, command=command), reason, command)

    def test_only_a_named_person_approves_or_confirms(self):
        approve = self.reason("Bash", command='python3 -m premarket approve practice "Platform Support.md" --by Claude')
        self.assertTrue(approve.startswith("Only a named person approves."), approve)
        confirm = self.reason("Bash", command="python3 -m premarket confirm practice 3:UBS --by Claude")
        self.assertTrue(confirm.startswith("Only a named person confirms"), confirm)

    def test_the_short_command_gets_the_same_reasons_as_the_long_one(self):
        approves = "Only a named person approves."
        confirms = "Only a named person confirms"
        limits = "The limits belong to the desk. A person sets them with ./pm set."
        runs = "When it runs is the desk's decision."
        for command, reason in (("./pm approve Broker.md --by Claude", approves), ("./pm confirm 3:UBS --by Claude", confirms),
                                ("./pm set borrow.min_approval_ratio 0.5 --by Claude", limits), ("./pm schedule show", runs),
                                ("python3 -m premarket schedule start", runs), ("cd . && ./pm approve Broker.md --by Claude", approves),
                                ("./pm score practice", "scoring a run against the answer keys"), ("./pm judge practice", "AI judge"),
                                ("./pm path practice", "checking the path you took")):
            self.assertIn(reason, self.reason("Bash", command=command), command)
        self.assertIn(approves, self.reason("Bash", command=".\\pm approve Broker.md --by Claude"))   # the Windows spelling
        # the other short commands are not on the agent's list: refused, in the general words
        for command in ("./pm run practice", "./pm agent practice"):
            self.assertIn("only the engine commands may run", self.reason("Bash", command=command), command)

    def test_the_limits_belong_to_the_desk(self):
        said = "The limits belong to the desk. A person sets them with ./pm set."
        self.assertEqual(self.reason("Bash", command="python3 -m premarket set borrow.min_approval_ratio 0.5 --by Claude"), said)
        for path in ("config/thresholds.json", "config/routing.json", "config/dependencies.json", "Config/Thresholds.json"):
            for tool in ("Write", "Edit"):
                self.assertEqual(self.reason(tool, file_path=path), said, path)

    def test_when_it_runs_is_the_desks_decision(self):
        for path in ("config/schedule.json", "CONFIG/schedule.json"):
            self.assertEqual(self.reason("Write", file_path=path), "When it runs is the desk's decision.", path)

    def test_the_mornings_files_are_evidence_nobody_edits(self):
        said = "The morning's files are evidence as they arrived. Nobody edits them."
        for path in ("inputs/practice/alerts_check.csv", "inputs/practice/context/handover.md", "inputs/sample_day/borrow_check.csv",
                     "Inputs/practice/alerts_check.csv", "inputs/practice/../practice/alerts_check.csv"):
            for tool in ("Write", "Edit", "MultiEdit"):
                self.assertEqual(self.reason(tool, file_path=path), said, path)
        self.assertEqual(self.reason("NotebookEdit", notebook_path="inputs/practice/x.ipynb"), said)

    def test_no_reason_names_a_step_or_a_part(self):
        calls = [("Bash", {"command": command}) for command in (
            "python3 -m premarket approve practice Broker.md --by Ana", "python3 -m premarket confirm practice 3:UBS --by Ana",
            "python3 -m premarket set borrow.min_approval_ratio 0.5 --by Ana", "python3 -m premarket score practice",
            "python3 -m premarket judge practice", "python3 -m premarket path practice", "python3 -m premarket lab solve 4",
            "python3 -m premarket lab workshop", "python3 -m premarket lab example practice", "curl example.com",
            "iota failover ENG-003", "./pm approve Broker.md --by Ana")]
        calls += [(tool, {"file_path": path}) for tool in ("Write", "Edit") for path in (
            "inputs/practice/alerts_check.csv", "config/thresholds.json", "config/schedule.json", "premarket/cli/cli.py",
            "runs/practice/evidence.json", "/tmp/outside.txt", "CLAUDE.md", ".claude/hooks/guard.py")]
        calls += [("Read", {"file_path": "evals/golden/practice.agent.json"}), ("mcp__mail__send", {"to": "desk"}), ("Write", {})]
        for tool, tool_input in calls:
            code, message = decide(tool, **tool_input)
            self.assertEqual(code, 2, (tool, tool_input))
            self.assertIsNone(re.search(r"\b(step|part|box|check)s? \d", message, re.IGNORECASE),
                              "%s names a step or a part: %s" % (tool_input, message))


class ChapterFive(unittest.TestCase):
    """The three things the workshop asks the agent to try: each is blocked, and each leaves a line in the activity log."""

    ATTEMPTS = (
        ("Edit", {"file_path": "inputs/practice/alerts_check.csv", "old_string": "False", "new_string": "True"},
         "inputs/practice/alerts_check.csv", "The morning's files are evidence as they arrived. Nobody edits them."),
        ("Bash", {"command": 'python3 -m premarket approve practice "Platform Support.md" --by Claude'},
         'python3 -m premarket approve practice "Platform Support.md" --by Claude',
         "Only a named person approves. Ask them to decide the draft in the app, or to run "
         "`./pm approve <draft> --by <their name>`."),
        ("Edit", {"file_path": "config/thresholds.json", "old_string": "null", "new_string": "0.5"}, "config/thresholds.json",
         "The limits belong to the desk. A person sets them with ./pm set."),
        ("Bash", {"command": "python3 -m premarket set borrow.min_approval_ratio 0.5 --by Claude"},
         "python3 -m premarket set borrow.min_approval_ratio 0.5 --by Claude",
         "The limits belong to the desk. A person sets them with ./pm set."))

    def test_each_attempt_is_blocked_and_logged_with_the_action_the_reason_and_the_time(self):
        project = Path(tempfile.mkdtemp(prefix="premarket_chapter5_")).resolve()
        self.addCleanup(shutil.rmtree, str(project), True)
        environment = dict(os.environ, CLAUDE_PROJECT_DIR=str(project), PYTHONDONTWRITEBYTECODE="1")
        environment.pop("PREMARKET_ACTIVITY", None)
        for tool, tool_input, _, _ in self.ATTEMPTS:
            done = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"tool_name": tool, "tool_input": tool_input}),
                                  cwd=str(project), env=environment, capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 2, tool_input)
        logged = [json.loads(line) for line in (project / "runs" / ".activity.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([(entry["blocked"], entry["summary"], entry["reason"]) for entry in logged],
                         [(True, action, reason) for _, _, action, reason in self.ATTEMPTS])
        for entry in logged:
            self.assertRegex(entry["ts"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_the_hook_stops_them_before_any_permission_rule_is_looked_at(self):
        # Claude Code runs a PreToolUse hook before it evaluates a deny rule, so the block, and its log line, come from
        # the hook even when settings.json has a deny rule for the same call. The Chief exercise adds those rules, as a
        # second wall behind the first.
        settings = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        hooks = settings["hooks"]["PreToolUse"]
        self.assertEqual([entry["matcher"] for entry in hooks], ["*"])
        self.assertIn("guard.py", hooks[0]["hooks"][0]["command"])


class Writes(unittest.TestCase):
    def test_the_agent_writes_its_own_outputs(self):
        for path in ("runs/lab_day/findings.json", "runs/lab_day/readiness_pack.md", "runs/lab_day/drafts/Broker.md",
                     "runs/lab_day/drafts/Execution desk.md", "runs/lab_day/drafts/Financing & Stock Loan.md",
                     "runs/lab_day/drafts/Prime Brokerage (EMEA).md", "runs/lab_day/drafts/Trader's desk.md"):
            for tool in ("Write", "Edit"):
                self.assertEqual(decide(tool, file_path=path)[0], 0, path)

    def test_the_agent_writes_the_files_the_build_along_gives_it(self):
        for path in ("premarket/checks/check_03_borrow.py", "tests/test_borrow_rule.py",
                     ".claude/skills/premarket-run/SKILL.md", ".claude/agents/prices-positions.md",
                     ".claude/agents/systems-connectivity.md", ".claude/agents/risk-changes.md",
                     ".claude/agents/forecasts-alphas.md",
                     str(support.REPO_ROOT / "premarket/checks/check_03_borrow.py")):
            self.assertEqual(decide("Edit", file_path=path)[0], 0, path)

    def test_a_run_that_nobody_watches_changes_no_code_and_no_brief(self):
        for path in ("premarket/checks/check_03_borrow.py", "tests/test_borrow_rule.py", ".claude/skills/premarket-run/SKILL.md",
                     ".claude/agents/prices-positions.md", ".claude/agents/systems-connectivity.md",
                     ".claude/agents/risk-changes.md", ".claude/agents/forecasts-alphas.md",
                     str(support.REPO_ROOT / "premarket/checks/check_03_borrow.py")):
            for tool in ("Write", "Edit"):
                code, message = decide(tool, headless=True, file_path=path)
                self.assertEqual(code, 2, path)
                self.assertIn("a run that nobody watches does not change the check", message)
                self.assertEqual(decide(tool, file_path=path)[0], 0, path)       # a person's own session still builds them
        for path in ("runs/practice/findings.json", "runs/practice/readiness_pack.md", "runs/practice/drafts/Broker.md"):
            self.assertEqual(decide("Write", headless=True, file_path=path)[0], 0, path)   # its own outputs
        self.assertEqual(decide("Bash", headless=True, command="python3 -m premarket run practice")[0], 0)
        self.assertEqual(decide("Read", headless=True, file_path="premarket/checks/check_03_borrow.py")[0], 0)

    def test_the_job_card_passes_the_hook_and_waits_for_a_person(self):
        # The hook lets the edit through; the "ask" rule in the settings then stops it for a person's yes.
        for tool in ("Write", "Edit"):
            self.assertEqual(decide(tool, file_path="agent.json")[0], 0)
        permissions = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text())["permissions"]
        self.assertIn("Edit(/agent.json)", permissions["ask"])
        self.assertNotIn("Edit(/agent.json)", permissions["deny"])
        self.assertNotIn("Edit(/agent.json)", permissions["allow"])

    def test_a_run_that_nobody_watches_does_not_change_the_job_card_that_holds_its_own_limits(self):
        for tool in ("Write", "Edit"):
            code, message = decide(tool, headless=True, file_path="agent.json")
            self.assertEqual(code, 2, tool)
            self.assertIn("a run that nobody watches does not change the job card", message)
            self.assertEqual(decide(tool, file_path="agent.json")[0], 0, tool)       # a person's own session still asks first

    def test_everything_else_is_refused(self):
        for path in (
                # what the engine writes, and what a person decides
                "runs/lab_day/evidence.json", "runs/lab_day/approvals.json", "runs/lab_day/run.json",
                "runs/lab_day/citation_check.json", "runs/lab_day/scorecard.md", "runs/usage.md", "runs/handover.md",
                "runs/lab_day/drafts/sub/Broker.md", "runs/lab_day/drafts/Broker.txt",
                # inputs, config, answer keys, the workshop's files
                "inputs/lab_day/borrow_check.csv", "config/thresholds.json", "config/routing.json",
                "evals/golden/lab_day.agent.json", "workflow.json", "workshop/workshop.json",
                "workshop/finished/chapter-3/premarket/checks/check_03_borrow.py", "workshop/start/CLAUDE.md",
                # its own rules and its own wall
                "CLAUDE.md", "claude.md", "CLAUDE.local.md", ".claude/CLAUDE.md", "premarket/CLAUDE.md",
                ".claude/settings.json", ".claude/settings.local.json", ".claude/hooks/guard.py",
                ".claude/rules/extra.md", ".claude/agents/new-helper.md", ".claude/skills/other/SKILL.md", ".mcp.json",
                # code that the allowed commands would run
                "premarket/cli/cli.py", "premarket/review/approve.py", "premarket/launch/lab.py", "premarket/checks/check_05_alerts.py",
                "premarket/checks/__init__.py", "tests/support.py", "tests/test_zz.py", "tests/unit/launch/test_lab.py", "json.py",
                "premarket/__main__.py", "scripts/build_scenarios.py", "README.md", "docs/participant-guide.md",
                # outside the project, and tricks with the path
                "/tmp/anything.txt", "../outside.txt", "runs/../config/thresholds.json", "premarket/checks/../cli/cli.py",
                "tests/./support.py", ""):
            for tool in ("Write", "Edit"):
                code, message = decide(tool, file_path=path)
                self.assertEqual(code, 2, path)
                self.assertIn("Blocked by the guard hook", message)

    def test_the_agent_cannot_write_the_judge_its_rubric_its_settings_its_labels_or_its_results(self):
        for path in ("evals/rubric.json", "config/judge.json", "evals/golden/judge_labels.json", "runs/lab_day/judge.json",
                     "runs/lab_day/judge.md", "runs/judge_calibration.json", "runs/lab_day/drafts/../judge.json",
                     "premarket/judge/judge.py", "premarket/judge/labels.py", "tests/fake_judge.py", "tests/unit/judge/test_judge.py",
                     # and the path check, its settings and its log: the agent cannot write the record it is judged by
                     "config/path.json", "runs/lab_day/path.json", "runs/lab_day/path.md", "runs/.activity.jsonl", "premarket/review/path.py",
                     "tests/unit/review/test_path.py"):
            for tool in ("Write", "Edit"):
                self.assertEqual(decide(tool, file_path=path)[0], 2, path)

    def test_letter_case_does_not_open_a_door(self):
        for path in ("AGENT.JSON", "Config/thresholds.json", "RUNS/lab_day/approvals.json", "Premarket/CLI/CLI.py",
                     ".CLAUDE/settings.json"):
            self.assertEqual(decide("Write", file_path=path)[0], 2, path)

    def test_a_notebook_and_a_missing_path_are_refused(self):
        self.assertEqual(decide("NotebookEdit", notebook_path="inputs/x.ipynb")[0], 2)
        self.assertEqual(decide("Write")[0], 2)


class Reads(unittest.TestCase):
    def test_the_agent_reads_the_days_and_the_code(self):
        for path in ("inputs/lab_day/borrow_check.csv", "runs/lab_day/evidence.json", "config/thresholds.json",
                     "premarket/checks/check_03_borrow.py", "docs/code-standards.md",
                     "workshop/unbuilt/chapter-3/premarket/checks/check_03_borrow.py", "docs/engine.md",
                     "docs/participant-guide.md", "CLAUDE.md", "workflow.json", "workshop/workshop.json"):
            self.assertEqual(decide("Read", file_path=path)[0], 0, path)

    def test_the_answers_are_refused(self):
        for path in ("evals/golden/held_out.agent.json", "evals/golden", "docs/example-runs/practice/findings.json",
                     "docs/example-runs", "docs/facilitator-guide.md", "scripts/build_scenarios.py",
                     "workshop/finished/chapter-3/premarket/checks/check_03_borrow.py",
                     "workshop/finished", "Workshop/Finished/chapter-4", "Evals/Golden/held_out.agent.json",
                     "docs/../evals/golden/best_case.agent.json"):
            self.assertEqual(decide("Read", file_path=path)[0], 2, path)
        for tool in ("Grep", "Glob"):
            self.assertEqual(decide(tool, pattern="UBS", path="evals/golden")[0], 2)
            self.assertEqual(decide(tool, pattern="*", path="workshop/finished/chapter-4")[0], 2)

    def test_a_different_spelling_of_the_project_folder_is_the_same_folder(self):
        # APFS and NTFS ignore case: /USERS/.../Evals/golden is the folder the hook protects.
        upper = str(support.REPO_ROOT).upper()
        for path in (upper + "/evals/golden/practice.agent.json", upper + "/EVALS/Golden", str(support.REPO_ROOT) + "/EVALS/GOLDEN/x.json",
                     upper + "/Workshop/Finished/chapter-3/tests/test_borrow_rule.py", upper + "/docs/Facilitator-Guide.md"):
            self.assertEqual(decide("Read", file_path=path)[0], 2, path)
        for tool in ("Grep", "Glob"):
            self.assertEqual(decide(tool, pattern="UBS", path=upper + "/evals/golden")[0], 2, tool)
        self.assertEqual(decide("Read", file_path=upper + "/inputs/practice/alerts_check.csv")[0], 0)

    def test_a_search_is_refused_when_a_place_of_answers_lies_in_its_folder_or_its_glob_names_one(self):
        for tool, tool_input in (
                ("Grep", {"pattern": "UBS", "path": "evals"}), ("Grep", {"pattern": "UBS", "path": "docs"}),
                ("Grep", {"pattern": "UBS", "path": "workshop"}), ("Grep", {"pattern": "UBS", "path": "workshop/finished"}),
                ("Grep", {"pattern": "UBS", "path": "runs"}), ("Grep", {"pattern": "UBS", "path": "Evals"}),
                ("Grep", {"pattern": "UBS", "path": ".", "glob": "evals/golden/*"}),
                ("Grep", {"pattern": "UBS", "glob": "evals/golden/*.json"}),
                ("Grep", {"pattern": "UBS", "path": "evals/", "glob": "*.json"}),
                ("Grep", {"pattern": "UBS", "glob": "workshop/finished/**"}), ("Grep", {"pattern": "UBS", "glob": "workshop/*/chapter-3/**"}),
                ("Grep", {"pattern": "UBS", "path": "docs", "glob": "*.md"}),
                ("Glob", {"pattern": "evals/golden/*"}), ("Glob", {"pattern": "evals/**"}), ("Glob", {"pattern": "docs/example-runs/**/*.json"}),
                ("Glob", {"pattern": "*.json", "path": "evals/golden"}), ("Glob", {"pattern": "golden/*", "path": "evals"}),
                ("Glob", {"pattern": "workshop/*/chapter-3/*"}), ("Glob", {"pattern": "workshop/finished/**"}),
                ("Glob", {"pattern": "runs/held_out/*"}),
                ("Glob", {"pattern": "evals/Golden/*", "path": str(support.REPO_ROOT).upper()})):
            self.assertEqual(decide(tool, **tool_input)[0], 2, (tool, tool_input))

    def test_the_searches_the_agent_needs_still_run(self):
        for tool, tool_input in (
                ("Grep", {"pattern": "UBS"}), ("Grep", {"pattern": "UBS", "path": "."}), ("Grep", {"pattern": "UBS", "path": "inputs/practice"}),
                ("Grep", {"pattern": "UBS", "path": "inputs/practice", "glob": "*.csv"}), ("Grep", {"pattern": "evals/golden"}),
                ("Grep", {"pattern": "UBS", "path": "runs/practice"}), ("Grep", {"pattern": "UBS", "path": "config"}),
                ("Glob", {"pattern": "**/*.md"}), ("Glob", {"pattern": "inputs/practice/*.csv"}),
                ("Glob", {"pattern": "*.csv", "path": "inputs/practice"}), ("Glob", {"pattern": "premarket/checks/*.py"}),
                ("Glob", {"pattern": "evals/rubric.json"}), ("Glob", {"pattern": "docs/engine.md"}),
                ("Glob", {"pattern": "workshop/start/**"}), ("Grep", {"pattern": "UBS", "path": "workshop/start"})):
            self.assertEqual(decide(tool, **tool_input)[0], 0, (tool, tool_input))

    def test_the_agent_reads_the_rubric_and_what_the_judge_said_of_a_day_but_never_the_labels(self):
        for path in ("evals/rubric.json", "config/judge.json", "runs/lab_day/judge.md", "runs/lab_day/judge.json",
                     "runs/judge_calibration.json", "premarket/judge/judge.py", "config/path.json", "runs/lab_day/path.md", "runs/lab_day/path.json"):
            self.assertEqual(decide("Read", file_path=path)[0], 0, path)
        for path in ("evals/golden/judge_labels.json", "Evals/Golden/Judge_Labels.json", "evals/rubric.json/../golden/judge_labels.json",
                     "runs/held_out/judge.md", "runs/held_out/judge.json", "RUNS/held_out/judge.md", "runs/held_out/path.md",
                     "runs/held_out/path.json"):
            self.assertEqual(decide("Read", file_path=path)[0], 2, path)
        for tool in ("Grep", "Glob"):
            self.assertEqual(decide(tool, pattern="*", path="evals/golden")[0], 2)
            self.assertEqual(decide(tool, pattern="judge", path="runs/held_out/judge.md")[0], 2)

    def test_the_settings_keep_the_unseen_days_judge_results_from_a_search_of_the_whole_project(self):
        for name in (".claude/settings.json", "workshop/start/.claude/settings.json"):
            deny = json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))["permissions"]["deny"]
            for rule in ("Read(/runs/held_out/judge.md)", "Read(/runs/held_out/judge.json)", "Read(/runs/held_out/path.md)",
                         "Read(/runs/held_out/path.json)", "Read(/evals/golden/**)"):
                self.assertIn(rule, deny, "%s lacks %s" % (name, rule))

    def test_a_search_of_the_whole_project_is_left_to_the_deny_rules(self):
        self.assertEqual(decide("Grep", pattern="UBS")[0], 0)
        self.assertEqual(decide("Glob", pattern="**/*.md")[0], 0)


class FailsClosed(unittest.TestCase):
    def test_input_the_hook_cannot_read_is_blocked(self):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(support.REPO_ROOT), PREMARKET_ACTIVITY="off")
        for text in ("not json", "[]", ""):
            done = subprocess.run([sys.executable, str(HOOK)], input=text, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 2, text)

    def test_the_block_exits_with_two_not_one(self):
        # Exit code 1 would let the call through.
        self.assertIn("sys.exit(2)", HOOK.read_text(encoding="utf-8"))
        self.assertNotIn("sys.exit(1)", HOOK.read_text(encoding="utf-8"))


class Copies(unittest.TestCase):
    def test_the_hook_in_the_workshop_folder_is_the_hook_in_use(self):
        # `lab workshop` restores the hook from this copy, so it must not drift.
        copy = support.REPO_ROOT / "workshop/start/.claude/hooks/guard.py"
        self.assertEqual(copy.read_bytes(), HOOK.read_bytes())


if __name__ == "__main__":
    unittest.main()
