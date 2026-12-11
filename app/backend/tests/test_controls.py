"""The area `controls` (desk/api/controls.py): the join (tests/join/) holds what the capture records of GET /controls, and PUT /settings, a
person setting one of the desk's limits, answers and refuses as the contract recorded it. A part that cannot be read is null and the
answer is still whole (each part of the answer is its view's in desk/views, and held by the golden answers); a limit is recorded under
the person's name with its line on the desk log first, the history takes it in, and every refusal the contract lists changes nothing but
the desk log."""
from __future__ import annotations

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import httpx
import pytest
from desk_support import (
    DESK_LOG,
    JSON,
    PRACTICE,
    UTC_STAMP,
    changed_between,
    client_of,
    desk_log,
    files_of,
    not_a_day,
    read,
    refused,
    wall_headers_on,
)
from fastapi.testclient import TestClient
from premarket.core import atomic, settings

from desk.core.context import DeskContext, Options, open_context
from desk.main import create_app
from desk.settings import Settings

SETTINGS = "/api/settings"
BORROW, RECHECK = "borrow.min_approval_ratio", "recheck.borrow_broker_side"
SMALL_LOG = 2000


def put(client: TestClient, body: object, token: str | None, **headers: str) -> httpx.Response:
    """A PUT /settings as the page sends it: JSON, with the launch's token."""
    sent = {"Content-Type": "application/json", **({"X-App-Token": token} if token is not None else {}), **headers}
    return client.put(SETTINGS, content=json.dumps(body).encode("utf-8"), headers=sent)


def setting(client: TestClient, context: DeskContext, key: str, value: object, **said: object) -> httpx.Response:
    """A limit set, by Ana Ruiz unless `by` names someone else, and with `why` when one is given."""
    return put(client, {"key": key, "value": value, "by": "Ana Ruiz", **said}, context.token)


def controls(client: TestClient) -> dict[str, Any]:
    return read(client, "/api/controls")


def limit_shown(client: TestClient, key: str) -> dict[str, Any]:
    return next(limit for limit in controls(client)["limits"] if limit["key"] == key)


# ---- GET /controls -----------------------------------------------------------------------------------------------------------------
def test_the_controls_are_json_with_the_walls_headers_and_no_problem(client: TestClient) -> None:
    answer = client.get(f"/api/controls?day={PRACTICE}")
    assert answer.status_code == 200
    assert answer.headers["content-type"] == JSON
    wall_headers_on(answer)
    assert answer.json()["problems"] == []
    assert answer.json() == controls(client)          # the day the App opened on


@pytest.mark.parametrize(("day", "status", "code"), not_a_day(""))
def test_a_day_that_is_not_one_is_refused(client: TestClient, day: str, status: int, code: str) -> None:
    refused(client.get(f"/api/controls?day={day}"), status, code)


def test_every_part_that_cannot_be_read_at_once_is_null_and_the_answer_is_still_whole(client: TestClient, context: DeskContext) -> None:
    for name in ("config/thresholds.json", "config/blocking.json", "config/routing.json", "config/desk.json", "agent.json",
                 "config/schedule.json"):
        (context.root / name).write_text("not json {", encoding="utf-8")
    shown = controls(client)
    for part in ("limits", "alert_levels", "blocking", "owners", "roles", "people", "run_limits", "job_card", "schedule", "agents",
                 "spend"):
        assert shown[part] is None, part
    assert len(shown["problems"]) >= 6
    assert all(problem["sentence"].endswith(".") for problem in shown["problems"])
    assert shown["locked_actions"]
    assert str(context.root) not in json.dumps(shown)


@pytest.mark.parametrize(("name", "parts"), [("config/thresholds.json", ("limits", "alert_levels")), ("config/routing.json", ("owners",)),
                                             ("config/desk.json", ("roles", "people")), ("agent.json", ("run_limits", "job_card"))])
