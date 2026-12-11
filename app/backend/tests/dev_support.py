"""Stand-ins for the two servers `./pm dev` starts, and what the tests of the launcher (desk_dev) read them with. A stand-in is a few
lines of Python run in place of the backend or of npm: it says a line, may start a grandchild as npm starts vite, and waits. No test starts
the real npm, and none binds 8800 or 8765.

Every stand-in carries a marker in its command line, a word no other process has, so a test finds what it started with `pgrep -f` and fails
when any of it is still there after the launcher ended: no server, and nothing a server started, outlives a stop."""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import uuid
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

from server_support import wait_for

from desk_dev.machine import Layout, Machine
from desk_dev.services import Service
from desk_dev.supervise import Output, Result, StopRequest, Supervisor, Timing
from desk_dev.watch import Reloader

SECONDS = 20.0                      # how long a test waits for what it expects
FAST = Timing(grace=0.6, poll=0.02, reload_every=0.05, settle=0.05)

# What a stand-in runs. `{marker}` is a comment in every one of them, and in the grandchild of the one that starts one.
SAYS = "# {marker}\nimport sys, time\nprint({line!r}, flush=True)\nprint({err!r}, file=sys.stderr, flush=True)\ntime.sleep(600)\n"
PARTIAL = "# {marker}\nimport sys\nsys.stdout.write('a last line with no end')\nsys.stdout.flush()\nsys.exit(0)\n"
BUSY = ("# {marker}\nimport time\nfor number in range(300):\n    print('{name} line %d ' % number + 'x' * 80, flush=True)\n"
        "print('{name} done', flush=True)\ntime.sleep(600)\n")
WITH_GRANDCHILD = ("# {marker}\nimport subprocess, sys, time\n"
                   "subprocess.Popen([sys.executable, '-c', '# {marker}\\nimport time; time.sleep(600)'])\n"
                   "print('up', flush=True)\ntime.sleep(600)\n")
STUBBORN = "# {marker}\nimport signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nprint('ready', flush=True)\ntime.sleep(600)\n"
EXITS = ("# {marker}\nimport os, sys, time\nwhile not os.path.exists({after!r}):\n    time.sleep(0.02)\n"
         "print('going down', flush=True)\nsys.exit({code})\n")
KILLS_ITSELF = ("# {marker}\nimport os, signal, time\nwhile not os.path.exists({after!r}):\n    time.sleep(0.02)\n"
                "os.kill(os.getpid(), signal.SIGKILL)\n")
GENERATIONS = ("# {marker}\nimport os, sys, time\nn = int(open({counter!r}).read()) + 1 if os.path.exists({counter!r}) else 1\n"
               "with open({counter!r}, 'w') as written:\n    written.write(str(n))\nprint('generation %d' % n, flush=True)\n"
               "if n in {dies}:\n    sys.exit(1)\ntime.sleep(600)\n")

# What a program that serves the stand-ins runs: the launcher's own `serve`, which `python3 -m desk_dev` ends in. With DRIVER_IGNORE_SIGINT
# set it starts as a program that `./pm` left Ctrl+C ignored in.
DRIVER = ("import json, os, signal, sys\nfrom pathlib import Path\nfrom desk_dev.cli import serve\nfrom desk_dev.services import Service\n"
          "if os.environ.get('DRIVER_IGNORE_SIGINT'):\n    signal.signal(signal.SIGINT, signal.SIG_IGN)\n"
          "specs = json.loads(os.environ['DRIVER_SERVICES'])\n"
          "services = [Service(s['name'], s['title'], (sys.executable, '-c', s['script']), Path.cwd(), dict(os.environ))"
          " for s in specs]\nsys.exit(serve(services, ['driver banner']))\n")


def new_marker() -> str:
    """A word for the command line of every process of one test, that no other process has."""
    return f"desk-dev-test-{uuid.uuid4().hex}"


def script(template: str, marker: str, **given: object) -> str:
    """A stand-in's script: the template with its marker and what the test gives it."""
    return template.format(marker=marker, **given)


def stand_in(name: str, title: str, source: str, cwd: Path, reloads: bool = False) -> Service:
    """A server that runs `source` in place of the backend or of npm. `reloads`: it is started again when a file is written."""
    return Service(name, title, (sys.executable, "-c", source), cwd, dict(os.environ), reloads)


def carrying(marker: str) -> list[int]:
    """The numbers of the processes whose command line holds the marker."""
    done = subprocess.run([shutil.which("pgrep") or "pgrep", "-f", marker], capture_output=True, text=True, check=False)
    return [int(word) for word in done.stdout.split()]


def all_gone(marker: str) -> bool:
    """True once no process of the test is left. A stop is not instant, so it is waited for."""
    return wait_for(lambda: not carrying(marker), SECONDS) is not None or not carrying(marker)


