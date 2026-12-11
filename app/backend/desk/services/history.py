"""After the App wrote: the history takes in what was written (desk/sources/history.py), and what it could not take in is on the desk log,
under the history's name, as a blocked line for a person to see. It never changes what a change answered, nor its status.

It follows each change that recorded what a person decided (desk/core/changes.py `recording`), and the end of each run of the agents,
recheck and scheduler the App started (desk/core/context.py). A line of the Terminal is not followed by it: the engine's commands it runs
catch up at their own end, and a question writes nothing."""
from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

from desk.sources.processes import Started

if TYPE_CHECKING:
    from desk.core.context import DeskApp

HISTORY = "the history"                                   # who a line about the history is from: the App's own catch-up, not a person
WROTE = frozenset({"run", "recheck", "scheduler"})        # the kinds of process this App starts that write what the history takes in


def caught_up(app: DeskApp, day: str | None) -> None:
    """Bring the history up to date, while the copy is held so that a reset does not replace it meanwhile, and put what went wrong on the
    desk log in one write, about the day the change was about (None: no day)."""
    with app.guard.reading():
        said = app.history.catch_up()
        if not said:
            return
        lines = [app.store.line("history", HISTORY, "blocked", text, blocked=True, scenario=day) for text in said]
        # The change was made and answered: a desk log that cannot take a line refuses the next change itself, and the next sync catches up.
        with contextlib.suppress(OSError):
            app.store.write(lines)


def after_process(app: DeskApp, started: Started) -> None:
    """What follows the end of a process this App started: the history takes in what a run, a recheck or the scheduler wrote."""
    if started.kind in WROTE:
        caught_up(app, started.day)
