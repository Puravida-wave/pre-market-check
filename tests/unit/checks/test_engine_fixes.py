"""Engine corrections from the review. Each test edits a temp copy of a scenario, never inputs/."""
from __future__ import annotations

import json
import unittest
from unittest import mock

import support
from premarket.checks import CHECKS, check_03_borrow, check_04_order_books
from premarket.pipeline.runner import build_evidence
from premarket.core.timeutil import parse_utc

WORST = "worst_case"


class EngineCase(support.TempCase):
    def setUp(self):
        super().setUp()
        self.folder = self.copy_scenario(WORST)
        self.baseline = support.evidence_for(WORST)

    def run_engine(self):
        evidence = build_evidence(WORST, self.inputs)
        return evidence, support.items_of(evidence), support.check_states_of(evidence)

    def line(self, filename, text):
        return support.line_of(self.folder, filename, text)

    def edit(self, filename, text, column, value):
        support.edit_cell(self.folder, filename, self.line(filename, text), column, value)

    def assert_only_these_checks_changed(self, states, changed):
        expected = dict(support.check_states_of(self.baseline))
        expected.update(changed)
        self.assertEqual(states, expected)


class RejectedInstructionEnteredAnyway(EngineCase):
    """Item 4."""

    def test_rejected_instruction_with_its_change_entered_is_a_discrepancy(self):
        support.append_line(
            self.folder, "risk_settings_check.csv",
            "CHG-20261104-0003,U-APAC-EQ,F-MAXPART,00045678,7203.T,2026-11-04,0.08,2026-11-03T23:02:15Z,RISK-1044,"
            "tnakamura,akhan,Update,False,2026-11-03T23:30:00Z,APAC Equity,APAC,MaxParticipationRate,2026-11-04")
        evidence, items, states = self.run_engine()
        item = items["6b:RI-000783"]
        self.assertEqual(item["state"], "discrepancy")
        self.assertIn("CHG-20261104-0003", item["observed"])
        self.assertIn("risk_settings_check.csv", [ref["file"] for ref in item["evidence"]][-1])
        self.assertEqual(self.baseline_state("6b:RI-000783"), "known_explanation")

    def baseline_state(self, item_id):
        return support.items_of(self.baseline)[item_id]["state"]

    def test_if_the_entered_row_is_itself_rejected_the_explanation_stands(self):
        support.append_line(
            self.folder, "risk_settings_check.csv",
            "CHG-20261104-0003,U-APAC-EQ,F-MAXPART,00045678,7203.T,2026-11-04,0.08,2026-11-03T23:02:15Z,RISK-1044,"
            "tnakamura,akhan,Update,True,2026-11-03T23:30:00Z,APAC Equity,APAC,MaxParticipationRate,2026-11-04")
        evidence, items, states = self.run_engine()
        self.assertEqual(items["6b:RI-000783"]["state"], "known_explanation")  # check 6 flags the row on its own
        self.assertEqual(items["6:CHG-20261104-0003"]["state"], "discrepancy")


class EmptyChecksAndBadReturns(EngineCase):
    """Item 5."""

    def test_header_only_file_is_missing_evidence_not_zero_of_zero(self):
        (self.folder / "borrow_check.csv").write_text(
            "PrimeBrokerBankName,BorrowUtilisationStats.RequestedBorrowDollars,BorrowUtilisationStats.ApprovedBorrowDollars\n")
        evidence, items, states = self.run_engine()
        self.assert_only_these_checks_changed(states, {"3": "missing_evidence"})
        check = next(c for c in evidence["checks"] if c["check_id"] == "3")
        self.assertEqual([i["item_id"] for i in check["items"]], ["3:input"])
        self.assertIn("no rows", check["items"][0]["observed"])
        self.assertNotIn("0 of 0", check["summary"])

    def test_checks_that_may_legitimately_be_empty_say_so(self):
        modules = {m.CHECK_ID: m for m in CHECKS}
        self.assertTrue(modules["2b"].EMPTY_OK and modules["6b"].EMPTY_OK)
        (self.folder / "manual_trades_check.csv").write_text("sid,dpfmId,ric,q,side,d,ca,book,clr\n")
        evidence, items, states = self.run_engine()
        check = next(c for c in evidence["checks"] if c["check_id"] == "2b")
        self.assertEqual(check["items"], [])
        self.assertEqual(check["state"], "not_applicable")

    def test_a_check_returning_none_is_a_technical_failure_for_that_check_only(self):
        with mock.patch.object(check_03_borrow, "run", return_value=None):
            evidence = build_evidence(WORST, support.INPUTS)
        states = support.check_states_of(evidence)
        expected = dict(support.check_states_of(self.baseline))
        expected["3"] = "technical_failure"
        self.assertEqual(states, expected)
        check = next(c for c in evidence["checks"] if c["check_id"] == "3")
        self.assertIn("returned None", check["error"])
        self.assertEqual([i["item_id"] for i in check["items"]], ["3:error"])

    def test_something_that_is_not_an_item_is_a_technical_failure(self):
        with mock.patch.object(check_04_order_books, "run", return_value=["not an item"]):
            evidence = build_evidence(WORST, support.INPUTS)
        self.assertEqual(support.check_states_of(evidence)["4"], "technical_failure")


