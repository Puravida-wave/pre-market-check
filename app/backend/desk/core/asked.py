"""What an endpoint reads from what it was asked, as every endpoint reads it: the day a request is about, the JSON object a change sent, the
digest a decision carries, the page of the history and the order of the timeline; and a refusal of the seam as the answer it is. Every
field comes as text, as the address gave it, and is judged here or by the seam, in the engine's words; FastAPI itself never refuses a
field."""
from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from types import MappingProxyType
from typing import TYPE_CHECKING, Any, TypeVar

from premarket.practice.common import need_object

from desk.core.refusals import digest_needed, not_a_page, not_an_order, seam_refused
from desk.sources.unreadable import RefusedError

if TYPE_CHECKING:
    from desk.core.context import DeskApp

T = TypeVar("T")
PAGE = re.compile(r"[0-9]{1,9}")
FIRST_PAGE = "1"
ORDERS = MappingProxyType({"oldest": False, "newest": True})     # the order of the timeline: newest first or not


def from_seam(ask: Callable[[], T]) -> T:
    """What `ask()` answers from the seam, or the refusal the seam gave, as an answer."""
    try:
        return ask()
    except RefusedError as problem:
        raise seam_refused(problem) from problem


def day_named(app: DeskApp, named: object) -> str:
    """The day a request is about: the day it names, else the day the App opened on. Refuses a name that is not a day's name (400) and a
    day that is not there (404)."""
    return from_seam(lambda: app.source.days.named(named if named is not None else app.opening_day))


def day_of(app: DeskApp, fields: Mapping[str, object]) -> str:
    """The day a change is about: the `day` its body names, else the day the App opened on."""
    return day_named(app, fields.get("day"))


def body_of(body: object) -> dict[str, Any]:
    """The JSON object a change sent, or the refusal for a body that is not one."""
    found: dict[str, Any] = need_object(body)
    return found


def optional_body_of(body: object) -> dict[str, Any]:
    """The JSON object a tool sent, or an empty one when it sent none."""
    return body_of(body if body is not None else {})


def need_digest(fields: Mapping[str, object], key: str, code: str, what: str) -> str:
    """The digest of what a person read, which every decision carries: a text, the one the page was given. Without it the decision is
    refused (400, `code`), because it would not say what was decided on."""
    shown = fields.get(key)
    if not isinstance(shown, str) or not shown.strip():
        raise digest_needed(code, what, key)
    return shown


def newest_first(order: str | None) -> bool:
    """Whether a request asks for the timeline newest first: `newest`; `oldest`, or no order, is oldest first. Any other word is 400
    `bad_order`."""
    if order is None:
        return False
    if order not in ORDERS:
        raise not_an_order()
    return ORDERS[order]


def page_asked(page: str | None) -> int:
    """The page of the history a request asks for, 1 when it names none. Anything but a whole number from 1 is 400 `bad_page`."""
    named = FIRST_PAGE if page is None else page
    if not PAGE.fullmatch(named) or int(named) < 1:
        raise not_a_page()
    return int(named)
