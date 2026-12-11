"""POST /agents, POST /recheck and POST /agents/stop (desk/api/processes.py): a saved person starts the agents or the recheck for a day by
the same runner as `./pm agent` and `./pm recheck`, and stops the run this App started as Ctrl+C stops it; and every process the App started
stops when the App stops. The join (tests/join/) holds what the capture records of each; and each refuses as the contract lists.

The App's runner is the stand-in (tests/processes_support.py): it writes what the runner writes and never starts Claude Code."""
from __future__ import annotations

import json
import os
import re
import signal
from collections.abc import Iterator
from pathlib import Path
from unittest import mock

import pytest
from deciding_support import ANALYST, STRANGER
from desk_support import PRACTICE, client_of, done, not_a_day, refused
from premarket.agent import record as agent_record
from premarket.agent import stage as agent_stage
from premarket.core.timeutil import parse_utc
from premarket.schedule import schedule
from processes_support import Desk, ctrl_c_as_a_launch_has_it, desk_of, gone, save_people
from server_support import wait_for
from stand_in import StandIn

from desk.core.context import DeskApp, Options, open_context
from desk.main import create_app
from desk.settings import Settings
from desk.sources.processes import Key, Started

AGENTS, RECHECK, STOP = "/api/agents", "/api/recheck", "/api/agents/stop"
STARTS = (AGENTS, RECHECK)
STOPPED = "A person stopped the agent before it finished, so nothing has been looked into yet."
NO_CLAUDE = "Claude Code was not found on this machine, so the agent cannot start."
SCHEDULE = {"timezone": "UTC", "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "jobs": [{"name": "Checks", "at": "06:00",
                                                                                                       "steps": ["run"]}]}


class NoProgram(StandIn):
    """A runner whose program is not on this machine, so the start itself fails: the stand-in's words, with no program to run them."""

    def words(self, kind: str, day: str | None, root: Path) -> list[str]:
        return [str(root / "no-such-program"), *super().words(kind, day, root)[1:]]


@pytest.fixture
def on_the_record(real_settings: Settings) -> Iterator[Desk]:
    """The App on a repo of the test's own, its runner the stand-in. `desk` (in each mode) and `sandbox` are tests/conftest.py's."""
    with desk_of(real_settings) as opened:
        yield opened


def started(desk: Desk, path: str = AGENTS) -> dict[str, object]:
    """Start a run (or a recheck) of the practice day and wait until it says in the day's status that it began."""
    answer = done(desk.ask(path))
    desk.began()
    return answer


def pid_of(desk: Desk) -> int:
    at_work = desk.app.processes.at_work(("agents", PRACTICE))
    assert at_work is not None, "no run of the agents is at work"
    return at_work.pid


# ---- a start --------------------------------------------------------------------------------------------------------------------------
def test_a_saved_person_starts_the_agents_with_the_job_cards_limits_and_the_run_is_at_work(desk: Desk) -> None:
    desk.run_checks()
    answer = started(desk)
    assert sorted(answer) == ["limits", "ok", "process", "started_at"]         # `process`: its id in GET /processes
    assert answer["ok"] is True
    limits = answer["limits"]
    assert isinstance(limits, dict)
    assert sorted(limits) == ["max_budget_usd", "max_minutes", "max_turns", "model"]
    assert isinstance(limits["max_budget_usd"], str)                  # money is text, as `dollars` writes it
    said = [(line["actor"], line["kind"], line["text"]) for line in desk.lines()]
    assert said == [(ANALYST, "command", "started the agents for practice")]
    fleet = desk.read(f"{AGENTS}?day={PRACTICE}")
    assert (fleet["running"], fleet["run"]["mode"], fleet["run"]["started_at"]) == (True, "run", answer["started_at"])


def test_the_line_is_on_the_desk_log_before_the_run_starts(desk: Desk) -> None:
    desk.run_checks()
    seen, start = [], desk.app.processes.start

    def watched(key: Key, kind: str, by: str) -> Started:
        seen.append([line["text"] for line in desk.lines()])
        return start(key, kind, by)

    with mock.patch.object(desk.app.processes, "start", watched):
        done(desk.ask(AGENTS))
    assert seen == [["started the agents for practice"]]


