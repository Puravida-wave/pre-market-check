"""The version of a day: a short text that changes when anything a screen shows for the day changes."""
from __future__ import annotations

import os
from pathlib import Path

from premarket.days.version import MAX_FILES, run_version
from premarket.schedule.schedule import LOCK as SCHEDULE_LOCK

from desk.sources.desk_log import NAME as DESK_LOG
from desk.sources.logs import GUARD_LOG
from desk.sources.shape import DataApp
from desk.sources.unreadable import unreadable_on_disk_error

LOGS = (GUARD_LOG, DESK_LOG, "agent.log.jsonl", "schedule.log.jsonl")   # the logs under runs/ that a screen shows
RUNS_FILES = (*LOGS, SCHEDULE_LOCK.split("/")[-1])      # the files under runs/ a screen shows: the logs, and the scheduler's lock


def stamps_under(base: Path) -> list[tuple[str, int, int]]:
    """(path, time of last write, size) of every file under a folder, in name order, up to MAX_FILES. Temporary files are skipped."""
    found: list[tuple[str, int, int]] = []
    for here, folders, files in os.walk(str(base), followlinks=False):
        folders.sort()
        for name in sorted(files):
            if not name.startswith(".tmp-"):
                found.append(stamp_of(Path(here, name), base))
        if len(found) >= MAX_FILES:
            break
    return found[:MAX_FILES]


def stamp_of(path: Path, base: Path) -> tuple[str, int, int]:
    """(path, time of last write, size) of one file, or zeros when it has gone since it was listed or cannot be looked at: it keeps its
    place in the list, and no file that cannot be read takes the answer down."""
    try:
        info = os.stat(str(path))
    except OSError:
        return (str(path.relative_to(base)), 0, 0)
    return (str(path.relative_to(base)), info.st_mtime_ns, info.st_size)


@unreadable_on_disk_error
class Stamp:
    """What a screen shows, as one text: the day's run, its inputs, the desk's files, feedback, the memory, the logs and the scheduler's
    lock."""

    def __init__(self, app: DataApp) -> None:
        self._app = app

    def version(self, day: str) -> str:
        """The version of a day. It moves when a file of the run, the inputs, config/, feedback/, memory/, a log or the scheduler's lock
        (runs/schedule.lock, which a scheduler started in a terminal takes) changes."""
        app = self._app
        wider = [stamps_under(base) for base in (app.inputs / day, app.root / "config", app.root / "feedback", app.root / "memory")]
        wider.append([stamp_of(app.runs / name, app.runs) for name in RUNS_FILES] + [stamp_of(app.root / "agent.json", app.root)])
        return run_version(app.runs, day, repr(wider))
