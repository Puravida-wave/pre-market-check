"""Attacks through what a request holds: a body nested too deep, a number that is not one, a day that is not text, a huge name, a body sent
in chunks or with a Content-Length that is not digits, connections that say nothing, a request that never finishes, more requests at once
than the App takes, a body cut short, and a desk log of many megabytes. Each is refused, or answered short, and nothing is recorded, in
the sandbox and on the record.

Some of them need a real server, because only the HTTP parser sees them: the App is served as `python3 -m desk` serves it (desk.main's
socket and uvicorn with the App's parser), on a free port of 127.0.0.1 picked by the system, in a thread of the test. Outside its wall it
says when a request reaches it and when it is done with one, so a test acts on a request only once it has reached the App, and looks at
what it left only once the App has finished with it. What the parser alone holds (desk/core/protocol.py: the time a request is given, how
many requests the App takes at once) is the same in either mode, so those tests serve the App in the sandbox only."""
from __future__ import annotations

import asyncio
import json
import logging
import queue
import re
import select
import socket
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import h11
import httpx
import pytest
from attacking_support import ABOUT_NO_DAY, CHANGES, JOIN_SECONDS, ZED, Attacked, desk_under_attack, refused_as
from deciding_support import ANALYST, run_checks
from desk_support import DESK_LOG, PRACTICE, error_of, wall_headers_on
from server_support import wait_for
from starlette.types import ASGIApp, Receive, Scope, Send

from desk.core.protocol import WallH11Protocol
from desk.main import DeskServer, create_app, listening_socket, server_of
from desk.settings import REAL, SANDBOX, Settings
from desk.views.meta import meta_answer

DEEP = (b"[" * 100_000 + b"]" * 100_000, b'{"a":' * 50_000 + b"1" + b"}" * 50_000)
NOT_A_NUMBER = (b"NaN", b"Infinity", b"-Infinity", b"1e999", b"-1e999")
SHORT = 2048                     # bytes: a refusal of a huge name, and the line it leaves, are short
MEGABYTE = 1024 * 1024
IDLE, HALF_SENT = 20, 10         # connections that say nothing, and how many of them begin a request and never finish its head
NOT_DIGITS = ("+5", "5_0", " 5", "5 ", "-5", "5.0", "0x5", "5e1", "five")     # int() reads the first four as 5, 50, 5 and 5
CHUNKED = "Send the request body with a Content-Length."
NOT_A_LENGTH = "The Content-Length is not a number."
TOO_BIG = "The request is too big."
UNREADABLE = {"error": {"code": "bad_request", "message": "The request is not one this server understands."}}
BUSY = "The app has too many requests at once. Wait a moment and try again."
TIME_GIVEN = 1.0                 # seconds: the short time a test of the App's own clock gives, in place of its 10 or 30
A_DAY = 24 * 3600.0              # seconds: the time the served App gives a connection to begin its request: it never runs out in a test
A_WEEK = 7 * A_DAY               # seconds: the time it gives the request then: not a day, so a test can tell which time a clock was given
TICK = 0.001                     # seconds: the App's loop (uvloop) keeps time in whole milliseconds
WAITED = 30.0                    # seconds: how long a test waits for the App, at most; only a test that fails waits so long
AT_ONCE = 3                      # requests the App works on at once in a test, in place of its own number

T = TypeVar("T")


class Watched:
    """ASGI middleware outside the wall: the client's port of each request that reaches the App, and the path of each request the App is
    done with, its writes to the terminal included."""

    def __init__(self, app: ASGIApp, began: queue.Queue[int], ended: queue.Queue[str]) -> None:
        self.app = app
        self.began = began
        self.ended = ended

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        self.began.put(scope["client"][1])
        try:
            await self.app(scope, receive, send)
        finally:
            self.ended.put(scope["path"])


