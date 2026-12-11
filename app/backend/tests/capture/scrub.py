"""What stands in a recorded answer for what differs from one launch of the App to the next, so the same capture gives the same bytes: the
token, the port, the folders of this machine, the version, every time read off the machine's clock, the minutes the path check measured,
the seconds a line of the Terminal took or a process of the App ran (also where the live log says it in words), the live log's cursor,
and the hash an agent's run keeps of the harness. scrub() is the one place that replaces them; the capture writes nothing that did not
go through it."""
from __future__ import annotations

import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import support
from desk_support import UTC_STAMP
from premarket.core.timeutil import parse_utc

from desk.views.live_cursor import FORM as CURSOR_FORM

FIXED_TIME = "2026-11-04T07:50:00Z"        # a time read off the machine's clock
CLOCK_AT = FIXED_TIME.index("T") + 1       # where the clock begins in a time written in full
FIXED_CLOCK = FIXED_TIME[CLOCK_AT:]        # the same time where an answer repeats it without its date
FIXED_DATE = FIXED_TIME[:CLOCK_AT - 1]     # and its day, where an answer says a day with no clock
FIXED_STAMP = "20261104T075000Z"           # the same, as a run id spells it
FIXED_VERSION = "0" * 12                   # GET /version: a text that moves with every change
FIXED_MINUTES = 0.0                        # how long the guard's lines took: the path check measures it on the machine's clock
FIXED_SECONDS = 0.0                        # how long a line of the Terminal took, measured on the machine's clock
FIXED_WHOLE_SECONDS = 0                    # how long a process of the App ran (GET /processes), in whole seconds of the same clock
FIXED_FINGERPRINT = "0" * 64               # an agent run's hash of the harness: it moves with every hook, helper, skill and rules file
FIXED_CURSOR = "c00000000.%s.0.0.0"         # the live log's cursor, with its day: it names the launch at random, and offsets in logs
FIXED_TOKEN = "the-token-of-the-launch"
FIXED_PORT = 0
FIXED_PATH = "a-folder-of-the-machine"
HOSTS = ("127.0.0.1", "localhost")

CLOCK = re.compile(r"(?<![\dT:])\d\d:\d\d:\d\dZ")       # a clock with no date in front of it
DAY = re.compile(r"(?<![\d-])\d{4}-\d\d-\d\d(?![\dT-])")  # a day with no clock after it
DAY_FORM = "%Y-%m-%d"
RUN_STAMP = re.compile(r"(\d{8}T\d{6}Z)(?:-\d+)?")     # with the counter a second run in the same second gets
RUN_STAMP_FORM = "%Y%m%dT%H%M%SZ"
VERSION = re.compile(r"[0-9a-f]{8,40}")
HARNESS_HASH = ("settings_fingerprint", re.compile(r"[0-9a-f]{64}"))   # the key of an agent's run, and what a sha256 looks like under it
MEASURED = ("budget", "minutes")                        # the path check's budget holds the minutes between the guard's lines
MEASURED_IN_WORDS = re.compile(r"\d+\.\d+(?= minutes \(limit )")      # and its sentence says them: "0.0 minutes (limit 20)"
TOOK = "seconds"                                         # the key under which a line of the Terminal or a process says how long it took
# and the live log's line of a process's end, in words (desk/views/live_lines.py, `how_long`): "Run the checks: done in 3 s. ..."
CURSOR = re.compile(rf"(?<![0-9A-Za-z_.]){CURSOR_FORM.pattern}(?![0-9A-Za-z_.])")   # the live log's cursor, standing alone
RAN_IN_WORDS = re.compile(r"(: (?:done in|failed after|stopped after) )(?:\d+ h(?: \d+ min)?|\d+ min(?: \d+ s)?|\d+ s)(?=\.)")


@dataclass(frozen=True)
class Varies:
    """What differs from one launch to the next: the token, the port, the folders of this machine, and the clock from `began` on."""

    token: str
    port: int
    paths: tuple[str, ...]
    began: datetime


def of_this_launch(text: str, began: datetime, read: Callable[[str], datetime] = parse_utc) -> bool:
    """True when a time is at or after the moment the capture began: read off the machine's clock, not the story's. `read` reads the
    time: as the engine writes one (premarket/core/timeutil.py), unless another is given."""
    try:
        return read(text) >= began
    except ValueError:
        return False


def run_stamp_time(text: str) -> datetime:
    """The time a run id spells (20261104T075000Z), in UTC. Raises ValueError for a text that spells none."""
    return datetime.strptime(text, RUN_STAMP_FORM).replace(tzinfo=UTC)


def day_of_this_launch(text: str, began: datetime) -> bool:
    """True when a day written with no clock is the day the capture began, or a later one: today's date, never the story's."""
    try:
        return datetime.strptime(text, DAY_FORM).replace(tzinfo=UTC).date() >= began.date()
    except ValueError:
        return False


