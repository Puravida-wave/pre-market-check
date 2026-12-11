"""Small readers the parts of the seam share: a file that is an object or a list of objects, how old a file is, and the end of a log."""
from __future__ import annotations

import itertools
import math
import os
import stat
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from premarket.agent.run import dollars
from premarket.core import atomic
from premarket.core.textutil import how_long
from premarket.core.timeutil import iso_z

from desk.sources.unreadable import UnreadableError, disk_said_no


@dataclass(frozen=True)
class Tail:
    """The end of a log: its lines as (byte offset, record), whether there is more before them, how many lines of the part read cannot be
    read as a record and were left out (an empty line, and the part of a line cut by where the reading starts, are not damage), the size
    of the file, the limit and the file's name."""

    lines: tuple[tuple[int, dict[str, Any]], ...]
    truncated: bool
    damaged: int
    size: int
    limit_bytes: int
    name: str


@dataclass(frozen=True)
class Stretch:
    """The last whole lines of a log, for a reader that comes back for the lines after a place in it (the live log): its records as (byte
    offset, record), how many of its lines are not records and were left out, every place a line begins in it (`begins`, `end`
    included), where it ends (after its last whole line: where the next line will begin), and the file's name. A line still being
    written is not in it."""

    lines: tuple[tuple[int, dict[str, Any]], ...]
    damaged: int
    begins: frozenset[int]
    end: int
    name: str


def number_of(value: object) -> float | None:
    """A number a record holds, or None when it holds none: a cost that is not a number was not recorded. NaN and an infinity, which JSON
    as Python writes it may hold, are not numbers of anything: None."""
    is_number = isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    return value if is_number else None


def amount_text(value: object) -> str | None:
    """An amount of money a record holds, written as the one function that writes money for a person writes it ($0.42), or None when the
    record holds no amount: nobody recorded one, or what it holds is not a number. A recorded 0 is $0.00."""
    amount = number_of(value)
    return None if amount is None else dollars(amount)


def time_text(seconds: object) -> str | None:
    """A time a record holds in seconds, in the engine's own words for a time ("45 s", "8 min 24 s", "1 h 2 min": premarket/core/textutil.py
    `how_long`), or None when it holds no number of seconds. A run's time and its limit are both written so, so a person reads them in the
    same words."""
    counted = number_of(seconds)
    return None if counted is None else how_long(counted)


def read_object(path: Path) -> dict[str, Any] | None:
    """The JSON object in a file, or None when nothing is there. A file that is there and is not an object, or cannot be looked at or
    read, or is a folder, is UnreadableError, named by its own name: damage never reads as "nothing"."""
    if not is_there(path):
        return None
    document = atomic.read_json(path)
    if not isinstance(document, dict):
        raise UnreadableError(f"{path.name} cannot be read as a JSON object.")
    return document


def read_objects(path: Path, said: str) -> tuple[dict[str, Any], ...]:
    """The entries of a file that holds a list of objects, oldest first. A file that is not there holds none. A file that is not a
    list, or has an entry that is not an object, or cannot be looked at or read, is UnreadableError as a whole: `said` names what it would
    have shown."""
    if not is_there(path):
        return ()
    document = atomic.read_json(path)
    if not isinstance(document, list) or not all(isinstance(entry, dict) for entry in document):
        raise UnreadableError(f"{path.name} cannot be read, so {said} are not shown.")
    return tuple(document)


def read_head(path: Path, limit_bytes: int) -> str:
    """The first `limit_bytes` bytes of a text file, as text. A file that is not there, cannot be read or is not text is UnreadableError,
    named by its own name."""
    try:
        with open(str(path), "rb") as handle:
            data = handle.read(limit_bytes)
        return data.decode("utf-8", errors="ignore") if len(data) == limit_bytes else data.decode("utf-8")
    except (OSError, UnicodeDecodeError) as problem:
        raise UnreadableError(f"{path.name} is not there or cannot be read as text.") from problem


def modified_at(path: Path) -> str:
    """When a file was last written, in UTC. A file that is not there, or cannot be looked at, has no time to give: it is UnreadableError,
    named by its own name, and never "no time". A caller that may ask about a file that is not there looks first."""
    try:
        return iso_z(datetime.fromtimestamp(os.stat(str(path)).st_mtime, UTC))
    except OSError as problem:
        raise UnreadableError(f"{path.name} is not there or cannot be looked at, so when it was written is not shown.") from problem


def kind_of(path: Path, follow_links: bool) -> int:
    """What is at the path, as the type bits of its mode (`stat.S_IFREG`, `stat.S_IFDIR`, `stat.S_IFLNK`, ...), and 0 when nothing is: no
    such file, or a parent that is not a folder. A path that cannot be looked at for any other reason is UnreadableError, named by its own
    name: it never reads as "nothing there"."""
    try:
        return stat.S_IFMT(os.stat(str(path), follow_symlinks=follow_links).st_mode)
    except (FileNotFoundError, NotADirectoryError):
        return 0
    except OSError as problem:
        raise UnreadableError(f"{path.name} cannot be looked at, so what it holds is not shown.") from problem


def is_there(path: Path) -> bool:
    """True when something is at the path: a link is there, even one that leads nowhere."""
    return kind_of(path, follow_links=False) != 0


def is_a_file(path: Path) -> bool:
    """True when the path is a file (a link to one is). False when nothing is there, or what is there is not a file."""
    return kind_of(path, follow_links=True) == stat.S_IFREG