@dataclass(frozen=True)
class Served:
    """The App under attack, served by `server`: its files are looked at through `desk`, it is asked over a socket of its own on `port`,
    `began` gives the client's port of each request that reaches it, and `ended` the path of each request it is done with."""

    desk: Attacked
    port: int
    began: queue.Queue[int]
    ended: queue.Queue[str]
    server: DeskServer

    def held(self, port: int) -> WallH11Protocol | None:
        """The App's side of the connection from this port of the test, once the App has taken it and started its clock
        (desk/core/protocol.py); None before that, and once the connection is closed."""
        open_now = list(self.server.server_state.connections)      # a copy made at once of the set the App's loop changes
        return next((each for each in open_now if each.client is not None and each.client[1] == port and each.clock is not None), None)

    def took(self, line: socket.socket) -> bool:
        """Whether the App has the first byte of this connection's request and started the request's clock, or has closed the connection
        already. Whatever the time is set to from then on is for the requests after it."""
        connection = self.held(line.getsockname()[1])
        return (connection is not None and connection.begun) or bool(select.select([line], [], [], 0)[0])

    def connection_from(self, port: int) -> WallH11Protocol:
        """The App's side of the connection from this port of the test, waited for."""
        connection = wait_for(lambda: self.held(port), timeout=WAITED)
        assert connection is not None, "the App never took the connection"
        return connection

    def next_request(self) -> WallH11Protocol:
        """The App's side of the connection whose request reaches the App next, once it has: waited for."""
        try:
            port = self.began.get(timeout=WAITED)
        except queue.Empty:
            pytest.fail(f"no request reached the App in {WAITED:.0f} seconds")
        return self.connection_from(port)


def on_its_loop(connection: WallH11Protocol, work: Callable[[], T]) -> T:
    """What `work` gives, run on the App's loop, where everything of this connection runs: waited for."""

    async def run() -> T:
        return work()

    return asyncio.run_coroutine_threadsafe(run(), connection.loop).result(timeout=WAITED)


@pytest.fixture(params=[SANDBOX, REAL])
def served(request: pytest.FixtureRequest, own_repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Served]:
    """The App served on a socket of its own. Its clocks never run out by themselves (a connection has A_DAY to begin its request, and the
    request A_WEEK), so no test depends on how fast the machine is: a test of the clock gives a short time (short_time, first_byte_time)
    and shows only what never depends on the speed, or runs the clock by hand once what it waits for has reached the App."""
    monkeypatch.setattr("desk.core.protocol.FIRST_BYTE_SECONDS", A_DAY)
    monkeypatch.setattr("desk.core.protocol.REQUEST_SECONDS", A_WEEK)
    sock = listening_socket(0)
    port = sock.getsockname()[1]
    settings = Settings(root=own_repo, mode=request.param, port=port)
    try:
        with desk_under_attack(own_repo, request.param, tmp_path, settings) as desk:
            app, began, ended = create_app(settings, desk.app), queue.Queue[int](), queue.Queue[str]()
            app.add_middleware(Watched, began=began, ended=ended)
            server = server_of(app)
            thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]})
            thread.start()
            try:
                assert wait_for(lambda: server.started, timeout=WAITED), "the App was not served"
                yield Served(desk, port, began, ended, server)
            finally:
                server.should_exit = True
                thread.join(JOIN_SECONDS)
    finally:
        sock.close()


def wire(port: int, data: bytes) -> bytes:
    """Send these bytes as they are, close the sending side, and read what comes back to its end."""
    with socket.create_connection(("127.0.0.1", port), timeout=30) as line:
        line.sendall(data)
        line.shutdown(socket.SHUT_WR)
        received = b""
        while chunk := line.recv(65536):
            received += chunk
    return received


def asked(served: Served, path: str, **sent: Any) -> httpx.Response:  # noqa: ANN401 - httpx's own keywords
    """A GET of the served App as a page asks it, on a connection of its own."""
    with httpx.Client(base_url=f"http://127.0.0.1:{served.port}", timeout=WAITED) as page:
        return page.request("GET", path, **sent)


