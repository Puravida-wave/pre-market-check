"""`python3 -m desk --with-practice`, which `python3 -m premarket start` and `./pm start` start: Practice and the App in one process, each
on its own port with its own token and its own wall, stopped together.

Two kinds of test. The real program is started as a person starts it (a process, on a copy of the repo, port 0, no browser), asked over
HTTP, and ended by Ctrl+C, a plain kill and a closed terminal: afterwards no server answers and no sandbox copy is left. And the command is
called in this process (desk/main.py `serve`), with serving replaced by what a person's Ctrl+C or a failure would do, to prove that
whatever fails, both are stopped. Every App here is on port 0 or a port the system gave the test: never 8765 or 8800, a person's own."""
from __future__ import annotations

import errno
import re
import signal
import socket
import subprocess
import tempfile
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
from desk_support import tree
from launch_support import Programs, answer_of, answers, desk_started, finished, folders_in, line_of, stop
from premarket import practice as practice_server
from premarket.practice import Program

from desk import main
from desk.main import Serving

DESK_LINE = r"^Pre-market desk \((sandbox|real)\): http://127\.0\.0\.1:(\d+) \(press Ctrl\+C to stop\)$"
PRACTICE_LINE = r"^Practice: http://127\.0\.0\.1:(\d+)$"
BUSY = "Port %d is already in use. Close the other program, or pick another port with --port."
WAYS_TO_END = tuple(getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, name))


def together(root: Path, temp: Path, *more: str) -> subprocess.Popen[str]:
    """`python3 -m desk --with-practice` as `python3 -m premarket start` starts it, on port 0 unless the test names one."""
    return desk_started(root, temp, "--with-practice", *more)


def ports_of(process: subprocess.Popen[str]) -> tuple[int, int]:
    """(the App's port, Practice's port), from the two lines the command prints: Practice's first, then the App's."""
    practice, desk = line_of(process), line_of(process)
    found_practice, found_desk = re.match(PRACTICE_LINE, practice), re.match(DESK_LINE, desk)
    assert found_practice, practice
    assert found_desk, desk
    return int(found_desk.group(2)), int(found_practice.group(1))


def nothing_left(ports: Iterable[int], temp: Path) -> None:
    """No server answers on these ports and no sandbox copy is left in the temp folder."""
    assert [port for port in ports if answers(port)] == [], "something still answers"
    assert folders_in(temp) == []


# ---- the two apps, started as a person starts them -------------------------------------------------------------------------------------
def test_it_prints_the_address_of_the_start_page_and_of_practice_and_nothing_else(repo: Path, tmp_path: Path, programs: Programs) -> None:
    process = programs.held(together(repo, tmp_path / "temp"))
    desk, practice = ports_of(process)
    assert desk != practice
    assert stop(process) == ("", "")


def test_both_answer_where_the_places_are_with_the_same_two_places_practice_first(repo: Path, tmp_path: Path, programs: Programs) -> None:
    process = programs.held(together(repo, tmp_path / "temp"))
    desk, practice = ports_of(process)
    mine = answer_of(f"http://127.0.0.1:{desk}/api/start")["places"]
    theirs = answer_of(f"http://127.0.0.1:{practice}/api/start")["places"]
    assert mine == theirs
    assert [place["id"] for place in mine] == ["practice", "app"]
    assert [place["url"] for place in mine] == [f"http://127.0.0.1:{practice}", f"http://127.0.0.1:{desk}"]
    assert [place.get("mode") for place in mine] == [None, "sandbox"]
    stop(process)


def test_each_has_its_own_token_its_own_data_and_its_own_wall(repo: Path, tmp_path: Path, programs: Programs) -> None:
    process = programs.held(together(repo, tmp_path / "temp"))
    desk, practice = ports_of(process)
    tokens = [answer_of(f"http://127.0.0.1:{port}/api/session")["token"] for port in (desk, practice)]
    assert tokens[0] != tokens[1]
    assert answer_of(f"http://127.0.0.1:{desk}/api/meta")["app"] == "desk-dashboard"
    assert "practice_day" in answer_of(f"http://127.0.0.1:{practice}/api/meta")
    request = urllib.request.Request(f"http://127.0.0.1:{practice}/api/desk", data=b"{}", method="PUT",
                                     headers={"Content-Type": "application/json", "X-App-Token": tokens[0]})
    with pytest.raises(urllib.error.HTTPError) as caught:
        urllib.request.urlopen(request, timeout=30)
    assert caught.value.code == 403
    caught.value.close()
    stop(process)


def test_the_app_opens_in_sandbox_mode_on_a_copy_and_practice_on_the_repo(repo: Path, tmp_path: Path, programs: Programs) -> None:
    temp = tmp_path / "temp"
    process = programs.held(together(repo, temp))
    desk, _ = ports_of(process)
    assert len(folders_in(temp)) == 1
    meta = answer_of(f"http://127.0.0.1:{desk}/api/meta")
    assert (meta["mode"], meta["day"]) == ("sandbox", "practice")
    stop(process)