def test_the_recheck_starts_by_the_same_runner_and_is_the_run_at_work(desk: Desk) -> None:
    desk.run_checks()
    answer = started(desk, RECHECK)
    assert sorted(answer) == ["ok", "process", "started_at"]
    assert desk.lines()[-1]["text"] == "started the recheck of practice"
    assert desk.read(f"{AGENTS}?day={PRACTICE}")["run"]["mode"] == "recheck"


def test_one_run_at_a_time_on_a_day_and_no_line_of_the_terminal_meanwhile(desk: Desk) -> None:
    desk.run_checks()
    started(desk)
    before = desk.tree()
    for path in STARTS:
        refused(desk.ask(path), 409, "run_in_progress")
    refused(desk.ask("/api/terminal", line="python3 -m premarket steps"), 409, "run_in_progress")
    desk.only_the_desk_log_changed(before)


def test_the_run_works_on_the_copy_and_never_on_the_repo_it_was_copied_from(sandbox: Desk, settings: Settings) -> None:
    sandbox.run_checks()
    started(sandbox)
    assert agent_stage.read_status(settings.root, PRACTICE) is None


# ---- a stop ---------------------------------------------------------------------------------------------------------------------------
def test_stop_ends_the_run_as_ctrl_c_does_and_the_day_is_free_again(desk: Desk) -> None:
    desk.run_checks()
    started(desk)
    pid = pid_of(desk)
    assert done(desk.ask(STOP)) == {"ok": True}
    assert not schedule.pid_alive(pid), "the stop answered before the run was gone"
    status = desk.status()
    assert status is not None
    assert (status["state"], status["reason"]) == (agent_stage.UNAVAILABLE, STOPPED)
    assert agent_record.read_records(desk.root, PRACTICE)[-1]["outcome"] == "stopped"
    assert desk.lines()[-1]["text"] == "stopped the agents' run of practice"
    assert desk.read(f"{AGENTS}?day={PRACTICE}")["running"] is False
    started(desk)


def test_a_recheck_is_stopped_in_its_own_words(desk: Desk) -> None:
    desk.run_checks()
    started(desk, RECHECK)
    assert done(desk.ask(STOP)) == {"ok": True}
    assert desk.lines()[-1]["text"] == "stopped the recheck of practice"


def test_a_run_that_ended_by_itself_frees_the_day(desk: Desk) -> None:
    desk.run_checks()
    started(desk)
    os.kill(pid_of(desk), signal.SIGUSR1)
    assert wait_for(lambda: desk.app.processes.at_work(("agents", PRACTICE)) is None)
    refused(desk.ask(STOP), 409, "nothing_running")
    started(desk)


def test_the_pipelines_count_of_steps_is_the_workflows_before_while_and_after_a_recheck(desk: Desk) -> None:
    desk.run_checks()
    named = len(json.loads((desk.root / "workflow.json").read_text(encoding="utf-8"))["steps"])
    seen = [desk.read(f"/api/pipeline?day={PRACTICE}")["where"]]
    started(desk, RECHECK)
    seen.append(desk.read(f"/api/pipeline?day={PRACTICE}")["where"])
    done(desk.ask(STOP))
    seen.append(desk.read(f"/api/pipeline?day={PRACTICE}")["where"])
    counted = [re.fullmatch(r"Step \d+ of (\d+)\b.*", where) for where in seen]
    assert [int(found.group(1)) if found else None for found in counted] == [named] * 3, seen
    assert seen[1] == f"Step 15 of {named} is being worked on now."


def ended_clock(desk: Desk, process: object) -> str:
    """The clock (HH:MM, UTC) at which GET /processes says a process ended."""
    ended = desk.read(f"/api/processes/{process}")["ended_at"]
    assert isinstance(ended, str), "the process has not ended"
    return parse_utc(ended).strftime("%H:%M")


def test_a_stop_after_the_recheck_ended_by_itself_says_when_it_ended(desk: Desk) -> None:
    desk.run_checks()
    process = started(desk, RECHECK)["process"]
    os.kill(pid_of(desk), signal.SIGUSR1)
    assert wait_for(lambda: desk.app.processes.at_work(("agents", PRACTICE)) is None)
    before = desk.tree()
    message = refused(desk.ask(STOP), 409, "nothing_running")
    assert message == (f"The recheck of practice had already ended at {ended_clock(desk, process)} UTC; there was nothing to stop. "
                       "Nothing was changed.")
    desk.only_the_desk_log_changed(before)


