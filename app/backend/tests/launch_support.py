"""Starting the App as a person starts it, as a process of its own, and reading what it says: the helpers of tests/test_server.py,
tests/test_launch.py, tests/test_launch_ports.py and tests/test_launch_practice.py. No helper waits for ever for a program with nothing
to say: a line that does not come, or an end that does not come, kills the program and fails the test with what it did print. Every
program a test starts and does not end itself is held by the test's `programs` (tests/conftest.py), which ends it when the test ends,
however it ends: no App outlives the test that started it."""
from __future__ import annotations

import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path
from typing import Any

import pytest
from server_support import wait_for

BACKEND = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND.parents[1]
READY_SECONDS = 90.0
LINE_WITHIN = 30.0      # seconds a program has to print its next line, or to end: then it is killed and the test says what it printed
END_WITHIN = 10.0       # seconds a program still running when its test ends has to stop on Ctrl+C, as a person stops it: then it is killed
ADDRESS = re.compile(r"127\.0\.0\.1:(\d+)")


class Programs:
    """The programs one test started (the fixture `programs`, tests/conftest.py). When the test ends, however it ends, each one still
    running is stopped as a person stops it (Ctrl+C), killed when it has not ended within END_WITHIN seconds, and every one is waited for
    and its pipes closed: no App outlives its test, keeps its port or leaves its pipes to the garbage collector. A program the test
    stopped itself is only waited for and closed."""

    def __init__(self) -> None:
        self._started: list[subprocess.Popen[str]] = []

    def held(self, process: subprocess.Popen[str]) -> subprocess.Popen[str]:
        """`process`, ended with the test when it has not ended before."""
        self._started.append(process)
        return process

    def end(self) -> None:
        """End every program held, as the class says."""
        for process in self._started:
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
                try:
                    process.wait(timeout=END_WITHIN)
                except subprocess.TimeoutExpired:
                    process.kill()
            process.wait()
            for pipe in (process.stdin, process.stdout, process.stderr):
                if pipe is not None:
                    pipe.close()


def environment(temp: Path, *, on_the_path: bool = True) -> dict[str, str]:
    """The environment of a program a test starts: its temp folder (the sandbox's copy is made there), no bytecode, no activity log. With
    `on_the_path`, the App's server and the engine are on its path, as an install of app/backend and the repo folder give them; without it,
    nothing is set by hand, as a person types a command in the repo folder."""
    temp.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PREMARKET_ACTIVITY": "off", "TMPDIR": str(temp)}
    env.pop("PYTHONPATH", None)
    if on_the_path:
        env["PYTHONPATH"] = os.pathsep.join([str(BACKEND), str(REPO_ROOT)])
    return env