def test_with_real_the_app_opens_on_the_desks_record_and_no_copy_is_made(own_repo: Path, tmp_path: Path, programs: Programs) -> None:
    temp = tmp_path / "temp"
    process = programs.held(together(own_repo, temp, "--real"))
    desk, practice = ports_of(process)
    assert folders_in(temp) == []
    meta = answer_of(f"http://127.0.0.1:{desk}/api/meta")
    assert (meta["mode"], meta["sandbox"]) == ("real", None)
    assert [place.get("mode") for place in answer_of(f"http://127.0.0.1:{practice}/api/start")["places"]] == [None, "real"]
    stop(process)


def test_the_day_asked_for_is_the_day_the_app_opens_on(repo: Path, tmp_path: Path, programs: Programs) -> None:
    process = programs.held(together(repo, tmp_path / "temp", "--day", "sample_day"))
    desk, _ = ports_of(process)
    assert answer_of(f"http://127.0.0.1:{desk}/api/meta")["day"] == "sample_day"
    stop(process)


# ---- stopping both -----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("how", WAYS_TO_END)
def test_ctrl_c_a_plain_kill_and_a_closed_terminal_each_stop_both_and_remove_the_copy(repo: Path, tmp_path: Path, how: int,
                                                                                    programs: Programs) -> None:
    temp = tmp_path / "temp"
    process = programs.held(together(repo, temp))
    ports = ports_of(process)
    assert len(folders_in(temp)) == 1
    stop(process, how)
    nothing_left(ports, temp)


@pytest.mark.parametrize("how", WAYS_TO_END)
def test_on_the_desks_record_each_way_of_stopping_stops_both(own_repo: Path, tmp_path: Path, how: int, programs: Programs) -> None:
    before = tree(own_repo)
    temp = tmp_path / "temp"
    process = programs.held(together(own_repo, temp, "--real"))
    ports = ports_of(process)
    stop(process, how)
    nothing_left(ports, temp)
    assert tree(own_repo) == before


# ---- what it refuses ---------------------------------------------------------------------------------------------------------------------
def test_a_port_that_is_taken_is_said_in_one_sentence_and_nothing_is_left(repo: Path, tmp_path: Path) -> None:
    temp = tmp_path / "temp"
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen(1)
        port = holder.getsockname()[1]
        code, out, err = finished(together(repo, temp, "--port", str(port)))
    assert code != 0
    assert (out, err.strip()) == ("", BUSY % port)
    assert folders_in(temp) == []


@pytest.mark.parametrize(("more", "said"), [(("--day", "nowhere"), "There is no day called nowhere under inputs/"),
                                            (("--port", "70000"), "The port must be a number from 0 to 65535.")])
def test_a_day_or_a_port_that_is_not_there_is_refused_in_one_sentence_and_nothing_starts(repo: Path, tmp_path: Path,
                                                                                         more: tuple[str, ...], said: str) -> None:
    temp = tmp_path / "temp"
    code, out, err = finished(together(repo, temp, *more))
    assert (code, out) == (2, "")
    assert said in err
    assert folders_in(temp) == []


def test_a_folder_that_is_not_the_repo_is_refused(tmp_path: Path) -> None:
    empty, temp = tmp_path / "empty", tmp_path / "temp"
    empty.mkdir()
    code, out, err = finished(together(empty, temp))
    assert (code, out) == (2, "")
    assert "does not look like the pre-market agent folder" in err
    assert folders_in(temp) == []


# ---- whatever fails, both are stopped: the command in this process -----------------------------------------------------------------------
@dataclass
class InProcess:
    """The command called in this process, its sandbox copies made in `temp`: the ports each server was bound to (what must not answer
    once the command has ended) and the signals serving was told to stop on."""

    root: Path
    temp: Path
    ports: list[int] = field(default_factory=list)
    signals: tuple[str, ...] = ()

    def start(self, *more: str) -> int:
        return main.serve(["--root", str(self.root), "--no-open", "--with-practice", *more])

    def serving(self, monkeypatch: pytest.MonkeyPatch, ends: Callable[[], int]) -> None:
        """Serving replaced by a stand-in: it notes the ports both servers answer on and the signals it was told to stop on, then does
        `ends`, as a person's Ctrl+C or a failure would end it."""
        def serve(running: Serving, _title: str, _no_open: bool, _host: str, signals: tuple[str, ...]) -> int:
            self.signals = signals
            places = running.app.places.answer()["places"]
            self.ports.extend(int(re.search(r":(\d+)$", place["url"]).group(1)) for place in places)
            return ends()
        monkeypatch.setattr(main, "serve_until_stopped", serve)

    def nothing_left(self) -> None:
        nothing_left(self.ports, self.temp)


