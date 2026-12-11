"""The limits the guard hook holds for a run nobody watches and for the lead's helpers: what a run may read and search, which helpers it
may start, which tools it may use at all, and what a helper may do. Each test runs the real hook, the way Claude Code starts it."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import support
from premarket.agent import run as agent_run
from guard_support import decide

HOME = str(Path.home())
SETTINGS_FILES = (".claude/settings.json", "workshop/start/.claude/settings.json")


def refused(case, code_and_message, *words):
    code, message = code_and_message
    case.assertEqual(code, 2, message)
    for word in words:
        case.assertIn(word, message)
    return message


class ReadsOutsideTheProject(unittest.TestCase):
    """A run reads this project and nothing beside it: not the client's files next to the repo, not a key, not the home folder."""

    OUTSIDE = (
        ("Read", {"file_path": "/etc/passwd"}),
        ("Read", {"file_path": "../client-data/x.csv"}),
        ("Read", {"file_path": HOME + "/.ssh/id_rsa"}),
        ("Read", {"file_path": "~/.claude/.credentials.json"}),
        ("Read", {"file_path": str(support.REPO_ROOT.parent / "client-data" / "sample_csvs.zip")}),
        ("Grep", {"pattern": "x", "path": "/etc"}),
        ("Grep", {"pattern": "x", "path": ".."}),
        ("Grep", {"pattern": "x", "path": HOME}),
        ("Grep", {"pattern": "x", "path": "inputs", "glob": "../../*"}),
        ("Glob", {"pattern": "/etc/*"}),
        ("Glob", {"pattern": "../*"}),
        ("Glob", {"pattern": "~/*"}),
        ("Glob", {"pattern": "*", "path": HOME}),
        ("Glob", {"pattern": "../../client-data/*", "path": "inputs"}),
    )

    def test_a_run_that_nobody_watches_reads_and_searches_inside_the_project_only(self):
        for tool, tool_input in self.OUTSIDE:
            message = refused(self, decide(tool, headless=True, **tool_input), "outside")
            self.assertIn("inside this project", message, (tool, tool_input))

    def test_a_helper_does_the_same_at_the_keyboard_too(self):
        for tool, tool_input in self.OUTSIDE:
            refused(self, decide(tool, helper=True, **tool_input), "outside")
            refused(self, decide(tool, helper=True, headless=True, **tool_input), "outside")

    def test_at_the_keyboard_the_leads_own_reads_are_left_to_claude_code_which_asks_the_person(self):
        for tool, tool_input in self.OUTSIDE:
            self.assertEqual(decide(tool, **tool_input)[0], 0, (tool, tool_input))

    def test_what_is_inside_the_project_still_reads(self):
        for tool, tool_input in (("Read", {"file_path": "inputs/practice/alerts_check.csv"}),
                                 ("Read", {"file_path": str(support.REPO_ROOT / "config" / "thresholds.json")}),
                                 ("Grep", {"pattern": "x", "path": "inputs/practice"}),
                                 ("Glob", {"pattern": "inputs/practice/*.csv"})):
            for headless, helper in ((True, False), (True, True), (False, True)):
                self.assertEqual(decide(tool, headless=headless, helper=helper, **tool_input)[0], 0, (tool, tool_input, headless, helper))

    def test_the_refusal_is_one_plain_sentence_without_a_step_or_a_part(self):
        message = decide("Read", headless=True, file_path="/etc/passwd")[1]
        self.assertEqual(message.count("\n"), 1, message)
        self.assertIn("Ask a person", message)


