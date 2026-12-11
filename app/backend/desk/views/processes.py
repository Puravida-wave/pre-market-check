"""GET /processes and GET /processes/{id}: the processes the App started since it started (desk/sources/registry.py), each with its
title, who started it and when, the seconds it has run, where it stands or how it ended in one sentence, the checks' steps, and the end
of what it printed. The server words and counts all of it; the page computes nothing."""
from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from desk.core.context import DeskApp
    from desk.sources.registry import Seen, Step

TAIL = 20                  # the lines of output the list gives of each process: its last ones
TITLE = MappingProxyType({"checks": "Run the checks", "agents": "Run of the agents", "recheck": "Recheck", "scheduler": "Scheduler",
                          "terminal": "Terminal: %s", "score": "Score the run", "path": "Check the path", "saved_run": "Load the saved run",
                          "reset": "Make the sandbox again"})
RUNNING = MappingProxyType({
    "agents": "The agents are working on {day}.",
    "recheck": "The recheck of {day} is running.",
    "scheduler": "The scheduler is running: it starts each job of the schedule at its time.",
    "terminal": "The line is running. It is stopped if it runs past {minutes:g} minutes.",
    "score": "The run of {day} is being scored against its answer key.",
    "path": "The path of the agents for {day} is being checked.",
    "saved_run": "The saved run of {day} is being loaded, then the number check and the path check run over it.",
    "reset": "The sandbox is being made again from the repo.",
})
STEP_RUNNING = "Step %d of %d is running: %s."
STEPS_WRITTEN = "All %d steps are done, and the run's record is being written."
ANSWERED = MappingProxyType({
    "checks": "The checks ran, steps 1 to 6.",
    "score": "The run was scored against its answer key.",
    "path": "The path check ran.",
    "saved_run": "The saved run was loaded, and the number check and the path check ran over it.",
    "reset": "The sandbox was made again from the repo.",
})
EXITED = "It ended with exit code 0."
FAILED = "It failed: it ended with exit code %d."
KILLED = "It failed: it did not end when asked, and was killed."
STOPPED_BY = "%s stopped it."
STOPPED_AT_THE_LIMIT = "It was stopped at its time limit of %g minutes."
STOPPED_WITH_THE_APP = "It was stopped when the App stopped."


def processes_answer(app: DeskApp, day: str) -> dict[str, Any]:
    """The answer of GET /processes: the processes the App holds about the day and about no day, the newest first. Nothing here is read
    from a file, so no part can be missing."""
    seen = [one for one in app.registry.all() if one.opened.day in (day, None)]
    return {"processes": [process_shown(app, one) for one in seen], "problems": []}


def process_answer(app: DeskApp, number: str) -> dict[str, Any] | None:
    """The answer of GET /processes/{id}: the process and the end of what it printed, or None when the App knows no process by that id."""
    one = app.registry.one(number)
    if one is None:
        return None
    return dict(process_shown(app, one), truncated=one.truncated, output=one.output)


def process_shown(app: DeskApp, one: Seen) -> dict[str, Any]:
    """One process as the list gives it."""
    lines = one.output.splitlines()
    opened = one.opened
    return {"id": one.id, "kind": opened.kind, "title": title_of(opened.kind, opened.line), "day": opened.day, "by": opened.by,
            "started_at": one.started_at, "ended_at": one.ended_at, "seconds": one.seconds, "state": one.state,
            "sentence": sentence_of(app, one), "steps": steps_shown(one) if opened.steps else None, "output_tail": lines[-TAIL:],
            "truncated": one.truncated or len(lines) > TAIL}


def title_of(kind: str, line: str | None) -> str:
    """The process's title: what a person started, in the words of the button or the line they typed."""
    return TITLE[kind] % line if kind == "terminal" else TITLE[kind]


def steps_shown(one: Seen) -> list[dict[str, Any]]:
    """Each step with where it stands: done once the engine printed its line; the first one not done is running while the process runs,
    or failed when it failed; the rest wait."""
    first = next((step.n for step in one.steps if step.summary is None), None)
    return [{"n": step.n, "name": step.name, "state": step_state(one, step, first), "summary": step.summary} for step in one.steps]


def step_state(one: Seen, step: Step, first: int | None) -> str:
    """Where one step stands; `first` is the number of the first step not done, or None when every step is done."""
    if step.summary is not None:
        return "done"
    if step.n == first and one.state in ("running", "failed"):
        return one.state
    return "waiting"


def sentence_of(app: DeskApp, one: Seen) -> str:
    """Where the process stands now, or how it ended, in one plain sentence."""
    if one.state == "running":
        return running_sentence(app, one)
    if one.state == "stopped":
        return stopped_sentence(app, one)
    if one.state == "done":
        return ANSWERED.get(one.opened.kind, EXITED)
    if one.said is not None:
        return one.said
    return FAILED % one.code if one.code is not None else KILLED


def running_sentence(app: DeskApp, one: Seen) -> str:
    """Where a process that runs stands: the checks by their step, the rest by what they do."""
    if one.opened.steps:
        at = next((step for step in one.steps if step.summary is None), None)
        return STEP_RUNNING % (at.n, len(one.steps), at.name) if at is not None else STEPS_WRITTEN % len(one.steps)
    return RUNNING[one.opened.kind].format(day=one.opened.day, minutes=app.terminal.minutes)


def stopped_sentence(app: DeskApp, one: Seen) -> str:
    """Who or what stopped a process: a saved person, its time limit, or the App as it stopped."""
    stop = one.stop
    if stop is not None and stop.by is not None:
        return STOPPED_BY % stop.by
    if stop is not None and stop.limit:
        return STOPPED_AT_THE_LIMIT % app.terminal.minutes
    return STOPPED_WITH_THE_APP
