"""One clock for every market: clock_utc in a day's run context, and --at on run and recheck."""
from __future__ import annotations

import json
import os
from unittest import mock

import support
from premarket.pipeline.runner import recorded_at
from premarket.core.timeutil import AT_ENV

PRACTICE = "practice"
NO_LIMIT = {"borrow.min_approval_ratio": None}   # the workshop starts with the borrow limit unset: say so, never read the live one


class TheClock(support.TempCase):
    def evidence(self, *argv, day=PRACTICE):
        code, text = self.real("run", day, *argv, "--config", support.config_with(NO_LIMIT))
        self.assertEqual(code, 0, text)
        return json.loads((self.runs / day / "evidence.json").read_text(encoding="utf-8"))

    def items(self, *argv, day=PRACTICE):
        return support.items_of(self.evidence(*argv, day=day))

    def test_the_run_context_judges_every_market_at_one_time(self):
        evidence = self.evidence()
        self.assertEqual(evidence["clock_utc"], "07:45")
        markets = {m["mic"]: m for m in evidence["markets"]}
        self.assertEqual({m["captured_at_utc"] for m in markets.values()}, {"2026-11-04T07:45:00Z"})
        self.assertEqual([(markets[mic]["phase"], markets[mic]["minutes_to_open"], markets[mic]["connectivity_due"])
                          for mic in ("XLON", "XETR", "XNAS", "XTKS")],
                         [("pre_open", 15, True), ("pre_open", 15, True), ("pre_open", 405, False), ("post_close", -465, True)])
        self.assertEqual([ref["file"] for ref in markets["XLON"]["evidence"]], ["trading_hours.csv"])  # no capture row is cited

    def test_tokyo_cites_the_day_it_was_shut_as_well_as_the_day_it_traded(self):
        items = self.items()
        lines = lambda item_id: [(ref["file"], ref["line"], ref["fields"]["TradingHours.IsValidDay"]) for ref in items[item_id]["evidence"]]
        self.assertEqual(lines("0:XTKS"), [("trading_hours.csv", 6, "True"), ("trading_hours.csv", 5, "False")])
        self.assertEqual(lines("0:XLON"), [("trading_hours.csv", 2, "True")])   # no earlier holiday: nothing to add

    def test_the_step_lines_say_which_time_the_run_judged_every_market_at(self):
        code, text = self.real("run", PRACTICE)
        self.assertIn("1 trigger   auto-phase run for practice, trading date 2026-11-04, every market judged at 07:45 UTC", text)
        self.assertIn("2 context   4 markets: 3 pre-open, 1 post-close; 1 not due for connections yet", text)

    def test_at_overrides_the_run_context_and_is_kept_in_the_run_record(self):
        evidence = self.evidence("--at", "14:15")
        markets = {m["mic"]: m for m in evidence["markets"]}
        self.assertEqual(evidence["clock_utc"], "14:15")
        self.assertEqual((markets["XNAS"]["phase"], markets["XNAS"]["minutes_to_open"], markets["XNAS"]["connectivity_due"]),
                         ("pre_open", 15, True))
        self.assertEqual((markets["XLON"]["phase"], markets["XTKS"]["phase"]), ("in_session", "post_close"))
        self.assertEqual(json.loads((self.runs / PRACTICE / "run.json").read_text())["at"], "14:15")

    def test_the_order_router_is_not_yet_due_at_0745_and_a_blocking_discrepancy_at_1415(self):
        early = self.items()["10:ENG-003"]
        self.assertEqual((early["state"], early["owner"], early["route_hint"], early["blocking"], early["recheck_minutes"]),
                         ("not_yet_due", "ATI", "market_access", None, 15))
        self.assertIn("Not due yet: XNAS opens at 14:30Z and its connections are due from 13:30Z. Check again before it opens.",
                      early["notes"])
        self.assertEqual([(ref["file"], ref["line"]) for ref in early["evidence"]],
                         [("iota_engines.csv", 4), ("iota_services.csv", 8), ("trading_hours.csv", 4)])
        late = self.items("--at", "14:15")["10:ENG-003"]
        self.assertEqual((late["state"], late["owner"], late["blocking"]), ("discrepancy", "ATI", True))
        self.assertEqual([(ref["file"], ref["line"]) for ref in late["evidence"]], [("iota_engines.csv", 4), ("iota_services.csv", 8)])

    def test_a_failed_service_of_a_backup_or_a_healthy_engine_is_left_as_it_was(self):
        items = self.items()
        self.assertEqual((items["10:ENG-001"]["state"], items["10:ENG-002"]["state"], items["10:ENG-004"]["state"]),
                         ("completed", "completed", "completed"))
        self.assertIn("not live", items["10:ENG-002"]["observed"])

    def test_the_practice_morning_at_0745_has_the_outcomes_the_workshop_teaches(self):
        items = self.items()
        self.assertEqual(items["3:UBS"]["state"], "missing_evidence")
        self.assertEqual([(ref["file"], ref["line"]) for ref in items["3:UBS"]["evidence"]], [("borrow_check.csv", 5)])
        self.assertEqual(items["3:J.P. Morgan"]["state"], "missing_evidence")   # no limit set, no verdict
        self.assertIn("No limit set, no verdict.", items["3:J.P. Morgan"]["notes"])
        self.assertEqual([(ref["line"]) for ref in items["3:J.P. Morgan"]["evidence"]], [4])
        unacknowledged = {item_id: (item["observed"].split(",")[0], item["evidence"][0]["line"]) for item_id, item in items.items()
                          if item_id.startswith("5:") and "not acknowledged" in item["observed"]}
        self.assertEqual(unacknowledged, {"5:XLON_MD_Primary": ("Critical alert (Feed)", 2), "5:ENG-003": ("Critical alert (Engine)", 6),
                                          "5:ALPHA_REV_02": ("Warning alert (Alpha)", 4)})
        self.assertEqual((items["6b:RI-000781"]["state"], items["6b:RI-000782"]["state"], items["6b:RI-000783"]["state"]),
                         ("completed", "discrepancy", "known_explanation"))
        self.assertEqual(items["2:AAPL.OQ"]["state"], "discrepancy")
        self.assertEqual(items["2b:MT-0004514"]["state"], "discrepancy")
        self.assertEqual(items["11:XLON"]["state"], "completed")
        self.assertIn("heartbeat 1.00", items["11:XLON"]["observed"])
        self.assertEqual(items["10:ENG-002"]["evidence"][0]["line"], 3)

    def test_a_day_without_a_clock_keeps_every_market_at_its_own_capture_time(self):
        evidence = self.evidence(day="sample_day")
        self.assertIsNone(evidence["clock_utc"])
        markets = {m["mic"]: m for m in evidence["markets"]}
        self.assertEqual((markets["XLON"]["captured_at_utc"], markets["XNAS"]["captured_at_utc"], markets["XNAS"]["phase"]),
                         ("2026-11-04T07:30:00Z", "2026-11-04T14:30:00Z", "in_session"))
        self.assertEqual([ref["file"] for ref in markets["XLON"]["evidence"]], ["trading_hours.csv", "premarket_sample_sources.csv"])

    def test_at_works_on_a_day_that_has_no_clock_of_its_own(self):
        self.assertEqual(self.items("--at", "07:45", day="sample_day")["10:ENG-003"]["state"], "not_yet_due")

    def test_the_practice_morning_is_the_sample_day_with_one_line_more_in_its_context(self):
        practice, sample = support.INPUTS / PRACTICE, support.INPUTS / "sample_day"
        self.assertEqual(sorted(p.relative_to(practice).as_posix() for p in practice.rglob("*") if p.is_file()),
                         sorted(p.relative_to(sample).as_posix() for p in sample.rglob("*") if p.is_file()))
        different = [p.relative_to(practice).as_posix() for p in practice.rglob("*")
                     if p.is_file() and p.read_bytes() != (sample / p.relative_to(practice)).read_bytes()]
        self.assertEqual(different, ["context/run_context.json"])
        clocked = json.loads((practice / "context/run_context.json").read_text())
        plain = json.loads((sample / "context/run_context.json").read_text())
        self.assertEqual(clocked.pop("clock_utc"), "07:45")
        self.assertEqual(clocked, plain)

    def test_a_time_that_is_not_hh_mm_is_refused_before_anything_runs(self):
        for at in ("7.45", "24:00", "07:60", "noon", "7:45"):
            code, text = self.real("run", PRACTICE, "--at", at)
            self.assertEqual(code, 2, at)
            self.assertIn("is not a time of day. Write it as HH:MM, like 07:45.", text)
        self.assertFalse((self.runs / PRACTICE).exists())

    def test_a_clock_in_the_run_context_that_is_not_a_time_stops_the_market_table_and_says_why(self):
        self.copy_scenario(PRACTICE)
        context = self.inputs / PRACTICE / "context" / "run_context.json"
        context.write_text(context.read_text().replace('"07:45"', '"half past seven"'), encoding="utf-8")
        code, text = self.cli("run", PRACTICE)
        self.assertEqual(code, 0, text)
        evidence = json.loads((self.runs / PRACTICE / "evidence.json").read_text())
        self.assertIn("'half past seven' is not a time of day", evidence["market_error"])
        self.assertEqual(support.check_states_of(evidence)["0"], "technical_failure")


