"""Check 9: alpha strength, current against previous. SOP step 9: never blocks trading."""
from __future__ import annotations

from premarket.core.items import make_item, scope
from premarket.core.states import Facts

CHECK_ID = "9"
NAME = "Alpha strength"
SOP_STEP = "9"
STREAM = "forecasts-alphas"
FILES = ["alpha_strength_current.csv", "alpha_strength_previous.csv"]

ROUTE = "alpha_or_forecasting"


def key_of(row):
    return (row.get("alpha"), row.get("region"), row.get("session"))


def run(ctx):
    limit = ctx.threshold("alpha_strength", "max_abs_change")
    source = ctx.source("alpha_strength", "max_abs_change")
    expected = "strength moves by at most %s since the previous run" % limit
    current = {key_of(row): row for row in ctx.table("alpha_strength_current.csv")}
    previous = {key_of(row): row for row in ctx.table("alpha_strength_previous.csv")}
    keys = list(current) + [key for key in previous if key not in current]
    items = []
    for key in keys:
        alpha, region, session = key
        label = "%s:%s" % (alpha or "(empty)", region or "(empty)")
        now_row = current.get(key)
        before_row = previous.get(key)
        evidence = [row.evidence() for row in (now_row, before_row) if row is not None]
        now = now_row.number("strength") if now_row is not None else None
        before = before_row.number("strength") if before_row is not None else None
        notes = "Non-blocking for trading (SOP step 9)."
        facts = Facts()
        if now_row is None:
            observed = "%s %s %s is in the previous file but missing from the current one" % (alpha, region, session)
            facts = Facts(missing=(observed,))
        elif now is None:
            observed = "current strength is empty (previous %s)" % (
                before_row.get("strength") if before_row is not None else "not present")
            facts = Facts(missing=("the current strength is empty",))
        elif before is None:
            observed = "current %s, no previous strength to compare" % now_row.get("strength")
            notes += (" New: not in the previous file." if before_row is None
                      else " The previous strength is empty, so there is nothing to compare.")
        else:
            change = round(abs(now - before), 9)
            observed = "current %s, previous %s, change %g" % (now_row.get("strength"), before_row.get("strength"), change)
            if change > limit:
                facts = Facts(breaches=("strength moved by %g, more than %s" % (change, limit),),
                              read={"change": change, "limit": limit})
                notes += " Check context/releases.md for an instructed change."
            else:
                facts = Facts(read={"change": change, "limit": limit})
        items.append(make_item(
            CHECK_ID, label, facts, scope("alpha", alpha or "(empty)", region), observed, expected,
            source, evidence, notes=notes, blocking=False, route=ROUTE))
    return items
