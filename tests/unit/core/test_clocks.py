"""The market clocks report: each market's session in trading_hours.csv against its own clock on its trading date, and every
time in a day's files that does not say its time zone. Made-up rows only: no client data."""
from __future__ import annotations

import json

import support
from premarket.core import clocks

HEADER = ("Env,Region,Timestamp,Cycle,TradingDate,Name,TradingHours.IsValidDay,"
          "TradingHours.ContinuousOpenTimeUtc,TradingHours.ContinuousCloseTimeUtc")
SAMPLE_DAYS = ("practice", "sample_day", "best_case", "worst_case", "worst_case_t2")
REAL_CONFIG = support.REPO_ROOT / "config"


class Clocks(support.TempCase):
    def day(self, sessions, **files):
        """A made-up day: trading_hours.csv from `sessions` (region, date, mic, valid, open, close), and any other file given."""
        folder = self.inputs / "made_up"
        folder.mkdir(parents=True)
        lines = [HEADER] + ["DEV,%s,2026-01-01T05:00:00Z,1,%s,%s,%s,%s,%s" % row for row in sessions]
        (folder / "trading_hours.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        for name, text in files.items():
            (folder / name).write_text(text, encoding="utf-8")
        return folder

    def config(self, markets):
        folder = self.tmp / "config"
        folder.mkdir()
        (folder / "markets.json").write_text(json.dumps({"markets": markets}), encoding="utf-8")
        return folder

    def market(self, report, mic):
        return next(market for market in report["markets"] if market["mic"] == mic)

    def test_every_sample_day_keeps_each_market_on_its_own_clock(self):
        for day in SAMPLE_DAYS:
            with self.subTest(day=day):
                report = clocks.report(support.INPUTS / day, REAL_CONFIG)
                self.assertEqual({market["state"] for market in report["markets"]}, {"matches"}, report)
                self.assertEqual(report["unzoned"], [])
                self.assertEqual(report["problems"], [])

    def test_a_file_the_csv_reader_cannot_read_is_a_problem_in_words_and_never_a_crash(self):
        folder = self.day([("EU", "2026-07-01", "XLON", "True", "2026-07-01T07:00:00Z", "2026-07-01T15:30:00Z")])
        (folder / "not_utf8.csv").write_bytes(b"a,b\n\xff\xfe,2\n")
        (folder / "too_long.csv").write_bytes(b'"' + b"x" * 200000 + b'",b\n')
        report = clocks.report(folder, REAL_CONFIG)
        self.assertEqual(self.market(report, "XLON")["state"], "matches")
        self.assertEqual([problem.split(" could not be read")[0] for problem in report["problems"]], ["not_utf8.csv", "too_long.csv"])

    def test_a_summer_date_with_winter_hours_differs(self):
        report = clocks.report(self.day([("EU", "2026-07-01", "XLON", "True", "2026-07-01T08:00:00Z", "2026-07-01T16:30:00Z")]),
                               REAL_CONFIG)
        london = self.market(report, "XLON")
        self.assertEqual(london["state"], "differs")
        self.assertEqual((london["clock_open"], london["clock_close"]), ("2026-07-01T07:00:00Z", "2026-07-01T15:30:00Z"))
        self.assertEqual(london["where"], "trading_hours.csv line 2")
        self.assertIn("07:00 UTC", london["sentence"])
        self.assertIn("60 minutes", london["sentence"])

    def test_the_weeks_when_new_york_and_london_change_their_clocks_apart(self):
        # 10 March 2026: New York moved to summer time on 8 March, London moves on 29 March.
        report = clocks.report(self.day([
            ("US", "2026-03-10", "XNYS", "True", "2026-03-10T13:30:00Z", "2026-03-10T20:00:00Z"),
            ("EU", "2026-03-10", "XLON", "True", "2026-03-10T08:00:00Z", "2026-03-10T16:30:00Z"),
            ("US", "2026-03-10", "XNAS", "True", "2026-03-10T14:30:00Z", "2026-03-10T21:00:00Z"),
        ]), REAL_CONFIG)
        self.assertEqual(self.market(report, "XNYS")["state"], "matches")
        self.assertEqual(self.market(report, "XLON")["state"], "matches")
        self.assertEqual(self.market(report, "XNAS")["state"], "differs")
        self.assertEqual(self.market(report, "XNAS")["clock_open"], "2026-03-10T13:30:00Z")

    def test_a_time_with_no_zone_is_reported_and_never_taken_as_utc(self):
        alerts = "id,timestamp,text\nA1,2026-11-04 07:42:18,feed down\nA2,2026-11-04T07:43:00Z,feed up\n"
        report = clocks.report(self.day([("EU", "2026-11-04", "XLON", "True", "2026-11-04T08:00:00", "2026-11-04T16:30:00Z")],
                                        **{"alerts_check.csv": alerts}), REAL_CONFIG)
        london = self.market(report, "XLON")
        self.assertEqual(london["state"], "not_checked")
        self.assertIn("no time zone", london["sentence"])
        self.assertEqual(report["unzoned"], [
            {"file": "alerts_check.csv", "line": 2, "column": "timestamp", "value": "2026-11-04 07:42:18"},
            {"file": "trading_hours.csv", "line": 2, "column": "TradingHours.ContinuousOpenTimeUtc", "value": "2026-11-04T08:00:00"},
        ])
        self.assertEqual(report["unzoned_total"], 2)

    def test_a_blank_open_is_not_checked_and_never_read_as_zero(self):
        report = clocks.report(self.day([("EU", "2026-11-04", "XLON", "True", "", "2026-11-04T16:30:00Z")]), REAL_CONFIG)
        london = self.market(report, "XLON")
        self.assertEqual(london["state"], "not_checked")
        self.assertIsNone(london["file_open"])
        self.assertIn("blank", london["sentence"])

    def test_a_time_that_does_not_end_in_a_zone_is_not_checked_and_never_read_as_utc(self):
        # Tokyo opens at 00:00 UTC, so a date alone, read as midnight UTC, would match. Only Z or an offset like +09:00 counts.
        close = "2026-11-04T06:30:00Z"
        report = clocks.report(self.day([
            ("APAC", "2026-11-04", "XTKS", "True", "2026-11-04", close),
            ("APAC", "2026-11-04", "XTKS", "True", "2026-11-04T00:00:00Z", "2026-11-04"),
            ("APAC", "2026-11-04", "XTKS", "True", "2026-11-04T09:00:00+0900", close),
        ]), REAL_CONFIG)
        rows = [(clocks.OPEN, "2026-11-04"), (clocks.CLOSE, "2026-11-04"), (clocks.OPEN, "2026-11-04T09:00:00+0900")]
        self.assertEqual(len(report["markets"]), 3)
        for line, market, (column, value) in zip((2, 3, 4), report["markets"], rows):
            with self.subTest(line=line):
                self.assertEqual(market["state"], "not_checked", market["sentence"])
                self.assertIsNone(market["clock_open"])
                self.assertIn("trading_hours.csv line %d" % line, market["sentence"])
                self.assertIn(column, market["sentence"])
                self.assertIn(value, market["sentence"])
                self.assertIn("no time zone", market["sentence"])

    def test_a_time_that_ends_in_an_offset_is_compared_at_that_offset(self):
        # 09:00 at +01:00 is 08:00 UTC, which is when London opens in November.
        report = clocks.report(self.day([("EU", "2026-11-04", "XLON", "True", "2026-11-04T09:00:00+01:00", "2026-11-04T16:30:00Z")]),
                               REAL_CONFIG)
        self.assertEqual(self.market(report, "XLON")["state"], "matches")

    def test_a_missing_open_column_is_named_and_is_not_called_blank(self):
        header = HEADER.replace(",TradingHours.ContinuousOpenTimeUtc", "")
        sessions = header + "\nDEV,EU,2026-01-01T05:00:00Z,1,2026-11-04,XLON,True,2026-11-04T16:30:00Z\n"
        report = clocks.report(self.day([], **{"trading_hours.csv": sessions}), REAL_CONFIG)
        london = self.market(report, "XLON")
        self.assertEqual(london["state"], "not_checked")
        self.assertIn("TradingHours.ContinuousOpenTimeUtc", london["sentence"])
        self.assertNotIn("blank", london["sentence"])
        self.assertEqual(london["where"], "trading_hours.csv line 2")

    def test_a_gap_of_thirty_seconds_differs_because_times_are_compared_exactly(self):
        report = clocks.report(self.day([("EU", "2026-11-04", "XLON", "True", "2026-11-04T08:00:30Z", "2026-11-04T16:30:00Z")]),
                               REAL_CONFIG)
        london = self.market(report, "XLON")
        self.assertEqual(london["state"], "differs")
        self.assertIn("opens", london["sentence"])
        self.assertNotIn("closes", london["sentence"])
        self.assertIn("0.5 minutes later", london["sentence"])

    def test_a_closed_day_has_no_session_to_compare(self):
        report = clocks.report(self.day([("APAC", "2026-11-03", "XTKS", "False", "", "")]), REAL_CONFIG)
        self.assertEqual(report["markets"], [])

    def test_a_market_the_desk_has_not_given_hours_for_is_not_checked(self):
        report = clocks.report(self.day([("EU", "2026-11-04", "XLON", "True", "2026-11-04T08:00:00Z", "2026-11-04T16:30:00Z")]),
                               self.config({}))
        london = self.market(report, "XLON")
        self.assertEqual(london["state"], "not_checked")
        self.assertIn("markets.json", london["sentence"])

    def test_a_zone_this_machine_does_not_know_is_not_checked(self):
        config = self.config({"XLON": {"zone": "Mars/Olympus_Mons", "open": "08:00", "close": "16:30"}})
        report = clocks.report(self.day([("EU", "2026-11-04", "XLON", "True", "2026-11-04T08:00:00Z", "2026-11-04T16:30:00Z")]),
                               config)
        london = self.market(report, "XLON")
        self.assertEqual(london["state"], "not_checked")
        self.assertIn("Mars/Olympus_Mons", london["sentence"])

    def test_hours_that_are_not_a_time_of_day_are_not_checked(self):
        config = self.config({"XLON": {"zone": "Europe/London", "open": "8am", "close": "16:30"}})
        report = clocks.report(self.day([("EU", "2026-11-04", "XLON", "True", "2026-11-04T08:00:00Z", "2026-11-04T16:30:00Z")]),
                               config)
        self.assertEqual(self.market(report, "XLON")["state"], "not_checked")
        self.assertIn("8am", self.market(report, "XLON")["sentence"])

    def test_without_the_config_or_the_session_file_it_says_so(self):
        folder = self.day([("EU", "2026-11-04", "XLON", "True", "2026-11-04T08:00:00Z", "2026-11-04T16:30:00Z")])
        report = clocks.report(folder, self.tmp / "no_config_here")
        self.assertEqual(self.market(report, "XLON")["state"], "not_checked")
        self.assertTrue(any("markets.json" in problem for problem in report["problems"]))
        (folder / "trading_hours.csv").unlink()
        report = clocks.report(folder, REAL_CONFIG)
        self.assertEqual(report["markets"], [])
        self.assertTrue(any("trading_hours.csv" in problem for problem in report["problems"]))

    def test_the_command_passes_a_clean_day_and_fails_one_that_differs(self):
        code, text = self.real("clocks", "practice")
        self.assertEqual(code, 0, text)
        self.assertIn("XLON", text)
        self.day([("EU", "2026-07-01", "XLON", "True", "2026-07-01T08:00:00Z", "2026-07-01T16:30:00Z")])
        code, text = self.cli("clocks", "made_up")
        self.assertEqual(code, 1, text)
        self.assertIn("differs", text)
        code, text = self.cli("clocks", "no_such_day")
        self.assertEqual(code, 2, text)


if __name__ == "__main__":
    import unittest
    unittest.main()
