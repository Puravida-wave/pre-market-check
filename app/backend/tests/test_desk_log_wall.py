"""The desk log's lines about the wall when a page on another site knocks all day: the first refusal of a kind is a line at once, then one
line an hour says how many came since the line before it and names that line by its time, and what was counted and not yet said is written
when the App stops. So a tab left open writes a few kilobytes a day, and no refusal the wall counted is missing from the record.

The day is asked of the desk log itself, its clock in the test's hand; the stop is asked of the App, as its lifespan ends."""
from __future__ import annotations

import re
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from desk_support import client_of, desk_log, refused
from fastapi import FastAPI

from desk.core.context import DeskContext
from desk.sources.desk_log import DeskLog

A_DAY = 24 * 3600
AN_HOUR = 3600
KNOCKS = {"bad_origin": 1, "bad_host": 10}     # a kind of refusal, and the seconds between two of its knocks
A_DAY_OF_LINES = 12 * 1024                     # bytes: a day of both kinds' lines is under this, so the 20 MB log takes years of it
OTHER_SITE = {"Host": "evil.example"}          # a request the wall refuses (bad_host)
COUNTED = re.compile(r"refused (\d+) requests? at the wall")


class Clock:
    """The desk log's clock, in seconds, set by the test."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def the_disk_fails(*_: object) -> None:
    raise OSError(5, "Input/output error")


def of_kind(root: Path, kind: str) -> list[dict[str, Any]]:
    """The wall's lines of one kind of refusal, in order."""
    return [line for line in desk_log(root) if line["source"] == "wall" and f"at the wall ({kind})" in line["text"]]


def count_of(line: dict[str, Any]) -> int:
    found = COUNTED.match(line["text"])
    assert found is not None, line
    return int(found.group(1))


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def log(tmp_path: Path, clock: Clock) -> DeskLog:
    """A desk log under the test's own folder, on the test's clock."""
    return DeskLog(tmp_path / "runs", str, clock=clock)


def test_a_page_that_knocks_all_day_writes_a_line_of_each_kind_at_once_then_one_an_hour_and_loses_no_count(
        tmp_path: Path, log: DeskLog, clock: Clock) -> None:
    for second in range(A_DAY):
        clock.now = float(second)
        for kind, every in KNOCKS.items():
            if second % every == 0:
                log.wall(kind)
    for kind, every in KNOCKS.items():
        lines = of_kind(tmp_path, kind)
        assert len(lines) == A_DAY // AN_HOUR, (kind, len(lines))       # the first at once, then one at the end of every hour
        assert lines[0]["text"] == f"refused 1 request at the wall ({kind})"
        for before, line in pairwise(lines):
            assert line["text"] == f"refused {AN_HOUR // every} requests at the wall ({kind}) since {before['ts']}"
    log.say_what_was_counted()                                          # the App stops: the last hour's count is said too
    for kind, every in KNOCKS.items():
        lines = of_kind(tmp_path, kind)
        assert lines[-1]["text"] == f"refused {AN_HOUR // every - 1} requests at the wall ({kind}) since {lines[-2]['ts']}"
        assert sum(count_of(line) for line in lines) == A_DAY // every, kind
    assert log.size() < A_DAY_OF_LINES, log.size()


def test_the_app_stopping_writes_nothing_when_the_wall_counted_nothing_since_its_last_line(tmp_path: Path, log: DeskLog) -> None:
    log.say_what_was_counted()
    assert not (tmp_path / "runs").exists()
    log.wall("bad_host")
    log.say_what_was_counted()
    assert [line["text"] for line in desk_log(tmp_path)] == ["refused 1 request at the wall (bad_host)"]


def test_the_app_stopping_writes_nothing_past_the_logs_limit(tmp_path: Path, clock: Clock) -> None:
    log = DeskLog(tmp_path / "runs", str, limit_bytes=1, clock=clock)
    log.wall("bad_host")                    # the first line fills the log
    log.wall("bad_host")
    log.say_what_was_counted()
    assert [line["text"] for line in desk_log(tmp_path)] == ["refused 1 request at the wall (bad_host)"]


def test_a_count_the_disk_could_not_take_when_the_app_stopped_is_said_whole_and_since_the_last_line_written(
        tmp_path: Path, log: DeskLog, monkeypatch: pytest.MonkeyPatch) -> None:
    log.wall("bad_host")
    log.wall("bad_host")
    monkeypatch.setattr(log, "write", the_disk_fails)
    log.say_what_was_counted()              # the disk fails: nothing is written, nothing is raised, the count is kept
    monkeypatch.undo()
    log.wall("bad_host")
    log.say_what_was_counted()
    first, *rest = desk_log(tmp_path)
    assert [line["text"] for line in rest] == [f"refused 2 requests at the wall (bad_host) since {first['ts']}"]


def test_what_the_wall_counted_and_did_not_yet_say_is_written_when_the_app_stops(app: FastAPI, context: DeskContext) -> None:
    with client_of(app) as client:
        for _ in range(3):
            refused(client.get("/api/meta", headers=OTHER_SITE), 403, "bad_host")
        assert [line["text"] for line in of_kind(context.root, "bad_host")] == ["refused 1 request at the wall (bad_host)"]
    lines = of_kind(context.root, "bad_host")
    assert [line["text"] for line in lines] == ["refused 1 request at the wall (bad_host)",
                                                f"refused 2 requests at the wall (bad_host) since {lines[0]['ts']}"]
