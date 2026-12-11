"""The area `feedback` (desk/api/feedback.py): what the desk said. The join (tests/join/) holds what the capture records of GET /feedback
and GET /feedback/file; every decision on record shows newest first; a record that cannot be read is null with its sentence, never an empty
list; a file of the feedback folder opens only by a path the listing gave. Every file a test makes is in the context's copy."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import httpx
import pytest
from deciding_support import ANALYST, DRAFT, TRADER, change, draft_digest, morning_to_decide, run_checks, save_the_desk, write_draft
from desk_support import PRACTICE, changed_between, done, files_of, not_a_day, refused
from fastapi.testclient import TestClient

from desk.core.context import DeskContext

PARTS = ("drafts", "explanations", "hold_or_trade", "notes")
ROW_KEYS = ["bytes", "day", "format", "kind", "modified_at", "path", "problem", "too_big"]      # a file of the folder, as the contract says


def feedback(client: TestClient, day: str = PRACTICE) -> dict[str, Any]:
    found: dict[str, Any] = done(client.get("/api/feedback", params={"day": day}))
    return found


def opened(client: TestClient, path: str) -> httpx.Response:
    return client.get("/api/feedback/file", params={"path": path})


def put_file(context: DeskContext, relative: str, content: str | bytes) -> Path:
    path = context.root / "feedback" / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")
    return path


# ---- the records -------------------------------------------------------------------------------------------------------------------
def test_a_day_with_nothing_decided_has_every_list_empty_and_no_problem(client: TestClient) -> None:
    found = feedback(client)
    assert found["day"] == PRACTICE
    assert [found[part] for part in (*PARTS, "problems")] == [[], [], [], [], []]
    assert sorted(found["folder"]) == ["files", "left_out"]


def test_every_decision_on_a_draft_shows_newest_first_with_whether_it_still_stands(client: TestClient, context: DeskContext) -> None:
    save_the_desk(context.root)
    morning_to_decide(context)
    for decision, note in (("rejected", "First look."), ("approved", "Second look.")):
        body = {"day": PRACTICE, "draft": DRAFT, "by": ANALYST, "decision": decision, "note": note, "sha256": draft_digest(context)}
        assert change(client, context, "POST", "/api/drafts/decision", body).status_code == 200
    drafts = feedback(client)["drafts"]
    assert [(row["draft"], row["decision"], row["note"]) for row in drafts] == [(DRAFT, "approved", "Second look."),
                                                                                  (DRAFT, "rejected", "First look.")]
    assert (drafts[0]["by"], drafts[0]["role"], drafts[0]["standing"]) == (ANALYST, "aomc_analyst", "current")
    assert [(row["edited"], row["text"]) for row in drafts] == [(False, None), (False, None)]
    write_draft(context.root, DRAFT, "# To Broker\n\nChanged after.\n")
    assert feedback(client)["drafts"][0]["standing"] == "changed"


def test_an_approval_of_a_persons_own_version_shows_it_and_standing_still_describes_the_agents_draft(client: TestClient,
                                                                                                      context: DeskContext) -> None:
    save_the_desk(context.root)
    morning_to_decide(context)
    mine = "# To Broker\n\nOne line.\nMine too.\n"
    body = {"day": PRACTICE, "draft": DRAFT, "by": ANALYST, "decision": "approved", "note": "", "sha256": draft_digest(context),
            "text": mine}
    assert change(client, context, "POST", "/api/drafts/decision", body).status_code == 200
    row = feedback(client)["drafts"][0]
    assert (row["edited"], row["text"], row["standing"]) == (True, mine, "current")
    write_draft(context.root, DRAFT, "# To Broker\n\nChanged after.\n")
    row = feedback(client)["drafts"][0]
    assert (row["edited"], row["text"], row["standing"]) == (True, mine, "changed")


def test_a_decision_from_before_a_person_could_edit_is_not_edited(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    old = {"draft": DRAFT, "sha256": draft_digest(context), "decision": "approved", "by": ANALYST, "role": "aomc_analyst",
           "at": "2026-11-04T07:50:00Z", "note": ""}
    (context.root / "runs" / PRACTICE / "approvals.json").write_text(json.dumps([old]), encoding="utf-8")
    row = feedback(client)["drafts"][0]
    assert (row["edited"], row["text"]) == (False, None)


def test_a_note_on_a_draft_is_listed_with_the_other_notes(client: TestClient, context: DeskContext) -> None:
    save_the_desk(context.root)
    morning_to_decide(context)
    body = {"day": PRACTICE, "about": {"kind": "draft", "id": DRAFT}, "text": "Ask for a date.", "by": ANALYST}
    assert change(client, context, "POST", "/api/notes", body).status_code == 200
    assert [(row["about"], row["text"]) for row in feedback(client)["notes"]] == [({"kind": "draft", "id": DRAFT}, "Ask for a date.")]


def test_every_hold_or_trade_and_every_note_shows_newest_first(client: TestClient, context: DeskContext) -> None:
    save_the_desk(context.root)
    run_checks(context)
    for decision in ("hold", "trade"):
        market = next(found for found in client.get("/api/board?day=practice").json()["markets"] if found["mic"] == "XLON")
        body = {"day": PRACTICE, "market": "XLON", "decision": decision, "by": TRADER, "digest": market["digest"]}
        assert change(client, context, "POST", "/api/board/decision", body).status_code == 200
    for text in ("First.", "Second."):
        body = {"day": PRACTICE, "about": {"kind": "market", "id": "XLON"}, "text": text, "by": ANALYST}
        assert change(client, context, "POST", "/api/notes", body).status_code == 200
    found = feedback(client)
    assert [(row["market"], row["decision"], row["role"]) for row in found["hold_or_trade"]] == [
        ("XLON", "trade", "execution_trader"), ("XLON", "hold", "execution_trader")]
    assert "recorded_at" not in found["hold_or_trade"][0]
    assert [row["text"] for row in found["notes"]] == ["Second.", "First."]
    assert [row["path"] for row in found["folder"]["files"] if "notes" in row["path"]] == []      # the notes are not listed again


def test_a_key_a_note_lacks_on_file_is_null_never_left_out(client: TestClient, context: DeskContext) -> None:
    """The contract: a key a row copies from its record is null when the record lacks it; only `story_at` and `out_of_date` are left out.
    A note written by hand, or by an older App, may lack its `at` and its `role`."""
    kept = {"id": 1, "about": {"kind": "market", "id": "XLON"}, "text": "Kept by hand.", "by": ANALYST}
    put_file(context, f"notes/{PRACTICE}.json", json.dumps([kept]))
    assert feedback(client)["notes"] == [dict(kept, role=None, at=None)]


def test_a_record_that_cannot_be_read_is_null_with_a_sentence_never_a_list_that_looks_like_nothing_was_decided(
        client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    for name in ("approvals.json", "confirmations.json", "board_decisions.json"):
        (context.root / "runs" / PRACTICE / name).write_text("this is not json", encoding="utf-8")
    put_file(context, f"notes/{PRACTICE}.json", '{"not": "a list"}')
    found = feedback(client)
    assert [found[part] for part in PARTS] == [None, None, None, None]
    assert [problem["part"] for problem in found["problems"]] == list(PARTS)
    for problem, name in zip(found["problems"], ("approvals.json", "confirmations.json", "board_decisions.json", f"{PRACTICE}.json"),
                             strict=True):
        assert name in problem["sentence"]
        assert str(context.root) not in problem["sentence"]


def test_a_memory_file_that_cannot_be_read_is_null_with_a_sentence(client: TestClient, context: DeskContext) -> None:
    (context.root / "memory" / f"{PRACTICE}.json").write_text("not json", encoding="utf-8")
    found = feedback(client)
    assert found["memory"] is None
    assert [problem["part"] for problem in found["problems"]] == ["memory"]


@pytest.mark.parametrize(("day", "status", "code"), not_a_day())
def test_a_day_that_is_not_one_is_refused(client: TestClient, day: str, status: int, code: str) -> None:
    refused(client.get("/api/feedback", params={"day": day}), status, code)


# ---- the files of the folder -------------------------------------------------------------------------------------------------------
def test_the_listing_holds_no_content_and_a_file_opens_parsed_or_as_text(client: TestClient, context: DeskContext) -> None:
    put_file(context, "practice/case_one.json", json.dumps({"draft": DRAFT, "why": "wrong owner"}))
    put_file(context, "worst_case/review.md", "# What was said\n\nIt was late.\n")
    listing = client.get("/api/feedback?day=practice")
    rows = {row["path"]: row for row in listing.json()["folder"]["files"]}
    assert sorted(rows["practice/case_one.json"]) == ROW_KEYS
    assert "wrong owner" not in listing.text
    one = opened(client, "practice/case_one.json").json()
    assert sorted(one) == sorted([*ROW_KEYS, "document", "text"])
    assert (one["format"], one["document"], one["text"], one["kind"], one["day"]) == (
        "json", {"draft": DRAFT, "why": "wrong owner"}, None, "case", PRACTICE)
    review = opened(client, "worst_case/review.md").json()
    assert (review["format"], review["text"], review["document"]) == ("text", "# What was said\n\nIt was late.\n", None)


def test_a_file_that_is_not_text_opens_as_a_row_that_says_so(client: TestClient, context: DeskContext) -> None:
    put_file(context, "practice/picture.png", b"\x89PNG\r\n")
    picture = opened(client, "practice/picture.png").json()
    assert (picture["text"], picture["document"], picture["bytes"]) == (None, None, 6)
    assert "not text" in picture["problem"]


@pytest.mark.parametrize("path", ["practice/nothing.txt", "", "..", "../config/people.json", "/etc/passwd",
                                  "practice/../../config/people.json", "practice", "practice/", "PRACTICE/OK.TXT", f"notes/{PRACTICE}.json",
                                  "%00"])
def test_a_path_the_listing_did_not_give_is_not_found_and_nothing_else_is_opened(client: TestClient, context: DeskContext,
                                                                                 path: str) -> None:
    put_file(context, "practice/ok.txt", "fine")
    put_file(context, f"notes/{PRACTICE}.json", "[]")
    refused(opened(client, path), 404, "file_not_found")
    assert opened(client, "practice/ok.txt").json()["text"] == "fine"


def test_no_path_is_a_path_that_was_not_given(client: TestClient) -> None:
    refused(client.get("/api/feedback/file"), 404, "file_not_found")


def test_a_link_is_not_followed_and_nothing_outside_the_folder_is_read(client: TestClient, context: DeskContext, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("not for the page", encoding="utf-8")
    os.symlink(outside, context.root / "feedback" / "a_link")
    os.symlink(outside / "secret.txt", context.root / "feedback" / "a_file_link.txt")
    listing = client.get("/api/feedback?day=practice")
    assert [row["path"] for row in listing.json()["folder"]["files"] if "link" in row["path"]] == []
    assert "not for the page" not in listing.text
    for path in ("a_link/secret.txt", "a_file_link.txt"):
        refused(opened(client, path), 404, "file_not_found")


def test_opening_a_file_writes_nothing(client: TestClient, context: DeskContext) -> None:
    put_file(context, "practice/ok.txt", "fine")
    before = files_of(context.root)
    assert opened(client, "practice/ok.txt").status_code == 200
    assert changed_between(before, files_of(context.root)) == []


def test_a_json_file_nested_too_deep_to_parse_opens_as_text_and_is_never_a_500(client: TestClient, context: DeskContext) -> None:
    """Python's JSON reader gives up on a file nested deeper than it can follow (RecursionError, not ValueError): such a file is not read as
    JSON, and opens as its text like any file that is not JSON."""
    deep = "[" * 100_000 + "]" * 100_000
    put_file(context, "practice/deep.json", deep)
    shown = done(opened(client, "practice/deep.json"))
    assert (shown["format"], shown["document"], shown["text"], shown["problem"]) == ("text", None, deep, None)
