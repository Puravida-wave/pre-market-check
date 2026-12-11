"""What a program that starts the engine or the agents for a person asks first, and what it starts them with. Practice and the App share it.

  - engine_environment(): the environment of a fresh `python3 -m premarket ...`: this process's, writing no bytecode, and without
    PYTHONPATH, so the folder's own premarket package is the one that runs (the sandbox's copy runs its own), and without the mark of
    work the app was started in (premarket/days/lock.py): what an app starts for a person is work of its own, never part of another's;
  - agents_unavailable(root): the sentence for why Claude Code cannot do a run of the agents here now, or None. Asked before anything is
    started, it starts nothing and writes nothing: the runner itself asks again when it starts, and puts what it finds on the record.
"""
from __future__ import annotations

import os
import shutil

from premarket.days import lock as day_lock
from premarket.launch import headless, ready, signin
from premarket.launch.commands import NO_CLAUDE


def engine_environment():
    """The environment of an engine command an app starts for a person."""
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    environment.pop("PYTHONPATH", None)
    environment.pop(day_lock.WORK_ENV, None)
    return environment


def agents_unavailable(root, which=shutil.which, signed_in=signin.claude_signed_in, version_of=signin.claude_version):
    """The sentence for why a run of the agents cannot start in the folder `root` now, in the words the runner and `./pm ready` use, or
    None. In this order: Claude Code is not found, it is signed out, it is too old for the pinned models, or the guard hook does not hold.
    The agent stage's switch is not asked here: a switch that is off is a person's choice, not a fault, and its sentence is its own."""
    program = which("claude")
    if program is None:
        return NO_CLAUDE
    signed_out = signin.refusal(program, signed_in)
    if signed_out:
        return signed_out
    level, sentence, _ = ready.check_claude_version(program, version_of)
    if level == ready.FIX:
        return sentence
    trouble = headless.guard_trouble(root, which)
    return headless.NOT_STARTED + trouble if trouble else None
