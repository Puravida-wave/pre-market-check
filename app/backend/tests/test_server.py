"""The App as a person starts it: `python3 -m desk` over a copy of the repo, asked over a raw socket. It is started on port 0 and asked at
the address it prints, and the port that is taken is one the system gave the test: never a fixed number, which another test run on this
machine may hold at the same moment.

What only a real server shows: the HTTP parser's own refusals are the App's refusal shape, every connection is closed after its answer, a
body nobody wanted is read so the answer arrives, an idle connection holds nobody up, and Ctrl+C, a kill and a closed terminal each stop the
App and take its sandbox copy away. And what `serve` says when it cannot start."""
from __future__ import annotations

import json
import signal
import socket
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from desk_support import JSON
from launch_support import Programs, desk_started, line_of, port_in, stopped, wait_until_ready

from desk.main import listening_socket

HOST_LINE = b"Host: 127.0.0.1:{port}\r\n"       # this server's own Host, its port put in by `with_port`


@dataclass(frozen=True)
class Raw:
    status: int
    version: str
    headers: dict[str, str]
    body: bytes

    def refusal(self) -> dict[str, str]:
        assert self.headers["content-type"] == JSON, self.headers
        error = json.loads(self.body)["error"]
        assert sorted(error) == ["code", "message"]
        return error


def ask_raw(port: int, sent: bytes) -> Raw:
    """Send bytes as they are and read the answer to its end: the server closes the connection after every answer."""
    with socket.create_connection(("127.0.0.1", port), timeout=30) as sock:
        sock.sendall(sent)
        received = b""
        while chunk := sock.recv(65536):
            received += chunk
    head, _, body = received.partition(b"\r\n\r\n")
    first, *lines = head.decode("latin-1").split("\r\n")
    version, status, _ = first.split(" ", 2)
    headers = {name.strip().lower(): value.strip() for name, value in (line.split(":", 1) for line in lines)}
    return Raw(int(status), version, headers, body)


def with_port(sent: bytes, port: int) -> bytes:
    """What a test sends, with the port of the App it asks where it names `{port}`."""
    return sent.replace(b"{port}", str(port).encode("ascii"))


def ready_on_its_port(process: subprocess.Popen[str]) -> int:
    """The port an App started on port 0 is bound to, read from the line it prints, once it answers there."""
    port = port_in(line_of(process))
    wait_until_ready(process, port)
    return port