def clocks_of_this_launch(value: object, varies: Varies) -> set[str]:
    """The clock (`13:55:59Z`) of every time in an answer that was read off the machine's clock. A report that repeats such a time
    without its date can only be told from a time of the story by the full time the same answer holds."""
    if isinstance(value, dict):
        return clocks_of_this_launch([*value, *value.values()], varies)
    if isinstance(value, list):
        return set().union(*(clocks_of_this_launch(item, varies) for item in value))
    if not isinstance(value, str):
        return set()
    return {found[CLOCK_AT:] for found in UTC_STAMP.findall(value) if of_this_launch(found, varies.began)}


def scrub_text(text: str, varies: Varies, clocks: frozenset[str] | set[str] = frozenset()) -> str:
    """One text with what differs from one launch to the next replaced: the folders (the longest first), the token, the port after
    either name of this computer, the times, days and run ids read off the machine's clock, the minutes the path check measured, how
    long a process ran, said in the live log's line of its end, and the live log's cursor, which keeps its day."""
    for path in sorted(varies.paths, key=len, reverse=True):
        text = text.replace(path, FIXED_PATH)
    text = text.replace(varies.token, FIXED_TOKEN)
    for host in HOSTS:
        text = text.replace(f"{host}:{varies.port}", f"{host}:{FIXED_PORT}")
    text = UTC_STAMP.sub(lambda found: FIXED_TIME if of_this_launch(found.group(0), varies.began) else found.group(0), text)
    text = CLOCK.sub(lambda found: FIXED_CLOCK if found.group(0) in clocks else found.group(0), text)
    text = DAY.sub(lambda found: FIXED_DATE if day_of_this_launch(found.group(0), varies.began) else found.group(0), text)
    text = MEASURED_IN_WORDS.sub(f"{FIXED_MINUTES:.1f}", text)
    text = RAN_IN_WORDS.sub(rf"\g<1>{FIXED_WHOLE_SECONDS} s", text)
    text = CURSOR.sub(lambda found: FIXED_CURSOR % found.group(2), text)
    return RUN_STAMP.sub(
        lambda found: FIXED_STAMP if of_this_launch(found.group(1), varies.began, run_stamp_time) else found.group(0), text)


def fixed_for(key: str, item: object) -> object:
    """The fixed word for a value that differs by what it is, not by what it says: the version under its own key, the hash of the
    harness an agent's run began with, the minutes the path check measured, the seconds a line of the Terminal took and the whole
    seconds a process of the App ran. None for every other value."""
    if key == "version" and isinstance(item, str) and VERSION.fullmatch(item):
        return FIXED_VERSION
    if key == HARNESS_HASH[0] and isinstance(item, str) and HARNESS_HASH[1].fullmatch(item):
        return FIXED_FINGERPRINT
    if key == MEASURED[0] and isinstance(item, dict) and isinstance(item.get(MEASURED[1]), float):
        return dict(item, **{MEASURED[1]: FIXED_MINUTES})
    if key == TOOK and isinstance(item, float):
        return FIXED_SECONDS
    if key == TOOK and isinstance(item, int) and not isinstance(item, bool):
        return FIXED_WHOLE_SECONDS
    return None


def scrubbed(value: object, varies: Varies, clocks: set[str]) -> Any:  # noqa: ANN401 - an answer is any JSON
    """scrub() of one value, at any depth: a key is scrubbed like a value, and a value that differs by what it is gets its fixed word."""
    if isinstance(value, dict):
        fixed = {key: fixed_for(key, item) for key, item in value.items()}
        return {scrub_text(key, varies, clocks): scrubbed(item if fixed[key] is None else fixed[key], varies, clocks)
                for key, item in value.items()}
    if isinstance(value, list):
        return [scrubbed(item, varies, clocks) for item in value]
    return scrub_text(value, varies, clocks) if isinstance(value, str) else value


def scrub(value: object, varies: Varies) -> Any:  # noqa: ANN401 - an answer is any JSON
    """The same answer with what differs from one launch to the next replaced by a fixed word: the token, the port, a folder of this
    machine, the version (the key `version`), every time read off the machine's clock, also where the answer repeats its clock
    without the date or says only the day, the minutes the path check measured between the guard's lines, the seconds a line of the
    Terminal took or a process of the App ran, and the hash an agent's run keeps of the harness it began with (CLAUDE.md, the settings,
    every hook, helper, skill and memory file: it moves when any of them is edited, and no answer reads differently for it). A time of
    the story stays as it is, and so does the order of the keys. A key is scrubbed like a value: a folder is a folder wherever it
    stands."""
    return scrubbed(value, varies, clocks_of_this_launch(value, varies))


def held_secrets(text: str, varies: Varies) -> list[str]:
    """The token and the folders of this machine that a text holds: none may ever land in a recorded file."""
    return [secret for secret in (varies.token, *varies.paths) if secret and secret in text]


def of_this_machine() -> set[str]:
    """The folders every launch on this machine shares: the repo, the home folder and the temp folder, each as it is written and as
    it resolves. A folder of one character (a home that is `/`) is not one a text can be searched for."""
    folders = (support.REPO_ROOT, Path.home(), Path(tempfile.gettempdir()))
    return {str(form) for folder in folders for form in (folder, folder.resolve()) if len(str(form)) > 1}
