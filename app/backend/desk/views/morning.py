"""GET /morning and GET /version: the morning of a day, with what a decision on it needs."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from desk.views.pieces import changes_view, number_check, run_view

if TYPE_CHECKING:
    from desk.sources import Source

DECISION_KEYS = ("decision", "by", "role", "at", "story_at", "note", "standing")     # of a decision on a draft, when the record has them
CONFIRMATION_KEYS = ("decision", "by", "role", "at", "story_at", "note", "current")     # of a word on an explanation, when on record


def version_answer(source: Source, day: str) -> dict[str, str]:
    """The version of a day: a short text that moves when anything the screens show for it moves."""
    return {"version": source.stamp.version(day)}


def only(record: dict[str, Any] | None, keys: tuple) -> dict[str, Any] | None:
    """The keys of a record that it has, or None for no record."""
    return None if record is None else {key: record[key] for key in keys if key in record}


def draft_rows(drafts: list[dict[str, Any]], looked: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The drafts a person may decide: the text, its digest, what the gate says, and the latest decision on it."""
    states = {draft["name"]: draft["state"] for draft in looked}
    return [{"name": draft["name"], "owner": draft["owner"], "text": draft["text"], "sha256": draft["sha256"],
             "state": states.get(draft["name"], "waiting"), "blocked": draft["blocked"], "out_of_date_note": draft["out_of_date_note"],
             "decision": only(draft["decision"], DECISION_KEYS), "marks": draft["marks"]} for draft in drafts]


def explanation_rows(explained: list[dict[str, Any]], looked: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The agent's explanations a person may confirm: each with its digest, where it stands and the word on it."""
    states = {entry["item_id"]: entry["state"] for entry in looked}
    return [{"item_id": entry["item_id"], "engine_state": entry.get("engine_state"), "finding_id": entry.get("finding_id"),
             "explanation": entry.get("explanation"), "digest": entry["digest"], "state": states.get(entry["item_id"], "waiting"),
             "confirmation": only(entry["confirmation"], CONFIRMATION_KEYS)} for entry in explained]


def morning_answer(source: Source, day: str) -> dict[str, Any]:
    """The morning of a day: the SDK's morning, the run, the agents, the number check, the last recheck and what waits for a decision.
    A part whose file cannot be read is null (`decide`, `run`) or says so (`number_check`), with one sentence in `problems`."""
    version = source.stamp.version(day)     # taken first: what is read below is at least this new
    found = source.run.morning_parts(day)
    parts, looked, damage = found["parts"], found["looked"], found["damage"]
    check = number_check(parts["citation"], damage.get("number_check"))
    decide = None if "decide" in damage else {"drafts": draft_rows(parts["drafts"], looked["drafts"]),
                                              "explanations": explanation_rows(found["explained"], looked["explained"])}
    return {"day": day, "version": version, "morning": found["morning"], "run": run_view(found["record"]), "agent": found["agent"],
            "number_check": check, "changes": changes_view(parts["changes"]), "decide": decide, "threads": found["threads"],
            "problems": [{"part": part, "sentence": sentence} for part, sentence in damage.items()]}
