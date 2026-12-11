"""What the engine's tools answer when a person asks for them (desk/services/tools.py, premarket/practice/runs.py): POST /checks,
POST /tests/score, POST /tests/path, POST /sandbox/saved-run and POST /sandbox/reset."""
from __future__ import annotations

from typing import Literal

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.bodies import ChecksBody, DayActionBody, PersonBody, SavedRunBody
from desk.schemas.common import STRICT
from desk.schemas.endpoints import Endpoint
from desk.schemas.judged import PathResult
from desk.schemas.sdk import ScoreLine


@with_config(STRICT)
class ChecksLine(TypedDict):
    """A step the checks ran, with the server's line for it. `key` is the engine's name for the step: the row's id."""

    n: int
    key: str
    summary: str


@with_config(STRICT)
class ChecksRan(TypedDict):
    """POST /checks: one line for each of the six steps that ran, and the run's id in GET /processes, where its steps ticked."""

    ok: Literal[True]
    run_id: str
    lines: list[ChecksLine]
    process: str


@with_config(STRICT)
class Scored(TypedDict):
    """POST /tests/score: the scorecard's text and its lines, and the score's id in GET /processes."""

    ok: Literal[True]
    report: str
    lines: list[ScoreLine]
    process: str


@with_config(STRICT)
class PathChecked(TypedDict):
    """POST /tests/path: whether no line failed, the report, the result (null when the check wrote none), and the check's id in GET
    /processes."""

    ok: Literal[True]
    passed: bool
    report: str
    result: PathResult | None
    process: str


@with_config(STRICT)
class SavedRunLoaded(TypedDict):
    """POST /sandbox/saved-run: the files loaded into the copy, whether the number check and the path check passed over them, and the
    load's id in GET /processes."""

    ok: Literal[True]
    loaded: list[str]
    cite_passed: bool
    path_passed: bool
    process: str


@with_config(STRICT)
class SandboxMadeAgain(TypedDict):
    """POST /sandbox/reset: when the copy was made again, and the reset's id in GET /processes."""

    ok: Literal[True]
    made_at: str
    process: str

ENDPOINTS = (
    Endpoint("POST", "/api/checks", ChecksRan, body=ChecksBody),
    Endpoint("POST", "/api/tests/score", Scored, body=DayActionBody),
    Endpoint("POST", "/api/tests/path", PathChecked, body=DayActionBody),
    Endpoint("POST", "/api/sandbox/saved-run", SavedRunLoaded, body=SavedRunBody),
    Endpoint("POST", "/api/sandbox/reset", SandboxMadeAgain, body=PersonBody),
)
