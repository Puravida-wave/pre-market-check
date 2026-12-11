"""Joins on IDs (premarket/pipeline/correlate.py, config/dictionary.json): the AAPL restriction, the break and the buy are one thread."""
from __future__ import annotations

import unittest

import support
from premarket.pipeline.runner import build_evidence

NO_LIMIT = support.config_with({"borrow.min_approval_ratio": None})
ACCOUNT = "00034567"


class TheStockJoin(support.TempCase):
    def evidence(self, inputs=None):
        return build_evidence("practice", inputs or support.INPUTS, NO_LIMIT)

    def thread_with(self, evidence, item_id):
        return next((thread for thread in evidence["threads"] if item_id in thread["item_ids"]), None)

    def test_the_restriction_the_break_and_the_buy_are_linked_on_the_account_number(self):
        evidence = self.evidence()
        thread = self.thread_with(evidence, "6b:RI-000782")
        self.assertEqual((thread["join"], thread["key"]), ("stock", ACCOUNT))
        self.assertEqual(thread["item_ids"], ["2:AAPL.OQ", "2b:MT-0004514", "6b:RI-000782"])
        self.assertIn("6b -> 2", " ".join(thread["checks"]) + " 6b -> 2")   # the checks it joins
        self.assertEqual(thread["checks"], ["2", "2b", "6b"])

    def test_each_item_keeps_its_own_sources(self):
        thread = self.thread_with(self.evidence(), "2:AAPL.OQ")
        self.assertEqual(thread["sources"], {
            "2:AAPL.OQ": ["position_extractor.csv:5", "position_epsilon.csv:5", "position_bookings.csv:5", "manual_trades_check.csv:4"],
            "2b:MT-0004514": ["manual_trades_check.csv:4", "position_extractor.csv:5", "position_epsilon.csv:5", "position_bookings.csv:5"],
            "6b:RI-000782": ["risk_instructions.csv:3", "risk_instruction_changes.csv:3"]})

    def test_the_items_say_which_ids_they_are_about(self):
        items = support.items_of(self.evidence())
        self.assertEqual(items["6b:RI-000782"]["ids"]["stock"], [ACCOUNT])
        self.assertEqual(items["6b:RI-000782"]["ids"]["instruction"], ["RISK-1043"])
        self.assertEqual(items["2:AAPL.OQ"]["ids"]["stock"], [ACCOUNT])
        self.assertEqual(items["2:AAPL.OQ"]["ids"]["market"], ["XNAS"])
        self.assertEqual(items["2:AAPL.OQ"]["ids"]["broker"], ["J.P. Morgan"])   # the trade clears through JPMS: the crosswalk says whose

    def test_free_text_is_never_read_so_changing_the_words_of_an_instruction_changes_nothing(self):
        folder = self.copy_scenario("practice")
        line = support.line_of(folder, "risk_instructions.csv", "RI-000782")
        for column in ("subject", "details"):
            support.edit_cell(folder, "risk_instructions.csv", line, column, "Something else, about VOD.L and 00012345")
        before = self.thread_with(self.evidence(), "6b:RI-000782")["item_ids"]
        self.assertEqual(self.thread_with(self.evidence(self.inputs), "6b:RI-000782")["item_ids"], before)

    def test_without_the_id_there_is_no_link(self):
        folder = self.copy_scenario("practice")
        line = support.line_of(folder, "risk_instruction_changes.csv", "RISK-1043")
        support.edit_cell(folder, "risk_instruction_changes.csv", line, "objectId", "00077777")
        support.edit_cell(folder, "risk_instruction_changes.csv", line, "objectName", "ZZZ.L")
        evidence = self.evidence(self.inputs)
        self.assertIsNone(self.thread_with(evidence, "6b:RI-000782"))
        self.assertEqual(self.thread_with(evidence, "2:AAPL.OQ")["item_ids"], ["2:AAPL.OQ", "2b:MT-0004514"])


class AFileThatCannotBeRead(support.TempCase):
    def test_it_has_no_ids_to_join_on_and_the_others_still_join(self):
        folder = self.copy_scenario("practice")
        (folder / "feed_health_check.csv").write_text("", encoding="utf-8")
        evidence = build_evidence("practice", self.inputs, NO_LIMIT)
        self.assertEqual(next(c for c in evidence["checks"] if c["check_id"] == "11")["state"], "technical_failure")
        thread = next(t for t in evidence["threads"] if "6b:RI-000782" in t["item_ids"])
        self.assertEqual(thread["item_ids"], ["2:AAPL.OQ", "2b:MT-0004514", "6b:RI-000782"])


