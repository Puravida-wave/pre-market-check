"""GET /terminal: what the Terminal's panel says before a person types: the lines the guard hook allows, the last lines typed, and whether
a question to Claude can be asked now, with the model and the cost limit it runs under."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from pydantic import TypeAdapter

from desk.schemas.processes import TypedLine
from desk.sources.files import Tail
from desk.sources.held import split
from desk.views.pieces import Problems, left_out

if TYPE_CHECKING:
    from desk.core.context import DeskApp

# The lines the guard hook allows (ALLOWED_SHELL of .claude/hooks/guard.py), written out with a few words for each, as a person types them.
# The hook holds a pattern, not lines, and has no words for a person; the App never runs the hook's code to read it. So the list is the
# App's own, and tests/test_terminal.py holds each line to the hook's own pattern and every command of the engine the pattern allows to a
# line here, as premarket/core/controls.py's locked actions are held to the hook's sentences, so the list cannot drift from the wall. The
# hook
# judges every line typed all the same: this list only says what may be typed. The words of an engine line are the engine's own help of
# that command (premarket/cli/cli.py), word for word, and the same test holds them to it.
ALLOWED = (
    ("python3 -m premarket steps", "show the 16 steps of the workflow"),
    ("python3 -m premarket checks", "list the registered checks"),
    ("python3 -m premarket run <day>", "steps 1 to 6: run all checks and write the evidence sheet"),
    ("python3 -m premarket cite <day>", "step 11: check the agent's findings.json against the inputs and the engine"),
    ("python3 -m premarket recheck <day>", "step 15: run again and report what changed; with two scenarios, compare them"),
    ("python3 -m premarket naive <day>", "the one-script alert check from the desk's notebook: unacknowledged errors, nothing else"),
    ("python3 -m premarket usage", "is the agent alive? writes runs/usage.md"),
    ("python3 -m premarket handover", "write runs/handover.md, the note for the people who would run it for real"),
    ("python3 -m unittest discover -s tests", "the test suite"),
    ('claude -p "<question>"', "a question to Claude, which reads and searches this folder and changes nothing"),
)
HISTORY = 50               # the lines typed that the panel shows, the newest
TYPED_LINE = TypeAdapter(TypedLine)


def typed_line(line: dict[str, Any]) -> dict[str, Any]:
    """A line of the desk log that says how a line typed in the Terminal ended, as the history gives it (`TypedLine`): what the line holds,
    a key it lacks as None."""
    return {"at": line.get("ts"), "by": line.get("actor"), "line": line.get("line"), "allowed": line.get("blocked") is not True,
            "sentence": line.get("text"), "exit": line.get("exit"), "seconds": line.get("seconds")}


def history_rows(tail: Tail, problems: Problems) -> list[dict[str, Any]]:
    """The last lines typed in the Terminal, oldest first, from the end of the desk log: each line's second line, which says how it ended
    (refused, or run with its exit code and its time). The lines of the log that cannot be read, and the lines of the Terminal that are not
    a row of `TypedLine`, are left out, and `problems` says how many."""
    kept, misfits = split(TYPED_LINE, [typed_line(line) for _, line in tail.lines if line.get("kind") == "terminal"])
    if tail.damaged + misfits:
        problems.add("history", left_out(tail.damaged + misfits, tail.name, "the desk log"))
    return kept[-HISTORY:]


def claude_part(app: DeskApp, problems: Problems) -> dict[str, Any] | None:
    """Whether a question can be asked now, with the sentence of the switch or of the runner when it cannot, and the job card's model and
    cost limit. None, with its sentence in `problems`, when the job card cannot be read: no question runs without its limits."""
    limits = problems.take("claude", app.source.config.run_limits_shown)
    if limits is None:
        return None
    stage = app.source.config.agent_stage()
    sentence = stage["reason"] if not stage["enabled"] else app.processes.unavailable()
    return {"available": sentence is None, "sentence": sentence, "model": limits["model"], "max_budget_usd": limits["max_budget_usd"]}


def terminal_answer(app: DeskApp) -> dict[str, Any]:
    """The Terminal's panel. It changes nothing."""
    problems = Problems()
    history = problems.take("history", lambda: history_rows(app.source.logs.desk_tail(), problems))
    return {"allowed": [{"line": line, "what": what} for line, what in ALLOWED], "history": history, "claude": claude_part(app, problems),
            "problems": problems.list()}
