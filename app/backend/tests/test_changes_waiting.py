"""How long a change waits for the one before it (desk/core/changes.py): one change at a time holds the write lock, and a run of the checks
holds it while the engine runs (up to premarket/practice/child.py ENGINE_TIMEOUT, 180 seconds). The page gives up on an answer after 20
seconds, and a person then presses again: so a change waits for the lock a few seconds at most (`change_wait`, under any page's time), and
is then refused, 409 `run_in_progress`, with nothing done. A decision is then recorded once, whatever the timing: the first press is
answered, refused, before the page gives up on it. The end of a line of the Terminal is not refused: it says how work already begun ended,
so it waits for the lock as long as it takes."""
from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from deciding_support import ANALYST, DRAFT, change, draft_digest, morning_to_decide, save_the_desk
from desk_support import PRACTICE, client_of, desk_log, done, refused
from fastapi.testclient import TestClient
from processes_support import Desk, desk_of
from server_support import wait_for
from stand_in import StandIn, a_line

from desk.core.changes import CHANGE_WAIT
from desk.core.context import DeskApp, Options, open_context
from desk.main import create_app
from desk.services import tools
from desk.settings import Settings

WAIT = 0.5                  # the test's own wait, so it does not wait the App's seconds
PAGE_GIVES_UP = 20.0        # seconds the page waits for an answer (practice-web/src/shared/api/http.ts)
DRAFTS = "/api/drafts/decision"
HANG = a_line("hang")


class Probed:
    """The App's write lock, counting each time it is asked for: a test knows a change is waiting on it once it was asked once more than
    the test asked it itself."""

    def __init__(self, lock: threading.RLock) -> None:
        self._lock = lock
        self._counted = threading.Lock()
        self.asked = 0

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        with self._counted:
            self.asked += 1
        return self._lock.acquire(blocking, timeout)

    def release(self) -> None:
        self._lock.release()

    def __enter__(self) -> Probed:
        self.acquire()
        return self

    def __exit__(self, *_ended: object) -> None:
        self.release()


class SlowChecks:
    """The checks as a run of the engine that takes its time: it holds the write lock, as POST /checks holds it, until the test lets it
    end. It runs no engine and writes nothing."""

    def __init__(self) -> None:
        self.inside = threading.Event()
        self.ends = threading.Event()

    def __call__(self, _app: DeskApp, day: str, **_given: Any) -> tuple[str, list[dict[str, Any]]]:  # noqa: ANN401 - checks_ran's own options
        self.inside.set()
        assert self.ends.wait(60), "the test never let the run end"
        return f"{day}-slow", []


@pytest.fixture
def waiting(settings: Settings) -> Iterator[tuple[DeskApp, TestClient]]:
    """The App over a copy of its own, a change waiting WAIT seconds for the one before it; the desk saved and a draft to decide."""
    context = open_context(settings, Options(change_wait=WAIT))
    try:
        save_the_desk(context.root)
        morning_to_decide(context)
        with client_of(create_app(settings, context)) as client:
            yield context, client
    finally:
        context.stop()


def approvals(context: DeskApp) -> list[dict[str, Any]]:
    path = context.root / "runs" / PRACTICE / "approvals.json"
    found: list[dict[str, Any]] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
    return found


def test_a_change_waits_a_few_seconds_at_most_well_under_the_time_a_page_waits() -> None:
    assert 0 < CHANGE_WAIT <= PAGE_GIVES_UP / 4


def test_a_decision_while_the_checks_run_is_refused_in_time_and_the_second_press_records_it_once(
        waiting: tuple[DeskApp, TestClient], monkeypatch: pytest.MonkeyPatch) -> None:
    context, client = waiting
    run = SlowChecks()
    monkeypatch.setattr(tools, "checks_ran", run)
    checks: list[httpx.Response] = []
    asked = {"day": PRACTICE, "by": ANALYST}
    running = threading.Thread(target=lambda: checks.append(change(client, context, "POST", "/api/checks", asked)), daemon=True)
    running.start()
    try:
        assert run.inside.wait(30), "the checks never began"
        body = {"day": PRACTICE, "draft": DRAFT, "by": ANALYST, "decision": "approved", "note": "", "sha256": draft_digest(context)}
        lines, began = len(desk_log(context.root)), time.monotonic()
        message = refused(change(client, context, "POST", DRAFTS, body), 409, "run_in_progress")
        assert time.monotonic() - began < PAGE_GIVES_UP / 2
        assert "Nothing was done" in message
        assert approvals(context) == []
        assert [(line["kind"], line["blocked"]) for line in desk_log(context.root)[lines:]] == [("blocked", True)]
    finally:
        run.ends.set()
        running.join(60)
    assert checks[0].status_code == 200, checks[0].text
    done(change(client, context, "POST", DRAFTS, body))
    assert [(record["draft"], record["decision"]) for record in approvals(context)] == [(DRAFT, "approved")]


def test_a_change_behind_a_short_one_waits_for_it_and_is_made(waiting: tuple[DeskApp, TestClient]) -> None:
    context, client = waiting
    probed = context.write_lock = Probed(context.write_lock)
    answers: list[httpx.Response] = []
    body = {"day": PRACTICE, "about": {"kind": "market", "id": "XLON"}, "text": "Seen.", "by": ANALYST}
    with probed:                               # a short change at work: the note waits behind it
        note = threading.Thread(target=lambda: answers.append(change(client, context, "POST", "/api/notes", body)), daemon=True)
        note.start()
        assert wait_for(lambda: probed.asked >= 2), "the note never asked for the lock"
    note.join(30)
    done(answers[0])


def test_the_end_of_a_terminal_line_waits_for_the_lock_as_long_as_it_takes_and_is_written(settings: Settings) -> None:
    with desk_of(settings, StandIn(guard_allows=(HANG,)), change_wait=WAIT) as desk:
        typed: list[httpx.Response] = []
        line = threading.Thread(target=lambda: typed.append(desk.ask("/api/terminal", line=HANG)), daemon=True)
        line.start()
        assert wait_for(lambda: desk.app.terminal.at_work(PRACTICE) is not None), "the line never began"
        probed = desk.app.write_lock = Probed(desk.app.write_lock)
        with probed:                           # a change that holds the lock well past `change_wait` while the line ends
            desk.app.processes.stop(("terminal", PRACTICE))
            assert wait_for(lambda: probed.asked >= 2), "the end of the line never asked for the lock"
            assert not wait_for(lambda: typed, timeout=WAIT * 4), "the end of the line gave up on the lock"
        line.join(30)
        assert typed[0].status_code == 200, typed[0].text
        assert "ended with exit code" in ended_line(desk)["text"]


def ended_line(desk: Desk) -> dict[str, Any]:
    return [line for line in desk.lines() if line["kind"] == "terminal"][-1]
