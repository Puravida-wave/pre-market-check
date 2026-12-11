"""One piece of work on a day at a time, in every program that starts one.

The checks (`premarket run`), the cite check and the recheck each rewrite files of their day, and a job of the scheduler runs the
day's steps one after another. Two of them on one day at once would mix their files, so each holds the day's lock while it works: a
file in runs/.locks/ taken with the operating system's own file lock, as a record's lock is (premarket/core/recording.py). It holds between
every program, whoever started the work: a terminal, the scheduler, Practice or the App. It lets go when the work ends, and when its
program dies, so a lock is never left behind.

The lock file says who holds it ({"pid", "what", "started_at", "work"}). `holder` reads it: the apps refuse to start work on a day that
is held, and headless.days_at_work counts the day as at work. The work a holder starts is part of its own: the holder passes its mark
(`work`) on in the environment (PREMARKET_DAY_WORK), the way PREMARKET_AT reaches the engine through the agent, and a command started
with that mark goes on inside the lock its starter holds instead of waiting for itself. That is how a job of the scheduler holds its day
from its first step to its last while each step is a program of its own, the agent's own commands included."""
from __future__ import annotations

import errno
import hashlib
import json
import os
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from premarket.core.atomic import parse_json
from premarket.days.names import NAME
from premarket.core.recording import LOCKS
from premarket.core.timeutil import iso_z

try:
    import fcntl
except ImportError:                       # not on Windows
    fcntl = None
try:
    import msvcrt
except ImportError:                       # Windows only
    msvcrt = None

WORK_ENV = "PREMARKET_DAY_WORK"           # the mark of the work a program is part of, passed to what it starts
SETTLE = 0.5                              # seconds a take keeps trying when the lock was only being looked at, or just taken
TRY_EVERY = 0.05                          # seconds between two tries
SAID_BYTES = 4096                         # what a lock file says is short: more is not read
WHAT_CHARACTERS = 200                     # what a holder is said to be, at most
WINDOWS_BYTE = 1 << 20                    # where Windows holds its lock, past what the file says, so the file can still be read
BUSY = "Something else is at work on %s: %s (%s). Nothing was run: wait for it to finish, then run this again."
UNNAMED = "work that did not say what it is"


class DayBusy(Exception):
    """Other work holds a day. The message says which day and what holds it."""

    def __init__(self, day: str, holder: Optional[Dict[str, Any]]) -> None:
        self.day, self.holder = day, holder
        super().__init__(BUSY % (day, what_of(holder), since_of(holder)))


def lock_file(runs: Any, day: str) -> Path:
    """The lock file of a day: runs/.locks/day-<day>.lock. A name that is not a day's name (letters, digits and underscores) is
    written as its hash, so no name can reach outside the folder of locks."""
    if NAME.fullmatch(day):
        name = day
    else:
        name = "." + hashlib.sha256(day.encode("utf-8", "surrogatepass")).hexdigest()[:32]
    return Path(runs) / LOCKS / ("day-%s.lock" % name)


def what_of(holder: Optional[Dict[str, Any]]) -> str:
    """What holds a day, in words, as its lock file says."""
    what = holder.get("what") if holder is not None else None
    return what if isinstance(what, str) and what.strip() else UNNAMED


def since_of(holder: Optional[Dict[str, Any]]) -> str:
    """'process 4242, since 2026-11-04T07:30:00Z', as much of it as the lock file says."""
    pid = holder.get("pid") if holder is not None else None
    started = holder.get("started_at") if holder is not None else None
    parts = ["process %d" % pid] if isinstance(pid, int) and not isinstance(pid, bool) else []
    parts += ["since %s" % started] if isinstance(started, str) and started else []
    return ", ".join(parts) or "it did not say since when"