def spawned(words: list[str], cwd: Path, env: dict[str, str]) -> subprocess.Popen[str]:
    """A program with its output piped."""
    return subprocess.Popen(words, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def desk_started(root: Path | None, temp: Path, *more: str, cwd: Path = BACKEND) -> subprocess.Popen[str]:
    """`python3 -m desk --no-open` for the repo copy `root` (None: no --root, the folder it is started in). Unless the test names a port it
    is port 0, so no test takes 8800, the port of a person's own App, even when the behaviour it expects is missing and the App starts."""
    words = [sys.executable, "-m", "desk", "--no-open", *(["--root", str(root)] if root else []), *more]
    return spawned([*words, *([] if "--port" in more else ["--port", "0"])], cwd, environment(temp))


def killed(process: subprocess.Popen[str], got: list[str] | None = None) -> str:
    """What a program printed, as a sentence for a failure. It is killed first, so that nothing waits for it any more."""
    process.kill()
    out, err = process.communicate()
    read = f"; of the line that was read: {''.join(got)!r}" if got else ""
    return f"It printed on stdout {out!r} and on stderr {err!r}{read}."


def line_of(process: subprocess.Popen[str], stream: str = "stdout") -> str:
    """The next line a program prints on its stdout or stderr, without its newline. A program that prints none within LINE_WITHIN
    seconds, or ends without one, is killed, and the test fails with what it did print."""
    pipe, got = getattr(process, stream), []
    reader = threading.Thread(target=lambda: got.append(pipe.readline()), daemon=True)
    reader.start()
    reader.join(LINE_WITHIN)
    if reader.is_alive():
        pytest.fail(f"The program printed no line on {stream} within {LINE_WITHIN:.0f} seconds. {killed(process, got)}")
    if not got[0]:
        pytest.fail(f"The program ended without printing a line on {stream}. {killed(process)}")
    return got[0].strip()


def ended(process: subprocess.Popen[str]) -> int:
    """The exit code of a program that was told to end. One still running after LINE_WITHIN seconds is killed, and the test fails."""
    try:
        return process.wait(timeout=LINE_WITHIN)
    except subprocess.TimeoutExpired:
        pytest.fail(f"The program did not end within {LINE_WITHIN:.0f} seconds. {killed(process)}")


def finished(process: subprocess.Popen[str]) -> tuple[int, str, str]:
    """(exit code, stdout, stderr) of a program that ends by itself, as a refused start does. One still running after LINE_WITHIN seconds
    is killed, and the test fails with what it printed."""
    try:
        out, err = process.communicate(timeout=LINE_WITHIN)
    except subprocess.TimeoutExpired:
        pytest.fail(f"The program did not end within {LINE_WITHIN:.0f} seconds. {killed(process)}")
    return process.returncode, out, err


def stop(process: subprocess.Popen[str], how: int = signal.SIGINT) -> tuple[str, str]:
    """Stop a program as a person does, check it ended cleanly, and give what it printed after what was read of it."""
    process.send_signal(how)
    assert ended(process) == 0
    return process.communicate()


def folders_in(temp: Path) -> list[str]:
    """The folders and files in a temp folder: where an App's sandbox copy is made."""
    return sorted(path.name for path in temp.iterdir()) if temp.exists() else []


def stopped(process: subprocess.Popen[str], how: int) -> tuple[int, str]:
    """Send a stop signal and wait for the end: (exit code, what it printed on stderr)."""
    process.send_signal(how)
    _, err = process.communicate(timeout=60)
    return process.returncode, err


def port_in(line: str) -> int:
    """The port of the address a line names."""
    found = ADDRESS.search(line)
    assert found, line
    return int(found.group(1))


def a_free_port() -> int:
    """A port of 127.0.0.1 the system gives, free when it is given: for a test that must name the port an App is asked for. Never a fixed
    number, which another test run on this machine may hold at the same moment. A test that need not name it starts the App on port 0
    and reads the address it prints."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def answer_of(url: str) -> Any:  # noqa: ANN401 - an answer's JSON
    """The JSON a running server gives to a GET, asked as a person's browser asks."""
    with urllib.request.urlopen(url, timeout=30) as reply:
        return json.loads(reply.read())


def meta_of(line: str) -> dict[str, Any]:
    """GET /api/meta of the App whose address the line names."""
    meta: dict[str, Any] = answer_of(f"http://127.0.0.1:{port_in(line)}/api/meta")
    return meta


def answers(port: int) -> bool:
    """Whether something still accepts a connection on 127.0.0.1:port."""
    try:
        socket.create_connection(("127.0.0.1", port), timeout=2).close()
    except OSError:
        return False
    return True


def ready(process: subprocess.Popen[str], port: int) -> bool:
    """Whether the App answers GET /api/meta on its port now. A program that has ended fails the test with what it printed."""
    assert process.poll() is None, process.communicate()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/meta", timeout=5) as reply:
            return reply.status == 200
    except OSError:
        return False


def wait_until_ready(process: subprocess.Popen[str], port: int) -> None:
    """Wait until the App answers GET /api/meta on its port. A program that ends first fails the test with what it printed."""
    if not wait_for(lambda: ready(process, port), timeout=READY_SECONDS, pause=0.2):
        pytest.fail(f"the App did not answer on port {port} within {READY_SECONDS:.0f} seconds")
