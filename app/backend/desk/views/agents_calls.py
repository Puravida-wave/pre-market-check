"""What each agent did in a run, counted from the guard's log: the lines of the day, in the run's own time, as GET /logs reads them
(views/timeline.py `of_day`), told in the workshop app's words. The Chief's are the lines with no helper's name, the stop check's
included."""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from premarket.agent.run import HELPERS
from premarket.core.textutil import clipped

from desk.sources.agents import LEAD
from desk.views.agents_run import Run
from desk.views.agents_words import GUARD_LOG_UNREADABLE, NO_START
from desk.views.pieces import Problems, left_out
from desk.views.timeline import of_day, session_of

if TYPE_CHECKING:
    from desk.sources import Source
    from desk.sources.files import Tail

ONLY_THE_NEWEST = ("Only the newest lines of the guard's log were read, so the calls and refusals are those of these lines, and the run "
                   "may have made more.")
RUN_HAS_NO_START = "The run of the agents has no start on record, so its calls cannot be told from the other work in the guard's log."
Line = tuple[dict[str, Any], dict[str, Any]]


def lines_of_the_run(tail: Tail, day: str, known: Sequence[str], run: Run, sessions: Sequence[str]) -> list[Line]:
    """The lines of the guard's log that are of the day and in the run's own time. A run at work has no session on record yet (the log of
    the runs is written when it ends): the sessions of its calls that name the day are taken as its own, so its other calls, which name
    no day (the Chief's hand-offs), are counted too."""
    window = run.window()
    named = [(record, said) for _, record, said in of_day(tail, day, known, sessions) if window.holds(said["ts"])]
    if run.working:
        own = sorted({session_of(record) for record, said in named if said["day"] is not None} - {None})
        named = [(record, said) for _, record, said in of_day(tail, day, known, list(sessions) + own) if window.holds(said["ts"])]
    return named


def blank(handed: int) -> dict[str, Any]:
    """What an agent has done before its first line is counted."""
    return {"calls": 0, "refused": 0, "last": None, "handed": handed}


def tallies(lines: Sequence[Line]) -> dict[str, dict[str, Any]]:
    """For the Chief and each helper: its calls, how many the guard refused, its last call and, for a helper, how many times the Chief
    handed it work (a hand-off the guard let through)."""
    found = {name: blank(0) for name in (LEAD, *HELPERS)}
    for record, said in lines:
        who = said["actor"] if said["actor"] in HELPERS else LEAD
        found[who]["calls"] += 1
        found[who]["refused"] += 1 if said["blocked"] else 0
        _, text, _ = clipped(said["actor"], said["text"], None)
        found[who]["last"] = {"at": said["ts"], "text": text, "blocked": said["blocked"]}
        if who == LEAD and said["kind"] == "delegate" and record.get("subagent_type") in HELPERS:
            found[record["subagent_type"]]["handed"] += 1
    return found


def what_was_done(source: Source, day: str, run: Run, sessions: Sequence[str],
                  problems: Problems) -> tuple[dict[str, dict[str, Any]] | None, str]:
    """(what each of the Chief and the helpers did in the run, why it cannot be told). The first is None when it cannot be told: the run has
    no start on record, or the guard's log cannot be read, and `problems` says which. Lines left out of the log, and a log of which only the
    newest lines were read, are said in `problems` and the counts are of the lines that were read. `sessions` are those of the day's
    runs."""
    if run.window() is None:
        problems.add("run", RUN_HAS_NO_START)
        return None, NO_START
    tail = problems.take("calls", source.logs.guard_tail)
    if tail is None:
        return None, GUARD_LOG_UNREADABLE
    if tail.damaged:
        problems.add("calls", left_out(tail.damaged, tail.name, "the guard's log"))
    if tail.truncated:
        problems.add("calls", ONLY_THE_NEWEST)
    return tallies(lines_of_the_run(tail, day, source.days.names(), run, sessions)), ""
