"""The restart of the backend when a Python file is written: what a restart replaces, what it leaves alone, and what a mistake in the file
just written does."""
from __future__ import annotations

from pathlib import Path

from dev_support import GENERATIONS, Sessions, all_gone, carrying, new_marker, script, stand_in
from server_support import wait_for

from desk_dev.services import Service
from desk_dev.watch import Reloader


def servers(tmp_path: Path, marker: str, api_dies: tuple[int, ...] = ()) -> tuple[Service, Service, Path]:
    """The backend (restarted when a file is written) and the page server, and a folder with one Python file. Each counts its starts."""
    watched = tmp_path / "watched"
    watched.mkdir()
    (watched / "app.py").write_text("x = 1\n", encoding="utf-8")
    api = stand_in("api", "the backend", script(GENERATIONS, marker, counter=str(tmp_path / "api"), dies=api_dies), tmp_path, True)
    web = stand_in("web", "the page server", script(GENERATIONS, marker, counter=str(tmp_path / "web"), dies=()), tmp_path)
    return api, web, watched


def rewrite(watched: Path, number: int) -> None:
    """Write the watched file again, with a text of another size."""
    (watched / "app.py").write_text("x = 1\n" * number, encoding="utf-8")


def test_a_written_file_restarts_the_backend_and_leaves_the_page_server_alone(sessions: Sessions, tmp_path: Path) -> None:
    marker = new_marker()
    api, web, watched = servers(tmp_path, marker)
    session = sessions.start([api, web], reloader=Reloader([watched], tmp_path))
    assert session.said("[api] generation 1")
    assert session.said("[web] generation 1")
    rewrite(watched, 2)
    assert session.said("[api] generation 2")
    assert wait_for(lambda: len(carrying(marker)) == 2, 20.0)      # the backend that ran is gone: the new one and the page server are there
    lines = session.out.lines()
    assert "Restarting the backend: watched/app.py changed." in lines
    assert not any("[web] generation 2" in line for line in lines)


def test_a_burst_of_writes_is_one_restart(sessions: Sessions, tmp_path: Path) -> None:
    marker = new_marker()
    api, web, watched = servers(tmp_path, marker)
    session = sessions.start([api, web], reloader=Reloader([watched], tmp_path))
    assert session.said("[api] generation 1")
    for number in (2, 3, 4):
        rewrite(watched, number)
    assert session.said("[api] generation 2")
    assert wait_for(lambda: any("generation 3" in line for line in session.out.lines()), 1.0) is None


def test_a_restart_that_ends_does_not_end_the_launcher_and_the_next_write_starts_the_backend_again(sessions: Sessions,
                                                                                                tmp_path: Path) -> None:
    marker = new_marker()
    api, web, watched = servers(tmp_path, marker, api_dies=(2,))
    session = sessions.start([api, web], reloader=Reloader([watched], tmp_path))
    assert session.said("[api] generation 1")
    rewrite(watched, 2)
    assert session.said("The backend stopped (exit code 1) after a restart. It starts again when a Python file is written.")
    assert session.running()
    rewrite(watched, 3)
    assert session.said("[api] generation 3")
    assert session.stop().code == 0
    assert all_gone(marker)


def test_a_backend_that_ends_the_first_time_it_starts_ends_the_launcher(sessions: Sessions, tmp_path: Path) -> None:
    marker = new_marker()
    api, web, watched = servers(tmp_path, marker, api_dies=(1,))
    session = sessions.start([api, web], reloader=Reloader([watched], tmp_path))
    result = session.result()
    assert result.code == 1
    assert result.reason == "The backend stopped on its own (exit code 1), so the page server was stopped too."
    assert all_gone(marker)
