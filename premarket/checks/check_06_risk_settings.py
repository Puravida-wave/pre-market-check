"""Check 6: risk settings. Every entered change must be approved by someone else and not rejected."""
from __future__ import annotations

from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts

CHECK_ID = "6"
NAME = "Risk settings"
SOP_STEP = "6"
STREAM = "risk-changes"
FILES = ["risk_settings_check.csv"]


def same_person(a, b):
    """User names compared without case or stray spaces: 'DChen ' is 'dchen'."""
    return (a or "").strip().lower() == (b or "").strip().lower() and bool((a or "").strip())


def run(ctx):
    items = []
    for row in ctx.table("risk_settings_check.csv"):
        change_id = row.get("changeId")
        requester = row.get("requestingUser")
        approver = row.get("approvingUser")
        rejected = row.flag("rejected")
        missing = []
        breaches = []
        problems = []
        if rejected is None:
            missing.append("the rejected flag is empty")
            problems.append("the rejected flag is empty")
        elif rejected:
            breaches.append("a rejected change is present in the entered settings")
            problems.append("a rejected change is present in the entered settings")
        if approver is None:
            breaches.append("no approving user")
            problems.append("no approving user")
        elif same_person(approver, requester):
            breaches.append("self-approval: %s requested and approved" % approver)
            problems.append("self-approval: %s requested and approved" % approver)
        observed = "%s = %s for %s (%s), requested by %s, approved by %s, rejected %s" % (
            row.get("field"), row.get("value"), row.get("objectName"), row.get("objectId"),
            requester or "(empty)", approver or "(empty)", row.get("rejected") or "(empty)")
        items.append(make_item(
            CHECK_ID, key_of(change_id, row), Facts(missing=tuple(missing), breaches=tuple(breaches)), scope("change", change_id or "(empty)", row.get("regionCode")),
            observed, "approved by a different user and not rejected", "SOP step %s" % SOP_STEP,
            [row.evidence()], notes="; ".join(problems)))
    return items
