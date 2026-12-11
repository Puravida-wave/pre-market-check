"""Which market makes something due: shared by check 5 (alerts) and check 10 (engines).

A problem with an engine or a feed is blocking once one of its markets is due for connections, and not yet due while every
market it serves still waits (a market on holiday, or one with no session row, neither makes it due nor holds it back).
"""
from __future__ import annotations

from premarket.core.timeutil import hhmm


def exchanges_of(engine):
    return [mic.strip() for mic in (engine.get("exchange_ids") or "").split(";") if mic.strip()]


def market_waited_for(ctx, mics):
    """The market whose connections become due first, when none of these exchanges is due yet. Otherwise None.

    An exchange with no session row cannot be judged, and one that is shut for a holiday has no connections to be due, so
    neither makes the thing due nor holds it back."""
    markets = [market for market in map(ctx.market, mics) if market is not None and market.is_valid_day]
    if not markets or any(market.connectivity_due is not False for market in markets):
        return None
    return min(markets, key=lambda market: market.due_from)


def incident_note(engine_id):
    """What the item says when a live engine's problem is an open incident: its owner is told now, whatever the market's state."""
    return "Open incident on %s: its owner is told now." % engine_id


def not_yet_due_note(market):
    return "Not due yet: %s opens at %s and its connections are due from %s. Check again before it opens." % (
        market.mic, hhmm(market.open_utc), hhmm(market.due_from))
