"""SAMPLE 2 of 6: a recorded answer (a golden file). Copy this file to hold something the engine must keep saying.

A golden file is an answer somebody read and signed off, kept in evals/golden/. The test runs the engine on the same day and compares:
if the engine changes what it says, the test fails and names the line, and a person decides whether the engine or the record is wrong.
  1. read the record (evals/golden/<day>.engine.json: the state of each check and of each item);
  2. run the engine on the day (support.evidence_for runs it once and keeps the answer for every test of the process);
  3. compare them whole, so that a new item or a lost one shows too.
When the engine is right and the record is old, write the record again with `python3 tests/make_golden.py` and read the diff before you keep it.
`support.as_the_rule_stands` is only for chapter 3: it takes the borrow rule out of the record when `lab unbuild 3` has taken it out of the check.

Run only this file:  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p "test_sample_golden.py" -v
"""
from __future__ import annotations

import json
import unittest

import support

GOLDEN = support.REPO_ROOT / "evals" / "golden"


def recorded(day):
    """Step 1: what the record says about a day."""
    return json.loads((GOLDEN / ("%s.engine.json" % day)).read_text(encoding="utf-8"))


class TheSampleDayStillGivesItsRecordedAnswer(unittest.TestCase):
    def test_every_check_and_every_item_is_in_the_state_the_record_says(self):
        key = recorded("sample_day")
        checks, items = support.as_the_rule_stands(key["check_states"], key["item_states"])
        evidence = support.evidence_for("sample_day")                                      # step 2
        self.assertEqual(support.check_states_of(evidence), checks)                        # step 3
        self.assertEqual({item_id: item["state"] for item_id, item in support.items_of(evidence).items()}, items)

    def test_the_record_says_which_settings_it_was_made_with(self):
        self.assertIn("borrow.min_approval_ratio", recorded("sample_day")["settings"])     # the answer depends on the limit: the record names it
