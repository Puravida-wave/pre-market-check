"""The history of the App's root (premarket/ledger/history.py), brought up to date after the App wrote.

The engine's commands that write (run, recheck, approve, confirm, set) add what they wrote at their end: premarket/cli/cli.py `synced` calls
the
history's `catch_up`. What a person records in the App, and what a run of the agents, a recheck or the scheduler the App started wrote, is
added the same way, by `sync_safely`, which `catch_up` calls too. `catch_up` says its sentences on stderr, which nobody reads for a server,
so this answers the same sentences instead, for the desk log. The files are the record that was made: a history that cannot be updated
never undoes or refuses it, and the next sync catches up. In a sandbox the root is the copy, whose config/history.json always names a folder
inside it (sandbox.py, `keep_history_inside`): what is done in the copy never goes into the firm's history.

HistoryReader, beside it, reads the same history for GET /history and writes nothing: it never makes the folder, the database, a seal or a
row, and in a sandbox it reads the copy's own history only."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, TypeVar

from premarket.ledger.history import (
    HistoryError,
    NoHistory,
    Store,
    history_folder,
    open_store,
    sealed_files,
    shown,
    sync_safely,
    verdict_sentence,
    verify,
)
from premarket.ledger.sources import parse_json

from desk.sources.shape import DataApp
from desk.sources.unreadable import UnreadableError, unreadable_on_disk_error

T = TypeVar("T")

# What the page says of a history it cannot show: a sandbox's copy with none yet, and one whose settings place it outside the copy.
NONE_IN_THE_COPY = "There is no history in the sandbox's copy yet. It starts when the checks run or something is recorded here."
OUTSIDE_SHOWN = "config/history.json puts the history outside the sandbox's copy, so the copy has no history of its own to show."


def inside(folder: Path, root: Path) -> bool:
    """True when the folder lies inside the root, once `..` and every link on the way are followed, so that none leads out of it. One that
    cannot be followed to its end (a loop of links) is not inside."""
    try:
        return folder.resolve().is_relative_to(root.resolve())
    except (OSError, RuntimeError):     # RuntimeError: a loop of links, as Python before 3.13 says it
        return False


class HistoryFiles:
    """The history of one root: the repo's, or the sandbox's copy."""

    def __init__(self, root: Path) -> None:
        self._root = Path(root)

    def catch_up(self) -> tuple[str, ...]:
        """Add to the history what the root holds that it does not hold as it is. Answers the history's own sentence for each thing that
        went wrong, so none when the history now holds everything. Nothing is raised: what a person decided is on file and answered."""
        return sync_safely(self._root).sentences


@unreadable_on_disk_error
class HistoryReader:
    """The history of the data's root, only read: the repo's, or the sandbox's copy, whose history must lie inside it. Each part says what
    could not be read as UnreadableError, in the history's own words: no part is ever an empty answer for a history that is not there."""

    def __init__(self, app: DataApp) -> None:
        self._root = Path(app.root)
        self._copy = app.sandbox is not None

    def where(self) -> str:
        """The history's folder as config/history.json names it: from the root when it lies under it. UnreadableError when that file cannot
        be used."""
        return shown(self._named(), self._root)

    def verdict(self) -> dict[str, Any]:
        """{"intact", "sentence"} as `history verify` finds it. UnreadableError when there is no history yet, with the words that say so."""
        self._folder()
        with self._said():
            found = verify(self._root)
        return {"intact": not found.problems, "sentence": verdict_sentence(found)}

    def counts(self) -> dict[str, int]:
        """How many rows each table of the history holds: a table with none is not in it. UnreadableError when the history cannot be
        opened."""
        return self._in_store(lambda store: store.counts())

    def newest(self, size: int, skip: int) -> list[dict[str, Any]]:
        """The `size` newest rows after the `skip` newest, newest first: {"seq", "table", "at", "source", "fields"}. `fields` is the record
        the row holds, or None when its text is not a record."""
        rows = self._in_store(lambda store: store.newest(size, skip))
        return [{"seq": row.seq, "table": row.table_name, "at": row.recorded_at, "source": row.source, "fields": record_of(row.body)}
                for row in rows]

    def sealed(self) -> dict[str, int] | None:
        """{"files", "last_seq"}: the sealed files so far and the last row they hold, or None when nothing is sealed."""
        files, _ = sealed_files(self._folder())
        return {"files": len(files), "last_seq": files[-1].last} if files else None

    def _named(self) -> Path:
        """The folder config/history.json names, or UnreadableError when that file is there and cannot be used."""
        try:
            return history_folder(self._root)
        except HistoryError as problem:
            raise UnreadableError(str(problem)) from problem

    def _folder(self) -> Path:
        """The folder the history is read from: in a sandbox only one inside the copy."""
        folder = self._named()
        if self._copy and not inside(folder, self._root):
            raise UnreadableError(OUTSIDE_SHOWN)
        return folder

    @contextmanager
    def _said(self) -> Iterator[None]:
        """What the history refuses, said in its own words as UnreadableError (in a sandbox, no history yet is the copy's own sentence)."""
        try:
            yield
        except NoHistory as problem:
            raise UnreadableError(NONE_IN_THE_COPY if self._copy else str(problem)) from problem
        except HistoryError as problem:
            raise UnreadableError(str(problem)) from problem

    def _in_store(self, ask: Callable[[Store], T]) -> T:
        """What `ask` answers from the history opened for reading only: the database is never made, and nothing can be written to it."""
        folder = self._folder()
        with self._said(), open_store(folder, create=False, read_only=True) as store:
            return ask(store)


def record_of(text: str) -> dict[str, Any] | None:
    """The record a row's text holds, as the history reads it, or None when the text is not a JSON object."""
    try:
        record = parse_json(text)
    except ValueError:
        record = None       # not JSON at all: no record, as for JSON that is not an object
    return record if isinstance(record, dict) else None