def test_a_second_stop_says_the_newest_run_of_the_day_had_ended_and_another_day_has_none(desk: Desk) -> None:
    desk.run_checks()
    started(desk, RECHECK)
    done(desk.ask(STOP))
    process = started(desk)["process"]
    done(desk.ask(STOP))
    message = refused(desk.ask(STOP), 409, "nothing_running")
    assert message == (f"The run of the agents on practice had already ended at {ended_clock(desk, process)} UTC; there was nothing to "
                       "stop. Nothing was changed.")
    assert refused(desk.ask(STOP, day="best_case"), 409, "nothing_running") == (
        "No run of the agents that this App started works on best_case, so there is nothing to stop here. Nothing was changed.")


def test_there_is_nothing_to_stop_when_nothing_was_started_here(desk: Desk) -> None:
    before = desk.tree()
    message = refused(desk.ask(STOP), 409, "nothing_running")
    assert message == ("No run of the agents that this App started works on practice, so there is nothing to stop here. "
                       "Nothing was changed.")
    desk.only_the_desk_log_changed(before)


def test_a_run_another_program_began_holds_the_day_and_is_not_this_apps_to_stop(on_the_record: Desk) -> None:
    on_the_record.run_checks()
    agent_stage.write_status(on_the_record.root, PRACTICE, agent_stage.NOT_STARTED, agent_stage.STARTING)
    refused(on_the_record.ask(AGENTS), 409, "run_in_progress")
    assert "not started by this App" in refused(on_the_record.ask(STOP), 409, "nothing_running")


def test_when_the_status_is_damaged_the_stop_still_waits_for_the_run(on_the_record: Desk) -> None:
    on_the_record.run_checks()
    started(on_the_record)
    (on_the_record.root / "runs" / PRACTICE / "agent_status.json").write_text("not json", encoding="utf-8")
    assert done(on_the_record.ask(STOP)) == {"ok": True}
    status = on_the_record.status()
    assert status is not None
    assert status["reason"] == STOPPED


# ---- what refuses a start, and a stop -------------------------------------------------------------------------------------------------
def test_before_the_checks_ran_nothing_starts(desk: Desk) -> None:
    before = desk.tree()
    for path, what in ((AGENTS, "start the agents"), (RECHECK, "run the recheck")):
        message = refused(desk.ask(path), 409, "no_run")
        assert message == f"There is no run for practice yet. Run the checks first, then {what}. Nothing was run."
    desk.only_the_desk_log_changed(before)


def test_with_the_stage_switched_off_nothing_starts_and_the_switch_says_why(desk: Desk) -> None:
    desk.run_checks()
    (desk.root / "config" / "flags.json").write_text(json.dumps({"agent_enabled": False}), encoding="utf-8")
    before = desk.tree()
    for path in STARTS:
        assert "switched off" in refused(desk.ask(path), 409, "agent_off")
    desk.only_the_desk_log_changed(before)


def test_only_a_saved_person_starts_or_stops_a_run(desk: Desk) -> None:
    desk.run_checks()
    before = desk.tree()
    for path in (*STARTS, STOP):
        assert STRANGER in refused(desk.ask(path, by=STRANGER), 403, "person_not_saved")
        refused(desk.post(path, {"day": PRACTICE}), 400, "name_needed")
    desk.only_the_desk_log_changed(before)
    assert [line["blocked"] for line in desk.lines()] == [True] * 6
    assert desk.app.processes.at_work(("agents", PRACTICE)) is None


@pytest.mark.parametrize(("day", "status", "code"), not_a_day(5))
def test_a_day_that_is_not_one_starts_and_stops_nothing(sandbox: Desk, day: object, status: int, code: str) -> None:
    before = sandbox.tree()
    for path in (*STARTS, STOP):
        refused(sandbox.ask(path, day=day), status, code)
    sandbox.only_the_desk_log_changed(before)


def test_a_body_that_is_not_an_object_starts_nothing(sandbox: Desk) -> None:
    for path in (*STARTS, STOP):
        refused(sandbox.client.post(path, content=b"[1]", headers={"X-App-Token": sandbox.app.token, "Content-Type": "application/json"}),
                400, "bad_body")
    assert sandbox.app.processes.at_work(("agents", PRACTICE)) is None


