"""Validation on every step (premarket/validation.py): what each step checked, whether it held, and what was seen."""
from __future__ import annotations

import json
import unittest

import support
from premarket import validation
from premarket.runner import build_evidence

DICTIONARY = json.loads((support.REPO_ROOT / "config" / "dictionary.json").read_text(encoding="utf-8"))
ROUTING = json.loads((support.REPO_ROOT / "config" / "routing.json").read_text(encoding="utf-8"))
NO_LIMIT = support.config_with({"borrow.min_approval_ratio": None})


def evidence():
    return build_evidence("practice", support.INPUTS, NO_LIMIT)


def run_record():
    return {"run_id": "practice-20261104T074500Z", "started_at": "2026-11-04T07:45:00Z", "finished_at": "2026-11-04T07:45:03Z",
            "inputs": [{"file": name, "rows": 3, "sha256": "x"} for name in sorted(DICTIONARY["files"])]}


class TheCodeSteps(unittest.TestCase):
    def test_a_step_with_nothing_to_read_has_no_validation(self):
        for n in range(1, 14):
            self.assertIsNone(validation.validate(n), n)

    def test_a_step_that_is_not_in_the_pipeline_has_none_to_make_up(self):
        self.assertIsNone(validation.validate(14, evidence=evidence(), run=run_record()))
        self.assertIsNone(validation.validate(0, evidence=evidence(), run=run_record()))

    def test_the_run_record_is_saved(self):
        self.assertTrue(validation.validate(1, run=run_record())["ok"])
        broken = dict(run_record(), finished_at=None)
        found = validation.validate(1, run=broken)
        self.assertFalse(found["ok"])
        self.assertIn("no complete run record", found["detail"])

    def test_every_market_has_a_phase(self):
        sheet = evidence()
        self.assertTrue(validation.validate(2, evidence=sheet)["ok"])
        sheet["markets"][0]["phase"] = "unknown"
        found = validation.validate(2, evidence=sheet)
        self.assertEqual((found["ok"], found["detail"]), (False, "XLON has no phase, so its checks cannot say whether they are due."))

    def test_columns_and_row_counts_are_checked_against_the_dictionary(self):
        headers = validation.input_headers(support.INPUTS / "practice")
        found = validation.validate(3, run=run_record(), dictionary=DICTIONARY, headers=headers)
        self.assertEqual((found["ok"], found["check"]), (True, "Columns and row counts match the dictionary"))
        shifted = dict(headers, **{"borrow_check.csv": ["PrimeBrokerBankName"]})
        found = validation.validate(3, run=run_record(), dictionary=DICTIONARY, headers=shifted)
        self.assertEqual((found["ok"], found["detail"]), (False, "borrow_check.csv: columns BorrowUtilisationStats.ApprovedBorrowDollars and "
                                                                 "BorrowUtilisationStats.RequestedBorrowDollars are missing."))
        empty = run_record()
        empty["inputs"][0]["rows"] = 0
        self.assertIn("has no rows", validation.validate(3, run=empty, dictionary=DICTIONARY, headers=headers)["detail"])

    def test_each_check_shows_the_rows_it_read(self):
        sheet = evidence()
        self.assertTrue(validation.validate(4, evidence=sheet)["ok"])
        sheet["checks"][0]["items"][0]["evidence"] = []
        found = validation.validate(4, evidence=sheet)
        self.assertEqual((found["ok"], found["detail"]), (False, "0:XLON cite no row they read."))

    def test_every_item_has_exactly_one_state_and_says_which_rule_decided_it(self):
        sheet = evidence()
        self.assertTrue(validation.validate(5, evidence=sheet)["ok"])
        sheet["checks"][0]["items"][0]["rule"] = {}
        self.assertIn("0:XLON has no state or no rule", validation.validate(5, evidence=sheet)["detail"])
        sheet = evidence()
        sheet["checks"][0]["items"].append(dict(sheet["checks"][0]["items"][0]))
        self.assertIn("0:XLON appears twice", validation.validate(5, evidence=sheet)["detail"])

    def test_every_flag_cites_its_file_and_line(self):
        sheet = evidence()
        self.assertTrue(validation.validate(6, evidence=sheet)["ok"])
        flagged = next(item for check in sheet["checks"] for item in check["items"] if item["state"] == "discrepancy")
        flagged["evidence"] = [{"file": "x.csv", "line": None, "fields": {}}]
        self.assertFalse(validation.validate(6, evidence=sheet)["ok"])


