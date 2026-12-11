"""Check 1: close prices.

QTG close against Bloomberg and Reuters, and the close date against the
exchange's previous valid session.
"""
from __future__ import annotations

from datetime import timedelta

from premarket.core.csvio import BadCell
from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts
from premarket.core.timeutil import parse_date

CHECK_ID = "1"
NAME = "Close prices"
SOP_STEP = "1"
STREAM = "prices-positions"
FILES = ["close_price_check.csv"]

VENDORS = [("bbg", "Bloomberg"), ("reu", "Reuters")]


def run(ctx):
    suffix_map = ctx.config["ric_suffix_to_exchange"]
    tolerance = ctx.threshold("close_price", "tolerance_bps")
    sentinels = ctx.threshold("close_price", "missing_sentinels")
    table = ctx.table("close_price_check.csv")
    items = []
    for row in table:
        ric = row.get("id")
        if ric is None:
            items.append(make_item(
                CHECK_ID, key_of(ric, row), Facts(missing=("the id cell is empty",)), scope("security", "(empty)"),
                "the id cell is empty, so the exchange cannot be worked out",
                "QTG within the tolerance of Bloomberg and Reuters", ctx.source("close_price", "tolerance_bps"),
                [row.evidence()]))
            continue
        mic = suffix_map.get(ric.rsplit(".", 1)[-1]) if "." in ric else None
        items.append(price_item(ctx, row, ric, mic, tolerance, sentinels))
    return items


def clean_price(row, column, sentinels):
    """The price as a number, or None when it is empty or a missing-price sentinel."""
    value = row.number(column)
    if value is None or value in sentinels:
        return None
    return value


def bps_difference(a, b):
    """abs(a - b) / b in basis points, or None when b is zero."""
    if b == 0:
        return None
    return abs(a - b) / abs(b) * 10000


def previous_valid_session(trading_day, holidays):
    """Step back a day at a time, skipping weekends and this exchange's holidays.

    Returns (expected date, previous weekday ignoring holidays, holidays skipped)."""
    previous_weekday = trading_day - timedelta(days=1)
    while previous_weekday.weekday() >= 5:
        previous_weekday -= timedelta(days=1)
    day = trading_day - timedelta(days=1)
    skipped = []
    for _ in range(60):
        if day.weekday() < 5:
            if day not in holidays:
                return day, previous_weekday, skipped
            skipped.append(holidays[day])
        day -= timedelta(days=1)
    raise BadCell("no valid session found in the 60 days before %s" % trading_day)


def price_item(ctx, row, ric, mic, tolerance, sentinels):
    evidence = [row.evidence()]
    item_scope = scope("security", ric, ctx.region_of(mic))
    minutes = ctx.minutes_to_open(mic)
    expected_text = "QTG within %s bps of Bloomberg and Reuters, dated the previous valid session" % tolerance
    source = ctx.source("close_price", "tolerance_bps")
    if mic is None:
        return make_item(CHECK_ID, ric, Facts(missing=("no exchange is mapped for the suffix of %s" % ric,)), item_scope,
                         "no exchange mapped for the suffix of %s" % ric, expected_text, source,
                         evidence, notes="Add the suffix to ric_suffix_to_exchange in config/thresholds.json.")

    missing = []
    breaches = []
    explained_by = ""
    facts = []
    notes = []

    qtg = clean_price(row, "qtg", sentinels)
    vendor_prices = {key: clean_price(row, key, sentinels) for key, _ in VENDORS}
    if qtg is None:
        missing.append("qtg is missing (%s)" % describe_missing(row, "qtg"))
        facts.append("qtg missing (%s)" % describe_missing(row, "qtg"))
    else:
        facts.append("qtg %s" % row.get("qtg"))
    for key, label in VENDORS:
        price = vendor_prices[key]
        if price is None:
            missing.append("%s is missing (%s)" % (key, describe_missing(row, key)))
            facts.append("%s missing (%s)" % (key, describe_missing(row, key)))
            continue
        if qtg is None:
            facts.append("%s %s" % (key, row.get(key)))
            continue
        bps = bps_difference(qtg, price)
        if bps is None:
            missing.append("%s is zero, so there is nothing to compare with" % key)
            facts.append("%s is zero, no comparison" % key)
            continue
        facts.append("%s %s (%.1f bps)" % (key, row.get(key), bps))
        if round(bps, 6) > tolerance:
            breaches.append("qtg differs from %s by %.1f bps, above %s bps" % (label, bps, tolerance))
            notes.append("qtg differs from %s by %.1f bps, above %s bps." % (label, bps, tolerance))

    expected_day, previous_weekday, skipped = previous_valid_session(ctx.trading_day, ctx.holiday_rows(mic))
    row_date_text = row.get("date")
    if row_date_text is None:
        missing.append("the close date is missing")
        facts.append("date missing")
    else:
        row_day = parse_date(row_date_text)
        facts.append("date %s (expected %s)" % (row_date_text, expected_day))
        if row_day != expected_day:
            breaches.append("the close is dated %s, not the previous valid session %s" % (row_date_text, expected_day))
            notes.append("Close dated %s but the previous valid session for %s was %s: stale or wrong date."
                         % (row_date_text, mic, expected_day))
        elif expected_day != previous_weekday:
            explained_by = "%s was not a valid day for %s" % (skipped[0].get("TradingDate"), mic)
            for holiday_row in skipped:
                evidence.append(holiday_row.evidence())
            notes.append("%s was not a valid day for %s (trading_hours.csv line %s), so %s is the previous session."
                         % (skipped[0].get("TradingDate"), mic, ", ".join(str(r.line) for r in skipped),
                            expected_day))
    return make_item(CHECK_ID, ric, Facts(missing=tuple(missing), breaches=tuple(breaches), explained_by=explained_by),
                     item_scope, ", ".join(facts), expected_text, source, evidence, notes=" ".join(notes),
                     minutes=minutes)


def describe_missing(row, column):
    text = row.get(column)
    return "empty" if text is None else "sentinel %s" % text
