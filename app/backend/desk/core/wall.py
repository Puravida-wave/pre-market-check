"""The wall: who may ask, and the rules every answer goes out with. It stands on Practice's wall (premarket/practice/wall.py: its checks,
its
rules and the words of its refusals), in this order:

1. The Host must be this server's own, 127.0.0.1:<port> or localhost:<port>. A page on another site that was tricked onto this address by
   DNS carries that site's name in Host, and is refused (403 `bad_host`, counted on the desk log).
2. The address must be a path (400 `bad_request`). It is cut at "?" and at "#" as the engine's server cuts it: never read as a URL,
   which takes //name/x for a host.
3. A path that is not /api is the page or a file of its bundle (desk/core/page.py), for a read only.
4. An /api path goes to FastAPI, which finds the endpoint by the address as it was sent (so /api/m%65ta is not /api/meta) and reads only
   the first value of a field named twice. A change passes desk/core/checks.py there.

Every answer, a refusal or a file of the bundle too, goes out with the page's rules: Practice's (no-store, nosniff, no referrer, no frame),
then the App's own Content-Security-Policy (CSP, below), its Server name and Connection: close. No CORS header ever goes out, so a page on
another site cannot read an answer, and a JSON change from another site needs a preflight that is never answered. A body nobody read is
read (up to 1 MiB) before the answer, so closing the connection does not reset it before the client has read the answer; the parser closes
a connection whose request is not whole in time (desk/core/protocol.py), which ends that wait too. A bug answers 500 `internal` and its
traceback goes to the terminal, never to the page. A client that went away before its body was whole is no bug: nothing is answered,
counted or written."""
from __future__ import annotations

import sys
import traceback
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urlencode

import anyio
from premarket.practice.common import ApiError
from premarket.practice.wall import ANSWER_RULES, MAX_BODY, bad_request, check_host, internal
from starlette.datastructures import Headers
from starlette.requests import ClientDisconnect
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from desk.core.answers import refusal
from desk.core.page import page_answer
from desk.core.refusals import count_at_the_wall

if TYPE_CHECKING:
    from desk.core.context import DeskContext

# The App's Content-Security-Policy: what the built page (app/frontend/dist) needs and nothing more, since the agent writes some of the text
# it shows. Practice's (premarket/practice/static.py) allows more, and stays its own.
CSP = "; ".join((
    "default-src 'self'",        # anything not named below comes from this server only
    "script-src 'self'",         # the bundle's own scripts, and nothing inline
    "style-src 'self'",          # its own style sheets, nothing inline: React sets a style through the CSSOM, which this does not govern
    "img-src 'self' data:",      # the icon and the marks of the style sheets are data: SVGs
    "font-src 'self'",           # the page has no font of its own: this names only the server, never data:
    "connect-src 'self'",        # the page asks this server, and no other
    "worker-src 'none'",         # the page starts no worker; left out, this would fall back to script-src 'self'
    "object-src 'none'",         # no plugin
    "base-uri 'none'",           # no <base> can send the page's own addresses elsewhere
    "form-action 'none'",        # no form is sent anywhere
    "frame-ancestors 'none'",    # no page may frame this one
))
SERVER = b"premarket-desk"
# Practice's rules, as an ASGI server takes a header (its name in small letters, both in bytes), then the App's own.
RULES = (*((name.lower().encode("ascii"), value.encode("ascii")) for name, value in ANSWER_RULES),
         (b"content-security-policy", CSP.encode("ascii")), (b"server", SERVER), (b"connection", b"close"))
RULE_NAMES = frozenset(name for name, _ in RULES)
NEVER_SENT = b"access-control-"


def with_rules(headers: list[tuple[bytes, bytes]]) -> list[tuple[bytes, bytes]]:
    """An answer's headers with the wall's rules in place of any of the same name, and nothing that grants another site anything."""
    kept = [(name, value) for name, value in headers if name.lower() not in RULE_NAMES and not name.lower().startswith(NEVER_SENT)]
    return kept + list(RULES)