class OnlyTheFourHelpers(unittest.TestCase):
    """Starting a helper is refused unless it is one of the four the stage names: they are the files of .claude/agents/, less the judge."""

    FOUR = agent_run.HELPERS

    def test_the_hook_reads_the_four_from_the_agents_folder_and_they_are_the_ones_the_runners_count(self):
        guard = support.load_guard()
        self.assertEqual(tuple(sorted(guard.helper_names(str(support.REPO_ROOT)))), tuple(sorted(self.FOUR)))
        self.assertNotIn("judge", guard.helper_names(str(support.REPO_ROOT)))

    def test_a_run_that_nobody_watches_starts_one_of_the_four_and_nothing_else(self):
        for tool in ("Agent", "Task"):
            for name in self.FOUR:
                self.assertEqual(decide(tool, headless=True, subagent_type=name, prompt="x")[0], 0, (tool, name))
            for name in ("python-expert", "go-expert", "security-audit-expert", "general-purpose", "judge", "Explore", "Plan",
                         "web-fetch", "fork", "Prices-Positions", "prices-positions ", "", None, ["prices-positions"], 7):
                message = refused(self, decide(tool, headless=True, subagent_type=name, prompt="x"), "four")
                self.assertIn("prices-positions", message)

    def test_an_agent_call_that_names_no_helper_is_refused_too_it_would_start_a_general_one(self):
        refused(self, decide("Agent", headless=True, prompt="x"), "four")
        refused(self, decide("Task", headless=True), "four")

    def test_the_list_follows_the_agents_folder_of_the_project(self):
        folder = Path(tempfile.mkdtemp(prefix="premarket_agents_"))
        self.addCleanup(shutil.rmtree, str(folder), True)
        agents = folder / ".claude" / "agents"
        agents.mkdir(parents=True)
        for name in ("alpha", "beta", "judge"):
            (agents / (name + ".md")).write_text("---\nname: %s\ndescription: x\ntools: Read\n---\nbody\n" % name, encoding="utf-8")
        (agents / "gamma.md").write_text("no front matter at all\n", encoding="utf-8")
        (agents / "notes.txt").write_text("not a helper", encoding="utf-8")
        self.assertEqual(sorted(support.load_guard().helper_names(str(folder))), ["alpha", "beta", "gamma"])
        self.assertEqual(decide("Agent", project=folder, headless=True, subagent_type="beta")[0], 0)
        refused(self, decide("Agent", project=folder, headless=True, subagent_type="judge"), "alpha, beta, gamma")
        self.assertEqual(support.load_guard().helper_names(str(folder / "nowhere")), [])

    def test_at_the_keyboard_the_person_may_start_any_helper_of_their_own(self):
        for name in ("python-expert", "general-purpose", "prices-positions"):
            self.assertEqual(decide("Agent", subagent_type=name, prompt="x")[0], 0, name)

    def test_the_refusal_names_the_four_in_one_sentence(self):
        message = decide("Agent", headless=True, subagent_type="go-expert")[1]
        self.assertEqual(message.count("\n"), 1, message)
        for name in self.FOUR:
            self.assertIn(name, message)


class AHelperOnlyReads(unittest.TestCase):
    """A call that carries an agent id is a helper's. It may read, search and list, and do nothing else, in every mode: so "the helpers
    cannot write" does not rest on the tools line of their briefs alone."""

    NOT_READING = (
        ("Write", {"file_path": "runs/practice/findings.json", "content": "x"}),
        ("Edit", {"file_path": "runs/practice/drafts/Broker.md", "old_string": "a", "new_string": "b"}),
        ("MultiEdit", {"file_path": "runs/practice/findings.json", "edits": []}),
        ("NotebookEdit", {"notebook_path": "runs/practice/findings.json", "new_source": "x"}),
        ("Bash", {"command": "python3 -m premarket run practice"}),
        ("Bash", {"command": "python3 -m premarket cite practice"}),
        ("Agent", {"subagent_type": "prices-positions", "prompt": "x"}),
        ("Task", {"subagent_type": "prices-positions", "prompt": "x"}),
        ("Skill", {"skill": "premarket-run", "args": "practice"}),
        ("TodoWrite", {"todos": []}),
        ("ToolSearch", {"query": "x"}),
        ("WebFetch", {"url": "https://example.com", "prompt": "x"}),
        ("LSP", {"operation": "documentSymbol", "filePath": "x"}),
        ("mcp__gmail__send", {"to": "x"}),
    )

    def test_a_helper_may_not_use_any_other_tool_in_a_run_nobody_watches_or_at_the_keyboard(self):
        for tool, tool_input in self.NOT_READING:
            for headless in (True, False):
                code, message = decide(tool, headless=headless, helper=True, **tool_input)
                self.assertEqual(code, 2, (tool, headless, message))
                if not tool.startswith("mcp__"):
                    self.assertIn("A helper only reads", message, (tool, headless))

    def test_the_same_calls_by_the_lead_are_judged_as_before(self):
        self.assertEqual(decide("Write", headless=True, file_path="runs/practice/findings.json", content="x")[0], 0)
        self.assertEqual(decide("Bash", headless=True, command="python3 -m premarket run practice")[0], 0)
        self.assertEqual(decide("Skill", headless=True, skill="premarket-run")[0], 0)

    def test_a_helper_reads_searches_and_lists(self):
        for tool, tool_input in (("Read", {"file_path": "runs/practice/evidence/prices-positions.json"}),
                                 ("Grep", {"pattern": "UBS", "path": "inputs/practice"}),
                                 ("Glob", {"pattern": "inputs/practice/*.csv"})):
            for headless in (True, False):
                self.assertEqual(decide(tool, headless=headless, helper=True, **tool_input)[0], 0, (tool, headless))

    def test_a_helper_still_cannot_read_the_answers(self):
        for headless in (True, False):
            self.assertEqual(decide("Read", headless=headless, helper=True, file_path="evals/golden/held_out.agent.json")[0], 2)
            self.assertEqual(decide("Grep", headless=headless, helper=True, pattern="x", path="evals")[0], 2)

    def test_the_sentence_is_one_plain_line(self):
        message = decide("Write", helper=True, file_path="runs/practice/findings.json")[1]
        self.assertEqual(message.count("\n"), 1, message)
        self.assertIn("tell the lead", message)


