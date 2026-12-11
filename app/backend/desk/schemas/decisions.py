"""The area `decisions`: what the desk said and who is at it (docs/dashboard/contract.md).

GET /feedback (desk/views/feedback.py), GET /feedback/file (desk/sources/feedback.py `read_row`), GET and PUT /desk
(views/desk.py, premarket/core/people.py), GET /history (views/history.py), and the decisions: POST /board/decision (answered by the board,
desk/schemas/board.py), POST /drafts/decision (premarket/review/approve.py), POST /explanations/decision (premarket/review/gate.py) and POST
/notes
(desk/sources/notes.py). A leaf a view takes from a record file with `.get` is nullable: the page shows what the file holds."""
from __future__ import annotations

from typing import Literal, NotRequired

from pydantic import JsonValue, with_config
from typing_extensions import TypedDict

from desk.schemas.board import Board
from desk.schemas.bodies import BoardDecisionBody, DeskBody, DraftDecisionBody, ExplanationDecisionBody, NoteAbout, NoteBody
from desk.schemas.common import STRICT, Person, Problem, Role
from desk.schemas.endpoints import DAY, Endpoint
from desk.schemas.endpoints import Field as QueryField
from desk.schemas.words import DraftWord, ExplanationWord, HoldOrTradeWord, Standing


# ---- GET /feedback: every decision on record, newest first -------------------------------------------------------------------------------
@with_config(STRICT)
class OutOfDate(TypedDict):
    """What the number check said was out of date when a person decided on a draft: the settings changed since the run, and the items."""

    settings: list[str]
    items: list[str]


@with_config(STRICT)
class FeedbackDraft(TypedDict):
    """A decision on a draft, from runs/<day>/approvals.json, and whether it still covers the draft's text. `story_at` is there when the
    record holds the story's time; `out_of_date` when the person decided while the number check said findings were out of date. `edited`
    is true when the person approved their own version of the draft, which is `text`; the agent's draft is untouched, and `standing`
    still describes it."""

    draft: str | None
    decision: DraftWord | None
    by: str | None
    role: str | None
    at: str | None
    story_at: NotRequired[str]
    note: str | None
    standing: Standing
    out_of_date: NotRequired[OutOfDate]
    edited: bool
    text: str | None


@with_config(STRICT)
class FeedbackExplanation(TypedDict):
    """A word on an explanation of the agent, from runs/<day>/confirmations.json. `current` is false when the explanation changed after
    it."""

    item_id: str | None
    finding_id: str | None
    engine_state: str | None
    decision: ExplanationWord | None
    by: str | None
    role: str | None
    at: str | None
    story_at: NotRequired[str]
    note: str | None
    current: bool


@with_config(STRICT)
class FeedbackHold(TypedDict):
    """A hold or trade on a market, from runs/<day>/decisions.json: `at` the real time it was recorded, `story_at` the story's time."""

    market: str | None
    decision: HoldOrTradeWord | None
    by: str | None
    role: str | None
    at: str | None
    story_at: NotRequired[str]


@with_config(STRICT)
class FeedbackNote(TypedDict):
    """A note of the day as its record file holds it."""

    id: int | None
    about: NoteAbout | None
    text: str | None
    by: str | None
    role: str | None
    at: str | None


@with_config(STRICT)
class FeedbackFile(TypedDict):
    """A file of feedback/ in the listing, without its content. `day` is the day its path names; `modified_at` and `problem` say when it
    could not be looked at."""

    path: str
    kind: Literal["case", "proposal", "note", "other"]
    format: Literal["json", "text"]
    bytes: int
    modified_at: str | None
    day: str | None
    too_big: bool
    problem: str | None


@with_config(STRICT)
class FeedbackFolder(TypedDict):
    """The files of feedback/ other than the notes, and how many more there were than are listed."""

    files: list[FeedbackFile]
    left_out: int


@with_config(STRICT)
class MemorySource(TypedDict):
    """The file and line an open issue was taken from."""

    file: str
    line: int


@with_config(STRICT)
class MemoryIssue(TypedDict):
    """An open issue a person approved, from memory/<day>.json, each field as the file holds it."""

    issue_id: str | None
    item_ids: list[str] | None
    text: str | None
    source: MemorySource | None
    opened_on: str | None
    recheck_before: str | None
    approved_by: str | None
    approved_at: str | None


@with_config(STRICT)
class Memory(TypedDict):
    """The day's memory: whether it is the workshop's example, and its open issues."""

    example: bool
    issues: list[MemoryIssue]


@with_config(STRICT)
class Proposal(TypedDict):
    """A change to a skill that waits for a named person, under feedback/proposals/."""

    path: str
    modified_at: str | None


@with_config(STRICT)
class Learning(TypedDict):
    """What the decisions became: how many labelled cases feedback/ holds, and the proposals. Counts and names only."""

    cases: int
    proposals: list[Proposal]


