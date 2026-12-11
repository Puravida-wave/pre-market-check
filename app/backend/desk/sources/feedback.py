"""What the desk said: the decisions on record for a day, the notes people left, and the files of feedback/."""
from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from premarket.core import atomic

from desk.sources.decided import digests_of, draft_rows, explanation_rows, hold_rows
from desk.sources.files import is_a_folder, modified_at
from desk.sources.notes import FEEDBACK, NOTES, NoteFile, note_row
from desk.sources.shape import DataApp
from desk.sources.unreadable import NotThereError, UnreadableError, unreadable_on_disk_error

MAX_FILES = 200            # files of feedback/ that are listed
MAX_BYTES = 256 * 1024     # a file larger than this is listed without its content
PROPOSALS = "proposals"     # the folder of changes to a skill that wait for a named person
MAX_SCAN = 5000            # files counted at most: a folder this big is not a folder of notes
GONE = "This file could not be read when the page asked: it was moved or is not readable."
NOT_TEXT = "This file is not text, so its content is not shown."


@dataclass(frozen=True)
class Folder:
    """One walk of feedback/: the files listed (the first MAX_FILES, without their contents), how many more the walk found, and what
    the decisions became, counted over every file it found and not over the listing alone: the labelled cases, and the rows of the
    changes to a skill that wait for a named person."""

    files: list[dict[str, Any]]
    left_out: int
    cases: int
    proposals: list[dict[str, Any]]


def kind_of(relative: str, known: Sequence[str]) -> str:
    """What a file of feedback/ is, by where it lies: a `case` under a day's folder, a `proposal` under proposals/, a `note` under
    a notes/ folder, else `other`."""
    segments = relative.split("/")
    if segments[0] == PROPOSALS:
        return "proposal"
    if NOTES in segments[:-1]:
        return "note"
    return "case" if len(segments) > 1 and segments[0] in known else "other"


def facts_row(path: Path, base: Path, known: Sequence[str]) -> dict[str, Any]:
    """The facts about one file of feedback/ that need no reading of it: its path, kind, size, age and the day its path names. A file
    that is gone since the listing is a row that says so."""
    relative = path.relative_to(base).as_posix()
    first = relative.split("/")[0] if "/" in relative else None
    row = {"path": relative, "kind": kind_of(relative, known), "format": "json" if path.suffix == ".json" else "text", "bytes": 0,
           "modified_at": None, "day": first if first in known else None, "too_big": False, "problem": None}
    try:
        row["bytes"] = path.stat().st_size
        row["modified_at"] = modified_at(path)
    except (OSError, UnreadableError):
        row.update(bytes=0, modified_at=None, problem=GONE)
        return row
    row["too_big"] = row["bytes"] > MAX_BYTES
    return row


def parse_json(text: str) -> tuple[bool, Any]:
    """(True, the document) for text that is JSON, else (False, None), as the engine's one reader parses it (premarket/core/atomic.py
    parse_json): text nested too deep to be read is not JSON either."""
    try:
        return True, atomic.parse_json(text)
    except ValueError:
        return False, None


def read_row(path: Path, base: Path, known: Sequence[str]) -> dict[str, Any]:
    """One file of feedback/ with its content: parsed when it is JSON, else as text. Nothing beyond MAX_BYTES is read. A file that
    cannot be read, or is not text, is a row with its `problem` said."""
    row = dict(facts_row(path, base, known), document=None, text=None, format="text")
    if row["problem"] or row["too_big"]:
        return row
    try:
        with open(str(path), "rb") as handle:
            data = handle.read(MAX_BYTES + 1)
        row["text"] = data.decode("utf-8")
    except OSError:
        row["problem"] = GONE
        return row
    except UnicodeDecodeError:
        row["problem"] = NOT_TEXT
        return row
    parsed, document = parse_json(row["text"]) if path.suffix == ".json" else (False, None)
    if parsed:
        row.update(format="json", document=document, text=None)
    return row


def cannot_list(problem: OSError) -> None:
    """A folder that cannot be listed stops the walk: its files are not "none"."""
    raise problem


def files_under(base: Path) -> list[Path]:
    """The files under feedback/ in name order, up to MAX_SCAN. No link is followed, and the notes' own folder is not one of them."""
    found: list[Path] = []
    for here, folders, files in os.walk(str(base), followlinks=False, onerror=cannot_list):
        folders[:] = sorted(name for name in folders if (here, name) != (str(base), NOTES) and not os.path.islink(os.path.join(here, name)))
        found += [Path(here, name) for name in sorted(files) if not os.path.islink(os.path.join(here, name))]
        if len(found) >= MAX_SCAN:
            break
    return found[:MAX_SCAN]


@unreadable_on_disk_error
class FeedbackFiles:
    """The records of what the desk decided and said, and the files kept in feedback/. A record file that cannot be read is
    UnreadableError as a whole."""

    def __init__(self, app: DataApp, notes: NoteFile) -> None:
        self._app = app
        self._notes = notes

    def drafts(self, day: str) -> list[dict[str, Any]]:
        """Every decision on a draft, in the order it was made, each with whether it still covers the draft's text."""
        return draft_rows(self._app.runs, day)

    def explanations(self, day: str) -> list[dict[str, Any]]:
        """Every word on an explanation of the agent, in the order it was said, each with whether it is still the one confirmed."""
        return explanation_rows(self._app.runs, day)

    def holds(self, day: str) -> list[dict[str, Any]]:
        """Every hold or trade decision, in the order it was made."""
        return hold_rows(self._app.runs, day)

    def notes(self, day: str) -> list[dict[str, Any]]:
        """The notes of a day, in the order they were left."""
        return [note_row(record) for record in self._notes.read(day)]

    def digests(self, day: str) -> dict[str, str]:
        """{item id: digest} of the agent's explanations as they are now."""
        return digests_of(self._app.runs / day)

    def folder(self, known: Sequence[str]) -> Folder:
        """The files of feedback/ other than the notes, as one walk finds them (Folder)."""
        base = self._app.root / FEEDBACK
        found = files_under(base) if is_a_folder(base) else []
        kinds = [kind_of(path.relative_to(base).as_posix(), known) for path in found]
        return Folder(files=[facts_row(path, base, known) for path in found[:MAX_FILES]], left_out=max(0, len(found) - MAX_FILES),
                      cases=kinds.count("case"),
                      proposals=[facts_row(path, base, known) for path, kind in zip(found, kinds, strict=True) if kind == "proposal"])

    def file(self, path: object, known: Sequence[str]) -> dict[str, Any]:
        """One file of the listing with its contents: its JSON parsed, or its text. Only a path the listing gave is opened, so a path
        that names anything else is NotThereError. A listed file that cannot be looked at or read is a row with its `problem` said."""
        base = self._app.root / FEEDBACK
        listed = {item.relative_to(base).as_posix(): item for item in (files_under(base)[:MAX_FILES] if is_a_folder(base) else [])}
        if not isinstance(path, str) or path not in listed:
            raise NotThereError("There is no such file in the feedback folder. Open one of the files the list shows.")
        return read_row(listed[path], base, known)