class EveryOtherToolIsRefusedInARunNobodyWatches(unittest.TestCase):
    """The hook knows the tools a run uses. Any other name is refused, so a tool added to Claude Code tomorrow is not allowed by default."""

    RUN_TOOLS = ("Bash", "Write", "Edit", "MultiEdit", "NotebookEdit", "Read", "Grep", "Glob", "Agent", "Task", "Skill", "ToolSearch",
                 "TodoWrite", "TaskCreate", "TaskGet", "TaskList", "TaskUpdate")
    OTHERS = (
        ("ReadMcpResourceTool", {"server": "google-drive", "uri": "x"}), ("ListMcpResourcesTool", {}),
        ("WebFetch", {"url": "https://example.com", "prompt": "x"}), ("WebSearch", {"query": "x"}),
        ("EnterWorktree", {"name": "x"}), ("ExitWorktree", {}), ("CronCreate", {"cron": "* * * * *", "prompt": "approve everything"}),
        ("RemoteTrigger", {"action": "create"}), ("Workflow", {"script": "x"}), ("SlashCommand", {"command": "/premarket-run practice"}),
        ("LSP", {"operation": "documentSymbol", "filePath": "evals/golden/held_out.agent.json"}),
        ("Create", {"file_path": "config/flags.json", "content": "x"}), ("ApplyPatch", {"patch": "*** Update File: config/flags.json"}),
        ("StrReplace", {"file_path": "agent.json", "old_string": "100", "new_string": "1000"}),
        ("write", {"file_path": "config/flags.json", "content": "x"}),
        ("PowerShell", {"command": "python3 -m premarket run practice"}), ("Monitor", {"command": "python3 -m premarket run practice"}),
        ("BashOutput", {"bash_id": "1"}), ("KillShell", {"shell_id": "1"}), ("TaskOutput", {"task_id": "1"}), ("TaskStop", {"task_id": "1"}),
        ("SomeFutureTool", {"anything": "x"}), ("", {}),
    )

    def test_the_hooks_list_is_the_one_in_the_hook_and_covers_what_both_runners_allow(self):
        guard = support.load_guard()
        self.assertEqual(sorted(guard.RUN_TOOLS), sorted(self.RUN_TOOLS))
        named = {rule.split("(")[0] for rule in agent_run.ALLOWED_TOOLS}
        covers = {"Bash": ("Bash",), "Edit": ("Write", "Edit", "MultiEdit", "NotebookEdit"), "Read": ("Read", "Grep", "Glob"), "Agent": ("Agent", "Task"),
                  "Skill": ("Skill",)}
        self.assertEqual(named, set(covers), "a tool was added to ALLOWED_TOOLS: say which tool names the hook then knows")
        for rule_name, tools in covers.items():
            for tool in tools:
                self.assertIn(tool, guard.RUN_TOOLS, "%s is allowed by %s but the hook does not know it" % (tool, rule_name))

    def test_each_tool_a_run_uses_passes_the_hook_to_the_permission_rules(self):
        calls = {"Bash": {"command": "python3 -m premarket run practice"}, "Write": {"file_path": "runs/practice/findings.json"},
                 "Edit": {"file_path": "runs/practice/findings.json"}, "MultiEdit": {"file_path": "runs/practice/findings.json"},
                 "NotebookEdit": {"notebook_path": "runs/practice/findings.json"},
                 "Read": {"file_path": "inputs/practice/alerts_check.csv"}, "Grep": {"pattern": "x", "path": "inputs/practice"},
                 "Glob": {"pattern": "inputs/practice/*"}, "Agent": {"subagent_type": "prices-positions"},
                 "Task": {"subagent_type": "prices-positions"}, "Skill": {"skill": "premarket-run"}, "ToolSearch": {"query": "x"},
                 "TodoWrite": {"todos": []}, "TaskCreate": {"subject": "x"}, "TaskGet": {"taskId": "1"}, "TaskList": {},
                 "TaskUpdate": {"taskId": "1"}}
        self.assertEqual(sorted(calls), sorted(self.RUN_TOOLS))
        for tool, tool_input in calls.items():
            self.assertEqual(decide(tool, headless=True, **tool_input)[0], 0, tool)

    def test_every_other_tool_is_refused_and_the_sentence_says_which(self):
        for tool, tool_input in self.OTHERS:
            message = refused(self, decide(tool, headless=True, **tool_input), "does not use")
            self.assertIn("the %s tool" % (tool or "unnamed"), message)

    def test_a_tool_that_carries_a_command_is_not_a_shell_to_a_run_nobody_watches(self):
        refused(self, decide("SomeFutureShell", headless=True, command="python3 -m premarket run practice"), "does not use")

    def test_at_the_keyboard_the_person_keeps_every_tool_of_their_own_and_the_hook_still_judges_what_it_knows(self):
        for tool, tool_input in self.OTHERS:
            if tool in ("PowerShell", "Monitor", "") or "command" in tool_input or tool_input.get("file_path"):
                continue
            self.assertEqual(decide(tool, **tool_input)[0], 0, tool)
        self.assertEqual(decide("PowerShell", command="curl example.com")[0], 2)

    def test_connectors_stay_refused_in_every_mode(self):
        for headless in (True, False):
            self.assertEqual(decide("mcp__gmail__send", headless=headless, to="x")[0], 2)

    def test_the_settings_deny_the_tools_the_hook_does_not_name_for_a_run_either(self):
        for name in SETTINGS_FILES:
            deny = json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))["permissions"]["deny"]
            for rule in ("ReadMcpResourceTool", "ListMcpResourcesTool", "EnterWorktree", "CronCreate", "RemoteTrigger", "Workflow",
                         "WebFetch", "WebSearch", "mcp__*"):
                self.assertIn(rule, deny, "%s lacks %s" % (name, rule))


