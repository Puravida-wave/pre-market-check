"""The scheduler a saved person starts for the App's root, and stops: `python3 -m premarket schedule start --root <root>`, as they would
start it in a terminal (desk/sources/processes.py). It runs each job of config/schedule.json at its time until a person stops
it or the App stops. Every check comes first, then the line on the desk log, then the start, which waits to see the scheduler take its
lock."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.practice.common import ApiError

from desk.services.who import need_saved
from desk.services.words import SCHEDULER_STARTED, SCHEDULER_STOPPED
from desk.sources.processes import SCHEDULER, CannotStartError
from desk.sources.unreadable import UnreadableError
from desk.views.scheduler import scheduler_answer

if TYPE_CHECKING:
    from desk.core.context import DeskApp

RUNS_HERE = "The scheduler this App started already runs (since %s, started by %s). Only one runs at a time. Nothing was started."
RUNS_THERE = ("A scheduler already runs for this folder (process %s, since %s), started in a terminal. Only one runs at a time. "
              "Nothing was started.")
NOT_OURS = ("The scheduler that runs for this folder (process %s, since %s) was not started by this App: stop it with Ctrl+C in the "
            "terminal it runs in. Nothing was changed.")
NONE_RUNS = "No scheduler runs for this folder, so there is nothing to stop. Nothing was changed."
ONLY_THE_EXAMPLE = ("There is no config/schedule.json, so the desk has no schedule of its own: the jobs shown are the example's "
                    "(config/schedule.example.json). Copy the example to config/schedule.json and change the copy, then start the "
                    "scheduler. Nothing was started.")
TAKEN_FIRST = ("Another scheduler took runs/schedule.lock first, so this one stopped at once. Only one runs at a time. Nothing else was "
               "started.")
ENDED_AT_ONCE = ("The scheduler stopped as soon as it started (exit code %s). `python3 -m premarket schedule show` says why. Nothing "
                 "else was started.")


def need_no_scheduler(app: DeskApp) -> None:
    """Refuse (409 `scheduler_running`) while a scheduler runs for this root, from here or from a terminal."""
    own = app.processes.at_work(SCHEDULER)
    if own is not None:
        raise ApiError(409, "scheduler_running", RUNS_HERE % (own.started_at, own.by))
    holder = app.source.work.scheduler()
    if holder is not None:
        raise ApiError(409, "scheduler_running", RUNS_THERE % (holder["pid"], holder.get("started_at") or "an unknown time"))


def need_schedule(app: DeskApp) -> None:
    """Refuse (409 `no_schedule`) when the desk has no schedule of its own to run: config/schedule.json is not there (the example's jobs
    are not the desk's), or it cannot be read, with the scheduler's own sentence for why."""
    try:
        shown = app.source.config.schedule()
    except UnreadableError as problem:
        raise ApiError(409, "no_schedule", f"{problem} Nothing was started.") from problem
    if shown["is_example"]:
        raise ApiError(409, "no_schedule", ONLY_THE_EXAMPLE)


def start_scheduler(app: DeskApp, body: dict[str, Any]) -> dict[str, Any]:
    """A saved person starts the scheduler for the App's root. It answers as GET /scheduler does, once the scheduler holds its lock, with
    the scheduler's id in the App's list of processes."""
    who = need_saved(app, body)
    need_no_scheduler(app)
    need_schedule(app)
    app.store.say(who["name"], "command", SCHEDULER_STARTED)
    try:
        started = app.processes.start(SCHEDULER, "scheduler", who["name"])
    except CannotStartError as problem:
        app.store.add("person", who["name"], "blocked", str(problem), blocked=True)
        raise ApiError(503, "engine_not_started", str(problem)) from problem
    code = app.processes.settled(SCHEDULER, lambda: (app.source.work.scheduler() or {}).get("pid") == started.pid)
    if code is not None:
        refusal = ApiError(409, "scheduler_running", TAKEN_FIRST) if code == 1 else ApiError(409, "no_schedule", ENDED_AT_ONCE % code)
        app.store.add("person", who["name"], "blocked", refusal.message, blocked=True)
        raise refusal
    return dict(scheduler_answer(app), process=started.process)


def stop_scheduler(app: DeskApp, body: dict[str, Any]) -> dict[str, Any]:
    """A saved person stops the scheduler this App started, as Ctrl+C stops it, and waits until it is gone. It answers as GET /scheduler."""
    who = need_saved(app, body)
    if app.processes.at_work(SCHEDULER) is None:
        holder = app.source.work.scheduler()
        if holder is not None:
            raise ApiError(409, "not_ours", NOT_OURS % (holder["pid"], holder.get("started_at") or "an unknown time"))
        raise ApiError(409, "nothing_running", NONE_RUNS)
    app.store.say(who["name"], "command", SCHEDULER_STOPPED)
    app.processes.stop(SCHEDULER, who["name"])
    return scheduler_answer(app)
