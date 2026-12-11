"""What people decided, as the answers give it: the decisions on drafts (approvals.json), the words on what the agents explained
(confirmations.json) and the holds and trades (board_decisions.json) of a day, read where they are read, in the order they were made.

Each record file is shaped as its answer gives it, a key it lacks as None (desk/sources/held.py `shaped`), and held against the model of
that answer: a file with a value of the wrong kind in a row, or a word nobody uses, is a file that cannot be read, as a file that is not
JSON is, and never a list that looks like "nothing was decided". GET /feedback, GET /overview and GET /morning read them here, so they
say the same of the same file."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from premarket.review.gate import CONFIRMATIONS, explained
from premarket.skills.adoption import decision_standing
from pydantic import TypeAdapter

from desk.schemas.decisions import FeedbackDraft, FeedbackExplanation, FeedbackHold
from desk.sources.files import read_objects
from desk.sources.held import keys_of, shaped, whole

APPROVALS = "approvals.json"
DECISIONS = "board_decisions.json"
OPTIONAL = frozenset({"story_at", "out_of_date"})       # the keys of these rows a record leaves out when it has none
STORY_CLOCK = re.compile(r"\d\d:\d\d")                  # the time of the practice story, such as 07:55
DRAFT_KEYS = keys_of(FeedbackDraft)
EXPLANATION_KEYS = keys_of(FeedbackExplanation)
HOLD_KEYS = keys_of(FeedbackHold)
DRAFTS = TypeAdapter(list[FeedbackDraft])
EXPLANATIONS = TypeAdapter(list[FeedbackExplanation])
HOLDS = TypeAdapter(list[FeedbackHold])


def standing_of(folder: Path, record: dict[str, Any]) -> str:
    """Whether a decision on a draft still covers the draft's text: current, changed or gone. A draft that is not named by a text is not
    there to cover."""
    draft = record.get("draft")
    return str(decision_standing(folder / "drafts", draft if isinstance(draft, str) else None, record.get("sha256")))


def draft_rows(runs: Path, day: str, said: str = "the decisions on drafts") -> list[dict[str, Any]]:
    """Every decision on a draft, oldest first, each with whether it still covers the draft's text and whether the person approved their own
    version of it (`edited`, the server's own: a record from before a person could edit is not edited; `text` that version).
    UnreadableError when approvals.json cannot be read (`said` names what it would have shown, as the screen that asks says it) or is not
    what the answer says of it."""
    folder = runs / day
    rows = [dict(shaped(DRAFT_KEYS, record, OPTIONAL), standing=standing_of(folder, record),
                 edited=record.get("edited") is True) for record in read_objects(folder / APPROVALS, said)]
    return whole(DRAFTS, rows, APPROVALS, "the decisions on drafts")


def digests_of(folder: Path) -> dict[str, str]:
    """{item id: digest} of the agent's explanations as they are now."""
    return {entry["item_id"]: entry["digest"] for entry in explained(folder) if isinstance(entry.get("item_id"), str)}


def explanation_rows(runs: Path, day: str) -> list[dict[str, Any]]:
    """Every word on an explanation of the agent, oldest first, each with whether it is still the explanation that was confirmed.
    UnreadableError when confirmations.json cannot be read or is not what the answer says of it."""
    folder = runs / day
    digests = digests_of(folder)
    rows = []
    for record in read_objects(folder / CONFIRMATIONS, "the confirmations"):
        item = record.get("item_id")
        current = isinstance(item, str) and digests.get(item) == record.get("digest")
        rows.append(dict(shaped(EXPLANATION_KEYS, record, OPTIONAL), current=current))
    return whole(EXPLANATIONS, rows, CONFIRMATIONS, "the confirmations")


def hold_row(record: dict[str, Any]) -> dict[str, Any]:
    """One hold or trade: `at` is the real time it was recorded and `story_at` the practice story's time, when it has one. The workshop
    app's own record keeps the story's time as `at` and the real time as `recorded_at`: it is shown the same way."""
    at, story_at, real = record.get("at"), record.get("story_at"), record.get("recorded_at")
    if real and isinstance(at, str) and STORY_CLOCK.fullmatch(at):
        at, story_at = real, story_at or at
    row = shaped(HOLD_KEYS, record, OPTIONAL)
    row["at"] = at
    if story_at:
        row["story_at"] = story_at
    return row


def hold_rows(runs: Path, day: str) -> list[dict[str, Any]]:
    """Every hold or trade, oldest first. UnreadableError when board_decisions.json cannot be read or is not what the answer says of it."""
    rows = [hold_row(record) for record in read_objects(runs / day / DECISIONS, "the hold or trade decisions")]
    return whole(HOLDS, rows, DECISIONS, "the hold or trade decisions")
