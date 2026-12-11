"""What the tests of the processes the App starts share (tests/test_processes_*.py and tests/test_terminal.py): the App over a context of
its own whose runner is the stand-in, the desk's saved people, the checks run on a day, and a change sent as a page sends it.

The stand-in (tests/stand_in.py) is started in place of `./pm agent`, `./pm recheck`, `schedule start`, the guard hook and a question to
Claude Code: it leaves on disk what each of them leaves, never starts Claude Code and spends nothing. The App is asked on FastAPI's
TestClient: nothing is bound.

While the App runs, SIGINT is handled as `python3 -m desk` handles it, so the processes it starts stop as Ctrl+C stops them, however the
test run itself was started (`ctrl_c_as_a_launch_has_it`)."""
from __future__ import annotations

import json
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from deciding_support import ANALYST, run_checks
from desk_support import DESK_LOG, PRACTICE, client_of, desk_log, read, tree
from fastapi.testclient import TestClient
from premarket.agent import stage as agent_stage
from premarket.schedule import schedule
from server_support import DECIDERS, wait_for
from stand_in import StandIn

from desk.core.context import DeskApp, Options, open_context
from desk.main import create_app
from desk.settings import Settings

SET_AT = "2026-11-04T07:45:00Z"


def save_people(root: Path) -> None:
    """Say who the desk's people are, in the data's folder, as Step 0 does: the deciders of tests/server_support.py, each in a role that
    may approve."""
    people = [{"name": name, "role": "aomc_analyst", "codes": True, "set_at": SET_AT} for name in DECIDERS]
    (root / "config" / "people.json").write_text(json.dumps({"people": people}), encoding="utf-8")


@dataclass(frozen=True)
class Desk:
    """The App, the context it serves (the tests look at the processes it holds), and a client that asks it as a page of its own address
    does."""

    app: DeskApp
    client: TestClient

    @property
    def root(self) -> Path:
        """The data's folder: the sandbox's copy, or the repo itself in real mode."""
        return self.app.root

    def post(self, path: str, body: dict[str, Any]) -> httpx.Response:
        """A change as the page sends it: JSON, with this launch's token."""
        return self.client.post(path, json=body, headers={"X-App-Token": self.app.token})

    def ask(self, path: str, **body: Any) -> httpx.Response:  # noqa: ANN401 - a body's fields are any JSON
        """A change about the practice day by Ana Ruiz, a saved person, unless the body says otherwise."""
        return self.post(path, {"day": PRACTICE, "by": ANALYST, **body})

    def read(self, path: str) -> dict[str, Any]:
        """GET a path that must answer 200, and its JSON."""
        found: dict[str, Any] = read(self.client, path)
        return found

    def run_checks(self, day: str = PRACTICE) -> None:
        """The engine's steps 1 to 6 for a day, in the data's folder, as the App's own tool runs them."""
        run_checks(self.app, day)

    def status(self, day: str = PRACTICE) -> dict[str, Any] | None:
        """The day's agent status, as the runner writes it."""
        found: dict[str, Any] | None = agent_stage.read_status(self.root, day)
        return found

    def began(self, day: str = PRACTICE) -> None:
        """Wait until the run of the agents said in the day's status that it began, as `./pm agent` writes it first."""
        assert wait_for(lambda: (self.status(day) or {}).get("reason") == agent_stage.STARTING), "the run never began"

    def scheduler_holds_its_lock(self) -> int:
        """Wait until the scheduler this App started holds runs/schedule.lock, which `schedule start` takes first: its process's number."""
        own = self.app.processes.at_work(("scheduler", None))
        assert own is not None, "no scheduler of this App runs"
        lock = schedule.Lock(self.root / "runs" / "schedule.lock")
        assert wait_for(lambda: (lock.running() or {}).get("pid") == own.pid), "the scheduler never took its lock"
        return own.pid

    def lines(self) -> list[dict[str, Any]]:
        """The desk log's lines."""
        return desk_log(self.root)

    def tree(self) -> dict[str, str]:
        """{path: sha256} of every file of the data's folder."""
        return tree(self.root)

    def only_the_desk_log_changed(self, before: dict[str, str]) -> None:
        """Nothing in the data's folder changed since `before`, but lines added to the desk log: a refusal is on the log, nowhere else."""
        now = self.tree()
        changed = {path for path in set(now) | set(before) if now.get(path) != before.get(path)}
        assert changed <= {DESK_LOG}, f"a refusal wrote {sorted(changed)}"


def gone(pid: int) -> bool:
    """True once a process is no more: waited for up to wait_for's deadline, never longer."""
    return bool(wait_for(lambda: not schedule.pid_alive(pid)))


@contextmanager
def ctrl_c_as_a_launch_has_it() -> Iterator[None]:
    """SIGINT handled while the App runs, as `python3 -m desk` handles it (desk/main.py: Ctrl+C stops the App), so the processes the App
    starts begin with Ctrl+C's default action and stop as Ctrl+C stops them. A test run started in the background (a shell's `&`) has
    SIGINT ignored, and a process keeps an ignored signal across exec: every process the App started would then outlive Ctrl+C and be
    killed, and a run killed writes no record of its stop."""
    if signal.getsignal(signal.SIGINT) is not signal.SIG_IGN:
        yield
        return
    signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)


@contextmanager
def desk_of(settings: Settings, runner: StandIn | None = None, **options: Any) -> Iterator[Desk]:  # noqa: ANN401 - the launch's Options
    """The App over a context of its own, whose processes the stand-in `runner` starts (the plain stand-in when None) and whose launch
    takes these Options; the desk's people saved. The client is closed, then the context stopped and its copy removed, when it ends."""
    with ctrl_c_as_a_launch_has_it():
        context = open_context(settings, Options(runner=runner or StandIn(), **options))
        try:
            assert isinstance(context, DeskApp)
            save_people(context.root)
            with client_of(create_app(settings, context)) as client:
                yield Desk(context, client)
        finally:
            context.stop()