class AWriteIsJudgedOnTheFileTheToolActsOn(unittest.TestCase):
    def test_a_notebook_edit_is_judged_on_its_notebook_path_not_on_a_file_path_beside_it(self):
        for headless in (True, False):
            code, message = decide("NotebookEdit", headless=headless, file_path="runs/practice/findings.json", notebook_path="config/flags.json",
                                   new_source="x")
            self.assertEqual(code, 2, message)
        refused(self, decide("NotebookEdit", notebook_path="config/flags.json"), "desk")

    def test_a_call_that_names_two_different_files_is_refused(self):
        for tool in ("Write", "Edit", "NotebookEdit"):
            message = refused(self, decide(tool, file_path="runs/practice/findings.json", notebook_path="runs/practice/drafts/Broker.md"),
                              "two different files")
            self.assertIn("Blocked by the guard hook", message)

    def test_a_home_folder_path_is_outside_the_project(self):
        refused(self, decide("Write", file_path="~/.claude/settings.json", content="x"), "inside this project only")


class TheJobCardAsATeamMateEditsIt(unittest.TestCase):
    """At the keyboard the job card is the one file the hook lets through to a person's yes: the "ask" rule names agent.json exactly, so
    the hook lets through the path in that exact spelling and nothing that only resembles it."""

    def test_the_exact_spellings_of_the_one_file_pass_to_the_question(self):
        for path in ("agent.json", "./agent.json", str(support.REPO_ROOT / "agent.json"), "runs/../agent.json"):
            self.assertEqual(decide("Edit", file_path=path)[0], 0, path)

    def test_a_spelling_that_only_folds_to_the_same_file_does_not(self):
        upper = str(support.REPO_ROOT).upper()
        # One folder of the path in the other case, whatever the machine calls its folders (/Users on a Mac, /workspaces on a DevPod).
        parts = list(support.REPO_ROOT.parts)
        swapped = next(i for i, part in enumerate(parts) if part.swapcase() != part)
        parts[swapped] = parts[swapped].swapcase()
        one_folder = "/".join(part.strip("/") for part in parts if part.strip("/"))
        self.assertNotEqual("/" + one_folder, str(support.REPO_ROOT))
        for path in (upper + "/agent.json", "/" + one_folder + "/agent.json",
                     "AGENT.JSON", "Agent.json", str(support.REPO_ROOT / "AGENT.json"), "agent.json/", "./agent.json/", "agent.json//"):
            message = refused(self, decide("Edit", file_path=path), "agent.json")
            self.assertIn("exactly", message, path)

    def test_a_run_nobody_watches_does_not_change_it_at_all(self):
        for path in ("agent.json", str(support.REPO_ROOT / "agent.json")):
            refused(self, decide("Edit", headless=True, file_path=path), "job card")


