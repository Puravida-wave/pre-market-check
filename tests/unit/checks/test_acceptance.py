"""The three scenarios against the acceptance tables (tests/acceptance.py)."""
from __future__ import annotations

import json
import unittest

import acceptance
import make_golden
import support
from premarket.checks import CHECKS


ROUTES = json.loads((support.REPO_ROOT / "config" / "routing.json").read_text())["routes"]


class AcceptanceTables(unittest.TestCase):
    def test_check_states(self):
        for scenario in support.SCENARIOS:
            with self.subTest(scenario=scenario):
                engine = support.check_states_of(support.evidence_for(scenario))
                self.assertEqual(engine, acceptance.expected_checks(scenario))   # Nomura keeps check 3 a discrepancy

    def test_item_states(self):
        for scenario in support.SCENARIOS:
            with self.subTest(scenario=scenario):
                items = support.items_of(support.evidence_for(scenario))
                expected = acceptance.expected_items(scenario, list(items))
                expected = support.as_the_rule_stands({}, expected)[1]   # J.P. Morgan reads completed until the rule of chapter 3 is built
                engine = {item_id: item["state"] for item_id, item in items.items()}
                self.assertEqual(engine, expected)

    def test_agent_review_flags(self):
        for scenario in support.SCENARIOS:
            with self.subTest(scenario=scenario):
                items = support.items_of(support.evidence_for(scenario))
                flagged = {item_id for item_id, item in items.items() if item["needs_agent_review"]}
                self.assertEqual(flagged, acceptance.review_items(scenario, list(items)))

    def test_no_technical_failures_and_all_checks_ran(self):
        for scenario in support.SCENARIOS:
            with self.subTest(scenario=scenario):
                evidence = support.evidence_for(scenario)
                self.assertEqual(len(evidence["checks"]), len(acceptance.CHECK_IDS))
                self.assertEqual([c["check_id"] for c in evidence["checks"]], acceptance.CHECK_IDS)
                for check in evidence["checks"]:
                    self.assertIsNone(check["error"], check["check_id"])
                    self.assertTrue(check["items"], "check %s has no items" % check["check_id"])

    def test_item_ids_are_unique_and_named_after_their_check(self):
        for scenario in support.SCENARIOS:
            evidence = support.evidence_for(scenario)
            ids = [item["item_id"] for check in evidence["checks"] for item in check["items"]]
            self.assertEqual(len(ids), len(set(ids)))
            for check in evidence["checks"]:
                for item in check["items"]:
                    self.assertTrue(item["item_id"].startswith(check["check_id"] + ":"), item["item_id"])
                    self.assertEqual(item["check_id"], check["check_id"])

    def test_item_shape(self):
        keys = ["item_id", "check_id", "state", "scope", "observed", "expected", "expected_source", "evidence",
                "notes", "blocking", "needs_agent_review", "route_hint", "owner", "recheck_minutes",
                "minutes_to_open", "rule", "incident", "rules_version", "settings_fingerprint", "ids"]
        routes = ROUTES
        for check in support.evidence_for("worst_case")["checks"]:
            for item in check["items"]:
                self.assertEqual(list(item), keys)
                self.assertEqual(list(item["scope"]), ["type", "value", "region"])
                self.assertIn(item["route_hint"], list(routes) + [None])

    def test_route_hints_and_blocking(self):
        items = support.items_of(support.evidence_for("worst_case"))
        for item_id, item in items.items():
            check = item["check_id"]
            if check in ("7", "11"):
                self.assertEqual(item["route_hint"], "feed_connectivity", item_id)
            elif check in ("9", "12", "13"):
                self.assertEqual(item["route_hint"], "alpha_or_forecasting", item_id)
            elif check == "10":
                self.assertEqual(item["route_hint"], "market_access", item_id)
            elif check == "16":
                self.assertEqual(item["route_hint"], "t0_threshold_breach", item_id)
            elif check == "6b":
                self.assertEqual(item["route_hint"], "risk_instruction", item_id)   # a risk instruction that never went live is the Execution desk's
            elif check == "5" and item_id.endswith("_MD_Primary") and item["state"] != "completed":
                self.assertEqual(item["route_hint"], "feed_connectivity", item_id)   # a red alert about a market's feed goes to Platform Support
            elif item_id == "5:ENG-003":
                self.assertEqual(item["route_hint"], "market_access", item_id)   # a live engine's alert goes to its owner at once
            elif item_id == "3:J.P. Morgan" and support.ratio_rule_built():
                self.assertEqual(item["route_hint"], "borrow_under_approval", item_id)   # the rule of chapter 3 names its route
            else:
                self.assertIsNone(item["route_hint"], item_id)
            # a live engine with a service down blocks trading once its markets are due; alpha changes never block
            self.assertEqual(item["blocking"], False if check == "9" else (True if item_id == "10:ENG-003" else None), item_id)
            self.assertEqual(item["incident"], item_id in ("5:ENG-003", "10:ENG-003"), item_id)   # ENG-003 is the open incident

    def test_owner_and_recheck_minutes_are_looked_up_from_the_routing_table(self):
        for scenario in support.SCENARIOS:
            for item_id, item in support.items_of(support.evidence_for(scenario)).items():
                route = ROUTES.get(item["route_hint"] or "default", ROUTES["default"])   # a route not in the table: the default owner
                self.assertEqual(item["owner"], route["owner"], item_id)
                self.assertEqual(item["recheck_minutes"], route["recheck_minutes"], item_id)
        items = support.items_of(support.evidence_for("worst_case"))
        self.assertEqual((items["7:XTKS"]["owner"], items["7:XTKS"]["recheck_minutes"]), ("Platform Support", 15))
        self.assertEqual(items["9:ALPHA_REV_02:EU"]["owner"], "Forecasting support")
        self.assertEqual(items["9:ALPHA_REV_02:EU"]["recheck_minutes"], 30)
        self.assertEqual(items["10:ENG-003"]["owner"], "ATI")
        self.assertEqual(items["16:XNAS"]["owner"], "Senior Execution")
        self.assertEqual(items["3:Nomura"]["owner"], "Execution desk")  # no route hint: the default route

    def test_thresholds_no_longer_hold_routes(self):
        thresholds = json.loads((support.REPO_ROOT / "config" / "thresholds.json").read_text())
        self.assertNotIn("routes", thresholds)

    def test_known_values_in_observed_text(self):
        items = support.items_of(support.evidence_for("worst_case"))
        self.assertIn("1260", items["7:XTKS"]["observed"])
        self.assertIn("79.1 bps", items["1:HSBA.L"]["observed"])
        self.assertIn("330,204", items["2:SAP.DE"]["observed"])
        self.assertIn("0.800", items["3:J.P. Morgan"]["observed"])
        self.assertIn("order-router", items["10:ENG-003"]["observed"])
        self.assertIn("XNYS unknown", items["10:ENG-003"]["observed"])
        self.assertIn("not sufficient evidence", items["2:SAP.DE"]["notes"])
        self.assertIn("0.10", items["6b:RI-000783"]["notes"])
        self.assertIn("CHG-20261101-0130", items["6b:RI-000783"]["notes"])
        t2 = support.items_of(support.evidence_for("worst_case_t2"))
        self.assertIn("800", t2["7:XLON"]["observed"])
        self.assertIn("0.41", t2["11:XLON"]["observed"])
        self.assertIn("Degraded", t2["11:XLON"]["notes"])

    def test_summary_mentions(self):
        checks = {c["check_id"]: c for c in support.evidence_for("worst_case")["checks"]}
        self.assertIn("XTKS 2026-11-03", checks["0"]["summary"])
        self.assertIn("UAT", checks["12"]["summary"])
        self.assertNotIn("UAT", [i["scope"]["value"] for i in checks["12"]["items"]])

    def test_market_context(self):
        markets = {m["mic"]: m for m in support.evidence_for("worst_case")["markets"]}
        self.assertEqual(sorted(markets), ["XETR", "XHKG", "XLON", "XNAS", "XPAR", "XTKS"])
        self.assertEqual(markets["XNAS"]["phase"], "in_session")
        self.assertEqual(markets["XTKS"]["minutes_to_open"], -5.0)
        self.assertEqual(markets["XHKG"]["minutes_to_open"], 84.5)
        self.assertFalse(markets["XHKG"]["connectivity_due"])
        self.assertTrue(markets["XPAR"]["connectivity_due"])
        best = {m["mic"]: m for m in support.evidence_for("best_case")["markets"]}
        self.assertEqual({m["phase"] for m in best.values()}, {"pre_open"})
        top = support.evidence_for("worst_case")
        for key in ("scenario", "trading_date", "generated_at", "config_file", "markets", "checks", "totals"):
            self.assertIn(key, top)

    def test_every_check_module_is_registered_with_the_right_shape(self):
        for module in CHECKS:
            for name in ("CHECK_ID", "NAME", "SOP_STEP", "STREAM", "FILES", "run"):
                self.assertTrue(hasattr(module, name), "%s lacks %s" % (module.__name__, name))
            self.assertIn(module.STREAM, ("systems-connectivity", "prices-positions", "risk-changes",
                                          "forecasts-alphas"))


