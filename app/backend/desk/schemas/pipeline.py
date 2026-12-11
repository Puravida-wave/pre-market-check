"""GET /pipeline: the run of a day as a pipeline (desk/views/pipeline.py), with workflow.json's words for each step."""
from __future__ import annotations

from typing import Literal, NotRequired

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT
from desk.schemas.endpoints import DAY, Endpoint
from desk.schemas.run import PipelineFile

StepWho = Literal["code", "agent", "person"]
StepStatus = Literal["idle", "done", "waiting", "active", "failed", "out_of_date"]


@with_config(STRICT)
class PipelineBlock(TypedDict):
    """A phase of workflow.json and the numbers of its steps."""

    id: int | str
    name: str
    steps: list[int]
    message: str


@with_config(STRICT)
class StepValidation(TypedDict):
    """What a step checked about itself: the check in the desk's words, whether it held, and what was seen."""

    check: str
    ok: bool
    detail: str


@with_config(STRICT)
class PipelineStep(TypedDict):
    """A step of the run: the workshop app's row for it, with workflow.json's words. `validation` is there when there is something to
    check."""

    n: int
    key: str
    name: str
    who: StepWho
    status: StepStatus
    summary: str
    validation: NotRequired[StepValidation]
    block: int | str
    plain: str
    production: str | None
    dies_without: str | None


@with_config(STRICT)
class PipelineTotals(TypedDict):
    """What the run found, in numbers. A count the evidence sheet does not hold is null, never 0."""

    items: int | None
    item_states: dict[str, int]
    flags: int
    checks: int | None
    needs_attention: int | None
    needs_agent_review: int | None
    files: int


@with_config(STRICT)
class HistoryRun(TypedDict):
    """An earlier run of the day, newest first. `at` is the time of day it judged every market at, when its record says."""

    run_id: str
    started_at: str
    phase: str
    at: str | None


@with_config(STRICT)
class Pipeline(TypedDict):
    """The run of a day as a pipeline. A day with no run has every step idle and `totals` null. `where` is the server's one sentence."""

    day: str
    one_line: str
    blocks: list[PipelineBlock]
    steps: list[PipelineStep]
    where: str
    totals: PipelineTotals | None
    files: list[PipelineFile]
    history: list[HistoryRun]

ENDPOINTS = (Endpoint("GET", "/api/pipeline", Pipeline, query=(DAY,)),)