class FeedRowMissing(EngineCase):
    """Item 6."""

    def drop_feed_row(self, mic):
        path = self.folder / "feed_health_check.csv"
        lines = [l for l in path.read_text().split("\n") if not l.startswith(mic + ",")]
        path.write_text("\n".join(lines))

    def test_market_with_no_feed_row_is_missing_when_due_and_not_yet_due_otherwise(self):
        self.drop_feed_row("XPAR")  # capture 07:30, due from 07:00
        self.drop_feed_row("XHKG")  # capture 00:05, due from 00:30
        evidence, items, states = self.run_engine()
        self.assertEqual(items["11:XPAR"]["state"], "missing_evidence")
        self.assertEqual(items["11:XHKG"]["state"], "not_yet_due")
        self.assertIn("no feed health row", items["11:XPAR"]["observed"])
        self.assertEqual(items["11:XPAR"]["route_hint"], "feed_connectivity")
        self.assertTrue(items["11:XPAR"]["evidence"])

    def test_the_scenarios_have_a_feed_row_for_every_market(self):
        for scenario in support.SCENARIOS:
            items = support.items_of(support.evidence_for(scenario))
            for market in support.evidence_for(scenario)["markets"]:
                self.assertIn("11:" + market["mic"], items)


class ContextFailsClosed(EngineCase):
    """Item 7."""

    def test_rows_of_another_environment_are_ignored(self):
        support.append_line(self.folder, "trading_hours.csv",
                            "UAT,EU,2026-11-04T05:00:00Z,1,2026-11-04,XLON,True,2026-11-04T06:00:00Z,2026-11-04T07:00:00Z")
        support.append_line(self.folder, "trading_hours.csv",
                            "UAT,EU,2026-11-02T22:00:00Z,1,2026-11-03,XETR,False,,")
        evidence, items, states = self.run_engine()
        self.assertIsNone(evidence["market_error"])
        self.assertEqual(states, support.check_states_of(self.baseline))
        xlon = next(m for m in evidence["markets"] if m["mic"] == "XLON")
        self.assertEqual(xlon["open_utc"], "2026-11-04T08:00:00Z")
        self.assertEqual(items["1:SIE.DE"]["state"], "discrepancy")  # the UAT holiday must not move the expected date

    def test_environment_comes_from_run_context(self):
        path = self.folder / "context" / "run_context.json"
        context = json.loads(path.read_text())
        context["environment"] = "UAT"
        path.write_text(json.dumps(context))
        support.append_line(self.folder, "trading_hours.csv",
                            "UAT,EU,2026-11-04T05:00:00Z,1,2026-11-04,XLON,True,2026-11-04T08:00:00Z,2026-11-04T16:30:00Z")
        evidence, items, states = self.run_engine()
        self.assertEqual([m["mic"] for m in evidence["markets"]], ["XLON"])

    def test_two_rows_for_one_market_on_the_trading_date_stop_the_market_table(self):
        support.append_line(self.folder, "trading_hours.csv",
                            "PROD,EU,2026-11-04T06:00:00Z,2,2026-11-04,XLON,True,2026-11-04T09:00:00Z,2026-11-04T16:30:00Z")
        evidence, items, states = self.run_engine()
        self.assertEqual(evidence["markets"], [])
        self.assertIn("both give XLON a session", evidence["market_error"])
        for check_id in ("0", "7", "14", "16"):
            self.assertEqual(states[check_id], "technical_failure", check_id)
        self.assertIn("could not build the market table", next(
            c for c in evidence["checks"] if c["check_id"] == "7")["error"])
        self.assertEqual(states["3"], support.check_states_of(self.baseline)["3"])  # unrelated checks still run

    def test_a_capture_from_another_day_stops_the_market_table(self):
        self.edit("premarket_sample_sources.csv", "premarket_XNAS", "captured_at_utc", "2026-10-30T14:30:00Z")
        evidence, items, states = self.run_engine()
        self.assertEqual(evidence["markets"], [])
        self.assertIn("XNAS was captured 2026-10-30T14:30:00Z", evidence["market_error"])
        self.assertIn("premarket_sample_sources.csv line 4", evidence["market_error"])
        self.assertEqual(states["7"], "technical_failure")

    def test_the_day_before_is_allowed(self):
        best = support.evidence_for("best_case")  # XTKS and XHKG are captured at 23:35Z the day before
        self.assertIsNone(best["market_error"])
        self.assertEqual(len(best["markets"]), 7)


