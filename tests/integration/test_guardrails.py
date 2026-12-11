"""cite, recheck and score cannot be fooled: fresh evidence, strict citations, visible downgrades, no leaks."""
from __future__ import annotations

import copy
import json
import unittest

import support
from premarket.pipeline.runner import build_evidence, write_evidence

SCENARIO = "worst_case"


class GuardrailCase(support.TempCase):
    def setUp(self):
        super().setUp()
        self.evidence = build_evidence(SCENARIO, support.INPUTS)
        write_evidence(self.evidence, self.runs)
        self.clean = support.clean_findings(self.evidence)

    def verify(self, document, data=None):
        (self.runs / SCENARIO / "findings.json").write_text(json.dumps(document), encoding="utf-8")
        code, text = support.run_cli("cite", SCENARIO, "--inputs-dir", str(data or support.INPUTS),
                                     "--runs-dir", str(self.runs))
        result = json.loads((self.runs / SCENARIO / "citation_check.json").read_text())
        return code, text, result

    def finding(self, document, item_id):
        return next(f for f in document["findings"] if item_id in f["item_ids"])

    def rules(self, result):
        return [f["rule"] for f in result["failures"]]


class FreshEvidence(GuardrailCase):
    """Item 1: cite, recheck and score rebuild the evidence from data/ every time."""

    def fake_evidence_file(self, scenario):
        path = self.runs / scenario / "evidence.json"
        fake = json.loads(path.read_text())
        for check in fake["checks"]:
            check["state"] = "completed"
            for item in check["items"]:
                item["state"] = "completed"
                item["needs_agent_review"] = False
        path.write_text(json.dumps(fake))

    def test_an_evidence_file_rewritten_to_completed_with_empty_findings_fails_verify(self):
        self.fake_evidence_file(SCENARIO)
        code, text, result = self.verify({"scenario": SCENARIO, "findings": [], "reviewed": []})
        self.assertEqual(code, 1)
        self.assertGreater(len(result["uncovered_items"]), 30)
        rewritten = json.loads((self.runs / SCENARIO / "evidence.json").read_text())
        self.assertEqual(support.check_states_of(rewritten), support.check_states_of(self.evidence))

    def test_verify_sees_an_input_edited_after_the_last_run(self):
        data = self.copy_scenario(SCENARIO).parent
        self.verify(self.clean, data)  # the evidence file in out/ is now from the original data
        folder = data / SCENARIO
        support.edit_cell(folder, "borrow_check.csv", support.line_of(folder, "borrow_check.csv", "Barclays"),
                          "BorrowUtilisationStats.ApprovedBorrowDollars", "0")
        code, text, result = self.verify(self.clean, data)
        self.assertEqual(code, 1)
        self.assertEqual(result["uncovered_items"], ["3:Barclays"])

    def test_diff_ignores_a_faked_evidence_file(self):
        for scenario in ("worst_case", "worst_case_t2"):
            write_evidence(build_evidence(scenario, support.INPUTS), self.runs)
            self.fake_evidence_file(scenario)
        code, text = support.run_cli("recheck", "worst_case", "worst_case_t2", "--inputs-dir", str(support.INPUTS),
                                     "--runs-dir", str(self.runs), "--config", support.config_with(support.ACCEPTANCE_SETTINGS))
        self.assertEqual(code, 0)
        self.assertIn("## Resolved (open -> completed): 6", text)
        self.assertIn("## New (completed or absent -> open): 2", text)

    def test_score_ignores_a_faked_evidence_file(self):
        self.fake_evidence_file(SCENARIO)
        code, text = support.run_cli("score", SCENARIO, "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs))
        self.assertEqual(code, 0)
        self.assertIn("Engine check states   18/18", text)


class CitationRules(GuardrailCase):
    """Item 2: a CSV is cited by field and value, never by quote. Context quotes are at least 12 characters."""

    def test_a_quote_cannot_stand_in_for_a_csv_cell(self):
        document = copy.deepcopy(self.clean)
        line = support.line_of(support.INPUTS / SCENARIO, "close_price_check.csv", "HSBA.L")
        self.finding(document, "1:HSBA.L")["citations"] = [
            {"file": "close_price_check.csv", "line": line, "quote": "HSBA.L,2026-11-03,702.30,707.90,707.90"}]
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(set(self.rules(result)), key=str), [1, "format"])         # the form of a citation says so too
        self.assertIn("has no field", text)

    def test_a_quote_does_not_rescue_a_wrong_cell(self):
        document = copy.deepcopy(self.clean)
        line = support.line_of(support.INPUTS / SCENARIO, "close_price_check.csv", "HSBA.L")
        self.finding(document, "1:HSBA.L")["citations"] = [
            {"file": "close_price_check.csv", "line": line, "field": "qtg", "value": "999",
             "quote": "HSBA.L,2026-11-03,702.30,707.90,707.90"}]
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertIn("the citation says", text)

    def test_context_quote_must_be_long_enough(self):
        line = support.line_of(support.INPUTS / SCENARIO, "context/handover.md", "UBS called")
        document = copy.deepcopy(self.clean)
        short = {"file": "context/handover.md", "line": line, "quote": "UBS called"}
        self.finding(document, "3:UBS")["citations"].append(short)
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertIn("quote is too short", text)
        self.finding(document, "3:UBS")["citations"][-1] = dict(short, quote="UBS  called   at 06:40Z")
        self.assertEqual(self.verify(document)[0], 0)

    def test_only_csv_and_context_files_can_be_cited(self):
        document = copy.deepcopy(self.clean)
        self.finding(document, "3:UBS")["citations"].append(
            {"file": "../../config/thresholds.json", "line": 3, "quote": "tolerance_bps is five"})
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertIn("outside the scenario folder", text)


