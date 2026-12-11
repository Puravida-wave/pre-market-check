"""GET /desk, and the answers to what a person records: a note, and the sandbox made again."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.practice.common import ApiError

from desk.sources.unreadable import UnreadableError

if TYPE_CHECKING:
    from desk.sources import Source


def desk_answer(source: Source) -> dict[str, Any]:
    """Who is at the desk and what each role may decide, with `problems`: one sentence for the people saved under a name the name rule
    refuses, who cannot decide. Or the refusal that says the desk's file cannot be read."""
    try:
        found = dict(source.config.desk())
        refused = source.config.refused_names()
    except UnreadableError as problem:
        raise ApiError(409, "desk_unreadable", str(problem)) from problem
    found["problems"] = [{"part": "people", "sentence": refused}] if refused else []
    return found


def note_answer(note: dict[str, Any]) -> dict[str, Any]:
    """The answer to a note that was kept."""
    return {"ok": True, "note": note}


def reset_answer(made_at: str) -> dict[str, Any]:
    """The answer to a sandbox that was made again."""
    return {"ok": True, "made_at": made_at}
