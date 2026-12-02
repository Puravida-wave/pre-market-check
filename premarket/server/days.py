"""The days: the mocked data a person looks at, changes and runs.

A day is a folder under inputs/. The days are read-only, with one exception: on the practice morning (practice) a person may
change the borrow data, because the workshop asks them to, and put it back with a reset. File paths never come from free
text: a path is accepted only when it is in the listing of the day's own files."""
from __future__ import annotations

import os
from pathlib import Path

from premarket import atomic
from premarket.lab import PRACTICE, PRACTICE_DATA, restore_practice
from premarket.reading import pinned_clock, read_json
from premarket.server import csvedit
from premarket.server.common import ApiError, NAME, need_name, need_object, need_person

ABOUT = {
    "practice": "The practice morning: the 22 sample files as they arrived, every market judged at one time",
    "sample_day": "The 22 sample files exactly as received",
    "best_case": "A clean morning. The agent has almost nothing to do",
    "worst_case": "The same morning gone wrong: every check has something",
    "worst_case_t2": "The worst case one capture later, for the recheck",
    "held_out": "A day nobody has tuned against, for scoring",
}
FILE_KINDS = {".csv": "csv", ".md": "text", ".txt": "text", ".json": "text"}
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_FILES = 200
MAX_ROWS = 5000
READ_ONLY = "This day is read-only."
PRACTICE_ONLY = "On the practice morning only the borrow data can be changed. Every other file stays as it arrived."


# ---- finding days ------------------------------------------------------------------------------------------
def day_names(app):
    """The days on disk, sorted."""
    try:
        names = [entry.name for entry in os.scandir(str(app.inputs))
                 if entry.is_dir(follow_symlinks=False) and NAME.fullmatch(entry.name)]
    except OSError:
        return []
    return sorted(names)


def need_day(app, name):
    """The folder of a day that exists. The name is checked first, then looked up in the listing."""
    need_name(name)
    if name not in day_names(app):
        raise ApiError(404, "day_not_found", "There is no day called %s." % name)
    return app.inputs / name


def need_editable(app, name, path):
    """The folder of a day whose file `path` a person may change: the practice borrow data, and nothing else."""
    folder = need_day(app, name)
    if name != PRACTICE:
        raise ApiError(403, "read_only", READ_ONLY)
    if path not in PRACTICE_DATA:
        raise ApiError(403, "read_only", PRACTICE_ONLY)
    return folder


def reset_practice(app, name, body):
    """Put the practice morning's borrow data back as it came, from the sample day. Runs and decisions stay.
    A person does it, under their own name: body["by"]."""
    need_day(app, name)
    if name != PRACTICE:
        raise ApiError(403, "read_only", "Only the practice morning can be reset here.")
    by = need_person(body)
    refuse_while_agent_works(app, name)
    with app.day_lock(name):
        try:
            restored = restore_practice(app.root)
        except FileNotFoundError:
            raise ApiError(409, "no_original", "The original borrow data is missing, so it cannot be put back. "
                                               "Tell whoever runs the session.")
    app.store.add("person", by, "command", "put the practice morning's borrow data back as it came", scenario=name,
                  detail="Put back: %s." % ", ".join(restored) if restored else "Nothing to put back.")
    return {"ok": True, "restored": restored}


def refuse_while_agent_works(app, name):
    if app.agent.busy_with(name):
        raise ApiError(409, "agent_busy", "The agent is working on this day. Wait for it to finish.")


def clock_of(app, name):
    """The time of day (HH:MM, UTC) every market of a day is judged at, from its run context. None when it has none."""
    return pinned_clock(app.inputs / name)


def trading_date(folder):
    context = read_json(folder / "context" / "run_context.json")
    if isinstance(context, dict) and isinstance(context.get("trading_date"), str) and context["trading_date"]:
        return context["trading_date"]
    try:
        text, _ = csvedit.decode((folder / "trading_hours.csv").read_bytes())
        header, rows = csvedit.table(csvedit.parse(text))
        if header and "TradingDate" in header:
            index = header.index("TradingDate")
            dates = [row.cells[index] for row in rows if len(row.cells) > index and row.cells[index].strip()]
            return max(dates).strip() if dates else None
    except (OSError, csvedit.Unsafe):
        pass
    return None


def day_info(app, name):
    folder = app.inputs / name
    return {"name": name, "csv_files": sum(1 for path in folder.glob("*.csv") if path.is_file()),
            "trading_date": trading_date(folder), "about": ABOUT.get(name, "A day of mocked data.")}


def list_days(app):
    return [day_info(app, name) for name in day_names(app)]


