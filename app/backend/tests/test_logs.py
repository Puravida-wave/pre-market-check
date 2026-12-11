"""The area `logs` (desk/api/logs.py): the join (tests/join/) holds what the capture records of GET /logs, its file for an audit and
GET /logs/export, and these tests hold what was never recorded: the download goes out as a file of JSON lines, scrubbed of this
machine; a log that cannot be read is its part null with its sentence, never an empty one, and the export of it 409 `unreadable`; a run
nobody recorded a cost or a limit for is still an answer. The words of each row are their views' in desk/views, and held by the golden
answers."""
from __future__ import annotations

import json
from urllib.parse import quote

import pytest
from desk_support import JSON, done, not_a_day, refused, strings_in, wall_headers_on
from fastapi.testclient import TestClient
from logs_support import DESK, GUARD, LOGS, PRACTICE, RUNS, a_call, a_desk_line, a_run, logs, sentences, written

from desk.api import logs as logs_api
from desk.core.changes import reading
from desk.core.context import DeskContext
from desk.core.refusals import NOT_AN_ORDER
from desk.views.logs import export_rows

EXPORT = f"/api/logs/export?day={PRACTICE}"


# ---- GET /logs/export: a file to download ------------------------------------------------------------------------------------------
def test_the_export_is_a_file_of_json_lines_with_the_headers_of_a_download(client: TestClient, context: DeskContext) -> None:
    answer = client.get(EXPORT)
    assert answer.status_code == 200, answer.text[:300]
    assert answer.headers["content-type"] == "application/x-ndjson; charset=utf-8"
    assert answer.headers["content-disposition"] == f'attachment; filename="timeline-{PRACTICE}.jsonl"'
    assert answer.headers["content-length"] == str(len(answer.content))
    wall_headers_on(answer)
    lines = [json.loads(line) for line in answer.text.splitlines()]
    assert sorted(lines[0]) == ["day", "mode", "run", "written_at"]
    assert (lines[0]["day"], lines[0]["run"], lines[0]["mode"]) == (PRACTICE, None, context.mode)
    assert answer.text.endswith("\n")


def test_the_export_holds_the_timeline_of_logs_one_row_a_line_oldest_first(client: TestClient, context: DeskContext) -> None:
    written(context.root, GUARD, a_call(46, "python3 -m premarket run practice", tool="Bash"), a_call(47))
    rows = [json.loads(line) for line in client.get(EXPORT).text.splitlines()][1:]
    assert rows
    assert rows == logs(client)["timeline"]


def test_the_export_is_scrubbed_of_this_machine_as_every_answer_is(client: TestClient, context: DeskContext) -> None:
    here = f"{context.root}/inputs/practice/alerts_check.csv"
    written(context.root, GUARD, a_call(47, here))
    with reading(context):
        unscrubbed = export_rows(context.source, PRACTICE, context.log, context.mode)
    assert any(str(context.root) in text for text in strings_in(unscrubbed)), "the test needs a folder of this machine in the timeline"
    for path in (EXPORT, LOGS):
        answer = client.get(path)
        assert answer.status_code == 200, (path, answer.text[:300])
        assert str(context.root) not in answer.text, path
        assert "inputs/practice/alerts_check.csv" in answer.text, path


