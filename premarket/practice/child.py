"""Run the engine in a fresh process: the same command a person types, `python3 -m premarket <command> <day>`.

A trader changes the engine's own files while the app is running: the borrow check in chapter 3, and the limits in
config/. A process that has already imported them keeps the old code, so the app never computes in its own process.
Every run, cite check, recheck and score starts a new interpreter in the repo folder, with no shell, and the
answer is what that command wrote. The app itself imports only code that reads files and shows them."""
from __future__ import annotations

import subprocess
import sys
import threading

from premarket.practice.common import ApiError, clip
from premarket.launch.starting import engine_environment

ENGINE_TIMEOUT = 180   # seconds. A run takes well under one on the sample days.
JUDGE_TIMEOUT = 900    # seconds. The AI judge waits on a model: a few drafts, several calls each, some of them side by side.


def cli(app, *arguments, timeout=None, heard=None):
    """Run `python3 -m premarket <arguments>` in the repo folder. Returns (exit code, what it printed, what it complained of).

    The caller holds the day's lock, so two commands never run on one day at once. timeout is in seconds; the engine's
    own limit when it is left out. heard, when given, is called with each line the command prints (without its line end) the
    moment it prints it, as a person at a terminal would read it."""
    limit = ENGINE_TIMEOUT if timeout is None else timeout
    if not sys.executable:
        raise ApiError(503, "no_python", "The app cannot find the Python it runs on, so it cannot start the engine.")
    words = [sys.executable, "-m", "premarket"] + [str(item) for item in arguments]
    try:
        if heard is not None:
            return streamed(app, words, limit, heard)
        done = subprocess.run(words, cwd=str(app.root), env=engine_environment(), stdin=subprocess.DEVNULL, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=limit, shell=False)
    except subprocess.TimeoutExpired:
        raise ApiError(503, "engine_timeout", "The engine did not finish in %d seconds, so it was stopped. "
                                              "Some files of this run may be missing." % limit)
    except OSError:
        raise ApiError(503, "engine_not_started", "The engine could not be started on this machine.")
    return done.returncode, done.stdout, done.stderr


def streamed(app, words, limit, heard):
    """Run the engine's command as `cli` does, giving `heard` each line it prints as it prints it. What it complains of is read on a
    thread of its own, so the command never waits on a full pipe. Returns (exit code, what it printed, what it complained of); raises
    subprocess.TimeoutExpired once a command that ran past `limit` seconds has been stopped."""
    late = threading.Event()
    with subprocess.Popen(words, cwd=str(app.root), env=engine_environment(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, encoding="utf-8", errors="replace", shell=False) as process:
        complained = []
        reader = threading.Thread(target=lambda: complained.append(process.stderr.read()), name="premarket-engine-errors", daemon=True)
        reader.start()
        timer = threading.Timer(limit, lambda: (late.set(), process.kill()))
        timer.start()
        printed = []
        try:
            for line in process.stdout:
                printed.append(line)
                heard(line.rstrip("\r\n"))
            code = process.wait()
        finally:
            timer.cancel()
        reader.join()
    if late.is_set():
        raise subprocess.TimeoutExpired(words, limit)
    return code, "".join(printed), "".join(complained)


def complaint(app, stdout, stderr):
    """The last thing the command said about what went wrong, as one short sentence of text."""
    for text in (stderr, stdout):
        lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
        if lines:
            return clip(app.scrub(lines[-1]), 300)
    return "no reason was given"