def first_values(query: str) -> str:
    """The query with only the first value of each field, as the engine's server reads it: a field named twice counts once."""
    return urlencode([(key, values[0]) for key, values in parse_qs(query, keep_blank_values=True).items()])


class Body:
    """The request body as it is read, and the rest of it, read before the answer when nobody wanted it."""

    def __init__(self, receive: Receive) -> None:
        self._receive = receive
        self.finished = False

    async def receive(self) -> Message:
        """The next part of the body as the App reads it, noting when it is the last one, or the client has gone."""
        message = await self._receive()
        if message["type"] == "http.disconnect" or not message.get("more_body", False):
            self.finished = True
        return message

    async def drain(self) -> None:
        """Read what is left of the body, up to MAX_BODY, and drop it: closing a connection with a body unread would reset it before the
        client had read the answer. The parser's clock (desk/core/protocol.py) ends a wait for a body that never comes."""
        read = 0
        while not self.finished and read < MAX_BODY:
            read += len((await self.receive()).get("body", b""))


class Answer:
    """The answer as it is sent: the wall's rules go on its headers, and a body nobody read is read first."""

    def __init__(self, send: Send, body: Body) -> None:
        self._send = send
        self._body = body
        self.started = False

    async def send(self, message: Message) -> None:
        """A part of the answer, sent on. Its head first waits for the body nobody read, and goes out with the wall's rules."""
        if message["type"] == "http.response.start":
            if not self._body.finished:
                await self._body.drain()
            message = {**message, "headers": with_rules(list(message.get("headers", [])))}
            self.started = True
        await self._send(message)


class Wall:
    """The wall as ASGI middleware, installed by create_app around the App's routes. It reads the context of the App it guards from
    `scope["app"].state.context`."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":       # the lifespan: there is no one to check
            await self.app(scope, receive, send)
            return
        context: DeskContext = scope["app"].state.context
        body = Body(receive)
        answer = Answer(send, body)
        try:
            await self.route(context, scope, body.receive, answer.send)
        except ApiError as error:
            await self.refuse(context, error, scope, body.receive, answer.send)
        except ClientDisconnect:       # the client went away before its body was whole: nobody is left to answer, and it is no bug
            return
        # A bug anywhere behind the wall: its traceback goes to the terminal in one write (so a line of another request never lands
        # inside it) and the page gets the plain 500, never a stack trace or a path.
        except Exception:
            sys.stderr.write(traceback.format_exc())
            if answer.started:
                raise
            await self.refuse(context, internal(), scope, body.receive, answer.send)

    async def route(self, context: DeskContext, scope: Scope, receive: Receive, send: Send) -> None:
        """Steps 1 to 4 above: the Host, the path, then the page or its files for a path outside /api, and FastAPI for one in it, with
        the address as it was sent and the first value of each field."""
        check_host(Headers(scope=scope).get("host"), context.hosts, context.port)
        path = scope.get("raw_path", scope["path"].encode("utf-8")).decode("latin-1").partition("#")[0]
        if not path.startswith("/"):
            raise bad_request()
        if not (path == "/api" or path.startswith("/api/")):
            response = await page_answer(context, scope["method"], path)
            await response(scope, receive, send)
            return
        query = scope.get("query_string", b"").decode("latin-1").partition("#")[0]
        await self.app({**scope, "path": path, "query_string": first_values(query).encode("ascii")}, receive, send)

    @staticmethod
    async def refuse(context: DeskContext, error: ApiError, scope: Scope, receive: Receive, send: Send) -> None:
        """Count the refusal on the desk log, as the wall counts each it gives, and answer it in the one refusal shape."""
        await anyio.to_thread.run_sync(count_at_the_wall, context, error.code)
        await refusal(context, error)(scope, receive, send)