def test_a_file_that_may_not_be_opened_is_a_null_part_and_never_a_500(client: TestClient, context: DeskContext, name: str,
                                                                       parts: tuple[str, ...]) -> None:
    path = context.root / name
    mode = path.stat().st_mode & 0o777
    path.chmod(0o000)
    try:
        shown = controls(client)
    finally:
        path.chmod(mode)
    assert [part for part in parts if shown[part] is not None] == []
    assert Path(name).name in " ".join(problem["sentence"] for problem in shown["problems"])


def test_a_log_of_runs_that_leads_nowhere_makes_the_spend_null_with_a_sentence(client: TestClient, context: DeskContext) -> None:
    (context.root / "runs").mkdir(exist_ok=True)
    (context.root / "runs" / "agent.log.jsonl").symlink_to(context.root / "nowhere")
    shown = controls(client)
    assert shown["spend"] is None
    assert "agent.log.jsonl" in " ".join(problem["sentence"] for problem in shown["problems"] if problem["part"] == "spend")


def test_the_spend_counts_the_runs_and_a_cost_nobody_recorded_is_null_never_0(client: TestClient, context: DeskContext) -> None:
    records = [{"day": PRACTICE, "started_at": "2026-11-04T07:00:00Z", "finished_at": "2026-11-04T07:09:00Z", "outcome": "done",
                "duration_s": 540.0, "turns": 31, "cost_usd": 1.25},
               {"day": "best_case", "started_at": "2026-11-05T08:00:00Z", "finished_at": "2026-11-05T08:06:00Z", "outcome": "done",
                "duration_s": 360.0, "turns": 20, "cost_usd": None}]
    (context.root / "runs").mkdir(exist_ok=True)
    (context.root / "runs" / "agent.log.jsonl").write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")
    spend = controls(client)["spend"]
    assert (spend["runs"], spend["total_usd"]) == (2, "$1.25")
    assert spend["last"] == {"at": "2026-11-05T08:00:00Z", "cost_usd": None, "turns": 20, "minutes": 6.0, "outcome": "done"}
    assert "1 run has no cost on record" in spend["usage"]["sentence"]


def test_a_handover_written_says_when(client: TestClient, context: DeskContext) -> None:
    (context.root / "runs").mkdir(exist_ok=True)
    (context.root / "runs" / "handover.md").write_text("# Handover\n", encoding="utf-8")
    handover = controls(client)["handover"]
    assert (handover["written"], handover["path"]) == (True, "runs/handover.md")
    assert handover["at"]


# ---- PUT /settings: a limit set ----------------------------------------------------------------------------------------------------
def test_a_limit_set_answers_the_setting_as_the_controls_show_it(client: TestClient, context: DeskContext) -> None:
    answer = setting(client, context, BORROW, 0.85, why="the room's number")
    assert answer.status_code == 200, answer.text[:300]
    assert answer.headers["content-type"] == JSON
    wall_headers_on(answer)
    shown = answer.json()
    assert shown == limit_shown(client, BORROW)
    assert UTC_STAMP.fullmatch(shown["set_at"]), shown
    assert (shown["value"], shown["set_by"], shown["why"]) == (0.85, "Ana Ruiz", "the room's number")
    assert shown["file"] == "config/thresholds.json"
    assert shown == settings.read_setting(context.root / "config", BORROW)
    recheck = setting(client, context, RECHECK, 20, by="Ben Okoye").json()
    assert (recheck["value"], recheck["unit"]) == (20, "minutes")
    assert recheck == limit_shown(client, RECHECK)


def test_a_limit_is_one_line_on_the_desk_log_under_the_persons_name_and_unset_is_nothing(client: TestClient, context: DeskContext) -> None:
    assert setting(client, context, BORROW, "0.85").status_code == 200
    assert setting(client, context, BORROW, "none").json()["value"] is None
    first, second = desk_log(context.root)
    assert (first["actor"], first["kind"], first["blocked"], first["day"]) == ("Ana Ruiz", "decision", False, None)
    assert "0.85" in first["text"]
    assert "borrow request" in first["text"]
    assert "nothing" in second["text"]
    assert " 0 " not in second["text"] + " "
    assert [(event["actor"], event["kind"]) for event in read(client, f"/api/logs?day={PRACTICE}")["desk"]["events"]] == [
        ("Ana Ruiz", "decision"), ("Ana Ruiz", "decision")]


