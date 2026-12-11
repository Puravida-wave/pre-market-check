"""Ctrl+C stops what the App started before uvicorn waits on the requests under way (desk/main.py DeskServer), and from then on the App
starts nothing: a request that would start a run of the agents or a line of the Terminal is refused (503 `engine_not_started`), and one
whose process was being started as Ctrl+C came has it stopped with the others. Neither waits ten minutes on a line nobody will stop.

The App's runner is the stand-in (tests/processes_support.py). Ctrl+C is the App's own shutdown, DeskServer.shutdown, with uvicorn's part
left out: no server is bound here, and uvicorn's part (stop taking requests, wait on those under way) is uvicorn's own."""
from __future__ import annotations

import asyncio
import subprocess
import threading
from typing import Any

import httpx
import pytest
import uvicorn
from deciding_support import ANALYST
from desk_support import PRACTICE, done, refused
from processes_support import Desk, desk_of
from server_support import wait_for
from stand_in import StandIn, a_line

from desk.main import DeskServer
from desk.settings import Settings

SAY = a_line("say", "12", "0")       # the stand-in prints 12 bytes and ends at once
HANG = a_line("hang")                # the stand-in waits until it is stopped
STOPPING = "The App is stopping, so nothing was started."
LIMIT = 8.0                          # seconds: a line's time limit here, so a line nobody stops still ends
WAIT = 30.0                          # seconds the test waits on a thread or a start at most
HELD_FOR = 0.5                       # seconds Ctrl+C must still be waiting while a start is under way


async def nothing_of_uvicorn(_server: uvicorn.Server, sockets: Any = None) -> None:  # noqa: ANN401 - uvicorn's own parameter
    """uvicorn's part of the shutdown, with no server bound."""


def ctrl_c(desk: Desk) -> None:
    """What Ctrl+C runs of the App's own shutdown, before uvicorn waits on the requests under way."""
    asyncio.run(DeskServer(uvicorn.Config(app=None), desk.app.processes).shutdown())


def type_line(desk: Desk, line: str) -> httpx.Response:
    return desk.post("/api/terminal", {"day": PRACTICE, "line": line, "by": ANALYST})


def test_once_ctrl_c_came_a_line_or_a_run_is_refused_and_nothing_starts(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(uvicorn.Server, "shutdown", nothing_of_uvicorn)
    with desk_of(settings, StandIn(guard_allows=(SAY,))) as desk:
        desk.run_checks()
        ctrl_c(desk)
        assert refused(type_line(desk, SAY), 503, "engine_not_started") == STOPPING
        assert refused(desk.ask("/api/agents"), 503, "engine_not_started") == STOPPING
        assert not desk.app.processes.any_at_work()
        refusals = [line for line in desk.lines() if line["blocked"]]
        assert [STOPPING in line["text"] for line in refusals] == [True, True], refusals


def test_a_line_being_started_as_ctrl_c_came_is_stopped_with_the_rest_and_its_request_answered(settings: Settings,
                                                                                               monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(uvicorn.Server, "shutdown", nothing_of_uvicorn)
    starting, go_on = threading.Event(), threading.Event()
    popen = subprocess.Popen

    def held_at_its_start(words: list[str], *args: Any, **options: Any) -> subprocess.Popen[bytes]:  # noqa: ANN401 - Popen's own
        if "hang" in words:
            starting.set()
            go_on.wait(WAIT)
        return popen(words, *args, **options)

    with desk_of(settings, StandIn(guard_allows=(HANG,)), line_seconds=LIMIT) as desk:
        answers: list[httpx.Response] = []
        typed = threading.Thread(target=lambda: answers.append(type_line(desk, HANG)), daemon=True)
        stopping = threading.Thread(target=ctrl_c, args=(desk,), daemon=True)
        monkeypatch.setattr(subprocess, "Popen", held_at_its_start)
        try:
            typed.start()
            assert starting.wait(WAIT), "the line never began to start"
            stopping.start()
            assert wait_for(lambda: not stopping.is_alive(), timeout=HELD_FOR) is None, "Ctrl+C did not wait for the line being started"
        finally:
            go_on.set()
            stopping.join(WAIT)
            typed.join(WAIT)
        assert not stopping.is_alive()
        assert not typed.is_alive()
        answer = done(answers[0])
        assert answer["exit"] != 0
        assert answer["seconds"] < LIMIT, "the line ran to its time limit: Ctrl+C never stopped it"
        assert not desk.app.processes.any_at_work()
