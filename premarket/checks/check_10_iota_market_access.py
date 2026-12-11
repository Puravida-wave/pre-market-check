"""Check 10: Iota engines and market access. A live engine needs all its services running.

A service that is down is a blocking discrepancy once one of the engine's markets is due for connections. While
every market the engine trades is still waiting for its connections to become due, it is not yet due.
"""
from __future__ import annotations

from premarket.checks.market_due import exchanges_of, incident_note, market_waited_for, not_yet_due_note
from premarket.core.items import key_of, make_item, scope
from premarket.core.timeutil import hhmm
from premarket.core.states import Facts

CHECK_ID = "10"
NAME = "Iota and market access"
SOP_STEP = "10"
STREAM = "systems-connectivity"
FILES = ["iota_engines.csv", "iota_services.csv"]

ROUTE = "market_access"


def run(ctx):
    services = ctx.table("iota_services.csv")
    expected = "every service of a live engine is running"
    source = "SOP step %s" % SOP_STEP
    items = []
    engines = ctx.table("iota_engines.csv")
    for engine in engines:
        engine_id = engine.get("engine_id")
        is_live = engine.flag("is_live")
        rows = services.find_all("engine_id", engine_id)
        down = [row for row in rows if row.flag("is_running") is not True]
        evidence = [engine.evidence()]
        notes = ""
        blocking = None
        incident = False
        facts = Facts()
        if is_live is None:
            observed = "is_live is empty"
            facts = Facts(missing=(observed,))
        elif not is_live:
            observed = "not live; %d of %d services running" % (len(rows) - len(down), len(rows))
            notes = "Engine is not live, so services being down is expected for a backup."
        elif not rows:
            observed = "live engine with no service rows"
            facts = Facts(missing=(observed,))
        elif down:
            names = ", ".join(row.get("service") for row in down)
            observed = "live, not running: %s; exchanges: %s" % (names, describe_exchanges(ctx, engine))
            evidence += [row.evidence() for row in down]
            incident = True  # a live engine with a service down is an open incident: its owner is told now
            notes = incident_note(engine_id)
            waits_for = market_waited_for(ctx, exchanges_of(engine))
            if waits_for is None:
                facts, blocking = Facts(breaches=("live engine with %s not running" % names,)), True
            else:
                facts = Facts(due=False, breaches=("live engine with %s not running" % names,),
                              read={"waits_for": waits_for.mic, "due_from": hhmm(waits_for.due_from)})
                evidence += waits_for.evidence()
                notes += " " + not_yet_due_note(waits_for)
        else:
            observed = "live, all %d services running" % len(rows)
        items.append(make_item(CHECK_ID, key_of(engine_id, engine), facts, scope("engine", engine_id or "(empty)"),
                               observed, expected, source, evidence, notes=notes, blocking=blocking, route=ROUTE,
                               incident=incident))
    items.extend(exchanges_without_a_live_engine(ctx, engines, source))
    return items


def exchanges_without_a_live_engine(ctx, engines, source):
    """An exchange that some engine lists but no live engine lists has no market access at all."""
    live = {mic for engine in engines if engine.flag("is_live") for mic in exchanges_of(engine)}
    listed = {}
    for engine in engines:
        for mic in exchanges_of(engine):
            listed.setdefault(mic, []).append(engine)
    items = []
    for mic, listing_engines in listed.items():
        if mic in live:
            continue
        names = ", ".join("%s (%s)" % (e.get("engine_id"), "live" if e.flag("is_live") else "not live")
                          for e in listing_engines)
        market = ctx.market(mic)
        items.append(make_item(
            CHECK_ID, mic, Facts(breaches=("no live engine lists %s" % mic,)), scope("exchange", mic, ctx.region_of(mic)),
            "%s is listed by %s but by no live engine; %s" % (
                mic, names, "unknown timing" if market is None else market.timing_text()),
            "every exchange is listed by at least one live engine", source,
            [e.evidence() for e in listing_engines],
            notes="No live engine can trade on this exchange.", route=ROUTE, minutes=ctx.minutes_to_open(mic)))
    return items


def describe_exchanges(ctx, engine):
    parts = []
    for mic in (engine.get("exchange_ids") or "").split(";"):
        mic = mic.strip()
        if not mic:
            continue
        market = ctx.market(mic)
        parts.append("%s unknown" % mic if market is None else "%s %s" % (mic, market.timing_text()))
    return "; ".join(parts) if parts else "none listed"