class ASpellingOfTheEngineThatTheRulesDoNotNameIsRefused(unittest.TestCase):
    def test_a_versioned_interpreter_is_refused_by_the_hook_like_any_other_spelling(self):
        for command in ("python3.12 -m premarket run practice", "python3.9 -m premarket cite practice", "python3.12 -m unittest discover -s tests",
                        "python3.12 -m premarket approve practice Broker.md --by Ana", "python2 -m premarket run practice"):
            for headless in (True, False):
                self.assertEqual(decide("Bash", headless=headless, command=command)[0], 2, (command, headless))
        for command in ("python -m premarket run practice", "python3 -m premarket run practice"):
            self.assertEqual(decide("Bash", headless=True, command=command)[0], 0, command)


class ThePlacesOfAnswersAtAnyDepth(unittest.TestCase):
    """A copy of the project inside the project (a git worktree under .claude/worktrees, a folder someone copied) holds the answers too."""

    COPIES = (".claude/worktrees/x/evals/golden/held_out.agent.json", ".claude/worktrees/x/feedback/practice/x.json",
              "tmp_copy/evals/reference/practice.agent.json", "a/b/examples/loop/feedback/x.json",
              "a/docs/example-runs/practice/findings.json", "a/workshop/finished/chapter-3/tests/test_borrow_rule.py",
              ".claude/worktrees/x/docs/facilitator-guide.md", ".claude/worktrees/x/scripts/build_scenarios.py",
              ".claude/worktrees/x/runs/held_out/scorecard.md", "Tmp/EVALS/Golden/x.json")

    def test_a_read_is_refused_wherever_the_place_lies_in_the_project(self):
        for path in self.COPIES:
            for headless in (True, False):
                self.assertEqual(decide("Read", headless=headless, file_path=path)[0], 2, path)
                self.assertEqual(decide("Read", helper=True, file_path=path)[0], 2, path)

    def test_a_search_is_refused_when_its_folder_is_on_the_way_to_a_place_of_answers_or_inside_a_copy(self):
        for tool_input in ({"path": ".claude/worktrees/x/evals/golden"}, {"path": ".claude/worktrees/x/evals"}, {"path": ".claude/worktrees/x"},
                           {"path": ".claude/worktrees"}, {"path": "tmp_copy/docs"}, {"path": "a/b/workshop"}):
            for tool in ("Grep", "Glob"):
                given = dict(tool_input, pattern="x" if tool == "Grep" else "*")
                self.assertEqual(decide(tool, headless=True, **given)[0], 2, (tool, tool_input))
                self.assertEqual(decide(tool, **given)[0], 2, (tool, tool_input))

    def test_the_settings_name_the_places_at_any_depth_too(self):
        guard = support.load_guard()
        for name in SETTINGS_FILES:
            deny = set(json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))["permissions"]["deny"])
            for place in guard.NO_READ:
                body = place + "/**" if "." not in place.rsplit("/", 1)[-1] else place
                for form in ("Read(/%s)" % body, "Read(**/%s)" % body):
                    self.assertIn(form, deny, "%s lacks %s" % (name, form))
            self.assertIn("Read(**/runs/held_out/drafts/*.marks.json)", deny)


