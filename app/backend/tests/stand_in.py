"""What the App's tests start in place of `./pm agent`, `./pm recheck`, `python3 -m premarket schedule start`, the guard hook and a
question to Claude Code: it never starts Claude Code and spends nothing, and it leaves on disk what each of them leaves, through the
engine's own code. One module: the runner the App is given (`StandIn`) and the program it starts.

    python3 stand_in.py agents <root> <day> <run|recheck> <stream>     <stream>: messages of Claude Code's stream-json, as JSON, which
                                                                  it prints as `./pm agent` prints them (premarket/launch/commands.py
                                                                  agent_lines): the result when it finishes, the rest as it begins
    python3 stand_in.py scheduler <root>
    python3 stand_in.py guard <the lines it allows, as JSON>      a call on stdin, as Claude Code gives the hook one
    python3 stand_in.py claude <root> <answer>                    a question on stdin; prints a result as `claude -p` does
    python3 stand_in.py say <bytes> <exit code>                   a line of the Terminal that prints and ends
    python3 stand_in.py hang [<name>]                             a line of the Terminal that waits until it is stopped; the name, when
                                                                  given, tells this one apart in the machine's list of processes
    python3 stand_in.py env                                       a line of the Terminal that prints its whole environment, one
                                                                  NAME=value a line

A run of the agents says in the day's status that it began (agent_record.Recorder), prints the stream it was given, then waits. Ctrl+C
(SIGINT) or a plain kill (SIGTERM) ends it as a run a person stopped, as `./pm agent` ends then; SIGUSR1 ends it as a run that finished.
The scheduler takes runs/schedule.lock as `schedule start` does, waits for Ctrl+C or a kill, and lets the lock go. It waits on the
signals themselves: no clock, no polling."""
from __future__ import annotations

import json
import os
import signal
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

STAND_IN = Path(__file__).resolve()
STOPS = (signal.SIGINT, signal.SIGTERM)
FINISHES = signal.SIGUSR1
REFUSED = "Blocked by the guard hook: only the engine commands may run, and this line is not one the test allows."
COST_USD = 0.0123          # what the stand-in says a question cost
QUESTION_FILE = "stand_in_question.json"
STOPPED = 130              # the exit code of a program that Ctrl+C ended


@dataclass(frozen=True)
class StandIn:
    """The runner every test's App starts processes with in place of the real one (desk/sources/processes.py `EngineRunner`): this file,
    for a run of the agents, a recheck, the scheduler, the guard hook and a question to Claude Code, so no test starts Claude Code or spends
    money. `unavailable_says` is the sentence the real runner would give when Claude Code cannot start here, or None. `guard_allows` are
    the lines the stand-in guard lets through, every other one it refuses; `real_guard` asks the copy's own .claude/hooks/guard.py
    instead. `answers` is what the stand-in Claude says to a question. `stream` is what a run of the agents prints, as messages of
    Claude Code's stream-json that `./pm agent` turns into its lines: none by default."""

    unavailable_says: str | None = None
    guard_allows: tuple[str, ...] = ()
    real_guard: bool = False
    answers: str = "An answer of the stand-in."
    stream: tuple[Mapping[str, Any], ...] = ()

    def words(self, kind: str, day: str | None, root: Path) -> list[str]:
        if kind == "scheduler":
            return [sys.executable, str(STAND_IN), "scheduler", str(root)]
        return [sys.executable, str(STAND_IN), "agents", str(root), str(day), kind, json.dumps(list(self.stream))]

    def unavailable(self, root: Path) -> str | None:  # noqa: ARG002 - every runner is asked the same way
        return self.unavailable_says

    def guard(self, root: Path) -> list[str]:
        if self.real_guard:
            return [sys.executable, str(root / ".claude" / "hooks" / "guard.py")]
        return [sys.executable, str(STAND_IN), "guard", json.dumps(list(self.guard_allows))]

    def question(self, root: Path, limits: Mapping[str, Any]) -> list[str]:  # noqa: ARG002 - every runner is asked the same way
        return [sys.executable, str(STAND_IN), "claude", str(root), self.answers]


