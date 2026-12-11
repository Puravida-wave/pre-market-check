"""The data SDK's morning as GET /morning sends it: `Desk(root).morning(day)` (premarket/sdk.py), as `./pm export <day> --json` prints it.

The SDK's dataclasses hold tuples, so its lists are sequences: a list or a tuple, sent as a list. A leaf the SDK reads with `.get` is
nullable."""
from __future__ import annotations

from collections.abc import Sequence

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT, Number
from desk.schemas.schedule import ScheduledRun
from desk.schemas.words import DraftState, ExplanationState


@with_config(STRICT)
class SourceLine(TypedDict):
    """A file and line a fact rests on."""

    file: str
    line: int


@with_config(STRICT)
class MorningMarket(TypedDict):
    """A market as the SDK reads the run: its region, phase and clock. `minutes_to_open` is negative once the market is open."""

    mic: str
    region: str
    phase: str
    minutes_to_open: Number | None
    open_utc: str | None
    close_utc: str | None
    captured_at_utc: str | None
    connectivity_due: bool | None
    is_valid_day: bool | None


@with_config(STRICT)
class MorningItem(TypedDict):
    """One thing one check judged, with the state code gave it."""

    item_id: str
    check_id: str
    check: str
    stream: str
    state: str
    observed: str
    expected: str
    owner: str
    route_hint: str | None
    blocking: bool | None
    needs_agent_review: bool
    sources: Sequence[SourceLine]


@with_config(STRICT)
class Statement(TypedDict):
    """A fact or a guess of a finding, with the file lines its text points at."""

    text: str
    sources: Sequence[SourceLine]


@with_config(STRICT)
class MorningFinding(TypedDict):
    """What the agents found, as the SDK reads findings.json: `facts` and `guesses` (the finding's hypotheses) stay apart."""

    finding_id: str
    title: str
    state: str
    owner: str
    blocking: bool | None
    scope: str
    observed: str
    expected: str
    facts: Sequence[Statement]
    guesses: Sequence[Statement]
    explanation: str
    next_action: str
    recheck: str
    item_ids: Sequence[str]


@with_config(STRICT)
class MorningDraft(TypedDict):
    """A draft with its decision state, who decided it and when ("" before anyone did), and why the approval gate is closed."""

    name: str
    owner: str
    state: DraftState
    by: str
    at: str
    gate_closed_because: Sequence[str]
    text: str


@with_config(STRICT)
class MorningExplanation(TypedDict):
    """An item the agents explained away, and where a person's word on it stands."""

    item_id: str
    engine_state: str
    finding_id: str | None
    explanation: str
    state: ExplanationState


@with_config(STRICT)
class MorningWaiting(TypedDict):
    """What waits for a person: the drafts by name and the explanations by item."""

    drafts: Sequence[str]
    explanations: Sequence[str]


@with_config(STRICT)
class ScoreLine(TypedDict):
    """A line of a scorecard: how many it got right of how many."""

    label: str
    got: int
    of: int


@with_config(STRICT)
class Scorecard(TypedDict):
    """What a person's score wrote for the day: its lines, each how many it got right of how many, and its text."""

    lines: Sequence[ScoreLine]
    text: str


@with_config(STRICT)
class MorningAgentRun(TypedDict):
    """A run of the agents as runs/agent.log.jsonl records it. `cost_usd` is Claude Code's estimate as a text written by `dollars`
    (premarket/agent/run.py), as `agent_runs` of GET /logs gives it ("$1.23"), or null when no cost is on record: never a number."""

    mode: str
    started_at: str
    finished_at: str
    outcome: str
    duration_s: Number | None
    turns: int | None
    cost_usd: str | None
    note: str
    runtime: str
    models: Sequence[str]
    claude_code_version: str | None
    session_id: str | None
    settings_fingerprint: str | None


@with_config(STRICT)
class SdkMorning(TypedDict):
    """The morning of a day as the data SDK gives it. A day with no run has `has_run` false and empty lists. `item_counts` names only
    the states that have an item."""

    day: str
    has_run: bool
    run_id: str | None
    phase: str | None
    trading_date: str | None
    markets: Sequence[MorningMarket]
    items: Sequence[MorningItem]
    item_counts: dict[str, int]
    findings: Sequence[MorningFinding]
    drafts: Sequence[MorningDraft]
    explanations: Sequence[MorningExplanation]
    waiting: MorningWaiting
    scorecard: Scorecard | None
    next_runs: Sequence[ScheduledRun]
    agent_runs: Sequence[MorningAgentRun]
    notes: Sequence[str]
