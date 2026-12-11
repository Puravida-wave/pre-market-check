"""Read the scenario CSVs.

Rules that matter for a trading desk:
  * every cell stays a string until a check asks for a number (ids like
    "00012345" or "0071" keep their leading zeros);
  * an empty cell is missing (None), never zero;
  * every row remembers its line number as a text editor shows it
    (the header is line 1, the first data row is line 2).
"""
from __future__ import annotations

import csv
import io
import math
from pathlib import Path


class MissingInput(Exception):
    """An input file the check needs is not there."""

    def __init__(self, files):
        self.files = list(files)
        super().__init__("input file not found: " + ", ".join(self.files))


class BadCell(ValueError):
    """A cell is not what the check expects. The message says which one."""


class Record:
    """One record of a CSV: the lines of the file it covers, and what is on them."""

    def __init__(self, start, end, cells, raw):
        self.start = start      # the line a text editor shows the record starting on (the first line is 1)
        self.end = end          # the last line it uses (a quoted cell may carry a record over several lines)
        self.cells = cells      # what csv.reader gives: [] for a blank line
        self.raw = raw          # the record's lines exactly as the file has them, line endings included


class Row:
    def __init__(self, table, line, raw):
        self.table = table
        self.line = line
        self.raw = raw  # column name -> cell exactly as in the file

    def where(self, column=None):
        text = "%s line %d" % (self.table.filename, self.line)
        if column:
            text += ", column %s" % column
        return text

    def get(self, column):
        """The cell as text, or None when it is empty."""
        if column not in self.raw:
            raise BadCell("%s has no column %r" % (self.table.filename, column))
        text = self.raw[column].strip()
        return text if text else None

    def number(self, column):
        """The cell as a float, or None when it is empty."""
        text = self.get(column)
        if text is None:
            return None
        try:
            value = float(text)
        except ValueError:
            raise BadCell("%s: %r is not a number" % (self.where(column), text))
        if not math.isfinite(value):
            raise BadCell("%s: %r is not a number" % (self.where(column), text))
        return value

    def integer(self, column):
        """The cell as an int (for .NET ticks), or None when it is empty."""
        text = self.get(column)
        if text is None:
            return None
        try:
            return int(text)
        except ValueError:
            raise BadCell("%s: %r is not a whole number" % (self.where(column), text))

    def flag(self, column):
        """The strings True / False as a bool, or None when the cell is empty."""
        text = self.get(column)
        if text is None:
            return None
        if text.lower() == "true":
            return True
        if text.lower() == "false":
            return False
        raise BadCell("%s: %r is not True or False" % (self.where(column), text))

    def evidence(self, *columns):
        """An evidence reference: file, line and the raw cells that matter."""
        names = columns or tuple(self.table.header)
        return {
            "file": self.table.filename,
            "line": self.line,
            "fields": {name: self.raw[name] for name in names if name in self.raw},
        }


class Table:
    def __init__(self, filename, header, rows):
        self.filename = filename
        self.header = header
        self.rows = rows

    def __iter__(self):
        return iter(self.rows)

    def __len__(self):
        return len(self.rows)

    def find(self, column, value):
        """First row whose cell equals value (exact text compare), or None.

        An empty value (None) never matches: two empty cells are not the same key."""
        if value is None:
            return None
        for row in self.rows:
            if row.get(column) == value:
                return row
        return None

    def find_all(self, column, value):
        if value is None:
            return []
        return [row for row in self.rows if row.get(column) == value]


def _lines_taken(lines, taken):
    """The lines as they come, each also put in `taken`: what the csv reader has read of the record it is on, which is that record's text."""
    for line in lines:
        taken.append(line)
        yield line


def records_of(lines):
    """Every record of the CSV `lines` (text lines with their line endings, as io.StringIO(text, newline="") gives them), in order and
    read only as far as the caller goes. This is the one place that says where a record starts: a blank line is a record with no cells.
    Raises BadCell, in words, for text that is not UTF-8 and for a cell too long for the csv reader: nothing is guessed."""
    taken = []
    reader = csv.reader(_lines_taken(lines, taken))
    previous_end = 0
    try:
        for cells in reader:
            start = previous_end + 1  # a quoted cell may span lines
            previous_end = reader.line_num
            raw, taken[:] = "".join(taken), []
            yield Record(start, previous_end, cells, raw)
    except UnicodeDecodeError as problem:
        raise BadCell("the text is not UTF-8") from problem
    except csv.Error as problem:
        raise BadCell("the CSV reader says: %s" % problem) from problem


def records(data):
    """The records of the CSV `data` (bytes) that are not blank lines. A byte order mark at the start of the file is not part of line 1."""
    handle = io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig", newline="")
    return (record for record in records_of(handle) if record.cells)


def column_names(cells):
    """The names of the columns: the cells of the header record, trimmed."""
    return [cell.strip() for cell in cells]


def read_table(path):
    """Read one CSV into a Table. Raises MissingInput if the file is absent and BadCell if it cannot be read or is empty."""
    path = Path(path)
    if not path.is_file():
        raise MissingInput([path.name])
    try:
        found = list(records(path.read_bytes()))
    except BadCell as problem:
        raise BadCell("%s could not be read: %s" % (path.name, problem)) from problem
    if not found:
        raise BadCell("%s is empty (no header line)" % path.name)
    header = column_names(found[0].cells)
    rows = []
    for record in found[1:]:
        padded = (record.cells + [""] * len(header))[: len(header)]
        rows.append(Row(None, record.start, dict(zip(header, padded))))
    table = Table(path.name, header, rows)
    for row in rows:
        row.table = table
    return table
