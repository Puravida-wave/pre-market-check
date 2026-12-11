"""What the page's tests (tests/page/) share: a page read as its tags, and a request sent to the App byte for byte as it is written."""
from __future__ import annotations

from html.parser import HTMLParser
from urllib.parse import unquote

import anyio
import httpx
from desk_support import OWN, PORT
from starlette.types import ASGIApp, Message, Scope

Tag = tuple[str, dict[str, str | None]]
"""One tag of a page: its name and {attribute: value}."""

CLIENT = ("127.0.0.1", 50000)            # where a request sent as it is written comes from: a port of this machine


class Markup(HTMLParser):
    """The tags of a page, read once: (tag, {attribute: value}) for each, and the text that stands inside a script or a style."""

    def __init__(self, html: str) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[Tag] = []
        self.inline: list[tuple[str, str]] = []
        self._inside: str | None = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        """Keep the tag, and note whether the text after it is a script's or a style's."""
        self.tags.append((tag, dict(attrs)))
        self._inside = tag if tag in ("script", "style") else None

    def handle_endtag(self, _tag: str) -> None:
        """Whatever tag closes, the text after it is no script's or style's."""
        self._inside = None

    def handle_data(self, data: str) -> None:
        """Keep the text written into a script or a style, its first 80 letters."""
        if self._inside and data.strip():
            self.inline.append((self._inside, data.strip()[:80]))

    def meta_named(self, name: str) -> list[dict[str, str | None]]:
        """The attributes of every <meta> tag of this name, in the order of the page."""
        return [attributes for tag, attributes in self.tags if tag == "meta" and attributes.get("name") == name]


def asked_as_written(app: ASGIApp, path: str) -> httpx.Response:
    """The App's answer to a GET of `path` sent byte for byte, as a script could send it, in-process: the test client cannot, because httpx
    takes each `.` and `..` out of a path before it sends it (tests/page/test_built_page.py
    `test_a_path_is_sent_to_the_app_as_it_is_written` shows it)."""
    scope: Scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http",
                    "path": unquote(path), "raw_path": path.encode("ascii"), "root_path": "", "query_string": b"",
                    "headers": [(b"host", OWN.encode("ascii"))], "client": CLIENT, "server": ("127.0.0.1", PORT)}
    sent: list[Message] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        sent.append(message)

    anyio.run(app, scope, receive, send)
    start = next(message for message in sent if message["type"] == "http.response.start")
    body = b"".join(message.get("body", b"") for message in sent if message["type"] == "http.response.body")
    headers = [(name.decode("latin-1"), value.decode("latin-1")) for name, value in start.get("headers", [])]
    return httpx.Response(start["status"], headers=headers, content=body)