class ForecastBreachWithEmptyCell(EngineCase):
    """Item 8."""

    def test_a_breach_is_still_found_when_another_cell_is_empty(self):
        self.edit("forecast_desire_check.csv", "PROD,APAC", "ForecastValidityStats.MissingForecast", "")
        evidence, items, states = self.run_engine()
        item = items["12:APAC"]
        self.assertEqual(item["state"], "discrepancy")
        self.assertIn("GoodPercentage 91.4 is below 95.0", item["observed"])
        self.assertIn("ProportionOfAlphasWithBadForecasts 0.068 is above 0.05", item["observed"])
        self.assertIn("empty cell(s): ForecastValidityStats.MissingForecast", item["observed"])
        self.assertNotIn("MissingForecast 14", item["observed"])

    def test_an_empty_cell_alone_is_missing_evidence(self):
        self.edit("forecast_desire_check.csv", "PROD,EU", "VanillaForecastStats.GoodPercentageThreshold", "")
        item = self.run_engine()[1]["12:EU"]
        self.assertEqual(item["state"], "missing_evidence")

    def test_a_limit_cell_that_is_empty_still_lets_the_other_pairs_be_tested(self):
        self.edit("forecast_desire_check.csv", "PROD,US", "ForecastValidityStats.MaxAllowedMissingForecast", "")
        self.edit("forecast_desire_check.csv", "PROD,US", "ForecastValidityStats.ProportionOfAlphasWithBadForecasts", "0.9")
        item = self.run_engine()[1]["12:US"]
        self.assertEqual(item["state"], "discrepancy")
        self.assertNotIn("MissingForecast 7", item["observed"])


class ManualTradeNeedsExtractorToAgree(EngineCase):
    """Item 9."""

    def test_a_matching_trade_does_not_explain_a_break_the_extractor_also_disagrees_with(self):
        self.edit("position_extractor.csv", "SAP.DE", "extractorPosition", "18400")
        evidence, items, states = self.run_engine()
        self.assertEqual(items["2:SAP.DE"]["state"], "discrepancy")
        self.assertIn("extractor - epsilon is -100", items["2:SAP.DE"]["notes"])
        self.assertIn("does not explain the whole break", items["2:SAP.DE"]["notes"])
        trade = items["2b:MT-0004513"]
        self.assertEqual(trade["state"], "completed")
        self.assertIn("stays discrepancy", trade["notes"])

    def test_the_scenario_as_designed_is_still_explained(self):
        self.assertEqual(support.items_of(self.baseline)["2:SAP.DE"]["state"], "known_explanation")


class ExchangeWithNoLiveEngine(EngineCase):
    """Item 10."""

    def test_exchange_listed_only_by_engines_that_are_not_live(self):
        self.edit("iota_engines.csv", "ENG-004", "is_live", "False")
        evidence, items, states = self.run_engine()
        for mic in ("XTKS", "XHKG"):
            item = items["10:" + mic]
            self.assertEqual(item["state"], "discrepancy")
            self.assertIn("no live engine", item["observed"])
            self.assertEqual(item["route_hint"], "market_access")
        self.assertEqual(items["10:ENG-004"]["state"], "completed")
        self.assertNotIn("10:XLON", items)  # a live engine (ENG-001) still lists it

    def test_a_backup_does_not_count_as_coverage(self):
        self.edit("iota_engines.csv", "ENG-001", "is_live", "False")  # ENG-002 (not live) also lists XLON, XETR, XPAR
        items = self.run_engine()[1]
        for mic in ("XLON", "XETR", "XPAR"):
            self.assertEqual(items["10:" + mic]["state"], "discrepancy", mic)
            self.assertIn("ENG-002 (not live)", items["10:" + mic]["observed"])


