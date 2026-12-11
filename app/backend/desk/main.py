"""The App's command: `python3 -m desk` starts it on 127.0.0.1 and serves until Ctrl+C, a plain kill or a closed terminal. With
`--with-practice`, Practice (the workshop app) starts beside it in the same process, each on its own port with its own token and its own
wall; the App's address is the page that asks where a person wants to work, and both stop together.

    python3 -m desk [--real] [--day D] [--port N] [--no-open] [--root .] [--with-practice]

From the repo root, `python3 -m premarket dashboard` and `python3 -m premarket start` (`./pm dashboard`, `./pm start`) start this command
as a process of its own (premarket/cli/cli.py), so the engine never imports the App. The ports: 8800, or the next free one up to 8820; a
port
that was asked for is the only one tried. The line it prints, the sentence and the exit code when it cannot start, and the ports are
Practice's own launcher's (premarket/practice). The sandbox's copy is made once a port is bound, and removed when the App stops on SIGINT,
SIGTERM or SIGHUP. A kill -9 cannot be caught: its copy then stays in the temp folder ($TMPDIR/premarket_dashboard_<random>/) until a
person deletes it or the system empties its temp folder."""
from __future__ import annotations

import argparse
import os
import signal
import socket
import sys
from collections.abc import AsyncIterator, Callable, Sequence
from contextlib import ExitStack, asynccontextmanager
from functools import partial
from pathlib import Path

import premarket.practice as practice_server
import uvicorn
from anyio import to_thread
from fastapi import FastAPI
from premarket.practice import Program, create_server, open_on_free_port, root_problem, serve_until_stopped, stop_when_told
from premarket.practice.places import APP, PRACTICE, Places

from desk.api import api
from desk.core.answers import scrubbed_json
from desk.core.context import DeskApp, DeskContext, Options, open_context
from desk.core.errors import install_refusals
from desk.core.protocol import WallH11Protocol
from desk.core.wall import Wall
from desk.settings import DEFAULT_PORT, FALLBACK_COUNT, HOST, REAL, SANDBOX, Settings
from desk.sources.processes import Processes
from desk.sources.sandbox import SandboxError
from desk.sources.start import StartRefusedError

TITLE = "Pre-market desk"
VERSION = "0.1.0"
BACKLOG = 32                                  # connections the listening socket holds while they wait to be taken
STOP_ON = ("SIGINT", "SIGTERM", "SIGHUP")     # Ctrl+C, a plain kill and a closed terminal all take the sandbox copy away
ALONE = "Pre-market desk dashboard (%s)"      # the title of the line the App prints, by its mode
BESIDE_PRACTICE = "Pre-market desk (%s)"      # the same with Practice beside it: the address is the page that asks where to work


def create_app(settings: Settings, context: DeskContext | None = None) -> FastAPI:
    """The App for one launch, behind the wall. Given no context, it opens one (open_context) and stops it when its lifespan ends; a context
    that is given stays the caller's to stop, but the processes the App started stop with the App all the same, and what the wall counted
    and has not yet said is written to the desk log first. No API document is served: `python3 -m desk.openapi` writes it."""
    owned = context is None
    shared = open_context(settings) if context is None else context

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            try:          # no request is under way now: what the wall counted is written while the copy is still there
                await to_thread.run_sync(say_what_the_wall_counted, shared)
            finally:      # a run of the agents, a recheck, the scheduler, a line of the Terminal: each stopped as Ctrl+C stops it
                await to_thread.run_sync(shared.stop if owned else shared.processes.stop_all)

    app = FastAPI(title=TITLE, version=VERSION, lifespan=lifespan, redirect_slashes=False, openapi_url=None, docs_url=None,
                  redoc_url=None, default_response_class=scrubbed_json(shared.scrub))
    app.state.settings = settings
    app.state.context = shared
    install_refusals(app)
    app.include_router(api)
    app.add_middleware(Wall)
    return app


