"""The context: what every request of one launch shares, and how an endpoint gets it.

DeskApp is one launch of the App over one folder of data, the sandbox's copy of the repo or the repo itself in real mode, made from the
launch's Settings: the desk log, the guard that lets requests read the copy while a reset waits, the processes the App started, the seam
that reads the files and the scrubber that takes this machine out of an answer. An endpoint asks for it as a FastAPI dependency:

    def get_meta(ctx: Context) -> Meta: ...
"""
from __future__ import annotations

import copy
import threading
import time
from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Annotated, Any, Protocol

from fastapi import Depends, Request
from premarket.practice.app import REPO_ROOT, DayLocks, hosts_of, origins_of, read_workflow
from premarket.practice.common import Scrubber

from desk.core.changes import CHANGE_WAIT
from desk.services.history import after_process
from desk.settings import REAL, SANDBOX, Settings
from desk.sources import Source
from desk.sources.copy_guard import CopyGuard
from desk.sources.desk_log import LIMIT_BYTES, DeskLog, Store
from desk.sources.history import HistoryFiles
from desk.sources.processes import SCHEDULER, EngineRunner, Processes, Runner, Started
from desk.sources.registry import Registry
from desk.sources.sandbox import RESET_WAIT, Sandbox
from desk.sources.start import opening_day
from desk.sources.terminal import LINE_SECONDS, Terminal

if TYPE_CHECKING:
    from pathlib import Path

    from premarket.practice.places import Places


@dataclass(frozen=True)
class Options:
    """What a launch may change that is neither the data nor its Settings: how long a reset waits for readers, the desk log's size limit
    in bytes, the clock (in seconds) the wall's counting uses, the runner that gives the words of the processes the App starts for a person
    (the real commands, or a stand-in in the tests), how long a line of the Terminal may run, and how long a change waits for the one
    before it (desk/core/changes.py), in seconds."""

    reset_wait: float = RESET_WAIT
    log_limit: int = LIMIT_BYTES
    clock: Callable[[], float] = time.monotonic
    runner: Runner = field(default_factory=EngineRunner)
    line_seconds: float = LINE_SECONDS
    change_wait: float = CHANGE_WAIT


class Agent:
    """The agents, as the shared server code and the steps read them: what is at work on a day. A run or a recheck this App started is
    known by its process. A run another program began (`./pm agent`, the schedule) is known by the day's status, as the seam reads it:
    in real mode always, and in a sandbox only while the scheduler this App started works in the copy, because nothing else starts a run
    there and a status the copy took from the repo tells of a run on the repo."""

    def __init__(self, app: DeskApp, watches: bool) -> None:
        self._app = app
        self._watches = watches

    def busy_with(self, name: str) -> bool:
        """True when a run is at work on this day."""
        return self.at_work_on(name) is not None

    def at_work_on(self, name: str) -> str | None:
        """What is at work on this day: "run" for a run of the agents, "recheck" for a recheck, or None."""
        own = self._app.processes.at_work(("agents", name))
        if own is not None:
            return own.kind
        watched = self._watches or self._app.processes.at_work(SCHEDULER) is not None
        return "run" if watched and self._app.source.work.agents_at_work(name) else None


