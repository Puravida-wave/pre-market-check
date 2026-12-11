"""GET /board and the answer of POST /board/decision: the workshop's board, with what the desk adds to it."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from premarket.core.textutil import and_list
from premarket.core.timeutil import parse_utc
from premarket.judge.judge import digest
from premarket.practice.board import is_decidable

from desk.views.pieces import state_words

Row = dict[str, Any]
READY = "ready_with_exceptions"       # the board's word for a market nothing blocks (premarket/review/board.py)
CLOSED = "closed"                     # and for a market that is shut today, or already closed for the day
EVERY_MARKET = "Every market can trade at its open: %s"
FIRST_OPEN = "the first open is %s at %s UTC"
NO_MARKET = "The board has no market."
CLOCK = "%H:%M"


def market_digest(market: dict[str, Any]) -> str:
    """The engine's digest (premarket/judge/judge.py) of a market's status and blockers, as the board holds them: what a person read, and
    what a
    decision is checked against."""
    return digest({"status": market["status"], "blockers": market["blockers"]})


def open_of(written: object) -> datetime | None:
    """A market's open as the run wrote it, or None when the run has none, or one that is not a time, or one out of the range a time
    in UTC can hold (year 1 at +05:00 overflows), as views/timeline.py moment_of reads one."""
    try:
        return parse_utc(written)
    except (TypeError, ValueError, AttributeError, OverflowError):
        return None


def in_open_order(markets: Sequence[Row], opens: Mapping[str, object]) -> list[tuple[Row, datetime | None]]:
    """The markets of the board with their open, in the order of their open: in the board's order where two open at the same time, a
    market with no open after those with one, and the closed ones last, as they have no open left today."""
    placed = [(market, open_of(opens.get(market["mic"]))) for market in markets]
    timed = sorted((pair for pair in placed if pair[1] is not None), key=lambda pair: pair[1])
    ordered = timed + [pair for pair in placed if pair[1] is None]
    return [pair for pair in ordered if pair[0]["status"] != CLOSED] + [pair for pair in ordered if pair[0]["status"] == CLOSED]


def said(names: Sequence[str], status: str) -> str:
    """Markets that share a status, by their names, with the engine's words for it: "London and New York are not ready"."""
    return "{} {} {}".format(and_list(names), "is" if len(names) == 1 else "are", state_words(status))


def first_open(ordered: Sequence[tuple[Row, datetime | None]]) -> str | None:
    """The words of the first open of the markets that are not closed, every market that opens then named, or None when none of them has
    an open."""
    timed = [(market["name"], at) for market, at in ordered if market["status"] != CLOSED and at is not None]
    if not timed:
        return None
    first = timed[0][1]
    return FIRST_OPEN % (and_list(name for name, at in timed if at == first), first.strftime(CLOCK))


def market_answer(markets: Sequence[Row], opens: Mapping[str, object]) -> str:
    """The answer to "Can I trade each market at its open?", in one sentence, its parts apart by semicolons and one full stop at its end:
    each market by its name with its status in the engine's words, grouped by status and in the order of their open (`in_open_order`),
    said as every market can trade when every one is ready; then the first open of the markets that are not closed, at its time in the
    run. `opens` is {mic: `open_utc`} of the run's evidence sheet, the same open GET /overview gives each market."""
    if not markets:
        return NO_MARKET
    ordered = in_open_order(markets, opens)
    groups: dict[str, list[str]] = {}
    for market, _ in ordered:
        groups.setdefault(market["status"], []).append(market["name"])
    if list(groups) == [READY]:
        parts = [EVERY_MARKET % said(groups[READY], READY)]
    else:
        parts = [said(names, status) for status, names in groups.items()]
    first = first_open(ordered)
    return "; ".join(parts if first is None else [*parts, first]) + "."


def board_answer(found: dict[str, Any]) -> dict[str, Any]:
    """The board with, on each market, whether a hold or trade can be recorded for it now (`decidable`) and its `digest`, on each borrow
    row the engine's own id of the item it is about, and the server's `answer` to whether each market can trade at its open
    (`market_answer`). When the record of holds and trades cannot be read, `decisions` is null and `problems` says why: a board is never
    shown with no holds when it has some. When the number check's result cannot be read, `problems` says that too, under `number_check`:
    the agents' notes are held back without it."""
    board = found["board"]
    markets = [dict(market, decidable=is_decidable(market), digest=market_digest(market)) for market in board["markets"]]
    borrow = [dict(row, item_id=item_id) for row, item_id in zip(board["borrow"], found["borrow_item_ids"], strict=False)]
    damage = found["damage"]
    return dict(board, answer=market_answer(board["markets"], found["opens"]), markets=markets, borrow=borrow,
                decisions=None if "decisions" in damage else board["decisions"],
                problems=[{"part": part, "sentence": sentence} for part, sentence in damage.items()])
