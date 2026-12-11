"""The desk log and the record, in order, as every change of the App makes them: the line first, the record second, nothing put back,
and a line never says a thing was decided that was refused. Every check that can refuse a change is made before the line is written;
after it only the disk can fail. A request refused before its route even runs is one the wall counted: the first of each kind is a line
at once, no more than one an hour after, and a count the disk could not take is kept until it can (tests/test_desk_log_wall.py holds the
hour and the stop).

Each is asked of the App's endpoints. A log whose disk fails and a program that dies between the line and the record are asked of a change
the App makes, with the one writer of every record (premarket/core/recording.py `Recording.write`) or the desk log's own write made to fail
in
this test's process."""
from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from deciding_support import ANALYST, DRAFT, TRADER, change, morning_to_decide, save_the_desk, what_changed
from desk_support import PRACTICE, changed_between, client_of, desk_log, files_of, refused
from fastapi import FastAPI
from fastapi.testclient import TestClient
from premarket.core.recording import Recording
from premarket.sdk import Desk

from desk.core.context import DeskContext

DRAFTS, BOARD = "/api/drafts/decision", "/api/board/decision"
WALL = {"Host": "evil.example"}           # a request the wall refuses (bad_host) before any route runs
APPROVED = f"approved {DRAFT}. Nothing was sent."


def kinds(context: DeskContext) -> list[tuple[str, bool]]:
    return [(line["kind"], line["blocked"]) for line in desk_log(context.root)]


def the_disk_is_full(*_: object) -> None:
    raise OSError(28, "No space left on device")


@pytest.fixture
def draft(client: TestClient, context: DeskContext) -> dict[str, Any]:
    """A morning to decide on, with the desk's people saved: its draft as the morning shows it, digest and all."""
    save_the_desk(context.root)
    morning_to_decide(context)
    answer = client.get(f"/api/morning?day={PRACTICE}")
    assert answer.status_code == 200, answer.text[:300]
    found: dict[str, Any] = answer.json()["decide"]["drafts"][0]
    return found


def approve(client: TestClient, context: DeskContext, draft: dict[str, Any]) -> httpx.Response:
    return change(client, context, "POST", DRAFTS, {"day": PRACTICE, "draft": draft["name"], "decision": "approved", "by": ANALYST,
                                                    "sha256": draft["sha256"]})


def hold_a_market(client: TestClient, context: DeskContext) -> httpx.Response:
    """The trader holds the first market of the board that has something to decide, as they read it."""
    market = next(market for market in client.get(f"/api/board?day={PRACTICE}").json()["markets"] if market["decidable"])
    return change(client, context, "POST", BOARD,
                  {"day": PRACTICE, "market": market["mic"], "decision": "hold", "by": TRADER, "digest": market["digest"]})


def send_raw(client: TestClient, context: DeskContext, raw: bytes) -> httpx.Response:
    """A POST /notes whose body is these bytes, sent as JSON with the launch's token."""
    return client.post("/api/notes", content=raw, headers={"Content-Type": "application/json", "X-App-Token": context.token})


