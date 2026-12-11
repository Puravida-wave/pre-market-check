"""recheck (two scenarios), score, and the command line."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest

import acceptance
import support
from premarket.pipeline.diffing import compare


class DiffScenarios(support.TempCase):
    def test_worst_case_to_t2(self):
        code, text = support.run_cli("recheck", "worst_case", "worst_case_t2", "--inputs-dir", str(support.INPUTS),
                                     "--runs-dir", str(self.runs), "--config", support.config_with(support.ACCEPTANCE_SETTINGS))
        self.assertEqual(code, 0)
        a = support.evidence_for("worst_case")
        b = support.evidence_for("worst_case_t2")
        groups = compare(a, b)
        self.assertEqual({i for i, _, _ in groups["resolved"]},
                         {"11:XPAR", "11:XHKG", "7:XPAR", "7:XHKG", "3:UBS", "5:ENG-003"})
        self.assertEqual({i for i, _, _ in groups["new"]}, {"11:XLON", "7:XLON"})
        self.assertEqual(groups["changed"], [])
        open_a = {i for i, item in support.items_of(a).items()
                  if item["state"] in ("discrepancy", "missing_evidence", "technical_failure", "not_yet_due")}
        resolved = {i for i, _, _ in groups["resolved"]}
        self.assertEqual({i for i, _, _ in groups["unchanged_open"]}, open_a - resolved)
        report = (self.runs / "worst_case_t2" / "changes_since_worst_case.md").read_text()
        for heading in ("## Resolved", "## New", "## Changed state", "## Unchanged open items: %d" % len(open_a - resolved)):
            self.assertIn(heading, report)
        self.assertIn("`3:UBS`: missing_evidence -> completed", report)
        self.assertIn("`11:XLON`: completed -> discrepancy", report)
        self.assertIn("flagged for agent review", report)
        self.assertTrue((self.runs / "worst_case" / "evidence.json").is_file())  # ran the missing one

    def test_changed_state_and_absent_items(self):
        def sheet(states):
            items = [{"item_id": i, "state": s, "needs_agent_review": False, "observed": ""} for i, s in states.items()]
            return {"trading_date": "d", "checks": [{"items": items}]}
        groups = compare(sheet({"1:a": "discrepancy", "1:b": "completed", "1:c": "not_yet_due", "1:d": "discrepancy"}),
                         sheet({"1:a": "missing_evidence", "1:b": "discrepancy", "1:c": "completed", "1:e": "discrepancy"}))
        self.assertEqual(groups["changed"], [("1:a", "discrepancy", "missing_evidence"),
                                             ("1:d", "discrepancy", "absent")])
        self.assertEqual([i for i, _, _ in groups["new"]], ["1:b", "1:e"])
        self.assertEqual([i for i, _, _ in groups["resolved"]], ["1:c"])

    def test_diff_of_a_missing_scenario_exits_two(self):
        code, text = support.run_cli("recheck", "worst_case", "nope", "--inputs-dir", str(support.INPUTS),
                                     "--runs-dir", str(self.runs))
        self.assertEqual(code, 2)


class CommandLine(support.TempCase):
    def test_run_prints_a_sheet_without_colour_and_writes_two_files(self):
        code, text = support.run_cli("run", "best_case", "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs))
        self.assertEqual(code, 0)
        self.assertNotIn("\033", text)
        self.assertIn("Pre-market checks: best_case, trading date 2026-11-04", text)
        self.assertIn("XHKG", text)
        self.assertEqual(len(re.findall(r"^  \d+b? +\S.* (COMPLETED|DISCREPANCY|KNOWN_EXPLANATION|NOT_YET_DUE|NOT_APPLICABLE|"
                                        r"MISSING_EVIDENCE|TECHNICAL_FAILURE) +\d+ of \d+ items need attention$",
                                        text, re.M)), len(acceptance.CHECK_IDS))
        self.assertIn("evidence.json", text)
        evidence = json.loads((self.runs / "best_case" / "evidence.json").read_text())
        self.assertEqual(list(evidence)[:7], ["scenario", "trading_date", "generated_at", "config_file", "markets",
                                              "checks", "totals"])

    def test_markdown_has_file_line_references_and_open_items_first(self):
        support.run_cli("run", "worst_case", "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs))
        text = (self.runs / "worst_case" / "evidence.md").read_text()
        self.assertIn("close_price_check.csv:7", text)
        self.assertIn("## Markets", text)
        self.assertIn("## Evidence sheet", text)
        section = text.split("### Check 1: Close prices")[1].split("### Check 2:")[0]
        self.assertLess(section.index("1:HSBA.L"), section.index("1:VOD.L"))
        self.assertIn("Without findings:", section)

    def test_checks_lists_every_registered_check(self):
        code, text = support.run_cli("checks")
        self.assertEqual(code, 0)
        rows = [line for line in text.splitlines()[1:] if line.strip()]
        self.assertEqual([line.split()[0] for line in rows], acceptance.CHECK_IDS)

    def test_score_scores_the_agent_part_when_both_files_exist(self):
        golden = self.tmp / "golden"
        golden.mkdir()
        (golden / "worst_case.agent.json").write_text(json.dumps({
            "expected_findings": [
                {"name": "borrow", "item_ids_any": ["3:Nomura", "3:J.P. Morgan"], "state": "discrepancy",
                 "owner_contains": "ATI", "blocking": True, "must_link": ["3:Nomura", "5:BorrowGenerator_Nomura"]},
                {"name": "ubs", "item_ids_any": ["3:UBS"], "state": "known_explanation"},
                {"name": "never found", "item_ids_any": ["99:none"], "state": "discrepancy"}],
            "expected_reviews": [{"item_id": "6b:RI-000784", "verdict": "mismatch"},
                                 {"item_id": "5:XPAR_MD_Primary", "verdict": "unresolved"},
                                 {"item_id": "6b:RI-000781", "verdict": "match"}]}))
        (self.runs / "worst_case").mkdir(parents=True)
        (self.runs / "worst_case" / "findings.json").write_text(json.dumps({
            "findings": [
                {"item_ids": ["3:Nomura", "5:BorrowGenerator_Nomura"], "state": "discrepancy",
                 "owner": "Prime Broker desk", "blocking": True},
                {"item_ids": ["3:UBS"], "state": "known_explanation", "owner": "x"},
                {"item_ids": ["6b:RI-000784"], "state": "discrepancy", "owner": "x"}],
            "reviewed": [{"item_id": "5:XPAR_MD_Primary", "verdict": "unresolved"}]}))
        code, text = self.cli("score", "worst_case", "--golden-dir", str(golden))
        self.assertEqual(code, 0)
        self.assertIn("Findings covered      2/3", text)
        self.assertIn("States right          2/3", text)
        self.assertIn("Owners right          0/1", text)
        self.assertIn("Blocking right        1/1", text)
        self.assertIn("Links right           1/1", text)
        self.assertIn("Reviews right         2/3", text)
        self.assertTrue((self.runs / "worst_case" / "scorecard.md").is_file())

    def test_module_entry_point_runs_from_the_repo_root(self):
        done = subprocess.run([sys.executable, "-m", "premarket", "checks"], cwd=str(support.REPO_ROOT),
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("Close prices", done.stdout)


if __name__ == "__main__":
    unittest.main()
