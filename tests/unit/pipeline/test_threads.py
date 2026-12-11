"""Step 9 support: candidate threads. Code proposes, the agent decides which are real."""
from __future__ import annotations

import json
import shutil
import unittest

import support
from premarket.core.context import Context
from premarket.pipeline.correlate import build_ids, find_threads, join_keys
from premarket.pipeline.runner import build_evidence, load_config, load_dictionary, load_routing

# The sets expected for worst_case. The AAPL restriction, its orphan change, the position break and the suggested buy are one
# thread: they share the account number 00034567 (the break and the buy through the positions and the trade, the restriction
# and the change through the risk files), and checks 6b, 6 and 2 are joined to each other on stock. The pair
# 6b:CHG-20261104-0005 / 6:CHG-20261104-0005 is joined on its Jira ticket.
WORST_CASE_THREADS = [
    {"11:XPAR", "7:XPAR", "5:XPAR_MD_Primary", "1:BNP.PA"},
    {"11:XTKS", "7:XTKS", "4:APAC_EQUITY:stale_quote", "12:APAC"},
    {"9:ALPHA_REV_02:EU", "13:ALPHA_REV_02", "5:ALPHA_REV_02"},
    {"2:AAPL.OQ", "2b:MT-0004514", "6:CHG-20261104-0006", "6b:RI-000782", "6b:CHG-20261104-0006"},
    {"3:Nomura", "5:BorrowGenerator_Nomura"},
    {"10:ENG-003", "5:ENG-003"},
    {"6b:CHG-20261104-0005", "6:CHG-20261104-0005"},
    {"9:ALPHA_CARRY_04:APAC", "13:ALPHA_CARRY_04"},
]


def thread_sets(evidence):
    return [set(thread["item_ids"]) for thread in evidence["threads"]]


class WorstCaseThreads(unittest.TestCase):
    def setUp(self):
        self.evidence = support.evidence_for("worst_case")

    def test_eight_threads(self):
        self.assertEqual(len(self.evidence["threads"]), 8)
        self.assertEqual(sorted(map(sorted, thread_sets(self.evidence))), sorted(map(sorted, WORST_CASE_THREADS)))

    def test_the_aapl_restriction_the_break_and_the_buy_are_one_thread_on_the_account_number(self):
        aapl = next(t for t in self.evidence["threads"] if "6b:RI-000782" in t["item_ids"])
        self.assertTrue({"6b:RI-000782", "2:AAPL.OQ", "2b:MT-0004514"} <= set(aapl["item_ids"]))
        self.assertEqual((aapl["join"], aapl["key"]), ("stock", "00034567"))
        self.assertEqual(aapl["sources"]["2b:MT-0004514"][0], "manual_trades_check.csv:4")   # each item keeps its own sources
        self.assertEqual(aapl["sources"]["6b:RI-000782"], ["risk_instructions.csv:3", "risk_instruction_changes.csv:3"])

    def test_threads_are_largest_first_and_numbered(self):
        sizes = [len(t["item_ids"]) for t in self.evidence["threads"]]
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        self.assertEqual([t["thread_id"] for t in self.evidence["threads"]], ["T%d" % n for n in range(1, 9)])

    def test_thread_shape_and_the_reasons_given(self):
        for thread in self.evidence["threads"]:
            self.assertEqual(list(thread), ["thread_id", "key", "join", "item_ids", "checks", "edges_used", "sources"])
            self.assertGreaterEqual(len(thread["item_ids"]), 2)
            self.assertTrue(thread["edges_used"])
            self.assertIn(thread["join"], ("market", "region", "engine", "alpha", "stock", "broker", "instruction"))
            self.assertEqual(sorted(thread["sources"]), sorted(thread["item_ids"]))
            self.assertTrue(all(thread["sources"].values()), "every member names the rows it cites")
        xpar = next(t for t in self.evidence["threads"] if t["key"] == "XPAR")
        self.assertEqual(xpar["checks"], ["1", "5", "7", "11"])
        self.assertIn("11:XPAR -> 7:XPAR on market XPAR: a dead or degraded feed leaves the Tyburn stale", xpar["edges_used"])

    def test_only_flagged_or_review_items_are_in_a_thread(self):
        items = support.items_of(self.evidence)
        for thread in self.evidence["threads"]:
            for item_id in thread["item_ids"]:
                item = items[item_id]
                self.assertTrue(item["state"] in ("discrepancy", "missing_evidence", "technical_failure")
                                or item["needs_agent_review"] or item["incident"], item_id)

    def test_unlinked_flags_stay_single(self):
        in_threads = {i for t in self.evidence["threads"] for i in t["item_ids"]}
        for single in ("0:XNYS", "2:BNP.PA", "3:UBS", "3:J.P. Morgan", "5:XLON_MD_Primary", "9:ALPHA_VOL_03:EU",
                       "13:ALPHA_QUAL_05", "8:XTKS:IcebergOrders", "14:XNAS"):
            self.assertNotIn(single, in_threads, single)
        for completed in ("11:XLON", "11:XETR", "7:XLON", "1:VOD.L"):
            self.assertNotIn(completed, in_threads, completed)

    def test_totals_count_the_threads(self):
        self.assertEqual(self.evidence["totals"]["threads"], 8)
        self.assertEqual(list(self.evidence)[:8], ["scenario", "trading_date", "generated_at", "config_file",
                                                   "markets", "checks", "totals", "threads"])


class OtherScenarios(unittest.TestCase):
    def test_held_out_threads(self):
        self.assertEqual(sorted(map(sorted, thread_sets(support.evidence_for("held_out")))), sorted(map(sorted, [
            {"5:XETR_MD_Primary", "7:XETR", "11:XETR"}, {"2:VOD.L", "2b:MT-0004512", "6b:RI-000781"},
            {"5:ALPHA_MOM_01", "13:ALPHA_MOM_01"}])))

    def test_a_clean_day_has_no_threads(self):
        self.assertEqual(support.evidence_for("best_case")["threads"], [])


