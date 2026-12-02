"""The local web app: `python3 -m premarket app`.

A small server on 127.0.0.1 that serves the screens in premarket/webapp/dist/ and a JSON API over the engine, the
days, the runs and the person's own Claude Code. Python standard library only. docs/app.md is the page for engineers."""
from __future__ import annotations

import errno
import os
import signal
import socket
import sys
import threading
from pathlib import Path

DEFAULT_PORT = 8765
FALLBACK_COUNT = 20   # how many ports after the default the app tries when it was not told a port: 8766 to 8785


def fallback_ports(port=None):
    """The ports tried, in order, after the default one is taken."""
    first = (DEFAULT_PORT if port is None else port) + 1
    return range(first, min(first + FALLBACK_COUNT, 65536))


def port_is_free(port=DEFAULT_PORT):
    """True when 127.0.0.1:port can be bound right now. It holds nothing open. The ready check asks this."""
    probe = None
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if os.name != "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)   # the rule AppServer binds with
        probe.bind(("127.0.0.1", port))
    except OSError:
        return False
    finally:
        if probe is not None:
            probe.close()
    return True


def root_problem(root):
    """A sentence saying why this folder is not the repo, or None."""
    root = Path(root)
    if not root.is_dir():
        return "The folder %s does not exist." % root.name
    for needed in ("inputs", "workflow.json"):
        if not (root / needed).exists():
            return "This does not look like the pre-market agent folder: %s has no %s." % (root.name or "it", needed)
    return None


class Running:
    """A server that is bound and ready: .url, .app, .start() in a thread, .stop()."""

    def __init__(self, server, app):
        self.server = server
        self.app = app
        self._thread = None
        self._serving = False
        self.url = "http://127.0.0.1:%d" % app.port

    def start(self):
        self.app.start()
        self._serving = True
        self._thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05},
                                        name="premarket-server", daemon=True)
        self._thread.start()
        return self

    def serve(self):
        """Serve in this thread until Ctrl+C or a kill."""
        try:
            self.app.start()
            self._serving = True
            self.server.serve_forever(poll_interval=0.05)
        except KeyboardInterrupt:
            pass
        finally:
            self._serving = False   # the loop is over, or never began: shutdown() would wait for nothing

    def stop(self):
        self.app.stop()
        if self._serving:   # shutdown() waits for a serve loop that was never started, and would wait for ever
            self.server.shutdown()
        self.server.server_close()
        if self._thread is not None:
            self._thread.join(5)


def create_server(root, port=0, claude=None, interval=0.5):
    """Bind 127.0.0.1:port for the repo at `root` and return it, ready to start. port=0 picks a free port.
    Raises OSError when the port cannot be used."""
    from premarket.server.app import App
    from premarket.server.handler import AppServer
    app = App(root, claude=claude, interval=interval)
    server = AppServer(app, port)
    return Running(server, app)


def stop_on_signal(number, frame):
    raise KeyboardInterrupt


def stop_when_told():
    """Ctrl+C and a plain `kill` both end the app the same clean way, so Claude Code is not left running behind it.
    A shell that starts a program in the background can leave Ctrl+C switched off: switch it on again."""
    for name in ("SIGINT", "SIGTERM"):
        number = getattr(signal, name, None)
        if number is not None:
            try:
                signal.signal(number, stop_on_signal)
            except (ValueError, OSError):
                pass   # not the main thread, or not allowed here


def address_of(port):
    """What a person types in the browser. The server itself is bound to 127.0.0.1 only."""
    return "http://localhost:%d" % port


def command_app(args):
    root = Path(args.root).resolve()
    problem = root_problem(root)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    asked = getattr(args, "port", None) is not None   # no --port: the default, and the next free one when it is taken
    first = args.port if asked else DEFAULT_PORT
    if not 0 <= first <= 65535:
        print("The port must be a number from 0 to 65535.", file=sys.stderr)
        return 2
    ports = [first] if asked else [first] + list(fallback_ports(first))
    running = None
    for port in ports:
        try:
            running = create_server(root, port)
            break
        except OSError as problem:
            if problem.errno not in (errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", -1)):
                print("The app could not open port %d: %s." % (port, problem.strerror or "unknown reason"), file=sys.stderr)
                return 1
    if running is None and len(ports) == 1:
        print("Port %d is already in use. Close the other program, or pick another port with --port." % first, file=sys.stderr)
        return 1
    if running is None:
        print("Ports %d to %d are all in use. Close the other program, or pick another port with --port."
              % (ports[0], ports[-1]), file=sys.stderr)
        return 1
    address = address_of(running.app.port)
    if not asked and running.app.port != first:
        print("Port %d is busy, so the app is on %s" % (first, address), file=sys.stderr, flush=True)
    print("Pre-market agent app: %s (press Ctrl+C to stop)" % address, flush=True)
    if not args.no_open:
        try:
            import webbrowser
            webbrowser.open(address)
        except Exception:   # noqa: BLE001 - no browser is not a reason to stop
            pass
    stop_when_told()
    try:
        running.serve()
    finally:
        running.stop()
    return 0
