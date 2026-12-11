"""Check 11: feed health. Heartbeat rate per venue, judged against that market's timing."""
from __future__ import annotations

from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts
from premarket.core.timeutil import hhmm

CHECK_ID = "11"
NAME = "Feed health"
SOP_STEP = "11"
STREAM = "systems-connectivity"
FILES = ["feed_health_check.csv"]

ROUTE = "feed_connectivity"


def run(ctx):
    degraded_below = ctx.threshold("connectivity", "degraded_below")
    source = ctx.source("connectivity", "degraded_below")
    expected = "heartbeat rate of at least %s once connectivity is due" % degraded_below
    items = []
    table = ctx.table("feed_health_check.csv")
    for row in table:
        mic = row.get("venue")
        market = ctx.market(mic)
        rate = row.number("heartbeat_rate")
        evidence = [row.evidence()]
        notes = ""
        if market is None:
            observed = "heartbeat %s but no session row for %s" % (row.get("heartbeat_rate"), mic)
            facts = Facts(missing=("no session row for %s" % mic,))
        else:
            evidence += market.evidence()
            observed = "heartbeat %s, %s" % (row.get("heartbeat_rate"), market.timing_text())
            if not market.is_valid_day:
                facts = Facts(applies=False)
                notes = "%s is not trading today." % mic
            elif rate is None or market.connectivity_due is None:
                facts = Facts(missing=("the heartbeat or the capture time is missing",))
                notes = "The heartbeat or the capture time is missing."
            elif rate <= 0:
                no_heartbeat = ("no heartbeat",)
                if market.connectivity_due:
                    facts = Facts(breaches=no_heartbeat)
                    notes = "No heartbeat although connectivity was due from %s." % hhmm(market.due_from)
                else:
                    facts = Facts(due=False, breaches=no_heartbeat, read={"due_from": hhmm(market.due_from)})
                    notes = "Connectivity becomes due at %s." % hhmm(market.due_from)
            elif rate < degraded_below:
                facts = Facts(breaches=("heartbeat %s is below %s" % (row.get("heartbeat_rate"), degraded_below),))
                notes = "Degraded: heartbeat is below %s." % degraded_below
            else:
                facts = Facts()
        items.append(make_item(
            CHECK_ID, key_of(mic, row), facts, scope("exchange", mic or "(empty)", ctx.region_of(mic)), observed,
            expected, source, evidence, notes=notes, route=ROUTE, minutes=ctx.minutes_to_open(mic)))
    items.extend(markets_without_a_feed_row(ctx, table, source, expected))
    return items


def markets_without_a_feed_row(ctx, table, source, expected):
    """A market that trades today but has no feed health row: nothing says its feed is up."""
    with_a_row = {row.get("venue") for row in table}
    items = []
    for market in ctx.valid_day_markets():
        if market.mic in with_a_row:
            continue
        if market.connectivity_due is None:
            facts = Facts(missing=("no capture time for %s" % market.mic,))
            notes = "No capture time for %s, so it is not known whether the feed is due." % market.mic
        elif market.connectivity_due:
            facts = Facts(missing=("no feed health row for %s" % market.mic,))
            notes = "Connectivity was due from %s and there is no feed row." % hhmm(market.due_from)
        else:
            facts = Facts(due=False, read={"due_from": hhmm(market.due_from)})
            notes = "Connectivity becomes due at %s." % hhmm(market.due_from)
        items.append(make_item(
            CHECK_ID, market.mic, facts, scope("exchange", market.mic, market.region),
            "no feed health row for %s, %s" % (market.mic, market.timing_text()), expected, source,
            market.evidence(), notes=notes, route=ROUTE, minutes=market.minutes_to_open))
    return items