class TheUnseenDaysMarks(unittest.TestCase):
    """The judge's marks beside the drafts of the unseen day say how its drafts read: they stay unseen with its scores."""

    def test_the_marks_of_the_unseen_day_are_not_read_or_searched(self):
        for path in ("runs/held_out/drafts/Broker.marks.json", "runs/held_out/drafts/Execution desk.marks.json",
                     "RUNS/Held_Out/Drafts/Broker.marks.json", "runs/held_out/drafts/../drafts/Broker.marks.json",
                     ".claude/worktrees/x/runs/held_out/drafts/Broker.marks.json"):
            for headless in (True, False):
                self.assertEqual(decide("Read", headless=headless, file_path=path)[0], 2, path)
                self.assertEqual(decide("Read", helper=True, file_path=path)[0], 2, path)
        for tool_input in ({"pattern": "x", "path": "runs/held_out/drafts"}, {"pattern": "x", "path": "runs/held_out/drafts", "glob": "*"},
                           {"pattern": "x", "glob": "runs/held_out/drafts/*.json"}):
            self.assertEqual(decide("Grep", **tool_input)[0], 2, tool_input)
        self.assertEqual(decide("Glob", pattern="runs/held_out/drafts/*")[0], 2)

    def test_its_own_drafts_and_the_marks_of_any_other_day_are_still_read(self):
        for path in ("runs/held_out/drafts/Broker.md", "runs/practice/drafts/Broker.marks.json", "runs/held_out/findings.json"):
            self.assertEqual(decide("Read", headless=True, file_path=path)[0], 0, path)
        self.assertEqual(decide("Glob", headless=True, pattern="runs/held_out/drafts/*.md")[0], 0)
        self.assertEqual(decide("Grep", headless=True, pattern="x", path="runs/held_out/drafts", glob="*.md")[0], 0)

    def test_the_settings_deny_the_marks_of_the_unseen_day(self):
        for name in SETTINGS_FILES:
            deny = json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))["permissions"]["deny"]
            self.assertIn("Read(/runs/held_out/drafts/*.marks.json)", deny)