class GoldenFiles(support.TempCase):
    def test_golden_files_match_the_acceptance_tables(self):
        for scenario in support.SCENARIOS:
            with self.subTest(scenario=scenario):
                path = support.REPO_ROOT / "evals" / "golden" / ("%s.engine.json" % scenario)
                golden = json.loads(path.read_text())
                expected = make_golden.golden_for(scenario)
                self.assertEqual(golden["check_states"], expected["check_states"])
                self.assertEqual(golden["item_states"], expected["item_states"])

    def test_sample_day_golden_is_the_engine_output(self):
        golden = json.loads((support.REPO_ROOT / "evals" / "golden" / "sample_day.engine.json").read_text())
        evidence = support.evidence_for("sample_day") if "sample_day" in support._cache else None
        evidence = evidence or support.build_evidence("sample_day", support.INPUTS)
        checks, items = support.as_the_rule_stands(golden["check_states"], golden["item_states"])
        self.assertEqual(checks, support.check_states_of(evidence))
        self.assertEqual(items, {i: it["state"] for i, it in support.items_of(evidence).items()})

    def test_sample_day_is_the_22_received_files_untouched(self):
        folder = support.INPUTS / "sample_day"
        self.assertEqual(len(list(folder.glob("*.csv"))), 22)
        context = json.loads((folder / "context" / "run_context.json").read_text())
        self.assertEqual(context, {"trading_date": "2026-11-04", "environment": "PROD",
                                   "orderbook_check_required_for": [], "borrow_check_applies": True,
                                   "tto_regions": ["EU", "US", "APAC"]})

    def test_score_gives_full_marks_to_the_engine(self):
        for scenario in support.SCENARIOS:
            with self.subTest(scenario=scenario):
                golden = json.loads((support.REPO_ROOT / "evals" / "golden" /
                                     ("%s.engine.json" % scenario)).read_text())
                items = len(golden["item_states"])
                self.assertEqual(golden["settings"], support.ACCEPTANCE_SETTINGS)   # a key says what it is scored with
                code, text = support.run_cli("score", scenario, "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs))
                self.assertEqual(code, 0)
                self.assertIn("Engine check states   %d/%d" % (len(acceptance.CHECK_IDS), len(acceptance.CHECK_IDS)), text)
                self.assertIn("Engine item states    %d/%d" % (items, items), text)
                # With the rule of chapter 3 taken out the engine matches the key's unbuilt answers as a whole, and the scorecard says so.
                differs = golden["unbuilt"]["item_states"] != golden["item_states"]   # only where J.P. Morgan is a discrepancy
                self.assertEqual("unbuilt answers" in text, differs and not support.ratio_rule_built())


if __name__ == "__main__":
    unittest.main()
