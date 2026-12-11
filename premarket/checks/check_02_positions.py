"""Check 2: positions. Extractor, epsilon and back-office bookings should agree."""
from __future__ import annotations

from premarket.checks.position_reconciliation import FILES as RECONCILIATION_FILES
from premarket.checks.position_reconciliation import reconcile
from premarket.core.items import key_of, make_item, scope
from premarket.core.states import KNOWN_EXPLANATION, MISSING_EVIDENCE

CHECK_ID = "2"
NAME = "Positions"
SOP_STEP = "2"
STREAM = "prices-positions"
FILES = RECONCILIATION_FILES


def run(ctx):
    expected = "bookings, epsilon and extractor positions match, or the difference has an identified explanation"
    source = ctx.source("positions", "break_tolerance_shares")
    items = []
    for rec in reconcile(ctx):
        evidence = rec.evidence()
        notes = ""
        if rec.state == MISSING_EVIDENCE:
            observed = "; ".join(rec.missing)
        else:
            observed = "bookings - epsilon = %+g shares, extractor - epsilon = %+g shares" % (
                rec.break_shares, rec.extractor_gap)
            if rec.has_break:
                observed += (", break notional USD %s" % format(round(rec.usd_notional), ",")
                             if rec.usd_notional is not None else ", break notional unknown (USDprice is empty)")
            if rec.state == KNOWN_EXPLANATION:
                trade = rec.explaining_trade
                evidence.append(trade.evidence())
                observed += ", manual trade %s %s %g (CA %s)" % (
                    trade.get("sid"), trade.get("side"), trade.number("q"), trade.get("ca"))
                notes = ("A corporate-action reference alone is not sufficient evidence: validate the action, "
                         "the quantity and the booking status.")
            elif rec.has_break:
                for trade in rec.manual_trades:
                    evidence.append(trade.evidence())
                notes = describe_unmatched_trades(rec)
        items.append(make_item(
            CHECK_ID, key_of(rec.ric, rec.extractor_row), rec.facts,
            scope("security", rec.ric or "(empty)", ctx.region_of(rec.exchange)),
            observed, expected, source, evidence, notes=notes,
            minutes=ctx.minutes_to_open(rec.exchange)))
    return items


def describe_unmatched_trades(rec):
    if not rec.manual_trades:
        return "No manual trade for dpfmId %s." % rec.dpfm_id
    parts = []
    for trade in rec.manual_trades:
        ca = trade.get("ca")
        label = "%s %s %s (%s)" % (trade.get("sid"), trade.get("side"), trade.get("q"),
                                   "CA " + ca if ca else "no CA reference")
        if trade is rec.rejected_trade:
            parts.append("%s equals bookings - epsilon, but extractor - epsilon is %+g shares, "
                         "so it does not explain the whole break" % (label, rec.extractor_gap))
        else:
            parts.append("%s does not match the break" % label)
    return "Manual trades: " + "; ".join(parts) + "."
