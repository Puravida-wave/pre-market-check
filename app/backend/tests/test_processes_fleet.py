"""GET /agents (desk/api/processes.py): the team of the agent stage and what each agent did in the day's latest run of the agents or
recheck, counted from the guard's log. The join (tests/join/) holds what the capture records of it; and it counts a run of the story from
the logs a test writes, a run at work that the stand-in began, and says "cannot be told" (null, with a sentence) and never 0.

No test starts Claude Code: the logs are written by the test, and a run at work is the stand-in (tests/processes_support.py). The App is
asked in the sandbox (`sandbox`, tests/conftest.py's) unless a test says otherwise."""
from __future__ import annotations

import json
import os
import signal
from typing import Any

import pytest
from desk_support import PRACTICE, done, not_a_day, refused, snapshot
from logs_support import GUARD, RUNS, written
from premarket.agent import stage as agent_stage
from processes_support import Desk, desk_of
from server_support import wait_for

from desk.settings import Settings

PATH = f"/api/agents?day={PRACTICE}"
STARTED, FINISHED, SESSION = "2026-11-04T07:46:00Z", "2026-11-04T07:56:00Z", "s-run"
CHIEF, SYSTEMS, PRICES, RISK, FORECASTS, JUDGE = ("premarket-run", "systems-connectivity", "prices-positions", "risk-changes",
                                                  "forecasts-alphas", "judge")
ORDER = [CHIEF, SYSTEMS, PRICES, RISK, FORECASTS, JUDGE]
# The fleet diagram's keys (stream, checks, judging; hooks of the answer) are in the contract: tests/test_agents_fleet.py holds them.
ROW_KEYS = ["name", "role", "stream", "checks", "does", "model", "tools", "skills", "judging", "state", "handed", "calls", "refused",
            "last"]
GRADE = {"id": "facts_cited", "votes": {"pass": 3, "fail": 0}, "unanimous": True, "reason": "Every fact names its file.",
         "quote": "alerts_check.csv"}
THE_JUDGE = {  # as `python3 -m premarket judge practice` writes it: GET /agents holds the file against its model, as GET /evals does
    "scenario": PRACTICE, "judged_at": "2026-11-04T08:10:00Z", "advisory": True, "backend": "claude-code", "model": "claude-opus-5-5",
    "definition": "The judge's brief.", "runs": 3, "rubric_version": "1", "rubric_sha256": "1" * 64, "prompt_sha256": "2" * 64,
    "calibration": {"status": "uncalibrated", "overall_agreement": None, "labelled_drafts": 0, "checked_at": None,
                    "reason": "Nobody has marked a draft yet."},
    "criteria": [{"id": "facts_cited", "question": "Does every fact name its file?"}],
    "drafts": [{"name": "Broker.md", "sha256": "3" * 64, "status": "graded", "results": [dict(GRADE, verdict="pass")],
                "passed_all": True, "runs_ok": 3, "errors": []},
               {"name": "Risk.md", "sha256": "4" * 64, "status": "graded", "results": [dict(GRADE, verdict="fail", quote="")],
                "passed_all": False, "runs_ok": 3, "errors": []}],
    "summary": {"drafts": 2, "graded": 2, "passed_all": 1, "failed": 1, "errors": 0, "split": 0},
    "usage": {"requests": 6, "input_tokens": 1200, "output_tokens": 300}, "calls": [],
}
NOTHING_RAN = "Nothing has run the agents for this day yet."


def call(minute: int, tool: str = "Read", summary: str = "runs/practice/evidence.json", agent: str | None = None,
         **more: Any) -> dict[str, Any]:  # noqa: ANN401 - a line's other fields are any JSON
    """One line of the guard's log, at 07:<minute> of the story, in the session of the run. `blocked=True` makes it a refusal."""
    blocked = more.get("blocked", False)
    line = {"ts": f"2026-11-04T07:{minute:02d}:00Z", "session": SESSION, "session_id": SESSION, "tool": tool, "summary": summary,
            "path": summary if tool == "Read" else None, "blocked": blocked, "reason": "The guard says no." if blocked else None,
            "agent": agent}
    return {**line, **more}


def handed(minute: int, helper: str, **more: Any) -> dict[str, Any]:  # noqa: ANN401 - as `call`
    """The Chief's call that hands work to a helper: it names no day, only the helper."""
    return call(minute, "Agent", f"handed work to {helper}", subagent_type=helper, description=f"Items for {helper}", **more)


