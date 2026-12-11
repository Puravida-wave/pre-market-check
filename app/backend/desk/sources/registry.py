"""The processes this App started since it started, every kind in one list, so a person sees what runs now, who started it, since when,
how far it got, what it printed and how it ended (GET /processes, desk/views/processes.py).

A command the App runs within the request that asked for it (the checks, the score, the path check, the saved run, the reset of the copy:
desk/services/tools.py) is opened as it begins, after its line is on the desk log, and closed with its answer or its refusal; the checks
say each of their six steps the moment it is done. A child process (a run of the agents, a recheck, the scheduler, a line of the
Terminal: desk/sources/processes.py) is opened when it is started, keeps what it prints, and is closed once it has ended and what follows
its end is done.

It is kept in memory for the life of the App, and bounded: the newest KEEP are kept and the older ones let go, never one that runs; what
each printed is its last 64 KB of lines (desk/sources/output.py). Every part is changed and read under one lock, so a read while a process
runs sees it as it stands, whole. Each moment of a process (its start, each step done, its end) is kept with when it was heard on the
monotonic clock, as each line it printed is, so the live log (GET /api/live) puts them all in the order the App heard them."""
from __future__ import annotations

import itertools
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from premarket.core.timeutil import now_z

from desk.sources.output import Output, Since

KEEP = 50                  # the processes kept: the newest, and every one that runs
NUMBERED = "p%d"           # an id: opaque to the page, never used twice while the App runs
LAUNCH_BYTES = 4           # the random bytes that tell one launch of the App from the next (a cursor of the live log names its launch)
State = Literal["running", "done", "failed", "stopped"]


@dataclass(frozen=True)
class Opened:
    """What a process is as it begins: its kind ("checks", "recheck", "agents", "scheduler", "terminal", "score", "path", "saved_run" or
    "reset"), the day it is about (None: no day), the saved person who started it (None: the saved run, which takes no name), the line a
    person typed (a line of the Terminal, as the desk log keeps it; else None), and the names of its steps in order (none for a kind that
    has no steps)."""

    kind: str
    day: str | None
    by: str | None
    line: str | None = None
    steps: tuple[str, ...] = ()


@dataclass(frozen=True)
class Step:
    """A step of a process: its number, its name, and once it is done (each None until then) the engine's line for it, when it was done
    (ISO 8601 UTC, and on the monotonic clock in nanoseconds) and the number of the printed line it was heard in (None when it was done
    by the record's own line, which was not printed)."""

    n: int
    name: str
    summary: str | None = None
    at: str | None = None
    heard: int | None = None
    line: int | None = None


@dataclass(frozen=True)
class Stop:
    """Why a process was stopped: by a saved person (`by`), at its time limit (`limit`), or, with neither, when the App stopped."""

    by: str | None = None
    limit: bool = False


@dataclass(frozen=True)
class Seen:
    """One process as it stands at the moment it was read. `number` is its place among those the App started, from 1. `seconds` is how
    long it has run, or ran in all once it ended. `heard` and `ended_heard` are its start and its end on the monotonic clock, in
    nanoseconds. `code` is a child's exit code (None for a command of the App's own request, and for a child that outlived the kill);
    `said` is the refusal of a command that did not finish; `stop` says who or what stopped it; `output` is the end of what it printed,
    `truncated` true when it printed more than that."""

    id: str
    number: int
    opened: Opened
    started_at: str
    ended_at: str | None
    seconds: int
    state: State
    steps: tuple[Step, ...]
    code: int | None
    said: str | None
    stop: Stop | None
    output: str
    truncated: bool
    heard: int
    ended_heard: int | None


@dataclass
class Entry:
    """One process while the registry holds it. Only the registry changes it, under its lock."""

    id: str
    number: int
    opened: Opened
    started_at: str
    began: float
    heard: int
    output: Output
    steps: list[Step] = field(default_factory=list)
    ended_at: str | None = None
    ended: float | None = None
    ended_heard: int | None = None
    state: State = "running"
    code: int | None = None
    said: str | None = None
    stop: Stop | None = None