def say_what_the_wall_counted(context: DeskContext) -> None:
    """Write the desk log's line for each kind of refusal the wall counted since its last line (desk/sources/desk_log.py), as the App
    stops. It writes in the copy, so it holds the copy as a reading, as the wall's own count does (desk/core/refusals.py)."""
    with context.guard.reading():
        context.log.say_what_was_counted()


def listening_socket(port: int) -> socket.socket:
    """A socket listening on 127.0.0.1 only, at `port` (0: any free one). OSError when the port is taken."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name != "nt":           # on Windows it would let a second server take the same port
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind((HOST, port))
        sock.listen(BACKLOG)
    except OSError:
        sock.close()
        raise
    return sock


class DeskServer(uvicorn.Server):
    """uvicorn that stops what the App started before it waits for the requests under way. A request can wait on a process (a line of
    the Terminal may run ten minutes): stopped first, the process ends, the request is answered, and Ctrl+C never hangs. From then on the
    App starts nothing (Processes.close): a request that was about to start a process is refused, one whose process was being started has
    it stopped with the rest, so none is left for a request to wait on."""

    def __init__(self, config: uvicorn.Config, processes: Processes) -> None:
        super().__init__(config)
        self._processes = processes

    async def shutdown(self, sockets: list[socket.socket] | None = None) -> None:
        """Stop the App's processes and start no more, then uvicorn's own shutdown: it stops taking requests and waits for the ones under
        way."""
        await to_thread.run_sync(self._processes.close)
        await super().shutdown(sockets)


def server_of(app: FastAPI) -> DeskServer:
    """uvicorn with the App's parser, the lifespan, no websocket, no Server header of its own (the wall sends one) and no access log,
    stopping the processes of the App's context (create_app) first when it shuts down. The parser holds the time a request is given and
    how many connections the App takes at once (desk/core/protocol.py), so uvicorn's own `limit_concurrency` stays unset."""
    context: DeskContext = app.state.context
    return DeskServer(uvicorn.Config(app, http=WallH11Protocol, ws="none", lifespan="on", server_header=False, access_log=False,
                                     log_level="warning"), context.processes)


class Serving:
    """The App bound to its port and ready, in the shape Practice's launcher drives (premarket/practice: open_on_free_port reads
    `.app.port`,
    serve_until_stopped calls `.serve()` and then `.stop()`)."""

    def __init__(self, sock: socket.socket, context: DeskApp, server: uvicorn.Server) -> None:
        self.app = context
        self._sock = sock
        self._server = server

    def serve(self) -> None:
        """Serve until a stop signal. Ctrl+C, a plain kill and a closed terminal each end it gracefully: uvicorn stops taking requests and
        finishes the ones under way, and then the App stops."""
        for name in STOP_ON:
            number = getattr(signal, name, None)        # Windows has no SIGHUP
            if number is not None:
                signal.signal(number, self._server.handle_exit)
        self._server.run(sockets=[self._sock])

    def stop(self) -> None:
        """Stop what the App started, remove the sandbox's copy and close the socket. Doing it twice is harmless."""
        self.app.stop()
        self._sock.close()


def serving_on(port: int, root: Path, mode: str, day: str | None, options: Options | None = None) -> Serving:
    """The App bound to a port: the socket first (OSError when the port is taken, so the next one is tried), then the launch's context."""
    sock = listening_socket(port)
    with ExitStack() as undo:
        undo.callback(sock.close)
        settings = Settings(root=root, mode=mode, port=sock.getsockname()[1], day=day)
        context = open_context(settings, options)
        undo.callback(context.stop)
        server = server_of(create_app(settings, context))
        undo.pop_all()
    return Serving(sock, context, server)


def program_of(mode: str, title: str = ALONE, default_port: int = DEFAULT_PORT, fallback_count: int = FALLBACK_COUNT) -> Program:
    """The App as a local web program: the title of its line for the mode, its address and the ports it tries."""
    return Program("dashboard", title % mode, default_port, fallback_count, HOST)


