"""The shapes more than one answer has, and how every response model is written.

A response model is a TypedDict that pydantic checks strictly (`@with_config(STRICT)`): exactly the keys of the contract's row in
app/contract/keys.json, no more (extra="forbid"), each of the type its view gives it, and no conversion
(strict). The table's language maps to it like this:

    "a": "*"           a: str           (or the type the view gives; a leaf the view can leave empty is `X | None`)
    "a?": ...          a: NotRequired[X]                    the key may be absent
    "a|null": ...      a: X | None                          null stays null
    "a": [...]         a: list[X]           "a": {"*": ...}   a: dict[str, X]

A TypedDict keeps the answer the dict its view built, so the key that may be absent stays absent, and the OpenAPI document says so.
An answer that does not fit its model is a bug, and the wall answers it 500 `internal`; tests/join/test_schemas.py holds every model to
the table and to every answer recorded under contract/real/."""
from __future__ import annotations

from typing import NotRequired

from pydantic import ConfigDict, with_config
from typing_extensions import TypedDict

STRICT = ConfigDict(extra="forbid", strict=True)
INDEXED = ConfigDict(extra="allow", strict=True)
"""For a file the engine writes whole and the App reads in part (desk/schemas/engine_files.py): the keys the App takes are held, each of
its kind, and the keys it does not take are the engine's own and are let be. It is never the model of an answer."""
Number = int | float     # a number the view gives as it has it: 1 stays 1, 0.85 stays 0.85


@with_config(STRICT)
class Problem(TypedDict):
    """A part of an answer that could not be read: the part is null, and this says why."""

    part: str
    sentence: str


@with_config(STRICT)
class RefusalDetail(TypedDict):
    """What a refusal says: its snake_case code and one plain sentence."""

    code: str
    message: str


@with_config(STRICT)
class Refusal(TypedDict):
    """Every refusal and every error: a snake_case code and one plain sentence."""

    error: RefusalDetail


@with_config(STRICT)
class Role(TypedDict):
    """A role of the desk: its label and what a person in it may do."""

    label: str
    may: list[str]


@with_config(STRICT)
class Person(TypedDict):
    """A person at the desk (GET /meta, /controls, /desk)."""

    name: str
    role: str
    codes: bool
    set_at: str
    story_at: NotRequired[str]


@with_config(STRICT)
class Limit(TypedDict):
    """A limit as GET /meta gives it. GET /controls adds `why` and `file`."""

    key: str
    label: str
    value: Number | None
    unit: NotRequired[str]
    set_by: str
    set_at: str
    story_at: NotRequired[str]


@with_config(STRICT)
class AgentStage(TypedDict):
    """Whether the agents may work at this stage of the workshop, and why not."""

    enabled: bool
    reason: str | None


@with_config(STRICT)
class AgentStatus(TypedDict):
    """The agents' state for a day, as the board reads it (GET /board, /morning)."""

    state: str
    reason: str
    at: NotRequired[str]
    saved: NotRequired[bool]
