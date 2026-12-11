"""Running the servers together, and stopping them together.

Each server is started as a program of its own with no shell, in a session of its own, with its output piped: the lines it prints (its
error stream too) are printed behind its name, whole, one at a time. A session of its own makes it the leader of a process group, so a
stop reaches what it started too (npm starts vite): SIGTERM to the group, SIGKILL to what is still there after the grace. The terminal's
Ctrl+C reaches the launcher alone, which stops every group itself.

The launcher ends when it is asked to (a signal), when a server ends on its own (the others are stopped, and the reason is one sentence),
or when the program that started it is gone. A backend that ends after a restart (the file just written has a mistake) does not end the
launcher: it waits for the next change and starts the backend again."""
from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from desk_dev.services import Service
from desk_dev.watch import Reloader

KILL_WAIT = 5.0         # seconds a group is given to end after SIGKILL
READ_WAIT = 2.0         # seconds the last lines of a server are waited for after it ended


@dataclass(frozen=True)
class Timing:
    """The seconds the launcher works by: the grace a server is given to end, the pause between two looks, how often the files are looked
    at, and how long a burst of writes is waited out before one restart."""

    # Longer than the App takes to stop a run it started (two Ctrl+C, each after desk/sources/processes.py GRACE, then a kill):
    # a reload that killed the backend sooner would leave that run going with nothing watching it. tests/devrun/test_dev_grace.py
    # holds the two together.
    grace: float = 35.0
    poll: float = 0.1
    reload_every: float = 0.5
    settle: float = 0.3


@dataclass(frozen=True)
class Result:
    """How the launcher ended: the exit code, and the one sentence that says why when it was not asked to."""

    code: int
    reason: str | None = None


class Writer(Protocol):
    """Where lines go: a terminal, or a test's stand-in."""

    def write(self, text: str, /) -> object:
        """Take some text."""

    def flush(self) -> None:
        """Make what was taken visible."""


class Output:
    """The terminal, held by one lock so that a line of one server is never cut by a line of the other."""

    def __init__(self, stream: Writer) -> None:
        self._stream = stream
        self._lock = threading.Lock()

    def child(self, name: str, text: str) -> None:
        """A line of a server, behind its name."""
        self._write(f"[{name}] {text}\n")

    def note(self, text: str) -> None:
        """A line of the launcher's own."""
        self._write(f"{text}\n")

    def _write(self, text: str) -> None:
        with self._lock, contextlib.suppress(OSError, ValueError):      # a terminal that is gone has nobody to read
            self._stream.write(text)
            self._stream.flush()


class StopRequest:
    """That a stop was asked for, and by which signal. A signal handler only sets it; the loop looks at it."""

    def __init__(self) -> None:
        self.number: int | None = None

    def ask(self, number: int, _frame: object = None) -> None:
        """Ask for a stop. The first signal is the one that is kept."""
        if self.number is None:
            self.number = number

    @property
    def asked(self) -> bool:
        """Whether a stop was asked for."""
        return self.number is not None


class Child:
    """A running server: its process, in a session of its own, and the thread that prints its lines."""

    def __init__(self, service: Service, out: Output, generation: int = 1) -> None:
        self.service = service
        self.generation = generation
        self._retired = False
        self.process = subprocess.Popen(  # noqa: S603 - the launcher's own words, no shell, never a person's text
            list(service.argv), cwd=str(service.cwd), env=dict(service.env), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, encoding="utf-8", errors="replace", close_fds=True, shell=False, start_new_session=True)
        self._reader = threading.Thread(target=self._print, args=(out,), name=f"desk-dev-{service.name}", daemon=True)
        self._reader.start()

    def _print(self, out: Output) -> None:
        stream = self.process.stdout
        if stream is not None:
            for line in stream:
                out.child(self.service.name, line.rstrip("\r\n"))

    def code(self) -> int | None:
        """The exit code of the server, or None while it runs."""
        return self.process.poll()

    def send(self, number: int) -> bool:
        """Send a signal to the server's whole group. False when no process of it is left to signal. A server whose group was ended
        is never signalled again: its number may belong to another program by now."""
        if self._retired:
            return False
        try:
            os.killpg(self.process.pid, number)
        except (ProcessLookupError, PermissionError):
            return False
        return True

    def lingers(self) -> bool:
        """Whether any process of the server's group is still there. The server itself is waited for, so it is never left a zombie."""
        self.process.poll()
        try:
            os.killpg(self.process.pid, 0)
        except (ProcessLookupError, PermissionError):
            return False
        return True

    def retire(self) -> None:
        """The server and its group are over: from now on nothing is sent to them."""
        self._retired = True

    def finish(self) -> None:
        """Wait for the server to be gone, take the last of what it printed, and close its pipe. Its group can be gone while the server
        itself is still ending (no signal reaches a process that is ending): one look would leave it unwaited for, so it is waited for,
        and never longer than the time its last lines are given."""
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.process.wait(READ_WAIT)
        self._reader.join(READ_WAIT)
        if not self._reader.is_alive() and self.process.stdout is not None:
            self.process.stdout.close()


