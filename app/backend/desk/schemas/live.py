"""The live log of a day (GET /api/live, desk/views/live.py): what still runs, and one list of lines from every source at once, oldest
first: what each process the App started printed, the checks' steps, the agents' own words and how their run ended, the guard's calls and
the stop check, the desk log, and when each process started and how it ended. A cursor given back gets only the lines since."""
from __future__ import annotations

from typing import Literal

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT, Problem
from desk.schemas.endpoints import DAY, Endpoint, Field
from desk.schemas.processes import ProcessKind

LineSource = Literal["output", "step", "agent", "guard", "hook", "desk", "process"]
Tone = Literal["info", "done", "blocked", "failed"]
AFTER = Field("after", "The cursor of an earlier answer: only the lines since it are given. Without it, the latest 200 lines of the day.")


@with_config(STRICT)
class RunningStep(TypedDict):
    """The step a process is at: its number, how many steps it has, and its name in workflow.json."""

    number: int
    of: int
    name: str


@with_config(STRICT)
class Running(TypedDict):
    """A process the App started that still runs: its id in GET /processes, what it is, its title, who started it, when, the seconds it
    has run, the step it is at (null for a kind with no steps, or once every step is done), where it stands in one sentence (as GET
    /processes says it), and whether a person can stop it here (a run of the agents, a recheck and the scheduler)."""

    process: str
    kind: ProcessKind
    title: str
    by: str | None
    started_at: str
    seconds: int
    step: RunningStep | None
    sentence: str
    can_stop: bool


@with_config(STRICT)
class LiveLine(TypedDict):
    """One line of the live log: its id (the same on every read), when it happened (null when its log line holds no time), the process
    it is of (null for the guard's, the stop check's and the desk log's lines), where it comes from, who did it (null when nobody is
    named), what happened in one clipped line, and its tone. `ref` is the `ref` of the row of GET /logs this line is: given for the lines
    of the guard's log (the guard's and the stop check's) and the desk log's lines about the day; null for a desk line about no day, which
    GET /logs does not show, and for every other source. GET /logs shows a call that names no day once the record of its run names the
    run's session: until then the key has no row there."""

    id: str
    at: str | None
    process: str | None
    source: LineSource
    who: str | None
    text: str
    tone: Tone
    ref: str | None


@with_config(STRICT)
class Live(TypedDict):
    """GET /api/live: the day, the cursor to give back as `after`, what still runs (of the day and of no day, the newest first), the lines
    (oldest first; at most 500, the latest 200 without a cursor), how many lines after the cursor this answer does not give (let go by a
    process's bounded output, or older than the 500 it holds), and the parts that could not be read."""

    day: str
    cursor: str
    running: list[Running]
    lines: list[LiveLine]
    missed: int
    problems: list[Problem]


ENDPOINTS = (Endpoint("GET", "/api/live", Live, query=(DAY, AFTER)),)
