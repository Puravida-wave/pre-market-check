"""The lines of the Terminal, as this App runs them: one line is asked of the guard hook as Claude Code asks it, and one the hook allows
runs as a list of words with no shell, in the App's root (the copy in sandbox mode), with what it prints kept and a time limit; a question
is `claude -p`, started by the App with the helper's tools to read (desk/sources/processes.py).

The hook is the root's own `.claude/hooks/guard.py`, called, never copied: a Bash call on its input, the root as the project's folder, and
its log on, so `runs/.activity.jsonl` has the line too. It allows with exit 0 and refuses with exit 2 and its sentence. Any other answer,
no answer in time, or a hook that cannot be started refuses the line, as the hook refuses a call it cannot judge.

An exit 0 is a yes only from a hook known to judge: before a line is asked, the hook is given the verdict the agents' start asks of it
(premarket/launch/headless.py `refusal_problem`: it must refuse a call to the web and allow the engine), and a hook that fails it refuses
every
line. An empty hook exits 0 for anything, so it would otherwise let every line through. The verdict is kept for the hook's file as it is
(its sha256), asked again when the file changes, and the file is looked at again after the line was judged, so a hook changed meanwhile
is judged before the line runs."""
from __future__ import annotations

import hashlib
import json
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from premarket.agent.stream import result_facts
from premarket.core.atomic import parse_json
from premarket.launch import headless
from premarket.launch.headless import environment as unattended
from premarket.launch.starting import engine_environment

from desk.sources.output import Output
from desk.sources.processes import GRACE, GUARD, Answered, Key, Processes, Runner, Spawn, Started, ask_once

LINE_SECONDS = 600.0       # how long a line may run before it is stopped: 10 minutes
GUARD_SECONDS = 30.0       # how long the hook is given to judge a line
BLOCKS = 2                 # the exit code by which a hook refuses a call, as Claude Code reads it
NOT_JUDGED = "The guard hook could not judge this line (%s), so it is refused, as the hook refuses a call it cannot judge. Nothing ran."
CANNOT_JUDGE = "No line runs while the guard hook cannot judge one: %s"
HOOK_UNREAD = "The guard hook's file cannot be read (%s). Get a fresh copy of the repository."


@dataclass(frozen=True)
class Running:
    """A line at work: the key it is held under, when it began (time.monotonic()), what it prints, whether it is a question, and its id
    in the App's list of processes."""

    key: Key
    began: float
    output: Output
    asked: bool
    process: str


@dataclass(frozen=True)
class Ran:
    """How a line ended: its exit code (None when it outlived the kill), how long it took in seconds, the end of what it printed (a
    question's answer), whether it printed more than that, whether it was stopped at its time limit, whether it was a question, and a
    question's cost in dollars as Claude Code estimates it (None when it recorded none), and its id in the App's list of processes."""

    exit: int | None
    seconds: float
    output: str
    truncated: bool
    stopped: bool
    asked: bool
    cost: float | None
    process: str


def answer_of(printed: str) -> tuple[str, float | None]:
    """(the answer, its cost in dollars) from what `claude -p --output-format json` printed: the text of its result, and the cost it
    estimates (premarket/agent/stream.py). What holds no result, cut or not, is the answer as it was printed, with no cost."""
    for line in reversed(printed.splitlines()):
        try:
            message = parse_json(line)
        except ValueError:
            continue
        if isinstance(message, dict) and message.get("type") == "result" and isinstance(message.get("result"), str):
            return message["result"], result_facts(message)[2]
    return printed, None


def guard_said(done: Answered, seconds: float) -> str | None:
    """None when the hook, given `seconds` to answer, allowed the line, else the sentence that refuses it: the hook's own, or why it gave
    none."""
    if done.code is None:
        return NOT_JUDGED % f"it did not answer in {seconds:g} seconds"
    if done.code == 0:
        return None
    sentence = " ".join(done.errors.split())
    if done.code == BLOCKS:
        return sentence or NOT_JUDGED % "it refused the line and gave no reason"
    return NOT_JUDGED % f"it ended with exit code {done.code:d}"


