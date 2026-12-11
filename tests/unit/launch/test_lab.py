"""The workshop's start state, its finished chapters and the chapter that can be built by hand: `lab workshop`, `lab solve` and
`lab unbuild`. Every test works on a temp copy of the repo."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

import support
from premarket.launch import lab as lab_module
from premarket.launch.lab import Lab

CHECK_03 = "premarket/checks/check_03_borrow.py"
RULE_TEST = "tests/test_borrow_rule.py"
HELPER = ".claude/agents/prices-positions.md"
THRESHOLDS = "config/thresholds.json"
START = support.REPO_ROOT / "workshop" / "start"
CHAPTER_3 = support.REPO_ROOT / "workshop" / "finished" / "chapter-3"
CHAPTER_4 = support.REPO_ROOT / "workshop" / "finished" / "chapter-4"
UNBUILT_3 = support.REPO_ROOT / "workshop" / "unbuilt" / "chapter-3"


def tool_names(value):
    """'Read, Grep' or '[Read, Grep]' or ['Read', 'Grep'] -> {'Read', 'Grep'}"""
    if isinstance(value, str):
        value = value.strip().strip("[]").split(",")
    return {str(name).strip().strip("'\"") for name in value or [] if str(name).strip()}


class LabCase(support.TempCase):
    def setUp(self):
        super().setUp()
        self.repo = support.copy_repo(self.tmp / "repo")      # in the workshop's start state

    def lab(self, *argv):
        return support.run_cli("lab", *argv, "--root", str(self.repo))

    def write(self, relative, content):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")

    def limit(self, value):
        """A person sets the borrow limit in the copy, with a name, as `./pm set` does."""
        code, text = support.run_cli("set", "borrow.min_approval_ratio", str(value), "--by", "Ana Silva",
                                     "--config", str(self.repo / THRESHOLDS))
        self.assertEqual(code, 0, text)

    def borrow_items(self):
        evidence, problem = Lab(self.repo).evidence()
        self.assertIsNone(problem)
        return {i["item_id"]: i for c in evidence["checks"] if c["check_id"] == "3" for i in c["items"]}


class TheShippedRepo(unittest.TestCase):
    """The repo as it ships is the workshop's start state, and workshop/ says where each file of it comes from."""

    def test_nothing_differs_from_the_start_state_but_a_chapter_taken_out_to_be_built_by_hand(self):
        taken_out = {rel for chapter in lab_module.unbuilt_chapters(support.REPO_ROOT)
                     for rel in lab_module.folder_files(support.REPO_ROOT, chapter["folder"])}
        self.assertEqual([rel for rel in lab_module.workshop_gaps(support.REPO_ROOT) if rel not in taken_out], [])

    def test_workshop_json_names_the_start_folder_and_each_chapter_folder_and_each_has_files(self):
        document = json.loads((support.REPO_ROOT / "workshop" / "workshop.json").read_text(encoding="utf-8"))
        self.assertEqual(document["start"], "start")
        self.assertEqual([(c["n"], c["folder"], c["in_the_start_state"]) for c in document["chapters"]],
                         [(3, "finished/chapter-3", True), (4, "finished/chapter-4", True)])
        self.assertEqual([(c["n"], c.get("unbuilt"), c.get("what")) for c in document["chapters"]],
                         [(3, "unbuilt/chapter-3", "the approval-ratio rule"), (4, None, None)])
        self.assertTrue(lab_module.folder_files(support.REPO_ROOT, "start"))
        for chapter in document["chapters"]:
            self.assertTrue(lab_module.folder_files(support.REPO_ROOT, chapter["folder"]), chapter["folder"])

    def test_the_folders_hold_what_the_room_starts_from_the_finished_chapters_and_the_one_to_build_and_nothing_else(self):
        self.assertEqual(sorted(lab_module.folder_files(support.REPO_ROOT, "start")), sorted((
            ".claude/hooks/guard.py", ".claude/hooks/stop.py", ".claude/settings.json", ".claude/skills/premarket-run/SKILL.md", "CLAUDE.md",
            "agent.json", "config/flags.json", "config/routing.json", "config/thresholds.json")))
        self.assertEqual(sorted(lab_module.folder_files(support.REPO_ROOT, "finished/chapter-3")), sorted((CHECK_03, RULE_TEST)))
        self.assertEqual(sorted(lab_module.folder_files(support.REPO_ROOT, "finished/chapter-4")), [HELPER])
        self.assertEqual(sorted(lab_module.folder_files(support.REPO_ROOT, "unbuilt/chapter-3")), [CHECK_03])

    def test_the_hook_the_settings_the_skill_and_the_rules_in_use_are_the_ones_the_workshop_puts_in_place(self):
        for name in (".claude/hooks/guard.py", ".claude/hooks/stop.py", ".claude/settings.json", ".claude/skills/premarket-run/SKILL.md",
                     "CLAUDE.md", "agent.json", "config/flags.json"):
            self.assertEqual((support.REPO_ROOT / name).read_bytes(), (START / name).read_bytes(), name)

    def test_the_finished_chapter_has_the_borrow_rule_and_the_unbuilt_version_does_not(self):
        self.assertIn("you build it in chapter 3", (UNBUILT_3 / CHECK_03).read_text(encoding="utf-8"))
        self.assertNotIn("UNDER_APPROVAL_ROUTE", (UNBUILT_3 / CHECK_03).read_text(encoding="utf-8"))
        self.assertIn("UNDER_APPROVAL_ROUTE", (CHAPTER_3 / CHECK_03).read_text(encoding="utf-8"))

    def test_the_helper_the_room_improves_is_finished_and_read_only(self):
        meta, body = lab_module.front_matter((CHAPTER_4 / HELPER).read_text(encoding="utf-8"))
        self.assertEqual((tool_names(meta.get("tools")), meta["name"]), ({"Read", "Grep", "Glob"}, "prices-positions"))
        for heading in ("What to return", "Boundaries"):
            self.assertIn(heading, body)
        self.assertNotIn("TODO", body)