def practice_program() -> Program:
    """Practice beside the App: the ports it tries as they are now (a launcher may have set them), and the address it prints."""
    return Program("practice app", practice_server.APP_TITLE, practice_server.DEFAULT_PORT, practice_server.FALLBACK_COUNT, HOST)


def practice_port(asked: int | None) -> int | None:
    """The port Practice is asked for. `--port` is the App's, the page a person opens: Practice keeps its own ports (8765, or the next
    free one). Only `--port 0`, any free port, is for both."""
    return 0 if asked == 0 else None


def practice_beside(desk: Serving, root: Path, asked: int | None, stops: ExitStack) -> int:
    """Open Practice, put its stop on `stops` at once, tell each server about the other, start Practice in a thread and say its address.
    0, or the exit code after one sentence on stderr when Practice finds no port."""
    practice, code = open_on_free_port(partial(create_server, root), practice_program(), practice_port(asked))
    if practice is None:
        return code
    stops.callback(practice.stop)
    Places({PRACTICE: practice.app, APP: desk.app}).share()
    practice.start()
    print(f"Practice: {practice.url}", flush=True)
    return 0


def launch(start: Callable[[int], Serving], args: argparse.Namespace, program: Program, root: Path) -> int:
    """Open the App (and Practice beside it when asked) and serve until a person stops the program. Everything that is opened is put on
    a stack of stops at once, so whatever fails after it, it is stopped, and one stop that fails does not keep the others from running."""
    with ExitStack() as stops:
        desk, code = open_on_free_port(start, program, args.port)
        if desk is None:
            return code
        stops.callback(desk.stop)
        if args.with_practice and (code := practice_beside(desk, root, args.port, stops)):
            return code
        return serve_until_stopped(desk, program.title, args.no_open, program.host, STOP_ON)


def parser() -> argparse.ArgumentParser:
    """The words `python3 -m desk` takes: the mode, the day, the port, the browser, the repo folder and Practice beside it."""
    found = argparse.ArgumentParser(prog="desk", allow_abbrev=False, description="Start the desk App on 127.0.0.1.")
    found.add_argument("--real", action="store_true",
                       help="show the repo's own record, and write what a person decides to it (default: a throwaway copy)")
    found.add_argument("--day", default=None, help="the day it opens on (default: config/dashboard.json, else practice)")
    found.add_argument("--port", type=int, default=None,
                       help="port on 127.0.0.1 (default: 8800, or the next free one up to 8820 when 8800 is taken; 0 picks a free one)")
    found.add_argument("--no-open", action="store_true", help="do not open a browser")
    found.add_argument("--root", default=".", help="the repo folder (default: the current folder)")
    found.add_argument("--with-practice", action="store_true",
                       help="start Practice beside it, and open the page that asks where you want to work")
    return found


def serve(argv: Sequence[str] | None = None, program: Program | None = None, options: Options | None = None) -> int:
    """Start the App and serve until stopped. The exit code: 0 when it ran and was stopped, else 1 or 2 with one sentence on stderr that
    says why nothing was started. `program` is the ports it tries, for a caller that wants others than 8800; `options` what a launch may
    change that is not the data (a test's stand-in runner)."""
    args = parser().parse_args(argv)
    root = Path(args.root).resolve()
    problem = root_problem(root)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    mode = REAL if args.real else SANDBOX
    program = program or program_of(mode, BESIDE_PRACTICE if args.with_practice else ALONE)
    stop_when_told(STOP_ON)       # from here a Ctrl+C, a kill or a closed terminal ends the start-up too, and what is open is stopped
    try:
        return launch(partial(serving_on, root=root, mode=mode, day=args.day, options=options), args, program, root)
    except (StartRefusedError, SandboxError) as refusal:
        print(str(refusal), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 0


def main() -> int:
    """`python3 -m desk`: serve with the words it was started with, and give the exit code."""
    return serve()
