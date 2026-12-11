"""The borrow rule: approved against requested, per prime broker, under the desk's limit.

Built with Claude Code in the workshop: the plan first, then this test, failing, then the rule in premarket/checks/check_03_borrow.py.
It reads the practice morning as the client sent it. The limit is put in a temporary copy of the settings for each test, never
in config/thresholds.json: the real limit is a person's to set, with their name, and this test must not depend on it.

Run it alone:  python3 -m unittest discover -s tests -p test_borrow_rule.py
"""
from __future__ import annotations

import unittest

import support
from premarket.pipeline.runner import build_evidence


def item(bank, limit=None):
    """The borrow item of one broker on the practice morning, judged against this limit (None: the desk has set none)."""
    evidence = build_evidence("practice", support.INPUTS, support.config_with({"borrow.min_approval_ratio": limit}))
    return support.items_of(evidence)["3:" + bank]


class ABlankIsNeverZero(unittest.TestCase):
    def test_ubs_has_not_answered_so_it_is_missing_evidence_with_or_without_a_limit(self):
        for limit in (None, 0.85):
            found = item("UBS", limit)
            self.assertEqual(found["state"], "missing_evidence", limit)
            self.assertIn("approved is empty", found["observed"])
            self.assertNotIn("approved 0", found["observed"])


class BelowTheLimitIsADiscrepancy(unittest.TestCase):
    def test_j_p_morgan_was_approved_0_800_of_its_request_so_a_limit_of_0_85_flags_it_for_the_broker(self):
        found = item("J.P. Morgan", 0.85)
        self.assertEqual(found["state"], "discrepancy")
        self.assertEqual(found["observed"], "approved 61200000 of requested 76500000 (ratio 0.800)")
        self.assertEqual(found["owner"], "Broker")

    def test_exactly_on_the_limit_is_not_below_it(self):
        self.assertEqual(item("J.P. Morgan", 0.8)["state"], "completed")

    def test_a_lower_limit_lets_it_through(self):
        self.assertEqual(item("J.P. Morgan", 0.75)["state"], "completed")

    def test_goldman_sachs_at_0_948_is_fine_under_0_85(self):
        self.assertEqual(item("Goldman Sachs", 0.85)["state"], "completed")

    def test_the_limit_comes_from_the_settings_not_from_the_code(self):
        self.assertEqual(item("J.P. Morgan", 0.9)["state"], "discrepancy")
        self.assertEqual(item("J.P. Morgan", 0.5)["state"], "completed")


class NoLimitMeansNoVerdict(unittest.TestCase):
    def test_a_partial_approval_is_missing_evidence_and_says_so(self):
        for bank in ("J.P. Morgan", "Goldman Sachs"):
            found = item(bank, None)
            self.assertEqual(found["state"], "missing_evidence", bank)
            self.assertEqual(found["notes"], "No limit set, no verdict.", bank)

    def test_a_request_approved_in_full_needs_no_limit(self):
        for bank in ("Morgan Stanley", "Barclays"):
            self.assertEqual(item(bank, None)["state"], "completed", bank)


if __name__ == "__main__":
    unittest.main()