def closed_unanswered(line: socket.socket) -> None:
    """Fails unless the App closes this connection without a word on it. A test that counts the seconds until then counts them from before
    the connection is made: the App, in a thread of this process, may accept it and start its clock before the test's own thread runs
    again."""
    line.settimeout(WAITED)
    try:
        said = line.recv(65536)
    except TimeoutError:
        pytest.fail(f"the App still held the connection after {WAITED:.0f} seconds")
    except ConnectionResetError:          # closed while bytes it had not read were on their way: closed all the same
        said = b""
    assert said == b"", said[:300]


def note_request(served: Served) -> tuple[bytes, bytes]:
    """(the head, the body) of a note as a page sends it: the body whole, and the head saying so."""
    desk, port = served.desk, served.port
    whole = json.dumps(desk.note_body()).encode("utf-8")
    head = (f"POST /api/notes HTTP/1.0\r\nHost: 127.0.0.1:{port}\r\nContent-Type: application/json\r\nX-App-Token: {desk.app.token}\r\n"
            f"Content-Length: {len(whole)}\r\n\r\n").encode("ascii")
    return head, whole


def answered_on(line: socket.socket, port: int) -> int:
    """The status of GET /api/meta asked on this connection, read to the end of its body with h11 as the client: the connection stays
    open after it, as HTTP/1.1 keeps it for the next request."""
    client = h11.Connection(h11.CLIENT)
    line.sendall(client.send(h11.Request(method="GET", target="/api/meta", headers=[("Host", f"127.0.0.1:{port}")]))
                 + client.send(h11.EndOfMessage()))
    status = 0
    while not isinstance(event := client.next_event(), h11.EndOfMessage):
        if event is h11.NEED_DATA:
            client.receive_data(line.recv(65536))
        elif isinstance(event, h11.Response):
            status = event.status_code
    return status


@pytest.fixture
def short_time(served: Served, monkeypatch: pytest.MonkeyPatch) -> float:  # noqa: ARG001 - set after the served App's own times
    """The served App gives a request TIME_GIVEN seconds from its first byte (desk/core/protocol.py REQUEST_SECONDS), and its own clock
    closes the connection. Such a test closes the connection the same way however slow the machine: a lower bound is counted from before
    the connection is made, an upper bound is an event (the request would have come whole), and a request that only shows the App still
    answers is given a week."""
    monkeypatch.setattr("desk.core.protocol.REQUEST_SECONDS", TIME_GIVEN)
    return TIME_GIVEN


@pytest.fixture
def first_byte_time(served: Served, monkeypatch: pytest.MonkeyPatch) -> float:  # noqa: ARG001 - set after the served App's own times
    """The served App gives a connection TIME_GIVEN seconds to send the first byte of its request (desk/core/protocol.py
    FIRST_BYTE_SECONDS), and its own clock closes the connection."""
    monkeypatch.setattr("desk.core.protocol.FIRST_BYTE_SECONDS", TIME_GIVEN)
    return TIME_GIVEN


# ---- bodies ------------------------------------------------------------------------------------------------------------------------
def test_a_body_nested_too_deep_is_refused_as_any_other_bad_body(desk: Attacked, capsys: pytest.CaptureFixture[str]) -> None:
    seen = desk.seen()
    for raw in DEEP:
        for method, path in (("POST", "/api/notes"), ("PUT", "/api/desk"), ("PUT", "/api/settings")):
            refused_as(desk.api(method, path, raw=raw), (400, "bad_json"), about=path)
    assert "Traceback" not in capsys.readouterr().err
    desk.no_record(seen)


