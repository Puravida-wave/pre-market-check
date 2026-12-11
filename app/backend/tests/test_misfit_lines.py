"""A line of a log that is JSON and does not fit its model is a line that cannot be read (docs/dashboard/contract.md, GET /logs): it is left
out, counted in the sentence that says how many lines were left out, exactly as a line that is not JSON is, and it is never a 500. Each log
is held where it is read (desk/sources/logs.py) and every answer that shows it says so: GET /logs, GET /agents, GET /controls (the spend),
GET /terminal (its history).

The desk log is held against `DeskEvent`, the runs of the agents against `AgentRunRecord` (with `AgentRunLimits`), the lines of the
Terminal against `TypedLine`, the scheduler's log against `ScheduleRunOnRecord`. A line of the guard's log is told by the workshop app's own
`told`, which makes a call out of any object, so a call of the guard cannot misfit: a time it has not got is no time, and the time of a
row is never a reason for a 500. The App's own rule, on purpose: a line is shown only when it fits, and a value of the wrong kind in a log
is a line that cannot be read."""
from __future__ import annotations

from typing import Any

import pytest
from desk_support import read, refused
from fastapi.testclient import TestClient
from logs_support import DESK, GUARD, PRACTICE, RUNS, SCHEDULE, a_call, a_desk_line, a_run, logs, sentences, written

from desk.core.context import DeskContext

AGENTS = f"/api/agents?day={PRACTICE}"
CONTROLS = "/api/controls"
ONE_DESK_LINE = "1 line of the desk log (desk.log.jsonl) could not be read as a record, so it is left out."
ONE_RUN = "1 line of the log of the agents' runs (agent.log.jsonl) could not be read as a run, so it is left out."


def times(shown: dict[str, Any], source: str) -> list[str | None]:
    """The `at` of the rows of the timeline that come from one source, in the order of the timeline."""
    return [row["at"] for row in shown["timeline"] if row["source"] == source]


# ---- the desk log ------------------------------------------------------------------------------------------------------------------
def test_a_desk_log_line_whose_time_is_a_number_is_left_out_and_counted(client: TestClient, context: DeskContext) -> None:
    written(context.root, DESK, a_desk_line(ts=1), a_desk_line())
    shown = logs(client)
    assert [event["ts"] for event in shown["desk"]["events"]] == [a_desk_line()["ts"]]
    assert [row["at"] for row in shown["timeline"] if row["source"] == "desk"] == [a_desk_line()["ts"]]
    assert sentences(shown, "desk") == [ONE_DESK_LINE]


@pytest.mark.parametrize("odd", [{"actor": 5}, {"kind": ["note"]}, {"text": 7}, {"detail": 1.5}, {"day": 3}, {"actor": {"name": "Ana"}}])
def test_a_desk_log_line_with_a_value_of_the_wrong_kind_is_left_out_and_counted(client: TestClient, context: DeskContext,
                                                                                odd: dict[str, Any]) -> None:
    written(context.root, DESK, a_desk_line(**odd), "not json", a_desk_line())
    shown = logs(client)
    assert len(shown["desk"]["events"]) == 1
    assert sentences(shown, "desk") == ["2 lines of the desk log (desk.log.jsonl) could not be read as a record, so they are left out."]


def test_a_desk_log_line_with_no_time_is_never_a_500_and_comes_first_in_the_timeline(client: TestClient, context: DeskContext) -> None:
    gone = {key: value for key, value in a_desk_line().items() if key != "ts"}
    written(context.root, DESK, a_desk_line(), dict(gone, ts=None), gone)
    shown = logs(client)
    assert [event["ts"] for event in shown["desk"]["events"]] == [a_desk_line()["ts"], None, None]
    assert shown["problems"] == []
    assert times(shown, "desk") == [None, None, a_desk_line()["ts"]]
    assert [row["n"] for row in shown["timeline"]] == list(range(1, len(shown["timeline"]) + 1))


# ---- the guard's log ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("silent", [{"ts": None}, {"ts": 1}, {"ts": "soon"}, {"ts": ["2026-11-04T07:01:00Z"]}])
def test_a_call_of_the_guard_with_no_time_is_shown_with_no_time_and_is_never_a_500(client: TestClient, context: DeskContext,
                                                                                   silent: dict[str, Any]) -> None:
    named = "runs/practice/evidence.json"        # a call of the day: it names the day, so the timeline has it
    gone = {key: value for key, value in a_call(2, named).items() if key != "ts"}
    written(context.root, GUARD, a_call(1, named), dict(gone, **silent), gone)
    shown = logs(client)
    assert [event["ts"] for event in shown["calls"]["events"]] == [a_call(1)["ts"], None, None]
    assert shown["problems"] == []
    calls = [row["at"] for row in shown["timeline"] if row["source"] == "calls"]
    assert calls == [None, None, a_call(1)["ts"]]