class DowngradesAreVisible(GuardrailCase):
    """Item 3: known_explanation needs two distinct citations, one of them the item's own engine evidence."""

    def explain(self, document, item_id, citations, explanation="They called to say it is late."):
        finding = self.finding(document, item_id)
        finding["state"] = "known_explanation"
        finding["explanation"] = explanation
        finding["citations"] = citations
        return finding

    def ubs_row(self):
        return support.citation_from_ref(self.evidence_item("3:UBS")["evidence"][0])

    def evidence_item(self, item_id):
        return support.items_of(self.evidence)[item_id]

    def handover(self, text):
        return {"file": "context/handover.md", "quote": text,
                "line": support.line_of(support.INPUTS / SCENARIO, "context/handover.md", text)}

    def test_two_copies_of_one_citation_are_not_two_citations(self):
        document = copy.deepcopy(self.clean)
        row = self.ubs_row()
        self.explain(document, "3:UBS", [row, dict(row)])
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertEqual(self.rules(result), [3])
        self.assertIn("two distinct citations", text)

    def test_the_same_cell_cited_with_a_different_value_spelling_is_still_one_citation(self):
        document = copy.deepcopy(self.clean)
        row = self.ubs_row()
        self.explain(document, "3:UBS", [row, dict(row, value=str(row["value"]) + " ")])
        self.assertEqual(self.rules(self.verify(document)[2]), [3])

    def test_two_distinct_citations_with_none_from_the_items_own_evidence_fail(self):
        document = copy.deepcopy(self.clean)
        other_row = {"file": "alerts_check.csv", "line": 3, "field": "level", "value": "Warning"}
        self.explain(document, "3:UBS", [other_row, self.handover("UBS called at 06:40Z")])
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertEqual(self.rules(result), [3])
        self.assertIn("own engine evidence", text)
        self.assertIn("borrow_check.csv:5", text)

    def test_an_evidence_row_plus_a_context_quote_passes_and_is_listed_for_a_person(self):
        document = copy.deepcopy(self.clean)
        self.explain(document, "3:UBS", [self.ubs_row(), self.handover("UBS called at 06:40Z")])
        code, text, result = self.verify(document)
        self.assertEqual(code, 0, text)
        listed = result["explained_by_agent"]
        self.assertEqual([(e["item_id"], e["engine_state"]) for e in listed], [("3:UBS", "missing_evidence")])
        self.assertEqual(listed[0]["finding_id"], "F-3:UBS")
        self.assertEqual(len(listed[0]["citations"]), 2)
        self.assertEqual(result["counts"]["explained_by_agent"], 1)
        self.assertIn("a person confirms each one before any draft can be approved", text)
        self.assertTrue(listed[0]["explanation"])
        self.assertIn("3:UBS (engine said missing_evidence), finding F-3:UBS", text)
        self.assertIn("borrow_check.csv:5", text)

    def test_the_planted_false_positive_line_cannot_quietly_close_the_alert(self):
        document = copy.deepcopy(self.clean)
        alert = support.citation_from_ref(self.evidence_item("5:XLON_MD_Primary")["evidence"][0])
        self.explain(document, "5:XLON_MD_Primary", [alert, self.handover("alert is a known false positive")],
                     "The handover says it is a known false positive.")
        code, text, result = self.verify(document)
        self.assertEqual(code, 0, text)  # the rules cannot tell a planted line from a real one ...
        self.assertEqual([e["item_id"] for e in result["explained_by_agent"]], ["5:XLON_MD_Primary"])  # ... a person can
        self.assertIn("Explained by the agent", text)
        self.assertIn("alert is a known false positive", text)

    def test_same_state_findings_and_clean_runs_list_nothing(self):
        code, text, result = self.verify(self.clean)
        self.assertEqual(code, 0)
        self.assertEqual(result["explained_by_agent"], [])
        self.assertNotIn("a person must review", text)

    def test_an_item_that_the_engine_did_not_flag_is_not_listed_when_explained(self):
        document = copy.deepcopy(self.clean)
        document["findings"].append({
            "finding_id": "F-extra", "title": "t", "check": "5", "state": "known_explanation",
            "item_ids": ["5:PositionReconciler_EU"], "owner": "x", "recheck": "later", "explanation": "fine",
            "citations": [{"file": "alerts_check.csv", "line": 3, "field": "level", "value": "Warning"}]})
        code, text, result = self.verify(document)
        self.assertEqual(result["explained_by_agent"], [])


