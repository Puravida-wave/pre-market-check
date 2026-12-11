"""The notes people leave on a market or an item: feedback/notes/<day>.json, kept apart from every run. The one place the notes file
is read and written."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from premarket.core import atomic
from premarket.core.recording import Recording
from pydantic import TypeAdapter

from desk.schemas.decisions import FeedbackNote
from desk.sources.files import read_objects
from desk.sources.held import keys_of, shaped, whole
from desk.sources.shape import DataApp
from desk.sources.unreadable import UnreadableError, unreadable_on_disk_error

FEEDBACK = "feedback"       # the folder of what the desk said: the agents may not read it
NOTES = "notes"             # the folder in it that holds the notes
NOTE_KEYS = keys_of(FeedbackNote)
NOTE_ROWS = TypeAdapter(list[FeedbackNote])


def note_row(record: dict[str, Any]) -> dict[str, Any]:
    """A note as the answer gives it: its keys, a key the record lacks (a note written by hand may lack its `at`) as None."""
    return shaped(NOTE_KEYS, record)


@unreadable_on_disk_error
class NoteFile:
    """The notes of each day, a list in a file of its own, in the order they were left."""

    def __init__(self, app: DataApp) -> None:
        self._folder = app.root / FEEDBACK / NOTES
        self._runs = app.runs

    def path(self, day: str) -> Path:
        """The file that holds a day's notes."""
        return self._folder / (f"{day}.json")

    def _no_links(self, day: str) -> None:
        """Say UnreadableError when the folder of feedback, the folder of notes or the day's file is a link: a note is never read from, or
        written to, a place the link leads to."""
        for place in (self._folder.parent, self._folder, self.path(day)):
            if place.is_symlink():
                raise UnreadableError(f"{place.name} is a link, so the notes are not used.")

    def read(self, day: str) -> tuple[dict[str, Any], ...]:
        """The notes of a day as the file holds them, oldest first. A day with no notes has none. A file that cannot be read, has an entry
        that is not a note (as the answer says a note is), or lies behind a link is UnreadableError as a whole: the one place a change
        and a read are both held, so a note is never added to a file that cannot be read."""
        self._no_links(day)
        records = read_objects(self.path(day), "the notes")
        whole(NOTE_ROWS, [note_row(record) for record in records], self.path(day).name, "the notes")
        return records

    def _place(self, day: str) -> Path:
        """The file a day's notes are written to, its folders made. UnreadableError when a link lies in the way."""
        self._no_links(day)
        self._folder.mkdir(parents=True, exist_ok=True)
        self._no_links(day)
        return self.path(day)

    def prepare(self, day: str, fields: dict[str, Any], who: tuple[str, str | None], at: str) -> Recording:
        """The change that adds a note (`fields`: its text and what it is about) under the name and role in `who`, used as `with
        notes.prepare(...) as change`: when the `with` has begun the file has been read whole, `change.record` is the note and
        `change.write()` writes the notes with it added. UnreadableError, and nothing written, when the file cannot be read or a link lies
        in the way."""
        place = self._place(day)

        def check() -> tuple[dict[str, Any], Any]:
            notes = self.read(day)
            numbers = [note["id"] for note in notes if isinstance(note.get("id"), int)]
            note = dict({"id": max([*numbers, 0]) + 1}, **fields, by=who[0], role=who[1], at=at)
            return note, lambda: atomic.write_json(place, [*notes, note])

        return Recording(self._runs, place, check)
