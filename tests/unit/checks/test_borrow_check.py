"""Check 3, the borrow check, with and without a limit. J.P. Morgan was approved 0.800 of its request on the practice morning.

The check exists in two versions: the finished one, which the workshop starts from, and the unbuilt one, without the approval-ratio
rule, which `lab unbuild 3` puts in place for whoever builds the rule by hand. Both say "No limit set, no verdict." while the desk
has set no limit, and both refuse a limit that is not a number. Only the finished one compares the ratio with the limit.
"""
from __future__ import annotations

import importlib.util
import unittest

import support
from premarket.core.context import Context
from premarket.pipeline.runner import load_config, load_routing, run_check

BORROW = "borrow_check.csv"
APPROVED = "BorrowUtilisationStats.ApprovedBorrowDollars"
REQUESTED = "BorrowUtilisationStats.RequestedBorrowDollars"
WORKSHOP = support.REPO_ROOT / "workshop"
WHERE = {"unbuilt": WORKSHOP / "unbuilt" / "chapter-3", "finished": WORKSHOP / "finished" / "chapter-3"}
UNSET = object()


def module_from(kind):
    """The version of check 3 to build from (kind "unbuilt"), or the finished one (kind "finished")."""
    spec = importlib.util.spec_from_file_location("check_03_" + kind, str(WHERE[kind] / "premarket" / "checks" / "check_03_borrow.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


UNBUILT, FINISHED = module_from("unbuilt"), module_from("finished")


class BorrowCase(support.TempCase):
    module = UNBUILT

    def day(self):
        return self.copy_scenario("practice")

    def check(self, limit=None, folder=None, raw=UNSET, module=None):
        """The check's result on the practice morning with this limit. `raw` puts any value in the file, as a hand edit would."""
        config = load_config(support.config_with({"borrow.min_approval_ratio": None if limit is None else limit}))
        if raw is not UNSET:
            config["borrow"]["min_approval_ratio"] = raw
        ctx = Context("practice", folder or support.INPUTS / "practice", config, routing=load_routing())
        return run_check(module or self.module, ctx)

    def items(self, **kw):
        return {item["item_id"]: item for item in self.check(**kw)["items"]}

    def both(self, **kw):
        """The items of each version, for a rule the unbuilt version and the finished one share."""
        for name, module in (("unbuilt version", UNBUILT), ("finished version", FINISHED)):
            yield name, {item["item_id"]: item for item in self.check(module=module, **kw)["items"]}


class TheLimitIsNotSet(BorrowCase):
    def test_a_partial_approval_has_no_verdict_and_says_so(self):
        for name, items in self.both():
            for bank in ("J.P. Morgan", "Goldman Sachs"):
                item = items["3:" + bank]
                self.assertEqual(item["state"], "missing_evidence", (name, bank))
                self.assertEqual(item["notes"], "No limit set, no verdict.")
                self.assertEqual(item["rule"]["name"], "missing_evidence")
                self.assertEqual(item["rule"]["inputs"]["missing"], ["no limit set"])
            self.assertEqual(items["3:J.P. Morgan"]["rule"]["inputs"]["ratio"], 0.8)

    def test_a_request_approved_in_full_needs_no_limit_because_none_can_be_above_one(self):
        for name, items in self.both():
            self.assertEqual((items["3:Morgan Stanley"]["state"], items["3:Barclays"]["state"]), ("completed", "completed"), name)

    def test_ubs_stays_missing_evidence_because_its_approval_is_blank(self):
        for name, items in self.both():
            self.assertEqual(items["3:UBS"]["state"], "missing_evidence", name)
            self.assertEqual(items["3:UBS"]["observed"], "requested 42000000, approved is empty (no response)")

    def test_the_source_names_the_limit_and_not_the_procedure_step(self):
        for name, items in self.both():
            item = items["3:J.P. Morgan"]
            self.assertEqual(item["expected_source"], "config/thresholds.json borrow.min_approval_ratio (Not set yet)", name)
            self.assertNotIn("SOP step", item["expected_source"])


class AValueThatIsNotANumber(BorrowCase):
    def test_a_limit_that_is_not_a_number_stops_the_check_with_one_error_in_desk_words(self):
        for raw in ("0.9", "none", True, [0.9], {"value": 0.9}):
            for module in (UNBUILT, FINISHED):
                with self.subTest(raw=raw, module=module.__name__):
                    check = self.check(raw=raw, module=module)
                    self.assertEqual(check["state"], "technical_failure")
                    self.assertEqual([item["item_id"] for item in check["items"]], ["3:error"])
                    self.assertIn("is not a number", check["error"])
                    self.assertIn("./pm set borrow.min_approval_ratio 0.85 --by NAME", check["error"])
                    self.assertNotIn("TypeError", check["error"])

    def test_a_negative_amount_is_missing_evidence_and_never_completed(self):
        folder = self.day()
        for column in (REQUESTED, APPROVED):
            support.edit_cell(folder, BORROW, support.line_of(folder, BORROW, "Barclays"), column, "-5000")
            for name, items in self.both(limit=0.9, folder=folder):
                with self.subTest(column=column, version=name):
                    self.assertEqual(items["3:Barclays"]["state"], "missing_evidence")
                    self.assertIn("negative", items["3:Barclays"]["observed"] + items["3:Barclays"]["notes"])
            support.edit_cell(folder, BORROW, support.line_of(folder, BORROW, "Barclays"), column, "15000000")

    def test_a_blank_requested_amount_is_missing_evidence_not_zero(self):
        folder = self.day()
        support.edit_cell(folder, BORROW, support.line_of(folder, BORROW, "Barclays"), REQUESTED, "")
        for name, items in self.both(limit=0.9, folder=folder):
            self.assertEqual(items["3:Barclays"]["state"], "missing_evidence", name)

    def test_nothing_approved_of_a_real_request_is_a_discrepancy(self):
        folder = self.day()
        support.edit_cell(folder, BORROW, support.line_of(folder, BORROW, "Barclays"), APPROVED, "0")
        for name, items in self.both(limit=0.9, folder=folder):
            item = items["3:Barclays"]
            self.assertEqual((item["state"], item["observed"]), ("discrepancy", "requested 15000000, approved 0 (ratio 0.000)"), name)


class TheUnbuiltVersion(BorrowCase):
    def test_a_limit_that_is_set_is_not_compared_yet(self):
        item = self.items(limit=0.9)["3:J.P. Morgan"]
        self.assertEqual(item["state"], "completed")
        self.assertEqual(item["notes"], "A limit is set, but this check does not compare the approval with it yet.")
        self.assertEqual(item["expected"], "approved borrow of at least 0.9 of requested")


class TheFinishedVersion(BorrowCase):
    module = FINISHED

    def test_at_0_9_j_p_morgan_is_a_discrepancy_for_broker_and_goldman_sachs_is_not(self):
        items = self.items(limit=0.9)
        self.assertEqual((items["3:J.P. Morgan"]["state"], items["3:J.P. Morgan"]["route_hint"], items["3:J.P. Morgan"]["owner"]),
                         ("discrepancy", "borrow_under_approval", "Broker"))
        self.assertEqual(items["3:J.P. Morgan"]["observed"], "approved 61200000 of requested 76500000 (ratio 0.800)")
        self.assertEqual(items["3:Goldman Sachs"]["state"], "completed")   # 0.948

    def test_at_0_85_it_is_a_discrepancy_routed_to_broker_and_at_0_75_it_is_completed(self):
        self.assertEqual(self.items(limit=0.85)["3:J.P. Morgan"]["state"], "discrepancy")
        self.assertEqual(self.items(limit=0.85)["3:J.P. Morgan"]["owner"], "Broker")
        self.assertEqual(self.items(limit=0.75)["3:J.P. Morgan"]["state"], "completed")

    def test_at_0_5_nothing_is_flagged(self):
        self.assertEqual({item["state"] for item in self.items(limit=0.5).values()} - {"completed"}, {"missing_evidence"})
        self.assertEqual(self.items(limit=0.5)["3:J.P. Morgan"]["state"], "completed")

    def test_a_value_exactly_on_the_limit_is_on_the_limit(self):
        self.assertEqual(self.items(limit=0.8)["3:J.P. Morgan"]["state"], "completed")
        self.assertEqual(self.items(limit=0.800001)["3:J.P. Morgan"]["state"], "discrepancy")

    def test_the_rule_says_what_it_read(self):
        rule = self.items(limit=0.85)["3:J.P. Morgan"]["rule"]
        self.assertEqual(rule["name"], "discrepancy")
        self.assertEqual((rule["inputs"]["ratio"], rule["inputs"]["limit"]), (0.8, 0.85))

    def test_ubs_stays_missing_evidence_whatever_the_limit(self):
        for limit in (None, 0.5, 0.9):
            self.assertEqual(self.items(limit=limit)["3:UBS"]["state"], "missing_evidence", limit)

    def test_the_source_names_who_set_the_limit(self):
        item = self.items(limit=0.85)["3:J.P. Morgan"]
        self.assertTrue(item["expected_source"].startswith("config/thresholds.json borrow.min_approval_ratio ("))
        self.assertNotIn("SOP step", item["expected_source"])

    def test_a_limit_outside_zero_to_one_stops_the_check_with_one_error(self):
        for raw in (0, -0.1, 1.5):
            with self.subTest(raw=raw):
                check = self.check(raw=raw)
                self.assertEqual((check["state"], [item["item_id"] for item in check["items"]]), ("technical_failure", ["3:error"]))
                self.assertIn("must be above 0 and up to 1", check["error"])


if __name__ == "__main__":
    unittest.main()