@with_config(STRICT)
class Feedback(TypedDict):
    """What the desk said for a day. A record file that cannot be read makes its part null, with one sentence in `problems`; `memory` is
    null too when the day has no memory file."""

    day: str
    drafts: list[FeedbackDraft] | None
    explanations: list[FeedbackExplanation] | None
    hold_or_trade: list[FeedbackHold] | None
    notes: list[FeedbackNote] | None
    folder: FeedbackFolder
    problems: list[Problem]
    memory: Memory | None
    learning: Learning


@with_config(STRICT)
class FeedbackFileContents(FeedbackFile):
    """GET /feedback/file: one file of the listing with its content, its JSON parsed (`document`, `text` null) or its text (`document`
    null). Neither is there when the file is too big or could not be read, and `problem` says why."""

    document: JsonValue
    text: str | None


# ---- GET and PUT /desk -------------------------------------------------------------------------------------------------------------------
@with_config(STRICT)
class Desk(TypedDict):
    """Who is at the desk and what each role may decide. `problems` names the people saved under a name the name rule refuses, who are
    left out of `people`."""

    people: list[Person]
    roles: dict[str, Role]
    problems: list[Problem]


# ---- GET /history ------------------------------------------------------------------------------------------------------------------------
@with_config(STRICT)
class HistoryTable(TypedDict):
    """One of the twelve tables of the history, with its rows."""

    table: str
    rows: int


@with_config(STRICT)
class HistoryRow(TypedDict):
    """A row of the history, newest first, with one plain line for what it records."""

    seq: int
    table: str
    at: str
    source: str
    what: str


@with_config(STRICT)
class Sealed(TypedDict):
    """The sealed files of the history so far, and the last row they hold."""

    files: int
    last_seq: int


@with_config(STRICT)
class KeptHistory(TypedDict):
    """The record kept for good, one page of 25 rows. A part that cannot be read is null with its sentence in `problems`; `sealed` is null
    too while nothing is sealed."""

    where: str | None
    intact: bool | None
    sentence: str | None
    rows: int | None
    tables: list[HistoryTable] | None
    latest: list[HistoryRow] | None
    page: int
    pages: int
    sealed: Sealed | None
    problems: list[Problem]


# ---- POST /drafts/decision, /explanations/decision, /notes -------------------------------------------------------------------------------
@with_config(STRICT)
class DraftDecision(TypedDict):
    """A decision on a draft as it was recorded: the draft's sha256 it covers, and the role the person had saved (null on the command
    line, which is not gated). `edited` is true when the person approved their own version, kept as `text` with its `text_sha256`; it is
    false, with `text` null, when they approved the draft as the agent wrote it or rejected it."""

    draft: str
    sha256: str
    decision: DraftWord
    by: str
    role: str | None
    at: str
    note: str
    story_at: NotRequired[str]
    out_of_date: NotRequired[OutOfDate]
    edited: bool
    text: str | None
    text_sha256: NotRequired[str]


@with_config(STRICT)
class DraftDecided(TypedDict):
    """POST /drafts/decision: the decision as it was recorded."""

    ok: Literal[True]
    record: DraftDecision


@with_config(STRICT)
class ExplanationDecision(TypedDict):
    """A word on an explanation as it was recorded, with the explanation's digest it covers."""

    item_id: str
    finding_id: str | None
    engine_state: str | None
    digest: str
    decision: ExplanationWord
    by: str
    role: str | None
    at: str
    note: str
    story_at: NotRequired[str]


@with_config(STRICT)
class ExplanationDecided(TypedDict):
    """POST /explanations/decision: the word on the explanation as it was recorded."""

    ok: Literal[True]
    record: ExplanationDecision


@with_config(STRICT)
class Note(TypedDict):
    """A note as it was kept: its number in the day, what it is about, and the role the person had saved."""

    id: int
    about: NoteAbout
    text: str
    by: str
    role: str | None
    at: str


@with_config(STRICT)
class NoteKept(TypedDict):
    """POST /notes: the note as it was kept."""

    ok: Literal[True]
    note: Note


FEEDBACK_FILE = QueryField("path", "A file's path in the feedback folder, as the listing of GET /feedback gives it.")
PAGE = QueryField("page", "The page of the history, from 1, 25 rows a page, newest first. Without it, the first.")
ENDPOINTS = (
    Endpoint("GET", "/api/feedback", Feedback, query=(DAY,)),
    Endpoint("GET", "/api/feedback/file", FeedbackFileContents, query=(FEEDBACK_FILE,)),
    Endpoint("GET", "/api/desk", Desk),
    Endpoint("PUT", "/api/desk", Desk, body=DeskBody),
    Endpoint("GET", "/api/history", KeptHistory, query=(DAY, PAGE)),
    Endpoint("POST", "/api/board/decision", Board, body=BoardDecisionBody),
    Endpoint("POST", "/api/drafts/decision", DraftDecided, body=DraftDecisionBody),
    Endpoint("POST", "/api/explanations/decision", ExplanationDecided, body=ExplanationDecisionBody),
    Endpoint("POST", "/api/notes", NoteKept, body=NoteBody),
)