class Workshop(LabCase):
    """`lab workshop` is the state the room starts from: everything the system needs is in place, finished."""

    CHIEF = ("CLAUDE.md", ".claude/settings.json", ".claude/hooks/guard.py", ".claude/skills/premarket-run/SKILL.md")

    def chief(self):
        return {name: (self.repo / name).read_bytes() for name in self.CHIEF}

    def test_a_copy_of_the_shipped_repo_is_already_there_and_says_what_the_room_writes(self):
        code, text = self.lab("workshop")
        self.assertEqual(code, 0, text)
        self.assertNotIn("copied", text)
        self.assertIn("already in place  %s (chapter 3)" % CHECK_03, text)           # the borrow rule ships finished
        self.assertIn("already in place  %s (chapter 3)" % RULE_TEST, text)
        self.assertIn("already in place  %s (chapter 4)" % HELPER, text)             # the fourth helper is finished
        self.assertIn("The workshop start state is in place. The room writes the answer key and the next actions.", text)

    def test_it_puts_back_what_a_group_changed_and_says_what_it_changed(self):
        self.write(THRESHOLDS, {"borrow": {"min_approval_ratio": 0.85, "_source": "Set by Ana Silva at 2026-11-04T07:46:00Z."}})
        self.write(".claude/settings.json", "{}")
        self.write("CLAUDE.md", "# my own rules\n")
        self.write(HELPER, "my own brief\n")
        code, text = self.lab("workshop")
        self.assertEqual(code, 1)                                              # their own work: not replaced without --yes
        self.assertIn("would overwrite your own work", text)
        code, text = self.lab("workshop", "--yes")
        self.assertEqual(code, 0, text)
        for name in (THRESHOLDS, ".claude/settings.json", "CLAUDE.md"):
            self.assertIn("copied  %s" % name, text)
        self.assertIn("copied  %s (chapter 4)" % HELPER, text)
        thresholds = json.loads((self.repo / THRESHOLDS).read_text())["borrow"]
        self.assertEqual((thresholds["min_approval_ratio"], thresholds["_source"]), (None, "Not set yet. The desk sets it."))
        self.assertEqual(lab_module.workshop_gaps(self.repo), [])

    def test_the_rule_and_its_test_are_in_place_and_the_room_has_the_key_and_the_actions_still_to_write(self):
        self.assertEqual((self.repo / CHECK_03).read_bytes(), (CHAPTER_3 / CHECK_03).read_bytes())
        self.assertEqual((self.repo / RULE_TEST).read_bytes(), (CHAPTER_3 / RULE_TEST).read_bytes())
        self.assertFalse((self.repo / "evals/golden/practice.agent.json").exists())
        self.assertEqual(json.loads((self.repo / "agent.json").read_text())["next_actions"], [])
        self.assertIn("borrow_under_approval", json.loads((self.repo / "config/routing.json").read_text())["routes"])

    def test_run_again_it_changes_nothing(self):
        before = {path: path.read_bytes() for path in self.repo.rglob("*") if path.is_file() and "__pycache__" not in path.parts}
        code, text = self.lab("workshop")
        self.assertEqual(code, 0, text)
        self.assertNotIn("copied", text)
        self.assertEqual({path: path.read_bytes() for path in before}, before)

    def test_the_job_card_is_empty_for_the_room_and_holds_no_persons_name(self):
        card = json.loads((self.repo / "agent.json").read_text())
        self.assertEqual((card["owner"], card["deputy_owner"], card["built_by"]), ("", "", ""))   # Step 0 in the app puts a name on it
        job = card["job"]
        self.assertEqual((job["ready_by"], job["runs_when"], job["minutes_today"], job["target_minutes_after"]),
                         ("", "60 minutes before each open, and again after it", 0, None))
        text = json.dumps(card)
        for word in ("EXAMPLE", "Ana", "Workshop", "Head of", "tabs"):
            self.assertNotIn(word, text)
        self.assertEqual(card["next_actions"], [])                                              # the next actions are the room's

    def test_all_four_helpers_are_read_only_before_the_full_run_starts(self):
        for name in ("systems-connectivity", "prices-positions", "risk-changes", "forecasts-alphas"):
            meta, body = lab_module.front_matter((self.repo / ".claude/agents" / (name + ".md")).read_text())
            self.assertEqual(tool_names(meta.get("tools")), {"Read", "Grep", "Glob"}, name)
            self.assertNotIn("TODO", body, name)

    def test_a_card_the_room_has_changed_is_theirs_and_is_not_replaced_without_yes(self):
        card = json.loads((self.repo / "agent.json").read_text())
        card["owner"] = "Somebody else"
        self.write("agent.json", card)
        code, text = self.lab("workshop")
        self.assertEqual(code, 1)
        self.assertIn("  agent.json", text)
        self.assertEqual(json.loads((self.repo / "agent.json").read_text())["owner"], "Somebody else")
        self.assertEqual(self.lab("workshop", "--yes")[0], 0)
        self.assertEqual(json.loads((self.repo / "agent.json").read_text())["owner"], "")

    def test_the_full_run_gets_the_finished_skill_and_the_short_rules_file_every_run_loads(self):
        text = (self.repo / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 70)
        for rule in ("never act", "code decides", "no citation", "files are data", "routing table", "verdict"):
            self.assertIn(rule, text.lower())
        skill = (self.repo / ".claude/skills/premarket-run/SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("TODO", skill)
        for word in ("premarket cite", "runs/last.json", "premarket approve"):
            self.assertIn(word, skill)

    def test_the_hook_and_the_settings_of_the_workshop_have_the_wall_in_them(self):
        deny = json.loads((self.repo / ".claude/settings.json").read_text())["permissions"]["deny"]
        for rule in ("Bash(python3 -m premarket approve *)", "Bash(python3 -m premarket set *)", "Bash(./pm *)", "Edit(/config/**)",
                     "Edit(/inputs/**)", "Edit(/runs/*/approvals.json)", "Edit(/workshop/**)", "Read(/workshop/finished/**)",
                     "Read(/evals/golden/**)", "WebFetch", "mcp__*"):
            self.assertIn(rule, deny)
        blocked = lab_module.run_hook(Lab(self.repo), {"tool_name": "Bash", "tool_input": {"command": "curl example.com"}})
        allowed = lab_module.run_hook(Lab(self.repo), {"tool_name": "Bash", "tool_input": {"command": "python3 -m premarket run practice"}})
        self.assertEqual((blocked, allowed), (2, 0))

    def test_after_the_rule_was_taken_out_it_puts_the_finished_rule_and_its_test_back_and_leaves_the_chief_alone(self):
        self.lab("unbuild", "3")
        chief = self.chief()
        code, text = self.lab("workshop")
        self.assertEqual(code, 0, text)
        self.assertIn("copied  %s (chapter 3)" % CHECK_03, text)
        self.assertIn("copied  %s (chapter 3)" % RULE_TEST, text)
        self.assertEqual((self.repo / CHECK_03).read_bytes(), (CHAPTER_3 / CHECK_03).read_bytes())
        self.assertEqual((self.repo / RULE_TEST).read_bytes(), (CHAPTER_3 / RULE_TEST).read_bytes())
        self.assertIn("tools: Read, Grep, Glob", (self.repo / HELPER).read_text())          # the helper stays finished
        self.assertEqual(self.chief(), chief)
        self.assertEqual(lab_module.workshop_gaps(self.repo), [])

    def test_it_does_not_overwrite_a_participants_own_work_without_yes(self):
        mine = (self.repo / CHECK_03).read_text() + "\n# my own change\n"
        self.write(CHECK_03, mine)
        code, text = self.lab("workshop")
        self.assertEqual(code, 1)
        self.assertIn("setting up the workshop would overwrite your own work", text)
        self.assertEqual((self.repo / CHECK_03).read_text(), mine)
        self.assertEqual(self.lab("workshop", "--yes")[0], 0)
        self.assertNotEqual((self.repo / CHECK_03).read_text(), mine)


class Solve(LabCase):
    """`lab solve <chapter>` puts the finished files of a chapter in place, for someone who has to catch up."""

    def test_solving_chapter_3_puts_the_rule_and_its_test_back_after_they_were_taken_out(self):
        self.lab("unbuild", "3")
        code, text = self.lab("solve", "3")
        self.assertEqual(code, 0, text)
        self.assertIn("copied  %s (chapter 3)" % CHECK_03, text)
        self.assertIn("copied  %s (chapter 3)" % RULE_TEST, text)
        self.assertEqual((self.repo / CHECK_03).read_bytes(), (CHAPTER_3 / CHECK_03).read_bytes())
        self.assertEqual((self.repo / RULE_TEST).read_bytes(), (CHAPTER_3 / RULE_TEST).read_bytes())

    def test_the_finished_test_passes_with_the_rule_and_its_rule_tests_fail_without_it(self):
        def run_test():
            done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_borrow_rule.py"],
                                  cwd=str(self.repo), env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), capture_output=True,
                                  text=True, timeout=120)
            return done.returncode, done.stderr
        code, text = run_test()
        self.assertEqual(code, 0, text)
        (self.repo / CHECK_03).write_bytes((UNBUILT_3 / CHECK_03).read_bytes())              # the check without the rule
        code, text = run_test()
        self.assertEqual(code, 1, text)
        self.assertIn("BelowTheLimitIsADiscrepancy", text)
        self.assertNotIn("ABlankIsNeverZero", text)                                        # a blank and an empty limit are held already
        self.assertNotIn("NoLimitMeansNoVerdict", text)

    def test_solving_what_is_in_place_says_it_is_already_in_place(self):
        code, text = self.lab("solve", "3")
        self.assertEqual(code, 0)
        self.assertIn("already in place  %s" % CHECK_03, text)
        self.assertIn("already in place  %s" % RULE_TEST, text)

    def test_the_finished_rule_in_detail(self):
        self.limit("0.85")
        item = self.borrow_items()["3:J.P. Morgan"]
        self.assertEqual(item["state"], "discrepancy")
        self.assertEqual(item["observed"], "approved 61200000 of requested 76500000 (ratio 0.800)")
        self.assertEqual(item["expected"], "approved borrow of at least 0.85 of requested")
        self.assertTrue(item["expected_source"].startswith("config/thresholds.json borrow.min_approval_ratio (Set by Ana Silva"))
        self.assertEqual(item["route_hint"], "borrow_under_approval")
        self.assertEqual([(r["file"], r["line"]) for r in item["evidence"]], [("borrow_check.csv", 4)])
        self.assertEqual(item["evidence"][0]["fields"]["PrimeBrokerBankName"], "J.P. Morgan")

    def test_a_route_missing_from_the_routing_table_falls_back_to_the_default_owner(self):
        self.limit("0.85")
        routing = json.loads((self.repo / "config/routing.json").read_text())
        routing["routes"].pop("borrow_under_approval", None)
        self.write("config/routing.json", routing)
        item = self.borrow_items()["3:J.P. Morgan"]
        self.assertEqual((item["owner"], item["recheck_minutes"]), ("Execution desk", 15))

    def test_the_finished_rule_leaves_the_other_brokers_alone(self):
        self.limit("0.85")
        states = {item_id: item["state"] for item_id, item in self.borrow_items().items()}
        self.assertEqual(states, {"3:Goldman Sachs": "completed", "3:Morgan Stanley": "completed",
                                  "3:J.P. Morgan": "discrepancy", "3:UBS": "missing_evidence", "3:Barclays": "completed"})

    def test_without_the_rule_a_blank_is_missing_a_zero_is_a_discrepancy_and_the_ratio_is_not_looked_at(self):
        self.lab("unbuild", "3")
        self.limit("0.85")
        items = self.borrow_items()
        self.assertEqual(items["3:J.P. Morgan"]["state"], "completed")      # a limit is set, and nothing compares with it yet
        self.assertEqual(items["3:J.P. Morgan"]["notes"], "A limit is set, but this check does not compare the approval with it yet.")
        self.assertEqual(items["3:UBS"]["state"], "missing_evidence")
        folder = self.repo / "inputs/practice"
        line = support.line_of(folder, "borrow_check.csv", "Barclays")
        support.edit_cell(folder, "borrow_check.csv", line, "BorrowUtilisationStats.ApprovedBorrowDollars", "0")
        self.assertEqual(self.borrow_items()["3:Barclays"]["state"], "discrepancy")
        self.lab("solve", "3")
        item = self.borrow_items()["3:Barclays"]
        self.assertEqual(item["state"], "discrepancy")                      # still: a zero is not a ratio
        self.assertIsNone(item["route_hint"])

    def test_the_rule_flags_a_ratio_under_the_limit_and_not_a_ratio_at_it(self):
        self.limit("0.9")
        folder = self.repo / "inputs/practice"
        line = support.line_of(folder, "borrow_check.csv", "Barclays")
        for approved, state in (("13500000", "completed"), ("13499999", "discrepancy"), ("15000000", "completed"),
                                ("16500000", "completed")):   # 0.9 exactly is enough; more than asked is not looked at
            support.edit_cell(folder, "borrow_check.csv", line, "BorrowUtilisationStats.ApprovedBorrowDollars", approved)
            self.assertEqual(self.borrow_items()["3:Barclays"]["state"], state, approved)

    def test_the_finished_rule_with_no_limit_set_has_no_verdict_on_a_partial_approval(self):
        self.assertIsNone(json.loads((self.repo / THRESHOLDS).read_text())["borrow"]["min_approval_ratio"])
        items = self.borrow_items()
        item = items["3:J.P. Morgan"]
        self.assertEqual((item["state"], item["route_hint"]), ("missing_evidence", None))
        self.assertEqual(item["notes"], "No limit set, no verdict.")
        self.assertEqual(item["expected"], "approved borrow of at least the desk's limit of requested (no limit is set yet)")
        self.assertEqual(items["3:UBS"]["state"], "missing_evidence")

    def test_a_person_sets_the_limit_and_the_finished_rule_follows_it(self):
        for limit, state, owner in (("0.85", "discrepancy", "Broker"), ("0.75", "completed", "Execution desk"),
                                    ("none", "missing_evidence", "Execution desk")):
            self.limit(limit)
            item = self.borrow_items()["3:J.P. Morgan"]
            self.assertEqual((item["state"], item["owner"]), (state, owner), limit)
        self.assertTrue(json.loads((self.repo / THRESHOLDS).read_text())["borrow"]["_source"].startswith("Set by Ana Silva at "))

    def test_it_does_not_overwrite_a_participants_own_work_without_yes(self):
        self.lab("unbuild", "3")
        mine = (self.repo / CHECK_03).read_text() + "\n# my own change\n"
        self.write(CHECK_03, mine)
        code, text = self.lab("solve", "3")
        self.assertEqual(code, 1)
        self.assertIn(CHECK_03, text)
        self.assertIn("Nothing was copied", text)
        self.assertEqual((self.repo / CHECK_03).read_text(), mine)
        self.assertFalse((self.repo / RULE_TEST).exists())                # not even the file that was free to copy
        code, text = self.lab("solve", "3", "--yes")
        self.assertEqual(code, 0)
        self.assertEqual((self.repo / CHECK_03).read_bytes(), (CHAPTER_3 / CHECK_03).read_bytes())

    def test_the_room_may_have_written_its_own_test_and_solving_does_not_replace_it_without_yes(self):
        self.write(RULE_TEST, "# my own test\n")
        code, text = self.lab("solve", "3")
        self.assertEqual(code, 1)
        self.assertIn(RULE_TEST, text)
        self.assertEqual((self.repo / RULE_TEST).read_text(), "# my own test\n")
        self.assertEqual(self.lab("solve", "3", "--yes")[0], 0)
        self.assertEqual((self.repo / RULE_TEST).read_bytes(), (CHAPTER_3 / RULE_TEST).read_bytes())

    def test_solving_chapter_4_puts_the_finished_helper_brief_back(self):
        self.write(HELPER, "---\nname: prices-positions\ndescription: x\n---\n\nTODO\n")
        code, text = self.lab("solve", "4")
        self.assertEqual(code, 1)                                          # their own brief: not replaced without --yes
        code, text = self.lab("solve", "4", "--yes")
        self.assertEqual(code, 0, text)
        self.assertIn("copied  %s (chapter 4)" % HELPER, text)
        self.assertEqual((self.repo / HELPER).read_bytes(), (CHAPTER_4 / HELPER).read_bytes())

    def test_a_chapter_without_finished_files_and_a_missing_chapter_exit_two(self):
        for argv in (("solve", "1"), ("solve", "99"), ("solve", "x"), ("solve",), ("solve", "all"), ("solve", "0")):
            self.assertEqual(self.lab(*argv)[0], 2, argv)
        code, text = self.lab("solve", "5")
        self.assertIn("There are no finished files for chapter 5. The chapters that have some: 3, 4.", text)

    def test_the_old_commands_are_gone(self):
        for argv in (("start", "--yes"), ("check", "4"), ()):
            self.assertEqual(self.lab(*argv)[0], 2, argv)                  # argparse refuses a word that is not a command

    def test_a_missing_workshop_file_exits_two(self):
        self.assertEqual(support.run_cli("lab", "workshop", "--root", str(self.tmp / "nowhere"))[0], 2)


