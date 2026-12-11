"""The capture: what the App answers at every moment of seven mornings, written to app/contract/real/*.json, so the page's tests read the
shapes the App really sends and the join holds the App to them.

    cd app/backend && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests:../..:../../tests python3 -m capture

Run it after the App's answers change, then run the tests and read what changed before you keep it. What the contract names and the App does
not do yet (an address, a refusal with its code) is not recorded: the capture says each on stderr. Nothing is written unless the whole
capture ended.

Each morning opens the App over a copy of the repo in a temp folder (capture/recording.py), drives it the way a desk would, keeps each
answer as one file and removes the copy. It never touches the repo's runs/ or config/, never loads the saved run, never starts Claude Code
and calls no model: the agents and the scheduler it starts are the tests' stand-in. The findings, the drafts and the passed number check of
a morning to decide are made by the helpers the App's own tests use.

The same capture gives the same bytes. The clock of the story is fixed the way the tests fix it (the checks run at the day's own clock,
the agents' record is written at times of the story, the schedule counts its next runs from the story's morning). What still differs
from one launch to the next goes through scrub() (capture/scrub.py), the one place that replaces it."""
from __future__ import annotations

import shutil
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from contract_support import RECORDED

from capture.damaged import RECORDS_THAT_CANNOT_BE_READ, WHAT_IS_BROKEN
from capture.explained import AN_EXPLANATION_TO_CONFIRM, what_must_be_refused
from capture.morning import THE_MORNING, real_mode
from capture.processes import IN_THE_BACKGROUND
from capture.recording import AppOf, CaptureError, Kept, Recording, a_morning, ignore, story_clock
from capture.scrub import FIXED_PATH
from desk.main import create_app
from desk.settings import REAL, SANDBOX

COMMAND = "cd app/backend && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:tests:../..:../../tests python3 -m capture"

Step = Callable[[Recording], None]
OneMorning = tuple[str, Sequence[Step]]       # the App's mode, and the steps driven on it
Mornings = Sequence[OneMorning]
"""The mornings of a capture: (the App's mode, the steps driven on it, in order)."""

# Each morning is an App of its own, and the steps that are driven on it in this order.
MORNINGS: Mornings = ((SANDBOX, THE_MORNING), (SANDBOX, AN_EXPLANATION_TO_CONFIRM), (SANDBOX, WHAT_IS_BROKEN), (REAL, (real_mode,)),
                      (SANDBOX, RECORDS_THAT_CANNOT_BE_READ), (SANDBOX, (what_must_be_refused,)), (SANDBOX, IN_THE_BACKGROUND))


@dataclass(frozen=True)
class Captured:
    """What a capture kept: the names of the files in the order they were kept, the answers that held a folder of this machine before
    the scrub, and the addresses of the contract the App did not serve."""

    names: tuple[str, ...]
    leaks: tuple[str, ...]
    not_served: tuple[str, ...] = ()


def one_morning(morning: OneMorning, folder: Path, began: datetime, app_of: AppOf, on_kept: Kept) -> Recording:
    """One morning's App, in its mode, from its start to its end, with every step driven on it. Returns the Recording of what was kept."""
    mode, steps = morning
    with a_morning(mode, app_of) as case:
        recording = Recording(case, folder, began, on_kept)
        for step in steps:
            step(recording)
    return recording


def capture(folder: Path, mornings: Mornings = MORNINGS, app_of: AppOf = create_app, on_kept: Kept = ignore) -> Captured:
    """Record every morning into a folder that is there already, each through the App `app_of` makes. Returns what was kept.
    `on_kept` is told the name of each answer as it is written, so a caller knows what was kept before a capture that stopped."""
    began = datetime.now(UTC).replace(microsecond=0)
    names: list[str] = []
    leaks: list[str] = []
    not_served: set[str] = set()
    with story_clock():
        for morning in mornings:
            recording = one_morning(morning, folder, began, app_of, on_kept)
            names += recording.names
            leaks += recording.leaks
            not_served |= set(recording.not_served)
    twice = sorted(name for name in set(names) if names.count(name) > 1)
    if twice:
        raise CaptureError(f"Two mornings kept an answer under one name: {', '.join(twice)}.")
    return Captured(tuple(names), tuple(leaks), tuple(sorted(not_served)))


def replace_recorded(fresh: Path, out: Path = RECORDED) -> None:
    """Put a finished capture in place of the recorded files: an answer that is no longer kept goes, and nothing is left half written."""
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.json"):
        old.unlink()
    for new in sorted(fresh.glob("*.json")):
        shutil.copyfile(new, out / new.name)


def main() -> int:
    """The command: capture into a temp folder, and only a whole capture replaces the recorded files."""
    with tempfile.TemporaryDirectory(prefix="desk_capture_") as fresh:
        try:
            captured = capture(Path(fresh))
        except CaptureError as problem:
            sys.stderr.write(f"Nothing was written. {problem}\n")
            return 1
        replace_recorded(Path(fresh))
    sys.stdout.write(f"Wrote {len(captured.names)} files to app/contract/real.\n")
    for request in captured.not_served:
        sys.stderr.write(f"The App does not yet do what the contract names. Nothing is recorded for {request}.\n")
    for leak in captured.leaks:
        sys.stderr.write(f"The App sent a folder of this machine in {leak}. The file holds {FIXED_PATH} in its place.\n")
    return 1 if captured.leaks else 0
