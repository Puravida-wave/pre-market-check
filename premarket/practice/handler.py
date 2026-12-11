"""The HTTP side: who may ask, and how the answer is sent.

Every request passes the Host check. Anything that changes something also passes the Origin check, the token and
the content type, in that order of cheapness. The rules and the words of each refusal are the wall's
(premarket/practice/wall.py), which the desk App stands behind too. No CORS header is ever sent, so a page on another
site cannot read an answer, and a request with a JSON content type cannot be made by a page on another site without a
CORS preflight, which this server refuses by never answering it."""
from __future__ import annotations

import os
import queue
import socket
import socketserver
import sys
import time
import traceback
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote

from premarket.practice import routes, static, wall
from premarket.practice.common import ApiError, to_json

KEEP_ALIVE_EVERY = 15.0
SAFE_METHODS = ("GET", "HEAD")
AS_IT_IS = ("terminal",)   # events that carry what the person's own shell printed. The scrubber must not change a byte of it.


class Handler(BaseHTTPRequestHandler):
    server_version = "premarket-app"
    protocol_version = "HTTP/1.0"   # one request per connection: no state to get wrong
    timeout = 30
    table = routes.ROUTES           # the endpoints this server answers: the dashboard's server names its own
    not_built = static.NOT_BUILT    # the page it shows while the screens have not been built

    def version_string(self):
        return self.server_version

    # ---- quiet by default ------------------------------------------------------------------------------
    def log_message(self, format, *args):  # noqa: A002
        pass

    # ---- the methods -----------------------------------------------------------------------------------
    def do_GET(self):
        self.handle_request("GET")

    def do_HEAD(self):
        self.handle_request("HEAD")

    def do_POST(self):
        self.handle_request("POST")

    def do_PUT(self):
        self.handle_request("PUT")

    def do_DELETE(self):
        self.handle_request("DELETE")

    def do_OPTIONS(self):
        self.handle_request("OPTIONS")

    def do_PATCH(self):
        self.handle_request("PATCH")

    def send_error(self, code, message=None, explain=None):
        """The standard library calls this for a method it finds no `do_` function for (TRACE, CONNECT, one nobody has heard of). Such a
        method is asked like the ones above: the wall checks the Host, and the answer is this server's own 405 in JSON, never the
        standard library's page. Any other error it found, such as a request line it could not read, keeps its own answer."""
        if code == HTTPStatus.NOT_IMPLEMENTED and self.command:
            self.handle_request(self.command)
            return
        super().send_error(code, message, explain)

    # ---- one request -----------------------------------------------------------------------------------
    def handle_request(self, method):
        declared = (self.headers.get("Content-Length") or "").strip()
        self._unread = min(int(declared), wall.MAX_BODY) if declared.isdigit() else 0
        try:
            try:
                self.route(method)
            except ApiError as refusal:
                self.send_refusal(refusal)
            except (BrokenPipeError, ConnectionError, socket.timeout):
                return
            except Exception:   # noqa: BLE001 - never a stack trace on the screen: it goes to the terminal
                sys.stderr.write(traceback.format_exc())   # one write: a line of another request never lands inside it
                self.send_refusal(wall.internal())
            self.wfile.flush()
            self.finish_unread()
        except (OSError, ValueError):
            return   # the page went away before the answer was written

    @property
    def app(self):
        return self.server.app

    def route(self, method):
        self.check_host()
        if not self.path.startswith("/"):
            raise wall.bad_request()
        # Not urlsplit: it reads //name/x as a host name and drops the name.
        path, _, rest = self.path.partition("?")
        query_text = rest.partition("#")[0]
        path = path.partition("#")[0]
        if not (path == "/api" or path.startswith("/api/")):
            return self.serve_page(method, path)
        found, params = routes.find(method, path, self.table)
        if found is None:
            if params:
                raise wall.method_not_allowed(method)
            raise wall.not_found()
        self.body = None
        if method not in SAFE_METHODS:
            self.check_write()
            self.body = self.read_body()
        elif found["kind"] == "session":
            self.check_origin()
        query = {key: values[0] for key, values in parse_qs(query_text, keep_blank_values=True).items()}
        request = routes.Request(method, path, {key: unquote(value) for key, value in params.items()}, query, self.body)
        if found["kind"] == "stream":
            return self.stream_events()
        payload = found["function"](self.app, request)
        if found["kind"] == "download":
            return self.send_download(found["status"], payload)
        self.send_json(found["status"], payload, found["scrub"])

    # ---- who may ask -----------------------------------------------------------------------------------
    def check_host(self):
        """Only this server's own address (the wall's check_host)."""
        wall.check_host(self.headers.get("Host"), self.app.hosts, self.app.port)

    def check_origin(self):
        """No page of another site (the wall's check_origin, with Practice's rule: of what a browser says of the page, only
        cross-site is refused)."""
        wall.check_origin(self.headers.get("Origin"), self.headers.get("Sec-Fetch-Site"), self.app.origins)

    def check_write(self):
        self.check_origin()
        wall.check_token(self.headers.get(wall.TOKEN_HEADER), self.app.token)
        wall.check_content_type(self.headers.get("Content-Type"))

    def read_body(self):
        """The JSON a change sent, or None when it sent no body. Its Content-Length is read as int() reads it."""
        length = wall.body_length(self.headers.get("Transfer-Encoding"), self.headers.get("Content-Length"))
        if length == 0:
            return None
        data = self.rfile.read(length)
        self._unread = 0
        return wall.json_body(data)

    # ---- the answers -----------------------------------------------------------------------------------
    def send_headers(self, status, content_type, length, page=False, disposition=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        if disposition is not None:
            self.send_header("Content-Disposition", disposition)
        for name, value in wall.ANSWER_RULES:
            self.send_header(name, value)
        if page:
            self.send_header("Content-Security-Policy", static.CSP)
        self.end_headers()

    def finish_unread(self):
        """Read what the client sent but nobody wanted, so closing the connection does not reset it before the
        client has read the answer."""
        if self._unread:
            try:
                self.rfile.read(min(self._unread, wall.MAX_BODY))
            except OSError:
                pass
            self._unread = 0

    def send_download(self, status, payload):
        """A file to save rather than show: payload is {"name": its file name, "type": its media type, "text": what it holds}. The text
        is scrubbed of this machine like every answer, and the browser is told to save it under that name."""
        body = self.app.scrub(payload["text"]).encode("utf-8")
        self.send_headers(status, "%s; charset=utf-8" % payload["type"], len(body),
                          disposition='attachment; filename="%s"' % payload["name"])
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, status, payload, scrub=True):
        text = to_json(payload)
        body = (self.app.scrub(text) if scrub else text).encode("utf-8")
        self.send_headers(status, "application/json; charset=utf-8", len(body))
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_refusal(self, refusal):
        """A refusal, in the one refusal shape: {"error": {"code", "message"}}."""
        self.send_json(refusal.status, {"error": {"code": refusal.code, "message": refusal.message}})

    def serve_page(self, method, path):
        if method not in SAFE_METHODS:
            raise wall.method_not_allowed(method)
        status, content_type, body, page = static.answer(self.app, path, self.not_built)
        self.send_headers(status, content_type, len(body), page)
        if method != "HEAD":
            self.wfile.write(body)

    # ---- the live stream -------------------------------------------------------------------------------
    def send_event(self, name, data, event_id=None):
        text = to_json(data) if name in AS_IT_IS else self.app.scrub(to_json(data))
        head = "id: %s\n" % event_id if event_id is not None else ""
        self.wfile.write(("%sevent: %s\ndata: %s\n\n" % (head, name, text)).encode("utf-8"))
        self.wfile.flush()

    def stream_events(self):
        """Server-Sent Events: change, activity, agent, terminal and reset. A comment line every 15 seconds keeps the line open."""
        app = self.app
        subscriber = app.bus.subscribe()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(b"retry: 3000\n\n")
            sent = 0
            last_id = self.headers.get("Last-Event-ID")
            if last_id and last_id.strip().isdigit():
                for event in app.store.since(int(last_id) + 1)[0]:   # what a page missed while it was reconnecting
                    self.send_event("activity", event, event["seq"])
                    sent = event["seq"]
            self.send_event("agent", app.agent.status())
            quiet_since = time.monotonic()
            while not app.closing.is_set() and not subscriber.closed:
                try:
                    name, data, event_id = subscriber.messages.get(timeout=1.0)
                except queue.Empty:
                    if time.monotonic() - quiet_since >= KEEP_ALIVE_EVERY:
                        self.wfile.write(b": still here\n\n")
                        self.wfile.flush()
                        quiet_since = time.monotonic()
                    continue
                if name == "activity" and event_id is not None and event_id <= sent:
                    continue
                self.send_event(name, data, event_id)
                quiet_since = time.monotonic()
        except OSError:
            pass
        finally:
            app.bus.unsubscribe(subscriber)


class AppServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 32

    def __init__(self, app, port, handler=Handler):
        self.allow_reuse_address = os.name != "nt"   # on Windows it would let a second server take the same port
        super().__init__(("127.0.0.1", port), handler)
        self.app = app
        app.bind(self.server_address[1])

    def server_bind(self):
        # HTTPServer looks up the host name here, and on a box without DNS that can take many seconds.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]

    def handle_error(self, request, client_address):
        problem = sys.exc_info()[1]
        if isinstance(problem, (ConnectionError, socket.timeout, BrokenPipeError)):
            return   # a page that closed before the answer: not worth a line
        super().handle_error(request, client_address)