@pytest.fixture
def in_process(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> InProcess:
    """The command in this process: its copies in a temp folder of the test's own, no signal handler of this test run changed, and the
    App's own binding noted."""
    command = InProcess(repo, tmp_path / "temp")
    command.temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(command.temp))
    monkeypatch.setattr(main, "stop_when_told", lambda _names: None)
    bind = main.serving_on

    def noting(port: int, **launch: Any) -> Serving:  # noqa: ANN401 - serving_on's own keywords
        running = bind(port, **launch)
        command.ports.append(running.app.port)
        return running

    monkeypatch.setattr(main, "serving_on", noting)
    return command


def ctrl_c() -> int:
    raise KeyboardInterrupt


def breaks() -> int:
    raise RuntimeError("the serving broke")


def test_a_ctrl_c_while_serving_stops_both_and_is_a_clean_exit(in_process: InProcess, monkeypatch: pytest.MonkeyPatch,
                                                                capsys: pytest.CaptureFixture[str]) -> None:
    in_process.serving(monkeypatch, ctrl_c)
    assert in_process.start("--port", "0") == 0
    out, err = capsys.readouterr()
    assert re.match(PRACTICE_LINE, out.strip()), out
    assert err == ""
    assert set(in_process.signals) == {"SIGINT", "SIGTERM", "SIGHUP"}
    in_process.nothing_left()


def test_an_error_while_serving_stops_both_and_is_not_hidden(in_process: InProcess, monkeypatch: pytest.MonkeyPatch) -> None:
    in_process.serving(monkeypatch, breaks)
    with pytest.raises(RuntimeError, match="the serving broke"):
        in_process.start("--port", "0")
    in_process.nothing_left()


def test_practice_that_cannot_be_made_leaves_no_app_and_no_copy(in_process: InProcess, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(main, "create_server", lambda _root, _port: breaks())
    with pytest.raises(RuntimeError):
        in_process.start("--port", "0")
    in_process.nothing_left()


def test_practice_that_finds_no_port_is_said_and_leaves_no_app_and_no_copy(in_process: InProcess, monkeypatch: pytest.MonkeyPatch,
                                                                             capsys: pytest.CaptureFixture[str]) -> None:
    def busy(_root: Path, _port: int) -> None:
        raise OSError(errno.EADDRINUSE, "Address already in use")

    monkeypatch.setattr(main, "create_server", busy)
    assert in_process.start("--port", "0") == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert "is already in use" in err
    in_process.nothing_left()


def test_an_app_port_that_is_taken_is_said_and_leaves_no_copy_and_no_practice(in_process: InProcess,
                                                                                capsys: pytest.CaptureFixture[str]) -> None:
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen(1)
        port = holder.getsockname()[1]
        assert in_process.start("--port", str(port)) == 1
    out, err = capsys.readouterr()
    assert (out, err.strip()) == ("", BUSY % port)
    assert folders_in(in_process.temp) == []


def test_a_stop_that_fails_does_not_keep_the_other_one_from_stopping(in_process: InProcess, monkeypatch: pytest.MonkeyPatch) -> None:
    made = main.create_server

    def practice_that_cannot_stop(root: Path, port: int) -> Any:  # noqa: ANN401 - Practice's running server
        running = made(root, port)
        stops = running.stop

        def stops_then_fails() -> None:
            stops()
            raise RuntimeError("practice would not stop cleanly")

        running.stop = stops_then_fails
        return running

    in_process.serving(monkeypatch, lambda: 0)
    monkeypatch.setattr(main, "create_server", practice_that_cannot_stop)
    with pytest.raises(RuntimeError, match="practice would not stop cleanly"):
        in_process.start("--port", "0")
    in_process.nothing_left()


def test_the_app_keeps_the_port_it_was_asked_for_and_practice_its_own(in_process: InProcess, monkeypatch: pytest.MonkeyPatch) -> None:
    with socket.socket() as first, socket.socket() as second:
        first.bind(("127.0.0.1", 0))
        second.bind(("127.0.0.1", 0))
        asked, own = first.getsockname()[1], second.getsockname()[1]
    practice = Program("practice app", "Practice", own, 0, "127.0.0.1")      # its own default, here a port that is free
    monkeypatch.setattr(main, "practice_program", lambda: practice)
    in_process.serving(monkeypatch, lambda: 0)
    assert in_process.start("--port", str(asked)) == 0
    assert set(in_process.ports) == {asked, own}
    in_process.nothing_left()


# ---- the ports of Practice ---------------------------------------------------------------------------------------------------------------
def test_a_free_port_for_the_app_is_a_free_port_for_practice_too_and_any_other_leaves_it_its_own() -> None:
    assert main.practice_port(0) == 0
    assert [main.practice_port(asked) for asked in (None, 8800, 9000)] == [None, None, None]


def test_practice_tries_its_own_ports_and_prints_the_address_it_is_bound_to() -> None:
    program = main.practice_program()
    assert (program.default_port, program.fallback_count, program.host) == (practice_server.DEFAULT_PORT, practice_server.FALLBACK_COUNT,
                                                                             "127.0.0.1")
