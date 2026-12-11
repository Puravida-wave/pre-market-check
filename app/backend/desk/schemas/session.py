"""The answers a page needs to start: GET /session, /start, /meta and /version (docs/dashboard/contract.md)."""
from __future__ import annotations

from typing import NotRequired

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT, AgentStage, Limit, Person, Problem, Role


@with_config(STRICT)
class Session(TypedDict):
    """The token of this launch, for a development server whose page is served elsewhere."""

    token: str


@with_config(STRICT)
class Place(TypedDict):
    """A place that runs, with its address: the App, or Practice."""

    id: str
    title: str
    sentence: str
    url: str
    mode: NotRequired[str]


@with_config(STRICT)
class Start(TypedDict):
    """The places that run: where a person may start."""

    places: list[Place]


@with_config(STRICT)
class Day(TypedDict):
    """A day of the list: its name, what it is about, its trading date, whether it has a run, and whether it is a day of the
    workshop's sample data."""

    name: str
    about: str | None
    trading_date: str | None        # None for a day's folder the engine cannot list
    has_run: bool
    sample: bool


@with_config(STRICT)
class Card(TypedDict):
    """The job card of the desk: who owns the morning, who stands in, by when it is ready, what happens if it is late and where it
    goes."""

    owner: str
    deputy: str
    ready_by: str
    if_late: str
    delivered_to: str


@with_config(STRICT)
class SandboxMade(TypedDict):
    """When the sandbox's copy was made."""

    made_at: str


@with_config(STRICT)
class Meta(TypedDict):
    """What the page needs to start. A part that cannot be read is null and `problems` says why. `owners` is null too when the routing
    table cannot be read (desk/views/meta.py), which the contract's row does not say yet."""

    app: str
    mode: str
    day: str
    days: list[Day]
    states: list[str]
    owners: list[str] | None
    roles: dict[str, Role] | None
    people: list[Person] | None
    card: Card | None
    limits: list[Limit] | None
    agent_stage: AgentStage | None
    sandbox: SandboxMade | None
    problems: list[Problem]


@with_config(STRICT)
class Version(TypedDict):
    """A short text that changes when anything the screens show for the day changes."""

    version: str
