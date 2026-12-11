"""The ports `python3 -m desk` tries: 8800 and the twenty after it, the next free one when 8800 is taken (said in one line), only the one
that was asked for when a port is asked for, and one plain sentence and an exit code that is not 0 when none is free.

The program, its default port and how many ports follow, is a parameter of the command (desk/main.py `serve`, `program_of`), so these
tests start the App on ports the system gave them, never on 8800, a person's own App. Each App is started on a copy of the repo with a
temp folder of the test's own (TMPDIR), so its sandbox copy is made where the test looks for it, and it records each port it tries as it
tries it (tests/ports_driver.py): why the App moved is read from what the App saw, never from the ports looked at afterwards, which another
program may take or let go in between. An App a test leaves running is ended with the test (`programs`)."""
from __future__ import annotations

import errno
import json
import re
import socket
import subprocess
import sys
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest
from launch_support import BACKEND, Programs, a_free_port, desk_started, environment, finished, folders_in, line_of, spawned, stop
from premarket.practice import ports_to_try

from desk.main import program_of

SANDBOX_LINE = r"^Pre-market desk dashboard \(sandbox\): http://127\.0\.0\.1:(\d+) \(press Ctrl\+C to stop\)$"
BUSY = "Port %d is already in use. Close the other program, or pick another port with --port."
DRIVER = BACKEND / "tests" / "ports_driver.py"     # `python3 -m desk` with a default port and a count of ports of the test's own
TRIES = "tries.jsonl"                              # the record of the ports the App tried, beside its temp folder


def with_default(root: Path, temp: Path, default: int, count: int, *more: str) -> subprocess.Popen[str]:
    """The App whose default port is `default`, with `count` ports after it, started as `python3 -m desk` is, recording each port it tries
    beside the temp folder (tries_of)."""
    return spawned([sys.executable, str(DRIVER), str(root), str(default), str(count), str(temp.parent / TRIES), *more], BACKEND,
                   environment(temp))


def tries_of(temp: Path) -> list[tuple[int, int | None]]:
    """The ports the App started with this temp folder tried, in order: (the port, the error number the system answered when the App
    could not open it, or None when it did)."""
    lines = (temp.parent / TRIES).read_text(encoding="utf-8").splitlines()
    return [(tried["port"], tried["errno"]) for tried in map(json.loads, lines)]


def neighbours() -> tuple[socket.socket, socket.socket] | None:
    """Two listening sockets on two ports next to each other, or None when the second port is not free."""
    first, second = socket.socket(), socket.socket()
    try:
        first.bind(("127.0.0.1", 0))
        first.listen(1)
        second.bind(("127.0.0.1", first.getsockname()[1] + 1))
        second.listen(1)
    except (OSError, OverflowError):
        first.close()
        second.close()
        return None
    return first, second


@pytest.fixture
def taken() -> Iterator[int]:
    """The first of two ports next to each other that something else listens on while the test runs."""
    for _ in range(500):
        held = neighbours()
        if held is not None:
            with held[0], held[1]:
                yield held[0].getsockname()[1]
            return
    pytest.fail("no two free ports next to each other on this machine after 500 tries")


def test_the_default_is_8800_and_the_twenty_after_it() -> None:
    program = program_of("sandbox")
    assert ports_to_try(program, None) == list(range(8800, 8821))
    assert ports_to_try(program, 0) == [0]
    assert ports_to_try(program_of("real", default_port=65530), None) == list(range(65530, 65536))
    assert ports_to_try(program_of("sandbox", default_port=65535), None) == [65535]


def test_a_port_that_is_taken_is_said_in_one_sentence_and_the_exit_is_not_zero(repo: Path, tmp_path: Path) -> None:
    temp = tmp_path / "temp"
    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen(1)
        port = holder.getsockname()[1]
        code, out, err = finished(desk_started(repo, temp, "--port", str(port)))
    assert code != 0
    assert out == ""
    assert err.strip() == BUSY % port
    assert folders_in(temp) == []


def test_a_busy_default_port_moves_the_app_to_the_next_free_one_and_says_so_in_one_line(repo: Path, tmp_path: Path, taken: int,
                                                                                         programs: Programs) -> None:
    temp = tmp_path / "temp"
    process = programs.held(with_default(repo, temp, taken, 20))
    line = line_of(process)
    found = re.match(SANDBOX_LINE, line)
    assert found, line
    port = int(found.group(1))
    assert taken + 2 <= port <= taken + 20, port
    assert line_of(process, "stderr") == f"Port {taken} is busy, so the dashboard is on http://127.0.0.1:{port}"
    in_use = [(number, errno.EADDRINUSE) for number in range(taken, port)]
    assert tries_of(temp) == [*in_use, (port, None)], "it skipped a port, or moved on from one that was not in use when it tried it"
    for host in ("localhost", "127.0.0.1"):
        with urllib.request.urlopen(f"http://{host}:{port}/api/meta", timeout=30) as reply:
            assert reply.status == 200, host
    assert stop(process) == ("", "")


def test_a_free_default_port_is_used_and_nothing_is_said_about_it(repo: Path, tmp_path: Path, programs: Programs) -> None:
    free_port = a_free_port()
    process = programs.held(with_default(repo, tmp_path / "temp", free_port, 20))
    assert line_of(process) == f"Pre-market desk dashboard (sandbox): http://127.0.0.1:{free_port} (press Ctrl+C to stop)"
    assert stop(process) == ("", "")


def test_a_default_of_port_0_is_the_system_picking_a_port_and_is_never_said_to_be_busy(repo: Path, tmp_path: Path,
                                                                                       programs: Programs) -> None:
    process = programs.held(with_default(repo, tmp_path / "temp", 0, 20))
    line = line_of(process)
    found = re.match(SANDBOX_LINE, line)
    assert found, line
    port = int(found.group(1))
    assert port > 20, "the system picked it: it is not one of the twenty ports after port 0"
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/meta", timeout=30) as reply:
        assert reply.status == 200
    assert stop(process) == ("", "")


def test_a_port_that_was_asked_for_never_moves_even_when_it_is_the_default(repo: Path, tmp_path: Path, taken: int) -> None:
    code, out, err = finished(with_default(repo, tmp_path / "temp", taken, 20, "--port", str(taken)))
    assert code != 0
    assert out == ""
    assert err.strip() == BUSY % taken


def test_when_every_port_in_the_range_is_busy_it_says_so_and_the_exit_is_not_zero(repo: Path, tmp_path: Path, taken: int) -> None:
    temp = tmp_path / "temp"
    code, out, err = finished(with_default(repo, temp, taken, 1))
    assert code != 0
    assert out == ""
    assert err.strip() == f"Ports {taken} to {taken + 1} are all in use. Close the other program, or pick another port with --port."
    assert folders_in(temp) == []


@pytest.mark.parametrize("port", ["-1", "70000"])
def test_a_port_that_is_not_a_port_is_refused(repo: Path, tmp_path: Path, port: str) -> None:
    code, out, err = finished(desk_started(repo, tmp_path / "temp", "--port", port))
    assert (code, out) == (2, "")
    assert "The port must be a number from 0 to 65535." in err
