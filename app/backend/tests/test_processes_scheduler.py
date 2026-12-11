"""GET /scheduler, POST /scheduler/start and POST /scheduler/stop (desk/api/processes.py): the scheduler of `python3 -m premarket schedule
start` for the App's root, which a saved person starts and stops from the App. Each answers at every recorded moment as the contract
recorded it, and refuses as the contract lists.

The App's runner is the stand-in (tests/processes_support.py): it takes runs/schedule.lock as the scheduler does and runs no job. `desk`,
the App in each mode, is tests/conftest.py's."""
from __future__ import annotations

import json
import os
import re

from deciding_support import ANALYST, STRANGER
from desk_support import PRACTICE, UTC_STAMP, done, refused
from premarket.agent import stage as agent_stage
from premarket.schedule import schedule
from processes_support import Desk, desk_of

from desk.settings import Settings

SCHEDULER, START, STOP = "/api/scheduler", "/api/scheduler/start", "/api/scheduler/stop"
KEYS = ["is_example", "jobs", "last", "next", "ours", "problem", "running", "started_at", "started_by", "timezone"]
SCHEDULE = {"day": PRACTICE, "timezone": "UTC", "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
            "jobs": [{"name": "Checks", "at": "06:00", "steps": ["run"]},
                     {"name": "London", "at": "07:00", "steps": ["run", "agent", "cite"]}]}

def write_schedule(desk: Desk, text: str | None = None) -> None:
    (desk.root / "config" / "schedule.json").write_text(text if text is not None else json.dumps(SCHEDULE), encoding="utf-8")


def lock_of(desk: Desk) -> schedule.Lock:
    return schedule.Lock(desk.root / "runs" / "schedule.lock")


def start(desk: Desk) -> dict[str, object]:
    """Start the scheduler as a saved person, and wait until it holds its lock."""
    answer = done(desk.post(START, {"by": ANALYST}))
    desk.scheduler_holds_its_lock()
    return answer


def test_with_nothing_running_it_shows_the_jobs_and_what_starts_the_agents_at_what_cost(desk: Desk) -> None:
    write_schedule(desk)
    shown = desk.read(SCHEDULER)
    assert sorted(shown) == KEYS
    assert [shown[key] for key in ("running", "ours", "started_at", "started_by", "problem", "is_example", "timezone")] == [
        False, False, None, None, None, False, "UTC"]
    jobs = {job["name"]: job for job in shown["jobs"]}
    assert (jobs["Checks"]["starts_agents"], jobs["Checks"]["max_budget_usd"]) == (False, None)
    assert (jobs["London"]["steps"], jobs["London"]["starts_agents"]) == (["run", "agent", "cite"], True)
    assert re.fullmatch(r"\$\d+\.\d\d", jobs["London"]["max_budget_usd"])        # money is text, as `dollars` writes it
    assert shown["last"] == []
    assert shown["next"]


def test_a_saved_person_starts_it_and_the_line_comes_first(desk: Desk) -> None:
    write_schedule(desk)
    answer = start(desk)
    assert sorted(answer) == sorted([*KEYS, "process"])            # the start answers GET /scheduler and its id in GET /processes
    assert (answer["running"], answer["ours"], answer["started_by"]) == (True, True, ANALYST)
    assert UTC_STAMP.fullmatch(str(answer["started_at"]))
    line = desk.lines()[0]
    assert (line["actor"], line["kind"], line["text"], line["day"]) == (ANALYST, "command", "started the scheduler", None)
    assert desk.read(SCHEDULER)["ours"] is True


def test_one_runs_at_a_time(desk: Desk) -> None:
    write_schedule(desk)
    start(desk)
    before = desk.tree()
    assert "Only one runs at a time" in refused(desk.post(START, {"by": ANALYST}), 409, "scheduler_running")
    desk.only_the_desk_log_changed(before)


def test_stop_ends_it_as_ctrl_c_does_and_the_lock_goes_with_it(desk: Desk) -> None:
    write_schedule(desk)
    start(desk)
    pid = desk.scheduler_holds_its_lock()
    answer = done(desk.post(STOP, {"by": ANALYST}))
    assert sorted(answer) == KEYS
    assert (answer["running"], answer["ours"]) == (False, False)
    assert not schedule.pid_alive(pid), "the stop answered before the scheduler was gone"
    assert not (desk.root / "runs" / "schedule.lock").exists()
    assert desk.lines()[-1]["text"] == "stopped the scheduler"


