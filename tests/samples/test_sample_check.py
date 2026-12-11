"""SAMPLE 1 of 6: a check, tested alone. Copy this file to test a check of premarket/checks/.

A check reads one day's files and gives back items, each with a state. A test of a check takes four steps:
  1. copy a day into a temporary folder (support.TempCase does it): a test never changes inputs/;
  2. change the one cell the test is about (support.edit_cell);
  3. run that one check the way the engine runs it (run_check);
  4. say in words what the desk must see, one assertion for each fact.

Run only this file:  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p "test_sample_check.py" -v
The tests of the real checks are in tests/unit/checks/. The day used here is the fixture tests/fixtures/lab_day, which has one warning nobody
acknowledged (BorrowRunner_UBS).
"""
from __future__ import annotations

import support
from premarket.checks import check_05_alerts
from premarket.core.context import Context
from premarket.pipeline.runner import load_config, load_routing, run_check

ALERTS = "alerts_check.csv"
THE_ALERT = "5:BorrowRunner_UBS"


class TheAlertsCheck(support.TempCase):
    def the_item(self, day):
        """Step 3: the check's item for the alert this test is about, on the day as it is now. The settings are the ones the tests share."""
        context = Context("lab_day", day, load_config(support.config_with(support.ACCEPTANCE_SETTINGS)), routing=load_routing())
        result = run_check(check_05_alerts, context)
        return result, {item["item_id"]: item for item in result["items"]}[THE_ALERT]

    def test_a_warning_nobody_acknowledged_is_completed_with_a_note(self):
        day = self.copy_scenario("lab_day")                                    # step 1
        result, item = self.the_item(day)
        self.assertEqual(item["state"], "completed")                           # step 4: a warning is not red
        self.assertEqual(item["notes"], "Not a red level, but nobody has acknowledged it.")
        self.assertEqual(result["state"], "completed")

    def test_a_red_alert_nobody_acknowledged_is_a_discrepancy_that_cites_its_line(self):
        day = self.copy_scenario("lab_day")
        support.edit_cell(day, ALERTS, support.line_of(day, ALERTS, "BorrowRunner_UBS"), "level", "Critical")     # step 2
        result, item = self.the_item(day)
        self.assertEqual(item["state"], "discrepancy")
        self.assertEqual(item["rule"]["inputs"]["breaches"], ["a Critical alert nobody has acknowledged"])
        self.assertEqual([(ref["file"], ref["line"]) for ref in item["evidence"]], [(ALERTS, 5)])      # the number check needs this line
        self.assertEqual(result["state"], "discrepancy")

    def test_a_red_alert_that_was_acknowledged_is_not_resolved_and_the_note_says_so(self):
        day = self.copy_scenario("lab_day")
        line = support.line_of(day, ALERTS, "BorrowRunner_UBS")
        support.edit_cell(day, ALERTS, line, "level", "Critical")
        support.edit_cell(day, ALERTS, line, "acknowledged", "True")
        _, item = self.the_item(day)
        self.assertEqual(item["state"], "completed")
        self.assertEqual(item["notes"], "Acknowledged is not resolved: check whether the underlying problem is fixed.")
