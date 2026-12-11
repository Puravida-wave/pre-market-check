"""Check 7: Tyburn health. How old is the latest Tyburn tick at the market's capture time?"""
from __future__ import annotations

from premarket.core.items import make_item, scope
from premarket.core.states import Facts
from premarket.core.timeutil import hhmm, parse_utc, ticks_to_utc

CHECK_ID = "7"
NAME = "Tyburn health"
SOP_STEP = "7"
STREAM = "systems-connectivity"
FILES = ["tyburn_check.csv"]

ROUTE = "feed_connectivity"


def run(ctx):
    limit = ctx.threshold("tyburn", "max_age_seconds")
    source = ctx.source("tyburn", "max_age_seconds")
    expected = "latest tick no older than %s seconds at capture" % limit
    table = ctx.table("tyburn_check.csv")
    items = []
    for market in ctx.valid_day_markets():
        row = table.find("venue", market.mic)
        evidence = market.evidence()
        notes = ""
        if row is not None:
            evidence = [row.evidence()] + evidence
            captured_text = row.get("captured_at_utc")
            ticks = row.integer("ticks")
            if captured_text is None or ticks is None:
                observed = "the Tyburn row has an empty %s" % (
                    "captured_at_utc" if captured_text is None else "ticks")
                facts = Facts(missing=(observed,))
            else:
                captured = parse_utc(captured_text)
                age = (captured - ticks_to_utc(ticks)).total_seconds()
                observed = "tick age %g s at capture %s (limit %s s)" % (age, hhmm(captured), limit)
                facts = Facts(breaches=(observed,) if age > limit else (), read={"age_seconds": age, "limit_seconds": limit})
                if age < 0:
                    notes = "The tick time is after the capture time."
        elif market.connectivity_due is None:
            observed = "no Tyburn row and no capture time for %s" % market.mic
            facts = Facts(missing=(observed,))
        elif market.connectivity_due:
            observed = "no Tyburn row at capture %s; connectivity was due from %s" % (
                hhmm(market.captured_at), hhmm(market.due_from))
            facts = Facts(breaches=(observed,))
        else:
            facts = Facts(due=False, read={"due_from": hhmm(market.due_from)})
            observed = "no Tyburn row yet at capture %s; connectivity becomes due at %s (%s)" % (
                hhmm(market.captured_at), hhmm(market.due_from), market.timing_text())
        items.append(make_item(
            CHECK_ID, market.mic, facts, scope("exchange", market.mic, market.region), observed, expected,
            source, evidence, notes=notes, route=ROUTE, minutes=market.minutes_to_open))
    return items