def end_groups(children: Sequence[Child], timing: Timing) -> None:
    """Stop the servers and what they started, all at once: SIGTERM to each group, and SIGKILL to what is still there after the grace."""
    pending = list(children)
    for number, seconds in ((signal.SIGTERM, timing.grace), (signal.SIGKILL, KILL_WAIT)):
        pending = [child for child in pending if child.send(number)]
        deadline = time.monotonic() + seconds
        while pending and time.monotonic() < deadline:
            pending = [child for child in pending if child.lingers()]
            if pending:
                time.sleep(timing.poll)
    for child in children:
        child.finish()


def capital(text: str) -> str:
    """The sentence's first letter in capitals."""
    return text[:1].upper() + text[1:]


def how_it_ended(code: int) -> str:
    """'exit code 3', or 'signal 9 (SIGKILL)' for a program a signal ended."""
    if code >= 0:
        return f"exit code {code}"
    try:
        return f"signal {-code} ({signal.Signals(-code).name})"
    except ValueError:
        return f"signal {-code}"


class Supervisor:
    """Starts the servers, watches them, and stops them all whatever ends the launcher."""

    def __init__(self, services: Sequence[Service], out: Output, stop: StopRequest, *, timing: Timing | None = None,
                 reloader: Reloader | None = None, parent_alive: Callable[[], bool] | None = None) -> None:
        self._services = tuple(services)
        self._out = out
        self._stop = stop
        self._timing = timing or Timing()
        self._reloader = reloader
        self._parent_alive = parent_alive
        self._children: dict[str, Child] = {}
        self._down: set[str] = set()            # restartable servers that ended after a restart, waiting for the next change
        self._next_look = 0.0

    def run(self) -> Result:
        """Start every server and watch them until the launcher is asked to end, a server ends or the parent is gone. Every server is
        stopped, with what it started, before this returns."""
        try:
            return self._run()
        finally:
            end_groups(list(self._children.values()), self._timing)

    def _run(self) -> Result:
        for service in self._services:
            try:
                self._children[service.name] = Child(service, self._out)
            except OSError as problem:
                return Result(1, f"{capital(service.title)} could not be started ({problem.strerror or problem}), so nothing is left "
                                 "running.")
        while True:
            ended = self._ended() or self._reload()
            if ended is not None:
                return ended
            time.sleep(self._timing.poll)

    def _ended(self) -> Result | None:
        """Why the launcher ends now, or None. A stop that was asked for comes first: a server that went down with it is not a failure."""
        if self._stop.asked:
            return Result(0)
        if self._parent_alive is not None and not self._parent_alive():
            return Result(0, "The program that started this one is gone, so both servers were stopped.")
        for name, child in self._children.items():
            code = child.code()
            if code is None or name in self._down:
                continue
            if child.service.reloads and child.generation > 1:
                self._down.add(name)
                end_groups([child], self._timing)
                child.retire()
                self._out.note(f"{capital(child.service.title)} stopped ({how_it_ended(code)}) after a restart. It starts again when a "
                               "Python file is written.")
                continue
            return Result(1, self._stopped_on_its_own(child, code))
        return None

    def _stopped_on_its_own(self, child: Child, code: int) -> str:
        """The one sentence for a server that ended on its own: which, how, and that the others were stopped with it."""
        others = [other.service.title for other in self._children.values() if other is not child]
        said = f"{capital(child.service.title)} stopped on its own ({how_it_ended(code)})"
        if not others:
            return said + "."
        return f"{said}, so {' and '.join(others)} {'was' if len(others) == 1 else 'were'} stopped too."

    def _reload(self) -> Result | None:
        """Start the restartable servers again when a Python file was written. A burst of writes is one restart."""
        if self._reloader is None or time.monotonic() < self._next_look:
            return None
        self._next_look = time.monotonic() + self._timing.reload_every
        changed = self._reloader.changed()
        if not changed:
            return None
        time.sleep(self._timing.settle)
        changed += self._reloader.changed()
        for name, child in list(self._children.items()):
            if not child.service.reloads:
                continue
            self._out.note(f"Restarting {child.service.title}: {self._reloader.shown(changed[0])} changed.")
            if name not in self._down:
                end_groups([child], self._timing)
            self._down.discard(name)
            try:
                self._children[name] = Child(child.service, self._out, child.generation + 1)
            except OSError as problem:
                return Result(1, f"{capital(child.service.title)} could not be started again ({problem.strerror or problem}).")
        return None
