"""The guard on the sandbox's copy: any number of requests read it at once, and one request replaces it with nobody reading."""
from __future__ import annotations

import contextlib
import threading
from collections.abc import Iterator


class BusyError(Exception):
    """A request waited for the copy to be free of readers and it was not, in the time it was given."""


class CopyGuard:
    """Lets any number of requests read the copy at once, and one request replace it while nobody reads it.

    A request that waits to replace the copy goes before the readers that come after it, so a page that asks all the time
    cannot keep a replacement waiting for ever."""

    def __init__(self) -> None:
        self._turn = threading.Condition()
        self._readers = 0
        self._replacing = False
        self._waiting = 0

    def waiting(self) -> int:
        """How many replacements are waiting for the readers to finish."""
        with self._turn:
            return self._waiting

    @contextlib.contextmanager
    def reading(self) -> Iterator[None]:
        """Hold the copy for reading: it is not replaced while this is held."""
        with self._turn:
            self._turn.wait_for(lambda: not self._replacing and not self._waiting)
            self._readers += 1
        try:
            yield
        finally:
            with self._turn:
                self._readers -= 1
                self._turn.notify_all()

    @contextlib.contextmanager
    def replacing(self, wait: float) -> Iterator[None]:
        """Hold the copy for replacing it, once every reader is done. Raises BusyError when that takes longer than `wait` seconds."""
        with self._turn:
            self._waiting += 1
            try:
                free = self._turn.wait_for(lambda: self._readers == 0 and not self._replacing, timeout=wait)
            finally:
                self._waiting -= 1
            if not free:
                self._turn.notify_all()
                raise BusyError()
            self._replacing = True
        try:
            yield
        finally:
            with self._turn:
                self._replacing = False
                self._turn.notify_all()