def test_a_body_sent_in_chunks_is_refused_by_every_change(desk: Attacked) -> None:
    """Every change of the App refuses a body sent in chunks: httpx sends a body it is given piece by piece in chunks, with no
    Content-Length."""
    seen = desk.seen()
    for method, path, body in CHANGES:
        answer = desk.client.request(method, path, content=iter([json.dumps(body).encode("utf-8")]),
                                     headers={"Content-Type": "application/json", "X-App-Token": desk.app.token})
        refused_as(answer, (400, "bad_body"), about=path)
        assert error_of(answer)["message"] == CHUNKED, path
    desk.no_record(seen)


def test_a_content_length_that_is_not_digits_is_refused_by_every_change(desk: Attacked) -> None:
    """A departure from the engine's server, which reads a Content-Length with int(): "+5", "5_0" and " 5" are numbers to it, and "-5" a
    body too big. To the App a Content-Length is digits and nothing else. The App is served with h11, which refuses such a request before
    the wall (400 `bad_request`, desk/core/protocol.py); this holds the App's own check, which every server in front of it reaches."""
    seen = desk.seen()
    for method, path, body in CHANGES:
        for declared in NOT_DIGITS:
            answer = desk.api(method, path, body, headers={"Content-Length": declared})
            refused_as(answer, (400, "bad_body"), about=(path, declared))
            assert error_of(answer)["message"] == NOT_A_LENGTH, (path, declared)
    desk.no_record(seen)


def test_a_content_length_with_more_digits_than_python_reads_is_too_big(desk: Attacked) -> None:
    """int() refuses a number of more than 4300 digits: such a Content-Length is a number, and far past 1 MiB."""
    for declared in ("9" * 5000, "99999999"):
        answer = desk.put("/api/desk", ZED, headers={"Content-Length": declared})
        refused_as(answer, (400, "body_too_big"), about=declared[:12])
        assert error_of(answer)["message"] == TOO_BIG


def test_a_number_that_is_not_a_number_never_becomes_a_limit(desk: Attacked) -> None:
    seen = desk.seen()
    for word in NOT_A_NUMBER:
        raw = b'{"key": "borrow.min_approval_ratio", "value": ' + word + b', "by": "Ana Ruiz"}'
        refused_as(desk.api("PUT", "/api/settings", raw=raw), (400, "bad_setting"), (400, "bad_json"), about=word)
    desk.no_record(seen)
    assert desk.limit()["value"] is None
    for path in ("/api/controls", "/api/meta", "/api/logs"):
        assert not re.search(r"\b(NaN|Infinity)\b", desk.get(path).text), path


@pytest.mark.parametrize(("method", "path", "body"), [change for change in CHANGES if change[1] not in ABOUT_NO_DAY])
def test_a_day_that_is_not_text_is_refused_by_every_change_that_takes_one(desk: Attacked, method: str, path: str,
                                                                          body: dict[str, Any]) -> None:
    seen = desk.seen()
    for day in (7, 1.5, True, ["practice"], {"name": "practice"}):
        refused_as(desk.api(method, path, {**body, "day": day}), (400, "bad_name"), (403, "sandbox_only"), about=(path, day))
    desk.no_record(seen)


def test_a_huge_name_of_a_setting_gets_a_short_answer_and_a_short_line(desk: Attacked) -> None:
    for key in ("x" * 200_000, "recheck." + "y" * 200_000):       # premarket/core/settings.py puts the whole key in its sentence
        answer = desk.put("/api/settings", {"key": key, "value": 5, "by": ANALYST})
        refused_as(answer, (400, "bad_setting"), about=key[:12])
        assert len(answer.content) < SHORT, key[:12]
    assert max(len(json.dumps(line)) for line in desk.whole_lines()) < SHORT


