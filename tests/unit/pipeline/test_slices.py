"""Evidence slices: each helper's own part of the evidence sheet, written by code in the same step as the sheet, before the agent starts."""
from __future__ import annotations

import json
import unittest

import support
from premarket.agent import run as agent_run
from premarket.pipeline import slices
from premarket.pipeline.runner import build_evidence
from premarket.core.states import COMPLETED, NOT_APPLICABLE


class WhatASliceHolds(support.TempCase):
    def setUp(self):
        super().setUp()
        self.evidence = build_evidence("practice", support.INPUTS)

    def slice(self, stream):
        return slices.build_slice(self.evidence, stream)

    def test_each_slice_holds_the_items_of_its_own_stream_that_are_not_simply_in_order(self):
        seen = set()
        for stream in agent_run.HELPERS:
            piece = self.slice(stream)
            self.assertEqual((piece["scenario"], piece["stream"]), ("practice", stream))
            self.assertTrue(piece["items"], stream)
            for item in piece["items"]:
                check = next(c for c in self.evidence["checks"] if item in c["items"] or item["item_id"] in [i["item_id"] for i in c["items"]])
                self.assertEqual(check["stream"], stream)
                self.assertTrue(item["state"] not in (COMPLETED, NOT_APPLICABLE) or item["needs_agent_review"], item["item_id"])
                self.assertEqual(item["check_name"], check["name"])
                seen.add(item["item_id"])
        flagged = {item["item_id"] for check in self.evidence["checks"] for item in check["items"]
                   if item["state"] not in (COMPLETED, NOT_APPLICABLE) or item["needs_agent_review"]}
        self.assertEqual(seen, flagged)                      # nothing is lost, and nothing is in two slices

    def test_an_item_carries_what_the_engine_saw_what_it_expected_and_the_rows_with_their_cells(self):
        (ubs,) = [item for item in self.slice("prices-positions")["items"] if item["item_id"] == "3:UBS"]
        self.assertEqual(ubs["state"], "missing_evidence")
        self.assertIn("approved is empty", ubs["observed"])
        (row,) = ubs["evidence"]
        self.assertEqual((row["file"], row["line"], row["fields"]["PrimeBrokerBankName"]), ("borrow_check.csv", 5, "UBS"))

    def test_the_markets_and_the_threads_that_touch_the_slice_come_with_it_and_the_rest_do_not(self):
        piece = self.slice("forecasts-alphas")
        self.assertEqual([m["mic"] for m in piece["markets"]], [m["mic"] for m in self.evidence["markets"]])
        wanted = {item["item_id"] for item in piece["items"]}
        for thread in piece["threads"]:
            self.assertTrue(wanted & set(thread["item_ids"]))
        self.assertTrue(all(any(t["thread_id"] == o["thread_id"] for o in self.evidence["threads"]) for t in piece["threads"]))
        self.assertEqual(self.slice("risk-changes")["threads"] == [], not any(
            {i["item_id"] for i in self.slice("risk-changes")["items"]} & set(t["item_ids"]) for t in self.evidence["threads"]))

    def test_the_count_of_items_in_order_is_kept_so_the_helper_knows_nothing_was_hidden(self):
        piece = self.slice("systems-connectivity")
        everything = sum(len(c["items"]) for c in self.evidence["checks"] if c["stream"] == "systems-connectivity")
        self.assertEqual(piece["items_in_order"] + len(piece["items"]), everything)

    def test_a_stream_with_nothing_to_look_into_still_gets_a_slice(self):
        quiet = dict(self.evidence, checks=[dict(c, items=[dict(i, state=COMPLETED, needs_agent_review=False) for i in c["items"]])
                                            for c in self.evidence["checks"]])
        self.assertEqual(slices.build_slice(quiet, "risk-changes")["items"], [])
        self.assertEqual(len(slices.write_slices(quiet, self.tmp / "runs")), 4)

    def test_a_slice_says_it_was_written_by_code_and_that_the_engines_states_stand(self):
        self.assertIn("Written by code before the agent started", self.slice("prices-positions")["note"])