# ---- the runs of the agents --------------------------------------------------------------------------------------------------------
ODD_RUNS = [{"turns": 31.0}, {"turns": "31"}, {"limits": {"max_turns": 60, "max_budget_usd": 3.0}},
            {"limits": {"max_turns": 60, "max_minutes": 20, "max_budget_usd": 3.0, "extra": 1}}, {"limits": "unlimited"},
            {"limits": {"max_turns": "60", "max_minutes": 20, "max_budget_usd": 3.0}}, {"models": "claude-opus-5-5"}, {"models": [1]},
            {"started_at": 5}, {"finished_at": ["2026-11-04T07:09:00Z"]}, {"mode": ["run"]}, {"outcome": {}}, {"duration_s": "540"},
            {"note": 3}, {"session_id": 7}, {"runtime": False}, {"settings_fingerprint": 1.5}, {"claude_code_version": [2]}]


@pytest.mark.parametrize("odd", ODD_RUNS, ids=[str(odd) for odd in ODD_RUNS])
def test_a_run_that_does_not_fit_is_left_out_and_counted_in_the_logs_and_the_spend(client: TestClient, context: DeskContext,
                                                                                   odd: dict[str, Any]) -> None:
    written(context.root, RUNS, {**a_run(started_at="2026-11-04T06:00:00Z"), **odd}, a_run())
    shown = logs(client)
    assert [run["started_at"] for run in shown["agent_runs"]] == [a_run()["started_at"]]
    assert sentences(shown, "agent_runs") == [ONE_RUN]
    spend = read(client, CONTROLS)["spend"]
    assert (spend["runs"], spend["total_usd"]) == (1, "$1.25")
    assert spend["usage"]["sentence"].endswith("1 line of agent.log.jsonl could not be read as a run, so it is not counted.")


def test_a_line_of_the_runs_that_is_not_a_run_is_counted_whatever_it_is(client: TestClient, context: DeskContext) -> None:
    written(context.root, RUNS, "not json", "[1, 2]", {"turns": 3}, {"day": 4}, a_run())
    shown = logs(client)
    assert len(shown["agent_runs"]) == 1
    assert sentences(shown, "agent_runs") == ["4 lines of the log of the agents' runs (agent.log.jsonl) could not be read as a run, so "
                                              "they are left out."]
    usage = read(client, CONTROLS)["spend"]["usage"]
    assert usage["sentence"].endswith("4 lines of agent.log.jsonl could not be read as a run, so they are not counted.")


def test_a_log_of_runs_that_holds_no_run_that_fits_is_unreadable_and_not_no_runs(client: TestClient, context: DeskContext) -> None:
    """The agents refuse it (409); the logs show it as their one part that cannot be read, null with its sentence, and the other parts
    still (docs/dashboard/contract.md, GET /logs)."""
    written(context.root, RUNS, a_run(turns=31.0), a_run(limits="unlimited"))
    assert RUNS in refused(client.get(AGENTS), 409, "unreadable")
    shown = logs(client)
    assert shown["agent_runs"] is None
    assert [RUNS in sentence for sentence in sentences(shown, "agent_runs")] == [True]
    assert shown["desk"] is not None
    assert read(client, CONTROLS)["spend"] is None


def test_the_agents_say_that_a_run_was_left_out_and_are_about_the_latest_run_that_could_be_read(client: TestClient,
                                                                                               context: DeskContext) -> None:
    written(context.root, RUNS, a_run(), a_run(started_at="2026-11-04T09:00:00Z", finished_at="2026-11-04T09:30:00Z", turns=2.5))
    shown = client.get(AGENTS).json()
    assert shown["run"]["started_at"] == a_run()["started_at"]
    assert shown["problems"] == [{"part": "run", "sentence": ONE_RUN}]


def test_a_run_whose_mode_or_outcome_is_not_one_of_the_runners_words_still_fits_and_never_breaks_the_timeline(
        client: TestClient, context: DeskContext) -> None:
    written(context.root, RUNS, a_run(mode="headless", outcome="exploded"), {**a_run(started_at="2026-11-04T08:00:00Z"), "mode": ["run"]})
    shown = logs(client)
    assert [row["result"] for row in shown["timeline"] if row["source"] == "agents"] == [None]
    assert sentences(shown, "agent_runs") == [ONE_RUN]


