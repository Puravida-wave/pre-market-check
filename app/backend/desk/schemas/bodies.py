"""What a person sends: the body of every change of the contract's table, each exactly the fields its row names ("day"? is a day's name,
absent for the day the App opened on). The routers do not check a body with these (a change takes `ChangeBody` and its endpoint judges
it, with the contract's refusals): they are the API document's word for what the page sends."""
from __future__ import annotations

from typing import Literal, NotRequired

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT
from desk.schemas.words import DraftWord, ExplanationWord, HoldOrTradeWord


@with_config(STRICT)
class PersonBody(TypedDict):
    """A saved person, by name: POST /scheduler/start, /scheduler/stop, /sandbox/reset."""

    by: str


@with_config(STRICT)
class DayActionBody(TypedDict):
    """A saved person, and the day: POST /agents, /agents/stop, /recheck, /tests/score, /tests/path."""

    day: NotRequired[str]
    by: str


@with_config(STRICT)
class ChecksBody(TypedDict):
    """POST /checks: a saved person runs the checks, at the day's own clock or, in sandbox mode, at a time of day `at` (HH:MM)."""

    day: NotRequired[str]
    by: str
    at: NotRequired[str]


@with_config(STRICT)
class SavedRunBody(TypedDict):
    """POST /sandbox/saved-run: the day whose saved run is loaded into the copy."""

    day: NotRequired[str]


@with_config(STRICT)
class BoardDecisionBody(TypedDict):
    """POST /board/decision: hold or trade a market, on the `digest` of the market as the person read it."""

    day: NotRequired[str]
    market: str
    decision: HoldOrTradeWord
    by: str
    digest: str


@with_config(STRICT)
class DraftDecisionBody(TypedDict):
    """POST /drafts/decision: approve or reject a draft, on the `sha256` of the text the person read. `text`, only with an approval, is
    the person's own version of the draft, 1 to 20000 characters: the record keeps it beside the agent's draft, which is never changed."""

    day: NotRequired[str]
    draft: str
    decision: DraftWord
    by: str
    note: NotRequired[str]
    sha256: str
    text: NotRequired[str]


@with_config(STRICT)
class ExplanationDecisionBody(TypedDict):
    """POST /explanations/decision: confirm or refuse one of the agents' explanations, on the `digest` the person read."""

    day: NotRequired[str]
    item_id: str
    decision: ExplanationWord
    by: str
    note: NotRequired[str]
    digest: str


@with_config(STRICT)
class NoteAbout(TypedDict):
    """What a note is about: a market of the board (`mic`), an item of the run (`item_id`) or a draft of the run (its `name`, as To decide
    lists it)."""

    kind: Literal["market", "item", "draft"]
    id: str


@with_config(STRICT)
class NoteBody(TypedDict):
    """POST /notes: a note of 1 to 500 characters under the person's own name."""

    day: NotRequired[str]
    about: NoteAbout
    text: str
    by: str


@with_config(STRICT)
class SettingBody(TypedDict):
    """PUT /settings: one of the desk's limits, `value` as the person typed it (the server reads the number from it)."""

    key: str
    value: str
    by: str
    why: NotRequired[str]


@with_config(STRICT)
class DeskBody(TypedDict):
    """PUT /desk: a person says who they are."""

    name: str
    role: str
    codes: NotRequired[bool]
    by: str


@with_config(STRICT)
class TerminalBody(TypedDict):
    """POST /terminal: one line a saved person runs."""

    day: NotRequired[str]
    line: str
    by: str
