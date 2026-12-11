"""The desk log: runs/desk.log.jsonl, one line for every change a person made in the App and one for every change that was
refused, whatever the reason.

It is the one file the App adds to instead of writing whole. A line is written in one piece under a lock, flushed to disk before
the call returns, so a line is there whole or not at all and no earlier line is ever read back and written again. The file has a size
limit: when it is reached every change is refused until a person moves the file away, because the App never decides without a
record. A request that never got past the wall is not a person's change: those are counted in memory, and the log gets at most one
line an hour for each kind, so another website cannot fill it. Each line says how many came since the line of its kind before it, which it
names by its time, and what was counted and not yet said is written when the App stops: no refusal counted is missing from the record."""
from __future__ import annotations

import itertools
import json
import os
import threading
import time
from collections import deque
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, NamedTuple, Protocol

from premarket.core.names import is_placeholder, name_problem
from premarket.core.textutil import clipped
from premarket.core.timeutil import now_z

NAME = "desk.log.jsonl"
NAMELESS = "someone"              # the actor of a line whose name is not one the name rule allows: it never names a person who is not there
LIMIT_BYTES = 20 * 1024 * 1024    # as the guard's activity log: at this size the file is full
WALL_EVERY = 3600.0               # seconds between two lines about the same kind of refusal at the wall: an hour, so a page on another
                                  # site left open writes 25 lines a day of each kind, about 5 KB
HEARD_KEPT = 4096                 # the newest lines whose moment of writing is kept, about the last 512 KB the live log reads; the live
                                  # log places an older line by its second
FULL = ("The desk log (runs/%s) is full: it has reached %d MB. A person must move the file away before anything more can be "
        "recorded. Nothing was recorded.")
NOT_RECORDED_LINE = "could not be recorded: the record could not be written, so the line above did not happen."
UNWRITABLE = "The desk log (runs/%s) cannot be written to, so nothing was recorded."
LOG_FULL = "log_full"                # the code of a change refused because the log is full
LOG_UNWRITABLE = "log_unwritable"    # the code of a change refused because the log cannot be written to or looked at


class LogUnwritableError(Exception):
    """The desk log could not take a line, so the change was not made."""


class RecordUnwritableError(Exception):
    """The line was written and the record could not be: nothing was recorded. `said` is whether a second line says so: when it could not
    be written either, the first line stands alone."""

    def __init__(self, message: str, said: bool) -> None:
        super().__init__(message)
        self.said = said


class WallCount(NamedTuple):
    """A line about refusals at the wall, taken from the count and not yet written: the kind, how many, the line of the kind said before
    it (when, by the desk log's clock, and its time) or None, and the line itself. A line the disk cannot take puts the rest back."""

    kind: str
    count: int
    before: tuple[float, str] | None
    line: dict[str, Any]


class Store(Protocol):
    """Where the lines of what a person does go, in the shape the shared server code adds its events in: the desk log itself, or the
    lines of one change, kept until the change is done (desk/core/changes.py Lines)."""

    def line(self, source: str, actor: object, kind: str, text: str, **more: object) -> dict[str, Any]:
        """The line of an event, as it would be written, without writing it."""

    def add(self, source: str, actor: object, kind: str, text: str, **more: object) -> None:
        """Write the line of an event."""

    def record(self, write: Callable[[], None], actor: object, kind: str, text: str, **more: object) -> None:
        """Write the line of a change, then the change itself (`write`): the line comes before the record."""

    def say(self, actor: object, kind: str, text: str, **more: object) -> dict[str, Any]:
        """Write the line of what the App itself says, and give it."""


def actor_name(actor: object) -> str:
    """The actor of a line: the name as the one name rule reads it (spaces collapsed), or "someone" when it is not a name the rule
    allows. A line never names a person by a text nobody could read."""
    if name_problem(actor) is not None or is_placeholder(actor):
        return NAMELESS
    return " ".join(actor.split())


