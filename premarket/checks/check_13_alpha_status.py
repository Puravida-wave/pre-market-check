"""Check 13: alpha status (staleness)."""
from __future__ import annotations

from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts

CHECK_ID = "13"
NAME = "Alpha status"
SOP_STEP = "13"
STREAM = "forecasts-alphas"
FILES = ["alpha_status_check.csv"]

ROUTE = "alpha_or_forecasting"
STATUS = "StalenessInfo.Status"


def run(ctx):
    ok = [s.lower() for s in ctx.threshold("alpha_status", "ok_statuses")]
    unreadable = [s.lower() for s in ctx.threshold("alpha_status", "unreadable_statuses")]
    full_strength = ctx.threshold("alpha_status", "full_strength")
    source = ctx.source("alpha_status", "ok_statuses")
    items = []
    for row in ctx.table("alpha_status_check.csv"):
        name = row.get("AlphaName")
        status = row.get(STATUS) or ""
        strength = row.number("AlphaStrength")
        missing, breaches = [], []
        notes = []
        if status.lower() in unreadable:
            missing.append("the status cannot be read")
            notes.append("Status %r cannot be read." % status)
        elif status.lower() not in ok:
            breaches.append("the status %s is not one of %s" % (status, ", ".join(ctx.threshold("alpha_status", "ok_statuses"))))
            notes.append("Status %s is not one of %s." % (status, ", ".join(ctx.threshold("alpha_status", "ok_statuses"))))
        if strength is None:
            missing.append("the strength is empty")
            notes.append("Strength is empty.")
        elif strength >= full_strength and breaches:
            notes.append("Alpha is at full strength (%s) but its status is not healthy." % row.get("AlphaStrength"))
        observed = "status %s, strength %s" % (status or "(empty)", row.get("AlphaStrength") or "(empty)")
        items.append(make_item(
            CHECK_ID, key_of(name, row), Facts(missing=tuple(missing), breaches=tuple(breaches)), scope("alpha", name or "(empty)"), observed,
            "status is one of %s and strength is present" % ", ".join(ctx.threshold("alpha_status", "ok_statuses")),
            source, [row.evidence()], notes=" ".join(notes), route=ROUTE))
    return items