class WhereTheyAreWritten(support.TempCase):
    def test_the_engine_writes_the_four_slices_in_the_same_step_as_the_sheet_before_any_agent(self):
        runs = self.tmp / "runs"
        code, text = support.run_cli("run", "practice", "--runs-dir", str(runs), "--inputs-dir", str(support.INPUTS))
        self.assertEqual(code, 0, text)
        folder = runs / "practice" / "evidence"
        # the four slices, and the folder of the settings the evidence was judged under (premarket/pipeline/staleness.py)
        self.assertEqual(sorted(path.name for path in folder.iterdir() if path.is_file()), sorted("%s.json" % name for name in agent_run.HELPERS))
        self.assertEqual(sorted(path.name for path in folder.iterdir() if path.is_dir()), ["settings"])
        sheet = json.loads((runs / "practice" / "evidence.json").read_text(encoding="utf-8"))
        for name in agent_run.HELPERS:
            piece = json.loads((folder / ("%s.json" % name)).read_text(encoding="utf-8"))
            self.assertEqual(piece, json.loads(json.dumps(slices.build_slice(sheet, name))))
            self.assertIn("evidence/%s.json" % name, text)               # `run` says it wrote them
            self.assertLess((folder / ("%s.json" % name)).stat().st_size, 80 * 1024)       # small enough to read once

    def test_a_run_again_replaces_them_with_the_new_evidence(self):
        runs = self.tmp / "runs"
        support.run_cli("run", "practice", "--runs-dir", str(runs), "--inputs-dir", str(support.INPUTS))
        path = runs / "practice" / "evidence" / "prices-positions.json"
        path.write_text("stale", encoding="utf-8")
        support.run_cli("run", "practice", "--runs-dir", str(runs), "--inputs-dir", str(support.INPUTS))
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["stream"], "prices-positions")

    def test_a_recheck_that_runs_the_engine_again_writes_them_too(self):
        runs = self.tmp / "runs"
        code, text = support.run_cli("recheck", "practice", "--runs-dir", str(runs), "--inputs-dir", str(support.INPUTS))
        self.assertEqual(code, 0, text)
        self.assertTrue((runs / "practice" / "evidence" / "forecasts-alphas.json").is_file())

    def test_the_agent_reads_a_slice_and_cannot_write_one(self):
        from guard_support import decide
        self.assertEqual(decide("Read", file_path="runs/practice/evidence/prices-positions.json")[0], 0)
        for tool in ("Write", "Edit", "MultiEdit"):
            self.assertEqual(decide(tool, headless=True, file_path="runs/practice/evidence/prices-positions.json")[0], 2, tool)

    def test_every_helper_and_skill_says_to_read_its_slice_once_and_not_to_search_the_whole_sheet(self):
        for name in agent_run.HELPERS:
            text = (support.REPO_ROOT / (".claude/agents/%s.md" % name)).read_text(encoding="utf-8")
            self.assertIn("runs/<scenario>/evidence/%s.json" % name, text)
            self.assertIn("Read it once", text)
            self.assertIn("Do not search `runs/<scenario>/evidence.json`", text)
            self.assertIn("List files with Glob, never `ls`", text)
        chief = (support.REPO_ROOT / ".claude/skills/premarket-run/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("`runs/<scenario>/evidence/<stream>.json`, written by code before you started and read once", chief)
        for path in sorted((support.REPO_ROOT / ".claude" / "skills").glob("*/SKILL.md")):
            if path.parent.name in ("extend-agent", "premarket-run", "escalation-draft"):
                continue
            self.assertIn("Read your evidence slice once, `runs/<day>/evidence/", path.read_text(encoding="utf-8"), path.parent.name)


if __name__ == "__main__":
    unittest.main()
