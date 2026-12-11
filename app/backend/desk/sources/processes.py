"""The processes this App starts for a person, and stops: a run of the agents or a recheck for a day, the scheduler, and a line of the
Terminal.

Each is a command a person could type in a terminal (`./pm agent <day>`, `./pm recheck <day>`, `python3 -m premarket schedule start
--root <root>`, a line the guard hook allowed, or `claude -p` for a question), started as a list of words with no shell, in a session of its
own, in the App's root (the copy in sandbox mode). A run, a recheck and the scheduler have nothing to read: what they do goes on the
record they write themselves (runs/<day>/agent_status.json, runs/agent.log.jsonl, runs/schedule.lock and runs/schedule.log.jsonl). A line
of the Terminal is given what it reads (a question). Each keeps the end of what it prints (desk/sources/output.py), and each is one entry
of the App's list of processes (desk/sources/registry.py) from its start to its end, with who or what stopped it. One runs at a time for
each key: ("agents", day), ("scheduler", None) or ("terminal", day). A process is stopped as Ctrl+C stops it in its
terminal, so it writes the record of a stopped run; a second Ctrl+C follows when the first only stopped the step at work, and a process that
is still there after both is killed. What follows the end of a process (`ended`: the history takes in what it wrote) is part of its work:
the key is at work until that is done too. The App stops every one it started before it stops itself, and once Ctrl+C came it starts no
more (`close`)."""
from __future__ import annotations

import contextlib
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Protocol

from premarket.agent.run import options_for_claude, project_only_flags
from premarket.agent.stream import READ_TOOLS
from premarket.core.timeutil import now_z
from premarket.launch.commands import Command, engine
from premarket.launch.starting import agents_unavailable, engine_environment

from desk.sources.output import Output
from desk.sources.registry import Opened, Registry, Stop

GRACE = 15.0                 # seconds a process is given to end after each Ctrl+C
START_WAIT = 10.0            # seconds a start waits to see the process settle: ready, or ended
POLL = 0.1                   # seconds between two looks while it waits
HEARD = 2.0                  # seconds the end of a process waits for the last of what it printed to be read, so its end comes after it
STOPPING = "The App is stopping, so nothing was started."      # a start asked for after Ctrl+C
SHORTCUTS = "premarket.cli.shortcuts"
STEP = MappingProxyType({"run": "agent", "recheck": "recheck"})      # the `./pm` step of each kind of run of the agents
# What each kind of process started here is in the App's list of processes.
LISTED_AS = MappingProxyType({"run": "agents", "recheck": "recheck", "scheduler": "scheduler", "line": "terminal", "question": "terminal"})
Key = tuple[str, str | None]
SCHEDULER: Key = ("scheduler", None)      # the key of the scheduler: one runs for the App's root
GUARD = (".claude", "hooks", "guard.py")   # the guard hook of the App's root, as its settings run it before every call
# What a question to Claude may not use, so the helper's three tools to read are all it has: the project's settings allow the engine's
# commands and writing under runs/, and a question writes and runs nothing.
NOT_FOR_A_QUESTION = "Bash,Edit,Write,MultiEdit,NotebookEdit,Agent,Task,Workflow,Skill,WebFetch,WebSearch"


class Runner(Protocol):
    """What starts the processes: the words of each, and whether the agents can start here at all."""

    def words(self, kind: str, day: str | None, root: Path) -> list[str]:
        """The command of a run ("run" or "recheck") for a day, or of the scheduler ("scheduler") for a root."""

    def unavailable(self, root: Path) -> str | None:
        """The sentence for why a run of the agents cannot start in the root now, or None."""

    def guard(self, root: Path) -> list[str]:
        """The command of the root's guard hook, which reads one call on its input and answers by its exit code."""

    def question(self, root: Path, limits: Mapping[str, Any]) -> list[str]:
        """The command of a question to Claude Code held to the job card's `limits`, which reads the question on its input."""


class EngineRunner:
    """The real commands: the short commands' own `agent` and `recheck` (premarket/cli/shortcuts.py, which start Claude Code through
    premarket/launch/commands.py and premarket/launch/claude_run.py), and the scheduler's `schedule start`."""

    def words(self, kind: str, day: str | None, root: Path) -> list[str]:
        """The command, as `Command.argv` gives it: this Python, `-m`, the module and the words."""
        if kind == "scheduler":
            return engine("schedule", "start", "--root", str(root)).argv()
        return Command([STEP[kind], str(day)], module=SHORTCUTS).argv()

    def unavailable(self, root: Path) -> str | None:
        """premarket/launch/starting.py's answer: Claude Code missing, signed out or too old, or a guard hook that does not hold."""
        return agents_unavailable(root)

    def guard(self, root: Path) -> list[str]:
        """The hook itself, started with this Python as premarket/launch/lab.py starts it to check it."""
        return [sys.executable, str(root.joinpath(*GUARD))]

    def question(self, root: Path, limits: Mapping[str, Any]) -> list[str]:  # noqa: ARG002 - every runner is asked the same way
        """`claude -p` with the answer as JSON, the card's model, turns and cost limit, this repo's settings only (so its guard hook and
        stop check run), a call no rule allows refused, and the helper's tools to read and no other. The question comes on its input, so no
        word of it is ever read as an option."""
        return [shutil.which("claude") or "claude", "-p", "--output-format", "json", *options_for_claude(limits), *project_only_flags(),
                "--permission-mode", "dontAsk", "--allowedTools", ",".join(READ_TOOLS), "--disallowedTools", NOT_FOR_A_QUESTION]


