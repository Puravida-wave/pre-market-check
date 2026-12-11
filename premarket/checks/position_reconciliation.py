"""Position reconciliation, shared by check 2 and check 2b.

Not a check itself (it has no CHECK_ID), so it is not in the registry.
For each extractor row it joins epsilon (on dpfmId) and bookings (on ric),
works out the break and looks for a manual trade that explains it.
"""
from __future__ import annotations

from premarket.core.csvio import BadCell
from premarket.core.states import Facts, classify

FILES = ["position_extractor.csv", "position_epsilon.csv", "position_bookings.csv",
         "manual_trades_check.csv"]


class Reconciliation:
    def __init__(self, extractor_row, epsilon_row, bookings_row):
        self.extractor_row = extractor_row
        self.epsilon_row = epsilon_row
        self.bookings_row = bookings_row
        self.dpfm_id = extractor_row.get("dpfmId")
        self.ric = extractor_row.get("ric")
        self.exchange = extractor_row.get("ExchangeCode")
        self.missing = []  # why the state is missing_evidence
        self.break_shares = None  # bookings - epsilon
        self.extractor_gap = None  # extractor - epsilon
        self.usd_notional = None
        self.has_break = False
        self.manual_trades = []  # all manual trades for this dpfmId
        self.explaining_trade = None
        self.rejected_trade = None  # matches bookings - epsilon, but the extractor disagrees too
        self.facts = Facts()  # what the reconciliation found: the classifier turns it into the state

    @property
    def state(self):
        return classify(self.facts)[0]

    def evidence(self):
        refs = [self.extractor_row.evidence()]
        if self.epsilon_row is not None:
            refs.append(self.epsilon_row.evidence())
        if self.bookings_row is not None:
            refs.append(self.bookings_row.evidence())
        return refs


def signed_quantity(trade_row):
    """Buy is +q, Sell is -q. None when quantity or side is empty. BadCell when they are malformed."""
    quantity = trade_row.number("q")
    side = trade_row.get("side")
    if quantity is None or side is None:
        return None
    if side.lower() == "buy":
        return quantity
    if side.lower() == "sell":
        return -quantity
    raise BadCell("%s: side %r is not Buy or Sell" % (trade_row.where("side"), side))


def reconcile(ctx):
    """One Reconciliation per extractor row, in file order."""
    tolerance = ctx.threshold("positions", "break_tolerance_shares")
    extractor = ctx.table("position_extractor.csv")
    epsilon = ctx.table("position_epsilon.csv")
    bookings = ctx.table("position_bookings.csv")
    trades = ctx.table("manual_trades_check.csv")
    results = []
    for row in extractor:
        rec = Reconciliation(row, epsilon.find("dpfmId", row.get("dpfmId")),
                             bookings.find("ric", row.get("ric")))
        rec.manual_trades = trades.find_all("dpfmId", rec.dpfm_id)
        results.append(rec)
        if rec.dpfm_id is None:
            rec.missing.append("dpfmId is empty")
        elif rec.epsilon_row is None:
            rec.missing.append("no epsilon row for dpfmId %s" % rec.dpfm_id)
        if rec.ric is None:
            rec.missing.append("ric is empty")
        elif rec.bookings_row is None:
            rec.missing.append("no bookings row for %s" % rec.ric)
        if rec.missing:
            rec.facts = Facts(missing=tuple(rec.missing))
            continue
        epsilon_position = rec.epsilon_row.number("epsilonPosition")
        booked = rec.bookings_row.number("backOfficePosition")
        extracted = row.number("extractorPosition")
        if epsilon_position is None or booked is None or extracted is None:
            rec.missing.append("a position cell is empty")
            rec.facts = Facts(missing=tuple(rec.missing))
            continue
        rec.break_shares = booked - epsilon_position
        rec.extractor_gap = extracted - epsilon_position
        price = rec.bookings_row.number("USDprice")
        rec.usd_notional = abs(rec.break_shares) * price if price is not None else None
        rec.has_break = abs(rec.break_shares) > tolerance or abs(rec.extractor_gap) > tolerance
        if rec.has_break:
            trade = find_matching_trade(rec)
            if trade is not None and abs(rec.extractor_gap) <= tolerance:
                rec.explaining_trade = trade
            else:
                rec.rejected_trade = trade
            if rec.explaining_trade:
                rec.facts = Facts(explained_by="manual trade %s with a corporate-action reference accounts for the break"
                                  % rec.explaining_trade.get("sid"))
            else:
                rec.facts = Facts(breaches=("bookings - epsilon is %+g shares and extractor - epsilon is %+g shares, "
                                            "and no manual trade accounts for it" % (rec.break_shares, rec.extractor_gap),))
    return results


def find_matching_trade(rec):
    """A manual trade with a corporate-action reference whose signed quantity equals bookings - epsilon.

    It only explains the break when extractor - epsilon is within tolerance too: if the extractor
    disagrees with epsilon as well, the trade does not account for everything that is wrong."""
    for trade in rec.manual_trades:
        if trade.get("ca") and signed_quantity(trade) == rec.break_shares:
            return trade
    return None
