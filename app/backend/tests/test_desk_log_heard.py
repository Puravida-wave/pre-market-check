"""The desk log keeps where each line the App wrote begins in it, with the moment it wrote it by the monotonic clock the App hears its
processes by (desk/sources/desk_log.py `heard`), so the live log puts the App's own lines among its processes' lines in the order they
happened (tests/test_live.py). A line the App did not write has no moment, and only the newest lines' moments are kept."""
from __future__ import annotations

import itertools
import time
from pathlib import Path

from desk.sources.desk_log import HEARD_KEPT, DeskLog

ANA = "Ana Ruiz"


def begins(path: Path) -> list[int]:
    """Where each line of a log begins in it, in bytes."""
    lines = path.read_bytes().splitlines(keepends=True)
    return list(itertools.accumulate((len(line) for line in lines[:-1]), initial=0))


def test_each_line_the_app_wrote_has_where_it_begins_and_when_and_another_writers_line_has_neither(tmp_path: Path) -> None:
    log = DeskLog(tmp_path, lambda text: text)
    before = time.monotonic_ns()
    log.add("person", ANA, "note", "one")
    with log.path.open("a", encoding="utf-8") as other:
        other.write('{"ts": null, "text": "another writer"}\n')
    log.write([log.line("person", ANA, "note", "two"), log.line("person", ANA, "note", "três: a letter of two bytes")])
    heard, at = log.heard(), begins(log.path)
    assert list(heard) == [at[0], at[2], at[3]]
    assert before <= heard[at[0]] <= heard[at[2]] == heard[at[3]] <= time.monotonic_ns()


def test_only_the_newest_lines_moments_are_kept(tmp_path: Path) -> None:
    log = DeskLog(tmp_path, lambda text: text)
    log.write([log.line("person", ANA, "note", "a line")] * (HEARD_KEPT + 1))
    heard, at = log.heard(), begins(log.path)
    assert sorted(heard) == at[1:]
