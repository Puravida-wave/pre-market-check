"""Shared by checks 14 and 16. Neither has input files: they only say when evidence is due.

Not a check itself (it has no CHECK_ID), so it is not in the registry.
"""
from __future__ import annotations

from premarket.core.items import make_item, scope
from premarket.core.states import Facts


def guidance_items(ctx, check_id, sop_step, what, route=None):
    items = []
    for market in ctx.valid_day_markets():
        if market.phase == "pre_open":
            facts = Facts(due=False, read={"phase": market.phase})
            notes = "Check after the open of %s." % market.mic
        elif market.phase == "unknown":
            facts = Facts(missing=("no capture time for %s" % market.mic,))
            notes = "No capture time for %s, so it is not known whether the market is open." % market.mic
        else:
            facts = Facts(missing=("post-open evidence is not part of the sample pack",))
            notes = "Post-open evidence is not part of the sample pack."
        items.append(make_item(
            check_id, market.mic, facts, scope("exchange", market.mic, market.region),
            "%s: %s" % (market.mic, market.timing_text()),
            "%s after the open" % what, "SOP step %s" % sop_step, market.evidence(),
            notes=notes, route=route, minutes=market.minutes_to_open))
    return items
