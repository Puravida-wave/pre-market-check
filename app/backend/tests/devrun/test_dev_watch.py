"""Which files the launcher watches, and what it reports as changed: Python files of the App and of the engine, each change once."""
from __future__ import annotations

import os
from pathlib import Path

from desk_dev.machine import Layout
from desk_dev.watch import Reloader, folders_to_watch


def make(path: Path, text: str = "x = 1\n") -> Path:
    """A file with some text, in a folder that is made when it is not there."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_nothing_is_reported_while_nothing_changes(tmp_path: Path) -> None:
    make(tmp_path / "a.py")
    reloader = Reloader([tmp_path])
    assert reloader.changed() == []
    assert reloader.changed() == []


def test_a_file_that_was_written_is_reported_once(tmp_path: Path) -> None:
    source = make(tmp_path / "a.py")
    reloader = Reloader([tmp_path])
    make(source, "x = 22\n")
    assert reloader.changed() == [source]
    assert reloader.changed() == []


def test_a_file_that_was_written_with_the_same_size_is_reported_by_its_time(tmp_path: Path) -> None:
    source = make(tmp_path / "a.py")
    reloader = Reloader([tmp_path])
    later = source.stat().st_mtime_ns + 5_000_000_000
    os.utime(source, ns=(later, later))
    assert reloader.changed() == [source]


def test_a_new_file_and_a_removed_file_are_reported(tmp_path: Path) -> None:
    gone = make(tmp_path / "old.py")
    reloader = Reloader([tmp_path])
    gone.unlink()
    fresh = make(tmp_path / "deep" / "er" / "new.py")
    assert reloader.changed() == sorted([gone, fresh])


def test_what_is_not_the_code_of_the_server_is_never_reported(tmp_path: Path) -> None:
    make(tmp_path / "a.py")
    reloader = Reloader([tmp_path])
    for name in ("__pycache__/a.py", "node_modules/b.py", "webapp/c.py", ".hidden/d.py", ".e.py", "notes.txt", "page.tsx"):
        make(tmp_path / name)
    assert reloader.changed() == []


def test_a_burst_of_writes_is_reported_together_and_then_not_again(tmp_path: Path) -> None:
    files = [make(tmp_path / f"{name}.py") for name in ("a", "b", "c")]
    reloader = Reloader([tmp_path])
    for source in files:
        make(source, "x = 22\n")
    assert reloader.changed() == sorted(files)
    assert reloader.changed() == []


def test_a_folder_that_is_not_there_has_nothing_to_report(tmp_path: Path) -> None:
    reloader = Reloader([tmp_path / "not-there"])
    assert reloader.changed() == []


def test_a_file_is_named_from_the_repo_when_it_is_in_it(tmp_path: Path) -> None:
    reloader = Reloader([tmp_path], tmp_path)
    assert reloader.shown(tmp_path / "premarket" / "a.py") == str(Path("premarket") / "a.py")
    assert reloader.shown(Path("/elsewhere/a.py")) == "/elsewhere/a.py"


def test_the_servers_code_and_the_engine_are_what_is_watched(tmp_path: Path) -> None:
    layout = Layout(tmp_path)
    assert folders_to_watch(layout) == (tmp_path / "app" / "backend" / "desk", tmp_path / "premarket")