# ---- the files of a day --------------------------------------------------------------------------------------
def listing(folder):
    """{path as shown: (kind, full path)} for the files of a day. No dot files, no links, no deep folders."""
    found = {}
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


def files_of(app, name):
    folder = need_day(app, name)
    shown = []
    for path, (kind, full) in sorted(listing(folder).items(), key=lambda item: (item[1][0] != "csv", item[0])):
        entry = {"path": path, "kind": kind}
        try:
            size = full.stat().st_size
            if size > MAX_FILE_BYTES:
                raise csvedit.Unsafe("too big")
            data = full.read_bytes()
            if kind == "csv":
                text, _ = csvedit.decode(data)
                header, rows = csvedit.table(csvedit.parse(text))
                entry.update(rows=len(rows), columns=len(header or []))
            else:
                entry["lines"] = len(data.decode("utf-8-sig").splitlines())
        except (OSError, UnicodeDecodeError, csvedit.Unsafe):
            entry.update({"rows": None, "columns": None} if kind == "csv" else {"lines": None})
        shown.append(entry)
    return {"files": shown}


def need_file(app, name, path):
    """(kind, full path) of a file the day really has. The path must be in the day's own listing, word for word."""
    folder = need_day(app, name)
    if not isinstance(path, str) or not path:
        raise ApiError(400, "bad_path", "Say which file to open.")
    entry = listing(folder).get(path)
    if entry is None:
        raise ApiError(404, "file_not_found", "This day has no file with that name.")
    return entry


def read_file(app, name, path):
    kind, full = need_file(app, name, path)
    try:
        if full.stat().st_size > MAX_FILE_BYTES:
            raise ApiError(409, "file_too_big", "This file is too big to show here.")
        data = full.read_bytes()
    except OSError:
        raise ApiError(404, "file_not_found", "This file could not be read.")
    try:
        if kind == "csv":
            text, _ = csvedit.decode(data)
            header, rows = csvedit.table(csvedit.parse(text))
            if header is None:
                return {"path": path, "kind": "csv", "header": [], "rows": []}
            shown = [{"line": row.start, "cells": list(row.cells) + [""] * (len(header) - len(row.cells))}
                     for row in rows[:MAX_ROWS]]
            answer = {"path": path, "kind": "csv", "header": header, "rows": shown}
            if len(rows) > MAX_ROWS:
                answer["truncated"] = True
            return answer
        lines = data.decode("utf-8-sig").splitlines()
        return {"path": path, "kind": "text", "lines": lines[:MAX_ROWS]}
    except (UnicodeDecodeError, csvedit.Unsafe):
        raise ApiError(409, "not_text", "This file is not plain text, so it cannot be shown here.")


# ---- changing a cell -----------------------------------------------------------------------------------------
def write_changed(full, data):
    atomic.write_bytes(full, data)


def put_cell(app, name, body):
    need_editable(app, name, body.get("path") if isinstance(body, dict) else None)
    body = need_object(body)
    by = need_person(body)
    path, line, column, value = body.get("path"), body.get("line"), body.get("column"), body.get("value")
    if not isinstance(line, int) or isinstance(line, bool) or line < 1:
        raise ApiError(400, "bad_line", "The line must be a whole number, with the header as line 1.")
    if line == 1:
        raise ApiError(400, "bad_line", "The header line cannot be changed. Pick a data row.")
    if not isinstance(column, str) or not column:
        raise ApiError(400, "bad_column", "Say which column to change.")
    if not isinstance(value, str):
        raise ApiError(400, "bad_value", "The new value must be text. Use an empty text to empty the cell.")
    if len(value) > 1000 or any(char in value for char in "\r\n\x00"):
        raise ApiError(400, "bad_value", "A cell holds up to 1000 characters on one line.")
    refuse_while_agent_works(app, name)
    with app.day_lock(name):
        kind, full = need_file(app, name, path)
        if kind != "csv":
            raise ApiError(400, "not_csv", "Only the cells of a CSV file can be changed here.")
        if full.stat().st_size > MAX_FILE_BYTES:
            raise ApiError(409, "file_too_big", "This file is too big to change here.")
        try:
            data, before = csvedit.set_cell(full.read_bytes(), line, column, value)
        except csvedit.NotFound as problem:
            raise ApiError(400, "no_such_cell", str(problem))
        except csvedit.Unsafe as problem:
            raise ApiError(409, "cannot_change", str(problem))
        if data != full.read_bytes():
            write_changed(full, data)
    app.store.add("person", by, "command", "changed %s line %d in %s" % (path, line, name), scenario=name,
                  detail="%s was %r and is now %r." % (column, before, value))
    return {"ok": True, "changed": [{"path": path, "line": line, "column": column, "before": before, "after": value}]}
