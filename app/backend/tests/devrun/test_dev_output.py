"""What the launcher prints of its two servers: every line of each one, whole, behind its own name."""
from __future__ import annotations

from pathlib import Path

from dev_support import BUSY, PARTIAL, SAYS, Sessions, new_marker, script, stand_in


def test_every_line_of_each_server_is_printed_behind_its_name(sessions: Sessions, tmp_path: Path) -> None:
    marker = new_marker()
    api = stand_in("api", "the backend", script(SAYS, marker, line="listening here", err="a warning"), tmp_path)
    web = stand_in("web", "the page server", script(SAYS, marker, line="ready in 80 ms", err="a vite warning"), tmp_path)
    session = sessions.start([api, web])
    assert session.said("[api] a warning")
    assert session.said("[web] a vite warning")
    lines = session.out.lines()
    assert "[api] listening here" in lines
    assert "[web] ready in 80 ms" in lines
    assert all(line.startswith(("[api] ", "[web] ")) for line in lines)


def test_a_last_line_with_no_end_is_still_printed(sessions: Sessions, tmp_path: Path) -> None:
    marker = new_marker()
    web = stand_in("web", "the page server", script(PARTIAL, marker), tmp_path)
    session = sessions.start([web])
    result = session.result()
    assert result.code == 1
    assert "[web] a last line with no end" in session.out.lines()


def test_the_lines_of_two_servers_that_talk_at_once_are_never_cut_into_each_other(sessions: Sessions, tmp_path: Path) -> None:
    marker = new_marker()
    api = stand_in("api", "the backend", script(BUSY, marker, name="api"), tmp_path)
    web = stand_in("web", "the page server", script(BUSY, marker, name="web"), tmp_path)
    session = sessions.start([api, web])
    assert session.said("[api] api done")
    assert session.said("[web] web done")
    lines = session.out.lines()
    for name in ("api", "web"):
        mine = [line for line in lines if line.startswith(f"[{name}] ")]
        assert mine == [f"[{name}] {name} line {number} " + "x" * 80 for number in range(300)] + [f"[{name}] {name} done"]