class TheRuleIsTheConfig(support.TempCase):
    def config_with(self, edges):
        folder = self.tmp / "config"
        folder.mkdir()
        for name in ("thresholds.json", "routing.json", "dictionary.json"):
            shutil.copy(support.REPO_ROOT / "config" / name, folder / name)
        (folder / "dependencies.json").write_text(json.dumps({"edges": edges}), encoding="utf-8")
        return folder / "thresholds.json"

    def test_without_an_edge_there_is_no_link(self):
        edges = [e for e in json.loads((support.REPO_ROOT / "config" / "dependencies.json").read_text())["edges"]
                 if not (e["upstream"] == "11" and e["downstream"] == "7")]
        evidence = build_evidence("worst_case", support.INPUTS, self.config_with(edges))
        xpar = next(t for t in evidence["threads"] if "11:XPAR" in t["item_ids"])
        self.assertNotIn("7:XPAR", xpar["item_ids"])

    def test_an_edge_works_in_either_direction(self):
        reverse = [{"upstream": "7", "downstream": "11", "join": "market", "why": "reversed"}]
        evidence = build_evidence("worst_case", support.INPUTS, self.config_with(reverse))
        self.assertEqual(sorted(map(sorted, thread_sets(evidence))), [["11:XPAR", "7:XPAR"], ["11:XTKS", "7:XTKS"]])

    def test_no_edges_no_threads(self):
        self.assertEqual(build_evidence("worst_case", support.INPUTS, self.config_with([]))["threads"], [])


class JoinKeys(unittest.TestCase):
    """What an item is about, read through config/dictionary.json from the rows it cites and its scope."""

    @classmethod
    def setUpClass(cls):
        ctx = Context("worst_case", support.INPUTS / "worst_case", load_config(), routing=load_routing())
        ctx.load_markets()
        cls.ids = build_ids(load_dictionary(), ctx)

    def alert(self, name):
        found = self.ids.ids_of_ref({"file": "alerts_check.csv", "line": 2, "fields": {"alertObjectName": name}})
        return {kind: values for kind, values in found.items() if values}

    def test_alert_names_say_what_they_are_about(self):
        self.assertEqual(self.alert("XPAR_MD_Primary")["market"], {"XPAR"})
        self.assertEqual(self.alert("ENG-003")["engine"], {"ENG-003"})
        self.assertEqual(self.alert("ALPHA_REV_02")["alpha"], {"ALPHA_REV_02"})
        self.assertEqual(self.alert("BorrowGenerator_Nomura")["broker"], {"Nomura"})

    def test_a_name_that_only_looks_like_a_market_is_not_one(self):
        self.assertEqual(self.alert("ALPH_REV_02"), {})  # ALPH is not a market
        self.assertEqual(self.alert("PositionReconciler_EU"), {})

    def item(self, kind, value, region=None, evidence=()):
        return {"item_id": "1:x", "check_id": "1", "state": "discrepancy", "needs_agent_review": False,
                "scope": {"type": kind, "value": value, "region": region},
                "evidence": [{"file": name, "line": 2, "fields": dict(fields)} for name, fields in evidence]}

    def test_a_security_belongs_to_the_market_of_its_suffix_and_the_region_of_that_market(self):
        keys = join_keys(self.item("security", "BNP.PA"), self.ids)
        self.assertEqual(keys["market"], {"XPAR"})
        self.assertEqual(keys["region"], {"EU"})

    def test_an_umbrella_gives_its_region_through_the_dictionary(self):
        keys = join_keys(self.item("umbrella", "APAC_EQUITY", evidence=[("orderbook_check.csv", {"umbrella": "APAC_EQUITY"})]), self.ids)
        self.assertEqual(keys["region"], {"APAC"})
        keys = join_keys(self.item("umbrella", "MARS_EQUITY", evidence=[("orderbook_check.csv", {"umbrella": "MARS_EQUITY"})]), self.ids)
        self.assertEqual(keys["region"], {"MARS"})   # the start of the name is read, and nothing else is guessed about it

    def test_a_column_adds_keys_only_when_the_dictionary_says_it_names_an_id(self):
        row = ("risk_settings_check.csv", {"objectName": "VOD.L", "regionCode": "EU", "requestingUser": "VOD.L", "field": "MaxGrossNotional"})
        keys = join_keys(self.item("change", "CHG-1", evidence=[row]), self.ids)
        self.assertEqual((keys["market"], keys["region"]), ({"XLON"}, {"EU"}))
        self.assertEqual(join_keys(self.item("broker", "UBS", evidence=[("borrow_check.csv", {"PrimeBrokerBankName": "UBS"})]), self.ids)["broker"], {"UBS"})
        stray = join_keys(self.item("change", "CHG-1", evidence=[("risk_settings_check.csv", {"requestingUser": "UBS"})]), self.ids)
        self.assertEqual(stray["broker"], set())   # a user's name is not a bank, whatever it says

    def test_two_items_of_the_same_check_are_never_linked(self):
        one, two = self.item("exchange", "XPAR"), self.item("exchange", "XPAR")
        one["item_id"], two["item_id"] = "11:XPAR", "11:XPAR#2"
        one["check_id"] = two["check_id"] = "11"
        evidence = {"checks": [{"check_id": "11", "items": [one, two]}]}
        edges = {"edges": [{"upstream": "11", "downstream": "11", "join": "market", "why": "x"}]}
        self.assertEqual(find_threads(evidence, edges, self.ids), [])


if __name__ == "__main__":
    unittest.main()