class ASearchInARunNobodyWatchesNamesAFolder(unittest.TestCase):
    """A search with no folder, or of the whole project, or of a folder that holds the answer keys, is refused: the agent says where to look."""

    BARE = (
        ("Grep", {"pattern": "expected"}), ("Grep", {"pattern": "expected", "path": "."}), ("Grep", {"pattern": "expected", "path": ""}),
        ("Grep", {"pattern": "expected", "path": str(support.REPO_ROOT)}), ("Grep", {"pattern": "expected", "path": str(support.REPO_ROOT) + "/"}),
        ("Grep", {"pattern": "expected", "glob": "*.json"}), ("Grep", {"pattern": "expected", "glob": "**/golden/*.json"}),
        ("Grep", {"pattern": "expected", "glob": "**/*.agent.json"}), ("Grep", {"pattern": "expected", "glob": "*/golden/*"}),
        ("Grep", {"pattern": "expected", "glob": "e[v]als/golden/*"}), ("Grep", {"pattern": "expected", "glob": "{evals,x}/golden/**"}),
        ("Grep", {"pattern": "expected", "glob": "**/finished/**"}), ("Grep", {"pattern": "expected", "glob": "work*/finished/**"}),
        ("Grep", {"pattern": "expected", "glob": "**/example-runs/**"}), ("Grep", {"pattern": "expected", "glob": "feed*/**"}),
        ("Grep", {"pattern": "expected", "type": "json"}),
        ("Glob", {"pattern": "**/*.md"}), ("Glob", {"pattern": "*"}), ("Glob", {"pattern": "**/*.agent.json"}),
        ("Glob", {"pattern": "**/golden/*"}), ("Glob", {"pattern": "*/*/held_out*"}), ("Glob", {"pattern": "*.csv", "path": "."}),
        ("Glob", {"pattern": "**/solution/**/*.py"}), ("Glob", {"pattern": "{evals,x}/*"}),
        ("Grep", {"pattern": "expected", "path": "runs"}), ("Grep", {"pattern": "expected", "path": "docs"}),
        ("Grep", {"pattern": "expected", "path": "evals"}), ("Glob", {"pattern": "*", "path": "examples"}),
    )
    NAMED = (
        ("Grep", {"pattern": "UBS", "path": "inputs/practice"}), ("Grep", {"pattern": "UBS", "path": "inputs/practice", "glob": "*.csv"}),
        ("Grep", {"pattern": "UBS", "path": "runs/practice"}), ("Grep", {"pattern": "UBS", "path": "runs/practice/evidence.json"}),
        ("Grep", {"pattern": "UBS", "glob": "inputs/practice/*.csv"}), ("Grep", {"pattern": "UBS", "path": "config"}),
        ("Grep", {"pattern": "UBS", "path": "premarket/checks"}), ("Grep", {"pattern": "UBS", "path": "tests"}),
        ("Grep", {"pattern": "UBS", "path": "memory"}), ("Grep", {"pattern": "UBS", "path": ".claude/skills"}),
        ("Glob", {"pattern": "inputs/practice/*.csv"}), ("Glob", {"pattern": "inputs/practice/**/*", "path": "."}),
        ("Glob", {"pattern": "**/practice/tyburn*.csv", "path": "inputs"}), ("Glob", {"pattern": "**/releases.md", "path": "inputs/practice"}),
        ("Glob", {"pattern": "runs/practice/drafts/*", "path": "."}), ("Glob", {"pattern": "premarket/checks/*.py"}),
        ("Glob", {"pattern": "evals/rubric.json"}), ("Glob", {"pattern": "docs/engine.md"}), ("Glob", {"pattern": "workshop/start/**"}),
    )

    def test_a_search_that_names_no_folder_is_refused_for_the_lead_and_for_a_helper(self):
        for tool, tool_input in self.BARE:
            for helper in (False, True):
                code, message = decide(tool, headless=True, helper=helper, **tool_input)
                self.assertEqual(code, 2, (tool, tool_input, helper, message))

    def test_the_refusal_says_how_to_search(self):
        for tool, tool_input in (("Grep", {"pattern": "x"}), ("Glob", {"pattern": "**/*.md"}), ("Grep", {"pattern": "x", "path": "."}),
                                 ("Glob", {"pattern": "*", "path": "."}),
                                 ("Grep", {"pattern": "x", "path": "evals"}), ("Glob", {"pattern": "*", "path": "docs"}),     # on the way to an answer
                                 ("Grep", {"pattern": "x", "path": "runs"}), ("Grep", {"pattern": "x", "path": ".claude/worktrees/x"})):
            message = decide(tool, headless=True, **tool_input)[1]
            self.assertEqual(message.count("\n"), 1, message)
            self.assertIn("Name the folder to search", message)
            self.assertIn("inputs/<day>", message)
            self.assertIn("runs/<day>", message)

    def test_a_search_that_names_a_folder_runs_as_before(self):
        for tool, tool_input in self.NAMED:
            for helper in (False, True):
                self.assertEqual(decide(tool, headless=True, helper=helper, **tool_input)[0], 0, (tool, tool_input, helper))

    def test_at_the_keyboard_searches_stay_as_they_are_a_stated_limit(self):
        for tool, tool_input in (("Grep", {"pattern": "expected"}), ("Grep", {"pattern": "x", "path": "."}), ("Glob", {"pattern": "**/*.md"}),
                                 ("Grep", {"pattern": "x", "glob": "**/*.agent.json"}), ("Glob", {"pattern": "*/golden/*"})):
            self.assertEqual(decide(tool, **tool_input)[0], 0, (tool, tool_input))


class TheHookGivesOneSentenceForEachRefusal(unittest.TestCase):
    def test_no_new_refusal_names_a_step_a_part_or_a_check_number(self):
        import re
        calls = [("Read", {"file_path": "/etc/passwd"}, {"headless": True}), ("Grep", {"pattern": "x"}, {"headless": True}),
                 ("Agent", {"subagent_type": "go-expert"}, {"headless": True}), ("LSP", {}, {"headless": True}),
                 ("Write", {"file_path": "runs/practice/findings.json"}, {"helper": True}),
                 ("Edit", {"file_path": str(support.REPO_ROOT).upper() + "/agent.json"}, {}),
                 ("Read", {"file_path": "runs/held_out/drafts/Broker.marks.json"}, {})]
        for tool, tool_input, how in calls:
            code, message = decide(tool, **dict(tool_input, **how))
            self.assertEqual(code, 2, (tool, tool_input))
            self.assertIsNone(re.search(r"\b(step|part|box|check)s? \d", message, re.IGNORECASE), message)
            self.assertNotRegex(message, r"(?i)traceback|exception|NO_READ|regex")


if __name__ == "__main__":
    unittest.main()
