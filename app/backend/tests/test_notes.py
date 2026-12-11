"""A note (POST /notes): a person's note on a market, an item or a draft of the morning, kept under their own name and role with the time,
in feedback/notes/<day>.json, its desk-log line first; a note changes nothing in the run, and each refusal the contract lists is one plain
sentence, one blocked line and nothing recorded. The hold or trade, the drafts and the explanations are in test_decisions.py."""
from __future__ import annotations

import httpx
import pytest
from deciding_support import (
    ANALYST,
    DRAFT,
    NOTHING_RECORDED,
    change,
    morning_to_decide,
    note_on,
    on_file,
    run_checks,
    save_the_desk,
    what_changed,
)
from desk_support import PRACTICE, UTC_STAMP, desk_log, done, files_of, refused
from fastapi.testclient import TestClient
from premarket.sdk import Desk

from desk.core.context import DeskContext

NOTES = "/api/notes"


@pytest.fixture(autouse=True)
def the_desk(context: DeskContext) -> None:
    """Every test's copy has an analyst, a trader and an engineer saved, as each would save themselves."""
    save_the_desk(context.root)


def post(client: TestClient, context: DeskContext, path: str, body: object) -> httpx.Response:
    return change(client, context, "POST", path, body)


def test_a_note_on_a_market_is_kept_with_the_name_role_and_time(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    answer = done(post(client, context, NOTES, note_on()))
    note = answer["note"]
    assert answer["ok"] is True
    assert (note["id"], note["about"], note["text"], note["by"], note["role"]) == (
        1, {"kind": "market", "id": "XLON"}, "Platform Support is on it.", ANALYST, "aomc_analyst")
    assert UTC_STAMP.fullmatch(note["at"])
    assert on_file(context, "feedback", "notes", f"{PRACTICE}.json") == [note]
    assert [(line["kind"], line["actor"], line["blocked"], line["day"]) for line in desk_log(context.root)] == [
        ("note", ANALYST, False, PRACTICE)]


def test_a_note_on_an_item_counts_on_from_the_last_and_changes_nothing_in_the_run(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    run = files_of(context.root / "runs" / PRACTICE)
    done(post(client, context, NOTES, note_on()))
    item = Desk(context.root).items(PRACTICE)[0].item_id
    second = done(post(client, context, NOTES, note_on(about={"kind": "item", "id": item}, text="Look again after 08:00.")))["note"]
    assert second["id"] == 2
    assert files_of(context.root / "runs" / PRACTICE) == run


def test_a_note_by_somebody_nobody_saved_is_kept_as_typed_with_no_role(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    note = done(post(client, context, NOTES, note_on(by="Visiting Trader")))["note"]
    assert (note["by"], note["role"]) == ("Visiting Trader", None)


@pytest.mark.parametrize("changed", [{"text": ""}, {"text": "   "}, {"text": "x" * 501}, {"text": "bell\x07"}, {"text": 5}, {"text": None},
                                     {"about": {"kind": "thread", "id": "Broker.md"}}, {"about": "XLON"}, {"about": {"kind": "market"}},
                                     {"about": {"kind": "market", "id": 5}}])
def test_a_note_of_the_wrong_size_or_kind_is_refused(client: TestClient, context: DeskContext, changed: dict[str, object]) -> None:
    run_checks(context)
    before = files_of(context.root)
    assert NOTHING_RECORDED in refused(post(client, context, NOTES, note_on(**changed)), 400, "bad_note")
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize("by", [None, "", "NAME", "Your name", 7])
def test_a_note_needs_a_name(client: TestClient, context: DeskContext, by: object) -> None:
    run_checks(context)
    before = files_of(context.root)
    refused(post(client, context, NOTES, note_on(by=by)), 400, "name_needed")
    assert what_changed(context.root, before) == []


def test_a_note_on_a_draft_is_kept_by_the_name_to_decide_lists_it_by(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    run = files_of(context.root / "runs" / PRACTICE)
    named = done(client.get("/api/morning", params={"day": PRACTICE}))["decide"]["drafts"][0]["name"]
    note = done(post(client, context, NOTES, note_on(about={"kind": "draft", "id": named}, text="Ask for a date.")))["note"]
    assert (note["about"], note["text"], note["by"]) == ({"kind": "draft", "id": DRAFT}, "Ask for a date.", ANALYST)
    assert on_file(context, "feedback", "notes", f"{PRACTICE}.json") == [note]
    assert files_of(context.root / "runs" / PRACTICE) == run
    assert f"draft {DRAFT}" in desk_log(context.root)[-1]["text"]


@pytest.mark.parametrize("name", ["Nobody.md", "Broker", "broker.md", "../drafts/Broker.md", "drafts/Broker.md", "Broker.marks.json"])
def test_a_draft_that_to_decide_does_not_list_takes_no_note(client: TestClient, context: DeskContext, name: str) -> None:
    morning_to_decide(context)
    (context.root / "runs" / PRACTICE / "drafts" / "Broker.marks.json").write_text("{}", encoding="utf-8")
    before = files_of(context.root)
    about = {"kind": "draft", "id": name}
    assert NOTHING_RECORDED in refused(post(client, context, NOTES, note_on(about=about)), 404, "not_in_this_run")
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize("about", [{"kind": "market", "id": "XNOPE"}, {"kind": "item", "id": "99:Nobody"}])
def test_a_market_or_an_item_that_is_not_in_this_run_takes_no_note(client: TestClient, context: DeskContext, about: dict[str, str]) -> None:
    run_checks(context)
    before = files_of(context.root)
    assert NOTHING_RECORDED in refused(post(client, context, NOTES, note_on(about=about)), 404, "not_in_this_run")
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize(("changed", "status", "code"), [({"day": "worst_case"}, 409, "no_run"),
                                                         ({"day": "nowhere"}, 404, "day_not_found")])
def test_a_day_with_no_run_or_no_day_takes_no_note(client: TestClient, context: DeskContext, changed: dict[str, object], status: int,
                                                   code: str) -> None:
    run_checks(context)
    before = files_of(context.root)
    refused(post(client, context, NOTES, note_on(**changed)), status, code)
    assert what_changed(context.root, before) == []


def test_a_notes_file_that_cannot_be_read_is_never_written_over(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    notes = context.root / "feedback" / "notes" / f"{PRACTICE}.json"
    notes.parent.mkdir(parents=True, exist_ok=True)
    notes.write_text("not json", encoding="utf-8")
    before = files_of(context.root)
    refused(post(client, context, NOTES, note_on()), 409, "notes_unreadable")
    assert what_changed(context.root, before) == []