class TheAgentAndPersonSteps(unittest.TestCase):
    def doc(self):
        return {"findings": [{"finding_id": "F-1", "item_ids": ["3:UBS"], "citations": [{"file": "borrow_check.csv", "line": 5}]}]}

    def test_the_run_has_a_time_and_cost_limit(self):
        card = json.loads((support.REPO_ROOT / "agent.json").read_text(encoding="utf-8"))
        self.assertTrue(validation.validate(7, card=card, findings_doc=self.doc())["ok"])
        card["run"].pop("max_budget_usd")
        found = validation.validate(7, card=card, findings_doc=self.doc())
        self.assertEqual((found["ok"], found["detail"]), (False, "The job card has no usable max_budget_usd, so the run's time and cost are not capped by it."))

    def test_the_chief_has_its_skills_each_with_the_form_of_its_answer(self):
        card = json.loads((support.REPO_ROOT / "agent.json").read_text(encoding="utf-8"))
        found = validation.validate(7, card=card, findings_doc=self.doc())
        self.assertEqual(found["check"], "The run has a time and cost limit, and the Chief has its skills")
        self.assertEqual(found["detail"], "The run stops at 100 turns, 30 minutes and $10 (agent.json), and the Chief has its 7 skills, each with the form of its answer.")
        from premarket import skills
        library = skills.Library(chief={}, skills={}, drafter={})
        found = validation.validate(7, card=card, findings_doc=self.doc(), library=library)
        self.assertEqual(found["ok"], False)
        self.assertIn("the skill library is missing: the Chief has no schema to hold a finding to", found["detail"])

    def test_every_fact_cites_a_file_and_a_line(self):
        self.assertTrue(validation.validate(8, findings_doc=self.doc())["ok"])
        doc = self.doc()
        doc["findings"][0]["citations"] = [{"file": "borrow_check.csv"}]
        self.assertEqual(validation.validate(8, findings_doc=doc)["detail"], "F-1: a citation is missing its file or its line.")

    def test_a_link_between_findings_names_its_evidence(self):
        sheet = evidence()
        doc = {"findings": [{"finding_id": "F-T2", "item_ids": ["2:AAPL.OQ", "2b:MT-0004514"],
                             "citations": [{"file": "position_extractor.csv", "line": 5}, {"file": "manual_trades_check.csv", "line": 4}]}]}
        self.assertTrue(validation.validate(9, evidence=sheet, findings_doc=doc)["ok"])
        doc["findings"][0]["citations"] = [{"file": "position_extractor.csv", "line": 5}]
        found = validation.validate(9, evidence=sheet, findings_doc=doc)
        self.assertEqual((found["ok"], found["detail"]), (False, "finding F-T2 joins items but cites fewer rows than items."))

    def test_every_number_matches_its_source(self):
        good = {"ok": True, "counts": {"citations_checked": 12, "citations_resolved": 12, "numbers_not_in_sources": 0}}
        self.assertEqual(validation.validate(10, citation=good)["detail"], "12 of 12 citations reopened and held; no number is missing from its source.")
        bad = {"ok": False, "counts": {"citations_checked": 12, "citations_resolved": 11, "numbers_not_in_sources": 2}}
        self.assertEqual(validation.validate(10, citation=bad)["detail"], "11 of 12 citations held and 2 numbers are not in their source.")

    def test_the_owner_comes_from_the_table(self):
        found = validation.validate(11, drafts_list=[{"owner": "ATI"}, {"owner": "Broker"}], routing=ROUTING)
        self.assertEqual((found["ok"], found["detail"]), (True, "2 drafts, and each owner is in the routing table."))
        found = validation.validate(11, drafts_list=[{"owner": "The Intern"}], routing=ROUTING)
        self.assertEqual((found["ok"], found["detail"]), (False, "The Intern is not an owner in config/routing.json."))

    def test_every_decision_records_a_name_a_time_and_the_exact_text(self):
        good = [{"draft": "ATI.md", "by": "Ana Silva", "at": "2026-12-01T10:00:00Z", "sha256": "ab", "decision": "approved"}]
        self.assertTrue(validation.validate(12, approvals=good)["ok"])
        self.assertEqual(validation.validate(12, approvals=[dict(good[0], sha256="")])["detail"],
                         "ATI.md: a decision is missing its name, its time or the text it was made on.")

    def test_only_changes_go_forward_on_a_recheck(self):
        text = "## Resolved (open -> completed): 0\n## New (completed or absent -> open): 0\n## Changed state: 0\n## Unchanged open items: 3\n"
        self.assertTrue(validation.validate(13, changes=text)["ok"])
        self.assertFalse(validation.validate(13, changes="# Changes\n")["ok"])


if __name__ == "__main__":
    unittest.main()