class EmptyCellsDoNotCrashChecks(EngineCase):
    """Item 11. An empty required cell is missing_evidence for that row. A malformed value is still a technical failure."""

    def assert_row_missing(self, item_id, check_id):
        evidence, items, states = self.run_engine()
        self.assertEqual(items[item_id]["state"], "missing_evidence", item_id)
        check = next(c for c in evidence["checks"] if c["check_id"] == check_id)
        self.assertIsNone(check["error"])
        other = dict(support.check_states_of(self.baseline))
        for other_id, state in states.items():
            if other_id not in (check_id, "0", "7", "11", "14", "16", "2b"):
                self.assertEqual(state, other[other_id], other_id)
        return items

    def test_order_book_flagged_count_empty(self):
        self.edit("orderbook_check.csv", "APAC_EQUITY", "flagged_products", "")
        self.assert_row_missing("4:APAC_EQUITY:stale_quote", "4")

    def test_order_book_count_empty_where_not_required_stays_not_applicable(self):
        self.edit("orderbook_check.csv", "EU_EQUITY,stale_quote", "flagged_products", "")
        items = self.run_engine()[1]
        self.assertEqual(items["4:EU_EQUITY:stale_quote"]["state"], "not_applicable")

    def test_tyburn_ticks_empty(self):
        self.edit("tyburn_check.csv", "XLON", "ticks", "")
        items = self.assert_row_missing("7:XLON", "7")
        self.assertEqual(items["7:XETR"]["state"], "completed")

    def test_tyburn_capture_time_empty(self):
        self.edit("tyburn_check.csv", "XNAS", "captured_at_utc", "")
        self.assert_row_missing("7:XNAS", "7")

    def test_tfs_landing_time_empty(self):
        self.edit("tfs_check.csv", "OpeningAuctionParticipation", "dateTimeStampUtc", "")
        items = self.assert_row_missing("8:XLON:OpeningAuctionParticipation", "8")
        self.assertTrue(items["8:XLON:OpeningAuctionParticipation"]["needs_agent_review"])

    def test_close_price_id_empty(self):
        self.edit("close_price_check.csv", "HSBA.L", "id", "")
        line = self.line("close_price_check.csv", ",2026-11-03,702.30")
        self.assert_row_missing("1:(empty)@line%d" % line, "1")

    def test_manual_trade_quantity_empty(self):
        self.edit("manual_trades_check.csv", "MT-0004514", "q", "")
        evidence, items, states = self.run_engine()
        self.assertEqual(items["2b:MT-0004514"]["state"], "missing_evidence")
        self.assertEqual(items["2b:MT-0004513"]["state"], "known_explanation")  # the other trade is unaffected
        self.assertEqual(states["2b"], "missing_evidence")
        self.assertIsNone(next(c for c in evidence["checks"] if c["check_id"] == "2b")["error"])

    def test_extractor_dpfm_id_empty_does_not_match_another_empty_cell(self):
        self.edit("position_extractor.csv", "BNP.PA", "dpfmId", "")
        items = self.run_engine()[1]
        self.assertEqual(items["2:BNP.PA"]["state"], "missing_evidence")
        self.assertIn("dpfmId is empty", items["2:BNP.PA"]["observed"])

    def test_a_malformed_value_is_still_a_technical_failure(self):
        self.edit("tfs_check.csv", "OpeningAuctionParticipation", "dateTimeStampUtc", "yesterday-ish")
        evidence, items, states = self.run_engine()
        self.assertEqual(states["8"], "technical_failure")
        self.edit("orderbook_check.csv", "APAC_EQUITY", "flagged_products", "many")
        self.assertEqual(self.run_engine()[2]["4"], "technical_failure")


