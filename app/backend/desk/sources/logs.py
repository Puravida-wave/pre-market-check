"""The logs under runs/: the guard's log of every call the agents made, the desk's own log, the log of the agents' runs and the
scheduler's log.

Each log is held against the model of its rows where it is read (desk/sources/held.py): a line of the desk log is held against `DeskEvent`,
a run of the agents against `AgentRunRecord`. A line that is not JSON, not an object or not a row of its model is damaged: it is left out of
the tail and counted in `Tail.damaged`, and every answer that shows the log says how many."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from premarket.agent.record import LOG as AGENT_LOG
from premarket.schedule.schedule import LOG as SCHEDULE_LOG
from pydantic import TypeAdapter

from desk.schemas.logs import AgentRunRecord, DeskEvent
from desk.schemas.schedule import ScheduleLogLine
from desk.sources.desk_log import NAME as DESK_LOG
from desk.sources.files import Stretch, Tail, amount_text, is_there, lines_in, number_of, read_stretch, read_tail, read_whole, time_text
from desk.sources.held import fits, keys_of
from desk.sources.shape import DataApp
from desk.sources.unreadable import UnreadableError, unreadable_on_disk_error

GUARD_LOG = ".activity.jsonl"      # what the guard hook writes for every call
LIMIT_BYTES = 512 * 1024           # how much of the end of a log is read
LIMIT_LINES = 500                  # how many of its last lines are shown
AGENT_LOG_LIMIT = 8 * 1024 * 1024  # the biggest log of the agents' runs that is read whole
DESK_EVENT = TypeAdapter(DeskEvent)
AGENT_RUN = TypeAdapter(AgentRunRecord)
SCHEDULE_LINE = TypeAdapter(ScheduleLogLine)
DESK_KEYS = keys_of(DeskEvent)
AGENT_RUN_KEYS = keys_of(AgentRunRecord)
SCHEDULE_LINE_KEYS = keys_of(ScheduleLogLine)


def desk_event(record: dict[str, Any]) -> dict[str, Any]:
    """A line of the desk log as the answer gives it: the keys of `DeskEvent`, a key the line lacks as None, and `blocked` true only when
    the line says true. What a key holds is otherwise as the line holds it, so the model says whether it is what a person did."""
    return {key: (record.get(key) is True if key == "blocked" else record.get(key)) for key in DESK_KEYS}


def run_row(record: dict[str, Any]) -> dict[str, Any]:
    """A run of the agents as the answer gives it: the keys of `AgentRunRecord`, a key the record lacks as None, the two amounts of a
    run, its cost and the budget it was allowed, as texts (see `amount_text`), and its time and the time it was allowed, in the same words
    (see `time_text`), each None when the record holds none. Limits that are not an object stay as they are, so the model says they are
    not limits."""
    limits = record.get("limits")
    minutes = number_of(limits.get("max_minutes")) if isinstance(limits, dict) else None
    if isinstance(limits, dict):
        limits = dict(limits, max_budget_usd=amount_text(limits.get("max_budget_usd")))
    return dict({key: record.get(key) for key in AGENT_RUN_KEYS}, cost_usd=amount_text(record.get("cost_usd")),
                time_used=time_text(record.get("duration_s")), time_allowed=time_text(None if minutes is None else minutes * 60),
                limits=limits)


def scheduler_line(record: dict[str, Any]) -> dict[str, Any]:
    """A line of the scheduler's log as the App reads it: the keys of `ScheduleLogLine` that the line holds. A key the line lacks, or holds
    as null, is not there, as the scheduler leaves out what a run has not got; what a key holds is otherwise as the line holds it."""
    return {key: record[key] for key in SCHEDULE_LINE_KEYS if record.get(key) is not None}


def is_a_desk_line(record: dict[str, Any]) -> bool:
    """True when a line of the desk log is a row of `DeskEvent`."""
    return fits(DESK_EVENT, desk_event(record))


def is_a_run(record: dict[str, Any]) -> bool:
    """True when a line of the log of the agents' runs is a run of a day, and a row of `AgentRunRecord`."""
    return isinstance(record.get("day"), str) and fits(AGENT_RUN, run_row(record))


def is_a_scheduler_run(record: dict[str, Any]) -> bool:
    """True when a line of the scheduler's log is a run (it names its job) and a row of `ScheduleLogLine`."""
    return fits(SCHEDULE_LINE, scheduler_line(record))


def scheduler_tail(root: Path) -> Tail:
    """The end of the scheduler's log: a record for every job it ran or missed, with the day it ran on. The one reading of it, for the
    schedule of GET /controls and GET /scheduler and the timeline of GET /logs."""
    return read_tail(root / SCHEDULE_LOG, LIMIT_BYTES, LIMIT_LINES, is_a_scheduler_run)


def runs_of(tail: Tail, day: str | None = None) -> list[dict[str, Any]]:
    """The runs a tail of the agents' log holds, as they were recorded, oldest first: those of one day, or of every day when none is
    given."""
    return [record for _, record in tail.lines if day in (None, record["day"])]


def runs_shown(tail: Tail, day: str) -> list[dict[str, Any]]:
    """The runs of a day as the page shows them, oldest first (see `run_row`). The cost is Claude Code's estimate, not a bill."""
    return [run_row(record) for record in runs_of(tail, day)]


@unreadable_on_disk_error
class LogFiles:
    """The ends of the logs, and the runs of the agents."""

    def __init__(self, app: DataApp) -> None:
        self._runs = app.runs
        self._root = app.root

    def guard_tail(self) -> Tail:
        """The end of the guard's log."""
        return read_tail(self._runs / GUARD_LOG, LIMIT_BYTES, LIMIT_LINES)

    def desk_tail(self) -> Tail:
        """The end of what people did in the dashboard."""
        return read_tail(self._runs / DESK_LOG, LIMIT_BYTES, LIMIT_LINES, is_a_desk_line)

    def guard_stretch(self) -> Stretch:
        """The guard's log as the live log reads it: its last whole lines, where each begins and where they end."""
        return read_stretch(self._runs / GUARD_LOG, LIMIT_BYTES)

    def desk_stretch(self) -> Stretch:
        """The desk log as the live log reads it: its last whole lines, where each begins and where they end."""
        return read_stretch(self._runs / DESK_LOG, LIMIT_BYTES, is_a_desk_line)

    def schedule_tail(self) -> Tail:
        """The end of the scheduler's log: a record for every job it ran or missed, with the day it ran on."""
        return scheduler_tail(self._root)

    def agent_tail(self) -> Tail:
        """The runs of the agents on record, of every day, oldest first, whole (a Tail with nothing before it): the lines that are not runs
        are counted in `damaged`. A log that is not there is no runs. A log that is there and cannot be read, one that vanished since it
        was seen included, or holds lines and no run, or is too big to read whole, is UnreadableError: damage never reads as no runs."""
        log = self._root / AGENT_LOG
        if not is_there(log):
            return Tail((), False, 0, 0, AGENT_LOG_LIMIT, log.name)         # the log is written by the first run: no log, no run
        data = read_whole(log, AGENT_LOG_LIMIT, "the runs of the agents").encode("utf-8")
        found, damaged = lines_in(data, 0, is_a_run)
        if damaged and not found:
            raise UnreadableError(f"{AGENT_LOG} has no line that can be read as a run, so the runs of the agents are not shown.")
        return Tail(tuple(found), False, damaged, len(data), AGENT_LOG_LIMIT, log.name)
