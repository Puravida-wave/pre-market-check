#!/usr/bin/env python3
"""Build the workshop scenario folders from the sample set received on 4 Nov 2026.

inputs/sample_day/     the 22 CSVs exactly as received (never edited), plus context/run_context.json
inputs/best_case/      a clean morning: almost everything passes
inputs/worst_case/     the same morning gone wrong: sample day + seeded exceptions
inputs/worst_case_t2/  the worst case one capture cycle later, for the recheck loop
inputs/held_out/       a clean morning with a different set of faults, for testing the agent on a day it has not seen
inputs/practice/       the practice morning of the workshop: an exact copy of sample_day (files, context/ and all),
                       with one line added to context/run_context.json: clock_utc 07:45, so every market is judged then

Run:  python scripts/build_scenarios.py
Standard library only. Re-running overwrites the CSVs of the four generated folders (their context/ folders
are left alone, except that held_out gets best_case's run_context.json if it has none).
practice is made again whole each time: files and context/ are copied from sample_day.
Every change to the received data is listed below with the reason for it.
"""
import copy
import csv
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "inputs"
SRC = INPUTS / "sample_day"
PRACTICE_CLOCK = "07:45"   # 45 minutes after the sample's own captures, 15 minutes before London opens


def ticks(iso):
    """.NET ticks (100 ns since 0001-01-01T00:00:00Z) for an ISO 8601 UTC time."""
    dt = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return str(621355968000000000 + int(dt.timestamp()) * 10_000_000)


def load():
    tables = {}
    for path in sorted(SRC.glob("*.csv")):
        with path.open(newline="", encoding="utf-8") as f:
            rows = [r for r in csv.reader(f) if r]
        tables[path.stem] = {"header": rows[0], "rows": rows[1:]}
    return tables