def holder(runs: Any, day: str) -> Optional[Dict[str, Any]]:
    """{"pid", "what", "started_at", "work"} of the work that holds the day now, each None when the file does not say it, or None when
    nothing holds the day. Looks only: it never takes the lock, never cleans, and makes no folder and no file.

    A lock file that is there and cannot be opened is taken to be held: a day is never said to be free when that cannot be told."""
    path = lock_file(runs, day)
    try:
        descriptor = os.open(str(path), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except FileNotFoundError:
        return None
    except OSError:
        return {"pid": None, "what": None, "started_at": None, "work": None}
    try:
        if _try(descriptor, shared=True):
            _untry(descriptor)
            return None
        return _said(descriptor) or {"pid": None, "what": None, "started_at": None, "work": None}
    finally:
        os.close(descriptor)


class Held:
    """The days one piece of work holds, from `take` to the end of its `with` (or `let_go`). While it holds them, what this program
    starts carries its mark in the environment."""

    def __init__(self, descriptors: List[int], work: str, before: Optional[str]) -> None:
        self._descriptors = descriptors
        self._work = work
        self._before = before

    def __enter__(self) -> "Held":
        return self

    def __exit__(self, *unused: Any) -> None:
        self.let_go()

    def let_go(self) -> None:
        """Let go of every day held, saying nothing of it first, and give the environment back its mark of before."""
        descriptors, self._descriptors = self._descriptors, []
        for descriptor in descriptors:
            try:
                os.ftruncate(descriptor, 0)       # the file says nothing once the work is over
            except OSError:
                pass
            os.close(descriptor)                  # closing the file lets the lock go
        if os.environ.get(WORK_ENV) == self._work:
            if self._before is None:
                os.environ.pop(WORK_ENV, None)
            else:
                os.environ[WORK_ENV] = self._before


def take(runs: Any, days: Iterable[str], what: str, wait: float = 0.0, pid: Optional[int] = None,
         now: Optional[datetime] = None) -> Held:
    """Hold each of `days` (each once, in name order) for the work `what` names, and answer what is held. A day the work this program
    is part of already holds (the mark in the environment) is not taken again: the work goes on inside it. A day other work holds is
    waited for, `wait` seconds at most; then DayBusy is raised for it, and every day taken here is let go first. OSError when the
    folder of locks cannot be written."""
    before = os.environ.get(WORK_ENV)
    work = before or secrets.token_hex(16)
    said = {"pid": os.getpid() if pid is None else pid, "what": what[:WHAT_CHARACTERS],
            "started_at": iso_z(now or datetime.now(timezone.utc)), "work": work}
    held = Held([], work, before)
    try:
        for day in sorted(set(days)):
            descriptor = _take_one(lock_file(runs, day), day, said, wait)
            if descriptor is not None:
                held._descriptors.append(descriptor)
    except BaseException:
        held.let_go()
        raise
    os.environ[WORK_ENV] = work
    return held


def _take_one(path: Path, day: str, said: Dict[str, Any], wait: float) -> Optional[int]:
    """The open lock file of the day, held and saying who holds it; None when the work of `said` already holds the day."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(str(path), os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o644)
    started = time.monotonic()
    try:
        while not _try(descriptor):
            found = _said(descriptor)
            if found is not None and found.get("work") == said["work"]:
                os.close(descriptor)
                return None
            if time.monotonic() - started >= max(wait, SETTLE):
                raise DayBusy(day, found)
            time.sleep(TRY_EVERY)
        os.ftruncate(descriptor, 0)
        os.lseek(descriptor, 0, os.SEEK_SET)
        os.write(descriptor, (json.dumps(said, ensure_ascii=False) + "\n").encode("utf-8"))
    except BaseException:
        os.close(descriptor)
        raise
    return descriptor


def _try(descriptor: int, shared: bool = False) -> bool:
    """Take the lock on an open file without waiting: True when it is taken. Where the system has no file lock, there is nothing
    to hold, and it is taken."""
    if fcntl is not None:
        try:
            fcntl.flock(descriptor, (fcntl.LOCK_SH if shared else fcntl.LOCK_EX) | fcntl.LOCK_NB)
        except OSError as problem:
            if problem.errno in (errno.EWOULDBLOCK, errno.EAGAIN, errno.EACCES):
                return False
            raise
        return True
    if msvcrt is not None:                # pragma: no cover - Windows
        os.lseek(descriptor, WINDOWS_BYTE, os.SEEK_SET)
        try:
            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        except OSError:
            return False
        return True
    return True                           # pragma: no cover - no file lock on this system


def _untry(descriptor: int) -> None:
    """Let go of a lock taken only to look. Closing the file does it where there is a file lock; Windows is told."""
    if fcntl is None and msvcrt is not None:     # pragma: no cover - Windows
        os.lseek(descriptor, WINDOWS_BYTE, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)


def _said(descriptor: int) -> Optional[Dict[str, Any]]:
    """What a lock file says of its holder, or None when it says nothing that can be read."""
    try:
        os.lseek(descriptor, 0, os.SEEK_SET)
        data = parse_json(os.read(descriptor, SAID_BYTES).decode("utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    pid = data.get("pid")
    return {"pid": pid if isinstance(pid, int) and not isinstance(pid, bool) else None,
            "what": data["what"][:WHAT_CHARACTERS] if isinstance(data.get("what"), str) else None,
            "started_at": data["started_at"] if isinstance(data.get("started_at"), str) else None,
            "work": data["work"] if isinstance(data.get("work"), str) else None}