class TimestampsWithLongFractions(EngineCase):
    """Item 12. Python 3.9 reads a fraction of exactly 3 or 6 digits only."""

    def test_fractions_are_trimmed_or_padded_to_six_digits(self):
        self.assertEqual(parse_utc("2026-11-04T07:41:22.1234567Z").microsecond, 123456)
        self.assertEqual(parse_utc("2026-11-04T07:41:22.123456789Z").microsecond, 123456)
        self.assertEqual(parse_utc("2026-11-04T07:41:22.5Z").microsecond, 500000)
        self.assertEqual(parse_utc("2026-11-04T07:41:22.12Z").microsecond, 120000)
        self.assertEqual(parse_utc("2026-11-04T07:41:22Z").microsecond, 0)
        moment = parse_utc("2026-11-04T08:41:22.1234567+01:00")
        self.assertEqual((moment.hour, moment.microsecond), (7, 123456))

    def test_a_long_fraction_in_a_data_file_does_not_crash_a_check(self):
        support.edit_cell(self.folder, "tfs_check.csv", 2, "dateTimeStampUtc", "2026-11-04T07:41:22.1234567Z")
        evidence, items, states = self.run_engine()
        self.assertEqual(items["8:XLON:OpeningAuctionParticipation"]["state"], "completed")
        self.assertEqual(states["8"], support.check_states_of(self.baseline)["8"])


class UsersAndAlertLevels(EngineCase):
    """Item 13."""

    def test_self_approval_ignores_case_and_spaces(self):
        self.edit("risk_settings_check.csv", "CHG-20261104-0004", "approvingUser", " RPatel ")
        item = self.run_engine()[1]["6:CHG-20261104-0004"]
        self.assertEqual(item["state"], "discrepancy")
        self.assertIn("self-approval", item["notes"])

    def test_two_different_people_are_still_fine(self):
        self.assertEqual(support.items_of(self.baseline)["6:CHG-20261104-0001"]["state"], "completed")

    def test_unknown_or_empty_alert_level_is_missing_evidence_never_completed(self):
        self.edit("alerts_check.csv", "PositionReconciler_EU", "level", "Fatal")
        self.edit("alerts_check.csv", "RiskLimitService", "level", "")
        evidence, items, states = self.run_engine()
        for name in ("PositionReconciler_EU", "RiskLimitService"):
            self.assertEqual(items["5:" + name]["state"], "missing_evidence", name)
        self.assertIn("not a known label", items["5:PositionReconciler_EU"]["notes"])

    def test_known_labels_are_case_insensitive(self):
        self.edit("alerts_check.csv", "PositionReconciler_EU", "level", "warning")
        self.edit("alerts_check.csv", "XLON_MD_Primary", "level", "CRITICAL")
        items = self.run_engine()[1]
        self.assertEqual(items["5:PositionReconciler_EU"]["state"], "completed")
        self.assertEqual(items["5:XLON_MD_Primary"]["state"], "discrepancy")

    def test_empty_acknowledged_flag_is_missing_evidence(self):
        self.edit("alerts_check.csv", "ENG-003", "acknowledged", "")
        self.assertEqual(self.run_engine()[1]["5:ENG-003"]["state"], "missing_evidence")


class RiskInstructionsHaveARoute(EngineCase):
    """A risk instruction that never went live belongs to the Execution desk: the routing table says so."""

    def test_check_6b_items_use_the_risk_instruction_route(self):
        items = support.items_of(self.baseline)
        for item_id, item in items.items():
            if item["check_id"] == "6b":
                self.assertEqual((item["route_hint"], item["owner"], item["recheck_minutes"]), ("risk_instruction", "Execution desk", 15), item_id)
        self.assertEqual(items["6b:RI-000782"]["state"], "discrepancy")

    def test_the_route_is_in_the_table_with_the_decision_as_its_source_in_every_copy_of_it(self):
        for name in ("config/routing.json", "workshop/start/config/routing.json"):
            route = json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))["routes"]["risk_instruction"]
            self.assertEqual(route, {"owner": "Execution desk", "recheck_minutes": 15, "_source": "Decided by the desk owner, 30 Nov 2026."}, name)

    def test_the_route_is_looked_up_not_written_in_the_check(self):
        import shutil
        config = self.tmp / "config"
        shutil.copytree(str(support.REPO_ROOT / "config"), str(config))
        routing = json.loads((config / "routing.json").read_text())
        routing["routes"]["risk_instruction"]["owner"] = "Compliance"
        (config / "routing.json").write_text(json.dumps(routing), encoding="utf-8")
        evidence = build_evidence(WORST, self.inputs, str(config / "thresholds.json"))
        self.assertEqual(support.items_of(evidence)["6b:RI-000782"]["owner"], "Compliance")
        self.assertEqual(support.items_of(evidence)["3:UBS"]["owner"], "Execution desk")      # nothing else moved


if __name__ == "__main__":
    unittest.main()