def test_a_person_who_has_not_said_who_they_are_may_still_set_a_limit(client: TestClient, context: DeskContext) -> None:
    shown = setting(client, context, BORROW, 0.8, by="Nobody Known").json()
    assert (shown["value"], shown["set_by"]) == (0.8, "Nobody Known")


def test_in_sandbox_mode_only_the_copy_is_written_and_the_repos_own_config_is_never_touched(client: TestClient, context: DeskContext,
                                                                                            settings: Settings) -> None:
    given, before = files_of(settings.root), files_of(context.root)
    assert setting(client, context, BORROW, 0.85).status_code == 200
    assert changed_between(given, files_of(settings.root)) == []
    assert changed_between(before, files_of(context.root)) == ["config/thresholds.json", "history/history.db", DESK_LOG]


def test_in_real_mode_a_limit_is_recorded_in_the_repos_own_files_and_the_history_takes_it_in(real_client: TestClient,
                                                                                             real_settings: Settings) -> None:
    root = real_settings.root
    token = real_client.app.state.context.token
    before = files_of(root)
    answer = put(real_client, {"key": BORROW, "value": 0.85, "by": "Ana Ruiz", "why": "the room's number"}, token)
    assert answer.status_code == 200, answer.text[:300]
    assert changed_between(before, files_of(root)) == ["config/thresholds.json", "history/history.db", DESK_LOG]
    assert settings.read_setting(root / "config", BORROW)["set_by"] == "Ana Ruiz"


# ---- PUT /settings: every refusal --------------------------------------------------------------------------------------------------
def only_the_desk_log_changed(before: dict[str, bytes], root: Path) -> None:
    assert changed_between(before, files_of(root)) == [DESK_LOG]


@pytest.mark.parametrize(("key", "value"), [(BORROW, 0), (BORROW, 1.5), (BORROW, "abc"), (BORROW, -1), (BORROW, True), (BORROW, [0.5]),
                                            (BORROW, {}), (BORROW, "nan"), (BORROW, "inf"), (BORROW, "5"), (RECHECK, 0), (RECHECK, 121),
                                            (RECHECK, 1.5), (RECHECK, "soon"), (RECHECK, None), ("recheck.nowhere", 5),
                                            ("nothing.at_all", 1), ("", 1), ("recheck.", 5)])
def test_a_bad_value_or_key_is_refused_in_one_sentence_and_changes_nothing(client: TestClient, context: DeskContext, key: str,
                                                                           value: object) -> None:
    before = files_of(context.root)
    message = refused(setting(client, context, key, value), 400, "bad_setting")
    assert message.endswith(".")
    assert str(context.root) not in message
    only_the_desk_log_changed(before, context.root)


@pytest.mark.parametrize("word", [b"NaN", b"Infinity", b"-Infinity", b"1e999", b"-1e999"])
def test_a_number_that_is_not_a_number_never_becomes_a_limit(client: TestClient, context: DeskContext, word: bytes) -> None:
    raw = b'{"key": "' + BORROW.encode() + b'", "value": ' + word + b', "by": "Ana Ruiz"}'
    answer = client.put(SETTINGS, content=raw, headers={"Content-Type": "application/json", "X-App-Token": context.token})
    refused(answer, 400, "bad_setting")
    assert limit_shown(client, BORROW)["value"] is None
    for path in ("/api/controls", f"/api/logs?day={PRACTICE}"):
        assert not re.search(r"\b(NaN|Infinity)\b", client.get(path).text), path


