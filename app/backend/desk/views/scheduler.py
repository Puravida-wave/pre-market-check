"""GET /scheduler: the scheduler for the App's root. Whether one runs (runs/schedule.lock, or the process this App started) and whether it
is this App's, then the jobs, the next runs and the last ten on record as `python3 -m premarket schedule show` and `status` give them. A job
that starts the agents says so, with the cost a run may use (the job card's limit, as text). A schedule that cannot be read is null with
one sentence in `problem`: never a schedule with no jobs."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.schedule.schedule import STATUS_LINES

from desk.sources.processes import SCHEDULER
from desk.sources.unreadable import UnreadableError

if TYPE_CHECKING:
    from desk.core.context import DeskApp

AGENT_STEPS = ("agent", "recheck")      # the steps of a job that start Claude Code
FROM_THE_SCHEDULE = ("jobs", "next", "last", "is_example", "timezone")


def scheduler_answer(app: DeskApp) -> dict[str, Any]:
    """The answer of GET /scheduler, and of a start or a stop of it."""
    own = app.processes.at_work(SCHEDULER)
    holder = app.source.work.scheduler()
    shown, problem = schedule_shown(app)
    answer = {"running": own is not None or holder is not None, "ours": own is not None,
              "started_at": own.started_at if own is not None else (holder or {}).get("started_at"),
              "started_by": own.by if own is not None else None, "problem": problem}
    return dict(answer, **shown)


def schedule_shown(app: DeskApp) -> tuple[dict[str, Any], str | None]:
    """(the parts of the answer that come from config/schedule.json and the log, the sentence of what could not be read or None)."""
    try:
        shown = app.source.config.schedule(last=STATUS_LINES)
    except UnreadableError as problem:
        return dict.fromkeys(FROM_THE_SCHEDULE), str(problem)
    jobs, problem = jobs_shown(app, shown["jobs"])
    return dict({key: shown[key] for key in FROM_THE_SCHEDULE}, jobs=jobs), problem


def jobs_shown(app: DeskApp, jobs: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], str | None]:
    """The jobs, each saying whether it starts the agents and, when it does, the cost a run may use. When the job card cannot be read that
    cost is null, and the sentence says why."""
    budget, problem = None, None
    if any(step in AGENT_STEPS for job in jobs for step in job["steps"]):
        try:
            budget = app.source.config.run_limits_shown()["max_budget_usd"]
        except UnreadableError as unreadable:
            problem = str(unreadable)
    shown = []
    for job in jobs:
        starts = any(step in AGENT_STEPS for step in job["steps"])
        shown.append(dict(job, starts_agents=starts, max_budget_usd=budget if starts else None))
    return shown, problem