def record(**more: Any) -> dict[str, Any]:  # noqa: ANN401 - as `call`
    """The line of runs/agent.log.jsonl of a run of the story that finished."""
    return {"day": PRACTICE, "mode": "run", "runtime": "cli", "started_at": STARTED, "finished_at": FINISHED, "outcome": "done",
            "session_id": SESSION, **more}


def a_run_of_the_story(desk: Desk, *lines: dict[str, Any] | str, **more: Any) -> None:  # noqa: ANN401 - as `record`
    written(desk.root, RUNS, record(**more))
    written(desk.root, GUARD, *lines)


def rows(desk: Desk) -> dict[str, dict[str, Any]]:
    return {row["name"]: row for row in desk.read(PATH)["agents"]}


def states(desk: Desk) -> dict[str, str | None]:
    return {name: row["state"] for name, row in rows(desk).items()}


# ---- the team -------------------------------------------------------------------------------------------------------------------------
def test_the_answer_has_the_keys_of_the_contract_and_the_six_agents_in_their_order(sandbox: Desk) -> None:
    """The contract fixes the keys of the answer and of each row, and the order of the six (GET /controls' order); the keys of a JSON
    object have no order it fixes."""
    answer = sandbox.read(PATH)
    assert sorted(answer) == ["agents", "day", "hooks", "problems", "run", "running", "sentence"]
    assert (answer["day"], answer["running"], answer["problems"]) == (PRACTICE, False, [])
    assert [sorted(row) for row in answer["agents"]] == [sorted(ROW_KEYS)] * 6
    assert [row["name"] for row in answer["agents"]] == ORDER
    assert [row["role"] for row in answer["agents"]] == ["lead", "helper", "helper", "helper", "helper", "judge"]


def test_a_brief_that_cannot_be_read_is_409_unreadable_and_names_the_file(sandbox: Desk) -> None:
    (sandbox.root / ".claude" / "agents" / f"{RISK}.md").unlink()
    assert f"{RISK}.md" in refused(sandbox.client.get(PATH), 409, "unreadable")


def test_the_log_of_the_runs_that_cannot_be_read_is_409_unreadable_and_names_the_file(sandbox: Desk) -> None:
    (sandbox.root / "runs" / RUNS).mkdir(parents=True)
    assert RUNS in refused(sandbox.client.get(PATH), 409, "unreadable")


@pytest.mark.parametrize(("day", "status", "code"), not_a_day())
def test_a_day_that_is_not_one_is_refused(sandbox: Desk, day: str, status: int, code: str) -> None:
    refused(sandbox.client.get(f"/api/agents?day={day}"), status, code)


def test_with_no_day_it_is_the_day_the_app_opened_on(sandbox: Desk) -> None:
    assert sandbox.read("/api/agents")["day"] == PRACTICE


# ---- a day with no run ----------------------------------------------------------------------------------------------------------------
def test_with_no_run_every_agent_says_not_run_with_nothing_counted(sandbox: Desk) -> None:
    written(sandbox.root, GUARD, call(47), call(48, agent=SYSTEMS))
    answer = sandbox.read(PATH)
    assert (answer["run"], answer["running"], answer["sentence"]) == (None, False, NOTHING_RAN)
    for row in answer["agents"]:
        assert (row["state"], row["handed"], row["calls"], row["refused"], row["last"]) == ("not run", None, None, None, None), row["name"]


def test_a_run_of_another_day_is_no_run_of_this_one(sandbox: Desk) -> None:
    written(sandbox.root, RUNS, record(day="best_case"))
    assert sandbox.read(PATH)["run"] is None
    assert sandbox.read("/api/agents?day=best_case")["run"]["started_at"] == STARTED


# ---- a finished run -------------------------------------------------------------------------------------------------------------------
FINISHED_RUN = (call(47), handed(47, SYSTEMS), handed(48, PRICES), handed(48, JUDGE, blocked=True), call(49, agent=SYSTEMS),
                call(50, "Read", "config/thresholds.json", agent=SYSTEMS, blocked=True), call(51, agent=PRICES),
                call(52, "Glob", "*.csv", agent=SYSTEMS, path="inputs/practice"), call(55, "Bash", "python3 -m premarket cite practice"),
                call(56, "Stop", "let the run end"))


def test_each_agents_calls_refusals_last_call_and_hand_offs_are_counted(sandbox: Desk) -> None:
    a_run_of_the_story(sandbox, *FINISHED_RUN)
    found = rows(sandbox)
    assert states(sandbox) == {CHIEF: "done", SYSTEMS: "done", PRICES: "done", RISK: "not used", FORECASTS: "not used", JUDGE: "not run"}
    assert [(found[name]["handed"], found[name]["calls"], found[name]["refused"]) for name in ORDER] == [
        (None, 6, 1), (1, 3, 1), (1, 1, 0), (0, 0, 0), (0, 0, 0), (None, None, None)]
    assert found[CHIEF]["last"] == {"at": "2026-11-04T07:56:00Z", "text": "let the run end", "blocked": False}
    assert found[RISK]["last"] is None


