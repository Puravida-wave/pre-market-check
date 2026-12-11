"""The area `morning` (desk/api/morning.py): the join (tests/join/) holds what the capture records of GET /morning, /overview, /pipeline,
/evals and /days/{day}/file, and they refuse: a day that is not one, the overview before the checks have run, and a file of a day that its
own listing did not give or that cannot be read."""
from __future__ import annotations

import csv
import io
import json
import os
import shutil
from collections.abc import Callable, Iterator, Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any
from urllib.parse import quote

import pytest
from deciding_support import (
    ANALYST,
    DRAFT,
    TRADER,
    change,
    draft_digest,
    explained_by_the_agent,
    explanation_digest,
    morning_to_decide,
    run_checks,
    save_the_desk,
)
from desk_support import done, refused
from fastapi.testclient import TestClient
from premarket.core import clocks
from premarket.core.timeutil import iso_z, parse_utc

from desk.core.context import DeskContext

ABOUT_A_DAY =("/api/morning?day={day}", "/api/overview?day={day}", "/api/pipeline?day={day}", "/api/evals?day={day}",
               "/api/days/{day}/file?path=borrow_check.csv")
A_FILE = "/api/days/practice/file?path="
BORROW = "borrow_check.csv"


# ---- a day ---------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("asked", ABOUT_A_DAY)
@pytest.mark.parametrize(("day", "status", "code"), [("nope", 404, "day_not_found"), ("..%2Fx", 400, "bad_name"),
                                                     ("practice%0d%0aX-Injected:%20yes", 400, "bad_name")])
def test_a_day_that_is_not_one_is_refused(client: TestClient, asked: str, day: str, status: int, code: str) -> None:
    answer = client.get(asked.format(day=day))
    refused(answer, status, code)
    assert "x-injected" not in answer.headers


@pytest.mark.parametrize(("asked", "status"), [("/api/morning", 200), ("/api/overview", 409), ("/api/pipeline", 200), ("/api/evals", 200)])
def test_without_a_day_each_is_about_the_day_the_app_opened_on(client: TestClient, asked: str, status: int) -> None:
    named, opened = client.get(asked + "?day=practice"), client.get(asked)
    assert (named.status_code, opened.status_code) == (status, status), (named.text[:300], opened.text[:300])
    assert named.json() == opened.json()


# ---- before the checks have run -------------------------------------------------------------------------------------------------------
def test_before_the_checks_have_run_there_is_no_overview(client: TestClient) -> None:
    message = refused(client.get("/api/overview?day=practice"), 409, "no_run")
    assert "practice" in message


def test_before_the_checks_have_run_the_morning_says_so_and_has_no_run(client: TestClient) -> None:
    morning = client.get("/api/morning?day=practice").json()
    assert (morning["day"], morning["morning"]["has_run"], morning["run"]) == ("practice", False, None)


def test_before_the_checks_have_run_every_step_is_idle_and_there_are_no_totals(client: TestClient) -> None:
    pipeline = client.get("/api/pipeline?day=practice").json()
    assert pipeline["steps"]
    assert {step["status"] for step in pipeline["steps"]} == {"idle"}
    assert pipeline["totals"] is None


RUN_COUNTS = {"done": "done", "working": "active", "waiting": "waiting", "failed": "failed", "out_of_date": "out_of_date",
              "to_come": "idle"}       # each count of the overview's `run`, and the status of the pipeline's steps it counts


@pytest.mark.parametrize("damaged", [(), ("path.json", "judge.json")])
def test_each_count_of_the_run_is_of_the_steps_that_are_what_it_says_and_a_failed_step_is_not_to_come(
        client: TestClient, context: DeskContext, damaged: tuple[str, ...]) -> None:
    morning_to_decide(context)
    for name in damaged:
        (context.root / "runs" / "practice" / name).write_text("not json {", encoding="utf-8")
    run = done(client.get("/api/overview?day=practice"))["run"]
    statuses = [step["status"] for step in run["steps"]]
    assert ("failed" in statuses) == bool(damaged)
    assert {count: run[count] for count in RUN_COUNTS} == {count: statuses.count(status) for count, status in RUN_COUNTS.items()}


