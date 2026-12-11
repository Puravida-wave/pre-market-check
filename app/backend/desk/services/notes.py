"""A note a person leaves on a market, an item or a draft of a day's run: feedback/notes/<day>.json, kept apart from every run. A note never
reaches the agents by itself: feedback/ is closed to them, until a person promotes what it says into memory/."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.core.timeutil import now_z
from premarket.practice.common import ApiError, need_note, record_change
from premarket.practice.desk import saved_person
from premarket.practice.runs import need_decider

from desk.services.words import note_left
from desk.sources import Source
from desk.sources.unreadable import UnreadableError

if TYPE_CHECKING:
    from desk.core.context import DeskApp

NOTE_KINDS = ("market", "item", "draft")
NOT_RECORDED = " Nothing was recorded."


def note_fields(body: dict[str, Any]) -> dict[str, Any]:
    """The text and what it is about, from a note's body, or the refusal for a body that is not a note."""
    about, text = body.get("about"), body.get("text")
    plain = isinstance(about, dict) and about.get("kind") in NOTE_KINDS and isinstance(about.get("id"), str) and about["id"]
    if not plain or not isinstance(text, str) or not text.strip():
        raise ApiError(400, "bad_note", "A note is 1 to 500 characters about a market, an item or a draft of the run." + NOT_RECORDED)
    return {"about": {"kind": about["kind"], "id": about["id"]}, "text": need_note(text).strip()}


def need_in_the_run(source: Source, day: str, about: dict[str, str]) -> None:
    """Refuse a note on a day with no run, and a note on a market, an item or a draft the run does not hold. A draft is named as To decide
    lists it (`name` of `decide.drafts` in GET /morning)."""
    if not source.run.has_run(day):
        raise ApiError(409, "no_run", f"There is no run for {day} yet, so there is nothing to write a note on.{NOT_RECORDED}")
    held = {"market": source.run.has_market, "item": source.run.has_item,
            "draft": source.run.has_draft}[about["kind"]]
    if not held(day, about["id"]):
        raise ApiError(404, "not_in_this_run", f"That is not in the run of {day}.{NOT_RECORDED}")


def subject_of(source: Source, about: dict[str, str]) -> str:
    """What the desk log calls what a note is on: a market by the name the board gives it, an item or a draft by its id. A list of markets
    that cannot be read is UnreadableError."""
    return source.config.market_name(about["id"]) if about["kind"] == "market" else about["id"]


def add_note(app: DeskApp, day: str, body: dict[str, Any]) -> dict[str, Any]:
    """Leave a note on a market, an item or a draft of the day's run, under the person's own name, and answer it. The notes file is read,
    and written whole, under its lock and the day's lock, and a file that cannot be read is left as it is."""
    by = need_decider(body)
    fields = note_fields(body)
    source = app.source
    with app.day_lock(day):
        need_in_the_run(source, day, fields["about"])
        who = saved_person(app, by)
        name, role = (who["name"], who.get("role")) if who else (by, None)
        try:
            words = note_left(fields["about"]["kind"], subject_of(source, fields["about"]))
            with source.notes.prepare(day, fields, (name, role), now_z()) as change:
                record_change(app, change, name, "note", words, scenario=day)
        except UnreadableError as problem:
            raise ApiError(409, "notes_unreadable", f"{problem}{NOT_RECORDED}") from problem
    return change.record
