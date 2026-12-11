"""How an endpoint runs: a read holds the copy for reading, and a change is one change a person asked for, from the check that the desk log
can take its line to the line itself. An endpoint calls the views and the services inside one of these:

    with reading(ctx):                                  # GET: the copy held; a file that cannot be read is 409 `unreadable`
    with changing(ctx, body) as desk:                   # POST or PUT: under the write lock, its lines on the desk log
    with recording(ctx, body) as desk:                  # a change that records a decision: then the history takes it in
    with replacing(ctx, body) as desk:                  # the reset of the copy: it holds nothing of the copy itself

Every change is written here, in one place: the log is checked first, the change is made under the write lock, and what it leaves on
the log is written before the lock is let go. A refusal is one blocked line. A change that makes a record has its line first and its
record second (DeskLog.record), after every check that could refuse it: so a record never lacks its line, and nothing is ever put back.
A line with no record after it means the record could not be written (a second line says so), or the App was stopped between the two.

A change waits for the one before it `change_wait` seconds at most (CHANGE_WAIT), then is refused, 409 `run_in_progress`, with nothing
done. A run of the checks holds the lock while the engine runs, which may be minutes, and a page gives up on an answer after 20 seconds:
without the limit, a decision whose page gave up would still be recorded once the run ended, and the person's second press recorded it
again. With it, every change is answered, made or refused, before its page gives up, so a second press never meets a first still
waiting. The end of work an earlier change began (the second change of a Terminal line, which says how it ended) is not refused: it
waits as long as it takes."""
from __future__ import annotations

import contextlib
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from typing import TYPE_CHECKING, Any, NoReturn

from premarket.practice.common import NAME, ApiError, as_refused

from desk.core.refusals import (
    file_not_found,
    log_unwritable,
    no_room_on_the_log,
    record_unwritable,
    unreadable,
    unreadable_change,
    waited_too_long,
)
from desk.services.history import caught_up
from desk.sources.desk_log import DeskLog, LogUnwritableError, RecordUnwritableError
from desk.sources.unreadable import NotThereError, UnreadableError, disk_said_no

if TYPE_CHECKING:
    from desk.core.context import DeskApp

CHANGE_WAIT = 5.0           # seconds a change waits for the one before it: well under the 20 a page waits for an answer


class Lines:
    """The lines of one change, kept until the change is done. It is the change's store while the services and the shared code run, so
    a line is written once, with the change that made it."""

    def __init__(self, log: DeskLog) -> None:
        self._log = log
        self.found: list[dict[str, Any]] = []

    def line(self, source: str, actor: object, kind: str, text: str, **more: object) -> dict[str, Any]:
        """A line shaped as the log shapes it, not yet kept."""
        return self._log.line(source, actor, kind, text, **more)

    def add(self, source: str, actor: object, kind: str, text: str, **more: object) -> None:
        """Keep a line, shaped as the log shapes it."""
        self.found.append(self._log.line(source, actor, kind, text, **more))

    def record(self, write: Callable[[], None], actor: object, kind: str, text: str, **more: object) -> None:
        """Make a record, its line first: the desk log's own order (DeskLog.record)."""
        self._log.record(write, actor, kind, text, **more)

    def say(self, actor: object, kind: str, text: str, **more: object) -> dict[str, Any]:
        """Write a person's line now, before the command it names begins (DeskLog.say). It is a command's first line: the lines kept
        are written when the change is done, after it."""
        return self._log.say(actor, kind, text, **more)

    def has_refusal(self) -> bool:
        """True when a blocked line is already kept: the shared check that refused made it."""
        return any(line["blocked"] for line in self.found)


def actor_of(body: object) -> object:
    """Who a refused request says it is from: the `by` of its body, as it came. The desk log keeps it only when it is a name."""
    return body.get("by") if isinstance(body, dict) else None


def day_in(body: object) -> str | None:
    """The day a body names, when it names one that is a day's name: what a line of the log says the change was about."""
    day = body.get("day") if isinstance(body, dict) else None
    return day if isinstance(day, str) and NAME.fullmatch(day) else None


@contextmanager
def reading(app: DeskApp) -> Iterator[None]:
    """A read: the copy is held for reading while it runs, and a file that cannot be read is a 409 that says which (404
    `file_not_found` for a file the listing does not give)."""
    with app.guard.reading():
        try:
            yield
        except UnreadableError as problem:
            raise unreadable(str(problem)) from problem
        except NotThereError as problem:
            raise file_not_found(str(problem)) from problem


