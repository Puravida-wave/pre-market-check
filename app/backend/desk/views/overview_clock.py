"""The `clock` of GET /overview: the day in UTC from the first open to the last close, each region's sessions as the run read them from
trading_hours.csv, the captures the checks read with the time from which each market is due, the line of the time judged and of the time
the data is as of, the whole hours between for the grid, and the market clocks report (premarket/core/clocks.py) for each market and for
every time written with no zone.

Each thing the page draws carries its place on the line of the day: its minutes from the first open, worked out here, so the page draws at
the server's own place and works out no number. A time that is not one, or a day with no session to measure from, has no place (None).

A session with no open or no close is not drawn, and a sentence in `problems` names it. What the report could not read is in `problems`
too, each sentence as the report says it."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from premarket.core.timeutil import at_clock, iso_z, parse_date, parse_utc

from desk.views.pieces import Problems

Row = dict[str, Any]
NO_SESSION = "%s has no open or no close in trading_hours.csv, so its session is not drawn."
NO_REGION = "%s has no region in trading_hours.csv, so it is on no line of the clock."
REPORT_KEYS = ("mic", "state", "sentence")
LABEL = "%H:%M"
SECONDS_A_MINUTE = 60


def moment_of(trading_date: object, clock: object) -> str | None:
    """The time of day `clock` (HH:MM) on the trading date, written in full, or None when either is not there."""
    try:
        return iso_z(at_clock(parse_date(trading_date), clock))
    except (TypeError, ValueError, AttributeError):
        return None


def drawn(row: Row) -> bool:
    """True when a market row has both an open and a close that are times."""
    try:
        parse_utc(row["open_utc"])
        parse_utc(row["close_utc"])
    except (KeyError, TypeError, ValueError, AttributeError):
        return False
    return True


def minutes_from(start: datetime | None, moment: object) -> float | None:
    """Where `moment`, a time written in full, falls on the line of the day: its minutes from `start`, the first open. None with no start,
    and for a moment that is not a time."""
    if start is None:
        return None
    try:
        return (parse_utc(moment) - start).total_seconds() / SECONDS_A_MINUTE
    except (TypeError, ValueError, AttributeError, OverflowError):
        return None


def placed(lanes: list[Row], start: datetime | None) -> list[Row]:
    """Each lane with the place of each session's open and close and of each capture and the time its market is due from."""
    return [{"region": lane["region"],
             "sessions": [dict(session, open_minute=minutes_from(start, session["open_utc"]),
                               close_minute=minutes_from(start, session["close_utc"])) for session in lane["sessions"]],
             "captures": [dict(capture, at_minute=minutes_from(start, capture["at"]), due_minute=minutes_from(start, capture["due_from"]))
                          for capture in lane["captures"]]}
            for lane in lanes]


def lanes_of(markets: Sequence[Row], regions: Sequence[str], problems: Problems) -> list[Row]:
    """One lane for each region: its sessions and the captures the checks read."""
    for row in markets:
        if not drawn(row):
            problems.add("clock", NO_SESSION % row.get("mic"))
        if row.get("region") not in regions:
            problems.add("clock", NO_REGION % row.get("mic"))
    return [{"region": region,
             "sessions": [{"mic": row["mic"], "open_utc": row["open_utc"], "close_utc": row["close_utc"]}
                          for row in markets if row.get("region") == region and drawn(row)],
             "captures": [{"mic": row["mic"], "at": row.get("captured_at_utc"), "due_from": row.get("connectivity_due_from_utc")}
                          for row in markets if row.get("region") == region and row.get("captured_at_utc")]}
            for region in regions]


def hours_between(first: str | None, last: str | None) -> list[Row]:
    """Every whole hour from the first at or after `first` to the last at or before `last`: [{"at", "label", "minute"}], for the grid the
    page draws and its labels, each at its minutes from `first`. [] when the day has no session to draw."""
    if first is None or last is None:
        return []
    start, end, step = parse_utc(first), parse_utc(last), timedelta(hours=1)
    hour = datetime(start.year, start.month, start.day, start.hour, tzinfo=UTC)
    hour = hour if hour >= start else hour + step
    hours = []
    while hour <= end:
        hours.append({"at": iso_z(hour), "label": hour.strftime(LABEL), "minute": minutes_from(start, iso_z(hour))})
        hour += step
    return hours


def report_parts(report: Row | None, problems: Problems) -> Row:
    """The clocks report as the clock carries it. Each sentence of what it could not read goes into `problems`. A report that could not be
    made at all leaves its parts null."""
    if report is None:
        return {"markets": None, "unzoned": None, "unzoned_total": None}
    for sentence in report["problems"]:
        problems.add("clock", sentence)
    return {"markets": [{key: line.get(key) for key in REPORT_KEYS} for line in report["markets"]], "unzoned": report["unzoned"],
            "unzoned_total": report["unzoned_total"]}


def clock_part(sheet: Row, regions: Sequence[str], report: Row | None, problems: Problems) -> Row:
    """The clock of the day. `sheet` is the run's evidence sheet; its clock is both the time judged and the time the data is as of."""
    markets = sheet.get("markets") or []
    lanes = lanes_of(markets, regions, problems)
    sessions = [session for lane in lanes for session in lane["sessions"]]
    first = min(sessions, key=lambda session: parse_utc(session["open_utc"]), default=None)
    last = max(sessions, key=lambda session: parse_utc(session["close_utc"]), default=None)
    moment = moment_of(sheet.get("trading_date"), sheet.get("clock_utc"))
    opens, closes = first["open_utc"] if first else None, last["close_utc"] if last else None
    start = parse_utc(opens) if opens else None
    place = minutes_from(start, moment)
    return dict({"from": opens, "to": closes, "now": moment, "as_of": moment, "now_minute": place, "as_of_minute": place,
                 "hours": hours_between(opens, closes), "lanes": placed(lanes, start)}, **report_parts(report, problems))