def test_a_desk_log_of_many_megabytes_is_read_from_its_end_only(desk: Attacked) -> None:
    line = {"ts": "2026-11-04T07:00:00Z", "source": "person", "actor": ANALYST, "kind": "note", "text": "left a note " + "x" * 150,
            "detail": None, "blocked": False, "day": PRACTICE}
    path = desk.root / DESK_LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((json.dumps(line) + "\n") * 20_000 + json.dumps({**line, "text": "THE-LAST-LINE"}) + "\n", encoding="utf-8")
    answer = desk.get(f"/api/logs?day={PRACTICE}")
    assert answer.status_code == 200, answer.text[:300]
    assert len(answer.content) < MEGABYTE
    assert answer.json()["desk"]["events"][-1]["text"] == "THE-LAST-LINE"


# ---- what only a real server sees --------------------------------------------------------------------------------------------------
def test_connections_that_say_nothing_do_not_stop_the_page(served: Served, monkeypatch: pytest.MonkeyPatch) -> None:
    """A connection whose request head has not come whole is no request under way: it never counts against the requests the App takes
    at once (desk/core/protocol.py MOST_AT_ONCE, fewer here than the connections), and the page is answered beside them. The App counted
    every open connection: sixty-four that said nothing locked the person's own page out for as long as they stayed open."""
    monkeypatch.setattr("desk.core.protocol.MOST_AT_ONCE", AT_ONCE)
    desk, port = served.desk, served.port
    idle = [socket.create_connection(("127.0.0.1", port), timeout=WAITED) for _ in range(IDLE)]
    try:
        for line in idle[:HALF_SENT]:           # half of them begin a request and never finish its head
            line.sendall(b"POST /api/notes HTTP/1.0\r\nHost: 127.0.0.1:%d\r\nContent-Length: 500\r\n" % port)
        for line in idle:
            served.connection_from(line.getsockname()[1])        # the App holds every one of them
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=WAITED) as page:
            assert page.get("/api/meta").status_code == 200
            assert page.put("/api/desk", json=ZED, headers={"X-App-Token": desk.app.token}).status_code == 200
    finally:
        for line in idle:
            line.close()


@pytest.mark.parametrize("served", [SANDBOX], indirect=True)
def test_a_body_sent_in_chunks_over_the_wire_is_refused(served: Served) -> None:
    """Asked over the wire, the App refuses a body sent in chunks all the same: h11 reads the chunks as they come."""
    desk = served.desk
    run_checks(desk.app)
    seen = desk.seen()
    answer = httpx.post(f"http://127.0.0.1:{served.port}/api/notes", content=iter([json.dumps(desk.note_body()).encode("utf-8")]),
                        headers={"Content-Type": "application/json", "X-App-Token": desk.app.token}, timeout=WAITED)
    refused_as(answer, (400, "bad_body"))
    assert error_of(answer)["message"] == CHUNKED
    desk.no_record(seen)


@pytest.mark.parametrize("served", [SANDBOX], indirect=True)
def test_a_content_length_with_more_digits_than_python_reads_is_the_parsers_refusal_and_no_bug(served: Served,
                                                                                              caplog: pytest.LogCaptureFixture) -> None:
    """h11 reads a Content-Length with int(), which refuses more than 4300 digits with its own error instead of h11's refusal, and uvicorn
    let that out as a crash of the connection: no answer, and a traceback on the terminal. It is a request the parser cannot read, and it
    is answered as one."""
    head = (f"PUT /api/desk HTTP/1.1\r\nHost: 127.0.0.1:{served.port}\r\nContent-Type: application/json\r\n"
            f"Content-Length: {'9' * 5000}\r\n\r\n").encode("ascii")
    status, _, rest = wire(served.port, head).partition(b"\r\n")
    assert status.startswith(b"HTTP/1.1 400 "), status
    headers, _, body = rest.partition(b"\r\n\r\n")
    assert json.loads(body) == UNREADABLE
    assert b"content-security-policy: " in headers.lower()
    assert [record.getMessage() for record in caplog.records if record.levelno >= logging.ERROR] == []


