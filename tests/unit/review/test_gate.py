"""The gate before approval, a person's word on the agent's downgrades, and rule 6: numbers are copied, never worked out."""
from __future__ import annotations

import json
import unittest

import support
from premarket.pipeline.runner import build_evidence, write_evidence
from premarket.review.verify import check_findings, known_numbers, unverified_numbers

SCENARIO = "lab_day"
DOWNGRADE = {"item_id": "5:Example", "engine_state": "discrepancy", "finding_id": "F5",
             "explanation": "A planned restart, written in the handover.", "citations": []}


class Gate(support.TempCase):
    def setUp(self):
        super().setUp()
        self.copy_scenario(SCENARIO)
        self.drafts = self.runs / SCENARIO / "drafts"
        self.drafts.mkdir(parents=True)
        self.draft = self.drafts / "Broker.md"
        self.draft.write_text("To: Broker\nUBS has not answered.\n", encoding="utf-8")

    def approve(self, *extra):
        return self.cli("approve", SCENARIO, "Broker.md", "--by", "Ana", *extra)

    def decisions(self):
        path = self.runs / SCENARIO / "approvals.json"
        return json.loads(path.read_text()) if path.is_file() else []

    def test_no_cite_check_means_no_approval(self):
        code, text = self.approve()
        self.assertEqual(code, 1)
        self.assertIn("no cite check on record", text)
        self.assertIn("You can still reject", text)
        self.assertEqual(self.decisions(), [])

    def test_a_passing_check_on_these_files_lets_a_person_approve(self):
        support.passed_cite_check(self.runs, SCENARIO, self.inputs)
        self.assertEqual(self.approve()[0], 0)
        self.assertEqual(self.decisions()[0]["decision"], "approved")

    def test_a_failed_check_blocks_approval(self):
        result = support.passed_cite_check(self.runs, SCENARIO, self.inputs)
        result.update(ok=False, failures=[{"rule": 1, "where": "F1", "message": "x"}])
        (self.runs / SCENARIO / "citation_check.json").write_text(json.dumps(result), encoding="utf-8")
        code, text = self.approve()
        self.assertEqual(code, 1)
        self.assertIn("failed with 1 problem", text)

    def test_a_draft_changed_after_the_check_is_blocked(self):
        support.passed_cite_check(self.runs, SCENARIO, self.inputs)
        self.draft.write_text("To: Broker\nApproved 99% of it.\n", encoding="utf-8")
        code, text = self.approve()
        self.assertEqual(code, 1)
        self.assertIn("This draft changed after the last cite check", text)

    def test_an_input_changed_after_the_check_is_blocked(self):
        support.passed_cite_check(self.runs, SCENARIO, self.inputs)
        support.append_line(self.inputs / SCENARIO / "context", "handover.md", "One more line.")
        code, text = self.approve()
        self.assertEqual(code, 1)
        self.assertIn("The input files changed", text)

    def test_a_rejection_is_never_blocked(self):
        code, _ = self.approve("--reject", "--note", "wrong owner")
        self.assertEqual(code, 0)
        self.assertEqual(self.decisions()[0]["decision"], "rejected")

    def test_a_downgrade_waits_for_a_person(self):
        support.passed_cite_check(self.runs, SCENARIO, self.inputs, explained=[DOWNGRADE])
        code, text = self.approve()
        self.assertEqual(code, 1)
        self.assertIn("explained away 5:Example", text)
        self.assertEqual(self.cli("confirm", SCENARIO, "5:Example", "--by", "Ana")[0], 0)
        self.assertEqual(self.approve()[0], 0)

    def test_a_refused_downgrade_keeps_approval_blocked(self):
        support.passed_cite_check(self.runs, SCENARIO, self.inputs, explained=[DOWNGRADE])
        self.cli("confirm", SCENARIO, "5:Example", "--by", "Ana", "--refuse", "--note", "no restart was planned")
        code, text = self.approve()
        self.assertEqual(code, 1)
        self.assertIn("refused the agent's explanation of 5:Example", text)

    def test_a_confirmation_lapses_when_the_agent_changes_the_explanation(self):
        support.passed_cite_check(self.runs, SCENARIO, self.inputs, explained=[DOWNGRADE])
        self.cli("confirm", SCENARIO, "5:Example", "--by", "Ana")
        support.passed_cite_check(self.runs, SCENARIO, self.inputs,
                                  explained=[dict(DOWNGRADE, explanation="Something else entirely.")])
        self.assertEqual(self.approve()[0], 1)

    def test_confirm_lists_the_downgrades_and_refuses_an_unknown_item(self):
        support.passed_cite_check(self.runs, SCENARIO, self.inputs, explained=[DOWNGRADE])
        code, text = self.cli("confirm", SCENARIO)
        self.assertEqual(code, 0)
        self.assertIn("5:Example (engine said discrepancy)", text)
        self.assertIn("[waiting]", text)
        self.assertEqual(self.cli("confirm", SCENARIO, "9:Nothing", "--by", "Ana")[0], 2)
        self.assertEqual(self.cli("confirm", SCENARIO, "5:Example")[0], 2)   # no name