def test_before_anything_was_scored_the_score_the_path_and_the_judge_are_null(client: TestClient) -> None:
    evals = client.get("/api/evals?day=practice").json()
    assert (evals["score"], evals["path"], evals["judge"]) == (None, None, None)
    assert "practice" in [case["day"] for case in evals["cases"]]


# ---- the runs of the agents ----------------------------------------------------------------------------------------------------------
def test_the_cost_of_a_run_of_the_agents_is_the_text_logs_gives_or_null_never_a_number(client: TestClient, context: DeskContext) -> None:
    """The contract: `cost_usd` of each of `morning.agent_runs` is a text written by `dollars`, as `agent_runs` of GET /logs gives it, or
    null when no cost is on record (none, or one that is not a number): never a number, never 0 for a blank."""
    run = {"day": "practice", "mode": "run", "started_at": "2026-11-04T07:00:00Z", "finished_at": "2026-11-04T07:09:00Z",
           "outcome": "done", "duration_s": 540.0, "turns": 31, "note": "", "runtime": "cli", "models": ["claude-opus-5-5"],
           "claude_code_version": "2.1.300", "session_id": "s-1", "settings_fingerprint": "abc123"}
    costs: list[object] = [1.234, None, "free", 0]
    (context.root / "runs").mkdir(exist_ok=True)
    (context.root / "runs" / "agent.log.jsonl").write_text(
        "".join(json.dumps(dict(run, started_at=f"2026-11-04T07:0{n}:00Z", cost_usd=cost)) + "\n" for n, cost in enumerate(costs)),
        encoding="utf-8")
    answer = client.get("/api/morning?day=practice")
    assert answer.status_code == 200, answer.text[:300]
    shown = [one["cost_usd"] for one in answer.json()["morning"]["agent_runs"]]
    assert shown == ["$1.23", None, None, "$0.00"]
    assert shown == [one["cost_usd"] for one in client.get("/api/logs?day=practice").json()["agent_runs"]]


# ---- the sources the run read --------------------------------------------------------------------------------------------------------
def test_a_source_step_3_could_not_read_as_a_table_has_no_row_count_on_the_board_or_the_pipeline_never_0(
        client: TestClient, context: DeskContext) -> None:
    """The contract: a file's `rows` is null when the run did not count it (step 3 could not read it as a table), never 0; the Board's
    `sources` are the `files` of GET /pipeline. A file with no header line is one the engine's reader refuses as a table."""
    (context.root / "inputs" / "practice" / "not_a_table.csv").write_bytes(b"")
    run_checks(context)
    sources = done(client.get("/api/overview?day=practice"))["sources"]
    files = done(client.get("/api/pipeline?day=practice"))["files"]
    unread = [source for source in sources if source["file"] == "not_a_table.csv"]
    assert [(source["rows"], source["fingerprint"] is not None) for source in unread] == [(None, True)]
    assert [{key: value for key, value in source.items() if key != "arrived_at"} for source in sources] == files
    assert all(isinstance(source["rows"], int) for source in sources if source["file"] != "not_a_table.csv")


# ---- a file of a day ----------------------------------------------------------------------------------------------------------------
def test_a_file_is_a_table_with_line_numbers_and_an_empty_cell_stays_empty(client: TestClient) -> None:
    shown = client.get(A_FILE + BORROW).json()
    ubs = next(row for row in shown["rows"] if row["cells"][0] == "UBS")
    assert ubs["line"] == 5
    assert ubs["cells"][shown["header"].index("BorrowUtilisationStats.ApprovedBorrowDollars")] == ""


SHOWN = 5000        # the rows of a table, and the lines of a text, a file of a day is shown with at most (premarket/days/files.py)
HANDOVER = "context/handover.md"