class DeskLog:
    """What people did in the dashboard, in the shape the shared server code adds its events in: `add(...)`."""

    def __init__(self, runs: Path, scrub: Callable[[str], str], limit_bytes: int = LIMIT_BYTES,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.path = Path(runs) / NAME
        self.limit_bytes = limit_bytes
        self._scrub = scrub
        self._clock = clock
        self._lock = threading.Lock()
        self._refused: dict[str, int] = {}                    # the refusals of each kind counted since its last line
        self._said: dict[str, tuple[float, str]] = {}         # the last line of each kind: when, by the clock, and its time
        self._heard: deque[tuple[int, int]] = deque(maxlen=HEARD_KEPT)     # (where a line it wrote begins, when, by the monotonic clock)

    def line(self, source: str, actor: object, kind: str, text: str, **more: object) -> dict[str, Any]:
        """One line of the log, not yet written. `more` is what the shared server code names: detail (more words), blocked (True
        for a refusal), scenario (the day it was about) and ts; any other key is kept when it has a value."""
        who, words, detail = clipped(actor_name(actor), text, more.pop("detail", None))
        line = {"ts": more.pop("ts", None) or now_z(), "source": source, "actor": self._scrub(who), "kind": kind,
                "text": self._scrub(words), "detail": self._scrub(detail) if detail else None,
                "blocked": bool(more.pop("blocked", False)), "day": more.pop("scenario", None)}
        line.update({key: value for key, value in more.items() if value is not None})
        return line

    def add(self, source: str, actor: object, kind: str, text: str, **more: object) -> None:
        """Write one line now: who did it, what kind it is and what it says."""
        self.write([self.line(source, actor, kind, text, **more)])

    def record(self, write: Callable[[], None], actor: object, kind: str, text: str, **more: object) -> None:
        """Make a change a person decided: its line first, then the record. `write` only writes: every check has passed before this is
        called, so only the disk can fail it. A line that cannot be written is LogUnwritableError and the record is not written. A record
        that cannot be written leaves a second line that says so, and is RecordUnwritableError (`said` False when that line could not be
        written either)."""
        line = self.say(actor, kind, text, **more)
        try:
            write()
        except OSError as problem:
            raise RecordUnwritableError(NOT_RECORDED_LINE, self._say_not_recorded(line)) from problem

    def say(self, actor: object, kind: str, text: str, **more: object) -> dict[str, Any]:
        """Write a person's line now, before what it says begins, and answer it: the first half of `record`, and all of it for a command
        that starts the engine or the agents, which a person sees go on and which may still fail. A line that cannot be written is
        LogUnwritableError, and nothing is begun."""
        line = self.line("person", actor, kind, text, **more)
        try:
            self.write([line])
        except OSError as problem:
            raise LogUnwritableError(UNWRITABLE % NAME) from problem
        return line

    def _say_not_recorded(self, line: dict[str, Any]) -> bool:
        """Write the second line of a change whose record could not be written, under the same name and day. True when it is written,
        and False when it cannot be either: the first line then stands alone, and the answer says so."""
        try:
            self.write([self.line("person", line["actor"], "blocked", NOT_RECORDED_LINE, blocked=True, scenario=line["day"])])
        except OSError:
            return False
        return True

    def write(self, lines: Sequence[dict[str, Any]]) -> None:
        """Append lines in one write, under the lock, and flush them to disk before returning. Where each begins in the log is kept with
        the moment it was written (`heard`)."""
        encoded = [(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8") for line in lines]
        data = b"".join(encoded)
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)    # a link is never written through
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with os.fdopen(os.open(str(self.path), flags, 0o666), "ab") as log:
                log.write(data)
                log.flush()
                start = log.tell() - len(data)          # an append ends where the log ends: this write's own bytes are the last
                os.fsync(log.fileno())
            moment = time.monotonic_ns()
            self._heard.extend((begin, moment) for begin in itertools.accumulate((len(one) for one in encoded[:-1]), initial=start))

    def heard(self) -> dict[int, int]:
        """{where a line begins in the log: the moment the App wrote it}, by the monotonic clock the App hears its processes by
        (desk/sources/registry.py), for the last HEARD_KEPT lines it wrote since it started. A line it did not write is not in it."""
        with self._lock:
            return dict(self._heard)

    def size(self) -> int:
        """How many bytes the log holds: none when there is no log yet. A log that cannot be looked at is an OSError: it is never "none"."""
        try:
            return os.stat(str(self.path)).st_size
        except FileNotFoundError:
            return 0

    def is_full(self, size: int | None = None) -> bool:
        """True when the log has reached its size limit. `size` is what a reading of the log already found, else the log is looked at
        now."""
        return (self.size() if size is None else size) >= self.limit_bytes

    def room(self) -> tuple[str, str] | None:
        """None when the log can take a line now, else (the code of the refusal, the plain sentence that says why a change must be refused):
        `log_full` at the size limit, `log_unwritable` when it cannot be written to or looked at."""
        try:
            if self.is_full():
                return LOG_FULL, FULL % (NAME, self.limit_bytes // (1024 * 1024))
            if self.path.is_symlink() or (self.path.exists() and (not self.path.is_file() or not os.access(str(self.path), os.W_OK))):
                return LOG_UNWRITABLE, UNWRITABLE % NAME
        except OSError:
            return LOG_UNWRITABLE, UNWRITABLE % NAME
        return None

    def wall(self, kind: str) -> None:
        """Count a request the wall refused (its code is `kind`). The first of a kind is logged at once, and after that one line an
        hour says how many came since the line before it. When the log has no room the request is only counted."""
        now = self._clock()
        with self._lock:
            self._refused[kind] = self._refused.get(kind, 0) + 1
            said = self._said.get(kind)
            if (said is not None and now - said[0] < WALL_EVERY) or self._unavailable():
                return
            counts = [self._take_count(kind, now)]
        self._write_counts(counts)

    def say_what_was_counted(self) -> None:
        """Write a line for each kind of refusal at the wall counted since its last line: called as the App stops, so no refusal it
        counted is missing from the record. When the log has no room the counts are not written, as at the wall."""
        now = self._clock()
        with self._lock:
            if self._unavailable():
                return
            counts = [self._take_count(kind, now) for kind, count in self._refused.items() if count]
        if counts:
            self._write_counts(counts)

    def _take_count(self, kind: str, now: float) -> WallCount:
        """Take the refusals of `kind` counted since its last line, and make the line that says them: how many, and, after the first line
        of the kind, since which line. The caller holds the lock."""
        count, before = self._refused[kind], self._said.get(kind)
        since = "" if before is None else f" since {before[1]}"
        words = f"refused {count:d} request{'' if count == 1 else 's'} at the wall ({kind}){since}"
        line = self.line("wall", "the wall", "blocked", words, blocked=True)
        self._refused[kind], self._said[kind] = 0, (now, line["ts"])
        return WallCount(kind, count, before, line)

    def _write_counts(self, counts: Sequence[WallCount]) -> None:
        """Write the lines of counts taken, in one write. When the disk cannot take them the counts are put back: a refusal at the wall is
        never lost to the disk."""
        try:
            self.write([taken.line for taken in counts])
        except OSError:
            self._put_back(counts)

    def _put_back(self, counts: Sequence[WallCount]) -> None:
        """Put back counts whose lines could not be written: the refusals, and the line of each kind said before them, so the next line
        says them all, since the last line written."""
        with self._lock:
            for taken in counts:
                self._refused[taken.kind] = self._refused.get(taken.kind, 0) + taken.count
                if taken.before is None:
                    self._said.pop(taken.kind, None)
                else:
                    self._said[taken.kind] = taken.before

    def _unavailable(self) -> bool:
        """True when a line cannot be added now. The lock is held by the caller, so the size is looked at without it."""
        return self.room() is not None
