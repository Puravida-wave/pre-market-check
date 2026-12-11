"""What is at work on the data, as its files say: a run of the agents that a day's status says began and has not ended (and when), the work
that holds a day's lock (the checks, the cite check, a recheck or a job of the scheduler, in any program), and the scheduler that
runs/schedule.lock names. Each is the engine's own reading (premarket/launch/headless.py, premarket/days/lock.py,
premarket/schedule/schedule.py); they
look and never clean."""
from __future__ import annotations

from typing import Any

from premarket.agent import stage as agent_stage
from premarket.days import lock as day_lock
from premarket.launch import headless
from premarket.schedule import schedule

from desk.sources.shape import DataApp


class WorkFiles:
    """What the files say is at work."""

    def __init__(self, app: DataApp) -> None:
        self._app = app

    def agents_at_work(self, day: str) -> bool:
        """True when the day's status says a run of the agents began and has not ended, whoever started it. A day held only by the checks
        or another of the day's steps is not a run of the agents: `steps_at_work` says what holds it."""
        return bool(headless.days_at_work(self._app.root, [day], runs=self._app.runs, steps=False))

    def steps_at_work(self, day: str) -> dict[str, Any] | None:
        """{"pid", "what", "started_at", "work"} of the work that holds the day's lock now, in whatever program it runs, or None when
        nothing holds it."""
        return day_lock.holder(self._app.runs, day)

    def agents_began(self, day: str) -> str | None:
        """When the day's status says the run of the agents at work began (the `at` it was written with, in UTC), or None when the day has
        no run at work, as `agents_at_work` says."""
        status = agent_stage.read_status(self._app.root, day, runs=self._app.runs)
        return status["at"] if status is not None and self.agents_at_work(day) else None

    def scheduler(self) -> dict[str, Any] | None:
        """{"pid", "started_at"} of the live scheduler runs/schedule.lock names, or None when none runs for this folder."""
        return schedule.Lock(self._app.root / schedule.LOCK).running()