def is_a_folder(path: Path) -> bool:
    """True when the path is a folder (a link to one is). False when nothing is there, or what is there is not a folder."""
    return kind_of(path, follow_links=True) == stat.S_IFDIR


def look_into(folder: Path) -> None:
    """Say UnreadableError, named by the folder's own name, when a folder that is there cannot be listed. The engine's readers of a day show
    a folder they cannot list as one that holds nothing, so a caller asks this first."""
    if is_a_folder(folder):
        try:
            os.listdir(str(folder))
        except OSError as problem:
            raise UnreadableError(disk_said_no(problem)) from problem


def read_whole(path: Path, limit_bytes: int, shown: str) -> str:
    """A text file whole, or UnreadableError, named by its own name, when it cannot be read (it vanished since it was seen, a link leads
    nowhere, it may not be opened), is bigger than `limit_bytes` or is not text. `shown` says what it would have shown."""
    try:
        with open(str(path), "rb") as handle:
            data = handle.read(limit_bytes + 1)
        if len(data) > limit_bytes:
            raise UnreadableError(f"{path.name} is bigger than {limit_bytes // (1024 * 1024):d} MB, so {shown} are not shown.")
        return data.decode("utf-8")
    except OSError as problem:
        raise UnreadableError(f"{path.name} cannot be read, so {shown} are not shown.") from problem
    except UnicodeDecodeError as problem:
        raise UnreadableError(f"{path.name} is not text, so {shown} are not shown.") from problem


def object_in(raw: bytes) -> dict[str, Any]:
    """The JSON object one line of a JSON-lines log holds. A line that is not valid text, not valid JSON (one nested too deep to be read
    included: premarket/core/atomic.py parse_json), or JSON that is not an object is a ValueError."""
    found = atomic.parse_json(raw.decode("utf-8"))
    if not isinstance(found, dict):
        raise ValueError("a line of the log is not an object")
    return found


def lines_in(data: bytes, start: int, fits: Callable[[dict[str, Any]], bool]) -> tuple[list[tuple[int, dict[str, Any]]], int]:
    """(the lines of a JSON-lines log that are records, as (byte offset, record), and how many are not). `start` is where `data` begins in
    the file. A line is a record when it is a JSON object and `fits` it: any other line is damaged, except an empty one, which is
    nothing."""
    found, damaged = [], 0
    for raw in data.split(b"\n"):
        if raw.strip():
            try:
                record = object_in(raw)
            except ValueError:
                record = None
            if record is not None and fits(record):
                found.append((start, record))
            else:
                damaged += 1
        start += len(raw) + 1
    return found, damaged


def read_tail(path: Path, limit_bytes: int, limit_lines: int, fits: Callable[[dict[str, Any]], bool] = lambda _record: True) -> Tail:
    """The last `limit_lines` lines of a JSON-lines log, taken from its last `limit_bytes` bytes. A line that is not an object, or that
    `fits` does not hold, is left out and counted (`damaged`); an empty line, and the first line when the bytes begin in the middle of it,
    are not damage. A log that is not there has no lines: it is written by its first line. A log that is there and cannot be opened or
    read, one that vanished since it was seen included, is UnreadableError, named by its own name: it never reads as an empty tail."""
    if not is_there(path):
        return Tail((), False, 0, 0, limit_bytes, path.name)
    start, data, size = last_lines(path, limit_bytes)
    found, damaged = lines_in(data, start, fits)
    return Tail(tuple(found[-limit_lines:]), size > limit_bytes or len(found) > limit_lines, damaged, size, limit_bytes, path.name)


def read_stretch(path: Path, limit_bytes: int, fits: Callable[[dict[str, Any]], bool] = lambda _record: True) -> Stretch:
    """The whole lines of a JSON-lines log that begin in its last `limit_bytes` bytes, as `read_tail` reads them, with where each line
    begins and where they end. A log that is not there has no lines and ends at 0. A log that cannot be read is UnreadableError."""
    if not is_there(path):
        return Stretch((), 0, frozenset({0}), 0, path.name)
    start, data, _ = last_lines(path, limit_bytes)
    whole = data[:data.rfind(b"\n") + 1]
    found, damaged = lines_in(whole, start, fits)
    begins = itertools.accumulate((len(raw) + 1 for raw in whole.split(b"\n")[:-1]), initial=start)
    return Stretch(tuple(found), damaged, frozenset(begins), start + len(whole), path.name)


def last_lines(path: Path, limit_bytes: int) -> tuple[int, bytes, int]:
    """(where the bytes begin in the file, the bytes from the first line that begins in its last `limit_bytes` bytes, the file's size).
    The byte before the window is read too: when it ends a line, the window's first line is whole. A file that cannot be opened or read,
    one that vanished since it was seen included, is UnreadableError, named by its own name."""
    try:
        with open(str(path), "rb") as handle:
            size = os.fstat(handle.fileno()).st_size
            start = max(0, size - limit_bytes)
            before = min(start, 1)
            handle.seek(start - before)
            data = handle.read(limit_bytes + before)
    except OSError as problem:
        raise UnreadableError(f"{path.name} cannot be read, so its lines are not shown.") from problem
    if start:
        cut = data.find(b"\n") + 1 or len(data)
        start, data = start - before + cut, data[cut:]
    return start, data, size