@dataclass(frozen=True)
class Started:
    """One process this App started: what it is (`kind`: run, recheck or scheduler), the day, who started it, when, its number on this
    machine, and its id in the App's list of processes."""

    kind: str
    day: str | None
    by: str
    started_at: str
    pid: int
    process: str


@dataclass(frozen=True)
class Spawn:
    """What a process is started with: its words, its environment, the text given on its input (None: nothing to read), where what it
    prints is kept (None: it is let go), and the line a person typed for it, as the desk log keeps it (a line of the Terminal; else
    None)."""

    words: tuple[str, ...]
    env: Mapping[str, str]
    given: str | None = None
    output: Output | None = None
    shown: str | None = None


@dataclass(frozen=True)
class Held:
    """A process this App started: the process, what it is, `finished`, set once it has ended and what follows its end is done, and where
    what it prints is kept (None: it is let go)."""

    process: subprocess.Popen
    started: Started
    finished: threading.Event
    output: Output | None


@dataclass(frozen=True)
class Answered:
    """How a short command ended: its exit code (None when it did not end in time, and was killed) and what it wrote on its error
    stream."""

    code: int | None
    errors: str


def ask_once(words: list[str], given: str, root: Path, env: Mapping[str, str], seconds: float) -> Answered:
    """Run a short command to its end, as a list of words with no shell, in `root`, with `given` on its input, as a hook is asked one
    question. Raises OSError when it cannot be started."""
    try:
        done = subprocess.run(words, input=given, cwd=str(root), env=dict(env), capture_output=True,  # noqa: S603 - the App's own words
                              encoding="utf-8", errors="replace", timeout=seconds, shell=False)
    except subprocess.TimeoutExpired:
        return Answered(None, "")
    return Answered(done.returncode, done.stderr or "")


class CannotStartError(Exception):
    """The process could not be started on this machine. The message is one sentence."""


