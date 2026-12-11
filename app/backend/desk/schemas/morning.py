"""GET /morning: the morning of a day and what a decision on it needs (desk/views/morning.py), with the data SDK's morning
(desk/schemas/sdk.py). A part whose file cannot be read is null, and `problems` says why."""
from __future__ import annotations

from typing import NotRequired

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT, AgentStatus, Problem
from desk.schemas.endpoints import DAY, Endpoint
from desk.schemas.judged import DraftMarks
from desk.schemas.run import Changes, NumberCheck, RunInfo
from desk.schemas.sdk import SdkMorning
from desk.schemas.words import DraftState, DraftWord, ExplanationState, ExplanationWord, Standing


@with_config(STRICT)
class DraftDecisionShown(TypedDict):
    """The latest decision on a draft, as the record holds it ("" for a field it lacks). `role` is there when the person had saved one.
    `standing` says whether it still covers the draft's text."""

    decision: DraftWord | None
    by: str
    role: NotRequired[str]
    at: str
    story_at: NotRequired[str]
    note: str
    standing: Standing


@with_config(STRICT)
class DecideDraft(TypedDict):
    """A draft a person may decide: its text and the digest a decision covers, what the gate says, and the judge's marks or null."""

    name: str
    owner: str
    text: str
    sha256: str
    state: DraftState
    blocked: list[str]
    out_of_date_note: str | None
    decision: DraftDecisionShown | None
    marks: DraftMarks | None


@with_config(STRICT)
class ConfirmationShown(TypedDict):
    """The latest word on an explanation, as the record holds it ("" for a field it lacks). `role` and `story_at` are there when the record
    has them. `current` says whether it is still the explanation that was confirmed."""

    decision: ExplanationWord | None
    by: str
    role: NotRequired[str]
    at: str
    story_at: NotRequired[str]
    note: str
    current: bool


@with_config(STRICT)
class DecideExplanation(TypedDict):
    """An explanation of the agents a person may confirm: with the digest a word on it covers."""

    item_id: str
    engine_state: str | None
    finding_id: str | None
    explanation: str | None
    digest: str
    state: ExplanationState
    confirmation: ConfirmationShown | None


@with_config(STRICT)
class Decide(TypedDict):
    """What a decision needs: the drafts and the explanations, each with the digest a decision covers."""

    drafts: list[DecideDraft]
    explanations: list[DecideExplanation]


@with_config(STRICT)
class Thread(TypedDict):
    """Items code joined on a shared id (`key`), so one problem is one line and not three."""

    id: str
    key: str
    item_ids: list[str]


@with_config(STRICT)
class Morning(TypedDict):
    """The morning of a day and what a decision on it needs. `decide` is null, and `problems` says why, when it could not be read."""

    day: str
    version: str
    morning: SdkMorning
    run: RunInfo | None
    agent: AgentStatus
    number_check: NumberCheck
    changes: Changes | None
    decide: Decide | None
    threads: list[Thread]
    problems: list[Problem]

ENDPOINTS = (Endpoint("GET", "/api/morning", Morning, query=(DAY,)),)
