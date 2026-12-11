"""The calls and the runs GET /logs shows, on a copy of each test's own: every call of the guard's log is told in the workshop app's words
(`told` of premarket/practice/activity.py, the code the workshop app tells them with), in the order it was made, with the day it was about
and who made it, "agent" when the line names nobody; a call the guard blocked, made by a named helper, is on record under that helper's
name with the guard's reason, in the calls and in the day's timeline; a row of the timeline read from the guard's log or the desk log
names the line it was read from (`ref`, the key GET /live gives the same line); and the runs of the day keep the order the runner
recorded them in, each with the models it used.

The words themselves (`describe_call`) are the engine's, held by the repo's tests/unit/practice/test_server_activity.py: here the App is
held to
giving them as the engine tells each line, never words of its own."""
from __future__ import annotations

import itertools
from pathlib import Path

from deciding_support import TRADER
from desk_support import PRACTICE, read
from fastapi.testclient import TestClient
from logs_support import DESK, GUARD, RUNS, a_call, a_desk_line, a_run, logs, written
from premarket.practice.activity import told

from desk.core.context import DeskContext

EVALS = f"/api/evals?day={PRACTICE}"
TOLD = ("ts", "actor", "kind", "text", "detail", "blocked", "day")       # what a call says, as `told` says it
HELPER = "prices-positions"
REASON = "The approvals are a named person's record. Nobody else writes them."
CALLS = (a_call(1), a_call(2, "python3 -m premarket run practice", tool="Bash"),
         a_call(3, "inputs/practice/borrow_check.csv", agent=HELPER),
         a_call(4, "UBS", tool="Grep", path="inputs/practice", pattern="UBS", agent=HELPER),
         a_call(5, "", tool="Agent", path=None, subagent_type="risk-changes", description="Look into 6:XLON"))


def test_a_call_is_told_in_the_workshop_apps_words_with_its_day_and_who_made_it(client: TestClient, context: DeskContext) -> None:
    written(context.root, GUARD, *CALLS)
    events = logs(client)["calls"]["events"]
    known = [case["day"] for case in read(client, EVALS)["cases"]]
    assert [{key: event[key] for key in TOLD} for event in events] == [{key: told(call, known)[key] for key in TOLD} for call in CALLS]
    assert [(event["actor"], event["kind"], event["text"], event["day"]) for event in events[:3]] == [
        ("agent", "read", "read inputs/practice/alerts_check.csv", PRACTICE),
        ("agent", "command", "ran python3 -m premarket run practice", PRACTICE),
        (HELPER, "read", "read inputs/practice/borrow_check.csv", PRACTICE)]
    assert [event["ts"] for event in events] == [call["ts"] for call in CALLS]           # in the order they were made
    assert [event["n"] for event in events] == sorted(event["n"] for event in events)


def test_a_blocked_call_of_a_named_helper_is_on_record_under_its_name_with_the_guards_reason(client: TestClient,
                                                                                            context: DeskContext) -> None:
    written(context.root, GUARD, a_call(1, "runs/practice/approvals.json", tool="Edit", blocked=True, reason=REASON, agent=HELPER))
    shown = logs(client)
    assert [(event["actor"], event["kind"], event["blocked"], event["detail"], event["day"]) for event in shown["calls"]["events"]] == [
        (HELPER, "blocked", True, REASON, PRACTICE)]
    assert shown["calls"]["blocked"] == 1
    rows = [row for row in shown["timeline"] if row["source"] == "calls"]
    assert [(row["who"], row["blocked"], row["result"]) for row in rows] == [(HELPER, True, "blocked")]
    assert rows[0]["detail"]["guard"] == REASON


def begins(root: Path, name: str) -> list[int]:
    """Where each line of a log under runs/ begins in it, in bytes."""
    lines = (root / "runs" / name).read_bytes().splitlines(keepends=True)
    return list(itertools.accumulate((len(line) for line in lines[:-1]), initial=0))


def test_a_row_read_from_the_guards_log_or_the_desk_log_names_its_line_and_no_other_row_does(client: TestClient,
                                                                                              context: DeskContext) -> None:
    written(context.root, GUARD, *CALLS)
    written(context.root, DESK, a_desk_line(), a_desk_line(day="best_case"), a_desk_line(ts="2026-11-04T07:02:00Z", text="said why"))
    written(context.root, RUNS, a_run())
    shown = logs(client)
    rows = shown["timeline"]
    assert [row["ref"] for row in rows if row["source"] == "calls"] == [f"g{event['n']}" for event in shown["calls"]["events"]]
    desk = begins(context.root, DESK)
    assert [(row["text"], row["ref"]) for row in rows if row["source"] == "desk"] == [("left a note on London", f"d{desk[0]}"),
                                                                                      ("said why", f"d{desk[2]}")]
    assert [(row["source"], row["ref"]) for row in rows if row["source"] not in ("calls", "desk")] == [("agents", None)]


def test_the_runs_of_the_day_keep_the_order_they_were_recorded_in_with_the_models_each_used(client: TestClient,
                                                                                           context: DeskContext) -> None:
    recorded = (a_run(started_at="2026-11-04T08:00:00Z", models=["claude-opus-5-5", "claude-sonnet-5-5"]),
                a_run(started_at="2026-11-04T07:00:00Z", models=["claude-opus-5-5"], mode="recheck"),
                a_run(day="best_case", started_at="2026-11-04T07:30:00Z"),
                a_run(started_at="2026-11-04T09:00:00Z", models=None, cost_usd=None, note=f"stopped by {TRADER}"))
    written(context.root, RUNS, *recorded)
    runs = logs(client)["agent_runs"]
    assert [(run["started_at"], run["mode"], run["models"]) for run in runs] == [
        ("2026-11-04T08:00:00Z", "run", ["claude-opus-5-5", "claude-sonnet-5-5"]), ("2026-11-04T07:00:00Z", "recheck", ["claude-opus-5-5"]),
        ("2026-11-04T09:00:00Z", "run", None)]
    assert [run["cost_usd"] for run in runs] == ["$1.25", "$1.25", None]
    assert {run["day"] for run in runs} == {PRACTICE}
