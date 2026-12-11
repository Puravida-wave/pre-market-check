"""Check 4: order books. Only required when run_context.json says so."""
from __future__ import annotations

from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts

CHECK_ID = "4"
NAME = "Order books"
SOP_STEP = "4"
STREAM = "systems-connectivity"
FILES = ["orderbook_check.csv"]


def run(ctx):
    required_for = ctx.run_context.get("orderbook_check_required_for", [])
    reason = ctx.run_context.get("orderbook_check_reason", "")
    items = []
    for row in ctx.table("orderbook_check.csv"):
        umbrella = row.get("umbrella")
        counter = row.get("counter")
        flagged = row.number("flagged_products")
        row.number("assessed_products")  # a malformed (not just empty) value stops the check
        observed = "%s flagged of %s assessed" % (row.get("flagged_products") or "(empty)",
                                                   row.get("assessed_products") or "(empty)")
        facts = Facts()
        if umbrella is None or counter is None:
            facts, notes = Facts(missing=("the umbrella or the counter name is empty",)), "The umbrella or the counter name is empty."
        elif umbrella not in required_for:
            facts = Facts(applies=False)
            notes = "Not required for %s today. %s" % (umbrella, reason)
        elif flagged is None:
            facts, notes = Facts(missing=("the flagged count is empty",)), "The flagged count is empty. %s" % reason
        elif flagged > 0:
            facts, notes = Facts(breaches=("%s of the products assessed are flagged" % row.get("flagged_products"),)), reason
        else:
            notes = reason
        items.append(make_item(
            CHECK_ID, key_of("%s:%s" % (umbrella, counter) if umbrella and counter else None, row), facts,
            scope("umbrella", umbrella or "(empty)"), observed,
            "no flagged products where the check is required", "SOP step %s" % SOP_STEP,
            [row.evidence()], notes=notes.strip()))
    return items
