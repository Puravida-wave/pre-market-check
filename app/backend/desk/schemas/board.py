"""GET /board: the 07:55 board of a day (docs/dashboard/contract.md), as premarket/review/board.py makes it and desk/views/board.py
adds to it."""
from __future__ import annotations

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT, AgentStatus, Problem


@with_config(STRICT)
class Blocker(TypedDict):
    """A finding that blocks a market (`blocks`) or is an exception on it."""

    item: str
    text: str
    file: str
    line: int | None
    owner: str
    next_step: str
    agent_note: str | None
    note_checked: bool
    note_held: str | None
    looked_into: bool
    blocks: bool


@with_config(STRICT)
class Market(TypedDict):
    """A market on the board: where it stands, whether a hold or trade can be recorded for it now, the digest a decision covers, and
    what blocks it."""

    mic: str
    name: str
    status: str
    decidable: bool
    digest: str
    blockers: list[Blocker]


@with_config(STRICT)
class BorrowRow(TypedDict):
    """A bank of the borrow check as the board lists it: its state, the check's words for it and the engine's own id of the item."""

    bank: str
    state: str
    text: str
    item_id: str


@with_config(STRICT)
class HoldOrTrade(TypedDict):
    """A hold or trade on record. The record is read as it is, so a field it lacks is null."""

    market: str | None
    decision: str | None
    by: str | None
    at: str
    recorded_at: str


@with_config(STRICT)
class Board(TypedDict):
    """The board. `answer` is the server's one sentence that answers "Can I trade each market at its open?": each market by its name
    with its status in the engine's words, grouped by status in the order of their open, then the first open. `decisions` is null, and
    `problems` says why, when the record of holds and trades cannot be read."""

    at: str
    answer: str
    markets: list[Market]
    borrow: list[BorrowRow]
    decisions: list[HoldOrTrade] | None
    agent: AgentStatus
    problems: list[Problem]