def present(marker: str, how_many: int) -> bool:
    """True once `how_many` processes of the test are there."""
    return wait_for(lambda: len(carrying(marker)) >= how_many, SECONDS) is not None


class Lines:
    """A stream the launcher writes to. What it was given is kept whole, and read back a line at a time."""

    def __init__(self) -> None:
        self._text: list[str] = []
        self._lock = threading.Lock()

    def write(self, text: str, /) -> int:
        """Keep what the launcher wrote."""
        with self._lock:
            self._text.append(text)
        return len(text)

    def flush(self) -> None:
        """Nothing is buffered here."""

    def lines(self) -> list[str]:
        """Every line written so far, without its end."""
        with self._lock:
            return "".join(self._text).splitlines()


class Session:
    """A Supervisor that runs in a thread of the test, with what it printed and the request that stops it."""

    def __init__(self, services: list[Service], reloader: Reloader | None, parent_alive: Callable[[], bool] | None) -> None:
        self.out = Lines()
        self.stop_request = StopRequest()
        self._supervisor = Supervisor(services, Output(self.out), self.stop_request, timing=FAST, reloader=reloader,
                                      parent_alive=parent_alive)
        self._result: list[Result] = []
        self._thread = threading.Thread(target=lambda: self._result.append(self._supervisor.run()), daemon=True)
        self._thread.start()

    def said(self, text: str) -> bool:
        """True once a line that holds `text` was printed."""
        return wait_for(lambda: any(text in line for line in self.out.lines()), SECONDS) is not None

    def running(self) -> bool:
        """True while the supervisor has not ended."""
        return self._thread.is_alive()

    def stop(self) -> Result:
        """Ask it to stop, as a signal does, and give how it ended."""
        self.stop_request.ask(signal.SIGINT)
        return self.result()

    def result(self) -> Result:
        """How the supervisor ended. A test fails when it has not ended in SECONDS."""
        self._thread.join(SECONDS)
        assert not self._thread.is_alive(), "the launcher did not end: " + "\n".join(self.out.lines())
        return self._result[0]


class Sessions:
    """The sessions of one test. Each one still running when the test ends is stopped, so no stand-in outlives its test."""

    def __init__(self) -> None:
        self._held: list[Session] = []

    def start(self, services: list[Service], reloader: Reloader | None = None,
              parent_alive: Callable[[], bool] | None = None) -> Session:
        """Start the supervisor over these services."""
        session = Session(services, reloader, parent_alive)
        self._held.append(session)
        return session

    def end(self) -> None:
        """Stop every session that still runs."""
        for session in self._held:
            if session.running():
                session.stop_request.ask(signal.SIGTERM)
            session.result()


def sessions_of_a_test() -> Iterator[Sessions]:
    """The body of the `sessions` fixture (tests/devrun/conftest.py): the sessions of one test, stopped when it ends."""
    held = Sessions()
    yield held
    held.end()


def driver_services(*specs: tuple[str, str, str]) -> str:
    """What DRIVER_SERVICES holds: (name, title, script) of each stand-in the driver serves."""
    return json.dumps([{"name": name, "title": title, "script": source} for name, title, source in specs])


def fake_repo(root: Path) -> Layout:
    """A repo folder that has what the launcher looks for in it: the page's packages installed."""
    layout = Layout(root)
    layout.vite.parent.mkdir(parents=True)
    layout.vite.write_text("", encoding="utf-8")
    return layout


def machine_of(root: Path, **given: object) -> Machine:
    """A machine where everything the launcher needs is there, the ports are free and nothing is set. A test changes what it is about."""
    base: dict[str, object] = {"layout": fake_repo(root), "environ": {}, "which": lambda name: f"/usr/bin/{name}",
                               "find": lambda _name: object(), "is_free": lambda _port: True, "os_name": "posix",
                               "python": "/usr/bin/python3"}
    return Machine(**{**base, **given})


class Served:
    """A stand-in for `serve`: it starts nothing, keeps what the launcher would have started, and answers `code`."""

    def __init__(self, code: int = 0) -> None:
        self.code = code
        self.calls: list[tuple[Sequence[Service], Sequence[str], Reloader | None]] = []

    def __call__(self, services: Sequence[Service], lines: Sequence[str], reloader: Reloader | None = None) -> int:
        self.calls.append((services, lines, reloader))
        return self.code


class Ran:
    """A stand-in for `subprocess.run` that starts nothing: it keeps the words and the options it was given, and either answers a
    finished program with `code` or raises `error`."""

    def __init__(self, code: int = 0, error: BaseException | None = None) -> None:
        self.code = code
        self.error = error
        self.calls: list[tuple[list[str], dict[str, object]]] = []

    def __call__(self, argv: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        self.calls.append((argv, options))
        if self.error is not None:
            raise self.error
        return subprocess.CompletedProcess(argv, self.code)
