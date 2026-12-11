"""Check 8: Tyburn signals and features. Did each change land before the session started?

Every item is passed to the agent, who compares it with context/releases.md.
"""
from __future__ import annotations

from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts
from premarket.core.timeutil import hhmm, parse_utc

CHECK_ID = "8"
NAME = "Tyburn signals and features"
SOP_STEP = "8"
STREAM = "risk-changes"
FILES = ["tfs_check.csv"]


def run(ctx):
    items = []
    for row in ctx.table("tfs_check.csv"):
        market = row.get("market")
        feature = row.get("tradingFeatureName")
        key = key_of("%s:%s" % (market, feature) if market and feature else None, row)
        landed_text = row.get("dateTimeStampUtc")
        start_text = row.get("session_start_utc")
        if landed_text is None or start_text is None or market is None:
            items.append(make_item(
                CHECK_ID, key, Facts(missing=("the market, the landing time or the session start is empty",)),
                scope("exchange", market or "(empty)", ctx.region_of(market)),
                "%s: the market, landing time or session start is empty" % (feature or "(no feature name)"),
                "change lands before the session start", "SOP step %s" % SOP_STEP, [row.evidence()],
                notes="Compare with context/releases.md.", review=True, minutes=ctx.minutes_to_open(market)))
            continue
        landed = parse_utc(landed_text)
        start = parse_utc(start_text)
        late_seconds = (landed - start).total_seconds()
        if late_seconds > 0:
            observed = "%s %s landed %s, %g s after session start %s" % (
                feature, row.get("changeType"), hhmm(landed), late_seconds, hhmm(start))
            facts = Facts(breaches=(observed,))
            notes = "Landed after the session started: pick-up by the engine is uncertain."
        else:
            facts = Facts()
            observed = "%s %s landed %s, %g s before session start %s" % (
                feature, row.get("changeType"), hhmm(landed), -late_seconds, hhmm(start))
            notes = ""
        notes = (notes + " Compare with context/releases.md.").strip()
        items.append(make_item(
            CHECK_ID, key, facts, scope("exchange", market, ctx.region_of(market)),
            observed, "change lands before the session start", "SOP step %s" % SOP_STEP,
            [row.evidence()], notes=notes, review=True, minutes=ctx.minutes_to_open(market)))
    return items