class Numbers(unittest.TestCase):
    SOURCES = ("approved 61200000 of requested 76500000 2026-11-04T06:35:00Z "
               "UBS called at 06:40Z: expected by 08:15Z")

    def missing(self, text):
        return [written for written, _ in unverified_numbers(text, known_numbers(self.SOURCES), self.SOURCES)]

    def test_copied_numbers_pass_in_any_common_form(self):
        self.assertEqual(self.missing("J.P. Morgan approved $61,200,000 against $76,500,000, or $61.2M and $76.5M."), [])

    def test_a_number_the_agent_worked_out_fails(self):
        self.assertEqual(self.missing("Short by 15,300,000, so 20% below the request."), ["15,300,000", "20%"])

    def test_times_and_dates_must_appear_as_written(self):
        self.assertEqual(self.missing("Raised 06:35:00Z on 2026-11-04. UBS expects 08:15Z."), [])
        self.assertEqual(self.missing("Raised at 06:36Z."), ["06:36Z"])

    def test_references_ids_and_list_numbers_are_skipped(self):
        text = "1. See `borrow_check.csv:4` (check 3, lines 4 and 5). F5 and RI-000783 on 7203.T."
        self.assertEqual(self.missing(text), [])

    def test_backticks_hide_nothing_and_only_a_file_reference_is_skipped(self):
        self.assertEqual(self.missing("`987,654,321` shares were lost at ATI"), ["987,654,321"])
        self.assertEqual(self.missing("See `borrow_check.csv:4`, `context/handover.md:20-22` and `borrow_check.csv`."), [])
        self.assertEqual(self.missing("`987654321.csv` and `lost.csv:987654321`"), ["987654321", "987654321"])
        self.assertEqual(self.missing("approved `61,200,000` of `$76.5M`"), [])

    def test_check_step_line_rule_and_list_numbers_hide_two_digits_at_most(self):
        self.assertEqual(self.missing("check 3, steps 4 and 12, line 7, rule 99"), [])
        self.assertEqual(self.missing("check 987, step 987,654,321, line 123456789, rule 1234"), ["987", "987,654,321", "123456789", "1234"])
        self.assertEqual(self.missing("12. a point\n987. shares were lost\n- 987) shares"), ["987", "987"])

    def test_the_digits_of_a_name_are_not_a_figure_and_a_figure_is_never_part_of_a_name(self):
        self.assertEqual(self.missing("F-10G, ENG-003, MT-0004514, CHG-20261028-0117, ALPHA_REV_02, 7203.T, F5, 2nd"), [])
        for hidden in ("-987,654,321", "x987,654,321", "987,654,321shares", "USD987M", "lost:987654321", "x-987654321", "n98765",
                       "987654321.T", "42000shares", "#987", "&#57;87,654", "_98765_", "0.987x"):
            self.assertEqual(len(self.missing("a %s b" % hidden)), 1, hidden)


class NumbersInTheCiteCheck(unittest.TestCase):
    def setUp(self):
        self.evidence = build_evidence("worst_case", support.INPUTS)
        self.clean = support.clean_findings(self.evidence)

    def check(self, document, drafts=None):
        return check_findings(document, self.evidence, support.INPUTS / "worst_case", "worst_case", drafts=drafts)

    def test_clean_findings_and_a_plain_draft_pass(self):
        result = self.check(self.clean, {"Broker.md": "To: Broker\nPlease look at `borrow_check.csv:6`.\n"})
        self.assertTrue(result["ok"], result["failures"])

    def test_a_worked_out_number_in_a_draft_fails_rule_6(self):
        result = self.check(self.clean, {"Broker.md": "The approval is 123.45% of the request.\n"})
        self.assertEqual([(f["rule"], f["where"]) for f in result["failures"]], [(6, "drafts/Broker.md")])
        self.assertIn("123.45%", result["failures"][0]["message"])

    def test_a_worked_out_number_in_a_fact_fails_rule_6(self):
        document = json.loads(json.dumps(self.clean))
        document["findings"][0]["facts"] = ["The gap is 987.65 seconds."]
        result = self.check(document)
        self.assertEqual([f["rule"] for f in result["failures"]], [6])


class CiteWritesFingerprints(support.TempCase):
    def test_the_cite_check_records_what_it_looked_at(self):
        evidence = build_evidence("worst_case", support.INPUTS)
        write_evidence(evidence, self.runs)
        (self.runs / "worst_case" / "findings.json").write_text(json.dumps(support.clean_findings(evidence)))
        support.run_cli("cite", "worst_case", "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs))
        result = json.loads((self.runs / "worst_case" / "citation_check.json").read_text())
        self.assertEqual(sorted(result["fingerprints"]), ["config", "drafts", "findings", "inputs"])
        self.assertIsNotNone(result["fingerprints"]["findings"])


if __name__ == "__main__":
    unittest.main()
