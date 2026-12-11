"""Steps 1 to 6 as a visible pipeline: the step lines, --until, the run record, history and phases."""
from __future__ import annotations

import json
import re
import unittest

import support
from premarket.pipeline.steps import STEP_FUNCTIONS, Run, load_workflow, run_steps, steps_table

STEP_LINE = re.compile(r"^([1-6]) (trigger|context|load|checks|classify|findings) +\S")


class StepLines(support.TempCase):
    def run_scenario(self, scenario="worst_case", *extra):
        return self.real("run", scenario, *extra)

    def step_lines(self, text):
        return [line for line in text.splitlines() if STEP_LINE.match(line)]

    def test_six_step_lines_then_the_sheet(self):
        code, text = self.run_scenario()
        self.assertEqual(code, 0)
        lines = self.step_lines(text)
        self.assertEqual([line[:2] for line in lines], ["1 ", "2 ", "3 ", "4 ", "5 ", "6 "])
        self.assertEqual(lines[0], "1 trigger   auto-phase run for worst_case, trading date 2026-11-04")
        self.assertEqual(lines[1], "2 context   6 markets: 4 pre-open, 2 in session; 1 not due for connections yet")
        self.assertRegex(lines[2], r"^3 load      22 files, 126 rows, identifiers kept as text$")
        self.assertEqual(lines[3], "4 checks    18 checks ran in code")
        gap = support.ratio_gap()   # until the rule of chapter 3 is built, J.P. Morgan reads completed: one more completed, one discrepancy fewer
        self.assertEqual(lines[4], "5 classify  105 items: %d completed, %d discrepancy, 13 missing evidence, "
                                   "4 known explanation, 10 not yet due, 4 not applicable" % (49 + gap, 25 - gap))
        self.assertRegex(lines[5], r"^6 findings  %d flags with file and line, 8 candidate threads -> .*evidence\.md$" % (42 - gap))
        self.assertLess(text.index("6 findings"), text.index("Pre-market checks: worst_case"))

    def test_each_step_is_said_the_moment_it_is_done_before_the_next_begins(self):
        run = Run("best_case", str(support.INPUTS), out_dir=str(self.runs))
        said = []
        run_steps(run, 6, done=lambda step: said.append((step["n"], step["key"], len(run.results))))
        self.assertEqual(said, [(1, "trigger", 1), (2, "context", 2), (3, "load", 3), (4, "checks", 4), (5, "classify", 5),
                                (6, "findings", 6)])

    def test_the_step_names_come_from_workflow_json(self):
        flow = load_workflow()
        self.assertEqual(len(flow["steps"]), 16)
        self.run_scenario("best_case")
        record = json.loads((self.runs / "best_case" / "run.json").read_text())
        self.assertEqual([step["name"] for step in record["steps"]],
                         [step["name"] for step in flow["steps"][:6]])
        self.assertEqual([step["key"] for step in record["steps"]],
                         ["trigger", "context", "load", "checks", "classify", "findings"])

    def test_until_stops_after_that_step_and_prints_only_those_lines(self):
        for until in range(1, 7):
            with self.subTest(until=until):
                code, text = self.run_scenario("best_case", "--until", str(until))
                self.assertEqual(code, 0)
                lines = [line for line in text.splitlines() if line.strip()]
                if until < 6:
                    self.assertEqual(len(lines), until)
                    self.assertTrue(all(STEP_LINE.match(line) for line in lines))
                    self.assertNotIn("Pre-market checks", text)
                else:
                    self.assertIn("Pre-market checks", text)

    def test_until_writes_evidence_only_from_step_5(self):
        folder = self.runs / "best_case"
        for until, evidence in ((1, False), (2, False), (3, False), (4, False), (5, True), (6, True)):
            with self.subTest(until=until):
                self.run_scenario("best_case", "--until", str(until))
                self.assertTrue((folder / "run.json").is_file())
                self.assertEqual((folder / "evidence.json").is_file(), evidence)
                self.assertEqual((folder / "evidence.md").is_file(), evidence)

    def test_until_must_be_from_1_to_6(self):
        for bad in ("0", "7"):
            code, text = self.run_scenario("best_case", "--until", bad)
            self.assertEqual(code, 2)

    def test_steps_command_prints_the_sixteen_steps(self):
        code, text = support.run_cli("steps")
        self.assertEqual(code, 0)
        rows = text.strip().splitlines()
        self.assertEqual(len(rows), 17)  # header and 16 steps
        self.assertEqual([row.split()[0] for row in rows[1:]], [str(n) for n in range(1, 17)])
        self.assertIn("python3 -m premarket approve <scenario> <draft> --by <name>", rows[13])
        self.assertEqual(len(steps_table()), 17)


