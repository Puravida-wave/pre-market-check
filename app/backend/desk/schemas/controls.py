"""How the desk controls the system (docs/dashboard/contract.md): GET /controls (desk/views/controls.py), each part read from
the file that holds it, and PUT /settings, a person setting one of the desk's limits (premarket/core/settings.py `view_of`). A part that
cannot
be read is null, and one sentence in `problems` says why."""
from __future__ import annotations

from typing import Literal

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.bodies import SettingBody
from desk.schemas.common import STRICT, AgentStage, Limit, Person, Problem, Role
from desk.schemas.endpoints import DAY, Endpoint
from desk.schemas.schedule import Schedule
from desk.schemas.stage import AgentBrief, RunLimits


@with_config(STRICT)
class ControlsLimit(Limit):
    """A limit as GET /controls shows it, and as PUT /settings answers the one a person set: why it was set, and the file that holds it."""

    why: str
    file: str


@with_config(STRICT)
class BlockingMarket(TypedDict):
    """A market of config/blocking.json, and the other MICs it also answers to."""

    mic: str
    name: str
    also: list[str]


@with_config(STRICT)
class Blocking(TypedDict):
    """What stops a market: the markets, and the checks that block or are only exceptions, each with its sentence, by the check's id."""

    markets: list[BlockingMarket]
    blocks: dict[str, str]
    exceptions: dict[str, str]


@with_config(STRICT)
class OwnerRoute(TypedDict):
    """A route of config/routing.json and who owns it."""

    route: str
    owner: str


@with_config(STRICT)
class LockedAction(TypedDict):
    """What the agents can never do: the action, the guard hook's sentence for it, and the deny rule that holds it."""

    action: str
    hook: str
    deny: str


@with_config(STRICT)
class JobCard(TypedDict):
    """Who owns the checks, their deputy, the time the desk must be ready by, and what happens if it is late."""

    owner: str
    deputy: str
    ready_by: str
    if_late: str


@with_config(STRICT)
class Wall(TypedDict):
    """A wall of the harness as it stands now: what it holds, what holds it, whether it holds, and the sentence that says so."""

    part: str
    holds: str
    held_by: list[Literal["hook", "rule", "setting", "code"]]
    ok: bool
    sentence: str


@with_config(STRICT)
class SpendLast(TypedDict):
    """The last run on record: when it started, what it cost (a text, Claude Code's estimate), its turns and minutes, and how it ended."""

    at: str | None
    cost_usd: str | None
    turns: int | None
    minutes: float | None
    outcome: str | None


@with_config(STRICT)
class Usage(TypedDict):
    """Whether the agents' work is used, as `python3 -m premarket usage` says it: its state, and the whole verdict as a sentence."""

    state: Literal["never used", "run but not used", "dormant", "alive"]
    sentence: str


@with_config(STRICT)
class Spend(TypedDict):
    """What the runs of the agents have cost: the budget of one run, the runs on record, the last, and the total of the costs on record
    (null when none is). Amounts are texts written as money."""

    budget_per_run_usd: str | None
    runs: int
    last: SpendLast | None
    total_usd: str | None
    usage: Usage


@with_config(STRICT)
class Handover(TypedDict):
    """Whether the note for the people who would run it for real is written (runs/handover.md), and when."""

    written: bool
    at: str | None
    path: str


@with_config(STRICT)
class Controls(TypedDict):
    """How the desk controls the system for a day. A schedule that cannot be read is null with its sentence in `schedule_problem`."""

    limits: list[ControlsLimit] | None
    alert_levels: list[str] | None
    blocking: Blocking | None
    owners: list[OwnerRoute] | None
    roles: dict[str, Role] | None
    people: list[Person] | None
    locked_actions: list[LockedAction] | None
    agent_stage: AgentStage | None
    run_limits: RunLimits | None
    schedule: Schedule | None
    schedule_problem: str | None
    job_card: JobCard | None
    has_answer_key: bool
    problems: list[Problem]
    harness: list[Wall] | None
    agents: list[AgentBrief] | None
    spend: Spend | None
    handover: Handover | None


ENDPOINTS = (
    Endpoint("GET", "/api/controls", Controls, query=(DAY,)),
    Endpoint("PUT", "/api/settings", ControlsLimit, body=SettingBody),
)
