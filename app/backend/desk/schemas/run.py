"""The run and the files it left, as GET /morning, GET /pipeline and GET /evals say them: the record the engine wrote when it ran the day
(runs/<day>/run.json) and the inputs it read, what the last recheck wrote (changes.md) and the number check's result
(citation_check.json). A leaf a view takes with `.get` is nullable."""
from __future__ import annotations

from typing import Literal

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT

NumberCheckStatus = Literal["pass", "fail", "out_of_date", "none"]


@with_config(STRICT)
class RunInfo(TypedDict):
    """The run as its record says it: its id, when it started, the time of day it judged at ("07:45"), its phase and the step it ran to."""

    run_id: str | None
    started_at: str | None
    at: str | None
    phase: str | None
    until: int | str | None


@with_config(STRICT)
class PipelineFile(TypedDict):
    """An input the run read, as run.json has it: its rows, its fingerprint (12 characters of its sha256), how it was read and the time it
    is as of. A blank is null, never "" or 0."""

    file: str
    rows: int | None
    fingerprint: str | None
    read_as: str
    as_of: str | None


@with_config(STRICT)
class RunRecord(RunInfo):
    """What the App takes of run.json: the run as GET /morning says it, and the files it read as GET /pipeline says them. The record is
    held against it where it is read, so every screen that shows a leaf of it shows one of the kind its model says."""

    files: list[PipelineFile]


@with_config(STRICT)
class CitationFailure(TypedDict):
    """One thing the number check could not find: the rule, where it looked, and what it said."""

    rule: str | int
    where: str
    message: str


@with_config(STRICT)
class NumberCheck(TypedDict):
    """The number check: pass, fail, out_of_date or none (it has not run), one sentence in the engine's words, and its failures."""

    status: NumberCheckStatus
    sentence: str
    failures: list[CitationFailure]


@with_config(STRICT)
class Changes(TypedDict):
    """What the last recheck wrote: one line that counts it ("2 resolved, 1 new, 0 changed state."), and runs/<day>/changes.md."""

    summary: str
    text: str