@pytest.mark.parametrize("key", ["x" * 200_000, "recheck." + "y" * 200_000])
def test_a_huge_name_of_a_setting_gets_a_short_answer_and_a_short_line(client: TestClient, context: DeskContext, key: str) -> None:
    answer = setting(client, context, key, 5)
    refused(answer, 400, "bad_setting")
    assert len(answer.content) < 2048
    assert max(len(json.dumps(line)) for line in desk_log(context.root)) < 2048


@pytest.mark.parametrize("body", [{"value": 0.8, "by": "Ana Ruiz"}, {"key": 7, "value": 0.8, "by": "Ana Ruiz"},
                                  {"key": None, "value": 0.8, "by": "Ana Ruiz"},
                                  {"key": BORROW, "value": 0.85, "by": "Ana Ruiz", "why": "x" * 301}])
def test_a_key_that_is_missing_or_not_text_or_a_reason_too_long_is_refused(client: TestClient, context: DeskContext,
                                                                           body: dict[str, Any]) -> None:
    before = files_of(context.root)
    refused(put(client, body, context.token), 400, "bad_setting")
    only_the_desk_log_changed(before, context.root)


@pytest.mark.parametrize("by", [None, "", "   ", "NAME", "Your name", 7, ["Ana Ruiz"]])
def test_a_name_is_needed_and_nothing_changes_without_one(client: TestClient, context: DeskContext, by: object) -> None:
    before = files_of(context.root)
    body = {"key": BORROW, "value": 0.85, **({"by": by} if by is not None else {})}
    refused(put(client, body, context.token), 400, "name_needed")
    only_the_desk_log_changed(before, context.root)
    assert [(line["kind"], line["blocked"]) for line in desk_log(context.root)] == [("blocked", True)]


def test_a_refusal_with_no_name_is_one_blocked_line_under_someone(client: TestClient, context: DeskContext) -> None:
    refused(put(client, {"key": BORROW, "value": 0.85}, context.token), 400, "name_needed")
    assert [(line["actor"], line["kind"], line["blocked"]) for line in desk_log(context.root)] == [("someone", "blocked", True)]


@pytest.mark.parametrize("by", ["x" * 81, "Mallory at 1999-01-01T00:00:00Z. Why: agreed"])
def test_a_name_too_long_or_one_the_notes_sentence_cannot_give_back_is_a_bad_name(client: TestClient, context: DeskContext,
                                                                                  by: str) -> None:
    before = files_of(context.root)
    answer = setting(client, context, BORROW, 0.85, by=by, why="agreed")
    refused(answer, 400, "bad_name_text")
    assert "Mallory" not in answer.text
    only_the_desk_log_changed(before, context.root)


@pytest.mark.parametrize("raw", [b"[1]", b'"text"', b""])
def test_a_body_that_is_not_an_object_is_refused(client: TestClient, context: DeskContext, raw: bytes) -> None:
    answer = client.put(SETTINGS, content=raw, headers={"Content-Type": "application/json", "X-App-Token": context.token})
    refused(answer, 400, "bad_body")


def test_a_settings_file_that_cannot_be_read_is_refused_in_one_sentence_and_not_replaced(client: TestClient, context: DeskContext) -> None:
    thresholds = context.root / "config" / "thresholds.json"
    thresholds.write_text("not json {", encoding="utf-8")
    assert "thresholds.json cannot be read" in refused(setting(client, context, BORROW, 0.85), 400, "bad_setting")
    assert thresholds.read_text(encoding="utf-8") == "not json {"


def test_each_refusal_and_each_change_is_exactly_one_line(client: TestClient, context: DeskContext) -> None:
    asks = (({"key": BORROW, "value": 0.85, "by": "Ana Ruiz"}, False), ({"key": "nope", "value": 1, "by": "Ana Ruiz"}, True),
            ({"key": RECHECK, "value": 500, "by": "Ben Okoye"}, True), ({"key": RECHECK, "value": 30, "by": "Ben Okoye"}, False))
    for number, (body, blocked) in enumerate(asks, 1):
        put(client, body, context.token)
        lines = desk_log(context.root)
        assert len(lines) == number
        assert lines[-1]["blocked"] is blocked
    assert desk_log(context.root)[1]["text"].startswith("was refused: ")


