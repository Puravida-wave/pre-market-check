"""GET /overview: what the Board draws for a day, worked out by the server (desk/views/overview*.py). A part that cannot be read is null,
with its sentence in `problems`."""
from __future__ import annotations

from typing import Literal

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.board import Blocker
from desk.schemas.common import STRICT, Number, Problem
from desk.schemas.endpoints import DAY, Endpoint
from desk.schemas.pipeline import StepStatus, StepWho
from desk.schemas.run import PipelineFile

MarketStatus = Literal["closed", "not_due_yet", "not_ready", "ready_with_exceptions"]     # a market's status on the board


@with_config(STRICT)
class StateCount(TypedDict):
    """How many items are in one of the engine's states."""

    state: str
    count: int


@with_config(STRICT)
class RegionMarket(TypedDict):
    """A market of a region: its session as the run read it, and its status on the board."""

    mic: str
    name: str
    open_utc: str | None
    close_utc: str | None
    status: MarketStatus


@with_config(STRICT)
class OverviewRegion(TypedDict):
    """A region of trading_hours.csv: its markets, its items by every state (0 included), and the server's sentence for it."""

    region: str
    markets: list[RegionMarket]
    counts: list[StateCount]
    sentence: str


@with_config(STRICT)
class ClockHour(TypedDict):
    """A whole hour of the day in UTC, with its label ("08:00") and its place on the line of the day: its minutes from the first open."""

    at: str
    label: str
    minute: float


@with_config(STRICT)
class ClockSession(TypedDict):
    """A market's session on the day: when it opens and when it closes, in UTC, and where each is on the line of the day (its minutes from
    the first open)."""

    mic: str
    open_utc: str
    close_utc: str
    open_minute: float
    close_minute: float


@with_config(STRICT)
class ClockCapture(TypedDict):
    """A capture the checks read, with the time from which its market is due, and where each is on the line of the day (its minutes from
    the first open): null for a time that is not one, or on a day with no session to measure from."""

    mic: str
    at: str
    due_from: str | None
    at_minute: float | None
    due_minute: float | None


@with_config(STRICT)
class ClockLane(TypedDict):
    """A region's lane of the clock: the sessions of its markets and the captures the checks read."""

    region: str
    sessions: list[ClockSession]
    captures: list[ClockCapture]


@with_config(STRICT)
class ClockReport(TypedDict):
    """The market clocks report of one market: its session in the day's file against the market's own clock on that date."""

    mic: str
    state: Literal["matches", "differs", "not_checked"]
    sentence: str


@with_config(STRICT)
class UnzonedTime(TypedDict):
    """A time in the day's files written with no time zone: listed, never placed on the clock as if it were UTC."""

    file: str
    line: int
    column: str
    value: str


OverviewClock = with_config(STRICT)(TypedDict("OverviewClock", {
    "from": str | None,
    "to": str | None,
    "now": str | None,
    "as_of": str | None,
    "now_minute": float | None,
    "as_of_minute": float | None,
    "hours": list[ClockHour],
    "lanes": list[ClockLane],
    "markets": list[ClockReport] | None,
    "unzoned": list[UnzonedTime] | None,
    "unzoned_total": int | None,
}))
OverviewClock.__doc__ = """The day in UTC from the first open to the last close, with the market clocks report. A report that could not
be made leaves `markets`, `unzoned` and `unzoned_total` null, with its sentence in `problems`. `now_minute` and `as_of_minute` are where now
and the time the data is as of fall on the line of the day, in minutes from the first open: null with no session to measure from."""


@with_config(STRICT)
class MatrixItem(TypedDict):
    """One item of a cell, as the result's dialog shows it: the draft that carries it (runs/<day>/drafts/<owner>.md of the owner of a
    finding that names it), null when no draft does, and its blocker on the first market of the board that lists it, null when none
    does."""

    item_id: str
    draft: str | None
    blocker: Blocker | None


@with_config(STRICT)
class MatrixCell(TypedDict):
    """One check in one region: the states its items have there, and the `observed` text of the first; `line` null when it has no row. Its
    items, in `item_ids`' order, each with what carries it, and the markets (by mic, in the board's order) that one of them stops."""

    region: str
    counts: list[StateCount]
    line: str | None
    item_ids: list[str]
    items: list[MatrixItem]
    stops: list[str]


@with_config(STRICT)
class MatrixRow(TypedDict):
    """One check of the procedure, with its cell for each region. `name` is null when the check has none."""

    check: str
    name: str | None
    cells: list[MatrixCell]


@with_config(STRICT)
class OverviewMatrix(TypedDict):
    """Every check of the procedure by region, with the server's one line over it."""

    totals: str
    regions: list[str]
    rows: list[MatrixRow]


@with_config(STRICT)
class BorrowShare(TypedDict):
    """One bank of the borrow check. A blank cell, and a share or a limit the check did not reach, is null: never 0."""

    bank: str
    state: str
    requested: str | None
    approved: str | None
    share: Number | None
    limit: Number | None
    text: str


@with_config(STRICT)
class OverviewRunStep(TypedDict):
    """A step of the run as the Board draws it: its number and name, who does it, and where it stands."""

    n: int
    name: str
    who: StepWho
    status: StepStatus


@with_config(STRICT)
class OverviewRun(TypedDict):
    """The pipeline's steps and its sentence, with how many of them are each of what a step can be, every step counted once: done, at
    work (`working`), waiting for a person, failed, out of date, and not reached yet (`to_come`)."""

    where: str
    steps: list[OverviewRunStep]
    done: int
    working: int
    waiting: int
    failed: int
    out_of_date: int
    to_come: int


@with_config(STRICT)
class WaitingThing(TypedDict):
    """One thing that waits for a person, as GET /morning and GET /board say it."""

    kind: Literal["draft", "explanation", "market"]
    id: str
    name: str
    sentence: str


@with_config(STRICT)
class OverviewSource(PipelineFile):
    """A file of GET /pipeline. `arrived_at` is null when nothing records when the file arrived: never "on time"."""

    arrived_at: str | None


@with_config(STRICT)
class DayDecision(TypedDict):
    """A decision of the day, newest first: on a draft, an explanation or a market (`what`), as the record on file has it."""

    what: str | None
    decision: str | None
    by: str | None
    role: str | None
    at: str | None


@with_config(STRICT)
class Overview(TypedDict):
    """What the Board draws for a day, worked out by the server. A part that cannot be read is null with its sentence in `problems`."""

    day: str
    sentence: str | None
    at: str | None
    as_of: str | None
    next_opens: str | None
    regions: list[OverviewRegion] | None
    clock: OverviewClock | None
    matrix: OverviewMatrix | None
    borrow: list[BorrowShare] | None
    run: OverviewRun | None
    waiting: list[WaitingThing] | None
    sources: list[OverviewSource] | None
    decisions: list[DayDecision] | None
    problems: list[Problem]

ENDPOINTS = (Endpoint("GET", "/api/overview", Overview, query=(DAY,)),)
