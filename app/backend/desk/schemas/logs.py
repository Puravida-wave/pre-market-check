"""The logs of a day (docs/dashboard/contract.md): GET /logs (desk/views/logs.py, and the timeline of views/timeline.py) and
GET /logs/export, the timeline as JSON lines to download. A line of a log file is shown as the file holds it, so a field the view takes from
it with `.get` is nullable."""
from __future__ import annotations

from typing import Literal

from pydantic import JsonValue, with_config
from typing_extensions import TypeAliasType, TypedDict

from desk.schemas.common import STRICT, Number, Problem
from desk.schemas.endpoints import DAY, JSON_LINES, Endpoint, Field
from desk.schemas.schedule import Schedule
from desk.schemas.stage import AgentRunLimits


@with_config(STRICT)
class CallEvent(TypedDict):
    """A call of the guard's log in the workshop app's words. `n` is where its line starts in the log; a blocked call's `detail` is the
    guard's reason; `day` is the day the call names."""

    n: int
    ts: str | None
    actor: str
    kind: str
    text: str
    detail: str | None
    blocked: bool
    day: str | None


@with_config(STRICT)
class Calls(TypedDict):
    """The end of the guard's log: the calls, how many were read and blocked, whether there is more before them, and its size."""

    events: list[CallEvent]
    read: int
    blocked: int
    truncated: bool
    bytes: int
    limit_bytes: int


@with_config(STRICT)
class AgentRunRecord(TypedDict):
    """A run of the agents on the day, oldest first, from runs/agent.log.jsonl. The amounts are texts ("$0.42"), and `cost_usd` is Claude
    Code's estimate, not a bill. `time_used` is how long it took and `time_allowed` the time its limits gave it, both in the same words
    ("9 min", "20 min"), each null when the record holds none."""

    day: str | None
    mode: str | None
    started_at: str | None
    finished_at: str | None
    outcome: str | None
    duration_s: Number | None
    time_used: str | None
    time_allowed: str | None
    turns: int | None
    cost_usd: str | None
    note: str | None
    runtime: str | None
    models: list[str] | None
    claude_code_version: str | None
    session_id: str | None
    settings_fingerprint: str | None
    limits: AgentRunLimits | None


@with_config(STRICT)
class DeskEvent(TypedDict):
    """What a person did in the App, from the desk log."""

    ts: str | None
    actor: str | None
    kind: str | None
    text: str | None
    detail: str | None
    blocked: bool
    day: str | None


@with_config(STRICT)
class DeskLog(TypedDict):
    """The end of the desk log, newest last, and whether it is full: when it is, every change is refused until a person moves it away."""

    events: list[DeskEvent]
    truncated: bool
    full: bool
    bytes: int
    limit_bytes: int


@with_config(STRICT)
class TimelineStep(TypedDict):
    """The step of the workflow a row belongs to."""

    n: int
    name: str


@with_config(STRICT)
class TimelineDetail(TypedDict):
    """What the panel beside the timeline shows of a row: a part nobody recorded is null, and the panel says it is not recorded. Today no
    receipt is on file for anything and which finding used a row is not recorded, so both are null. `read` is the row or rows an item
    cites, as its evidence records them."""

    action: str | None
    target: str | None
    guard: str | None
    receipt: str | None
    used_in: str | None
    read: JsonValue


@with_config(STRICT)
class TimelineRow(TypedDict):
    """One thing that happened on the day, oldest first, numbered from 1: where it comes from, whether code, the agents or a person did it,
    the button of the Logs tab it answers to, how it ended and the step it belongs to. `ref` is the key of the line of the guard's log
    (`g<offset>`) or the desk log (`d<offset>`) a row was read from, where that line begins in its log; GET /live gives the same line the
    same `ref`. It is null for a row read from no line of those two logs. `reference` is what a person copies, not a key."""

    n: int
    at: str | None
    source: Literal["checks", "agents", "scheduler", "calls", "desk"]
    who: str | None
    text: str
    kind: Literal["code", "ai", "person"]
    group: Literal["reads", "checks", "ai", "people"] | None
    blocked: bool
    result: str | None
    step: TimelineStep | None
    reference: str | None
    detail: TimelineDetail | None
    ref: str | None


@with_config(STRICT)
class Logs(TypedDict):
    """The logs of a day. A schedule that cannot be read is null with its sentence in `schedule_problem`. A log that cannot be read makes
    its part (`calls`, `agent_runs`, `desk`) null with its sentence in `problems`, and its rows are not in `timeline`. `timeline` is oldest
    first, or newest first when the query asks for `newest` (ORDER); each row keeps its `n`, its place from the oldest."""

    calls: Calls | None
    agent_runs: list[AgentRunRecord] | None
    schedule: Schedule | None
    schedule_problem: str | None
    desk: DeskLog | None
    problems: list[Problem]
    timeline: list[TimelineRow]


@with_config(STRICT)
class ExportHead(TypedDict):
    """The first line of the export: the day, its run (null before the checks have run), when it was written and the App's mode."""

    day: str
    run: str | None
    written_at: str
    mode: str


ExportLine = TypeAliasType("ExportLine", ExportHead | TimelineRow)
"""A line of GET /logs/export: the head first, then one row of the timeline a line."""

ORDER = Field("order", "The order of the timeline: `oldest` first, or `newest` first. Without it, oldest first.")

ENDPOINTS = (
    Endpoint("GET", "/api/logs", Logs, query=(DAY, ORDER)),
    Endpoint("GET", "/api/logs/export", ExportLine, query=(DAY,), media_type=JSON_LINES),
)