def test_the_run_is_its_mode_its_times_and_how_it_ended_and_the_sentence_counts_its_calls(sandbox: Desk) -> None:
    a_run_of_the_story(sandbox, *FINISHED_RUN)
    answer = sandbox.read(PATH)
    assert answer["run"] == {"mode": "run", "started_at": STARTED, "finished_at": FINISHED, "outcome": "done"}
    assert (answer["running"], answer["problems"]) == (False, [])
    assert answer["sentence"] == "The run is done: the Chief and 2 of the 4 helpers worked, 10 calls, 2 refused by the guard."


def test_a_stopped_run_says_stopped_for_those_who_called_and_not_used_for_the_rest(sandbox: Desk) -> None:
    a_run_of_the_story(sandbox, call(47), call(48, agent=SYSTEMS), outcome="stopped")
    assert states(sandbox) == {CHIEF: "stopped", SYSTEMS: "stopped", PRICES: "not used", RISK: "not used", FORECASTS: "not used",
                               JUDGE: "not run"}


def test_an_outcome_that_is_not_a_word_of_the_runner_is_null(sandbox: Desk) -> None:
    a_run_of_the_story(sandbox, call(47), outcome="exploded")
    answer = sandbox.read(PATH)
    assert answer["run"]["outcome"] is None
    assert answer["sentence"] == "The run has ended: the Chief worked, 1 call, none refused by the guard."


# ---- what cannot be told is null, never 0 ---------------------------------------------------------------------------------------------
def test_a_guards_log_that_cannot_be_read_makes_every_count_null_and_says_why(sandbox: Desk) -> None:
    written(sandbox.root, RUNS, record())
    (sandbox.root / "runs" / GUARD).mkdir()
    answer = sandbox.read(PATH)
    for row in answer["agents"][:5]:
        assert (row["state"], row["handed"], row["calls"], row["refused"], row["last"]) == (None, None, None, None, None), row["name"]
    assert [problem["part"] for problem in answer["problems"]] == ["calls"]
    assert GUARD in answer["problems"][0]["sentence"]
    assert answer["sentence"] == "The run is done, but the guard's log cannot be read, so who worked is not known."


def test_a_line_that_cannot_be_read_is_left_out_and_said_once(sandbox: Desk) -> None:
    a_run_of_the_story(sandbox, call(47), "not json", call(48, agent=SYSTEMS), "[1, 2]")
    answer = sandbox.read(PATH)
    assert [row["calls"] for row in answer["agents"][:2]] == [1, 1]
    assert answer["problems"] == [{"part": "calls", "sentence": "2 lines of the guard's log (.activity.jsonl) could not be read as a "
                                                                "record, so they are left out."}]


def test_a_run_that_has_no_start_on_record_cannot_be_counted_and_says_so(sandbox: Desk) -> None:
    a_run_of_the_story(sandbox, call(47), started_at=None)
    answer = sandbox.read(PATH)
    assert (answer["run"]["started_at"], answer["agents"][0]["state"], answer["agents"][0]["calls"]) == (None, None, None)
    assert [problem["part"] for problem in answer["problems"]] == ["run"]


def test_the_judge_says_done_with_the_time_it_marked_the_drafts_and_is_never_counted(sandbox: Desk) -> None:
    (sandbox.root / "runs" / PRACTICE).mkdir(parents=True, exist_ok=True)
    (sandbox.root / "runs" / PRACTICE / "judge.json").write_text(json.dumps(THE_JUDGE), encoding="utf-8")
    row = rows(sandbox)[JUDGE]
    assert (row["state"], row["handed"], row["calls"], row["refused"]) == ("done", None, None, None)
    assert row["last"] == {"at": "2026-11-04T08:10:00Z", "text": "marked the drafts of practice", "blocked": False}


def test_a_judge_json_that_cannot_be_read_is_a_null_state_with_a_sentence_never_not_run(sandbox: Desk) -> None:
    (sandbox.root / "runs" / PRACTICE).mkdir(parents=True, exist_ok=True)
    (sandbox.root / "runs" / PRACTICE / "judge.json").write_text("not json {", encoding="utf-8")
    answer = sandbox.read(PATH)
    assert (answer["agents"][-1]["state"], answer["agents"][-1]["last"]) == (None, None)
    assert answer["problems"] == [{"part": "judge", "sentence": "judge.json cannot be read as a JSON object."}]


