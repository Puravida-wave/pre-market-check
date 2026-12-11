"""One change to a record file at a time, in every program that writes it, checked before it is written.

A record (approvals.json, confirmations.json, board_decisions.json, people.json, a limit's file) is read, added to and written back
whole. Two programs doing that at once would each read the same file, and the second to write would drop what the first added. So a
change holds the record's lock file from the moment it reads the record to the moment it has written it. The lock is a file in
runs/.locks/ taken with the operating system's own file lock, so it holds between every program that writes the record: the two apps
under `start --real`, a terminal's `./pm approve`, the scheduler. (Lock files are kept out of config/ and out of a day's folder.)

A change is two steps, so that a caller can put a line on a log between them. `Recording` is the first: it takes the lock, runs the
checks (which read the record, and raise when it cannot be used or the change must be refused) and answers the record to write. It does
not write. `write()` is the second, and it only writes: after the checks, nothing but the disk can fail it."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any, Callable, Optional, Tuple

try:
    import fcntl
except ImportError:                       # not on Windows
    fcntl = None
try:
    import msvcrt
except ImportError:                       # Windows only
    msvcrt = None

LOCKS = ".locks"
WINDOWS_RETRY = 0.01                      # seconds between two tries to take the lock where only a non-waiting lock exists


def lock_file(runs: Any, record: Any) -> Path:
    """The lock file of a record: runs/.locks/<the record's folder>-<its name>.lock."""
    record = Path(record)
    return Path(runs) / LOCKS / ("%s-%s.lock" % (record.parent.name, record.name))


def take(descriptor: int) -> None:
    """Wait for the lock on an open file, and hold it until the file is closed."""
    if fcntl is not None:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
    elif msvcrt is not None:              # pragma: no cover - Windows
        while True:
            try:
                msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                time.sleep(WINDOWS_RETRY)


class Held:
    """The lock of one record, held from `with` to the end of it, whatever happens inside."""

    def __init__(self, runs: Any, record: Any) -> None:
        self._file = lock_file(runs, record)
        self._descriptor: Optional[int] = None

    def __enter__(self) -> "Held":
        self._file.parent.mkdir(parents=True, exist_ok=True)
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
        self._descriptor = os.open(str(self._file), flags, 0o644)
        try:
            take(self._descriptor)
        except BaseException:
            self._let_go()
            raise
        return self

    def __exit__(self, *unused: Any) -> None:
        self._let_go()

    def _let_go(self) -> None:
        if self._descriptor is not None:
            os.close(self._descriptor)    # closing the file lets the lock go
            self._descriptor = None


class Recording:
    """One change to a record, from its checks to its write, under the record's lock:

        with Recording(runs, path, check) as change:
            ...                 # the checks have passed; change.record is what will be written
            change.write()      # only the write is left

    `check()` runs with the lock held. It reads the record, raises whatever refuses the change, and answers (the record, a function that
    writes it). The lock is let go when the `with` ends, however it ends."""

    def __init__(self, runs: Any, path: Any, check: Callable[[], Tuple[Any, Callable[[], None]]]) -> None:
        self.path = Path(path)
        self.record: Any = None
        self._held = Held(runs, path)
        self._check = check
        self._write: Optional[Callable[[], None]] = None

    def __enter__(self) -> "Recording":
        self._held.__enter__()
        try:
            self.record, self._write = self._check()
        except BaseException:
            self._held.__exit__(*sys.exc_info())
            raise
        return self

    def write(self) -> None:
        """Write the record. Nothing else is checked here."""
        if self._write is None:
            raise RuntimeError("write() is for a change that has passed its checks: use `with`")
        self._write()

    def __exit__(self, *unused: Any) -> None:
        self._held.__exit__()