def cut_short(served: Served) -> bytes:
    """A note whose body ends halfway, the sending side closed after it: what comes back, once the App is done with it."""
    head, whole = note_request(served)
    answered = wire(served.port, head + whole[: len(whole) // 2])
    assert served.ended.get(timeout=JOIN_SECONDS) == "/api/notes"
    return answered


def test_a_body_cut_short_gets_no_answer_and_nothing_is_recorded(served: Served) -> None:
    """A departure from the engine's server, which answered 400 `bad_json` and counted it at the wall. uvicorn hands the App the end of the
    connection as a client that went away (http.disconnect) before the body was whole: there is nobody left to answer, so no answer goes
    out, and nothing is counted. Nothing is recorded, and no desk-log line is written."""
    desk = served.desk
    run_checks(desk.app)
    seen = desk.seen()
    assert cut_short(served) == b""
    desk.no_record(seen)
    assert desk.log_records()[seen.lines:] == []
    assert desk.records("feedback/notes/practice.json") == []


def test_a_body_cut_short_is_no_bug_and_leaves_no_traceback(served: Served, capsys: pytest.CaptureFixture[str]) -> None:
    """A client that goes away is no bug. request.body() raises Starlette's ClientDisconnect for it, and were read_body
    (desk/core/checks.py) to let that out, the wall would take it for a bug (desk/core/wall.py, `except Exception`): a traceback would go to
    the terminal, where a person reads it as a crash of the App, one for each body cut short."""
    run_checks(served.desk.app)
    assert cut_short(served) == b""
    assert "Traceback" not in capsys.readouterr().err


# ---- the time a request is given, and how many the App takes at once -----------------------------------------------------------------
@pytest.mark.parametrize("served", [SANDBOX], indirect=True)
def test_a_connection_that_never_finishes_its_request_is_closed_once_its_time_is_up(served: Served, short_time: float,
                                                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """A connection that sent half a request line, and never a word more, is not held for as long as it stays open: the App gives a
    request 30 seconds from its first byte (desk/core/protocol.py `REQUEST_SECONDS`, set short here), then closes its connection without a
    word, and answers the others meanwhile and after. Once the App has the first
    byte of this one, the requests after it are given a week: on a slow machine the short time would close them too, before they came."""
    opened = time.monotonic()
    with socket.create_connection(("127.0.0.1", served.port), timeout=WAITED) as line:
        line.sendall(b"GET /api/me")
        assert wait_for(lambda: served.took(line), timeout=WAITED), "the App never took the connection"
        monkeypatch.setattr("desk.core.protocol.REQUEST_SECONDS", A_WEEK)
        assert asked(served, "/api/meta").status_code == 200
        closed_unanswered(line)
        assert time.monotonic() - opened >= short_time
    assert asked(served, "/api/meta").status_code == 200


@pytest.mark.parametrize("served", [SANDBOX], indirect=True)
def test_a_request_that_trickles_in_gets_no_more_time_than_one_that_stops(served: Served, short_time: float) -> None:
    """A departure from the engine's server, whose 30 seconds are for each read: a client that sends a byte every few seconds keeps its
    connection there for as long as it likes. The App's time is for the whole request, so a request that trickles in is closed as one
    that stops, once its time is up: before it has come whole, though a byte came every tenth of its time. A slow machine only makes the
    request come slower."""
    request = f"GET /api/meta HTTP/1.1\r\nHost: 127.0.0.1:{served.port}\r\nX-Slow: {'x' * 100}\r\n\r\n".encode("ascii")
    every = short_time / 10                  # the whole request would take more than ten times its time
    opened = time.monotonic()
    with socket.create_connection(("127.0.0.1", served.port), timeout=WAITED) as line:
        for byte in request:
            if select.select([line], [], [], every)[0]:       # the App said something or closed the connection: it is done with it
                break
            try:
                line.sendall(bytes([byte]))
            except (BrokenPipeError, ConnectionResetError):     # closed between the look and the byte: done with it all the same
                break
        else:
            pytest.fail("the App took the whole request, though it trickled in for more than ten times its time")
        closed_unanswered(line)
        assert time.monotonic() - opened >= short_time


@pytest.mark.parametrize("served", [SANDBOX], indirect=True)
def test_a_connection_that_sends_nothing_is_closed_once_its_time_to_begin_is_up(served: Served, first_byte_time: float) -> None:
    """A connection that sends nothing holds a socket and no work. It is given FIRST_BYTE_SECONDS (short here) to send the first byte
    of its request, and is closed without a word once that is up, though the time for a whole request (a week here) is far from up."""
    opened = time.monotonic()
    with socket.create_connection(("127.0.0.1", served.port), timeout=WAITED) as line:
        closed_unanswered(line)
        assert time.monotonic() - opened >= first_byte_time


@pytest.mark.parametrize("served", [SANDBOX], indirect=True)
def test_a_connection_is_closed_once_its_answer_is_sent_so_its_time_is_given_once(served: Served) -> None:
    """The App gives a connection its times once (desk/core/protocol.py): to begin its request, then from its first byte to send it whole.
    That is enough because no connection carries a second request: every answer says Connection: close (desk/core/wall.py), and the App
    closes the connection once the answer is sent. HTTP/1.1 would keep it open for the next request, and uvicorn stops waiting for that
    one at its first byte, so half a second request line would hold the connection for as long as it stayed open."""
    with socket.create_connection(("127.0.0.1", served.port), timeout=WAITED) as line:
        assert answered_on(line, served.port) == 200
        line.sendall(b"GET /api/me")
        closed_unanswered(line)


def seconds_left(connection: WallH11Protocol) -> float:
    """What is left of this connection's clock, read on the App's loop, where the clock runs."""
    clock = connection.clock
    assert clock is not None, "the connection has no clock"
    return on_its_loop(connection, lambda: clock.when() - connection.loop.time())


@pytest.mark.parametrize("served", [SANDBOX], indirect=True)
def test_a_connection_gets_its_clock_when_it_opens_a_new_one_at_its_first_byte_and_none_once_closed(served: Served) -> None:
    """The tests below run a request's clock by hand, once what they wait for has reached the App; this pins the clock they stand in for
    (desk/core/protocol.py). The App gives a connection FIRST_BYTE_SECONDS (a day here) the moment it takes it, REQUEST_SECONDS (a week
    here) from the first byte of its request, and stops the clock once the connection is closed, so none is left to run for a connection
    that is gone. What is left of a clock is its time less at most the time since it was given, however slow the machine."""
    opened = time.monotonic()
    with socket.create_connection(("127.0.0.1", served.port), timeout=WAITED) as line:
        connection = served.connection_from(line.getsockname()[1])
        to_begin, left = connection.clock, seconds_left(connection)
        assert A_DAY - (time.monotonic() - opened) - TICK <= left <= A_DAY + TICK
        sent = time.monotonic()
        line.sendall(b"G")
        assert wait_for(lambda: connection.begun, timeout=WAITED), "the App never had the first byte"
        to_come, left = connection.clock, seconds_left(connection)
        assert A_WEEK - (time.monotonic() - sent) - TICK <= left <= A_WEEK + TICK
        assert to_begin.cancelled()
        assert not to_come.cancelled()
    assert wait_for(to_come.cancelled, timeout=WAITED), "the clock still ran once the connection had closed"


@pytest.mark.parametrize("served", [SANDBOX, REAL], indirect=True)
def test_a_body_that_never_comes_is_closed_once_its_time_is_up_and_nothing_is_recorded(served: Served,
                                                                                        capsys: pytest.CaptureFixture[str]) -> None:
    """A note whose head is whole and whose body stops halfway, the connection held open: uvicorn held it, and the App's read of the body
    with it, for as long as it stayed open. A request that is not whole when its time is up is closed without an answer, and the App takes
    the body cut short so as a client that went away: no traceback, no record and no line of the desk log. Its time is up here once the
    request has reached the App."""
    desk = served.desk
    run_checks(desk.app)
    seen = desk.seen()
    head, whole = note_request(served)
    with socket.create_connection(("127.0.0.1", served.port), timeout=WAITED) as line:
        line.sendall(head + whole[: len(whole) // 2])
        connection = served.next_request()
        on_its_loop(connection, connection.time_up)
        closed_unanswered(line)
    assert served.ended.get(timeout=JOIN_SECONDS) == "/api/notes"
    desk.no_record(seen)
    assert desk.log_records()[seen.lines:] == []
    assert "Traceback" not in capsys.readouterr().err


@pytest.mark.parametrize("served", [SANDBOX], indirect=True)
@pytest.mark.parametrize("sent", [{}, {"content": b"x" * (MEGABYTE // 2)}], ids=["no_body", "big_body"])
def test_a_whole_request_is_answered_however_long_the_app_works_on_it(served: Served, monkeypatch: pytest.MonkeyPatch,
                                                                      sent: dict[str, bytes]) -> None:
    """The time is for the request to come, never for the App's work on it: a line of the Terminal runs up to ten minutes. Here the time
    is up while the App works on /api/meta, asked with no body and with a big one nobody wants, and the App answers once it is done. The
    big one comes faster than the App reads it (it is read just before the answer), so the App stops reading it: until it does read it
    the wait is the App's, and the request is given its time again."""
    working, done = threading.Event(), threading.Event()

    def slow(source: object) -> object:
        working.set()
        done.wait(WAITED)
        return meta_answer(source)

    monkeypatch.setattr("desk.api.session.meta_answer", slow)
    with ThreadPoolExecutor(1) as page:
        answer = page.submit(asked, served, "/api/meta", **sent)
        try:
            connection = served.next_request()
            assert working.wait(WAITED), "the App never worked on the request"
            assert wait_for(lambda: not connection.cycle.more_body or connection.flow.read_paused, timeout=WAITED), (
                "the request never came as far as it comes before the App reads its body")
            on_its_loop(connection, connection.time_up)
        finally:
            done.set()
        assert answer.result(timeout=WAITED).status_code == 200


@pytest.mark.parametrize("served", [SANDBOX], indirect=True)
def test_more_requests_at_once_than_the_app_takes_get_its_busy_answer_and_then_the_page_again(served: Served,
                                                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    """uvicorn answers a request past its `limit_concurrency` in plain text, without the wall's rules. The App works on a number of
    requests at once (desk/core/protocol.py MOST_AT_ONCE, three here): while that many are under way, one more gets 503 `busy` in the one
    refusal shape, with the wall's rules. It never reached the wall, so the desk log does not count it. Once the others are answered, the
    page is answered again."""
    monkeypatch.setattr("desk.core.protocol.MOST_AT_ONCE", AT_ONCE)
    lines = len(served.desk.log_records())
    working, done = queue.Queue[None](), threading.Event()

    def slow(source: object) -> object:
        working.put(None)
        done.wait(WAITED)
        return meta_answer(source)

    monkeypatch.setattr("desk.api.session.meta_answer", slow)
    with ThreadPoolExecutor(AT_ONCE) as pages:
        under_way = [pages.submit(asked, served, "/api/meta") for _ in range(AT_ONCE)]
        try:
            for _ in range(AT_ONCE):
                working.get(timeout=WAITED)             # the App works on every one of them
            answer = asked(served, "/api/meta")
        finally:
            done.set()
        assert [each.result(timeout=WAITED).status_code for each in under_way] == [200] * AT_ONCE
    refused_as(answer, (503, "busy"))
    assert error_of(answer)["message"] == BUSY
    wall_headers_on(answer)
    assert wait_for(lambda: asked(served, "/api/meta").status_code == 200, timeout=WAITED), (
        "the page was not answered once the others had gone")
    assert served.desk.log_records()[lines:] == []

