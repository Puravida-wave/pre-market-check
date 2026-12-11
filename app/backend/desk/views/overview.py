"""GET /overview: what the Board draws, worked out by the server from the run's evidence sheet, the board and the pipeline, so the page
draws and adds up nothing.

Every word of a status is the board's own (premarket/review/board.py), every state the engine's, and every time the run's. The time judged
and the
time the data is as of are both the run's clock (`clock_utc`, the time every market was judged at); a run that judged each market at its own
capture has neither. Nothing is made up: no source says when it arrived, so `arrived_at` is null. A part that cannot be read is null with
its sentence in `problems`, and the others are still drawn. Before the checks have run, the overview is refused as the board is."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from premarket.core.timeutil import parse_date, parse_utc

from desk.sources.unreadable import RefusedError, UnreadableError
from desk.views.board import board_answer
from desk.views.morning import morning_answer
from desk.views.overview_clock import clock_part
from desk.views.overview_desk import decisions_part, waiting_part
from desk.views.overview_items import Carriers, borrow_part, carriers_of, matrix_part, region_counts, region_of_market, regions_in_order
from desk.views.pieces import Problems
from desk.views.pipeline import pipeline_answer

if TYPE_CHECKING:
    from desk.sources import Source

Row = dict[str, Any]
NO_RUN = "no_run"
OF_THE_BOARD = ("regions", "next_opens", "waiting", "matrix")   # the parts drawn from the board (of the matrix: its blockers and stops)
OF_THE_SHEET = ("regions", "next_opens", "clock", "matrix", "borrow")   # the parts drawn from the evidence sheet
OF_THE_PIPELINE = ("run", "sources")
STEP_KEYS = ("n", "name", "who", "status")
# Each count of the run, in the answer's order, and the status of a step of the pipeline it counts (desk/schemas/pipeline.py StepStatus).
RUN_COUNTS = MappingProxyType({"done": "done", "working": "active", "waiting": "waiting", "failed": "failed", "out_of_date": "out_of_date",
                               "to_come": "idle"})
# One sentence (the contract's limit 2): the date, the time every check was read as of, and who does what. One full stop, at its end.
SENTENCE = ("On %s every check in the procedure was read for every region as of %s: code sets each outcome, the AI explains and a named "
            "person decides.")
OWN_CAPTURE = "each market's own capture"
NOT_READY = "%s is not ready: %s."
NOTHING_BLOCKS = "Nothing blocks a market of %s."
NO_DATE = "The evidence sheet of the run has no trading date, so the line under the title is not written."
CLOCK = "%H:%M"


def board_shown(source: Source, day: str, problems: Problems) -> Row | None:
    """The board as GET /board answers it, or None with its sentence under each part drawn from it. Before the checks have run the refusal
    goes up: there is nothing to draw."""
    try:
        return board_answer(source.run.board(day))
    except RefusedError as refusal:
        if refusal.code == NO_RUN:
            raise
        sentence = str(refusal)
    except UnreadableError as problem:
        sentence = str(problem)
    for part in OF_THE_BOARD:
        problems.add(part, sentence)
    return None


def sentence_of(sheet: Row) -> str:
    """The first line under the title: the trading date, and the time every check was read as of. UnreadableError when the sheet has no
    trading date."""
    try:
        day: date = parse_date(sheet["trading_date"])
    except (KeyError, TypeError, ValueError, AttributeError) as problem:
        raise UnreadableError(NO_DATE) from problem
    words = f"{day.strftime('%A')} {day.day:d} {day.strftime('%B')} {day.year:d}"
    return SENTENCE % (words, sheet.get("clock_utc") or OWN_CAPTURE)


def opens_later(row: Row | None) -> bool:
    """True when a market's open is after the time it was judged at (the clock of the run, or its own capture)."""
    try:
        return parse_utc(row["open_utc"]) > parse_utc(row["captured_at_utc"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def next_opens(sheet: Row, board: Row) -> str | None:
    """The markets not closed that open after the time judged, by their names on the board, grouped by their open: "London, Xetra 08:00 ·
    New York 14:30". None when none opens later today."""
    rows = {row["mic"]: row for row in sheet.get("markets") or []}
    groups: dict[str, list[str]] = {}
    later = [market for market in board["markets"] if market["status"] != "closed" and opens_later(rows.get(market["mic"]))]
    for market in sorted(later, key=lambda market: parse_utc(rows[market["mic"]]["open_utc"])):
        groups.setdefault(parse_utc(rows[market["mic"]]["open_utc"]).strftime(CLOCK), []).append(market["name"])
    return " · ".join("{} {}".format(", ".join(names), at) for at, names in groups.items()) or None


def region_sentence(region: str, markets: Sequence[Row]) -> str:
    """The first blocker of the region's first market that is not ready, in the board's words, or that nothing blocks."""
    for market in markets:
        blocking = [blocker for blocker in market["blockers"] if blocker["blocks"]] if market["status"] == "not_ready" else []
        if blocking:
            return NOT_READY % (market["name"], str(blocking[0]["text"]).rstrip(". "))
    return NOTHING_BLOCKS % region


def market_shown(market: Row, row: Row) -> Row:
    """A market of a region's card: its line on the board, with its session as the run read it."""
    return {"mic": market["mic"], "name": market["name"], "open_utc": row.get("open_utc"), "close_utc": row.get("close_utc"),
            "status": market["status"]}


def regions_part(sheet: Row, board: Row) -> list[Row]:
    """One card for each region, in the order of trading_hours.csv: its markets with the board's status, its items by state, its
    sentence."""
    rows = sheet.get("markets") or []
    region_of, at = region_of_market(rows), {row["mic"]: row for row in rows}
    items = [item for check in sheet["checks"] for item in check["items"]]
    shown = []
    for region in regions_in_order(rows):
        markets = [market for market in board["markets"] if region_of.get(market["mic"]) == region]
        shown.append({"region": region, "markets": [market_shown(market, at[market["mic"]]) for market in markets],
                      "counts": region_counts(items, region, region_of), "sentence": region_sentence(region, markets)})
    return shown


def run_part(pipeline: Row) -> Row:
    """The pipeline's own steps and its `where` sentence, with how many of them are each of what a step can be (RUN_COUNTS): every step
    is counted once, under its own status."""
    steps = [{key: step[key] for key in STEP_KEYS} for step in pipeline["steps"]]
    statuses = [step["status"] for step in steps]
    return {"where": pipeline["where"], "steps": steps, **{count: statuses.count(status) for count, status in RUN_COUNTS.items()}}


def sheet_parts(sheet: Row | None, board: Row | None, carriers: Carriers, report: Row | None, problems: Problems) -> Row:
    """The parts drawn from the evidence sheet, and from the board beside it; `carriers` is what the morning and the board say of each
    item, and `report` the market clocks report (None when it could not be made: its sentence is said already). All null when the sheet
    cannot be read: its sentence is said already, under each of them."""
    if sheet is None:
        return dict.fromkeys(("sentence", "at", "as_of", "next_opens", "regions", "clock", "matrix", "borrow"))
    regions, region_of = regions_in_order(sheet.get("markets") or []), region_of_market(sheet.get("markets") or [])
    return {"sentence": problems.take("sentence", lambda: sentence_of(sheet)), "at": sheet.get("clock_utc"),
            "as_of": sheet.get("clock_utc"),
            "next_opens": next_opens(sheet, board) if board is not None else None,
            "regions": regions_part(sheet, board) if board is not None else None, "clock": clock_part(sheet, regions, report, problems),
            "matrix": matrix_part(sheet["checks"], regions, region_of, carriers), "borrow": borrow_part(sheet["checks"])}


def desk_parts(source: Source, day: str, morning: Row, board: Row | None, problems: Problems) -> Row:
    """What waits for a person, and the day's decisions; `morning` is the day's GET /morning. What waits is null when the drafts on record
    or the board's holds and trades cannot be read: which one waits cannot then be told."""
    unknown = [problem["sentence"] for problem in morning["problems"] if problem["part"] == "decide"] if morning["decide"] is None else []
    if board is not None and board["decisions"] is None:
        unknown += [problem["sentence"] for problem in board["problems"] if problem["part"] == "decisions"]
    for sentence in unknown:
        problems.add("waiting", sentence)
    waiting = waiting_part(morning["decide"], board) if board is not None and not unknown else None
    return {"waiting": waiting, "decisions": problems.take("decisions", lambda: decisions_part(source, day))}


def overview_answer(source: Source, day: str) -> Row:
    """What the Board draws for a day, its parts in the contract's order."""
    problems = Problems()
    board = board_shown(source, day, problems)
    sheet = problems.take_for(OF_THE_SHEET, lambda: source.run.evidence(day))
    pipeline = problems.take_for(OF_THE_PIPELINE, lambda: pipeline_answer(source, day))
    morning = morning_answer(source, day)
    report = problems.take("clock", lambda: source.clocks.report(day)) if sheet is not None else None
    drawn = sheet_parts(sheet, board, carriers_of(morning["morning"], board), report, problems)
    desk = desk_parts(source, day, morning, board, problems)
    return dict({"day": day}, **drawn, run=run_part(pipeline) if pipeline else None, waiting=desk["waiting"],
                sources=[dict(row, arrived_at=None) for row in pipeline["files"]] if pipeline else None, decisions=desk["decisions"],
                problems=problems.list())