@pytest.fixture(scope="module")
def served(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> Iterator[int]:
    process = desk_started(repo, tmp_path_factory.mktemp("served"))
    try:
        yield ready_on_its_port(process)
    finally:
        stopped(process, signal.SIGTERM)


# ---- the parser's own refusals -----------------------------------------------------------------------------------------------------
def test_an_http_1_0_request_with_no_host_is_refused_at_the_wall(served: int) -> None:
    answer = ask_raw(served, b"GET /api/meta HTTP/1.0\r\n\r\n")
    assert answer.status == 403
    assert answer.refusal()["code"] == "bad_host"


@pytest.mark.parametrize("sent", [b"GET /api/meta HTTP/1.1\r\n\r\n",
                                  b"POST /api/meta HTTP/1.1\r\n" + HOST_LINE + b"Content-Length: ten\r\n\r\n",
                                  b"GET /api/m\xe9ta HTTP/1.1\r\n" + HOST_LINE + b"\r\n",
                                  b"NOT HTTP AT ALL\r\n\r\n"])
def test_a_request_the_parser_cannot_read_gets_the_apps_refusal_with_the_walls_rules(served: int, sent: bytes) -> None:
    answer = ask_raw(served, with_port(sent, served))
    assert answer.status == 400
    assert answer.refusal() == {"code": "bad_request", "message": "The request is not one this server understands."}
    for name, value in (("cache-control", "no-store"), ("x-content-type-options", "nosniff"), ("x-frame-options", "DENY"),
                        ("connection", "close")):
        assert answer.headers[name] == value
    assert "frame-ancestors 'none'" in answer.headers["content-security-policy"]


@pytest.mark.parametrize(("target", "status", "code"), [(b"http://127.0.0.1:{port}/api/meta", 400, "bad_request"),
                                                        (b"*", 400, "bad_request"), (b"/api/meta#part", 200, None)])
def test_the_address_is_a_path_and_is_cut_at_the_hash(served: int, target: bytes, status: int, code: str | None) -> None:
    answer = ask_raw(served, with_port(b"GET " + target + b" HTTP/1.1\r\n" + HOST_LINE + b"\r\n", served))
    assert answer.status == status
    if code:
        assert answer.refusal()["code"] == code


@pytest.mark.parametrize("method", ["BREW", "TRACE", "PROPFIND"])
def test_a_method_nobody_knows_gets_the_walls_405(served: int, method: str) -> None:
    answer = ask_raw(served, f"{method} /api/meta HTTP/1.1\r\nHost: 127.0.0.1:{served}\r\n\r\n".encode())
    assert answer.status == 405
    assert answer.refusal()["code"] == "method_not_allowed"


# ---- connections -------------------------------------------------------------------------------------------------------------------
def test_every_answer_closes_its_connection_and_says_no_word_of_python(served: int) -> None:
    answer = ask_raw(served, f"GET /api/meta HTTP/1.1\r\nHost: 127.0.0.1:{served}\r\nConnection: keep-alive\r\n\r\n".encode())
    assert answer.status == 200
    assert answer.headers["connection"] == "close"
    assert answer.headers["server"] == "premarket-desk"


def test_a_big_body_nobody_wanted_is_read_so_its_refusal_arrives(served: int) -> None:
    body = b"x" * (1024 * 1024)
    head = f"POST /api/meta HTTP/1.1\r\nHost: 127.0.0.1:{served}\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n"
    answer = ask_raw(served, head.encode() + body)
    assert answer.status == 405
    assert answer.refusal()["code"] == "method_not_allowed"


def test_an_idle_connection_holds_nobody_up(served: int) -> None:
    with socket.create_connection(("127.0.0.1", served), timeout=30):
        assert ask_raw(served, f"GET /api/meta HTTP/1.1\r\nHost: 127.0.0.1:{served}\r\n\r\n".encode()).status == 200


def test_the_app_listens_on_this_machine_only() -> None:
    sock = listening_socket(0)
    try:
        assert sock.getsockname()[0] == "127.0.0.1"
    finally:
        sock.close()


# ---- starting and stopping ---------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("how", [signal.SIGTERM, signal.SIGINT, signal.SIGHUP])
def test_a_kill_ctrl_c_and_a_closed_terminal_each_stop_the_app_and_take_its_copy_away(repo: Path, tmp_path: Path,
                                                                                      how: signal.Signals, programs: Programs) -> None:
    temp = tmp_path / "temp"
    process = programs.held(desk_started(repo, temp))
    ready_on_its_port(process)
    assert list(temp.iterdir()), "the sandbox's copy is not where the test looks for it"
    code, err = stopped(process, how)
    assert code == 0, err
    assert list(temp.iterdir()) == []


def test_a_port_that_is_taken_is_said_and_nothing_is_left_behind(repo: Path, tmp_path: Path, programs: Programs) -> None:
    holder = listening_socket(0)            # a port the system gives, held by the test while the App asks for it
    busy = holder.getsockname()[1]
    try:
        process = programs.held(desk_started(repo, tmp_path / "temp", "--port", str(busy)))
        _, err = process.communicate(timeout=60)
    finally:
        holder.close()
    assert process.returncode == 1
    assert f"Port {busy} is already in use." in err
    assert list((tmp_path / "temp").iterdir()) == []


@pytest.mark.parametrize(("more", "said"), [(("--day", "nowhere"), "nowhere")])
def test_a_launch_that_cannot_start_says_why_in_one_sentence(repo: Path, tmp_path: Path, more: tuple[str, ...], said: str,
                                                            programs: Programs) -> None:
    process = programs.held(desk_started(repo, tmp_path / "temp", *more))
    _, err = process.communicate(timeout=60)
    assert process.returncode == 2
    assert said in err
    assert "Traceback" not in err


def test_a_folder_that_is_not_the_repo_is_refused(tmp_path: Path, programs: Programs) -> None:
    process = programs.held(desk_started(tmp_path, tmp_path / "temp"))
    _, err = process.communicate(timeout=60)
    assert process.returncode == 2
    assert "does not look like the pre-market agent folder" in err