def a_line(kind: str, *words: str) -> str:
    """A line of the Terminal that runs this program: `say 12 0`, `hang`, as a person would type it."""
    return " ".join([sys.executable, str(STAND_IN), kind, *words])


def wait_for_a_signal() -> int:
    """The first of the signals this process waits for that arrives."""
    return signal.sigwait({*STOPS, FINISHES})


def agents(root: Path, day: str, mode: str, stream: str) -> int:
    from premarket.agent import record as agent_record
    from premarket.agent import run as agent_run
    messages = json.loads(stream)
    recorder = agent_record.Recorder(root, day, mode, "cli", agent_run.DEFAULTS)
    recorder.begin()
    show([message for message in messages if message.get("type") != "result"])
    if wait_for_a_signal() == FINISHES:
        show([message for message in messages if message.get("type") == "result"])
        recorder.finish(0)
        return 0
    recorder.finish_stream(STOPPED, stopped=True)
    return STOPPED


def show(messages: Sequence[Mapping[str, Any]]) -> None:
    """Print the messages as `./pm agent` prints the stream: through the engine's own lines for it."""
    from premarket.launch import commands
    state = {"failed": False, "seen_result": False}
    for message in messages:
        for line in commands.agent_lines(json.dumps(message), state):
            print(line, flush=True)


def scheduler(root: Path) -> int:
    from premarket.schedule import schedule
    lock = schedule.Lock(root / "runs" / "schedule.lock")
    try:
        lock.acquire()
    except schedule.LockHeld as held:
        print(str(held), file=sys.stderr)
        return 1
    try:
        wait_for_a_signal()
    finally:
        lock.release()
    return 0


def guard(allowed: str) -> int:
    """The guard's answer to the call on stdin: exit 0 for a line it allows, 2 with its sentence for any other."""
    call = json.load(sys.stdin)
    if call.get("tool_name") == "Bash" and (call.get("tool_input") or {}).get("command") in json.loads(allowed):
        return 0
    print(REFUSED, file=sys.stderr)
    return 2


def claude(root: str, answer: str) -> int:
    """The question on stdin answered as `claude -p --output-format json` answers it, with what it was asked kept under runs/ for the
    test."""
    (Path(root) / "runs" / QUESTION_FILE).write_text(json.dumps({"question": sys.stdin.read()}), encoding="utf-8")
    print(json.dumps({"type": "result", "subtype": "success", "result": answer, "total_cost_usd": COST_USD}))
    return 0


def say(size: str, code: str) -> int:
    """Print `size` bytes, then end with `code`."""
    sys.stdout.write("x" * int(size))
    return int(code)


def hang(*_name: str) -> int:
    """Wait until stopped: a stop is the exit code of Ctrl+C, SIGUSR1 a clean end."""
    return STOPPED if wait_for_a_signal() in STOPS else 0


def env() -> int:
    """Print every name and value of the environment it was started with."""
    for name, value in sorted(os.environ.items()):
        print(f"{name}={value}")
    return 0


def main(words: Sequence[str]) -> int:
    signal.pthread_sigmask(signal.SIG_BLOCK, {*STOPS, FINISHES})      # held for sigwait from the first moment, so none is lost
    kind, rest = words[0], words[1:]
    if kind in ("guard", "claude", "say", "hang", "env"):
        return {"guard": guard, "claude": claude, "say": say, "hang": hang, "env": env}[kind](*rest)
    root = Path(rest[0])
    sys.path.insert(0, str(root))          # the engine of the folder it works in: the copy's own in sandbox mode
    if kind == "agents":
        return agents(root, rest[1], rest[2], rest[3])
    return scheduler(root)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