@pytest.mark.parametrize(("path", "head", "line"), [(BORROW, "Bank,Requested,Approved\n", "Bank {n},1,1\n"),
                                                    (HANDOVER, "", "Line {n}.\n")])
def test_a_file_cut_at_its_first_5000_rows_or_lines_says_so_and_one_that_is_whole_does_not(
        client: TestClient, context: DeskContext, path: str, head: str, line: str) -> None:
    """Never cut silently: a table with more rows, and a text with more lines, than are shown carry `truncated`, true."""
    shown = "rows" if path == BORROW else "lines"
    full = context.root / "inputs" / "practice" / path
    full.write_text(head + "".join(line.format(n=n) for n in range(1, SHOWN + 1)), encoding="utf-8")
    whole = client.get(A_FILE + quote(path, safe="")).json()
    assert (len(whole[shown]), "truncated" in whole) == (SHOWN, False)
    full.write_text(head + "".join(line.format(n=n) for n in range(1, SHOWN + 2)), encoding="utf-8")
    cut = client.get(A_FILE + quote(path, safe="")).json()
    assert (len(cut[shown]), cut.get("truncated")) == (SHOWN, True)


def test_a_file_needs_a_path(client: TestClient) -> None:
    refused(client.get("/api/days/practice/file"), 400, "bad_path")
    refused(client.get(A_FILE), 400, "bad_path")


@pytest.mark.parametrize("path", ["../agent.json", "../../agent.json", "context/../../agent.json", "/etc/passwd", "./borrow_check.csv",
                                  "borrow_check.csv/", "borrow_check.csv\x00.txt", "BORROW_CHECK.CSV", "borrow_check.csv ", ".based_on",
                                  "context", "context/", "..\\agent.json", "%2e%2e/agent.json", "context//handover.md",
                                  "inputs/practice/borrow_check.csv", "nothing.csv"])
def test_a_path_the_days_own_listing_did_not_give_is_not_found(client: TestClient, context: DeskContext, path: str) -> None:
    card = (context.root / "agent.json").read_text(encoding="utf-8")
    answer = client.get(A_FILE + quote(path, safe=""))
    refused(answer, 404, "file_not_found")
    assert card[:30] not in answer.text


def test_a_path_named_twice_is_its_first(client: TestClient) -> None:
    assert client.get(A_FILE + BORROW + "&path=../agent.json").status_code == 200
    refused(client.get(A_FILE + "../agent.json&path=" + BORROW), 404, "file_not_found")


def test_a_path_of_this_machine_is_not_a_file_of_the_day(client: TestClient, context: DeskContext) -> None:
    for path in (context.root / "agent.json", context.root / "inputs" / "practice" / BORROW):
        answer = client.get(A_FILE + quote(str(path), safe=""))
        refused(answer, 404, "file_not_found")
        assert str(context.root) not in answer.text


# ---- a day that cannot be read -------------------------------------------------------------------------------------------------------
@pytest.fixture
def unreadable_day(context: DeskContext) -> Iterator[Path]:
    """The practice day's folder with no permission at all, put back when the test ends so that the copy can be removed. Fails, never
    skips, as root: the owner of a folder reads it whatever its mode, so a green run would say nothing."""
    assert not (hasattr(os, "geteuid") and os.geteuid() == 0), "run these tests as an ordinary user: root reads a folder of mode 000"
    folder = context.root / "inputs" / "practice"
    mode = folder.stat().st_mode & 0o777
    folder.chmod(0o000)
    yield folder
    folder.chmod(mode)


def test_a_file_of_a_day_whose_folder_cannot_be_read_is_refused_naming_the_day(client: TestClient, context: DeskContext,
                                                                               unreadable_day: Path) -> None:
    answer = client.get(A_FILE + BORROW)
    assert f"{unreadable_day.name} cannot be read (permission denied)" in refused(answer, 409, "unreadable")
    assert str(context.root) not in answer.text