# ---- while a run works ----------------------------------------------------------------------------------------------------------------
def begin(desk: Desk, path: str = "/api/agents") -> str:
    """The checks ran and a saved person started the stand-in run: when it began, as the App says it."""
    desk.run_checks()
    done(desk.ask(path))
    desk.began()
    at_work = desk.app.processes.at_work(("agents", PRACTICE))
    assert at_work is not None
    return at_work.started_at


def test_while_the_run_works_an_agent_with_a_call_is_working_and_one_with_none_waits(sandbox: Desk) -> None:
    began = begin(sandbox)
    written(sandbox.root, GUARD, call(0, ts=began, session="s-live"), handed(0, SYSTEMS, ts=began, session="s-live"),
          handed(0, PRICES, ts=began, session="s-live", blocked=True),
          call(0, "Read", "inputs/practice/alerts_check.csv", agent=SYSTEMS, ts=began, session="s-live"),
          call(0, "Glob", "*.md", ts=began, session="other"))
    answer = sandbox.read(PATH)
    assert (answer["running"], answer["run"]) == (True, {"mode": "run", "started_at": began, "finished_at": None, "outcome": None})
    assert states(sandbox) == {CHIEF: "working", SYSTEMS: "working", PRICES: "waiting", RISK: "waiting", FORECASTS: "waiting",
                               JUDGE: "not run"}
    assert answer["sentence"] == "The Chief and 1 of the 4 helpers are working: 4 calls so far, 1 refused by the guard."


def test_a_run_that_has_begun_and_called_nothing_has_every_agent_waiting(sandbox: Desk) -> None:
    begin(sandbox)
    assert set(states(sandbox).values()) - {"not run"} == {"waiting"}
    assert sandbox.read(PATH)["sentence"] == "The run has started: no agent has made a call yet."


def test_a_recheck_at_work_is_a_recheck_and_the_one_before_it_is_not_the_run_shown(sandbox: Desk) -> None:
    written(sandbox.root, RUNS, record())
    began = begin(sandbox, "/api/recheck")
    assert sandbox.read(PATH)["run"] == {"mode": "recheck", "started_at": began, "finished_at": None, "outcome": None}


def test_when_the_run_ends_it_is_the_record_the_runner_wrote_and_nothing_is_working(sandbox: Desk) -> None:
    begin(sandbox)
    at_work = sandbox.app.processes.at_work(("agents", PRACTICE))
    assert at_work is not None
    os.kill(at_work.pid, signal.SIGUSR1)
    assert wait_for(lambda: sandbox.app.processes.at_work(("agents", PRACTICE)) is None)
    answer = sandbox.read(PATH)
    assert (answer["running"], answer["run"]["outcome"], answer["agents"][0]["state"]) == (False, "done", "not used")
    assert answer["run"]["finished_at"]


def test_in_the_sandbox_a_run_nobody_started_here_is_not_at_work(sandbox: Desk) -> None:
    written(sandbox.root, RUNS, record())
    agent_stage.write_status(sandbox.root, PRACTICE, agent_stage.NOT_STARTED, agent_stage.STARTING)
    answer = sandbox.read(PATH)
    assert (answer["running"], answer["run"]["finished_at"]) == (False, FINISHED)


def test_on_the_record_the_days_status_dates_a_run_the_app_did_not_start(real_settings: Settings) -> None:
    with desk_of(real_settings) as desk:
        agent_stage.write_status(desk.root, PRACTICE, agent_stage.NOT_STARTED, agent_stage.STARTING)
        status = desk.status()
        assert status is not None
        began = status["at"]
        written(desk.root, GUARD, call(0, ts=began, session="s-term"), handed(0, PRICES, ts=began, session="s-term"))
        answer = desk.read(PATH)
        assert (answer["running"], answer["run"]) == (True, {"mode": "run", "started_at": began, "finished_at": None, "outcome": None})
        assert (rows(desk)[CHIEF]["calls"], rows(desk)[PRICES]["handed"], states(desk)[CHIEF]) == (2, 1, "working")


def test_the_answer_leaves_every_file_as_it_was(sandbox: Desk, settings: Settings) -> None:
    a_run_of_the_story(sandbox, call(47), "not json")
    (sandbox.root / "runs" / PRACTICE).mkdir(parents=True, exist_ok=True)
    (sandbox.root / "runs" / PRACTICE / "judge.json").write_text(json.dumps(THE_JUDGE), encoding="utf-8")
    before = snapshot(sandbox.root, settings.root)
    sandbox.read(PATH)
    assert snapshot(sandbox.root, settings.root) == before