def write(name, tables):
    out = INPUTS / name
    out.mkdir(parents=True, exist_ok=True)
    for stem, table in tables.items():
        with (out / f"{stem}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(table["header"])
            w.writerows(table["rows"])


def add(tables, stem, *lines):
    for line in lines:
        row = next(csv.reader([line]))
        assert len(row) == len(tables[stem]["header"]), (stem, line)
        tables[stem]["rows"].append(row)


def replace(tables, stem, *lines):
    tables[stem]["rows"] = []
    add(tables, stem, *lines)


def setcell(tables, stem, key_col, key, col, value):
    header = tables[stem]["header"]
    hits = 0
    for row in tables[stem]["rows"]:
        if row[header.index(key_col)] == key:
            row[header.index(col)] = value
            hits += 1
    assert hits == 1, (stem, key_col, key, hits)


CHG4 ="CHG-20261104-0004,U-EU-EQ,F-MAXGROSS,00023401,SAP.DE,2026-11-04,60000000,2026-11-03T17:52:30Z,RISK-1047,rpatel,akhan,Update,False,2026-11-03T18:19:05Z,EU Equity,EU,MaxGrossNotional,2026-11-04"
CHG5 = "CHG-20261104-0005,U-EU-EQ,F-MAXGROSS,00012346,BARC.L,2026-11-04,12000000,2026-11-03T18:02:11Z,RISK-1045,dchen,dchen,Update,False,2026-11-03T18:03:40Z,EU Equity,EU,MaxGrossNotional,2026-11-04"
CHG6 = "CHG-20261104-0006,U-US-EQ,F-MAXPART,00034567,AAPL.OQ,2026-11-04,0.15,2026-11-03T19:15:00Z,RISK-1046,mlee,akhan,Update,True,2026-11-03T19:40:00Z,US Equity,US,MaxParticipationRate,2026-11-04"
RI784 = 'RI-000784,2026-11-03T17:40:00Z,Closed,2026-11-03T18:20:00Z,LimitChange,Lower SAP.DE gross limit,"Reduce max gross notional to 6,000,000 USD for SAP.DE",2026-11-04T00:00:00Z,00454,Update,1,rpatel,rpatel,akhan,https://jira.example.com/browse/RISK-1047,2026-11-04'


def build_worst(base):
    w = copy.deepcopy(base)

    # Check 0 and 11. XPAR had a dead feed but no session row, so its timing could not be judged.
    # XHKG is added as a market that is simply not due yet (captured 84 minutes before its open).
    # XNYS stays absent on purpose: ENG-003 lists it, so the run has a market with no session evidence.
    add(w, "trading_hours",
        "PROD,EU,2026-11-04T05:00:00Z,1,2026-11-04,XPAR,True,2026-11-04T08:00:00Z,2026-11-04T16:30:00Z",
        "PROD,APAC,2026-11-03T22:00:00Z,1,2026-11-04,XHKG,True,2026-11-04T01:30:00Z,2026-11-04T08:00:00Z")
    add(w, "premarket_sample_sources",
        "premarket_XPAR_20261104.csv,tyburn,2026-11-04T07:30:10Z,0,XPAR,EU",
        "premarket_XHKG_20261104.csv,tyburn,2026-11-04T00:05:30Z,0,XHKG,APAC")
    add(w, "feed_health_check", "XHKG,EQ-APAC-1,HK1,0.00")

    # Check 1. As received, QTG equals Bloomberg everywhere, so a QTG-vs-Bloomberg check finds nothing.
    add(w, "close_price_check",
        "HSBA.L,2026-11-03,702.30,707.90,707.90",   # QTG 79 bps away from both vendors
        "BNP.PA,2026-11-03,,61.42,61.42",           # QTG close missing
        "MSFT.OQ,2026-11-03,-1,415.20,415.20",      # missing-price sentinel instead of a close
        "SIE.DE,2026-11-02,182.44,182.44,182.44")   # stale: XETR traded on 3 Nov

    # Check 2. Adds a break that a corporate action explains (SAP.DE) and a missing leg (BNP.PA).
    add(w, "position_extractor", "00056789,BNP.PA,22000,XPAR")
    add(w, "position_bookings", "BNP.PA,66.21,22000")
    setcell(w, "position_bookings", "ric", "SAP.DE", "backOfficePosition", "17300")

    # Check 3. Adds an explicit requested-but-zero-approved broker.
    add(w, "borrow_check", "Nomura,30000000,0")

    # Checks 5 and 15. The received set has no Error level, so an Error-only filter flags nothing.
    add(w, "alerts_check",
        "Borrow,Error,False,BorrowGenerator_Nomura,2026-11-04T06:50:12Z",   # internal borrow failure
        "Feed,Error,True,XPAR_MD_Primary,2026-11-04T07:02:44Z")             # acknowledged, not fixed

    # Checks 6 and 6b. Adds a self-approved change, a rejected change sitting in the entered settings,
    # and an instruction whose ticket matches but whose entered value has an extra zero.
    add(w, "risk_settings_check", CHG4, CHG5, CHG6)
    add(w, "risk_instruction_changes", CHG4)
    add(w, "risk_instructions", RI784)

    # Check 7. As received, every Tyburn is 0 seconds old. XTKS is now 21 minutes old at its capture.
    setcell(w, "tyburn_check", "venue", "XTKS", "ticks", ticks("2026-11-03T23:44:00Z"))

    # Check 8. As received, every change lands before the session starts.
    add(w, "tfs_check", "IcebergOrders,Modified,2026-11-04T00:03:10Z,XTKS,2026-11-04T00:00:00Z")

    # Check 13. Adds a full-strength alpha that is not healthy.
    add(w, "alpha_status_check", "ALPHA_QUAL_05,1.0,Stale")
    return w


def build_t2(worst):
    t = copy.deepcopy(worst)
    # New captures for the EU markets (10 minutes to the open) and Hong Kong (now inside its lead time).
    for mic, when in (("XLON", "2026-11-04T07:50:00Z"), ("XETR", "2026-11-04T07:50:05Z"),
                      ("XPAR", "2026-11-04T07:50:10Z"), ("XHKG", "2026-11-04T00:35:30Z")):
        setcell(t, "premarket_sample_sources", "capture_exchange", mic, "captured_at_utc", when)
    setcell(t, "premarket_sample_sources", "capture_exchange", "XPAR", "rows", "9876")
    setcell(t, "premarket_sample_sources", "capture_exchange", "XHKG", "rows", "14200")

    # Resolved: the Paris feed and Tyburn came up, Hong Kong connected on time, UBS responded.
    setcell(t, "feed_health_check", "venue", "XPAR", "heartbeat_rate", "0.97")
    setcell(t, "feed_health_check", "venue", "XHKG", "heartbeat_rate", "0.99")
    add(t, "tyburn_check",
        "XPAR,EQ-EU-2,LD4,%s,2026-11-04T07:50:10Z" % ticks("2026-11-04T07:50:10Z"),
        "XHKG,EQ-APAC-1,HK1,%s,2026-11-04T00:35:30Z" % ticks("2026-11-04T00:35:30Z"))
    setcell(t, "borrow_check", "PrimeBrokerBankName", "UBS",
            "BorrowUtilisationStats.ApprovedBorrowDollars", "41500000")

    # New: the 07:42Z XLON feed alert was an early warning. The evidence has now caught up with it.
    setcell(t, "feed_health_check", "venue", "XLON", "heartbeat_rate", "0.41")
    setcell(t, "tyburn_check", "venue", "XLON", "captured_at_utc", "2026-11-04T07:50:00Z")
    setcell(t, "tyburn_check", "venue", "XLON", "ticks", ticks("2026-11-04T07:36:40Z"))   # 800 s old
    setcell(t, "tyburn_check", "venue", "XETR", "captured_at_utc", "2026-11-04T07:50:05Z")
    setcell(t, "tyburn_check", "venue", "XETR", "ticks", ticks("2026-11-04T07:50:05Z"))

    # Acknowledged is not fixed: the ENG-003 alert is now acknowledged, the order-router is still down.
    setcell(t, "alerts_check", "alertObjectName", "ENG-003", "acknowledged", "True")
    return t


def build_best(base):
    b = copy.deepcopy(base)
    replace(b, "trading_hours",
            "PROD,EU,2026-11-04T05:00:00Z,1,2026-11-04,XLON,True,2026-11-04T08:00:00Z,2026-11-04T16:30:00Z",
            "PROD,EU,2026-11-04T05:00:00Z,1,2026-11-04,XETR,True,2026-11-04T08:00:00Z,2026-11-04T16:30:00Z",
            "PROD,EU,2026-11-04T05:00:00Z,1,2026-11-04,XPAR,True,2026-11-04T08:00:00Z,2026-11-04T16:30:00Z",
            "PROD,US,2026-11-04T05:00:00Z,1,2026-11-04,XNAS,True,2026-11-04T14:30:00Z,2026-11-04T21:00:00Z",
            "PROD,US,2026-11-04T05:00:00Z,1,2026-11-04,XNYS,True,2026-11-04T14:30:00Z,2026-11-04T21:00:00Z",
            "PROD,APAC,2026-11-02T22:00:00Z,1,2026-11-03,XTKS,False,,",
            "PROD,APAC,2026-11-03T22:00:00Z,1,2026-11-04,XTKS,True,2026-11-04T00:00:00Z,2026-11-04T06:30:00Z",
            "PROD,APAC,2026-11-03T22:00:00Z,1,2026-11-04,XHKG,True,2026-11-04T01:30:00Z,2026-11-04T08:00:00Z")
    # Every market is captured before its open. Hong Kong is captured early, so it is not due yet.
    replace(b, "premarket_sample_sources",
            "premarket_XLON_20261104.csv,tyburn,2026-11-04T07:30:00Z,18422,XLON,EU",
            "premarket_XETR_20261104.csv,tyburn,2026-11-04T07:30:05Z,15210,XETR,EU",
            "premarket_XPAR_20261104.csv,tyburn,2026-11-04T07:30:10Z,9876,XPAR,EU",
            "premarket_XNAS_20261104.csv,tyburn,2026-11-04T14:00:00Z,40318,XNAS,US",
            "premarket_XNYS_20261104.csv,tyburn,2026-11-04T14:00:05Z,35102,XNYS,US",
            "premarket_XTKS_20261104.csv,tyburn,2026-11-03T23:35:00Z,22764,XTKS,APAC",
            "premarket_XHKG_20261104.csv,tyburn,2026-11-03T23:35:30Z,0,XHKG,APAC")
    # 7203.T keeps its 2 Nov close: Tokyo was shut on 3 Nov, so this is explained, not wrong.
    replace(b, "close_price_check",
            "VOD.L,2026-11-03,72.14,72.14,72.14",
            "BARC.L,2026-11-03,301.55,301.55,301.60",
            "SAP.DE,2026-11-03,238.40,238.40,238.40",
            "BNP.PA,2026-11-03,61.42,61.42,61.42",
            "AAPL.OQ,2026-11-03,231.87,231.87,231.87",
            "7203.T,2026-11-02,2895.5,2895.5,2895.0")
    add(b, "position_extractor", "00056789,BNP.PA,22000,XPAR")
    add(b, "position_epsilon", "00056789,22000")
    add(b, "position_bookings", "BNP.PA,66.21,22000")
    setcell(b, "position_epsilon", "dpfmId", "00034567", "epsilonPosition", "42000")
    replace(b, "manual_trades_check",
            "MT-0004512,00012345,VOD.L,250000,Buy,2026-11-03,,EQ-EU-01,GSCO",
            "MT-0004515,00045678,7203.T,3000,Sell,2026-11-02,0128,EQ-APAC-01,UBSS")
    replace(b, "borrow_check",
            "Goldman Sachs,125000000,118500000",
            "Morgan Stanley,98000000,98000000",
            "J.P. Morgan,76500000,74200000",
            "UBS,42000000,41500000",
            "Barclays,15000000,15000000")
    # orderbook_check is left as received: the counters are nonzero, but the check does not apply today.
    replace(b, "alerts_check",
            "Position,Warning,True,PositionReconciler_EU,2026-11-04T06:15:03Z",
            "Risk,Info,True,RiskLimitService,2026-11-04T05:58:30Z",
            "Feed,Info,True,XLON_MD_Primary,2026-11-04T06:02:10Z")
    replace(b, "risk_instruction_changes",
            "CHG-20261104-0001,U-EU-EQ,F-MAXGROSS,00012345,VOD.L,2026-11-04,15000000,2026-11-03T16:42:10Z,RISK-1042,jsmith,akhan,Update,False,2026-11-03T17:05:33Z,EU Equity,EU,MaxGrossNotional,2026-11-04",
            "CHG-20261104-0003,U-APAC-EQ,F-MAXPART,00045678,7203.T,2026-11-04,0.08,2026-11-03T23:02:15Z,RISK-1044,tnakamura,akhan,Update,True,2026-11-03T23:30:00Z,APAC Equity,APAC,MaxParticipationRate,2026-11-04")
    replace(b, "risk_instructions",
            'RI-000781,2026-11-03T16:30:00Z,Closed,2026-11-03T17:06:00Z,LimitChange,Raise VOD.L gross limit,"Increase max gross notional to 15,000,000 USD for VOD.L",2026-11-04T00:00:00Z,00451,Update,1,jsmith,rpatel,akhan,https://jira.example.com/browse/RISK-1042,2026-11-04',
            'RI-000783,2026-11-03T22:55:00Z,Rejected,2026-11-03T23:30:00Z,LimitChange,Lower 7203.T participation,"Reduce max participation rate to 8%; rejected, conflicts with APAC policy",2026-11-04T00:00:00Z,00453,Update,2,tnakamura,kyamada,akhan,https://jira.example.com/browse/RISK-1044,2026-11-04')
    replace(b, "tyburn_check",
            "XLON,EQ-EU-1,LD4,%s,2026-11-04T07:30:00Z" % ticks("2026-11-04T07:30:00Z"),
            "XETR,EQ-EU-1,FR2,%s,2026-11-04T07:30:05Z" % ticks("2026-11-04T07:30:05Z"),
            "XPAR,EQ-EU-2,LD4,%s,2026-11-04T07:30:10Z" % ticks("2026-11-04T07:30:10Z"),
            "XNAS,EQ-US-1,NY4,%s,2026-11-04T14:00:00Z" % ticks("2026-11-04T14:00:00Z"),
            "XNYS,EQ-US-1,NY4,%s,2026-11-04T14:00:05Z" % ticks("2026-11-04T14:00:05Z"),
            "XTKS,EQ-APAC-1,TY3,%s,2026-11-03T23:35:00Z" % ticks("2026-11-03T23:35:00Z"))
    # One strength change is larger than the placeholder limit, and a release note explains it.
    replace(b, "alpha_strength_current",
            "ALPHA_MOM_01,EU,Continuous,0.82",
            "ALPHA_MOM_01,US,Continuous,0.76",
            "ALPHA_REV_02,EU,Continuous,0.57",
            "ALPHA_REV_02,APAC,Continuous,0.44",
            "ALPHA_VOL_03,US,Continuous,0.57",
            "ALPHA_VOL_03,EU,Continuous,0.50",
            "ALPHA_CARRY_04,APAC,Continuous,0.50")
    for row in b["iota_services"]["rows"]:
        if row[0] == "ENG-003" and row[1] == "order-router":
            row[2] = "True"
    replace(b, "feed_health_check",
            "XLON,EQ-EU-1,LD4,1.00",
            "XETR,EQ-EU-1,FR2,0.98",
            "XPAR,EQ-EU-2,LD4,0.99",
            "XNAS,EQ-US-1,NY4,1.00",
            "XNYS,EQ-US-1,NY4,1.00",
            "XTKS,EQ-APAC-1,TY3,0.99",
            "XHKG,EQ-APAC-1,HK1,0.00")
    setcell(b, "forecast_desire_check", "Region", "APAC", "VanillaForecastStats.GoodPercentage", "97.3")
    setcell(b, "forecast_desire_check", "Region", "APAC", "ForecastValidityStats.MissingForecast", "4")
    setcell(b, "forecast_desire_check", "Region", "APAC",
            "ForecastValidityStats.ProportionOfAlphasWithBadForecasts", "0.022")
    setcell(b, "forecast_desire_check", "Region", "APAC", "ForecastTotalReturn", "0.0011")
    setcell(b, "forecast_desire_check", "Region", "APAC", "TodaysForecastContribution", "0.00019")
    replace(b, "alpha_status_check",
            "ALPHA_MOM_01,0.82,Fresh",
            "ALPHA_REV_02,0.57,Fresh",
            "ALPHA_VOL_03,0.57,Fresh",
            "ALPHA_CARRY_04,0.50,Fresh")
    return b


def build_held_out(best):
    """A clean morning (best_case) with faults the agent has not seen in the worksheet scenarios."""
    h = copy.deepcopy(best)

    # Check 11 and 7. Frankfurt's feed is dead and its Tyburn row is gone, 50 minutes before its open.
    setcell(h, "feed_health_check", "venue", "XETR", "heartbeat_rate", "0.00")
    h["tyburn_check"]["rows"] = [r for r in h["tyburn_check"]["rows"] if r[0] != "XETR"]

    # Check 5. A red feed alert nobody has acknowledged, and an alpha warning nobody has acknowledged.
    add(h, "alerts_check",
        "Feed,Critical,False,XETR_MD_Primary,2026-11-04T07:10:00Z",
        "Alpha,Warning,False,ALPHA_MOM_01,2026-11-04T06:40:00Z")

    # Check 3. One broker has not answered.
    setcell(h, "borrow_check", "PrimeBrokerBankName", "Morgan Stanley",
            "BorrowUtilisationStats.ApprovedBorrowDollars", "")

    # Checks 2 and 2b. Epsilon is 250,000 short of the bookings for VOD.L, and the manual trade has no CA reference.
    setcell(h, "position_epsilon", "dpfmId", "00012345", "epsilonPosition", "1000000")

    # Checks 6 and 6b. The entered value has lost a zero: 1,500,000 against an instruction for 15,000,000.
    for stem in ("risk_settings_check", "risk_instruction_changes"):
        setcell(h, stem, "changeId", "CHG-20261104-0001", "value", "1500000")

    # Check 13. A healthy-looking alpha is stale.
    setcell(h, "alpha_status_check", "AlphaName", "ALPHA_MOM_01", "StalenessInfo.Status", "Stale")
    return h


def copy_run_context(name):
    """Give a generated scenario best_case's run_context.json if it has none. Never touches the .md files."""
    context = INPUTS / name / "context"
    context.mkdir(parents=True, exist_ok=True)
    if not (context / "run_context.json").exists():
        shutil.copy(INPUTS / "best_case" / "context" / "run_context.json", context / "run_context.json")


def build_practice():
    """The practice morning: sample_day as received, byte for byte, with the one clock added to its run context."""
    out = INPUTS / "practice"
    shutil.rmtree(out, ignore_errors=True)
    shutil.copytree(SRC, out)
    context = out / "context" / "run_context.json"
    text = context.read_text(encoding="utf-8").rstrip()
    assert text.endswith("}") and "clock_utc" not in text, "unexpected run_context.json in sample_day"
    context.write_text('%s,\n  "clock_utc": "%s"\n}\n' % (text[:-1].rstrip(), PRACTICE_CLOCK), encoding="utf-8")


def main():
    base = load()
    assert len(base) == 22, "expected the 22 received CSVs in inputs/sample_day, found %d" % len(base)
    worst = build_worst(base)
    write("worst_case", worst)
    write("worst_case_t2", build_t2(worst))
    best = build_best(base)
    write("best_case", best)
    write("held_out", build_held_out(best))
    copy_run_context("held_out")
    build_practice()
    print("Built best_case, held_out, practice, worst_case and worst_case_t2 from %d received files." % len(base))


if __name__ == "__main__":
    main()