# ---- the day's decisions, newest first ------------------------------------------------------------------------------------------------
AT = datetime(2026, 11, 4, 7, 50, tzinfo=UTC)
DUE = ("not_ready", "ready_with_exceptions")        # a market a hold or trade can be recorded for
# The files of a person's decisions in the order a desk writes them: an explanation is confirmed before the draft it holds up is approved,
# and a market is held or traded once its drafts are decided.
RECORDS = ("confirmations.json", "approvals.json", "board_decisions.json")


def at_seconds(context: DeskContext, name: str, seconds: Sequence[int]) -> None:
    """The decisions of one record file put at AT plus these seconds, one for each record in the file's order, as the records keep a time:
    to the second. Nothing else of a record changes."""
    path = context.root / "runs" / "practice" / name
    records = json.loads(path.read_text(encoding="utf-8"))
    stamps = [iso_z(AT + timedelta(seconds=second)) for second in seconds]
    path.write_text(json.dumps([dict(record, at=stamp) for record, stamp in zip(records, stamps, strict=True)]), encoding="utf-8")


def market_decided(client: TestClient, context: DeskContext, decision: str, mic: str | None = None) -> str:
    """A hold or trade by the trader on a market as the board gives it now (`mic`, or the first that is due): its mic."""
    market = next(market for market in done(client.get("/api/board?day=practice"))["markets"]
                  if market["mic"] == mic or (mic is None and market["status"] in DUE))
    done(change(client, context, "POST", "/api/board/decision",
                {"day": "practice", "market": market["mic"], "decision": decision, "by": TRADER, "digest": market["digest"]}))
    return market["mic"]


def the_days_decisions(client: TestClient) -> list[tuple[str, str]]:
    return [(row["what"], row["decision"]) for row in done(client.get("/api/overview?day=practice"))["decisions"]]


@pytest.mark.parametrize("written", [("hold", "trade"), ("trade", "hold")])
def test_two_decisions_of_one_file_in_one_second_come_the_last_written_first(client: TestClient, context: DeskContext,
                                                                             written: tuple[str, str]) -> None:
    save_the_desk(context.root)
    run_checks(context)
    mic = market_decided(client, context, written[0])
    market_decided(client, context, written[1], mic)
    at_seconds(context, "board_decisions.json", (0, 0))
    assert the_days_decisions(client) == [(mic, written[1]), (mic, written[0])]


@pytest.mark.parametrize("seconds", [pytest.param((0, 0, 0), id="all-in-one-second"), pytest.param((0, 0, 1), id="the-hold-a-second-later"),
                                     pytest.param((0, 1, 1), id="the-draft-and-hold-a-second-later"),
                                     pytest.param((0, 1, 2), id="each-a-second-apart")])
def test_the_days_decisions_come_the_last_written_first_wherever_a_second_ends(client: TestClient, context: DeskContext,
                                                                               seconds: tuple[int, int, int]) -> None:
    """An explanation confirmed, the draft it held up approved, then a market held, at these seconds (one a record file, in RECORDS' order):
    the newest first, whether the three fell in one second or not."""
    save_the_desk(context.root)
    item = explained_by_the_agent(context)["item_id"]
    done(change(client, context, "POST", "/api/explanations/decision",
                {"day": "practice", "item_id": item, "decision": "confirmed", "by": ANALYST, "digest": explanation_digest(context, item)}))
    done(change(client, context, "POST", "/api/drafts/decision",
                {"day": "practice", "draft": DRAFT, "decision": "approved", "by": ANALYST, "sha256": draft_digest(context)}))
    mic = market_decided(client, context, "hold")
    for name, second in zip(RECORDS, seconds, strict=True):
        at_seconds(context, name, (second,))
    assert the_days_decisions(client) == [(mic, "hold"), (DRAFT, "approved"), (item, "confirmed")]


