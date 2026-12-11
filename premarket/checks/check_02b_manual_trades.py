"""Check 2b: suggested manual trades, judged against the position breaks from check 2."""
from __future__ import annotations

from premarket.checks.position_reconciliation import FILES as RECONCILIATION_FILES
from premarket.checks.position_reconciliation import reconcile, signed_quantity
from premarket.core.items import key_of, make_item, scope
from premarket.core.states import DISCREPANCY, Facts

CHECK_ID = "2b"
NAME = "Suggested manual trades"
SOP_STEP = "2"
STREAM = "prices-positions"
FILES = RECONCILIATION_FILES
EMPTY_OK = True  # a day with no manual trades is a normal day

EXPECTED = ("a manual trade with a corporate-action reference matches a position break; "
            "one without a reference does not sit on an unexplained break")


def run(ctx):
    by_dpfm_id = {rec.dpfm_id: rec for rec in reconcile(ctx) if rec.dpfm_id is not None}
    items = []
    for trade in ctx.table("manual_trades_check.csv"):
        rec = by_dpfm_id.get(trade.get("dpfmId"))
        quantity = signed_quantity(trade)
        ca = trade.get("ca")
        sid = key_of(trade.get("sid"), trade)
        evidence = [trade.evidence()]
        item_scope = scope("trade", trade.get("sid") or "(empty)",
                           ctx.region_of(rec.exchange) if rec else None)
        minutes = ctx.minutes_to_open(rec.exchange) if rec else None
        if quantity is None:
            items.append(make_item(
                CHECK_ID, sid, Facts(missing=("the quantity or the side is empty",)), item_scope,
                "%s: quantity or side is empty" % trade.get("ric"), EXPECTED, "SOP step %s" % SOP_STEP,
                evidence, minutes=minutes))
            continue
        observed = "%s %s %g (signed %+g), %s" % (
            trade.get("ric"), trade.get("side"), trade.number("q"), quantity,
            "CA reference %s" % ca if ca else "no CA reference")
        facts = Facts()
        if rec is None:
            notes = "No position row for dpfmId %s, so there is no break to compare with." % trade.get("dpfmId")
        else:
            evidence.extend(rec.evidence())
            if ca and rec.explaining_trade is trade:
                facts = Facts(explained_by="it carries corporate-action reference %s and matches the break of %+g shares"
                              % (ca, rec.break_shares))
                notes = ("Matches the break of %+g shares in check 2:%s. A corporate-action reference alone is not "
                         "sufficient evidence: validate the action, quantity and booking status." % (
                             rec.break_shares, rec.ric))
            elif not ca and rec.state == DISCREPANCY:
                facts = Facts(breaches=("no corporate-action reference, and %s has an unexplained break of %+g shares"
                                        % (rec.ric, rec.break_shares),))
                notes = "No CA reference, and %s has an unexplained break of %+g shares (check 2:%s)." % (
                    rec.ric, rec.break_shares, rec.ric)
            elif ca and rec.rejected_trade is trade:
                notes = ("CA reference %s matches bookings - epsilon, but extractor - epsilon is %+g shares, "
                         "so check 2:%s stays %s." % (ca, rec.extractor_gap, rec.ric, rec.state))
            elif ca:
                notes = "CA reference %s present; it does not match a break (check 2:%s is %s)." % (
                    ca, rec.ric, rec.state)
            else:
                notes = "No CA reference; check 2:%s is %s." % (rec.ric, rec.state)
        items.append(make_item(
            CHECK_ID, sid, facts, item_scope, observed, EXPECTED, "SOP step %s" % SOP_STEP, evidence,
            notes=notes, minutes=minutes))
    return items
