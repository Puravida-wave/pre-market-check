"""GET /api/live: one running log of a day, built from every source at once (desk/views/live_lines.py), what still runs beside it, and the
cursor that gets only what came since (desk/views/live_cursor.py).

The processes are the ones the App holds of the day and of no day (desk/sources/registry.py); the guard's log and the desk log are read
as their last whole lines (LogFiles.guard_stretch and desk_stretch). Without a cursor the answer is the latest LATEST lines of the day.
With one it is every line since, the newest MOST when more came, and `missed` counts what it does not give: lines a process let go from
its bounded output after the cursor, and lines older than the MOST. A cursor is held to what the server holds: a process it names must be
one of the day the App still holds, with no more lines or moments than it has had; a process at work that it leaves out, or one the App
started since and has let go already, cannot be placed; a place in a log must be where a line of its last whole lines begins. Any of these
is NotACursorError, and the page reads the log again with no cursor. A log that cannot be read leaves its lines out, with its sentence in
`problems`, and the cursor keeps its place in it."""
from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from desk.sources.logs import runs_of
from desk.views.live_cursor import Cursor, NotACursorError, Place, cursor_of, cursor_text
from desk.views.live_lines import Keyed, desk_lines, guard_lines, moments_of, printed_lines, sessions_at_work, settled
from desk.views.pieces import Problems, left_out
from desk.views.processes import sentence_of, title_of
from desk.views.timeline import sessions_of

if TYPE_CHECKING:
    from desk.core.context import DeskApp
    from desk.sources.registry import Seen

LATEST = 200                # the lines of an answer read with no cursor: the newest of the day
MOST = 500                  # the most lines one answer gives after a cursor: the newest
CAN_STOP = ("agents", "recheck", "scheduler")       # what a person stops here: POST /agents/stop and POST /scheduler/stop
LOGS = MappingProxyType({"guard": "the guard's log", "desk": "the desk log"})


def live_answer(app: DeskApp, day: str, after: str | None) -> dict[str, Any]:
    """The answer of GET /api/live for the day, after the cursor `after` when one is given. Raises NotACursorError."""
    cursor = cursor_of(after) if after is not None else None
    if cursor is not None and (cursor.launch, cursor.day) != (app.registry.launch, day):
        raise NotACursorError("the cursor is of another launch of the App, or of another day")
    problems = Problems()
    issued = app.registry.issued()
    everything = [one for one in app.registry.all() if one.number <= issued]
    if cursor is not None and (cursor.issued > issued or set(range(cursor.issued + 1, issued + 1)) - {one.number for one in everything}):
        raise NotACursorError("the cursor names processes the App never started, or has let go since")
    seen = [one for one in everything if one.opened.day in (day, None)]
    lines, let_go, at_work = processes_part(app, seen, cursor)
    guard, guard_end = guard_part(app, day, cursor, problems)
    desk, desk_end = desk_part(app, day, cursor, problems)
    found = sorted(lines + guard + desk, key=lambda keyed: keyed[0])
    given = found[-(MOST if cursor is not None else LATEST):]
    missed = let_go + len(found) - len(given) if cursor is not None else 0
    cursor_now = Cursor(app.registry.launch, day, issued, guard_end, desk_end, at_work)
    return {"day": day, "cursor": cursor_text(cursor_now), "running": running_of(app, seen),
            "lines": [shown for _, shown in given], "missed": missed, "problems": problems.list()}