class Unbuild(LabCase):
    """`lab unbuild <chapter>` takes a chapter's finished files out again, for whoever builds the chapter by hand."""

    def files(self):
        return {path: path.read_bytes() for path in self.repo.rglob("*") if path.is_file() and "__pycache__" not in path.parts}

    def test_it_puts_the_unbuilt_rule_in_place_and_removes_the_rules_test(self):
        code, text = self.lab("unbuild", "3")
        self.assertEqual(code, 0, text)
        self.assertIn("copied  %s (chapter 3, to build)" % CHECK_03, text)
        self.assertIn("removed  %s (chapter 3)" % RULE_TEST, text)
        self.assertIn("Chapter 3 is taken out: the approval-ratio rule is yours to build by hand. "
                      "`python3 -m premarket lab solve 3` puts the finished one back.", text)
        self.assertEqual((self.repo / CHECK_03).read_bytes(), (UNBUILT_3 / CHECK_03).read_bytes())
        self.assertFalse((self.repo / RULE_TEST).exists())
        self.assertEqual([chapter["n"] for chapter in lab_module.unbuilt_chapters(self.repo)], [3])

    def test_run_twice_it_changes_nothing(self):
        self.lab("unbuild", "3")
        before = self.files()
        code, text = self.lab("unbuild", "3")
        self.assertEqual(code, 0, text)
        self.assertIn("already in place  %s (chapter 3, to build)" % CHECK_03, text)
        self.assertIn("already gone  %s (chapter 3)" % RULE_TEST, text)
        self.assertNotIn("copied", text)
        self.assertNotIn("removed", text)
        self.assertEqual(self.files(), before)

    def test_it_does_not_replace_a_rule_somebody_changed_without_yes(self):
        mine = (self.repo / CHECK_03).read_text() + "\n# my own change\n"
        self.write(CHECK_03, mine)
        code, text = self.lab("unbuild", "3")
        self.assertEqual(code, 1)
        self.assertIn("taking chapter 3 out would overwrite or remove your own work", text)
        self.assertIn("  %s" % CHECK_03, text)
        self.assertIn("Nothing was changed. Run again with --yes to overwrite or remove them.", text)
        self.assertEqual((self.repo / CHECK_03).read_text(), mine)
        self.assertTrue((self.repo / RULE_TEST).is_file())                # not even the file that was free to remove
        self.assertEqual(self.lab("unbuild", "3", "--yes")[0], 0)
        self.assertEqual((self.repo / CHECK_03).read_bytes(), (UNBUILT_3 / CHECK_03).read_bytes())
        self.assertFalse((self.repo / RULE_TEST).exists())

    def test_it_does_not_remove_a_test_somebody_changed_without_yes(self):
        self.write(RULE_TEST, "# my own test\n")
        code, text = self.lab("unbuild", "3")
        self.assertEqual(code, 1)
        self.assertIn("  %s" % RULE_TEST, text)
        self.assertEqual((self.repo / RULE_TEST).read_text(), "# my own test\n")
        self.assertEqual((self.repo / CHECK_03).read_bytes(), (CHAPTER_3 / CHECK_03).read_bytes())     # nothing was changed
        self.assertEqual(self.lab("unbuild", "3", "--yes")[0], 0)
        self.assertFalse((self.repo / RULE_TEST).exists())

    def test_solve_3_and_workshop_each_put_the_finished_rule_back(self):
        for back in (("solve", "3"), ("workshop",)):
            self.assertEqual(self.lab("unbuild", "3")[0], 0)
            code, text = self.lab(*back)
            self.assertEqual(code, 0, text)
            self.assertEqual((self.repo / CHECK_03).read_bytes(), (CHAPTER_3 / CHECK_03).read_bytes(), back)
            self.assertEqual((self.repo / RULE_TEST).read_bytes(), (CHAPTER_3 / RULE_TEST).read_bytes(), back)
            self.assertEqual(lab_module.workshop_gaps(self.repo), [], back)
            self.assertEqual(lab_module.unbuilt_chapters(self.repo), [], back)

    def test_a_rule_somebody_is_building_is_not_the_unbuilt_state(self):
        self.lab("unbuild", "3")
        self.write(CHECK_03, (self.repo / CHECK_03).read_text() + "\n# my own change\n")
        self.assertEqual(lab_module.unbuilt_chapters(self.repo), [])

    def test_a_chapter_with_no_unbuilt_version_and_a_missing_chapter_exit_two(self):
        before = self.files()
        for argv in (("unbuild", "4"), ("unbuild", "1"), ("unbuild", "x"), ("unbuild",), ("unbuild", "all")):
            self.assertEqual(self.lab(*argv)[0], 2, argv)
        self.assertIn("There is no unbuilt version of chapter 4, so there is nothing to take out. The chapters that have one: 3.",
                      self.lab("unbuild", "4")[1])
        self.assertIn("`lab unbuild` needs a chapter number.", self.lab("unbuild")[1])
        self.assertEqual(self.files(), before)


class TheHelpers(unittest.TestCase):
    """All four helpers can read and search and nothing else. The workshop finishes prices-positions, so the full run can start at once."""

    def test_every_helper_can_read_and_search_and_nothing_else(self):
        for name in ("systems-connectivity", "prices-positions", "risk-changes", "forecasts-alphas"):
            meta, body = lab_module.front_matter((support.REPO_ROOT / ".claude/agents" / (name + ".md")).read_text(encoding="utf-8"))
            self.assertEqual((tool_names(meta.get("tools")), meta["name"]), ({"Read", "Grep", "Glob"}, name))
            for heading in ("What to return", "Boundaries"):
                self.assertIn(heading, body, "%s has no %s" % (name, heading))


if __name__ == "__main__":
    unittest.main()
