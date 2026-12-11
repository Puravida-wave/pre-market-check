"""The run GET /agents is about: the day's latest run of the agents or recheck, as the log of the runs records it once it has ended, or as
it stands while it works (the log is written when a run ends, so a run at work has only its mode and the time it began)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from desk.views.timeline import AGENTS_STEP, moment_of

OUTCOMES = ("done", "stopped", "failed")       # how the runner says a run ended


@dataclass(frozen=True)
class Working:
    """A run of the agents or a recheck that is at work now: its mode ("run" or "recheck") and the time it began."""

    mode: str
    started_at: str


@dataclass(frozen=True)
class Window:
    """The part of a log that is a run's: from its start to its end, both included, or with no end while it works."""

    start: datetime
    end: datetime | None

    def holds(self, at: str | None) -> bool:
        """True when a time written as the logs write it is in the window. A line with no time is in no window."""
        moment = moment_of(at)
        return moment is not None and moment >= self.start and (self.end is None or moment <= self.end)


@dataclass(frozen=True)
class Run:
    """A run of the agents or a recheck: how it was started, when, whether it works, and how it ended (None while it works, and when the
    record says none of the runner's words)."""

    mode: str
    started_at: str | None
    finished_at: str | None
    outcome: str | None
    working: bool

    def shown(self) -> dict[str, Any]:
        """The run as the answer gives it."""
        return {"mode": self.mode, "started_at": self.started_at, "finished_at": self.finished_at, "outcome": self.outcome}

    def window(self) -> Window | None:
        """The part of the guard's log that is this run's, or None when its start is not a time on record."""
        start = moment_of(self.started_at)
        return None if start is None else Window(start, moment_of(self.finished_at))


def text_or_none(value: object) -> str | None:
    """What a record holds as a text, or None."""
    return value if isinstance(value, str) else None


def run_of(record: dict[str, Any]) -> Run:
    """The run a line of the log of the runs records. A mode that is neither a run nor a recheck is a run, as the timeline takes it."""
    mode = record.get("mode") if record.get("mode") in AGENTS_STEP else "run"
    outcome = record.get("outcome") if record.get("outcome") in OUTCOMES else None
    return Run(mode, text_or_none(record.get("started_at")), text_or_none(record.get("finished_at")), outcome, False)


def latest_run(records: list[dict[str, Any]], working: Working | None) -> Run | None:
    """The run the answer is about: the one at work now, else the last one on record for the day, else none."""
    if working is not None:
        return Run(working.mode, working.started_at, None, None, True)
    return run_of(records[-1]) if records else None