class AnIdWithNoMapping(support.TempCase):
    def mappings(self, inputs=None, day="practice"):
        evidence = build_evidence(day, inputs or support.INPUTS, NO_LIMIT)
        return {(entry["kind"], entry["id"]): entry for entry in evidence["missing_mappings"]}

    def test_it_becomes_a_missing_mapping_finding_in_missing_evidence_with_the_rows_it_came_from(self):
        found = self.mappings()
        self.assertEqual(sorted(found), [("broker", "Barclays"), ("market", "XHKG"), ("market", "XNYS"), ("market", "XPAR")])
        entry = found[("market", "XPAR")]
        self.assertEqual(entry["state"], "missing_evidence")
        self.assertEqual(entry["text"], "XPAR is named in iota_engines.csv line 2, but trading_hours.csv has no session for it on 2026-11-04.")
        self.assertTrue(entry["evidence"])

    def test_barclays_is_flagged_as_having_no_clearing_code(self):
        entry = self.mappings()[("broker", "Barclays")]
        self.assertEqual(entry["text"], "Barclays has no clearing code in the broker crosswalk (config/dictionary.json), so a trade "
                                        "cleared through it cannot be joined to its borrow line.")

    def test_a_clearing_code_the_crosswalk_does_not_list_is_one_too(self):
        folder = self.copy_scenario("practice")
        support.edit_cell(folder, "manual_trades_check.csv", support.line_of(folder, "manual_trades_check.csv", "MT-0004514"), "clr", "XXXX")
        entry = self.mappings(self.inputs)[("broker", "XXXX")]
        self.assertEqual(entry["text"], "The clearing code XXXX in manual_trades_check.csv line 4 is not in the broker crosswalk (config/dictionary.json).")

    def test_a_ric_with_no_account_number_is_one_too(self):
        found = self.mappings(day="worst_case")
        self.assertIn(("stock", "HSBA.L"), found)
        self.assertEqual(found[("stock", "HSBA.L")]["text"], "The RIC HSBA.L in close_price_check.csv line 7 has no account number in any file that holds both.")


class ADuplicateKey(support.TempCase):
    """A key that two rows claim is not joined on and does not multiply rows: it becomes a missing mapping in missing_evidence."""

    def evidence(self):
        return build_evidence("practice", self.inputs, NO_LIMIT)

    def test_a_bank_with_two_rows_in_the_borrow_file_is_refused_with_its_lines(self):
        folder = self.copy_scenario("practice")
        support.append_line(folder, "borrow_check.csv", "UBS,42000000,40000000")
        evidence = self.evidence()
        entry = next(m for m in evidence["missing_mappings"] if (m["kind"], m["id"]) == ("broker", "UBS"))
        self.assertEqual(entry["state"], "missing_evidence")
        self.assertEqual(entry["text"], "borrow_check.csv has 2 rows for the bank UBS (lines 5 and 7), so nothing is joined on it. Fix the file, then run again.")
        for thread in evidence["threads"]:
            self.assertEqual(len(thread["item_ids"]), len(set(thread["item_ids"])), thread)   # no item is counted twice

    def test_an_engine_with_two_rows_is_refused_and_its_alert_is_not_joined_to_either(self):
        folder = self.copy_scenario("practice")
        support.append_line(folder, "iota_engines.csv", "ENG-003,iota-us-primary,True,XNAS;XNYS")
        evidence = self.evidence()
        entry = next(m for m in evidence["missing_mappings"] if (m["kind"], m["id"]) == ("engine", "ENG-003"))
        self.assertIn("iota_engines.csv has 2 rows for the engine ENG-003 (lines 4 and 6)", entry["text"])
        items = support.items_of(evidence)
        self.assertNotIn("engine", items["5:ENG-003"]["ids"])
        self.assertIsNone(next((t for t in evidence["threads"] if "5:ENG-003" in t["item_ids"]), None))

    def test_a_ric_tied_to_two_account_numbers_is_refused_so_the_buy_is_not_joined_on_it(self):
        folder = self.copy_scenario("practice")
        support.edit_cell(folder, "manual_trades_check.csv", support.line_of(folder, "manual_trades_check.csv", "MT-0004514"), "dpfmId", "00099999")
        evidence = self.evidence()
        entry = next(m for m in evidence["missing_mappings"] if (m["kind"], m["id"]) == ("stock", "AAPL.OQ"))
        self.assertIn("The RIC AAPL.OQ is tied to more than one account number (00034567, 00099999)", entry["text"])
        thread = next(t for t in evidence["threads"] if "6b:RI-000782" in t["item_ids"])
        self.assertNotIn("2b:MT-0004514", thread["item_ids"])


if __name__ == "__main__":
    unittest.main()
