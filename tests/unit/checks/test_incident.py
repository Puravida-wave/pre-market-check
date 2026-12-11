"""ENG-003: the Critical order-router alert raised at 07:28 is an open incident for ATI at once, and blocks only New York."""
from __future__ import annotations

import unittest

import support
from premarket.pipeline.runner import build_evidence

NO_LIMIT = support.config_with({"borrow.min_approval_ratio": None})


class TheOrderRouterIncident(support.TempCase):
    def items(self, at=None, inputs=None, day="practice"):
        evidence = build_evidence(day, inputs or support.INPUTS, NO_LIMIT, at=at)
        return evidence, support.items_of(evidence)

    def test_at_0745_it_goes_to_ati_at_once_as_an_open_incident_and_does_not_block_yet(self):
        _, items = self.items()
        for item_id in ("5:ENG-003", "10:ENG-003"):
            item = items[item_id]
            self.assertEqual((item["state"], item["owner"], item["route_hint"], item["incident"], item["blocking"]),
                             ("not_yet_due", "ATI", "market_access", True, None), item_id)
            self.assertTrue(item["notes"].startswith("Open incident on ENG-003: its owner is told now."), item["notes"])
            self.assertEqual(item["rule"], {"name": "not_yet_due", "inputs": {"due": False, "waits_for": "XNAS", "due_from": "13:30Z"}})

    def test_it_does_not_count_against_london(self):
        _, items = self.items()
        for item_id in ("5:ENG-003", "10:ENG-003"):
            self.assertEqual(items[item_id]["ids"]["market"], ["XNAS", "XNYS"])
            self.assertNotIn("XLON", items[item_id]["ids"]["market"])
            self.assertNotIn("EU", items[item_id]["ids"]["region"])
        london_blockers = sorted(item_id for item_id, item in items.items()
                                 if "XLON" in (item.get("ids") or {}).get("market", []) and item["state"] in ("discrepancy", "missing_evidence")
                                 and item["check_id"] in ("5", "6b", "7", "10", "11"))
        self.assertEqual(london_blockers, ["5:XLON_MD_Primary"])   # the London feed alert, and nothing about the US engine

    def test_for_blocking_it_is_not_yet_due_until_new_york_opens_at_1430(self):
        for at in ("07:45", "13:29"):
            self.assertEqual(self.items(at=at)[1]["10:ENG-003"]["state"], "not_yet_due", at)

    def test_at_1415_it_is_a_blocking_discrepancy_owned_by_ati(self):
        _, items = self.items(at="14:15")
        item = items["10:ENG-003"]
        self.assertEqual((item["state"], item["owner"], item["blocking"], item["incident"]), ("discrepancy", "ATI", True, True))
        self.assertEqual(items["5:ENG-003"]["state"], "discrepancy")
        self.assertEqual(items["5:ENG-003"]["owner"], "ATI")

    def test_there_is_no_1400_recheck_as_first_contact(self):
        for at in (None, "14:15"):
            _, items = self.items(at=at)
            for item_id in ("5:ENG-003", "10:ENG-003"):
                self.assertNotIn("14:00", items[item_id]["notes"] + items[item_id]["observed"])
        self.assertEqual(self.items()[1]["10:ENG-003"]["recheck_minutes"], 15)

    def test_an_alert_about_an_engine_that_is_not_live_is_not_an_incident(self):
        folder = self.copy_scenario("practice")
        support.edit_cell(folder, "alerts_check.csv", 6, "alertObjectName", "ENG-002")
        _, items = self.items(inputs=self.inputs, day="practice")
        self.assertEqual((items["5:ENG-002"]["state"], items["5:ENG-002"]["incident"], items["5:ENG-002"]["route_hint"]),
                         ("discrepancy", False, None))

    def test_the_other_alerts_are_not_incidents(self):
        _, items = self.items()
        self.assertEqual(sorted(item_id for item_id, item in items.items() if item["incident"]), ["10:ENG-003", "5:ENG-003"])
        self.assertEqual((items["5:XLON_MD_Primary"]["owner"], items["5:XLON_MD_Primary"]["route_hint"]),
                         ("Platform Support", "feed_connectivity"))


if __name__ == "__main__":
    unittest.main()
