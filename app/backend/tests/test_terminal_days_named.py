"""A line of the Terminal holds every day it names, not only the day it was typed on: `python3 -m premarket run practice` typed while the
page is on sample_day works on practice, and a recheck of two days works on both. Such a line does not run while one of its days is at
work, and while it runs nothing else starts on any of them (409 `run_in_progress`).

The App's runner is the stand-in (tests/processes_support.py). The line that waits until it is stopped is the real engine's words with a
`python3` of the test's own first on the PATH, which waits instead of running the checks: the Terminal starts a line's words with no shell,
so the PATH names the program."""
from __future__ import annotations

import os
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from deciding_support import ANALYST
from desk_support import PRACTICE, done, refused
from processes_support import Desk, desk_of
from server_support import wait_for
from stand_in import STAND_IN, StandIn

from desk.settings import Settings

SAMPLE = "sample_day"
RUN = "python3 -m premarket run practice"
RECHECK = "python3 -m premarket recheck sample_day practice"
STEPS = "python3 -m premarket steps"
ALLOWS = StandIn(guard_allows=(RUN, RECHECK, STEPS))


@pytest.fixture(params=["sandbox", "real"])
def desk(request: pytest.FixtureRequest, settings: Settings, real_settings: Settings) -> Iterator[Desk]:
    """The App in each mode, the checks run on practice and sample_day."""
    with desk_of(settings if request.param == "sandbox" else real_settings, ALLOWS) as opened:
        opened.run_checks()
        opened.run_checks(SAMPLE)
        yield opened


def type_line(desk: Desk, line: str, day: str = SAMPLE) -> httpx.Response:
    return desk.post("/api/terminal", {"day": day, "line": line, "by": ANALYST})


def a_python3_whose_run_of_practice_waits(folder: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A `python3` first on the PATH: `-m premarket run practice` waits until it is stopped; anything else is this Python."""
    program = folder / "python3"
    program.write_text(f'#!/bin/sh\nif [ "$*" = "-m premarket run practice" ]; then exec "{sys.executable}" "{STAND_IN}" hang; fi\n'
                       f'exec "{sys.executable}" "$@"\n', encoding="utf-8")
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ.get('PATH', '')}")


@pytest.mark.parametrize("line", [RUN, RECHECK])
def test_a_line_that_names_a_day_at_work_does_not_run_whichever_day_it_was_typed_on(desk: Desk, line: str) -> None:
    run = (desk.root / "runs" / PRACTICE / "run.json").read_bytes()
    done(desk.ask("/api/agents"))
    try:
        message = refused(type_line(desk, line), 409, "run_in_progress")
        assert "A run of the agents is at work on practice" in message
        assert "Nothing was run." in message
        assert (desk.root / "runs" / PRACTICE / "run.json").read_bytes() == run
        assert not (desk.root / "runs" / PRACTICE / "changes_since_sample_day.md").exists()
        assert [line["blocked"] for line in desk.lines() if line["kind"] == "terminal"][-1:] == [True]
    finally:
        done(desk.ask("/api/agents/stop"))
    assert done(type_line(desk, STEPS))["exit"] == 0


def test_while_a_line_works_on_a_day_it_names_nothing_else_starts_on_that_day(desk: Desk, tmp_path: Path,
                                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    a_python3_whose_run_of_practice_waits(tmp_path, monkeypatch)
    typed = threading.Thread(target=type_line, args=(desk, RUN), daemon=True)
    typed.start()
    try:
        assert wait_for(lambda: desk.app.terminal.at_work(SAMPLE) is not None), "the line never began"
        assert desk.app.terminal.at_work(PRACTICE) is not None
        for path, body in (("/api/checks", {}), ("/api/agents", {}), ("/api/terminal", {"line": STEPS})):
            message = refused(desk.ask(path, **body), 409, "run_in_progress")
            assert "A line typed in the Terminal is at work on practice" in message, path
        assert desk.app.terminal.at_work("best_case") is None
    finally:
        desk.app.processes.stop(("terminal", SAMPLE))
        typed.join(30)
    assert desk.app.terminal.at_work(PRACTICE) is None
    assert done(desk.ask("/api/checks"))["ok"] is True