def test_without_the_token_nothing_starts(sandbox: Desk) -> None:
    sandbox.run_checks()
    for path in (*STARTS, STOP):
        refused(sandbox.client.post(path, json={"day": PRACTICE, "by": ANALYST}), 403, "bad_token")
    assert sandbox.app.processes.at_work(("agents", PRACTICE)) is None


def test_when_claude_code_cannot_start_here_the_runners_own_sentence_is_the_refusal(settings: Settings) -> None:
    with desk_of(settings, StandIn(unavailable_says=NO_CLAUDE)) as desk:
        desk.run_checks()
        before = desk.tree()
        for path in STARTS:
            assert refused(desk.ask(path), 409, "agent_unavailable") == NO_CLAUDE
        desk.only_the_desk_log_changed(before)
        assert desk.app.processes.at_work(("agents", PRACTICE)) is None


def test_a_command_that_cannot_be_started_is_503_and_the_log_says_so_after_its_line(settings: Settings) -> None:
    with desk_of(settings, NoProgram()) as desk:
        desk.run_checks()
        message = refused(desk.ask(AGENTS), 503, "engine_not_started")
        assert message.startswith("The command could not be started on this machine")
        said, failed = desk.lines()
        assert (said["text"], said["blocked"]) == ("started the agents for practice", False)
        assert (failed["actor"], failed["blocked"], failed["text"]) == (ANALYST, True, message)
        assert desk.app.processes.at_work(("agents", PRACTICE)) is None


# ---- the App stops what it started ----------------------------------------------------------------------------------------------------
def start_a_run_and_the_scheduler(desk: Desk) -> tuple[int, int]:
    """A run of the agents and the scheduler, each started by a saved person and seen to have done what it starts with (the run's status
    says it began, the scheduler holds its lock): the numbers of their processes."""
    desk.run_checks()
    started(desk)
    (desk.root / "config" / "schedule.json").write_text(json.dumps(SCHEDULE), encoding="utf-8")
    done(desk.post("/api/scheduler/start", {"by": ANALYST}))
    return pid_of(desk), desk.scheduler_holds_its_lock()


def stopped_as_ctrl_c_stops_them(root: Path, run: int, scheduler: int) -> None:
    """Both processes are gone, and each ended as Ctrl+C ends it: the run wrote the record of a stopped run, the scheduler let go of its
    lock."""
    assert gone(run), f"the run of the agents (process {run}) outlived the App"
    assert gone(scheduler), f"the scheduler (process {scheduler}) outlived the App"
    records = agent_record.read_records(root, PRACTICE)
    assert records, "the run left no record: it was killed, not stopped as Ctrl+C stops it"
    assert records[-1]["outcome"] == "stopped", records[-1]
    assert not (root / "runs" / "schedule.lock").exists(), "the scheduler did not let its lock go"


def test_when_the_app_stops_every_process_it_started_stops_and_a_given_context_keeps_its_copy(settings: Settings) -> None:
    with ctrl_c_as_a_launch_has_it():
        context = open_context(settings, Options(runner=StandIn()))
        try:
            assert isinstance(context, DeskApp)
            save_people(context.root)
            with client_of(create_app(settings, context)) as client:
                run, scheduler = start_a_run_and_the_scheduler(Desk(context, client))
            stopped_as_ctrl_c_stops_them(context.root, run, scheduler)
            assert context.root.is_dir(), "the App removed the copy of a context it was given"
        finally:
            context.stop()


def test_when_an_app_that_opened_its_own_context_stops_its_processes_stop_and_its_copy_goes(settings: Settings) -> None:
    with ctrl_c_as_a_launch_has_it():
        with mock.patch("desk.main.open_context", lambda launch: open_context(launch, Options(runner=StandIn()))):
            app = create_app(settings)
        context = app.state.context
        try:
            assert isinstance(context, DeskApp)
            save_people(context.root)
            with client_of(app) as client:
                run, scheduler = start_a_run_and_the_scheduler(Desk(context, client))
            assert gone(run), f"the run of the agents (process {run}) outlived the App"
            assert gone(scheduler), f"the scheduler (process {scheduler}) outlived the App"
            assert not context.root.exists(), "the App did not remove the copy it made"
        finally:
            context.stop()               # harmless when the App stopped it: a failed assert never leaves the copy behind
