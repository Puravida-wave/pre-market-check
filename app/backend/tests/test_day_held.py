"""A day that other work holds (premarket/days/lock.py): the engine's lock of a day, taken by the checks, the cite check, a recheck and a
job
of the scheduler in whatever program started them, is the one source the App reads before it starts work on a day. While another program
holds the day, no tool, no run of the agents and no line of the Terminal starts on it (409 `run_in_progress`), and nothing is written but
the refusal's line on the desk log.

The other program is a real process that holds the lock, as the scheduler's job does while it runs `python3 -m premarket run practice`."""
from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from desk_support import PRACTICE, refused
from premarket.days import lock as day_lock
from processes_support import Desk, desk_of
from stand_in import StandIn
from support import REPO_ROOT

from desk.settings import Settings

JOB = 'the scheduler\'s job "Checks"'
RUN = "python3 -m premarket run practice"
HOLD = ("import sys\n"
        "from premarket.days import lock as day_lock\n"
        "held = day_lock.take(sys.argv[1], sys.argv[3:], sys.argv[2])\n"
        "print('held', flush=True)\n"
        "sys.stdin.read()\n")


@contextmanager
def held_elsewhere(runs: Path, day: str, what: str = JOB) -> Iterator[int]:
    """Another program that holds the day until the `with` ends: its process's number."""
    environment = {name: value for name, value in os.environ.items() if name != day_lock.WORK_ENV}
    environment.update(PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(REPO_ROOT))
    with subprocess.Popen([sys.executable, "-c", HOLD, str(runs), what, day], cwd=str(REPO_ROOT), env=environment, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, encoding="utf-8") as process:
        assert process.stdin is not None
        assert process.stdout is not None
        try:
            assert process.stdout.readline().strip() == "held", "the other program did not take the lock"
            yield process.pid
        finally:
            process.stdin.close()
            process.wait(10)


@pytest.fixture(params=["sandbox", "real"])
def desk(request: pytest.FixtureRequest, settings: Settings, real_settings: Settings) -> Iterator[Desk]:
    """The App in each mode, the checks run on practice, its stand-in guard allowing the line that runs them."""
    with desk_of(settings if request.param == "sandbox" else real_settings, StandIn(guard_allows=(RUN,))) as opened:
        opened.run_checks()
        yield opened


@pytest.mark.parametrize(("path", "body"), [
    ("/api/checks", {}), ("/api/tests/score", {}), ("/api/tests/path", {}), ("/api/agents", {}), ("/api/terminal", {"line": RUN})])
def test_while_another_program_holds_the_day_nothing_starts_on_it(desk: Desk, path: str, body: dict[str, str]) -> None:
    before = desk.tree()
    with held_elsewhere(desk.root / "runs", PRACTICE) as pid:
        message = refused(desk.ask(path, **body), 409, "run_in_progress")
    assert f"Something else is at work on practice: {JOB} (process {pid}, since " in message
    assert "Nothing was run." in message
    desk.only_the_desk_log_changed(before)
    assert desk.lines()[-1]["blocked"] is True


def test_another_day_held_stops_nothing_on_this_one_and_the_lock_let_go_frees_the_day(desk: Desk) -> None:
    with held_elsewhere(desk.root / "runs", "sample_day"):
        assert desk.ask("/api/checks").status_code == 200
    with held_elsewhere(desk.root / "runs", PRACTICE):
        refused(desk.ask("/api/checks"), 409, "run_in_progress")
    assert desk.ask("/api/checks").status_code == 200


def test_a_day_held_by_the_checks_is_not_said_to_be_a_run_of_the_agents(desk: Desk) -> None:
    with held_elsewhere(desk.root / "runs", PRACTICE, RUN):
        assert desk.app.agent.at_work_on(PRACTICE) is None
        assert desk.app.source.work.steps_at_work(PRACTICE) is not None
    assert desk.app.source.work.steps_at_work(PRACTICE) is None
