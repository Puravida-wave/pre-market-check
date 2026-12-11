"""The schedule of the checks, as `python3 -m premarket schedule show` and `status` give it (premarket/schedule/schedule.py
`schedule_view`): its
jobs, the runs to come and the last runs on record. GET /logs and GET /controls show it whole; GET /scheduler, and its start and stop, show
its parts beside the jobs (desk/schemas/processes.py)."""
from __future__ import annotations

from typing import NotRequired

from pydantic import JsonValue, with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT


@with_config(STRICT)
class ScheduleJob(TypedDict):
    """A job: its time of day (HH:MM in the schedule's zone) and the steps it runs."""

    name: str
    at: str
    steps: list[str]


@with_config(STRICT)
class ScheduledRun(TypedDict):
    """A run to come: its job, its time in UTC, and the same moment in the schedule's own zone ("Thu 5 Nov 07:00 UTC")."""

    job: str
    at: str
    local: str


@with_config(STRICT)
class ScheduleRunOnRecord(TypedDict):
    """A run of the scheduler's log, oldest first. A field the line does not hold is absent: a run that has not ended has no
    `finished_at`."""

    job: str
    outcome: NotRequired[str]
    started_at: NotRequired[str]
    finished_at: NotRequired[str]
    scheduled_for: NotRequired[str]


@with_config(STRICT)
class ScheduleLogLine(ScheduleRunOnRecord):
    """A line of the scheduler's log as the App reads it (desk/sources/logs.py): a run, with the day it ran on, how it was started
    (`schedule`, or by hand) and the steps it ran. The scheduler writes more (what waited, a note, the exit code of each step): the App
    reads none of that."""

    day: NotRequired[str]
    trigger: NotRequired[str]
    steps: NotRequired[list[JsonValue]]


@with_config(STRICT)
class Schedule(TypedDict):
    """When the checks run by themselves. `is_example` is true while the desk has no schedule of its own and the example is read."""

    is_example: bool
    timezone: str
    jobs: list[ScheduleJob]
    next: list[ScheduledRun]
    last: list[ScheduleRunOnRecord]
