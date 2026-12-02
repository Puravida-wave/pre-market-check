"""The HTTP side: who may ask, and how the answer is sent.

Every request passes the Host check. Anything that changes something also passes the token, the content type and
the Origin check, in that order of cheapness. No CORS header is ever sent, so a page on another site cannot read an
answer, and a request with a JSON content type cannot be made by a page on another site without a CORS preflight,
which this server refuses by never answering it."""
from __future__ import annotations

import hmac
import json
import os
import queue
import socket
import socketserver
import sys
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote

from premarket.server import routes, static
from premarket.server.common import ApiError, to_json

MAX_BODY = 1024 * 1024
KEEP_ALIVE_EVERY = 15.0
SAFE_METHODS = ("GET", "HEAD")
AS_IT_IS = ("terminal",)   # events that carry what the person's own shell printed. The scrubber must not change a byte of it.


class Handler(BaseHTTPRequestHandler):
    server_version = "premarket-app"
    protocol_version = "HTTP/1.0"   # one request per connection: no state to get wrong
    timeout = 30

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

    # ---- one request -----------------------------------------------------------------------------------
    def handle_request(self, method):
        declared = (self.headers.get("Content-Length") or "").strip()
        self._unread = min(int(declared), MAX_BODY) if declared.isdigit() else 0
        try:
            try:
                self.route(method)
            except ApiError as refusal:
                self.send_json(refusal.status, {"error": {"code": refusal.code, "message": refusal.message}})
            except (BrokenPipeError, ConnectionError, socket.timeout):
                return
            except Exception:   # noqa: BLE001 - never a stack trace on the screen: it goes to the terminal
                traceback.print_exc(file=sys.stderr)
                self.send_json(500, {"error": {"code": "internal", "message": "The app hit a problem it did not "
                                        "expect. The terminal where it runs has the details."}})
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
            raise ApiError(400, "bad_request", "The request address is not one this server understands.")
        # Not urlsplit: it reads //name/x as a host name and drops the name.
        path, _, rest = self.path.partition("?")
        query_text = rest.partition("#")[0]
        path = path.partition("#")[0]
        if not (path == "/api" or path.startswith("/api/")):
            return self.serve_page(method, path)
        found, params = routes.find(method, path)
        if found is None:
            if params:
                raise ApiError(405, "method_not_allowed", "This address does not answer to %s." % method)
            raise ApiError(404, "not_found", "There is nothing at this address.")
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
        self.send_json(found["status"], payload, found["scrub"])

    # ---- who may ask -----------------------------------------------------------------------------------
    def check_host(self):
        """Only this server's own address. A page on another site that was tricked onto this address by DNS
        carries that other site's name in Host, and is refused here."""
        host = (self.headers.get("Host") or "").strip().lower()
        if host not in self.app.hosts:
            raise ApiError(403, "bad_host", "This address is not allowed. Open http://127.0.0.1:%d instead." % self.app.port)

    def check_origin(self):
        origin = self.headers.get("Origin")
        if origin is not None and origin.strip().lower() not in self.app.origins:
            raise ApiError(403, "bad_origin", "This request came from another site, so it was refused.")
        if (self.headers.get("Sec-Fetch-Site") or "").strip().lower() == "cross-site":
            raise ApiError(403, "bad_origin", "This request came from another site, so it was refused.")

    def check_write(self):
        self.check_origin()
        supplied = (self.headers.get("X-App-Token") or "").encode("utf-8")
        if not supplied or not hmac.compare_digest(supplied, self.app.token.encode("utf-8")):
            raise ApiError(403, "bad_token", "This request has no valid session token. Reload the page and try again.")
        media = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if media != "application/json":
            raise ApiError(400, "bad_content_type", "Send the request as application/json.")

    def read_body(self):
        if self.headers.get("Transfer-Encoding"):
            raise ApiError(400, "bad_body", "Send the request body with a Content-Length.")
        raw = self.headers.get("Content-Length")
        try:
            length = int(raw) if raw not in (None, "") else 0
        except ValueError:
            raise ApiError(400, "bad_body", "The Content-Length is not a number.")
        if length < 0 or length > MAX_BODY:
            raise ApiError(400, "body_too_big", "The request is too big.")
        if length == 0:
            return None
        data = self.rfile.read(length)
        self._unread = 0
        try:
            return json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise ApiError(400, "bad_json", "The request body is not valid JSON.")

    # ---- the answers -----------------------------------------------------------------------------------
    def send_headers(self, status, content_type, length, page=False):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        if page:
            self.send_header("Content-Security-Policy", static.CSP)
        self.end_headers()

    def finish_unread(self):
        """Read what the client sent but nobody wanted, so closing the connection does not reset it before the
        client has read the answer."""
        if self._unread:
            try:
                self.rfile.read(min(self._unread, MAX_BODY))
            except OSError:
                pass
            self._unread = 0

    def send_json(self, status, payload, scrub=True):
        text = to_json(payload)
        body = (self.app.scrub(text) if scrub else text).encode("utf-8")
        self.send_headers(status, "application/json; charset=utf-8", len(body))
        if self.command != "HEAD":
            self.wfile.write(body)

    def serve_page(self, method, path):
        if method not in SAFE_METHODS:
            raise ApiError(405, "method_not_allowed", "This address does not answer to %s." % method)
        status, content_type, body, page = static.answer(self.app, path)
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
