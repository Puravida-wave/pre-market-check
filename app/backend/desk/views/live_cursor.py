"""The cursor of the live log (GET /api/live): where its reader got to in every source, so the next read gives only what came since. It
is opaque to the page; the server parses it strictly, at most MAX_LENGTH characters, and never trusts it: desk/views/live.py holds what
it names to what the server holds.

    c<launch>.<day>.<issued>.<guard>.<desk>_<number>.<lines>.<moments>_...

`launch` is the launch of the App that gave it (Registry.launch: each launch numbers its processes from 1 again), and `day` the day it
was given for: a cursor of another launch or another day is refused. `issued` is how many processes the App had started. `guard` and
`desk` are where the next line of the guard's log and of the desk log begins, as a byte offset. Each process of the day that was still
at work (it ran, or what it printed was still being read) is named by its number, with how many lines it had printed and how many of its
moments (its start, its steps, its end) had been given. A process of the day that is not newer than `issued` and is not named had given
everything it ever will."""
from __future__ import annotations

import re
from dataclasses import dataclass

MAX_LENGTH = 1024
# The launch is 8 hex digits, the day a day's name (premarket/days/names.py). Each number is whole, written with no leading zero: a
# process's number and its lines up to 10 digits, its moments up to 4, an offset in a log up to 13.
FORM = re.compile(r"c([0-9a-f]{8})\.([A-Za-z0-9_]{1,64})\.(0|[1-9][0-9]{0,9})\.(0|[1-9][0-9]{0,12})\.(0|[1-9][0-9]{0,12})"
                  r"((?:_[1-9][0-9]{0,9}\.(?:0|[1-9][0-9]{0,9})\.(?:0|[1-9][0-9]{0,3}))*)")
NAMED = re.compile(r"_([1-9][0-9]{0,9})\.(0|[1-9][0-9]{0,9})\.(0|[1-9][0-9]{0,3})")


class NotACursorError(ValueError):
    """A cursor that does not parse, is not one the server gave for the day, or names what the server no longer holds."""


@dataclass(frozen=True)
class Place:
    """Where the reader got to in one process: the lines it had printed, and the moments of it that had been given."""

    lines: int
    moments: int


@dataclass(frozen=True)
class Cursor:
    """A cursor, read: the launch of the App and the day it was given for, how many processes the App had started, where the next line
    of the guard's log and of the desk log begins, and the place of each process of the day that was at work, by its number."""

    launch: str
    day: str
    issued: int
    guard: int
    desk: int
    at_work: dict[int, Place]


def cursor_of(text: str) -> Cursor:
    """The cursor a text spells. Raises NotACursorError for one that is too long, does not parse, or names a process twice."""
    found = FORM.fullmatch(text) if len(text) <= MAX_LENGTH else None
    if found is None:
        raise NotACursorError(text)
    launch, day, issued, guard, desk, places = found.groups()
    named = [(int(number), Place(int(lines), int(moments))) for number, lines, moments in NAMED.findall(places)]
    at_work = dict(named)
    if len(at_work) != len(named):
        raise NotACursorError(text)
    return Cursor(launch, day, int(issued), int(guard), int(desk), at_work)


def cursor_text(cursor: Cursor) -> str:
    """The text of a cursor, as cursor_of reads it, its processes in the order of their numbers."""
    named = "".join(f"_{number}.{place.lines}.{place.moments}" for number, place in sorted(cursor.at_work.items()))
    return f"c{cursor.launch}.{cursor.day}.{cursor.issued}.{cursor.guard}.{cursor.desk}{named}"
