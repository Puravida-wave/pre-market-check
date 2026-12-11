"""Where GET /overview `clock` puts each thing the page draws on the line of the day (desk/views/overview_clock.py): a whole hour, a
session's open and close, a capture and the time its market is due from, now and the time the data is as of, each with its minutes from the
first open.
The server works the minutes out, so the page draws at the server's own place and works out no number. A time that is not one, or a day with
no session to measure from, has no place (null), and the page does not draw it.

The practice day is in the copy: Tokyo opens first, at 00:00 UTC, and the morning was judged at 07:45 UTC."""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from deciding_support import run_checks
from desk_support import done
from fastapi.testclient import TestClient
from premarket.core.timeutil import parse_utc

from desk.core.context import DeskContext

FIRST_OPEN = "2026-11-04T00:00:00Z"                     # XTKS, inputs/practice/trading_hours.csv
SESSIONS = {"XTKS": (0.0, 390.0), "XLON": (480.0, 990.0), "XETR": (480.0, 990.0), "XNAS": (870.0, 1260.0)}
HOURS = [0.0, 60.0, 120.0, 180.0, 240.0, 300.0, 360.0, 420.0, 480.0, 540.0, 600.0, 660.0, 720.0, 780.0, 840.0, 900.0, 960.0, 1020.0,
         1080.0, 1140.0, 1200.0, 1260.0]                # 00:00 to 21:00, the last close
JUDGED = 465.0                                          # 07:45


def clock_of(client: TestClient) -> Any:  # noqa: ANN401 - an answer's JSON
    return done(client.get("/api/overview?day=practice"))["clock"]


def with_rows(context: DeskContext, change_rows: Callable[[list[dict[str, Any]]], None]) -> list[dict[str, Any]]:
    """The practice run's evidence sheet in the copy, its market rows given to `change_rows` and written back: the rows as written."""
    path = context.root / "runs" / "practice" / "evidence.json"
    evidence = json.loads(path.read_text(encoding="utf-8"))
    change_rows(evidence["markets"])
    path.write_text(json.dumps(evidence), encoding="utf-8")
    rows: list[dict[str, Any]] = evidence["markets"]
    return rows


def rows_of(context: DeskContext) -> list[dict[str, Any]]:
    """The market rows of the practice run's evidence sheet in the copy, as the checks wrote them."""
    rows: list[dict[str, Any]] = json.loads((context.root / "runs" / "practice" / "evidence.json").read_text(encoding="utf-8"))["markets"]
    return rows


def row_of(rows: list[dict[str, Any]], mic: str) -> dict[str, Any]:
    return next(row for row in rows if row["mic"] == mic)


def after_the_first_open(moment: str) -> float:
    """What the test expects of a capture: its minutes after Tokyo's open, from the time the sheet wrote."""
    return (parse_utc(moment) - parse_utc(FIRST_OPEN)).total_seconds() / 60


def test_each_hour_session_and_line_is_at_its_minutes_from_the_first_open(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    clock = clock_of(client)
    assert clock["from"] == FIRST_OPEN
    assert [hour["minute"] for hour in clock["hours"]] == HOURS
    assert [hour["label"] for hour in clock["hours"]][::7] == ["00:00", "07:00", "14:00", "21:00"]
    sessions = {session["mic"]: (session["open_minute"], session["close_minute"])
                for lane in clock["lanes"] for session in lane["sessions"]}
    assert sessions == SESSIONS
    assert (clock["now_minute"], clock["as_of_minute"]) == (JUDGED, JUDGED)


def test_each_capture_and_the_time_its_market_is_due_from_is_at_its_own_minutes(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    rows = rows_of(context)
    captures = [capture for lane in clock_of(client)["lanes"] for capture in lane["captures"]]
    assert captures
    for capture in captures:
        row = row_of(rows, capture["mic"])
        assert capture["at_minute"] == after_the_first_open(row["captured_at_utc"]), capture
        due = row["connectivity_due_from_utc"]
        assert capture["due_minute"] == (after_the_first_open(due) if due else None), capture


def test_a_time_written_with_an_offset_is_placed_at_its_moment_in_utc(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    with_rows(context, lambda rows: row_of(rows, "XLON").update(open_utc="2026-11-04T09:00:00+01:00"))
    sessions = {session["mic"]: session for lane in clock_of(client)["lanes"] for session in lane["sessions"]}
    assert (sessions["XLON"]["open_utc"], sessions["XLON"]["open_minute"]) == ("2026-11-04T09:00:00+01:00", 480.0)


def a_capture_that_is_not_a_time(rows: list[dict[str, Any]]) -> None:
    row_of(rows, "XLON").update(captured_at_utc="half past seven", connectivity_due_from_utc="soon")


def test_a_capture_whose_times_are_not_times_has_no_place_and_the_rest_keep_theirs(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    with_rows(context, a_capture_that_is_not_a_time)
    clock = clock_of(client)
    captures = {capture["mic"]: capture for lane in clock["lanes"] for capture in lane["captures"]}
    assert (captures["XLON"]["at"], captures["XLON"]["at_minute"], captures["XLON"]["due_minute"]) == ("half past seven", None, None)
    assert all(capture["at_minute"] is not None for mic, capture in captures.items() if mic != "XLON"), captures
    assert [hour["minute"] for hour in clock["hours"]] == HOURS


def no_session_opens(rows: list[dict[str, Any]]) -> None:
    for row in rows:
        row["open_utc"] = None


def test_a_day_with_no_session_to_measure_from_places_nothing(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    with_rows(context, no_session_opens)
    clock = clock_of(client)
    assert (clock["from"], clock["hours"], clock["now_minute"], clock["as_of_minute"]) == (None, [], None, None)
    assert clock["now"] is not None
    assert [session for lane in clock["lanes"] for session in lane["sessions"]] == []
    captures = [capture for lane in clock["lanes"] for capture in lane["captures"]]
    assert captures
    assert {(capture["at_minute"], capture["due_minute"]) for capture in captures} == {(None, None)}