def test_there_is_nothing_to_stop_when_none_runs(desk: Desk) -> None:
    message = refused(desk.post(STOP, {"by": ANALYST}), 409, "nothing_running")
    assert message == "No scheduler runs for this folder, so there is nothing to stop. Nothing was changed."


def test_one_started_in_a_terminal_shows_running_and_is_not_this_apps_to_start_again_or_stop(desk: Desk) -> None:
    write_schedule(desk)
    lock = schedule.Lock(desk.root / "runs" / "schedule.lock", pid=os.getpid())
    lock.acquire()
    try:
        shown = desk.read(SCHEDULER)
        assert (shown["running"], shown["ours"], shown["started_by"]) == (True, False, None)
        assert shown["started_at"] == lock_of(desk).running()["started_at"]
        before = desk.tree()
        refused(desk.post(START, {"by": ANALYST}), 409, "scheduler_running")
        assert "Ctrl+C" in refused(desk.post(STOP, {"by": ANALYST}), 409, "not_ours")
        desk.only_the_desk_log_changed(before)
    finally:
        lock.release()


def test_with_only_the_example_there_is_no_schedule_to_start(desk: Desk) -> None:
    assert desk.read(SCHEDULER)["is_example"] is True
    before = desk.tree()
    assert "config/schedule.json" in refused(desk.post(START, {"by": ANALYST}), 409, "no_schedule")
    desk.only_the_desk_log_changed(before)
    assert desk.app.processes.at_work(("scheduler", None)) is None


def test_a_schedule_that_cannot_be_read_is_a_problem_and_jobs_null_never_none(desk: Desk) -> None:
    write_schedule(desk, "not json")
    shown = desk.read(SCHEDULER)
    assert shown["jobs"] is None
    assert "schedule.json" in shown["problem"]
    refused(desk.post(START, {"by": ANALYST}), 409, "no_schedule")


def test_a_job_card_that_cannot_be_read_is_a_problem_and_the_cost_a_run_may_use_null_never_0(desk: Desk) -> None:
    """The contract's second cause of `problem`: the job card (agent.json) cannot be read, so the cost a run of the agents may use is not
    known. The schedule is still shown whole."""
    write_schedule(desk)
    (desk.root / "agent.json").write_text("not json", encoding="utf-8")
    shown = desk.read(SCHEDULER)
    assert "agent.json" in shown["problem"]
    assert [(job["name"], job["starts_agents"], job["max_budget_usd"]) for job in shown["jobs"]] == [
        ("Checks", False, None), ("London", True, None)]
    assert (shown["is_example"], shown["timezone"], shown["last"]) == (False, "UTC", [])
    assert shown["next"]


def test_only_a_saved_person_starts_or_stops_it(desk: Desk) -> None:
    write_schedule(desk)
    before = desk.tree()
    for path in (START, STOP):
        refused(desk.post(path, {"by": STRANGER}), 403, "person_not_saved")
        refused(desk.post(path, {}), 400, "name_needed")
    desk.only_the_desk_log_changed(before)
    assert desk.app.processes.at_work(("scheduler", None)) is None


def test_without_the_token_it_neither_starts_nor_stops(desk: Desk) -> None:
    write_schedule(desk)
    refused(desk.client.post(START, json={"by": ANALYST}), 403, "bad_token")
    start(desk)
    refused(desk.client.post(STOP, json={"by": ANALYST}), 403, "bad_token")
    assert desk.app.processes.at_work(("scheduler", None)) is not None


def test_in_the_sandbox_it_runs_on_the_copy_and_a_run_it_starts_holds_the_day(settings: Settings) -> None:
    with desk_of(settings) as desk:
        write_schedule(desk)
        start(desk)
        assert not (settings.root / "runs" / "schedule.lock").exists()
        desk.run_checks()
        agent_stage.write_status(desk.root, PRACTICE, agent_stage.NOT_STARTED, agent_stage.STARTING)
        refused(desk.ask("/api/agents"), 409, "run_in_progress")
        refused(desk.ask("/api/terminal", line="python3 -m premarket steps"), 409, "run_in_progress")