# ---- the Terminal's history --------------------------------------------------------------------------------------------------------
def a_terminal_line(**change: object) -> dict[str, Any]:
    """The line the App writes when a line typed in the Terminal ended."""
    return {**a_desk_line(kind="terminal", text="ran python3 -m premarket steps: exit 0 in 1.2 s"), "line": "python3 -m premarket steps",
            "exit": 0, "seconds": 1.2, **change}


@pytest.mark.parametrize("odd", [{"exit": "0"}, {"seconds": "1.2"}, {"line": 5}, {"exit": 0.5}, {"exit": True}, {"line": ["a"]}])
def test_a_terminal_line_that_does_not_fit_is_left_out_of_the_history_and_counted(client: TestClient, context: DeskContext,
                                                                                 odd: dict[str, Any]) -> None:
    written(context.root, DESK, a_terminal_line(**odd), a_terminal_line())
    answer = client.get("/api/terminal")
    assert answer.status_code == 200, answer.text[:300]
    shown = answer.json()
    assert [(row["line"], row["exit"], row["seconds"]) for row in shown["history"]] == [("python3 -m premarket steps", 0, 1.2)]
    assert shown["problems"] == [{"part": "history", "sentence": ONE_DESK_LINE}]


def test_a_desk_line_that_does_not_fit_is_counted_once_in_the_history_whether_it_is_a_line_of_the_terminal_or_not(
        client: TestClient, context: DeskContext) -> None:
    written(context.root, DESK, a_terminal_line(ts=1), a_desk_line(actor=5), a_terminal_line(exit="x"), a_terminal_line())
    shown = client.get("/api/terminal").json()
    assert len(shown["history"]) == 1
    assert shown["problems"] == [{"part": "history", "sentence": "3 lines of the desk log (desk.log.jsonl) could not be read as a "
                                                                   "record, so they are left out."}]


# ---- the scheduler's log -----------------------------------------------------------------------------------------------------------
def a_job(**change: object) -> dict[str, Any]:
    """One line of the scheduler's log, as the scheduler writes it."""
    return {"job": "morning", "day": PRACTICE, "started_at": "2026-11-04T07:00:00Z", "finished_at": "2026-11-04T07:05:00Z",
            "steps": [{"step": "checks", "exit_code": 0, "seconds": 1.0}], "outcome": "done", "waiting": 0, "trigger": "schedule",
            "scheduled_for": "2026-11-04T07:00:00Z", **change}


ODD_JOBS = [{"outcome": ["done"]}, {"outcome": 7}, {"started_at": 5}, {"finished_at": 1.5}, {"scheduled_for": {}}, {"trigger": 5},
            {"steps": 5}, {"day": 3}, {"job": 7}]
ONE_JOB = "1 line of the scheduler's log (schedule.log.jsonl) could not be read as a run, so it is left out."


FIRST_RUN = a_job()["started_at"]


@pytest.fixture
def one_odd_job_among_two(context: DeskContext, odd: dict[str, Any]) -> None:
    """The scheduler's log holds a line that does not fit and one that does."""
    written(context.root, SCHEDULE, {**a_job(started_at="2026-11-04T06:00:00Z"), **odd}, a_job())


@pytest.mark.parametrize("odd", ODD_JOBS, ids=[str(odd) for odd in ODD_JOBS])
@pytest.mark.usefixtures("one_odd_job_among_two")
class TestAJobThatDoesNotFit:
    """GET /logs, GET /controls and GET /scheduler read the scheduler's log by the one reading of it: a line that does not fit is left out
    of each, never a 500 and never shown as a guess at what it meant. Only GET /logs says that one was left out: the contract has no
    place for it in the other two, so they say nothing of it (a gap the owner may close)."""

    def test_the_logs_leave_it_out_and_count_it(self, client: TestClient) -> None:
        shown = logs(client)
        assert [row["reference"] for row in shown["timeline"] if row["source"] == "scheduler"] == ["morning"]
        assert [run["started_at"] for run in shown["schedule"]["last"]] == [FIRST_RUN]
        assert sentences(shown, "scheduler") == [ONE_JOB]

    def test_the_controls_leave_it_out(self, client: TestClient) -> None:
        assert [run["started_at"] for run in read(client, CONTROLS)["schedule"]["last"]] == [FIRST_RUN]

    def test_the_scheduler_leaves_it_out(self, client: TestClient) -> None:
        answer = client.get("/api/scheduler")
        assert answer.status_code == 200, answer.text[:300]
        assert [run["started_at"] for run in answer.json()["last"]] == [FIRST_RUN]