class TheSchedulersTimeReachesTheEngine(support.TempCase):
    """The agent can only run `python3 -m premarket run <day>` and `recheck <day>`, with no flag. The scheduler starts it with
    PREMARKET_AT set, and the engine takes that as the --at it was not given."""

    def with_env(self, value, *argv):
        with mock.patch.dict(os.environ, {AT_ENV: value}):
            return self.real(*argv)

    def test_the_engine_takes_the_time_from_the_environment_when_no_time_is_given(self):
        self.assertEqual(self.with_env("14:15", "run", PRACTICE)[0], 0)
        run = json.loads((self.runs / PRACTICE / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(run["at"], "14:15")
        self.assertEqual(support.items_of(json.loads((self.runs / PRACTICE / "evidence.json").read_text()))["10:ENG-003"]["state"],
                         "discrepancy")

    def test_a_recheck_started_that_way_sees_new_york_due_after_a_run_at_the_pinned_time(self):
        self.assertEqual(self.real("run", PRACTICE)[0], 0)
        code, text = self.with_env("13:30", "recheck", PRACTICE)
        self.assertEqual(code, 0, text)
        self.assertIn("`10:ENG-003`: not_yet_due -> discrepancy", text)

    def test_a_time_on_the_command_line_wins_and_a_time_that_is_not_one_is_refused_in_plain_words(self):
        self.with_env("14:15", "run", PRACTICE, "--at", "07:45")
        self.assertEqual(json.loads((self.runs / PRACTICE / "run.json").read_text(encoding="utf-8"))["at"], "07:45")
        code, text = self.with_env("half past one", "run", PRACTICE)
        self.assertEqual(code, 2)
        self.assertIn("'half past one' is not a time of day. Write it as HH:MM, like 07:45.", text)

    def test_without_it_the_run_context_decides_as_before(self):
        with mock.patch.dict(os.environ):
            os.environ.pop(AT_ENV, None)
            self.assertEqual(self.real("run", PRACTICE)[0], 0)
        self.assertIsNone(json.loads((self.runs / PRACTICE / "run.json").read_text(encoding="utf-8"))["at"])


class AnAlertWaitsForItsMarket(support.TempCase):
    """check 5: an alert about an engine or a feed is as due as the markets it serves, as check 10 judges the engine."""

    def items(self, *argv, day=PRACTICE):
        self.assertEqual(self.real("run", day, *argv)[0], 0)
        return support.items_of(json.loads((self.runs / day / "evidence.json").read_text(encoding="utf-8")))

    def test_the_us_engines_alert_is_not_yet_due_at_0745_because_new_york_opens_at_1430(self):
        alert = self.items()["5:ENG-003"]
        self.assertEqual((alert["state"], alert["owner"], alert["incident"]), ("not_yet_due", "ATI", True))   # told to its owner at once
        self.assertEqual(alert["notes"], "Open incident on ENG-003: its owner is told now. Not due yet: XNAS opens at 14:30Z and "
                                         "its connections are due from 13:30Z. Check again before it opens.")
        self.assertEqual([(ref["file"], ref["line"]) for ref in alert["evidence"]], [("alerts_check.csv", 6), ("trading_hours.csv", 4)])
        self.assertEqual(self.items()["10:ENG-003"]["state"], "not_yet_due")                          # the same answer as the engine check

    def test_it_is_a_discrepancy_once_new_york_is_due(self):
        for at in ("13:30", "14:15"):
            self.assertEqual(self.items("--at", at)["5:ENG-003"]["state"], "discrepancy", at)
        self.assertEqual(self.items("--at", "13:29")["5:ENG-003"]["state"], "not_yet_due")           # due from 60 minutes before the open

    def test_londons_feed_alert_is_due_at_both_times_and_its_note_says_nothing_about_waiting(self):
        for at in ("07:45", "14:15"):
            alert = self.items("--at", at)["5:XLON_MD_Primary"]
            self.assertEqual((alert["state"], alert["notes"]), ("discrepancy", ""), at)

    def test_an_acknowledged_alert_and_an_alert_about_neither_an_engine_nor_a_market_are_judged_as_before(self):
        folder = self.copy_scenario(PRACTICE)
        support.append_line(folder, "alerts_check.csv", "Borrow,Critical,False,BorrowGenerator_Nomura,2026-11-04T06:50:12Z")
        support.append_line(folder, "alerts_check.csv", "Engine,Critical,False,ENG-999,2026-11-04T06:50:12Z")
        support.edit_cell(folder, "alerts_check.csv", support.line_of(folder, "alerts_check.csv", "XLON_MD_Primary"), "acknowledged", "True")
        self.assertEqual(self.cli("run", PRACTICE)[0], 0)
        items = support.items_of(json.loads((self.runs / PRACTICE / "evidence.json").read_text(encoding="utf-8")))
        self.assertEqual(items["5:BorrowGenerator_Nomura"]["state"], "discrepancy")      # no market to wait for
        self.assertEqual(items["5:ENG-999"]["state"], "discrepancy")                       # an engine nobody lists
        self.assertEqual((items["5:XLON_MD_Primary"]["state"], items["5:XLON_MD_Primary"]["needs_agent_review"]), ("completed", True))

    def test_a_day_judged_at_each_markets_own_capture_time_keeps_its_old_answers(self):
        items = self.items(day="sample_day")                                                  # New York was captured at its open
        self.assertEqual((items["5:ENG-003"]["state"], items["5:XLON_MD_Primary"]["state"]), ("discrepancy", "discrepancy"))


class AnExchangeOnHolidayIsNeitherDueNorWaitedFor(support.TempCase):
    """check 10: a service that is down is blocking once one of the engine's markets is due. A market that is shut for a
    holiday has no connections to be due, so it must not make the engine due."""

    def items_with(self, exchanges, *argv):
        folder = self.copy_scenario(PRACTICE)
        support.edit_cell(folder, "iota_engines.csv", support.line_of(folder, "iota_engines.csv", "ENG-003"), "exchange_ids", exchanges)
        shut = support.line_of(folder, "trading_hours.csv", "2026-11-04,XTKS")
        support.edit_cell(folder, "trading_hours.csv", shut, "TradingHours.IsValidDay", "False")      # Tokyo on holiday on the 4th
        support.edit_cell(folder, "trading_hours.csv", shut, "TradingHours.ContinuousOpenTimeUtc", "")
        support.edit_cell(folder, "trading_hours.csv", shut, "TradingHours.ContinuousCloseTimeUtc", "")
        self.assertEqual(self.cli("run", PRACTICE, *argv)[0], 0)
        return support.items_of(json.loads((self.runs / PRACTICE / "evidence.json").read_text(encoding="utf-8")))

    def test_an_engine_whose_only_open_market_is_waiting_stays_not_yet_due_beside_a_holiday(self):
        router = self.items_with("XNAS;XTKS")["10:ENG-003"]
        self.assertEqual((router["state"], router["blocking"]), ("not_yet_due", None))
        self.assertIn("Not due yet: XNAS opens at 14:30Z", router["notes"])

    def test_it_becomes_blocking_when_the_market_that_is_open_for_business_is_due(self):
        router = self.items_with("XNAS;XTKS", "--at", "14:15")["10:ENG-003"]
        self.assertEqual((router["state"], router["blocking"]), ("discrepancy", True))

    def test_an_engine_that_trades_only_on_a_holiday_is_judged_as_before(self):
        router = self.items_with("XTKS")["10:ENG-003"]
        self.assertEqual((router["state"], router["blocking"]), ("discrepancy", True))


class TheTimeOfTheRunIsKept(support.TempCase):
    """cite and score rebuild the evidence sheet from the files, so they must judge the markets at the time the run was given."""

    def router(self):
        evidence = json.loads((self.runs / PRACTICE / "evidence.json").read_text(encoding="utf-8"))
        return support.items_of(evidence)["10:ENG-003"]["state"]

    def write_findings(self):
        (self.runs / PRACTICE / "findings.json").write_text(json.dumps({"scenario": PRACTICE, "findings": [], "reviewed": []}))

    def test_a_cite_after_a_run_at_1415_leaves_the_order_router_a_discrepancy(self):
        self.assertEqual(self.real("run", PRACTICE, "--at", "14:15")[0], 0)
        self.assertEqual(self.router(), "discrepancy")
        self.write_findings()
        self.assertEqual(self.real("cite", PRACTICE)[0], 1)          # the empty findings fail: the evidence is rebuilt all the same
        self.assertEqual(self.router(), "discrepancy")
        evidence = json.loads((self.runs / PRACTICE / "evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(evidence["clock_utc"], "14:15")

    def test_a_score_after_a_run_at_1415_leaves_the_order_router_a_discrepancy(self):
        golden = self.tmp / "golden"
        golden.mkdir()
        (golden / ("%s.engine.json" % PRACTICE)).write_text(json.dumps({"check_states": {}, "item_states": {}}))
        self.assertEqual(self.real("run", PRACTICE, "--at", "14:15")[0], 0)
        self.assertEqual(self.real("score", PRACTICE, "--golden-dir", str(golden))[0], 0)
        self.assertEqual(self.router(), "discrepancy")

    def test_a_run_given_no_time_still_follows_the_run_context_for_cite_and_score(self):
        self.assertEqual(self.real("run", PRACTICE)[0], 0)
        self.write_findings()
        self.real("cite", PRACTICE)
        self.assertEqual(self.router(), "not_yet_due")
        self.assertIsNone(recorded_at(self.runs, PRACTICE))

    def test_the_time_is_read_from_the_run_on_record_and_nowhere_else(self):
        self.assertIsNone(recorded_at(self.runs, PRACTICE))                      # no run yet
        self.real("run", PRACTICE, "--at", "14:15")
        self.assertEqual(recorded_at(self.runs, PRACTICE), "14:15")
        (self.runs / PRACTICE / "run.json").write_text("[1]")
        self.assertIsNone(recorded_at(self.runs, PRACTICE))                      # a record that is not one says nothing
        (self.runs / PRACTICE / "run.json").write_text("{nope")
        self.assertIsNone(recorded_at(self.runs, PRACTICE))


class RecheckAt(support.TempCase):
    def recheck(self, *argv):
        code, text = self.real("recheck", PRACTICE, *argv)
        self.assertEqual(code, 0, text)
        return text

    def history(self):
        return sorted(path.name for path in (self.runs / PRACTICE / "history").iterdir())

    def test_a_recheck_at_1415_shows_the_order_router_turn_from_not_yet_due_to_a_discrepancy(self):
        self.assertEqual(self.real("run", PRACTICE)[0], 0)
        text = self.recheck("--at", "14:15")
        self.assertIn("`10:ENG-003`: not_yet_due -> discrepancy", text)
        self.assertEqual(json.loads((self.runs / PRACTICE / "run.json").read_text())["at"], "14:15")
        self.assertEqual(len(self.history()), 1)

    def test_the_same_time_again_is_not_a_new_run_and_another_time_is(self):
        self.real("run", PRACTICE)
        self.recheck("--at", "14:15")
        text = self.recheck("--at", "14:15")
        self.assertEqual(len(self.history()), 1)
        self.assertIn("`10:ENG-003`: not_yet_due -> discrepancy", text)
        self.recheck()
        self.assertEqual(len(self.history()), 2)

    def test_two_days_are_compared_at_the_same_time(self):
        self.copy_scenario("sample_day")
        self.copy_scenario(PRACTICE)
        code, text = self.cli("recheck", "sample_day", PRACTICE)
        self.assertIn("`10:ENG-003`: discrepancy -> not_yet_due", text)   # each day at its own time: the sample's New York is due
        code, text = self.cli("recheck", "sample_day", PRACTICE, "--at", "07:45")
        self.assertEqual(code, 0, text)
        self.assertIn("## Changed state: 0", text)   # the same files at the same time say the same thing
