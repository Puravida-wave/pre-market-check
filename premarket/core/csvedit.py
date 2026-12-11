"""Change one cell, or one column, of a CSV file and leave every other byte of the file as it was.

The engine reads the files with Python's csv module, and a row is named by the line an editor shows (the header is
line 1). So an edit must keep line endings, quoting, a byte order mark and the rows that are not touched exactly as
they are. Every edit is read back with the csv module before it is accepted: if the file would no longer read as
the same table apart from the change, nothing is written."""
from __future__ import annotations

import io

from premarket.core import csvio

BOM = "\ufeff"


class Unsafe(Exception):
    """The file cannot be changed safely. The message is a plain sentence."""


class NotFound(Unsafe):
    """The column or the row asked for is not in the file."""


def decode(data):
    """(text, has byte order mark). Raises Unsafe when the bytes are not UTF-8."""
    has_bom = data.startswith(BOM.encode("utf-8"))
    try:
        return data[3:].decode("utf-8") if has_bom else data.decode("utf-8"), has_bom
    except UnicodeDecodeError:
        raise Unsafe("This file is not plain UTF-8 text, so the app will not change it.")


def encode(text, has_bom):
    return (BOM + text if has_bom else text).encode("utf-8")


def records_of(text):
    """Every row of the file as the engine reads it (csvio.records_of), blank lines included (their cells are an empty list), one at a time
    and read only as far as the caller goes. Raises Unsafe, when the row is reached, if the csv reader cannot read the text."""
    try:
        yield from csvio.records_of(io.StringIO(text, newline=""))
    except csvio.BadCell:
        raise Unsafe("This file cannot be read as a CSV, so the app will not change it.")


def parse(text):
    """Every row of the file, as records_of gives them, all at once. Raises Unsafe when the csv reader cannot read the text."""
    return list(records_of(text))


def split_header(records):
    """(header names, the data rows as an iterator) of `records`, a list or an iterator, the way csvio.read_table sees them: the first row
    with cells is the header, and a row with no cells is no row. Nothing is read past the header until the rows are taken one by one."""
    taken = iter(records)
    for record in taken:
        if record.cells:
            return [cell.strip().lstrip(BOM) for cell in record.cells], (row for row in taken if row.cells)
    return None, iter(())


def table(records):
    """(header names, data rows as a list) of `records`, as split_header gives them."""
    header, rows = split_header(records)
    return header, list(rows)


def open_table(text):
    """(header names, the data rows as an iterator) of a CSV text, read one row at a time: a table is never held whole to be counted, found
    in or cut. The header is None, and there are no rows, when no row has cells. Raises Unsafe, here or when the row is reached, if the csv
    reader cannot read the text."""
    return split_header(records_of(text))


def split_ending(raw):
    """(row text without its line ending, the line ending)"""
    for ending in ("\r\n", "\n", "\r"):
        if raw.endswith(ending):
            return raw[:-len(ending)], ending
    return raw, ""


def split_raw(text):
    """The fields of one row as written in the file, quotes and all, so untouched cells keep their exact text."""
    fields, current, state = [], [], "start"
    for char in text:
        if state == "start":
            if char == ",":
                fields.append("".join(current))
                current = []
            else:
                current.append(char)
                state = "quoted" if char == '"' else "plain"
        elif state == "plain":
            if char == ",":
                fields.append("".join(current))
                current, state = [], "start"
            else:
                current.append(char)
        elif state == "quoted":
            current.append(char)
            if char == '"':
                state = "closing"
        else:  # a quote inside a quoted cell: a second quote is a literal quote, a comma ends the cell
            if char == '"':
                current.append(char)
                state = "quoted"
            elif char == ",":
                fields.append("".join(current))
                current, state = [], "start"
            else:
                current.append(char)
                state = "plain"
    fields.append("".join(current))
    return fields


def quote(value, only_column=False):
    """A cell as it is written in a file."""
    if value == "" and only_column:
        return '""'   # a row with one empty cell would read as a blank line
    if any(char in value for char in ',"\r\n'):
        return '"' + value.replace('"', '""') + '"'
    return value


def row_fields(record):
    """(raw fields, line ending) of a row, and a promise that they match what csv.reader read."""
    body, ending = split_ending(record.raw)
    fields = split_raw(body)
    if len(fields) != len(record.cells):
        raise Unsafe("This row is written in a way the app cannot change safely.")
    return fields, ending


def find_row(records, line):
    """The data row that starts on this line, or None."""
    header, rows = table(records)
    for record in rows:
        if record.start == line:
            return record
    return None


def set_cell(data, line, column, value):
    """The new bytes of the file with one cell changed, and the cell as it was. Raises Unsafe if it cannot be done."""
    text, has_bom = decode(data)
    records = parse(text)
    header, rows = table(records)
    if header is None:
        raise Unsafe("This file has no header line.")
    if column not in header:
        raise NotFound("There is no column called %s in this file." % column)
    target = find_row(records, line)
    if target is None:
        raise NotFound("There is no data row at line %d." % line)
    index = header.index(column)
    fields, ending = row_fields(target)
    before = target.cells[index] if index < len(target.cells) else ""
    wanted = list(target.cells) + [""] * (index + 1 - len(target.cells))
    wanted[index] = value
    fields += [""] * (index + 1 - len(fields))
    fields[index] = quote(value, only_column=len(header) == 1)
    new_row = ",".join(fields) + ending
    physical = list(io.StringIO(text, newline=""))
    new_text = "".join(physical[:target.start - 1]) + new_row + "".join(physical[target.end:])
    # Read it back. Every other row must be what it was, and this row must hold the new value.
    again = parse(new_text)
    if len(again) != len(records):
        raise Unsafe("The change would move the rows of this file, so nothing was written.")
    for old, new in zip(records, again):
        expected = wanted if old is target else old.cells
        if new.cells != expected:
            raise Unsafe("The change would alter more than one cell, so nothing was written.")
    return encode(new_text, has_bom), before