@contextmanager
def changing(app: DeskApp, body: object, *, ends_work: bool = False) -> Iterator[DeskApp]:
    """A POST or PUT: it runs as a change, under the write lock, with the copy held for reading. It gives the desk as the change sees it:
    every part is the App's own except `store`, which keeps the change's lines. `ends_work`: it says how work an earlier change began
    ended, so it waits for the lock as long as it takes and is never refused for the wait."""
    with _change(app, body, app.guard.reading(), None if ends_work else app.change_wait) as desk:
        yield desk


@contextmanager
def recording(app: DeskApp, body: object) -> Iterator[DeskApp]:
    """A change that records what a person decided: as `changing`, and once it is recorded and answered, the history takes in what it
    recorded, as the engine's own commands that record do at their end. A change that was refused recorded nothing, and nothing follows."""
    with changing(app, body) as desk:
        yield desk
    caught_up(app, day_in(body))


@contextmanager
def replacing(app: DeskApp, body: object) -> Iterator[DeskApp]:
    """A change that replaces the copy: it holds nothing of the copy itself, because the replacement waits for every reader."""
    with _change(app, body, contextlib.nullcontext(), app.change_wait) as desk:
        yield desk


@contextmanager
def _change(app: DeskApp, body: object, hold: AbstractContextManager[Any], wait: float | None) -> Iterator[DeskApp]:
    """One change: the log is checked first, then what runs inside runs under the write lock and `hold`, and what it left on the log is
    written: a refusal is a blocked line unless the refusing check wrote one. The line of a record is written before the record (see
    DeskLog.record), and nothing is ever put back. The lock is waited for `wait` seconds at most (None: as long as it takes)."""
    room = app.log.room()
    if room is not None:
        raise no_room_on_the_log(*room)
    lines = Lines(app.log)
    with _locked(app, body, wait), hold:
        try:
            yield app.for_a_change(lines)
        except ApiError as refusal:
            _put(app, lines.found + ([] if lines.has_refusal() else [_refusal_line(app, body, refusal)]))
            raise
        except UnreadableError as problem:
            _refuse_unreadable(app, body, lines, problem)
        except OSError as problem:
            # The shared code reads files of its own (the people, the drafts, the confirmations) and does not catch every way the disk can
            # say no. A record that cannot be written is RecordUnwritableError below, so this is a file that could not be looked at: none
            # is begun.
            _refuse_unreadable(app, body, lines, UnreadableError(disk_said_no(problem)))
        except LogUnwritableError as problem:
            raise log_unwritable() from problem
        except RecordUnwritableError as problem:
            _put(app, lines.found)
            raise record_unwritable(problem.said) from problem
        _put(app, lines.found)


@contextmanager
def _locked(app: DeskApp, body: object, wait: float | None) -> Iterator[None]:
    """The write lock, waited for `wait` seconds at most (None: as long as it takes). A change that waited its time is refused, with its
    blocked line, and does nothing."""
    if not app.write_lock.acquire(timeout=-1 if wait is None else wait):
        refusal = waited_too_long(wait)
        _put(app, [_refusal_line(app, body, refusal)])
        raise refusal
    try:
        yield
    finally:
        app.write_lock.release()


def _refuse_unreadable(app: DeskApp, body: object, lines: Lines, problem: UnreadableError) -> NoReturn:
    """Refuse, 409 `unreadable`, a change that needs a file that cannot be read: the file is named, and nothing was recorded."""
    refusal = unreadable_change(problem)
    _put(app, [*lines.found, _refusal_line(app, body, refusal)])
    raise refusal from problem


def _refusal_line(app: DeskApp, body: object, refusal: ApiError) -> dict[str, Any]:
    """The blocked line for a change that was refused, under the name of the person who asked."""
    return app.log.line("person", actor_of(body), "blocked", as_refused(refusal.message), blocked=True, scenario=day_in(body))


def _put(app: DeskApp, lines: list[dict[str, Any]]) -> None:
    """Write the lines in one piece. A log that cannot be written is a change that cannot be made."""
    try:
        app.log.write(lines)
    except OSError as problem:
        raise log_unwritable() from problem
