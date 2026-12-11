"""The local web app: `python3 -m premarket app`.

A small server on 127.0.0.1 that serves the screens in practice-web/dist/ and a JSON API over the engine, the
days, the runs and the person's own Claude Code. Python standard library only. docs/app.md is the page for engineers."""
from __future__ import annotations

import errno
import os
import signal
import socket
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PORT = 8765
FALLBACK_COUNT = 20   # how many ports after the default the app tries when it was not told a port: 8766 to 8785


def fallback_ports(port=None, default=DEFAULT_PORT, count=FALLBACK_COUNT):
    """The ports tried, in order, after the default one (or the one given) is taken. `default` and `count` are the program's own."""
    first = (default if port is None else port) + 1
    return range(first, min(first + count, 65536))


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
    """A server that is bound and ready: .url, .app, .start() in a thread, .stop(). `daemon_thread` says whether the serving thread
    may be left behind when the program ends: the workshop app's may, a program that writes files sets it False."""

    daemon_thread = True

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
                                        name="premarket-server", daemon=self.daemon_thread)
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
        """Stop the app first, so the agent and the terminal it started are ended before the socket is closed, and close the server
        whatever happened to the app."""
        try:
            self.app.stop()
        finally:
            self.close_server()

    def close_server(self):
        """Stop serving, close the socket and wait for the serving thread."""
        if self._serving:   # shutdown() waits for a serve loop that was never started, and would wait for ever
            self.server.shutdown()
        self.server.server_close()
        if self._thread is not None:
            self._thread.join(5)


def create_server(root, port=0, claude=None, interval=0.5):
    """Bind 127.0.0.1:port for the repo at `root` and return it, ready to start. port=0 picks a free port.
    Raises OSError when the port cannot be used."""
    from premarket.practice.app import App
    from premarket.practice.handler import AppServer
    app = App(root, claude=claude, interval=interval)
    server = AppServer(app, port)
    return Running(server, app)


def stop_on_signal(number, frame):
    raise KeyboardInterrupt


STOP_SIGNALS = ("SIGINT", "SIGTERM")


def stop_when_told(names=STOP_SIGNALS):
    """Ctrl+C and a plain `kill` both end the app the same clean way, so Claude Code is not left running behind it.
    A shell that starts a program in the background can leave Ctrl+C switched off: switch it on again. A program that keeps something
    on disk (the dashboard's sandbox copy) also names SIGHUP: the terminal it runs in was closed."""
    for name in names:
        number = getattr(signal, name, None)
        if number is not None:
            try:
                signal.signal(number, stop_on_signal)
            except (ValueError, OSError):
                pass   # not the main thread, or not allowed here


def address_of(port, host="localhost"):
    """What a person types in the browser. The server itself is bound to 127.0.0.1 only. The workshop app has always printed
    `localhost`; a program that names its own host (the dashboard says 127.0.0.1) passes it."""
    return "http://%s:%d" % (host, port)


@dataclass(frozen=True)
class Program:
    """A local web program of this repo: what it calls itself, the line it prints, and the ports it tries."""

    name: str
    title: str
    default_port: int
    fallback_count: int
    host: str = "localhost"


APP_TITLE = "Pre-market agent app"
PORT_IN_USE = (errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", -1))


def ports_to_try(program, port):
    """The ports a program tries: the one it was told, alone, or its default and then the ports after it."""
    if port is not None:
        return [port]
    return [program.default_port] + list(fallback_ports(program.default_port, program.default_port, program.fallback_count))


def open_on_free_port(create, program, port):
    """(running server, 0), or (None, the exit code) after saying on stderr why there is none.

    `create(port)` makes the server and raises OSError when it cannot be opened there. A port that was asked for is the only one
    tried. Without one, the default is tried and then the ports after it, each once, and the program says which port it is on."""
    first = program.default_port if port is None else port
    if not 0 <= first <= 65535:
        print("The port must be a number from 0 to 65535.", file=sys.stderr)
        return None, 2
    ports = ports_to_try(program, port)
    for number in ports:
        try:
            running = create(number)
        except OSError as problem:
            if problem.errno not in PORT_IN_USE:
                print("The %s could not open port %d: %s." % (program.name, number, problem.strerror or "unknown reason"), file=sys.stderr)
                return None, 1
            continue
        if port is None and first > 0 and running.app.port != first:      # port 0 is "any free one": it is never busy
            print("Port %d is busy, so the %s is on %s" % (first, program.name, address_of(running.app.port, program.host)),
                  file=sys.stderr, flush=True)
        return running, 0
    if len(ports) == 1:
        message = "Port %d is already in use." % first
    else:
        message = "Ports %d to %d are all in use." % (ports[0], ports[-1])
    print("%s Close the other program, or pick another port with --port." % message, file=sys.stderr)
    return None, 1


def serve_until_stopped(running, title, no_open, host="localhost", signals=STOP_SIGNALS):
    """Say where the program is, open the browser unless told not to, and serve until Ctrl+C or a kill. Then stop it, which closes
    its socket and ends its thread. Answers the exit code, 0."""
    stop_when_told(signals)
    try:
        address = address_of(running.app.port, host)
        print("%s: %s (press Ctrl+C to stop)" % (title, address), flush=True)
        if not no_open:
            try:
                import webbrowser
                webbrowser.open(address)
            except Exception:   # noqa: BLE001 - no browser is not a reason to stop
                pass
        running.serve()
    finally:
        running.stop()
    return 0


def command_app(args):
    root = Path(args.root).resolve()
    problem = root_problem(root)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    program = Program("app", APP_TITLE, DEFAULT_PORT, FALLBACK_COUNT)   # the ports as they are now: a launcher may have set them
    running, code = open_on_free_port(lambda number: create_server(root, number), program, getattr(args, "port", None))
    if running is None:
        return code
    return serve_until_stopped(running, program.title, args.no_open)