# ---- the clock of the day ------------------------------------------------------------------------------------------------------------
# GET /overview `clock` is the day in UTC with each region's sessions and the captures the checks read, and the market clocks report
# (premarket/core/clocks.py, as `python3 -m premarket clocks <day>` gives it) for each market and for every time written with no zone. The
# days
# are made up in the copy: the practice day, and a copy of it whose London row then carries a summer date at winter hours, so London's own
# clock differs from the file, and whose Xetra row has a time with no zone.
SUMMER, SUMMER_DATE = "summer_day", "2026-07-01"        # London keeps summer time: 08:00 there is 07:00 UTC
NO_ZONE = "2026-11-04T05:00:00"                          # a time with no Z and no offset
HOUR = timedelta(hours=1)
JUDGED_AT = "2026-11-04T07:45:00Z"                       # the practice morning's own clock


def clock_of(client: TestClient, day: str = "practice") -> Any:  # noqa: ANN401 - an answer's JSON
    return done(client.get(f"/api/overview?day={day}"))["clock"]


def minutes_after(first: str) -> Callable[[str | None], float | None]:
    """What the test expects of a place on the clock: the minutes from `first` (the clock's `from`) to a time, None for no time."""
    return lambda moment: None if moment is None else (parse_utc(moment) - parse_utc(first)).total_seconds() / 60


def market_rows(context: DeskContext) -> list[dict[str, Any]]:
    """The market rows of the practice run's evidence sheet in the copy."""
    rows: list[dict[str, Any]] = json.loads((context.root / "runs" / "practice" / "evidence.json").read_text(encoding="utf-8"))["markets"]
    return rows


def rewrite_evidence(context: DeskContext, change_rows: Callable[[list[dict[str, Any]]], None]) -> list[dict[str, Any]]:
    """The practice run's evidence sheet in the copy, its market rows given to `change_rows` and written back: the rows as written."""
    path = context.root / "runs" / "practice" / "evidence.json"
    evidence = json.loads(path.read_text(encoding="utf-8"))
    change_rows(evidence["markets"])
    path.write_text(json.dumps(evidence), encoding="utf-8")
    rows: list[dict[str, Any]] = evidence["markets"]
    return rows


def no_session_opens(rows: list[dict[str, Any]]) -> None:
    for row in rows:
        row["open_utc"] = None


def the_first_session_has_no_open(rows: list[dict[str, Any]]) -> None:
    rows[0]["open_utc"] = None


def rewrite_hours(context: DeskContext, day: str, change_row: Callable[[dict[str, str]], dict[str, str]]) -> None:
    """A day's trading_hours.csv in the copy, each row written again through `change_row`."""
    path = context.root / "inputs" / day / clocks.SESSIONS
    rows = list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(change_row(dict(row)) for row in rows)
    path.write_text(out.getvalue(), encoding="utf-8")


def summer_hours(row: dict[str, str]) -> dict[str, str]:
    """London's row at a summer date with winter hours, and Xetra's with a time written with no zone."""
    if row[clocks.NAME] == "XLON":
        row.update({clocks.DATE: SUMMER_DATE, clocks.OPEN: f"{SUMMER_DATE}T08:00:00Z", clocks.CLOSE: f"{SUMMER_DATE}T16:30:00Z"})
    if row[clocks.NAME] == "XETR":
        row["Timestamp"] = NO_ZONE
    return row


def test_the_day_runs_from_the_first_open_to_the_last_close_with_each_regions_sessions_and_captures(client: TestClient,
                                                                                                    context: DeskContext) -> None:
    run_checks(context)
    clock = clock_of(client)
    rows = market_rows(context)
    assert (clock["from"], clock["to"]) == (min(row["open_utc"] for row in rows), max(row["close_utc"] for row in rows))
    assert [lane["region"] for lane in clock["lanes"]] == list(dict.fromkeys(row["region"] for row in rows))
    sessions = [session for lane in clock["lanes"] for session in lane["sessions"]]
    after = minutes_after(clock["from"])
    assert sessions == [{"mic": row["mic"], "open_utc": row["open_utc"], "close_utc": row["close_utc"],
                         "open_minute": after(row["open_utc"]), "close_minute": after(row["close_utc"])} for row in rows]
    captures = [capture for lane in clock["lanes"] for capture in lane["captures"]]
    assert captures == [{"mic": row["mic"], "at": row["captured_at_utc"], "due_from": row["connectivity_due_from_utc"],
                         "at_minute": after(row["captured_at_utc"]), "due_minute": after(row["connectivity_due_from_utc"])} for row in rows]
    assert (clock["now"], clock["as_of"]) == (JUDGED_AT, JUDGED_AT)


