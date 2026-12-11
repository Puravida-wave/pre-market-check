"""What the seam says when a file cannot be used: one plain sentence, for the screen to show beside a part it leaves empty."""
from __future__ import annotations

import functools
import inspect
import os
from collections.abc import Callable
from typing import Any, ParamSpec, TypeVar


class UnreadableError(Exception):
    """A part of the answer cannot be read. The message is the sentence a person reads: what is wrong and in which file."""


class NotThereError(Exception):
    """What was asked for is not one of the things the seam lists. The message is the sentence a person reads."""


class RefusedError(Exception):
    """The seam cannot answer what was asked, for a reason the contract has a word for: `code` is that word (`day_not_found`, `no_run`,
    `bad_path`) and the message is the sentence a person reads. What the word means as an HTTP status is not the seam's to say."""

    def __init__(self, code: str, sentence: str) -> None:
        super().__init__(sentence)
        self.code = code


PART = TypeVar("PART", bound=type[Any])
ASKED = ParamSpec("ASKED")
ANSWER = TypeVar("ANSWER")


def disk_said_no(problem: OSError) -> str:
    """The sentence for a file the disk would not give: its own name and why, never its place on this machine."""
    name = os.path.basename(str(problem.filename)) if problem.filename else "A file"
    return "{} cannot be read ({}).".format(name, (problem.strerror or "the disk said no").lower())


def unreadable_on_disk_error(part: PART) -> PART:
    """Every public method of a part of the seam answers UnreadableError, naming the file, when the disk says no (an OSError the engine's
    own readers do not catch: permission denied, a folder that cannot be opened). A part that cannot be read is said, and is never a
    crash."""
    for name, method in list(vars(part).items()):
        if not name.startswith("_") and inspect.isfunction(method):
            setattr(part, name, guarded(method))
    return part


def guarded(method: Callable[ASKED, ANSWER]) -> Callable[ASKED, ANSWER]:
    """`method`, with an OSError that it does not catch made into UnreadableError."""

    @functools.wraps(method)
    def ask(*args: ASKED.args, **named: ASKED.kwargs) -> ANSWER:
        """Ask, and say what the disk said when it said no."""
        try:
            return method(*args, **named)
        except OSError as problem:
            raise UnreadableError(disk_said_no(problem)) from problem

    return ask