# ---- the line, then the record -------------------------------------------------------------------------------------------------------
def test_the_line_is_on_file_when_the_record_is_written_and_not_before(client: TestClient, context: DeskContext, draft: dict[str, Any],
                                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    seen, write = [], Recording.write

    def look_then_write(record: Recording) -> None:
        seen.append(([line["text"] for line in desk_log(context.root)], record.path.exists()))
        write(record)

    monkeypatch.setattr(Recording, "write", look_then_write)
    assert desk_log(context.root) == []
    assert approve(client, context, draft).status_code == 200
    assert seen == [([APPROVED], False)]
    assert [(line["actor"], line["blocked"], line["day"]) for line in desk_log(context.root)] == [(ANALYST, False, PRACTICE)]


def test_a_line_that_cannot_be_written_stops_the_change_before_the_record_is_made(client: TestClient, context: DeskContext,
                                                                                   draft: dict[str, Any],
                                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(context.store, "write", the_disk_is_full)
    before = files_of(context.root)
    refused(approve(client, context, draft), 503, "log_unwritable")
    assert changed_between(before, files_of(context.root)) == []


def test_a_record_that_cannot_be_written_leaves_a_second_line_that_says_so(client: TestClient, context: DeskContext,
                                                                           draft: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    def fails(_: Recording) -> None:
        raise OSError("the disk is full")

    monkeypatch.setattr(Recording, "write", fails)
    refused(approve(client, context, draft), 503, "record_unwritable")
    first, second = desk_log(context.root)
    assert (first["blocked"], first["kind"]) == (False, "decision")
    assert (second["blocked"], second["kind"], second["actor"], second["day"]) == (True, "blocked", ANALYST, PRACTICE)
    assert "could not be recorded" in second["text"]
    assert "disk is full" not in json.dumps(second)         # the reason of the disk is the terminal's, not the log's


def test_a_program_that_dies_between_the_line_and_the_record_leaves_a_line_and_no_record(app: FastAPI, context: DeskContext,
                                                                                          draft: dict[str, Any],
                                                                                          monkeypatch: pytest.MonkeyPatch) -> None:
    def dies(_: Recording) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(Recording, "write", dies)
    dying = client_of(app)          # a client with no lifespan of its own: the program it asks dies with this one request
    with pytest.raises(KeyboardInterrupt):
        approve(dying, context, draft)
    assert kinds(context) == [("decision", False)]
    assert not (context.root / "runs" / PRACTICE / "approvals.json").exists()


# ---- the wall counts when the disk fails ---------------------------------------------------------------------------------------------
def test_the_refusals_counted_while_the_log_could_not_be_written_are_said_when_it_can(client: TestClient, context: DeskContext,
                                                                                      monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(context.store, "write", the_disk_is_full)
    for _ in range(3):
        refused(client.get("/api/meta", headers=WALL), 403, "bad_host")      # no answer is lost to the disk: it only counts
    monkeypatch.undo()
    refused(client.get("/api/meta", headers=WALL), 403, "bad_host")
    lines = desk_log(context.root)
    assert len(lines) == 1, lines
    assert "refused 4 requests" in lines[0]["text"]


# ---- what the line says --------------------------------------------------------------------------------------------------------------
@pytest.mark.usefixtures("draft")
def test_a_word_on_an_item_that_is_not_an_explanation_is_one_blocked_line_and_no_decision_line(client: TestClient,
                                                                                               context: DeskContext) -> None:
    before = files_of(context.root)
    body = {"day": PRACTICE, "item_id": "9:Nothing", "decision": "confirmed", "by": ANALYST, "digest": "0" * 64}
    refused(change(client, context, "POST", "/api/explanations/decision", body), 404, "not_explained")
    assert kinds(context) == [("blocked", True)]
    assert what_changed(context.root, before) == []


def test_decisions_on_a_record_that_cannot_be_read_are_one_blocked_line_and_leave_the_file_as_it_is(client: TestClient,
                                                                                                    context: DeskContext,
                                                                                                    draft: dict[str, Any]) -> None:
    (context.root / "runs" / PRACTICE / "approvals.json").write_text('[{"draft": "Broker.md"', encoding="utf-8")
    before = files_of(context.root)
    refused(approve(client, context, draft), 409, "approvals_unreadable")
    assert kinds(context) == [("blocked", True)]
    assert what_changed(context.root, before) == []


def test_a_record_that_cannot_be_written_is_a_503_two_lines_and_no_record(client: TestClient, context: DeskContext,
                                                                          draft: dict[str, Any]) -> None:
    approvals = context.root / "runs" / PRACTICE / "approvals.json"
    approvals.mkdir()                                       # a folder where the record should be: the write fails
    assert "nothing was recorded" in refused(approve(client, context, draft), 503, "record_unwritable")
    assert kinds(context) == [("decision", False), ("blocked", True)]
    assert approvals.is_dir()
    assert list(approvals.iterdir()) == []
    assert Desk(context.root).waiting(PRACTICE).drafts == (draft["name"],)


def test_a_record_that_cannot_be_written_when_the_second_line_cannot_be_either_does_not_say_the_log_says_so(
        client: TestClient, context: DeskContext, draft: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    (context.root / "runs" / PRACTICE / "approvals.json").mkdir()
    written, write = [], context.store.write              # the desk log's own write, which the second line fails in

    def only_the_first_line(lines: list[dict[str, Any]]) -> None:
        written.append(lines)
        if len(written) > 1 and lines:
            the_disk_is_full()
        write(lines)

    monkeypatch.setattr(context.store, "write", only_the_first_line)
    message = refused(approve(client, context, draft), 503, "record_unwritable")
    assert len([lines for lines in written if lines]) == 2
    assert kinds(context) == [("decision", False)]          # the second line is not there
    assert "nothing was recorded" in message
    assert "The desk log says so" not in message
    assert "could not say so" in message


@pytest.mark.usefixtures("draft")
def test_hold_or_trade_whose_record_cannot_be_written_says_so_in_a_second_line(client: TestClient, context: DeskContext) -> None:
    (context.root / "runs" / PRACTICE / "board_decisions.json").mkdir()
    refused(hold_a_market(client, context), 503, "record_unwritable")
    assert kinds(context) == [("decision", False), ("blocked", True)]


@pytest.mark.usefixtures("draft")
def test_a_decision_on_a_board_decisions_file_that_cannot_be_read_is_refused_and_the_file_stays(client: TestClient,
                                                                                                context: DeskContext) -> None:
    (context.root / "runs" / PRACTICE / "board_decisions.json").write_text('[{"market": "XLON"', encoding="utf-8")
    before = files_of(context.root)
    refused(hold_a_market(client, context), 409, "decisions_unreadable")
    assert kinds(context) == [("blocked", True)]
    assert what_changed(context.root, before) == []


def test_a_people_file_that_cannot_be_read_is_not_nobody_and_nobody_is_saved_over_it(client: TestClient, context: DeskContext) -> None:
    save_the_desk(context.root)
    path = context.root / "config" / "people.json"
    text = path.read_text(encoding="utf-8")
    path.write_text(text[:len(text) // 2], encoding="utf-8")       # the end of the file is gone
    before = files_of(context.root)
    body = {"name": "Zoe Analyst", "role": "aomc_analyst", "by": "Zoe Analyst"}
    refused(change(client, context, "PUT", "/api/desk", body), 409, "desk_unreadable")      # the request was not wrong: the file is
    assert kinds(context) == [("blocked", True)]
    assert what_changed(context.root, before) == []
    assert path.read_text(encoding="utf-8") == text[:len(text) // 2]


# ---- every refusal leaves its line ---------------------------------------------------------------------------------------------------
def test_a_body_that_is_not_json_is_a_line(client: TestClient, context: DeskContext) -> None:
    refused(send_raw(client, context, b"{not json"), 400, "bad_json")
    lines = desk_log(context.root)
    assert [(line["kind"], line["blocked"]) for line in lines] == [("blocked", True)]
    assert "bad_json" in lines[0]["text"]


def test_a_body_that_is_too_big_is_a_line(client: TestClient, context: DeskContext) -> None:
    refused(send_raw(client, context, b"x" * (1024 * 1024 + 1)), 400, "body_too_big")
    lines = desk_log(context.root)
    assert [line["blocked"] for line in lines] == [True]
    assert "body_too_big" in lines[0]["text"]


def test_a_second_refusal_of_the_same_kind_inside_the_minute_is_counted_and_not_written(client: TestClient, context: DeskContext) -> None:
    send_raw(client, context, b"{not json")
    before = len(desk_log(context.root))
    answer = send_raw(client, context, b"{still not")
    assert (answer.status_code, desk_log(context.root)[before:]) == (400, [])