def test_the_hours_are_every_whole_hour_from_the_first_open_to_the_last_close_and_an_empty_day_has_none(client: TestClient,
                                                                                                        context: DeskContext) -> None:
    run_checks(context)
    clock = clock_of(client)
    hours = [parse_utc(hour["at"]) for hour in clock["hours"]]
    first, last = parse_utc(clock["from"]), parse_utc(clock["to"])
    assert hours
    assert hours[0] >= first > hours[0] - HOUR, clock["hours"]
    assert hours[-1] <= last < hours[-1] + HOUR, clock["hours"]
    assert [later - earlier for earlier, later in pairwise(hours)] == [HOUR] * (len(hours) - 1)
    assert [hour["label"] for hour in clock["hours"]] == [moment.strftime("%H:%M") for moment in hours]
    assert all(hour["at"].endswith(":00:00Z") for hour in clock["hours"])
    rewrite_evidence(context, no_session_opens)
    empty = clock_of(client)
    assert (empty["from"], empty["to"], empty["hours"]) == (None, None, [])


def test_on_the_practice_day_each_market_is_on_its_own_clock_as_the_report_says(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    clock = clock_of(client)
    report = clocks.report(context.root / "inputs" / "practice", context.root / "config")
    assert clock["markets"] == [{key: line[key] for key in ("mic", "state", "sentence")} for line in report["markets"]]
    assert {line["mic"]: line["state"] for line in clock["markets"]}["XLON"] == clocks.MATCHES
    assert (clock["unzoned"], clock["unzoned_total"]) == (report["unzoned"], report["unzoned_total"])


def test_a_summer_date_at_winter_hours_differs_and_a_time_with_no_zone_is_listed_never_taken_as_utc(client: TestClient,
                                                                                                    context: DeskContext) -> None:
    run_checks(context)
    before = clock_of(client)
    shutil.copytree(context.root / "inputs" / "practice", context.root / "inputs" / SUMMER)
    run_checks(context, SUMMER)
    rewrite_hours(context, SUMMER, summer_hours)
    clock = clock_of(client, SUMMER)
    london = {line["mic"]: line for line in clock["markets"]}["XLON"]
    assert london["state"] == clocks.DIFFERS
    assert "07:00" in london["sentence"]
    assert {"file": clocks.SESSIONS, "line": 3, "column": "Timestamp", "value": NO_ZONE} in clock["unzoned"]
    assert clock["unzoned_total"] == before["unzoned_total"] + 1


def test_what_the_report_could_not_read_is_in_problems_and_a_session_with_no_open_is_left_out_and_named(client: TestClient,
                                                                                                         context: DeskContext) -> None:
    run_checks(context)
    (context.root / "inputs" / "practice" / clocks.SESSIONS).unlink()
    first = rewrite_evidence(context, the_first_session_has_no_open)[0]["mic"]
    shown = done(client.get("/api/overview?day=practice"))
    said = [problem["sentence"] for problem in shown["problems"] if problem["part"] == "clock"]
    assert f"{clocks.SESSIONS} is missing, so no market's hours were compared." in said
    assert [sentence for sentence in said if first in sentence], said
    assert first not in [session["mic"] for lane in shown["clock"]["lanes"] for session in lane["sessions"]]
    assert shown["clock"]["markets"] == []
