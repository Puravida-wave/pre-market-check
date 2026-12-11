"""Check 5: Admiral alerts (SOP steps 5 and 15).

Acknowledged is not resolved, so an acknowledged red alert is passed to the
agent for review instead of being cleared.

An alert about an engine (its name is an engine in iota_engines.csv) or about a market's feed (XLON_MD_Primary: the market is
the start of the name) waits for the market, as check 10 does: not yet due while every market it serves is waiting for its
connections to become due, and a discrepancy once one is. Its route and what blocks trading stay with check 10 and check 11, which
judge the same engine and feed. Any other alert has no market and is judged as it always was.
"""
from __future__ import annotations

from premarket.checks.market_due import exchanges_of, incident_note, market_waited_for, not_yet_due_note
from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts
from premarket.core.timeutil import hhmm

CHECK_ID = "5"
NAME = "Admiral alerts"
SOP_STEP = "5, 15"
STREAM = "systems-connectivity"
FILES = ["alerts_check.csv"]

# Levels that are not red but are known. Any other label is unreadable, never "fine".
KNOWN_NOT_RED = ["Warning", "Info"]

ENGINE_ROUTE = "market_access"  # the route check 10 gives the same engine: a red alert about a live engine goes to its owner
FEED_ROUTE = "feed_connectivity"  # the route check 11 gives the same feed: a red alert about a market's feed goes to its owner


def live_engine(ctx, name):
    """True when the alert is about an engine that iota_engines.csv says is live."""
    if name and ctx.has_file("iota_engines.csv"):
        return any(engine.get("engine_id") == name and engine.flag("is_live") is True for engine in ctx.table("iota_engines.csv"))
    return False


def markets_of(ctx, name):
    """The exchanges an alert is about: the engine it names, or the market a feed's name starts with. [] when it is about neither."""
    if name and ctx.has_file("iota_engines.csv"):
        for engine in ctx.table("iota_engines.csv"):
            if engine.get("engine_id") == name:
                return exchanges_of(engine)
    mic = (name or "").split("_")[0]
    return [mic] if "_" in (name or "") and ctx.market(mic) is not None else []


def is_feed(ctx, name):
    """True when the alert is about a market's feed: its name starts with the MIC of a market that has a session."""
    return "_" in (name or "") and ctx.market(name.split("_")[0]) is not None


def run(ctx):
    red_levels = [level.lower() for level in ctx.threshold("alerts", "red_levels")]
    known_levels = red_levels + [level.lower() for level in KNOWN_NOT_RED]
    source = ctx.source("alerts", "red_levels")
    items = []
    for row in ctx.table("alerts_check.csv"):
        name = row.get("alertObjectName")
        level = row.get("level")
        acknowledged = row.flag("acknowledged")
        is_red = (level or "").lower() in red_levels
        observed = "%s alert (%s), %s, raised %s" % (
            level or "(no level)", row.get("category"),
            {True: "acknowledged", False: "not acknowledged", None: "acknowledged flag empty"}[acknowledged],
            row.get("timestamp"))
        review = False
        notes = ""
        evidence = [row.evidence()]
        facts = Facts()
        incident = False
        route = None
        if (level or "").lower() not in known_levels:
            facts = Facts(missing=("the alert level %r is empty or not a known label" % (level or ""),))
            notes = "The level %r is empty or not a known label (%s), so the alert cannot be judged." % (
                level, ", ".join(ctx.threshold("alerts", "red_levels") + KNOWN_NOT_RED))
        elif acknowledged is None:
            facts = Facts(missing=("the acknowledged flag is empty",))
            notes = "The acknowledged flag is empty."
        elif is_red and not acknowledged:
            route = FEED_ROUTE if is_feed(ctx, name) else None
            breaches = ("a %s alert nobody has acknowledged" % level,)
            waits_for = market_waited_for(ctx, markets_of(ctx, name))
            if waits_for is None:
                facts = Facts(breaches=breaches)
            else:
                facts = Facts(due=False, breaches=breaches,
                              read={"waits_for": waits_for.mic, "due_from": hhmm(waits_for.due_from)})
                notes = not_yet_due_note(waits_for)
                evidence += waits_for.evidence()
            if live_engine(ctx, name):
                # A live engine's red alert is an open incident: its owner is told now, whatever the market's state. For
                # blocking, the market it serves decides (not yet due until that market's connections are due).
                incident, route = True, ENGINE_ROUTE
                notes = ("%s %s" % (incident_note(name), notes)).strip()
        elif is_red:
            review = True
            notes = "Acknowledged is not resolved: check whether the underlying problem is fixed."
        elif not acknowledged:
            review = True
            notes = "Not a red level, but nobody has acknowledged it."
        items.append(make_item(
            CHECK_ID, key_of(name, row), facts, scope("alert", name or "(empty)"), observed,
            "no red alert left unacknowledged (red levels: %s)" % ", ".join(ctx.threshold("alerts", "red_levels")),
            source, evidence, notes=notes, review=review, route=route, incident=incident))
    return items