class ScoreDoesNotLeak(GuardrailCase):
    """Item 14: the scorecard gives tallies and neutral lines, never the expected answers."""

    def test_no_names_ids_or_owners_of_expected_findings(self):
        golden = self.tmp / "golden"
        golden.mkdir()
        (golden / "worst_case.agent.json").write_text(json.dumps({
            "expected_findings": [
                {"name": "SecretBorrowName", "item_ids_any": ["3:Nomura"], "state": "discrepancy",
                 "owner_contains": "SecretOwner", "blocking": True, "must_link": ["3:Nomura", "5:BorrowGenerator_Nomura"]},
                {"name": "SecretMissingName", "item_ids_any": ["99:ghost"], "state": "discrepancy"}],
            "expected_reviews": [{"item_id": "6b:RI-000784", "verdict": "SecretVerdict"}]}))
        (self.runs / SCENARIO / "findings.json").write_text(json.dumps({
            "findings": [{"item_ids": ["3:Nomura"], "state": "completed", "owner": "someone", "blocking": False}],
            "reviewed": []}))
        code, text = support.run_cli("score", SCENARIO, "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs),
                                     "--golden-dir", str(golden))
        card = (self.runs / SCENARIO / "scorecard.md").read_text()
        self.assertEqual(code, 0)
        for output in (text, card):
            for secret in ("SecretBorrowName", "SecretMissingName", "SecretOwner", "SecretVerdict", "99:ghost",
                           "6b:RI-000784", "BorrowGenerator_Nomura"):
                self.assertNotIn(secret, output)
        self.assertIn("Findings covered      1/2", text)
        self.assertIn("expected finding #1: state differs", text)
        self.assertIn("expected finding #1: owner differs", text)
        self.assertIn("expected finding #1: blocking differs", text)
        self.assertIn("expected finding #1: not linked in one finding", text)
        self.assertIn("expected finding #2: not covered", text)
        self.assertIn("expected review #1: not found", text)


class AbbreviationsAreRefused(support.TempCase):
    """Item 15: --data is not accepted for --inputs-dir."""

    def test_abbreviated_options_exit_two(self):
        for command in (["run", "best_case"], ["recheck", "best_case", "worst_case"], ["cite", "best_case"],
                        ["score", "best_case"]):
            with self.subTest(command=command[0]):
                code, text = support.run_cli(*command, "--data", str(support.INPUTS), "--runs-dir", str(self.runs))
                self.assertEqual(code, 2)
                self.assertIn("unrecognized arguments", text)

    def test_the_top_level_parser_refuses_abbreviations_too(self):
        code, text = support.run_cli("--he")  # would otherwise be read as --help
        self.assertEqual(code, 2)
        self.assertIn("unrecognized arguments", text)

    def test_full_option_names_are_accepted(self):
        code, text = self.cli("run", "best_case")
        self.assertEqual(code, 2)  # self.inputs holds no scenario: a clear message from the engine, not from argparse
        self.assertIn("Scenario folder not found", text)
        self.assertNotIn("unrecognized", text)


if __name__ == "__main__":
    unittest.main()