def digest_of(path: Path) -> str:
    """The sha256 of a file's bytes. Raises OSError when the file cannot be read."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Terminal:
    """One line at a time for each day, under ("terminal", day)."""

    def __init__(self, root: Path, processes: Processes, runner: Runner, seconds: float = LINE_SECONDS) -> None:
        self._root = Path(root)
        self._processes = processes
        self._runner = runner
        self._seconds = seconds
        self._verdict: tuple[str, str | None] | None = None      # (the hook file's sha256, what is wrong with it, or None)
        self._verdict_lock = threading.Lock()
        self._named: dict[str, tuple[str, ...]] = {}              # the day the last line was typed on -> the other days it names
        self._named_lock = threading.Lock()

    def refusal(self, line: str) -> str | None:
        """None when the guard hook, known to judge, allows the line, else the sentence that refuses it."""
        trouble = self._guard_trouble()
        if trouble is not None:
            return CANNOT_JUDGE % trouble
        call = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": line}, "cwd": str(self._root)}
        env = dict(engine_environment(), CLAUDE_PROJECT_DIR=str(self._root), PREMARKET_ACTIVITY="on")
        seconds = GUARD_SECONDS
        try:
            done = ask_once(self._runner.guard(self._root), json.dumps(call), self._root, env, seconds)
        except OSError as problem:
            return NOT_JUDGED % ("it could not be started: %s" % (problem.strerror or problem))
        said = guard_said(done, seconds)
        if said is None:
            trouble = self._guard_trouble()          # the hook that said yes is still one that judges
            if trouble is not None:
                return CANNOT_JUDGE % trouble
        return said

    def _guard_trouble(self) -> str | None:
        """What is wrong with the root's guard hook, as the agents' start judges it (premarket/launch/headless.py `refusal_problem`, with
        the
        `python3` Claude Code starts it with), or None when it judges. Asked again only when the hook's file is not as it was when last
        asked. A file that cannot be read keeps no verdict: it is asked each time, and is never a hook that judges."""
        hook = self._root.joinpath(*GUARD)
        with self._verdict_lock:
            try:
                digest = digest_of(hook)
            except OSError as problem:
                return headless.asked_of_hook(self._root, headless.refusal_problem) or HOOK_UNREAD % (problem.strerror or problem)
            if self._verdict is not None and self._verdict[0] == digest:
                return self._verdict[1]
            trouble = headless.asked_of_hook(self._root, headless.refusal_problem)
            try:
                kept = digest_of(hook) == digest          # the file judged is still the file: else nothing is kept
            except OSError:
                kept = False
            if kept:
                self._verdict = (digest, trouble)
            return trouble

    def at_work(self, day: str) -> Started | None:
        """The line at work on the day, typed on it or naming it, or None."""
        own = self._processes.at_work(("terminal", day))
        if own is not None:
            return own
        with self._named_lock:
            typed_on = [typed for typed, names in self._named.items() if day in names]
        for typed in typed_on:
            naming = self._processes.at_work(("terminal", typed))
            if naming is not None:
                return naming
        return None

    def run(self, day: str, by: str, words: Sequence[str], shown: str, named: Sequence[str] = ()) -> Running:
        """Start a line the hook allowed, as its words, for the person `by`; `shown` is the line as the desk log keeps it, `named` the days
        its words name, each held with the day it was typed on while it runs. Raises CannotStartError."""
        return self._begin(day, by, "line", Spawn(tuple(words), engine_environment(), output=Output(), shown=shown), named)

    def ask(self, day: str, by: str, question: str, limits: Mapping[str, Any], shown: str) -> Running:
        """Start a question to Claude Code under the job card's `limits`, with the stage's environment, as a run nobody watches is
        started: the hook then holds each call the question makes. `shown` is the line as the desk log keeps it. Raises CannotStartError."""
        words = self._runner.question(self._root, limits)
        spawn = Spawn(tuple(words), unattended(engine_environment()), given=question, output=Output(), shown=shown)
        return self._begin(day, by, "question", spawn)

    def _begin(self, day: str, by: str, kind: str, spawn: Spawn, named: Sequence[str] = ()) -> Running:
        """Start the line under the day's key, holding the other days it names (`at_work`), and answer it with the moment it began."""
        with self._named_lock:
            self._named[day] = tuple(name for name in named if name != day)
        began = time.monotonic()
        started = self._processes.begin(("terminal", day), kind, by, spawn)
        return Running(("terminal", day), began, spawn.output, kind == "question", started.process)

    def ended(self, running: Running) -> Ran:
        """Wait for the line to end, stopping it at its time limit, and answer how it ended. No lock is held while it waits."""
        code, stopped = self._processes.outlasted(running.key, self._seconds)
        printed, truncated = running.output.taken(GRACE)
        output, cost = answer_of(printed) if running.asked else (printed, None)
        return Ran(code, round(time.monotonic() - running.began, 1), output, truncated, stopped, running.asked, cost, running.process)

    @property
    def minutes(self) -> float:
        """The time limit of a line, in minutes."""
        return self._seconds / 60