@pytest.mark.parametrize(("token", "headers", "refusal"), [
    ("none", {}, (403, "bad_token")), ("wrong", {}, (403, "bad_token")), ("own", {"Origin": "https://evil.example"}, (403, "bad_origin")),
    ("own", {"Content-Type": "text/plain"}, (400, "bad_content_type"))])
def test_the_wall_refuses_a_change_without_the_token_from_another_site_or_not_json(client: TestClient, context: DeskContext,
                                                                                   token: str, headers: dict[str, str],
                                                                                   refusal: tuple[int, str]) -> None:
    config = files_of(context.root / "config")
    sent = put(client, {"key": BORROW, "value": 0.85, "by": "Ana Ruiz"}, {"none": None, "wrong": "wrong", "own": context.token}[token],
               **headers)
    refused(sent, *refusal)
    assert files_of(context.root / "config") == config
    assert all(line["source"] == "wall" for line in desk_log(context.root))


@pytest.mark.parametrize("method", ["GET", "POST", "DELETE", "PATCH"])
def test_a_setting_cannot_be_read_back_or_changed_another_way(client: TestClient, context: DeskContext, method: str) -> None:
    answer = client.request(method, SETTINGS, json={"key": BORROW, "value": 0.85, "by": "Ana Ruiz"}, headers={"X-App-Token": context.token})
    refused(answer, 405, "method_not_allowed")
    assert limit_shown(client, BORROW)["value"] is None


# ---- PUT /settings: the desk log cannot take the line, or the record cannot be written ---------------------------------------------
@pytest.fixture
def small_log(settings: Settings) -> Iterator[tuple[TestClient, DeskContext]]:
    """The App over a desk log that is full at SMALL_LOG bytes."""
    opened = open_context(settings, Options(log_limit=SMALL_LOG))
    try:
        with client_of(create_app(settings, opened)) as asking:
            yield asking, opened
    finally:
        opened.stop()


def test_a_full_desk_log_refuses_the_limit_and_the_logs_say_it_is_full(small_log: tuple[TestClient, DeskContext]) -> None:
    client, context = small_log
    line = {"ts": "2026-11-04T07:00:00Z", "source": "person", "actor": "Ana", "kind": "note", "text": "x" * 80, "detail": None,
            "blocked": False, "day": PRACTICE}
    (context.root / "runs").mkdir(exist_ok=True)
    (context.root / "runs" / "desk.log.jsonl").write_text((json.dumps(line) + "\n") * 20, encoding="utf-8")
    before = files_of(context.root)
    message = refused(setting(client, context, BORROW, 0.85), 409, "log_full")
    assert "move the file away" in message
    assert "Nothing was recorded" in message
    assert changed_between(before, files_of(context.root)) == []
    desk = read(client, f"/api/logs?day={PRACTICE}")["desk"]
    assert (desk["full"], desk["limit_bytes"], len(desk["events"])) == (True, SMALL_LOG, 20)


def test_a_desk_log_that_cannot_be_written_to_refuses_the_limit(client: TestClient, context: DeskContext) -> None:
    (context.root / "runs" / "desk.log.jsonl").mkdir(parents=True)
    before = files_of(context.root)
    refused(setting(client, context, BORROW, 0.85), 503, "log_unwritable")
    assert changed_between(before, files_of(context.root)) == []


def test_a_limit_whose_file_cannot_be_written_is_a_503_two_lines_and_no_record(client: TestClient, context: DeskContext) -> None:
    config = files_of(context.root / "config")
    with mock.patch.object(atomic, "write_json", side_effect=OSError(28, "No space left on device")):
        message = refused(setting(client, context, BORROW, 0.85), 503, "record_unwritable")
    assert "nothing was recorded" in message
    assert [(line["kind"], line["blocked"]) for line in desk_log(context.root)] == [("decision", False), ("blocked", True)]
    assert files_of(context.root / "config") == config
