"""Check 3: borrow. Approved borrow against requested borrow, per prime broker.

The approval-ratio rule of chapter 3: a broker that approves less than the desk's minimum share
of what it was asked for is a discrepancy. The minimum is borrow.min_approval_ratio in config/thresholds.json,
which a person sets with `premarket set`. Until they do it is empty, and with no limit there is no verdict on a partial
approval: it is missing evidence, "No limit set, no verdict.", never completed. A request approved in full needs no limit,
because no limit can be above 1. The rule's route is borrow_under_approval, a key of "routes" in config/routing.json.
"""
from __future__ import annotations

from premarket.core.csvio import BadCell
from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts

CHECK_ID = "3"
NAME = "Borrow"
SOP_STEP = "3"
STREAM = "prices-positions"
FILES = ["borrow_check.csv"]

REQUESTED = "BorrowUtilisationStats.RequestedBorrowDollars"
APPROVED = "BorrowUtilisationStats.ApprovedBorrowDollars"
UNDER_APPROVAL_ROUTE = "borrow_under_approval"  # a key of "routes" in config/routing.json
NO_LIMIT = "No limit set, no verdict."


def run(ctx):
    applies = ctx.run_context.get("borrow_check_applies", True)
    limit = ctx.limit("borrow", "min_approval_ratio")  # None: the desk has not set it. BadCell: it is not a number
    if limit is not None and not 0 < limit <= 1:
        raise BadCell("The borrow limit in %s is %s. It must be above 0 and up to 1, like 0.85. A person sets it with "
                      "./pm set borrow.min_approval_ratio 0.85 --by NAME. Nothing was judged against it." % (
                          ctx.config_label, limit))
    expected = ("approved borrow of at least %s of requested" % limit if limit is not None
                else "approved borrow of at least the desk's limit of requested (no limit is set yet)")
    source = ctx.source("borrow", "min_approval_ratio")
    items = []
    for row in ctx.table("borrow_check.csv"):
        bank = row.get("PrimeBrokerBankName")
        requested = row.number(REQUESTED)
        approved = row.number(APPROVED)
        notes = ""
        route = None
        if requested is None:
            facts, observed = Facts(missing=("the requested amount is empty",)), "requested amount is empty"
        elif requested < 0 or (approved is not None and approved < 0):
            amount = REQUESTED if requested < 0 else APPROVED
            facts = Facts(missing=("a borrow amount is negative",))
            observed = "a negative amount: requested %s, approved %s" % (row.get(REQUESTED), row.get(APPROVED) or "empty")
            notes = "%s is negative, which is not a figure this check can judge. Check the extract." % amount.rsplit(".", 1)[-1]
        elif requested == 0:
            facts, observed = Facts(), "nothing requested (%s)" % row.get(REQUESTED)
        elif approved is None:
            facts = Facts(missing=("approved is empty: no response",))
            observed = "requested %s, approved is empty (no response)" % row.get(REQUESTED)
        elif approved == 0:
            facts = Facts(breaches=("requested but nothing approved",))
            observed = "requested %s, approved 0 (ratio 0.000)" % row.get(REQUESTED)
        else:
            ratio = approved / requested
            observed = "approved %s of requested %s (ratio %.3f)" % (row.get(APPROVED), row.get(REQUESTED), ratio)
            read = {"ratio": round(ratio, 3), "limit": limit}
            if ratio >= 1:
                facts = Facts(read=read)  # approved in full: no limit can fault it
            elif limit is None:
                facts, notes = Facts(missing=("no limit set",), read=read), NO_LIMIT
            elif round(ratio, 9) < limit:
                # The rule: approved is below the minimum share of requested.
                facts = Facts(breaches=("approved %.3f of requested, below the limit of %s" % (ratio, limit),), read=read)
                route = UNDER_APPROVAL_ROUTE
            else:
                facts = Facts(read=read)
        if not applies:
            facts, route = Facts(applies=False), None
            notes = "run_context.json says the borrow check does not apply today."
        items.append(make_item(CHECK_ID, key_of(bank, row), facts, scope("broker", bank or "(empty)"), observed,
                               expected, source, [row.evidence()], notes=notes, route=route))
    return items
