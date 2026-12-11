"""GET /feedback: what the desk said: every decision on record, newest first, the notes, and the files of feedback/."""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from desk.views.pieces import Problems

if TYPE_CHECKING:
    from desk.sources import Source
    from desk.sources.feedback import Folder


def newest_first(records: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The records of a file with the newest first."""
    return list(reversed(records))


def learning_view(folder: Folder) -> dict[str, Any]:
    """What the decisions became: how many labelled cases the folder holds, and the changes to a skill that wait for a named person.
    Counts and names only, over every file of the folder: the listing's limit does not cut them."""
    return {"cases": folder.cases, "proposals": [{"path": row["path"], "modified_at": row["modified_at"]} for row in folder.proposals]}


def feedback_answer(source: Source, day: str) -> dict[str, Any]:
    """The desk's feedback for a day: its decisions, confirmations, holds and trades, its notes, and the files of feedback/. A record
    file that cannot be read makes its part null, with one sentence in `problems`."""
    problems, feedback = Problems(), source.feedback
    folder = feedback.folder(source.days.names())
    return {"day": day, "drafts": problems.take("drafts", lambda: newest_first(feedback.drafts(day))),
            "explanations": problems.take("explanations", lambda: newest_first(feedback.explanations(day))),
            "hold_or_trade": problems.take("hold_or_trade", lambda: newest_first(feedback.holds(day))),
            "notes": problems.take("notes", lambda: newest_first(feedback.notes(day))),
            "folder": {"files": folder.files, "left_out": folder.left_out},
            "memory": problems.take("memory", lambda: source.memory.of(day)), "learning": learning_view(folder),
            "problems": problems.list()}
