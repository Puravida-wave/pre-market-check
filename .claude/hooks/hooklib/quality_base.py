"""What every part of the quality check shares: the root of the repo it judges, the events it answers, and the way it says it could not run."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]       # the repo: .claude/hooks/hooklib/ is three folders below it
EDIT_TOOLS = ("Edit", "Write", "MultiEdit", "NotebookEdit")
STOP_EVENTS = ("Stop", "SubagentStop")


class CannotRun(Exception):
    """The check cannot run: the reason is one line for stderr, and the session goes on."""


def note(line: str) -> None:
    """Say one line to stderr."""
    print(line, file=sys.stderr)
