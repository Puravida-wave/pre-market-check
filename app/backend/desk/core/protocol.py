"""The HTTP parser the App is served with: uvicorn's h11 parser, with the App's own rules for a connection. None of the requests below
reached the wall, so none is counted on the desk log.

- A request the parser cannot read (an HTTP/1.1 request with no Host, a Content-Length that is not a number or has more digits than Python
  turns into one, a target with a byte that is not ASCII) gets the App's refusal with the wall's rules, 400 `bad_request`, instead of
  uvicorn's plain text or a traceback.
- A connection has FIRST_BYTE_SECONDS from the moment it opens to send the first byte of its request, and the request REQUEST_SECONDS
  from that byte to come whole, its head and its body, as long as Practice's server waits (premarket/practice/handler.py `timeout`). Once
  either is up the connection is closed without an answer, as Practice's server closes it, and the App takes a body cut short so as a
  client that went away (desk/core/wall.py). Unlike Practice's, the time is for the whole request, not for each read, so a request that
  trickles in a byte at a time is closed too. The clock stops once the request is whole: the App's own work on it (a line of the Terminal
  runs up to ten minutes) is never cut. While the App has not yet read what came, the wait is the App's, and the request is given its time
  again. The times are given once a connection: none carries a second request, since every answer says Connection: close
  (desk/core/wall.py) and the connection is closed once the answer is sent.
- At most MOST_AT_ONCE requests are under way at once: a request past that gets 503 `busy` with the wall's rules. A connection whose
  request head has not come whole is not counted, so connections that say nothing never lock a person's page out; their clock closes
  them. This is uvicorn's `limit_concurrency`, answered in the App's words: uvicorn's own answer is plain text without the wall's rules,
  and uvicorn counts every open connection."""
from __future__ import annotations

import asyncio
from typing import Any

import h11
from premarket.practice.common import ApiError
from starlette.types import Receive, Scope, Send
from uvicorn.config import Config
from uvicorn.protocols.http.h11_impl import H11Protocol
from uvicorn.server import ServerState

from desk.core.answers import JSON, refusal_body
from desk.core.refusals import busy, unreadable_request
from desk.core.wall import with_rules

FIRST_BYTE_SECONDS = 10.0   # how long a connection has to begin its request: a browser sends at once, and an idle one holds a socket
REQUEST_SECONDS = 30.0      # how long a request has from its first byte to come whole: as long as Practice's server waits
MOST_AT_ONCE = 64           # requests under way at once: a browser asks at most six at a time of one address, so a few people's pages
                            # fit many times over. Past it a request is answered at once, and the App works on no more.
UNREADABLE = "Invalid HTTP request received."      # uvicorn's own line on the terminal for a request its parser cannot read

Headers = list[tuple[bytes, bytes]]


def answer_of(error: ApiError) -> tuple[int, Headers, bytes]:
    """(status, headers, body) of a refusal the parser gives before the wall, with the wall's rules. Nothing of the machine is in it to
    scrub."""
    body = refusal_body(str, error)
    return error.status, with_rules([(b"content-type", JSON.encode("ascii")), (b"content-length", str(len(body)).encode("ascii"))]), body


class WallH11Protocol(H11Protocol):
    """uvicorn's H11Protocol with the App's own rules for a connection. uvicorn and h11 are pinned (pyproject.toml), because this replaces
    two of its methods (send_400_response, handle_events), adds to three others (connection_made, data_received, connection_lost), and
    puts `answer` in front of the App."""

    def __init__(self, config: Config, server_state: ServerState, app_state: dict[str, Any],
                 _loop: asyncio.AbstractEventLoop | None = None) -> None:
        super().__init__(config, server_state, app_state, _loop)
        self.behind = self.app              # the App, which every request reaches through `answer`
        self.app = self.answer
        self.clock: asyncio.TimerHandle | None = None
        self.begun = False                  # whether the first byte of the request has come, and with it the request's own time

    def connection_made(self, transport: asyncio.Transport) -> None:
        """uvicorn's, and the connection's clock starts: it has FIRST_BYTE_SECONDS from now to begin its request."""
        super().connection_made(transport)
        self.start_clock(FIRST_BYTE_SECONDS)

    def data_received(self, data: bytes) -> None:
        """uvicorn's. The first byte of the request starts the request's own time: REQUEST_SECONDS from now to come whole."""
        if not self.begun:
            self.start_clock(REQUEST_SECONDS)
            self.begun = True
        super().data_received(data)

    def start_clock(self, seconds: float) -> None:
        """The connection's clock starts again: `seconds` from now, its time is up."""
        if self.clock is not None:
            self.clock.cancel()
        self.clock = self.loop.call_later(seconds, self.time_up)

    def connection_lost(self, exc: Exception | None) -> None:
        """The clock stops, so none is left to run for a connection that is gone; then uvicorn's."""
        if self.clock is not None:
            self.clock.cancel()
        super().connection_lost(exc)

    def time_up(self) -> None:
        """The connection's time is up. Nothing happens once its request is whole; while the App has not read what came (uvicorn stops
        reading from a client whose body the App has not asked for), it is given its time again; otherwise, whether the request never
        began or never came whole, the connection is closed without an answer."""
        if self.cycle is not None and not self.cycle.more_body:
            return
        if self.cycle is not None and self.flow.read_paused:
            self.start_clock(REQUEST_SECONDS)
            return
        self.transport.close()

    def handle_events(self) -> None:
        """uvicorn's, with one more request the parser cannot read, said and answered as uvicorn says and answers the others: h11 reads a
        Content-Length with int(), which refuses a number of more than 4300 digits with a ValueError instead of h11's own refusal. h11
        has then marked the client's side broken; any other ValueError is a bug, and goes on as one."""
        try:
            super().handle_events()
        except ValueError:
            if self.conn.their_state is not h11.ERROR:
                raise
            self.logger.warning(UNREADABLE)
            self.send_400_response(UNREADABLE)

    def send_400_response(self, msg: str) -> None:  # noqa: ARG002 - uvicorn's words for the log stay out of the answer
        """In place of uvicorn's plain-text 400: the App's 400 `bad_request` with the wall's rules, and then the connection is closed."""
        status, headers, body = answer_of(unreadable_request())
        for event in (h11.Response(status_code=status, headers=headers, reason=b"Bad Request"), h11.Data(data=body), h11.EndOfMessage()):
            self.transport.write(self.conn.send(event))
        self.transport.close()

    async def answer(self, scope: Scope, receive: Receive, send: Send) -> None:
        """The App, or 503 `busy` past MOST_AT_ONCE requests under way, this one among them. A connection whose request head has not come
        whole is not one: it holds a socket and no work, and its clock closes it."""
        if len(self.tasks) > MOST_AT_ONCE:
            status, headers, body = answer_of(busy())
            await send({"type": "http.response.start", "status": status, "headers": headers})
            await send({"type": "http.response.body", "body": body})
            return
        await self.behind(scope, receive, send)
