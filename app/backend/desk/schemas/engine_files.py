"""What the App takes of the files the engine writes whole: the evidence sheet of a run (runs/<day>/evidence.json,
premarket/pipeline/runner.py), the workflow of the data (workflow.json at the root) and the number check's result
(runs/<day>/citation_check.json,
premarket/review/verify.py).

The engine's readers index these files by key, and the answers show what they find, so a value of the wrong kind is a 500 deep in the
engine or in an answer's model. Each model here names the keys the App takes, each of its kind, and lets the engine's other keys be
(`INDEXED`), so a file that does not fit is a file that cannot be read (desk/sources/held.py). A key a reader takes with `.get` is not
required; one it indexes is. These are never the model of an answer."""
from __future__ import annotations

from typing import Any, NotRequired

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import INDEXED, Number
from desk.schemas.pipeline import StepWho
from desk.schemas.run import CitationFailure


# ---- the evidence sheet ------------------------------------------------------------------------------------------------------------------
@with_config(INDEXED)
class EvidenceItem(TypedDict):
    """One thing one check judged: its id and its state, the route it hints at and whether it blocks (null when the agent decides)."""

    item_id: str
    state: str
    route_hint: NotRequired[str | None]
    blocking: NotRequired[bool | None]


@with_config(INDEXED)
class EvidenceCheck(TypedDict):
    """One check of the run, with the items it judged."""

    check_id: str
    name: str
    stream: str
    state: str
    items: list[EvidenceItem]


@with_config(INDEXED)
class EvidenceMarket(TypedDict):
    """A market as the run read it: the SDK's morning and the board show these."""

    mic: str
    region: str
    phase: str
    minutes_to_open: NotRequired[Number | None]
    open_utc: NotRequired[str | None]
    close_utc: NotRequired[str | None]
    captured_at_utc: NotRequired[str | None]
    connectivity_due: NotRequired[bool | None]
    is_valid_day: NotRequired[bool | None]


@with_config(INDEXED)
class EvidenceThread(TypedDict):
    """Items code joined on a shared id."""

    thread_id: str
    key: str
    item_ids: list[str]


@with_config(INDEXED)
class EvidenceSheet(TypedDict):
    """The evidence sheet of a run, as far as the App takes it."""

    checks: list[EvidenceCheck]
    markets: NotRequired[list[EvidenceMarket]]
    threads: NotRequired[list[EvidenceThread]]


# ---- the workflow of the data ------------------------------------------------------------------------------------------------------------
@with_config(INDEXED)
class WorkflowBlock(TypedDict):
    """A phase of the workflow and the numbers of its steps."""

    id: int | str
    name: str
    steps: list[int]
    message: str


@with_config(INDEXED)
class WorkflowStep(TypedDict):
    """A step of the workflow in the words the pipeline shows: who does it, what it is for and what happens without it."""

    n: int
    key: str
    name: str
    who: StepWho
    block: int | str
    plain: str
    production: str | None
    dies_without: str | None


@with_config(INDEXED)
class Workflow(TypedDict):
    """workflow.json: the one line, the blocks and the steps."""

    one_line: str
    blocks: list[WorkflowBlock]
    steps: list[WorkflowStep]


# ---- the number check --------------------------------------------------------------------------------------------------------------------
@with_config(INDEXED)
class CitationCheck(TypedDict):
    """The number check's result. Its failures are passed on as the file has them, so each is exactly a `CitationFailure`."""

    ok: NotRequired[bool]
    status: NotRequired[str]
    counts: NotRequired[dict[str, Number]]
    out_of_date: NotRequired[dict[str, Any] | None]
    explained_by_agent: NotRequired[list[dict[str, Any]]]
    failures: NotRequired[list[CitationFailure]]