class DeskApp:
    """What every request of one launch shares. Its parts, each used by the code that serves a request:

    mode: SANDBOX or REAL. root, inputs, runs: the folders of the data (the copy's in a sandbox). dist: the folder of the built screens.
    token and port: the launch's token and the port it is bound to. scrub: takes this machine out of a text. log: the desk log, where
    every change and every refusal is a line. store: where a change's lines go: the desk log, or the lines of one change (for_a_change).
    history: the history of the root, brought up to date after the App wrote. registry: every process the App started since it started,
    the commands of its own requests (the checks, the score, the path check, the saved run, the reset) and the processes of its own, as
    GET /processes lists them. processes: what the App started for a person (runs of the agents, rechecks, the scheduler, lines of the
    Terminal). terminal: the Terminal's lines, judged by the guard hook and run. agent: what
    is at work on a day. guard: lets requests read the copy and one replace it. sandbox: the copy, or None in real mode. source: the seam
    that reads the files. write_lock: one change to the desk's files at a time. opening_day: the day a request is about when it names none.
    places: the places that run beside this App (`python3 -m desk --with-practice`), or None when it runs alone. real_record: the App keeps
    the desk's real record, so the real time is what a hold or trade says as `at` (the workshop app tells a story instead)."""

    real_record = True

    def __init__(self, settings: Settings, options: Options) -> None:
        self.mode = settings.mode
        self.opening_day = opening_day(settings.root, settings.day)
        self.sandbox = Sandbox(settings.root, options.reset_wait) if settings.mode == SANDBOX else None
        self.root = self.sandbox.root if self.sandbox is not None else settings.root.resolve()
        self.inputs = self.root / "inputs"
        self.runs = self.root / "runs"
        self.dist = settings.dist
        self.token = settings.token
        self.port = settings.port
        self.places: Places | None = None
        self.scrub = Scrubber(*self._known_folders(settings.root))
        self.log = DeskLog(self.runs, self.scrub, options.log_limit, options.clock)
        self.store: Store = self.log
        self.guard = CopyGuard()
        self.write_lock = threading.RLock()
        self.change_wait = options.change_wait
        self._day_locks = DayLocks()
        self.history = HistoryFiles(self.root)
        self.registry = Registry()
        self.processes = Processes(self.root, options.runner, self.registry, ended=self._ended)
        self.terminal = Terminal(self.root, self.processes, options.runner, options.line_seconds)
        self.agent = Agent(self, watches=settings.mode == REAL)
        self.source = Source(self, self.opening_day)

    def _known_folders(self, repo: Path) -> list[Path]:
        """The folders of this machine that no answer may name: the repo, the code's own folder and the sandbox's folders."""
        found = [self.root, repo, REPO_ROOT]
        return [*found, self.sandbox.folder, self.sandbox.given] if self.sandbox is not None else found

    def _ended(self, started: Started) -> None:
        """What follows the end of a process this App started (desk/services/history.py)."""
        after_process(self, started)

    def for_a_change(self, lines: Store) -> DeskApp:
        """This desk as one change sees it: every part is this desk's own, except `store`, which keeps the change's lines until the change
        is done (desk/core/changes.py)."""
        changing = copy.copy(self)
        changing.store = lines
        return changing

    def day_lock(self, name: str) -> AbstractContextManager[Any]:
        """The lock of one day: two requests never change the files of the same day at once."""
        return self._day_locks.of(name)

    def workflow(self) -> dict[str, Any]:
        """workflow.json of the data's folder, or the refusal that says it is missing."""
        found: dict[str, Any] = read_workflow(self.root)
        return found

    def story_moment(self, name: str, day: str | None = None) -> str | None:
        """The practice story's time of one thing a person records, on a sample day only: the seam says which days those are."""
        return self.source.days.story_moment(name, day)

    def stop(self) -> None:
        """Called when serving has ended: every process the App started is stopped, and the history takes in what it wrote, then the
        sandbox's copy and its folder are removed. Doing it twice is harmless."""
        self.processes.stop_all()
        if self.sandbox is not None:
            self.sandbox.remove()

    @property
    def hosts(self) -> tuple[str, ...]:
        """The Host headers a request may carry."""
        return tuple(hosts_of(self.port))

    @property
    def origins(self) -> tuple[str, ...]:
        """The Origin headers a page of this server carries."""
        return tuple(origins_of(self.port))


class DeskContext(Protocol):
    """What the wall, the lifespan and the tests read of a launch's context. The endpoints read the rest of DeskApp."""

    mode: str
    root: Path
    dist: Path
    token: str
    port: int
    log: DeskLog
    guard: CopyGuard
    scrub: Callable[[str], str]
    sandbox: Sandbox | None
    source: Source
    processes: Processes

    @property
    def hosts(self) -> Iterable[str]:
        """The Host headers the wall lets in: 127.0.0.1 and localhost at the launch's port."""

    @property
    def origins(self) -> Iterable[str]:
        """The Origins a change may come from: the App's own page at the launch's port."""

    def stop(self) -> None:
        """Stop what the launch started, and remove its sandbox copy."""


def open_context(settings: Settings, options: Options | None = None) -> DeskApp:
    """The context of one launch, its sandbox copy made when the mode is sandbox. `options` change what is not the data (a stand-in
    runner, a smaller desk log in a test). The caller stops it: `context.stop()` stops what the App started and removes the copy. Raises
    StartRefusedError (no such day) and SandboxError (the copy could not be made), each one sentence for a person."""
    return DeskApp(settings, options or Options())


def get_context(request: Request) -> DeskApp:
    """The dependency: the context of the App that got the request."""
    context: DeskApp = request.app.state.context
    return context


Context = Annotated[DeskApp, Depends(get_context)]
