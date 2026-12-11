"""How the launcher ends: when it is asked to, when a server ends on its own, when a server cannot start, when its parent is gone. Each time
both servers end, and so does everything they started."""
from __future__ import annotations

from pathlib import Path

from dev_support import EXITS, KILLS_ITSELF, SAYS, STUBBORN, WITH_GRANDCHILD, Sessions, all_gone, new_marker, present, script, stand_in

from desk_dev.services import Service


def test_a_stop_ends_both_servers_and_what_each_started(sessions: Sessions, tmp_path: Path) -> None:
    marker = new_marker()
    api = stand_in("api", "the backend", script(WITH_GRANDCHILD, marker), tmp_path)
    web = stand_in("web", "the page server", script(WITH_GRANDCHILD, marker), tmp_path)
    session = sessions.start([api, web])
    assert session.said("[api] up")
    assert session.said("[web] up")
    assert present(marker, 4)          # two servers, and the grandchild of each: npm starts vite
    result = session.stop()
    assert (result.code, result.reason) == (0, None)
    assert all_gone(marker)


def test_a_server_that_ignores_the_stop_is_killed_after_the_grace(sessions: Sessions, tmp_path: Path) -> None:
    marker = new_marker()
    api = stand_in("api", "the backend", script(STUBBORN, marker), tmp_path)
    web = stand_in("web", "the page server", script(SAYS, marker, line="fine", err="fine"), tmp_path)
    session = sessions.start([api, web])
    assert session.said("[api] ready")
    assert session.said("[web] fine")
    assert session.stop().code == 0
    assert all_gone(marker)


def test_a_server_that_ends_on_its_own_stops_the_other_and_the_reason_is_one_line(sessions: Sessions, tmp_path: Path) -> None:
    marker, go = new_marker(), tmp_path / "go"
    api = stand_in("api", "the backend", script(WITH_GRANDCHILD, marker), tmp_path)
    web = stand_in("web", "the page server", script(EXITS, marker, after=str(go), code=3), tmp_path)
    session = sessions.start([api, web])
    assert session.said("[api] up")
    go.write_text("now", encoding="utf-8")
    result = session.result()
    assert result.code == 1
    assert result.reason == "The page server stopped on its own (exit code 3), so the backend was stopped too."
    assert all_gone(marker)


def test_the_backend_ending_stops_the_page_server_too(sessions: Sessions, tmp_path: Path) -> None:
    marker, go = new_marker(), tmp_path / "go"
    api = stand_in("api", "the backend", script(EXITS, marker, after=str(go), code=1), tmp_path)
    web = stand_in("web", "the page server", script(WITH_GRANDCHILD, marker), tmp_path)
    session = sessions.start([api, web])
    assert session.said("[web] up")
    go.write_text("now", encoding="utf-8")
    result = session.result()
    assert result.code == 1
    assert result.reason == "The backend stopped on its own (exit code 1), so the page server was stopped too."
    assert all_gone(marker)


def test_a_server_that_a_signal_ended_says_which(sessions: Sessions, tmp_path: Path) -> None:
    marker, go = new_marker(), tmp_path / "go"
    api = stand_in("api", "the backend", script(SAYS, marker, line="fine", err="fine"), tmp_path)
    web = stand_in("web", "the page server", script(KILLS_ITSELF, marker, after=str(go)), tmp_path)
    session = sessions.start([api, web])
    assert session.said("[api] fine")
    go.write_text("now", encoding="utf-8")
    result = session.result()
    assert result.code == 1
    assert result.reason == "The page server stopped on its own (signal 9 (SIGKILL)), so the backend was stopped too."
    assert all_gone(marker)


def test_a_server_that_cannot_start_stops_the_one_that_did(sessions: Sessions, tmp_path: Path) -> None:
    marker = new_marker()
    api = stand_in("api", "the backend", script(WITH_GRANDCHILD, marker), tmp_path)
    web = Service("web", "the page server", ("/no/such/program",), tmp_path, {})
    session = sessions.start([api, web])
    result = session.result()
    assert result.code == 1
    assert result.reason == "The page server could not be started (No such file or directory), so nothing is left running."
    assert all_gone(marker)


def test_the_launcher_ends_both_servers_when_the_program_that_started_it_is_gone(sessions: Sessions, tmp_path: Path) -> None:
    marker, parent = new_marker(), {"alive": True}
    api = stand_in("api", "the backend", script(WITH_GRANDCHILD, marker), tmp_path)
    web = stand_in("web", "the page server", script(WITH_GRANDCHILD, marker), tmp_path)
    session = sessions.start([api, web], parent_alive=lambda: parent["alive"])
    assert session.said("[api] up")
    assert session.said("[web] up")
    parent["alive"] = False
    result = session.result()
    assert result.code == 0
    assert result.reason == "The program that started this one is gone, so both servers were stopped."
    assert all_gone(marker)