class RunRecord(support.TempCase):
    def test_run_json_has_the_run_id_phase_steps_inputs_and_totals(self):
        self.real("run", "worst_case")
        record = json.loads((self.runs / "worst_case" / "run.json").read_text())
        self.assertRegex(record["run_id"], r"^worst_case-\d{8}T\d{6}Z$")
        for key in ("scenario", "phase", "started_at", "finished_at", "steps", "inputs", "totals"):
            self.assertIn(key, record)
        self.assertEqual((record["scenario"], record["phase"]), ("worst_case", "auto"))
        self.assertEqual(len(record["steps"]), 6)
        self.assertEqual(len(record["inputs"]), 22)
        first = record["inputs"][0]
        self.assertEqual(sorted(first), ["file", "rows", "sha256"])
        self.assertRegex(first["sha256"], r"^[0-9a-f]{12}$")
        self.assertEqual(record["totals"]["items"], 105)
        last = json.loads((self.runs / "last.json").read_text())
        self.assertEqual(last, {"scenario": "worst_case", "run_id": record["run_id"]})

    def test_input_hashes_follow_the_file_contents(self):
        folder = self.copy_scenario("worst_case")
        self.cli("run", "worst_case")
        before = {i["file"]: i["sha256"] for i in json.loads((self.runs / "worst_case" / "run.json").read_text())["inputs"]}
        support.edit_cell(folder, "borrow_check.csv", 7, "BorrowUtilisationStats.ApprovedBorrowDollars", "1")
        self.cli("run", "worst_case")
        after = {i["file"]: i["sha256"] for i in json.loads((self.runs / "worst_case" / "run.json").read_text())["inputs"]}
        self.assertNotEqual(before["borrow_check.csv"], after["borrow_check.csv"])
        self.assertEqual(before["alerts_check.csv"], after["alerts_check.csv"])

    def test_a_second_run_moves_the_first_into_history_and_never_overwrites_it(self):
        self.real("run", "best_case")
        folder = self.runs / "best_case"
        first = json.loads((folder / "run.json").read_text())["run_id"]
        first_evidence = (folder / "evidence.json").read_text()
        self.real("run", "best_case")
        second = json.loads((folder / "run.json").read_text())["run_id"]
        self.real("run", "best_case")
        history = sorted(p.name for p in (folder / "history").iterdir())
        self.assertEqual(len(history), 2)
        self.assertIn(first, history[0])
        self.assertNotEqual(first, second)
        self.assertEqual((folder / "history" / history[0] / "evidence.json").read_text(), first_evidence)
        self.assertTrue((folder / "history" / history[0] / "run.json").is_file())
        self.assertEqual(json.loads((self.runs / "last.json").read_text())["run_id"],
                         json.loads((folder / "run.json").read_text())["run_id"])

    def test_the_first_run_has_no_history(self):
        self.real("run", "best_case")
        self.assertFalse((self.runs / "best_case" / "history").exists())