class Processes:
    """The processes this App started, one for each key at most."""

    def __init__(self, root: Path, runner: Runner, registry: Registry, ended: Callable[[Started], None] | None = None,
                 grace: float = GRACE) -> None:
        """`registry` is the App's list of processes, where each is held from its start to its end. `ended` is called with each process
        once it has ended, before its key is free again."""
        self._root = Path(root)
        self._runner = runner
        self._registry = registry
        self._ended = ended
        self._grace = grace
        self._lock = threading.Lock()
        self._held: dict[Key, Held] = {}
        self._starting = threading.Lock()       # held while a process is started, so `close` never misses one
        self._closed = False

    def unavailable(self) -> str | None:
        """The runner's sentence for why the agents cannot start here now, or None."""
        return self._runner.unavailable(self._root)

    def start(self, key: Key, kind: str, by: str) -> Started:
        """Start the run, the recheck or the scheduler (`kind`) under `key` for the person `by`, as the runner words it, keeping what it
        prints, and answer it."""
        words = tuple(self._runner.words(kind, key[1], self._root))
        return self.begin(key, kind, by, Spawn(words, engine_environment(), output=Output()))

    def begin(self, key: Key, kind: str, by: str, spawn: Spawn) -> Started:
        """Start `spawn` under `key` for the person `by`, and answer it. The caller has checked that none is at work under the key. Raises
        CannotStartError when it cannot be started, or when the App is stopping (`close`): then nothing is started."""
        with self._starting:            # `close` waits for a start under way, so the process it starts is stopped with the rest
            if self._closed:
                raise CannotStartError(STOPPING)
            held = self._spawned(key, kind, by, spawn)
        process = held.process
        if spawn.output is not None:
            threading.Thread(target=spawn.output.fill, args=(process.stdout,), name="premarket-dashboard-output", daemon=True).start()
        if spawn.given is not None:
            give(process, spawn.given)
        threading.Thread(target=self._reap, args=(held,), name="premarket-dashboard-reap", daemon=True).start()
        return held.started

    def _spawned(self, key: Key, kind: str, by: str, spawn: Spawn) -> Held:
        """Start the process and hold it under `key`, in the App's list of processes too. Raises CannotStartError."""
        piped = subprocess.PIPE
        try:
            process = subprocess.Popen(  # noqa: S603 - the words are the App's own command lines, never a person's text
                list(spawn.words), cwd=str(self._root), env=dict(spawn.env), close_fds=True, shell=False,
                                       stdin=subprocess.DEVNULL if spawn.given is None else piped,
                                       stdout=subprocess.DEVNULL if spawn.output is None else piped,
                                       stderr=subprocess.DEVNULL if spawn.output is None else subprocess.STDOUT,
                                       start_new_session=(os.name != "nt"))
        except OSError as problem:
            raise CannotStartError("The command could not be started on this machine (%s)." % (problem.strerror or problem)) from problem
        at = now_z()
        number = self._registry.hold(Opened(LISTED_AS[kind], key[1], by, spawn.shown), spawn.output, at)
        held = Held(process, Started(kind, key[1], by, at, process.pid, number), threading.Event(), spawn.output)
        with self._lock:
            self._held[key] = held
        return held

    def _reap(self, held: Held) -> None:
        """Wait for the process to end, so it leaves no zombie, and for the last of what it printed to be read (HEARD seconds at most:
        something it started may still hold its output), then do what follows its end, then close its entry in the list of processes
        and free its key."""
        try:
            held.process.wait()
            if held.output is not None:
                held.output.wait(HEARD)
            if self._ended is not None:
                self._ended(held.started)
        finally:
            self._registry.exited(held.started.process, held.process.returncode)
            held.finished.set()

    def outlasted(self, key: Key, seconds: float) -> tuple[int | None, bool]:
        """Wait for the process under `key` to end, `seconds` at most, and stop it as `stop` does when it has not. (its exit code, True
        when it was stopped for its time). The code is None only when it outlived the kill as well."""
        with self._lock:
            held = self._held[key]
        try:
            code, stopped = held.process.wait(seconds), False
        except subprocess.TimeoutExpired:
            self._registry.stopping(held.started.process, Stop(limit=True))
            self._end(held.process)
            code, stopped = held.process.poll(), True
        held.finished.wait(self._grace)
        return code, stopped

    def at_work(self, key: Key) -> Started | None:
        """The process this App started under `key` while it works, or what follows its end is not done yet, or None."""
        with self._lock:
            held = self._held.get(key)
        return held.started if held is not None and not held.finished.is_set() else None

    def any_at_work(self) -> bool:
        """True while any process this App started works, or what follows its end is not done yet."""
        with self._lock:
            held = list(self._held.values())
        return any(not each.finished.is_set() for each in held)

    def settled(self, key: Key, ready: Callable[[], bool], seconds: float = START_WAIT) -> int | None:
        """Wait until `ready()` says the process under `key` has done what it starts with, or it has ended, `seconds` at most. Its exit
        code when it ended, else None: it is ready, or still on its way."""
        with self._lock:
            process = self._held[key].process
        end, pause = time.monotonic() + seconds, threading.Event()
        while not ready() and process.poll() is None and time.monotonic() < end:
            pause.wait(POLL)
        return process.poll()

    def stop(self, key: Key, by: str | None = None) -> Started | None:
        """Stop the process under `key` as Ctrl+C does and wait until it is gone and what follows its end is done (`grace` seconds at most
        for that), then answer it. `by` is the saved person who stopped it; None when the App stops it as it stops itself. None when none
        was at work, as `at_work` says."""
        with self._lock:
            held = self._held.get(key)
        if held is None or held.finished.is_set():
            return None
        if held.process.poll() is None:      # one that already ended on its own ended as it ended, not stopped
            self._registry.stopping(held.started.process, Stop(by))
            self._end(held.process)
        held.finished.wait(self._grace)
        return held.started

    def stop_all(self) -> None:
        """Stop every process this App started, each as `stop` does."""
        with self._lock:
            keys = list(self._held)
        for key in keys:
            self.stop(key)

    def close(self) -> None:
        """The App is stopping (Ctrl+C): start nothing from now on (`begin` raises CannotStartError), wait for a start under way, then stop
        every process this App started, that one too. A request that waits on its process is then answered at once."""
        with self._starting:
            self._closed = True
        self.stop_all()

    def _end(self, process: subprocess.Popen) -> None:
        """Ctrl+C, and again when the first only stopped the step at work, then a kill: each after `grace` seconds without an end."""
        for number in (signal.SIGINT, signal.SIGINT, getattr(signal, "SIGKILL", signal.SIGTERM)):
            if not send(process, number):
                return
            try:
                process.wait(self._grace)
                return
            except subprocess.TimeoutExpired:
                continue


def give(process: subprocess.Popen, text: str) -> None:
    """Write the text on the process's input and close it, as a person pipes a question to `claude -p`. A process that has ended already,
    or closed its input without reading it, is not given it: it ends as it ends, and what it printed says how."""
    with contextlib.suppress(BrokenPipeError), process.stdin as given:      # the input is closed on the way out, whatever the write did
        given.write(text.encode("utf-8"))


def send(process: subprocess.Popen, number: int) -> bool:
    """Send a signal to the process's own group, as a terminal sends Ctrl+C to what runs in it. On Windows, where there is no such group,
    the process is ended at once. False when there is nothing to signal: it has ended already, or the group is no longer the one this App
    started."""
    try:
        if os.name == "nt":
            process.terminate()
        else:
            os.killpg(process.pid, number)
    except (ProcessLookupError, PermissionError):
        return False
    return True