def test_an_export_line_that_does_not_fit_its_model_is_a_bug_and_no_file(client: TestClient, monkeypatch: pytest.MonkeyPatch,
                                                                         capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(logs_api, "export_rows", lambda _source, _day, _log, _mode: [{"day": "practice", "secret": "kept"}])
    answer = client.get(EXPORT)
    refused(answer, 500, "internal")
    assert "content-disposition" not in answer.headers
    assert "kept" not in answer.text
    assert "secret" in capsys.readouterr().err


@pytest.mark.parametrize(("day", "status", "code"), not_a_day("..%2Finputs"))
def test_the_export_of_a_day_that_is_not_one_is_a_refusal_and_no_file(client: TestClient, day: str, status: int, code: str) -> None:
    answer = client.get(f"/api/logs/export?day={day}")
    refused(answer, status, code)
    assert "content-disposition" not in answer.headers


def test_the_export_of_a_log_that_cannot_be_read_is_a_refusal_and_no_file(client: TestClient, context: DeskContext) -> None:
    (context.root / "runs" / GUARD).mkdir(parents=True)
    answer = client.get(EXPORT)
    assert GUARD in refused(answer, 409, "unreadable")
    assert "content-disposition" not in answer.headers


# ---- GET /logs ---------------------------------------------------------------------------------------------------------------------
def test_the_logs_are_json_with_the_walls_headers(client: TestClient) -> None:
    answer = client.get(LOGS)
    assert answer.status_code == 200
    assert answer.headers["content-type"] == JSON
    wall_headers_on(answer)
    assert answer.json()["problems"] == []


@pytest.mark.parametrize(("day", "status", "code"), not_a_day(""))
def test_a_day_that_is_not_one_is_refused(client: TestClient, day: str, status: int, code: str) -> None:
    refused(client.get(f"/api/logs?day={day}"), status, code)


def test_the_timeline_is_oldest_first_unless_the_newest_are_asked_first_and_each_row_keeps_its_number(client: TestClient,
                                                                                                      context: DeskContext) -> None:
    written(context.root, GUARD, a_call(46, "python3 -m premarket run practice", tool="Bash"), a_call(47))
    oldest = logs(client)
    assert len(oldest["timeline"]) >= 2, "the test needs rows to order"
    assert [row["n"] for row in oldest["timeline"]] == list(range(1, len(oldest["timeline"]) + 1))
    assert done(client.get(f"{LOGS}&order=oldest")) == oldest
    newest = done(client.get(f"{LOGS}&order=newest"))
    assert newest["timeline"] == oldest["timeline"][::-1]
    assert dict(newest, timeline=None) == dict(oldest, timeline=None)


@pytest.mark.parametrize("order", ["", "Newest", "latest", "newest,oldest", " newest", "oldest first"])
def test_an_order_that_is_neither_oldest_nor_newest_is_refused(client: TestClient, order: str) -> None:
    assert refused(client.get(f"{LOGS}&order={quote(order)}"), 400, "bad_order") == NOT_AN_ORDER


@pytest.mark.parametrize(("name", "part"), [(GUARD, "calls"), (DESK, "desk")])
def test_a_log_that_cannot_be_opened_is_null_with_its_sentence_and_the_other_parts_are_still_shown(client: TestClient, context: DeskContext,
                                                                                                    name: str, part: str) -> None:
    """The contract's GET /logs: a part that could not be read has its sentence in `problems`, never an empty part and never a refusal of
    the whole answer: one log that cannot be opened is no 409 `unreadable` for the parts that can."""
    other, other_part = (DESK, "desk") if part == "calls" else (GUARD, "calls")
    written(context.root, other, a_desk_line() if other == DESK else a_call(1))
    (context.root / "runs" / name).mkdir(parents=True)
    shown = logs(client)
    assert shown[part] is None
    assert [name in sentence for sentence in sentences(shown, part)] == [True]
    assert len(shown[other_part]["events"]) == 1
    assert shown["agent_runs"] == []
    assert [row["source"] for row in shown["timeline"] if row["source"] in ("calls", "desk")] == [other_part]


def test_a_log_of_runs_that_leads_nowhere_is_null_with_its_sentence_and_not_no_runs(client: TestClient, context: DeskContext) -> None:
    written(context.root, GUARD, a_call(1))
    (context.root / "runs" / RUNS).symlink_to(context.root / "nowhere")
    shown = logs(client)
    assert shown["agent_runs"] is None
    assert [RUNS in sentence for sentence in sentences(shown, "agent_runs")] == [True]
    assert shown["calls"]["read"] == 1
    assert [row["source"] for row in shown["timeline"] if row["source"] == "agents"] == []


def test_a_damaged_line_is_left_out_and_said_in_one_sentence(client: TestClient, context: DeskContext) -> None:
    said = {"ts": "2026-11-04T07:01:00Z", "actor": "Ana Ruiz", "kind": "note", "text": "left a note on London", "detail": None,
            "blocked": False, "day": PRACTICE}
    written(context.root, DESK, said, "not json", said)
    written(context.root, GUARD, a_call(1), "[1, 2]", a_call(2))
    shown = logs(client)
    assert (len(shown["desk"]["events"]), len(shown["calls"]["events"])) == (2, 2)
    assert [problem["part"] for problem in shown["problems"]] == ["calls", "desk"]


def test_a_line_nested_too_deep_to_parse_is_a_damaged_line_and_never_a_500(client: TestClient, context: DeskContext) -> None:
    deep = "[" * 100_000 + "]" * 100_000          # deeper than Python's JSON reader follows: it raises RecursionError, not ValueError
    said = {"ts": "2026-11-04T07:01:00Z", "actor": "Ana Ruiz", "kind": "note", "text": "left a note on London", "detail": None,
            "blocked": False, "day": PRACTICE}
    written(context.root, DESK, said, deep, said)
    written(context.root, GUARD, a_call(1), deep, a_call(2))
    shown = logs(client)
    assert (len(shown["desk"]["events"]), len(shown["calls"]["events"])) == (2, 2)
    assert [problem["part"] for problem in shown["problems"]] == ["calls", "desk"]


def test_a_desk_log_line_that_holds_only_some_of_its_keys_is_still_an_answer(client: TestClient, context: DeskContext) -> None:
    written(context.root, DESK, {"actor": "Ana"}, {"ts": "2026-11-04T07:00:00Z", "kind": "note", "text": "left a note", "blocked": "yes"})
    events = logs(client)["desk"]["events"]
    assert [(event["actor"], event["text"], event["blocked"]) for event in events] == [("Ana", None, False), (None, "left a note", False)]


def test_a_call_with_no_day_and_a_blocked_call_with_the_guards_reason(client: TestClient, context: DeskContext) -> None:
    reason = "Acknowledging an alert belongs to a person."
    written(context.root, GUARD, a_call(1, "curl example.com", tool="Bash", blocked=True, reason=reason, agent="prices-positions"),
            a_call(2, "*.md", tool="Glob"))
    calls = logs(client)["calls"]
    assert [(event["blocked"], event["detail"], event["day"]) for event in calls["events"]] == [(True, reason, None), (False, None, None)]
    assert (calls["read"], calls["blocked"], calls["truncated"]) == (2, 1, False)


def test_the_runs_of_the_day_carry_their_money_as_text_and_what_nobody_recorded_as_null(client: TestClient, context: DeskContext) -> None:
    lean = {"day": PRACTICE, "mode": "headless", "started_at": "2026-11-04T06:00:00Z", "outcome": "done"}
    written(context.root, RUNS, lean, a_run(started_at="2026-11-04T06:30:00Z", cost_usd=None, limits=None),
            a_run(started_at="2026-11-04T07:00:00Z", cost_usd="free", limits={"max_turns": 60, "max_minutes": 20, "max_budget_usd": True}),
            a_run(started_at="2026-11-04T08:00:00Z", cost_usd=0, limits={"max_turns": 60, "max_minutes": 20}), a_run(day="best_case"))
    runs = logs(client)["agent_runs"]
    assert [(run["cost_usd"], run["limits"]) for run in runs] == [
        (None, None), (None, None), (None, {"max_turns": 60, "max_minutes": 20, "max_budget_usd": None}),
        ("$0.00", {"max_turns": 60, "max_minutes": 20, "max_budget_usd": None})]
    assert (runs[0]["finished_at"], runs[0]["turns"], runs[0]["models"]) == (None, None, None)


def test_a_schedule_that_cannot_be_used_is_null_with_a_sentence_and_the_answer_is_still_whole(client: TestClient,
                                                                                              context: DeskContext) -> None:
    (context.root / "config" / "schedule.json").write_text("not json", encoding="utf-8")
    shown = logs(client)
    assert shown["schedule"] is None
    assert "schedule.json" in shown["schedule_problem"]
    assert shown["calls"]["read"] == 0


def test_a_window_that_begins_where_a_line_begins_keeps_that_whole_line(client: TestClient, context: DeskContext) -> None:
    """The guard's log is read from its last 512 KB. When those bytes begin exactly where a line begins, that first line is whole and is
    shown; only a line the window cuts is left out, and it is not damage."""
    size = 2048                                         # 256 lines of this size are 512 KB
    short = len(json.dumps(a_call(0, pad="")))         # a key the guard's log does not read, to make each line `size` bytes long
    lines = [json.dumps(a_call(minute % 60, pad="x" * (size - 1 - short))) for minute in range(257)]
    assert {len(line) + 1 for line in lines} == {size}
    written(context.root, GUARD, *lines)
    calls = logs(client)["calls"]
    assert (calls["bytes"], calls["limit_bytes"]) == (257 * size, 256 * size)
    assert (calls["read"], calls["truncated"]) == (256, True)
    assert logs(client)["problems"] == []


@pytest.mark.parametrize("amount", [float("nan"), float("inf"), float("-inf")])
def test_an_amount_that_is_not_a_finite_number_is_not_a_number_and_null(client: TestClient, context: DeskContext, amount: float) -> None:
    """JSON as Python writes it may hold NaN and Infinity: neither is an amount of money, so the cost and the budget are null, never
    "$nan" or "$inf"."""
    written(context.root, RUNS, a_run(cost_usd=amount, limits={"max_turns": 60, "max_minutes": 20, "max_budget_usd": amount}))
    run = logs(client)["agent_runs"][0]
    assert (run["cost_usd"], run["limits"]["max_budget_usd"]) == (None, None)


@pytest.mark.parametrize(("duration", "minutes", "words"), [(540.0, 20, ("9 min", "20 min")), (75, 1.5, ("1 min 15 s", "1 min 30 s")),
                                                            (None, None, (None, None))])
def test_a_runs_time_and_its_limit_are_in_the_same_words(client: TestClient, context: DeskContext, duration: float | None,
                                                         minutes: float | None, words: tuple[str | None, str | None]) -> None:
    """The record holds the time in seconds and the limit in minutes: the answer says both as the engine says a time, so the page puts
    one beside the other and works out nothing. A run with no time or no limits on record has neither."""
    limits = None if minutes is None else {"max_turns": 60, "max_minutes": minutes, "max_budget_usd": 3.0}
    written(context.root, RUNS, a_run(duration_s=duration, limits=limits))
    run = logs(client)["agent_runs"][0]
    assert (run["time_used"], run["time_allowed"]) == words
    assert (run["duration_s"], (run["limits"] or {}).get("max_minutes")) == (duration, minutes)
