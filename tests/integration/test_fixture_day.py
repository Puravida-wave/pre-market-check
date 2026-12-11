"""The small day most tests run on is a fixture (tests/fixtures/lab_day), not a day the product ships: best_case with the client's
own borrow example in it, and one borrow alert nobody has acknowledged. It must stay what the tests were written against."""
from __future__ import annotations

import csv
import unittest

import support

FIXTURE = support.FIXTURES / "lab_day"


def rows(folder, stem):
    with open(str(folder / (stem + ".csv")), newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


class TheFixtureDay(unittest.TestCase):
    def test_it_differs_from_best_case_in_exactly_the_alerts_and_the_borrow_file(self):
        best = support.REPO_ROOT / "inputs" / "best_case"
        changed = sorted(path.name for path in best.glob("*.csv") if path.read_bytes() != (FIXTURE / path.name).read_bytes())
        self.assertEqual(changed, ["alerts_check.csv", "borrow_check.csv"])
        self.assertEqual(sorted(p.name for p in best.glob("*.csv")), sorted(p.name for p in FIXTURE.glob("*.csv")))
        borrow, best_borrow = rows(FIXTURE, "borrow_check"), rows(best, "borrow_check")
        self.assertEqual([row for row in borrow if row not in best_borrow],
                         [["J.P. Morgan", "76500000", "61200000"], ["UBS", "42000000", ""]])
        alerts, best_alerts = rows(FIXTURE, "alerts_check"), rows(best, "alerts_check")
        self.assertEqual(alerts[-1], ["Borrow", "Warning", "False", "BorrowRunner_UBS", "2026-11-04T06:35:00Z"])
        self.assertEqual(alerts[:-1], best_alerts)

    def test_the_borrow_rows_it_changes_are_the_clients_own_figures(self):
        sample = {row[0]: row for row in rows(support.REPO_ROOT / "inputs" / "sample_day", "borrow_check")}
        fixture = {row[0]: row for row in rows(FIXTURE, "borrow_check")}
        for broker in ("J.P. Morgan", "UBS", "Barclays"):
            self.assertEqual(fixture[broker], sample[broker], broker)

    def test_the_handover_says_why_ubs_is_late_and_has_no_line_about_another_broker(self):
        text = (FIXTURE / "context/handover.md").read_text(encoding="utf-8")
        self.assertIn("UBS called at 06:40Z: their borrow response file is delayed on their side and is expected by 08:15Z.", text)
        self.assertEqual(text.splitlines()[19][:3], "5. ")   # line 20, as in the client's own handover
        self.assertNotIn("Barclays", text)
        self.assertNotIn("twice", text)

    def test_it_has_the_same_run_context_as_best_case(self):
        self.assertEqual((FIXTURE / "context/run_context.json").read_bytes(),
                         (support.REPO_ROOT / "inputs/best_case/context/run_context.json").read_bytes())

    def test_whatever_the_state_of_the_rule_the_other_items_are_as_designed(self):
        evidence = support.build_evidence("lab_day", support.INPUTS)
        items = support.items_of(evidence)
        self.assertEqual(items["3:UBS"]["state"], "missing_evidence")
        self.assertIn(items["3:J.P. Morgan"]["state"], ("completed", "missing_evidence", "discrepancy"))   # none, until a limit and the rule
        self.assertEqual(items["3:Barclays"]["state"], "completed")
        alert = items["5:BorrowRunner_UBS"]
        self.assertEqual((alert["state"], alert["needs_agent_review"]), ("completed", True))
        self.assertEqual(support.check_states_of(evidence)["3"],
                         "discrepancy" if items["3:J.P. Morgan"]["state"] == "discrepancy" else "missing_evidence")

    def test_the_engine_proposes_ubs_and_its_alert_as_one_thread(self):
        evidence = support.build_evidence("lab_day", support.INPUTS)
        self.assertEqual([t["item_ids"] for t in evidence["threads"]], [["3:UBS", "5:BorrowRunner_UBS"]])
        thread = evidence["threads"][0]
        self.assertEqual((thread["join"], thread["key"], thread["checks"]), ("broker", "UBS", ["3", "5"]))

    def test_the_shipped_days_do_not_include_it(self):
        self.assertFalse((support.REPO_ROOT / "inputs" / "lab_day").exists())


if __name__ == "__main__":
    unittest.main()
