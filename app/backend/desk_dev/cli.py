"""`python3 -m desk_dev [--real] [--day D]`: start the App's server and the page's dev server together, and stop them together.

It checks first (the App's packages, Node.js, npm, the page's packages, the two ports) and starts nothing when something is missing: each
sentence says the command that puts it right. Then it starts the server with `--no-open` (the address to open is the page's, printed here),
prints every line of both behind [api] or [web], and ends when it is asked to (Ctrl+C, a plain kill, a closed terminal), when one server
ends (the other is stopped, and the exit code is 1), or when the program that started it is gone. Exit codes: 0 stopped, 1 a server ended or
could not start, 2 refused before anything started. Not on Windows: it says so, and starts nothing."""
from __future__ import annotations

import argparse
import contextlib
import os
import signal
import sys
from collections.abc import Callable, Iterator, Sequence
from typing import TextIO

from desk_dev import ports as port_words
from desk_dev.machine import Machine
from desk_dev.preflight import problems
from desk_dev.services import Service, api_service, web_service
from desk_dev.supervise import Output, StopRequest, Supervisor, Timing
from desk_dev.watch import Reloader, folders_to_watch

STOP_ON = ("SIGINT", "SIGTERM", "SIGHUP")           # Ctrl+C, a plain kill and a closed terminal
NOT_ON_WINDOWS = ("`./pm dev` does not run on Windows: it stops its servers with process groups, which Windows does not have, so "
                  "nothing was started. Start the two by hand, each in its own terminal: `python3 -m desk --port 8810 --no-open` from "
                  "the repo folder, and `npm run dev` in app/frontend (app/README.md).")
Serve = Callable[[Sequence[Service], Sequence[str], "Reloader | None"], int]


def parser() -> argparse.ArgumentParser:
    """The words `python3 -m desk_dev` takes: the App's mode and the day it opens on, as `./pm dashboard` takes them."""
    found = argparse.ArgumentParser(prog="desk_dev", allow_abbrev=False,
                                    description="Start the App's server (restarting on a change) and the page's dev server together.")
    found.add_argument("--real", action="store_true",
                       help="show the repo's own record, and write what a person decides to it (default: a throwaway copy)")
    found.add_argument("--day", default=None, help="the day it opens on (default: config/dashboard.json, else practice)")
    return found


def banner(ports: port_words.Ports, real: bool) -> list[str]:
    """What is printed before the servers' own lines: the mode, the address to open, and how to stop."""
    mode = ("REAL: what you decide is written to the repo's own record." if real
            else "Sandbox: it works on a throwaway copy of the data, and nothing you press reaches the repo.")
    return ["Pre-market desk, development servers. " + mode,
            f"  backend  http://127.0.0.1:{ports.api}   restarts when a Python file of app/backend/desk or premarket/ is written",
            f"  page     http://127.0.0.1:{ports.web}   open this one: it sends /api to the backend",
            "Press Ctrl+C to stop both. Each line below starts with [api] (the backend) or [web] (the page server)."]


@contextlib.contextmanager
def stops_asked_by_signals(stop: StopRequest) -> Iterator[None]:
    """For as long as it is in force, Ctrl+C, a plain kill and a closed terminal ask for a stop (they end nothing by themselves): the
    launcher ends its servers first. Whatever the signals were before, a program that left Ctrl+C ignored included, is put back after."""
    before = {}
    for name in STOP_ON:
        number = getattr(signal, name, None)      # Windows has no SIGHUP
        if number is not None:
            before[number] = signal.signal(number, stop.ask)
    try:
        yield
    finally:
        for number, handler in before.items():
            signal.signal(number, handler)


def serve(services: Sequence[Service], lines: Sequence[str], reloader: Reloader | None = None, out: TextIO | None = None,
          err: TextIO | None = None) -> int:
    """Print the banner, start the servers and run them until a stop. The exit code: 0 for a stop that was asked for, else 1 with one
    sentence on stderr that says why."""
    out, err = out or sys.stdout, err or sys.stderr
    writer, stop, parent = Output(out), StopRequest(), os.getppid()
    with stops_asked_by_signals(stop):
        for line in lines:
            writer.note(line)
        result = Supervisor(services, writer, stop, timing=Timing(), reloader=reloader,
                            parent_alive=lambda: os.getppid() == parent).run()
    if result.code:
        print(result.reason, file=err, flush=True)
    elif result.reason:
        writer.note(result.reason)
    else:
        number = stop.number or 0
        writer.note(f"Stopped ({signal.Signals(number).name}). The backend and the page server are down.")
    return result.code


def main(argv: Sequence[str] | None = None, machine: Machine | None = None, run: Serve = serve) -> int:
    """Check, then serve. 2 when something is missing or a port is wrong, and then nothing was started."""
    args = parser().parse_args(argv)
    machine = machine or Machine()
    if machine.os_name == "nt":
        print(NOT_ON_WINDOWS, file=sys.stderr)
        return 2
    ports, found = port_words.read_ports(machine.environ)
    found = found + problems(machine) + (port_words.taken_ports(ports, machine.is_free) if ports is not None else [])
    if found or ports is None:
        print("Nothing was started:", file=sys.stderr)
        for sentence in found:
            print(f"  - {sentence}", file=sys.stderr)
        return 2
    services = [api_service(machine, ports, args.real, args.day), web_service(machine, ports)]
    reloader = Reloader(folders_to_watch(machine.layout), machine.layout.repo)
    return run(services, banner(ports, args.real), reloader)
