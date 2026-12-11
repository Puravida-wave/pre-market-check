"""Starting the dashboard: the day it opens on, from the option, then config/dashboard.json, then practice."""
from __future__ import annotations

from pathlib import Path

from premarket.core import atomic
from premarket.days.names import NAME, days_in

from desk.sources.files import is_a_file
from desk.sources.unreadable import UnreadableError, disk_said_no

CONFIG = "config/dashboard.json"
DEFAULT_DAY = "practice"
NOT_STARTED = " Nothing was started."
UNKNOWN_DAY = "the dashboard does not know which day to open on."


class StartRefusedError(Exception):
    """The dashboard cannot start. The message is one plain sentence that says why and that nothing was started."""


def configured_day(root: Path) -> str | None:
    """The `day` that config/dashboard.json names, or None when the file is not there or names none. A file that is there and cannot
    be used is refused, and so is a day that is not a day's name."""
    path = Path(root) / CONFIG
    try:
        there = is_a_file(path)
    except UnreadableError as problem:
        raise StartRefusedError(f"{CONFIG} cannot be looked at, so {UNKNOWN_DAY}{NOT_STARTED}") from problem
    if not there:
        return None
    document = atomic.read_json(path)
    if not isinstance(document, dict):
        raise StartRefusedError(f"{CONFIG} cannot be read as a JSON object, so {UNKNOWN_DAY}{NOT_STARTED}")
    day = document.get("day")
    if day is not None and not (isinstance(day, str) and NAME.fullmatch(day)):
        raise StartRefusedError(f"{CONFIG} names a day that is not a day's name. "
                                f"A day name has only letters, digits and underscores.{NOT_STARTED}")
    return day


def opening_day(root: Path, asked: object) -> str:
    """The day the dashboard opens on: the one asked for, else the one config/dashboard.json names, else practice. Refuses a name that
    is not a day's name and a day that is not under inputs/."""
    named = asked if asked is not None else configured_day(root)
    day = DEFAULT_DAY if named is None else named
    if not isinstance(day, str) or not NAME.fullmatch(day):
        raise StartRefusedError(f"A day name has only letters, digits and underscores.{NOT_STARTED}")
    try:
        known = days_in(Path(root) / "inputs")
    except OSError as problem:
        raise StartRefusedError(f"{disk_said_no(problem)} The dashboard does not know which days there are.{NOT_STARTED}") from problem
    if day not in known:
        origin = f"{CONFIG} says the day is {day}. " if asked is None and named is not None else ""
        raise StartRefusedError(f"{origin}There is no day called {day} under inputs/. The days are: {', '.join(known)}.{NOT_STARTED}")
    return day