class Phases(support.TempCase):
    def states(self, scenario, *extra):
        self.real("run", scenario, *extra)
        evidence = json.loads((self.runs / scenario / "evidence.json").read_text())
        return support.items_of(evidence), evidence

    def test_post_open_makes_every_trading_market_due_for_checks_14_and_16(self):
        items, evidence = self.states("best_case", "--phase", "post-open")
        for check in ("14", "16"):
            for market in evidence["markets"]:
                self.assertEqual(items["%s:%s" % (check, market["mic"])]["state"], "missing_evidence")
        self.assertEqual({m["phase"] for m in evidence["markets"]}, {"in_session"})
        self.assertEqual(support.check_states_of(evidence)["14"], "missing_evidence")
        self.assertEqual(support.check_states_of(evidence)["16"], "missing_evidence")
        self.assertEqual(evidence["phase"], "post-open")

    def test_pre_open_makes_every_trading_market_pre_open(self):
        items, evidence = self.states("worst_case", "--phase", "pre-open")
        self.assertEqual({m["phase"] for m in evidence["markets"]}, {"pre_open"})
        self.assertTrue(all(items["14:%s" % m["mic"]]["state"] == "not_yet_due" for m in evidence["markets"]))

    def test_auto_is_per_market_as_before(self):
        items, evidence = self.states("worst_case")
        self.assertEqual(items["14:XNAS"]["state"], "missing_evidence")
        self.assertEqual(items["14:XLON"]["state"], "not_yet_due")
        self.assertTrue(all(not m["phase_forced"] for m in evidence["markets"]))

    def test_the_phase_is_in_step_1_and_in_run_json(self):
        code, text = self.real("run", "best_case", "--phase", "post-open")
        self.assertIn("1 trigger   post-open run for best_case", text)
        self.assertEqual(json.loads((self.runs / "best_case" / "run.json").read_text())["phase"], "post-open")
        code, text = self.real("run", "best_case", "--phase", "pre-open")
        self.assertIn("1 trigger   pre-open run for best_case", text)

    def test_a_holiday_market_stays_a_holiday(self):
        folder = self.copy_scenario("best_case")
        support.edit_cell(folder, "trading_hours.csv", 5, "TradingHours.IsValidDay", "False")
        self.cli("run", "best_case", "--phase", "post-open")
        evidence = json.loads((self.runs / "best_case" / "evidence.json").read_text())
        nas = next(m for m in evidence["markets"] if m["mic"] == "XNAS")
        self.assertEqual(nas["phase"], "holiday")

    def test_phase_must_be_one_of_the_three(self):
        code, text = self.real("run", "best_case", "--phase", "noon")
        self.assertEqual(code, 2)


PHASES = [("Code finds what is wrong", [1, 2, 3, 4, 5, 6]),
          ("The AI explains, code checks the AI", [7, 8, 9, 10, 11, 12]),
          ("People decide, code remembers", [13, 14, 15, 16])]
THE_STEPS = [("trigger", "Start", "code"), ("context", "Market clocks", "code"), ("load", "Read the data", "code"),
             ("checks", "Run the checks", "code"), ("classify", "Give each item an outcome", "code"), ("findings", "Set each status", "code"),
             ("chief", "Lead agent", "agent"), ("investigate", "Helpers investigate", "agent"), ("correlate", "Link the findings", "agent"),
             ("drafts", "Draft the message", "agent"), ("cite", "Number check", "code"), ("judge", "Judges", "agent"),
             ("approval", "Approve the words", "person"), ("hold_or_trade", "Hold or trade", "person"), ("recheck", "Recheck", "code"),
             ("remember", "Remember", "code")]


class TheSixteenSteps(unittest.TestCase):
    """The owner's approved mapping: sixteen steps in three phases, each step's key, title and who does it."""

    def test_the_steps_are_the_approved_sixteen_in_order(self):
        steps = load_workflow()["steps"]
        self.assertEqual([(step["key"], step["name"], step["who"]) for step in steps], THE_STEPS)
        self.assertEqual([step["n"] for step in steps], list(range(1, 17)))

    def test_the_three_phases_have_the_owners_titles_and_their_steps_in_order(self):
        flow = load_workflow()
        self.assertEqual([(block["id"], block["name"], block["steps"]) for block in flow["blocks"]],
                         [(n, name, numbers) for n, (name, numbers) in enumerate(PHASES, start=1)])
        for block in flow["blocks"]:
            self.assertTrue(block["message"].strip(), block["id"])
            self.assertEqual([step["block"] for step in flow["steps"] if step["n"] in block["steps"]], [block["id"]] * len(block["steps"]))

    def test_the_drafts_come_before_the_number_check_and_the_judge_after_it(self):
        keys = [step["key"] for step in load_workflow()["steps"]]
        self.assertLess(keys.index("drafts"), keys.index("cite"))
        self.assertLess(keys.index("cite"), keys.index("judge"))
        self.assertLess(keys.index("judge"), keys.index("approval"))

    def test_the_part_of_the_workflow_that_the_run_command_computes_is_steps_one_to_six(self):
        self.assertEqual([function.__name__ for function in STEP_FUNCTIONS], [key for key, _, _ in THE_STEPS[:6]])

    def test_every_step_says_what_it_does_what_it_writes_what_dies_without_it_and_what_production_adds(self):
        for step in load_workflow()["steps"]:
            for field in ("plain", "command", "dies_without", "production"):
                self.assertTrue(str(step[field]).strip(), (step["n"], field))
            self.assertIn("writes", step)
        no_file = [step["key"] for step in load_workflow()["steps"] if not step["writes"]]
        self.assertEqual(no_file, ["chief", "investigate"])      # the Chief and its helpers write through the steps that follow


if __name__ == "__main__":
    unittest.main()
