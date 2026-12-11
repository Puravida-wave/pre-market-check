"""The files of a day under inputs/: which ones a person may open, and one of them read as a table with line numbers or as lines of text.
File paths never come from free text: a path is accepted only when it is in the listing of the day's own files. Both apps use this; each
turns a DayFileRefused into its own kind of answer.

What is shown is what a person can read: a file may be as big as MAX_FILE_BYTES, but its answer never is. A table has at most MAX_ROWS
rows, MAX_COLUMNS columns and MAX_CELLS cells, a text at most MAX_ROWS lines, and an answer that is less than the file says so (`truncated`)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple

from premarket.core import csvedit

FILE_KINDS = {".csv": "csv", ".md": "text", ".txt": "text", ".json": "text"}
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_FILES = 200
# What one answer holds, from what a person reads: a page shows a table about 15 columns wide and 30 rows deep at a time, and the widest
# file the workshop ships has 18 columns. MAX_ROWS is how far down a person scrolls: 5,000 rows. MAX_COLUMNS is how far across: 100 columns,
# six screens of them. MAX_CELLS is how much of both at once: 200,000 cells, which is 5,000 rows of 40 columns, so a wider table shows fewer
# rows and never more cells. A row is padded only to the columns shown, never to the header's width, so a few KB of file are never millions
# of cells in the answer.
MAX_ROWS = 5000
MAX_COLUMNS = 100
MAX_CELLS = 200_000
LINE_CHUNK = 1 << 20     # the characters of a text split into lines at a time, when its lines are counted


class DayFileRefused(ValueError):
    """A file of a day cannot be shown. `code` is the word for why (`bad_path`, `file_not_found`, `file_too_big`, `not_text`) and the
    message is the sentence a person reads."""

    def __init__(self, code: str, sentence: str) -> None:
        super().__init__(sentence)
        self.code = code


def listing(folder: Path) -> Dict[str, Tuple[str, Path]]:
    """{path as shown: (kind, full path)} for the files of a day. No dot files, no links, no deep folders."""
    found: Dict[str, Tuple[str, Path]] = {}
    base = str(folder)
    for here, subfolders, files in os.walk(base, followlinks=False):
        depth = os.path.relpath(here, base).count(os.sep) + 1 if here != base else 0
        subfolders[:] = [name for name in sorted(subfolders)
                         if not name.startswith(".") and not os.path.islink(os.path.join(here, name)) and depth < 3]
        for filename in sorted(files):
            full = os.path.join(here, filename)
            kind = FILE_KINDS.get(os.path.splitext(filename)[1].lower())
            if filename.startswith(".") or kind is None or os.path.islink(full) or not os.path.isfile(full):
                continue
            found[os.path.relpath(full, base).replace(os.sep, "/")] = (kind, Path(full))
            if len(found) >= MAX_FILES:
                return found
    return found


def need_listed(folder: Path, path: Any) -> Tuple[str, Path]:
    """(kind, full path) of a file the day really has. The path must be in the day's own listing, word for word."""
    if not isinstance(path, str) or not path:
        raise DayFileRefused("bad_path", "Say which file to open.")
    entry = listing(folder).get(path)
    if entry is None:
        raise DayFileRefused("file_not_found", "This day has no file with that name.")
    return entry


def said_cut(answer: Dict[str, Any], cut: bool) -> Dict[str, Any]:
    """The answer, with `truncated`, true, when `cut`: the file has more rows or lines, or more columns, than the answer shows. A file is
    never cut silently. A file that is shown whole has no `truncated`."""
    if cut:
        answer["truncated"] = True
    return answer


def shown_table(header: List[str], rows: Iterator[Any]) -> Tuple[List[str], List[Dict[str, Any]], bool]:
    """(the header, the rows with their lines, whether that is less than the file has) for a table, within MAX_ROWS, MAX_COLUMNS and MAX_CELLS.
    A row is padded to the columns shown, with empty cells, and to no more: its own extra cells stay, up to MAX_COLUMNS. `rows` is an
    iterator and is read to its end, so that a file the csv reader cannot read is refused wherever it fails, but a row that is not shown is
    let go as soon as it is read: no table is held whole."""
    columns = min(len(header), MAX_COLUMNS)
    shown: List[Dict[str, Any]] = []
    cells, cut, rows_cut = 0, len(header) > columns, False
    for row in rows:
        if rows_cut:
            continue
        kept = list(row.cells[:MAX_COLUMNS])
        kept += [""] * (columns - len(kept))
        if len(shown) == MAX_ROWS or cells + len(kept) > MAX_CELLS:
            rows_cut = True
            continue
        cells += len(kept)
        cut = cut or len(row.cells) > MAX_COLUMNS
        shown.append({"line": row.start, "cells": kept})
    return header[:columns], shown, cut or rows_cut


def first_lines(text: str, limit: int) -> Tuple[List[str], bool]:
    """(the first `limit` lines of `text`, as str.splitlines gives them, whether the text has more). Only as much of the text as holds them is
    split, so a text of millions of short lines is never a list of millions of lines. A line cut by where the text is cut is never one of the
    `limit`: it is there only as the one more."""
    size = limit * 32
    while True:
        lines = text[:size].splitlines()
        if len(lines) > limit or size >= len(text):
            return lines[:limit], len(lines) > limit
        size *= 4


def count_lines(text: str, chunk: int = LINE_CHUNK) -> int:
    """How many lines `text` has, as str.splitlines counts them, split `chunk` characters at a time: a text of millions of short lines is
    never a list of them. A piece ends just after a newline, which ends a line whatever else ends lines, so no line is counted twice or
    cut in two."""
    counted, start = 0, 0
    while start < len(text):
        end = text.rfind("\n", start, start + chunk) + 1
        if end <= start:
            after = text.find("\n", start + chunk)
            end = len(text) if after < 0 else after + 1
        counted += len(text[start:end].splitlines())
        start = end
    return counted


def read_day_file(folder: Path, path: Any) -> Dict[str, Any]:
    """One file of the day as a table with line numbers, or as lines of text: at most its first MAX_ROWS rows or lines, and a table at most
    MAX_COLUMNS columns and MAX_CELLS cells (shown_table), with `truncated` when the file has more. Raises DayFileRefused."""
    kind, full = need_listed(folder, path)
    try:
        if full.stat().st_size > MAX_FILE_BYTES:
            raise DayFileRefused("file_too_big", "This file is too big to show here.")
        data = full.read_bytes()
    except OSError:
        raise DayFileRefused("file_not_found", "This file could not be read.")
    try:
        if kind == "csv":
            text, _ = csvedit.decode(data)
            header, rows = csvedit.open_table(text)
            if header is None:
                return {"path": path, "kind": "csv", "header": [], "rows": []}
            shown_header, shown, cut = shown_table(header, rows)
            return said_cut({"path": path, "kind": "csv", "header": shown_header, "rows": shown}, cut)
        lines, more = first_lines(data.decode("utf-8-sig"), MAX_ROWS)
        return said_cut({"path": path, "kind": "text", "lines": lines}, more)
    except (UnicodeDecodeError, csvedit.Unsafe):
        raise DayFileRefused("not_text", "This file is not text, so it cannot be shown here.")
