"""Check 0: trading hours and applicability.

One item per market that has a session row for the trading date. It cites the rows
that shut the exchange on an earlier day too, such as Tokyo's holiday on the day before.
Also flags every exchange the other files mention that has no session row, because its
timing cannot be judged.
"""
from __future__ import annotations

from premarket.core.items import make_item, scope
from premarket.core.states import Facts
from premarket.core.timeutil import hhmm

CHECK_ID = "0"
NAME = "Trading hours and applicability"
SOP_STEP = "0"
STREAM = "systems-connectivity"
FILES = ["trading_hours.csv", "premarket_sample_sources.csv"]

SOURCE = "engine run model: trading_hours.csv, premarket_sample_sources.csv"

# Other files that name exchanges: (file, column). A cell may be 'XLON;XETR'.
OTHER_EXCHANGE_COLUMNS = [
    ("iota_engines.csv", "exchange_ids"),
    ("feed_health_check.csv", "venue"),
    ("tyburn_check.csv", "venue"),
    ("tfs_check.csv", "market"),
]


def run(ctx):
    items = []
    markets = ctx.require_markets()
    for market in markets.values():
        items.append(market_item(ctx, market))
    for mic, refs in exchanges_without_session_row(ctx).items():
        items.append(make_item(
            CHECK_ID, mic, Facts(missing=("no session row for %s on %s" % (mic, ctx.trading_date),)), scope("exchange", mic),
            "no session row for %s on %s, timing cannot be judged" % (mic, ctx.trading_date),
            "a trading_hours row for every exchange the run uses", SOURCE, refs,
            notes="Referenced by: " + ", ".join("%s line %d" % (r["file"], r["line"]) for r in refs)))
    return items


def earlier_holidays(ctx, market):
    """The rows that mark this exchange shut on a day before the trading date."""
    return [row.evidence() for day, row in sorted(ctx.holiday_rows(market.mic).items()) if day < ctx.trading_day]


def market_item(ctx, market):
    evidence = market.evidence() + earlier_holidays(ctx, market)
    facts = Facts()
    if not market.is_valid_day:
        observed = "not a valid trading day today (holiday)"
    elif market.open_utc is None or market.close_utc is None:
        observed = "valid day but open or close time is empty"
        facts = Facts(missing=("the open or close time is empty",))
    elif market.open_utc >= market.close_utc:
        observed = "open %s is not before close %s" % (hhmm(market.open_utc), hhmm(market.close_utc))
        facts = Facts(breaches=(observed,))
    else:
        observed = "valid day, open %s, close %s, captured %s, %s" % (
            hhmm(market.open_utc), hhmm(market.close_utc), hhmm(market.captured_at),
            market.timing_text())
    return make_item(
        CHECK_ID, market.mic, facts, scope("exchange", market.mic, market.region), observed,
        "open time before close time on a valid day", SOURCE, evidence,
        minutes=market.minutes_to_open)


def exchanges_without_session_row(ctx):
    """MIC -> evidence refs, for exchanges named in other files but not in the market table."""
    found = {}
    for filename, column in OTHER_EXCHANGE_COLUMNS:
        table = ctx.optional_table(filename)
        if table is None:
            continue
        for row in table:
            for mic in (row.get(column) or "").split(";"):
                mic = mic.strip()
                if mic and ctx.market(mic) is None:
                    columns = [table.header[0]] if table.header[0] != column else []
                    found.setdefault(mic, []).append(row.evidence(*(columns + [column])))
    return dict(sorted(found.items()))


def summary_note(ctx):
    """Mention earlier non-trading days, for example the Tokyo holiday on 3 Nov."""
    mentions = []
    for row in ctx.hours_rows():
        if row.get("TradingDate") != ctx.trading_date and row.flag("TradingHours.IsValidDay") is False:
            mentions.append("%s %s (trading_hours.csv line %d)" % (
                row.get("Name"), row.get("TradingDate"), row.line))
    if mentions:
        return "Earlier non-trading rows: " + "; ".join(mentions)
    return ""
