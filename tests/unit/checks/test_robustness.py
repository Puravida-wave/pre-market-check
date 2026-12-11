"""A broken input stops only its own check. The rest of the run goes on."""
from __future__ import annotations

import json
import unittest
from unittest import mock

import support
from premarket.checks import CHECKS, check_03_borrow
from premarket.pipeline.runner import build_evidence


class BrokenInputs(support.TempCase):
    def baseline(self, scenario="worst_case"):
        return support.check_states_of(support.evidence_for(scenario))

    def test_deleted_file_is_missing_evidence_for_that_check_only(self):
        folder = self.copy_scenario("worst_case")
        (folder / "borrow_check.csv").unlink()
        evidence = build_evidence("worst_case", self.inputs)
        states = support.check_states_of(evidence)
        expected = self.baseline()
        expected["3"] = "missing_evidence"
        self.assertEqual(states, expected)
        check = next(c for c in evidence["checks"] if c["check_id"] == "3")
        self.assertEqual([i["item_id"] for i in check["items"]], ["3:input"])
        self.assertIn("borrow_check.csv", check["items"][0]["observed"])
        self.assertEqual(len(evidence["checks"]), len(CHECKS))

    def test_deleted_file_used_by_two_checks_marks_both(self):
        folder = self.copy_scenario("worst_case")
        (folder / "risk_settings_check.csv").unlink()
        states = support.check_states_of(build_evidence("worst_case", self.inputs))
        self.assertEqual(states["6"], "missing_evidence")
        self.assertEqual(states["6b"], "missing_evidence")
        self.assertEqual(states["7"], self.baseline()["7"])

    def test_corrupted_cell_is_technical_failure_for_that_check_only(self):
        folder = self.copy_scenario("worst_case")
        path = folder / "tyburn_check.csv"
        lines = path.read_text().split("\n")
        parts = lines[1].split(",")
        parts[3] = "N/A"
        lines[1] = ",".join(parts)
        path.write_text("\n".join(lines))
        evidence = build_evidence("worst_case", self.inputs)
        states = support.check_states_of(evidence)
        expected = self.baseline()
        expected["7"] = "technical_failure"
        self.assertEqual(states, expected)
        check = next(c for c in evidence["checks"] if c["check_id"] == "7")
        self.assertIn("N/A", check["error"])
        self.assertIn("tyburn_check.csv line 2", check["error"])
        self.assertEqual(check["items"][0]["state"], "technical_failure")
        self.assertEqual(check["items"][0]["item_id"], "7:error")

    def test_cli_still_exits_zero_and_writes_files_with_a_technical_failure(self):
        folder = self.copy_scenario("worst_case")
        text = (folder / "tyburn_check.csv").read_text().replace("639293742000000000", "N/A")
        (folder / "tyburn_check.csv").write_text(text)
        code, output = self.cli("run", "worst_case")
        self.assertEqual(code, 0)
        self.assertIn("TECHNICAL_FAILURE", output)
        self.assertTrue((self.runs / "worst_case" / "evidence.json").is_file())
        self.assertTrue((self.runs / "worst_case" / "evidence.md").is_file())

    def test_an_exception_inside_a_check_is_caught(self):
        with mock.patch.object(check_03_borrow, "run", side_effect=RuntimeError("boom")):
            evidence = build_evidence("worst_case", support.INPUTS)
        states = support.check_states_of(evidence)
        expected = self.baseline()
        expected["3"] = "technical_failure"
        self.assertEqual(states, expected)
        check = next(c for c in evidence["checks"] if c["check_id"] == "3")
        self.assertIn("RuntimeError: boom", check["error"])

    def test_missing_trading_hours_is_handled_check_by_check(self):
        folder = self.copy_scenario("worst_case")
        (folder / "trading_hours.csv").unlink()
        evidence = build_evidence("worst_case", self.inputs)
        states = support.check_states_of(evidence)
        for check_id in ("0", "7", "14", "16", "1"):
            self.assertEqual(states[check_id], "missing_evidence", check_id)
        self.assertEqual(states["3"], self.baseline()["3"])
        self.assertEqual(evidence["markets"], [])
        self.assertNotIn("technical_failure", states.values())

    def test_trading_date_falls_back_to_trading_hours(self):
        folder = self.copy_scenario("worst_case")
        (folder / "context" / "run_context.json").unlink()
        evidence = build_evidence("worst_case", self.inputs)
        self.assertEqual(evidence["trading_date"], "2026-11-04")
        self.assertTrue(evidence["warnings"])

    def test_run_context_changes_applicability(self):
        folder = self.copy_scenario("worst_case")
        path = folder / "context" / "run_context.json"
        context = json.loads(path.read_text())
        context["borrow_check_applies"] = False
        context["orderbook_check_required_for"] = []
        path.write_text(json.dumps(context))
        states = support.check_states_of(build_evidence("worst_case", self.inputs))
        self.assertEqual(states["3"], "not_applicable")
        self.assertEqual(states["4"], "not_applicable")

    def test_repeated_keys_get_unique_item_ids(self):
        folder = self.copy_scenario("worst_case")
        path = folder / "borrow_check.csv"
        path.write_text(path.read_text() + "UBS,1000,1000\n")
        evidence = build_evidence("worst_case", self.inputs)
        ids = [i["item_id"] for c in evidence["checks"] if c["check_id"] == "3" for i in c["items"]]
        self.assertIn("3:UBS", ids)
        self.assertIn("3:UBS#2", ids)

    def test_missing_scenario_folder_exits_two(self):
        code, output = self.cli("run", "no_such_scenario")
        self.assertEqual(code, 2)
        self.assertIn("not found", output)


if __name__ == "__main__":
    unittest.main()