def processes_part(app: DeskApp, seen: list[Seen], cursor: Cursor | None) -> tuple[list[Keyed], int, dict[int, Place]]:
    """(the lines of the processes since the cursor, how many lines they let go since it, the place of each that is still at work)."""
    if cursor is not None and set(cursor.at_work) - {one.number for one in seen}:
        raise NotACursorError("the cursor names a process that is not one of the day's")
    lines: list[Keyed] = []
    let_go, at_work = 0, {}
    for one in seen:
        place = cursor.at_work.get(one.number) if cursor is not None else None
        done_before = cursor is not None and one.number <= cursor.issued and place is None
        since = app.registry.heard(one.id, place.lines if place is not None else 0)
        if since is None:
            continue                # let go since it was listed: a cursor that names it is refused on the next read
        moments, still = moments_of(app, one), one.state == "running" or since.reading
        if done_before and still:
            raise NotACursorError("the cursor leaves out a process at work")
        if place is not None and (place.lines > since.printed or place.moments > len(moments)):
            raise NotACursorError("the cursor names more of a process than it has had")
        since = settled(one, since)
        if not done_before:
            lines += moments[place.moments if place is not None else 0:] + printed_lines(one, since)
            let_go += since.let_go
        if still:
            at_work[one.number] = Place(since.printed, len(moments))
    return lines, let_go, at_work


def guard_part(app: DeskApp, day: str, cursor: Cursor | None, problems: Problems) -> tuple[list[Keyed], int]:
    """(the guard's lines of the day since the cursor, where the next line of the log begins). The calls of a run of the agents that
    name no day are of the day when the run is on record with their session, or works on the day now."""
    stretch = problems.take("guard", app.source.logs.guard_stretch)
    if stretch is None:
        return [], cursor.guard if cursor is not None else 0
    after = placed(stretch.begins, cursor.guard if cursor is not None else None, stretch.damaged, problems, ("guard", stretch.name))
    known = app.source.days.names()
    agents = problems.take("runs", app.source.logs.agent_tail)
    sessions = sessions_of(runs_of(agents, day)) if agents is not None else []
    if app.agent.busy_with(day):
        sessions += sessions_at_work(stretch, day, known)
    return guard_lines(stretch, after, day, known, sessions), stretch.end


def desk_part(app: DeskApp, day: str, cursor: Cursor | None, problems: Problems) -> tuple[list[Keyed], int]:
    """(the desk log's lines about the day or no day since the cursor, where the next line of the log begins). When the App wrote each
    line is read after the lines: the log keeps it under the lock a reading of it waits for, so no line read lacks it."""
    stretch = problems.take("desk", app.source.logs.desk_stretch)
    if stretch is None:
        return [], cursor.desk if cursor is not None else 0
    after = placed(stretch.begins, cursor.desk if cursor is not None else None, stretch.damaged, problems, ("desk", stretch.name))
    return desk_lines(stretch, after, day, app.log.heard()), stretch.end


def placed(begins: frozenset[int], after: int | None, damaged: int, problems: Problems, log: tuple[str, str]) -> int:
    """Where to read a log from: the cursor's place in it, which must be where one of its last whole lines begins, or its first line.
    The lines of it that cannot be read are said in `problems` under the log's part (`log`: its part and its file's name)."""
    part, name = log
    if damaged:
        problems.add(part, left_out(damaged, name, LOGS[part]))
    if after is not None and after not in begins:
        raise NotACursorError(f"the cursor's place in {name} is not where one of its lines begins")
    return after if after is not None else 0


def running_of(app: DeskApp, seen: list[Seen]) -> list[dict[str, Any]]:
    """Each process of the day or of no day that runs, the newest first: as GET /processes says it, with the step it is at."""
    return [{"process": one.id, "kind": one.opened.kind, "title": title_of(one.opened.kind, one.opened.line), "by": one.opened.by,
             "started_at": one.started_at, "seconds": one.seconds, "step": step_at(one), "sentence": sentence_of(app, one),
             "can_stop": one.opened.kind in CAN_STOP} for one in seen if one.state == "running"]


def step_at(one: Seen) -> dict[str, Any] | None:
    """The step a process is at: the first one not done; None for a kind with no steps, or once every step is done."""
    at = next((step for step in one.steps if step.summary is None), None)
    return {"number": at.n, "of": len(one.steps), "name": at.name} if at is not None else None