class Registry:
    """The processes this App started, the newest last as they are held. `clock` counts the seconds a process runs (time.monotonic)."""

    def __init__(self, keep: int = KEEP, clock: Callable[[], float] = time.monotonic) -> None:
        self.launch = secrets.token_hex(LAUNCH_BYTES)    # this launch, at random: its processes are numbered from 1, as the next one's are
        self._keep = keep
        self._clock = clock
        self._lock = threading.Lock()
        self._numbers = itertools.count(1)
        self._issued = 0
        self._held: dict[str, Entry] = {}

    def hold(self, opened: Opened, output: Output | None = None, at: str | None = None) -> str:
        """Hold a process that begins now, and answer its id. `output` is where a child's printing is kept; a command of the App's own
        request is given a place of its own, filled by `printed`. `at` is when it began, as its starter tells it (ISO 8601 UTC), else
        now."""
        steps = [Step(n, name) for n, name in enumerate(opened.steps, start=1)]
        with self._lock:
            self._issued = next(self._numbers)
            number = NUMBERED % self._issued
            self._held[number] = Entry(number, self._issued, opened, at or now_z(), self._clock(), time.monotonic_ns(),
                                       output or Output(), steps)
            self._let_go()
        return number

    def issued(self) -> int:
        """How many processes the App started since it started: the number of the newest."""
        with self._lock:
            return self._issued

    def _let_go(self) -> None:
        """Let go of the oldest processes that have ended, so at most `keep` are held, but never one that runs."""
        over = len(self._held) - self._keep
        ended = [number for number, entry in self._held.items() if entry.state != "running"]
        for number in ended[:max(over, 0)]:
            del self._held[number]

    def printed(self, number: str, line: str) -> int | None:
        """Keep a line a command of the App's own request printed, and answer its number among the lines with text the process printed
        (None when the line is blank, or the App holds no process by that id)."""
        with self._lock:
            entry = self._held.get(number)
        return entry.output.add(line) if entry is not None else None

    def step_done(self, number: str, n: int, summary: str, line: int | None = None) -> None:
        """Step `n` is done, with the engine's line for it, heard in the printed line `line` (None: the record's own line). Only the
        next step not yet done can be: the steps are done in order."""
        with self._lock:
            entry = self._held.get(number)
            waiting = [at for at, step in enumerate(entry.steps) if step.summary is None] if entry is not None else []
            if entry is not None and waiting and entry.steps[waiting[0]].n == n:
                entry.steps[waiting[0]] = Step(n, entry.steps[waiting[0]].name, summary, now_z(), time.monotonic_ns(), line)

    def stopping(self, number: str, stop: Stop) -> None:
        """A process is being stopped, and why: when it ends, it ended stopped. The first reason given is kept."""
        with self._lock:
            entry = self._held.get(number)
            if entry is not None and entry.stop is None and entry.state == "running":
                entry.stop = stop

    def answered(self, number: str) -> None:
        """A command of the App's own request finished, and was answered."""
        self._end(number, "done")

    def refused(self, number: str, said: str) -> None:
        """A command of the App's own request did not finish: `said` is the refusal's sentence."""
        self._end(number, "failed", said=said)

    def exited(self, number: str, code: int | None) -> None:
        """A child ended with its exit code (None: it outlived the kill), and what follows its end is done: stopped when it was being
        stopped, else done for exit code 0 and failed for any other."""
        with self._lock:
            entry = self._held.get(number)
            stopped = entry is not None and entry.stop is not None
        self._end(number, "stopped" if stopped else "done" if code == 0 else "failed", code=code)

    def _end(self, number: str, state: State, code: int | None = None, said: str | None = None) -> None:
        with self._lock:
            entry = self._held.get(number)
            if entry is None or entry.state != "running":
                return
            entry.state, entry.code, entry.said = state, code, said
            entry.ended_at, entry.ended, entry.ended_heard = now_z(), self._clock(), time.monotonic_ns()
            self._let_go()

    def all(self) -> list[Seen]:
        """Every process held, the newest first."""
        with self._lock:
            entries = list(reversed(self._held.values()))
            moment = self._clock()
            return [self._seen(entry, moment) for entry in entries]

    def one(self, number: str) -> Seen | None:
        """The process with this id, or None when the App started none by it, or let it go."""
        with self._lock:
            entry = self._held.get(number)
            return self._seen(entry, self._clock()) if entry is not None else None

    def heard(self, number: str, after: int) -> Since | None:
        """What the process printed after its line `after` (desk/sources/output.py), or None when the App holds no process by that id."""
        with self._lock:
            entry = self._held.get(number)
        return entry.output.since(after) if entry is not None else None

    @staticmethod
    def _seen(entry: Entry, moment: float) -> Seen:
        output, truncated = entry.output.so_far()
        seconds = int((entry.ended if entry.ended is not None else moment) - entry.began)
        return Seen(entry.id, entry.number, entry.opened, entry.started_at, entry.ended_at, max(seconds, 0), entry.state,
                    tuple(entry.steps), entry.code, entry.said, entry.stop, output, truncated, entry.heard, entry.ended_heard)
