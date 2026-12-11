"""SAMPLE check, not registered: an alpha's strength must sit between 0 and full strength.

Copy it as the pattern for a new check (the steps and the rules are in docs/code-standards.md, section 2).
Every check works the same way:
  * the file is read as text, and the check asks a cell for the type its rule needs (row.number, row.flag);
  * an empty cell is None: missing evidence, never zero;
  * the check reports what it found as Facts (what is missing, what is wrong, what explains it) and never picks a state:
    the one ordered classifier in premarket/core/states.py gives every row read one of the seven states, with no model call;
  * the limit comes from config/thresholds.json, and the item says where it comes from;
  * `observed` copies the cells as the file writes them, and the item cites its row.
A cell that is not a number raises BadCell. The engine then marks this check technical_failure and runs the others.
That is on purpose: a guess would hide a broken file.

tests/unit/checks/test_examples.py runs this file on the real days, so it is known to work before you copy it.
"""
from __future__ import annotations

from premarket.core.context import Context
from premarket.core.items import Item, key_of, make_item, scope
from premarket.core.states import Facts

CHECK_ID = "17"                      # a new id, not used by any other check
NAME = "Alpha strength range (sample)"
SOP_STEP = "13"                      # the procedure step it supports
STREAM = "forecasts-alphas"          # which helper looks into what it flags
FILES = ["alpha_status_check.csv"]   # a missing file gives missing_evidence for you

ROUTE = "alpha_or_forecasting"       # a key of "routes" in config/routing.json: the table picks the owner
ALPHA = "AlphaName"                  # each column is named once
STRENGTH = "AlphaStrength"


def run(ctx: Context) -> list[Item]:
    """One item per row of alpha_status_check.csv: the classifier makes it completed, discrepancy or missing_evidence."""
    full = ctx.threshold("alpha_status", "full_strength")    # the limit lives in config, never in the code
    source = ctx.source("alpha_status", "full_strength")     # where the limit comes from, shown on the item
    items = []
    for row in ctx.table("alpha_status_check.csv"):
        name = row.get(ALPHA)
        written = row.get(STRENGTH)                            # the cell as the file writes it, or None
        strength = row.number(STRENGTH)                        # the same cell as a number, or None: never zero
        if strength is None:
            facts, notes = Facts(missing=("the strength cell is empty",)), "The strength cell is empty, so this alpha cannot be judged."
        elif strength < 0 or strength > full:
            facts, notes = Facts(breaches=("strength %s is outside 0 to %s" % (written, full),)), "Strength %s is outside 0 to %s." % (written, full)
        else:
            facts, notes = Facts(), ""
        items.append(make_item(
            CHECK_ID, key_of(name, row), facts, scope("alpha", name or "(empty)"),
            "strength %s" % (written or "(empty)"),
            "strength from 0 to %s" % full, source,
            [row.evidence(ALPHA, STRENGTH)], notes=notes, route=ROUTE))
    return items
