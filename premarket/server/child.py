"""Run the engine in a fresh process: the same command a person types, `python3 -m premarket <command> <day>`.

A trader changes the engine's own files while the app is running: the borrow check in chapter 3, and the limits in
config/. A process that has already imported them keeps the old code, so the app never computes in its own process.
Every run, cite check, recheck and score starts a new interpreter in the repo folder, with no shell, and the
answer is what that command wrote. The app itself imports only code that reads files and shows them."""
from __future__ import annotations

import os
import subprocess
import sys

from premarket.server.common import ApiError, clip

ENGINE_TIMEOUT = 180   # seconds. A run takes well under one on the sample days.
JUDGE_TIMEOUT = 900    # seconds. The AI judge waits on a model: a few drafts, several calls each, some of them side by side.


def cli(app, *arguments, timeout=None):
    """Run `python3 -m premarket <arguments>` in the repo folder. Returns (exit code, what it printed, what it complained of).

    The caller holds the day's lock, so two commands never run on one day at once. timeout is in seconds; the engine's
    own limit when it is left out."""
    limit = ENGINE_TIMEOUT if timeout is None else timeout
    if not sys.executable:
        raise ApiError(503, "no_python", "The app cannot find the Python it runs on, so it cannot start the engine.")
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    environment.pop("PYTHONPATH", None)   # the repo's own premarket package is the one that runs
    try:
        done = subprocess.run([sys.executable, "-m", "premarket"] + [str(item) for item in arguments],
                              cwd=str(app.root), env=environment, stdin=subprocess.DEVNULL, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=limit, shell=False)
    except subprocess.TimeoutExpired:
        raise ApiError(503, "engine_timeout", "The engine did not finish in %d seconds, so it was stopped. "
                                              "Some files of this run may be missing." % limit)
    except OSError:
        raise ApiError(503, "engine_not_started", "The engine could not be started on this machine.")
    return done.returncode, done.stdout, done.stderr


def complaint(app, stdout, stderr):
    """The last thing the command said about what went wrong, as one short sentence of text."""
    for text in (stderr, stdout):
        lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
        if lines:
            return clip(app.scrub(lines[-1]), 300)
    return "no reason was given"
