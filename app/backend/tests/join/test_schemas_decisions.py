"""The area `decisions` (desk/schemas/decisions.py) where the recordings do not reach: a record file's row with a key it lacks, a decision
whose draft is gone, the words a decision never has, and a file of feedback/ whose JSON is not an object."""
from __future__ import annotations

from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError
from schemas_support import sent

from desk.schemas.decisions import DraftDecided, FeedbackDraft, FeedbackFileContents, FeedbackNote, KeptHistory

DRAFT = {"draft": "Broker.md", "decision": "approved", "by": "Ana Ruiz", "role": "aomc_analyst", "at": "2026-11-04T07:50:00Z",
         "note": "", "standing": "current", "edited": False, "text": None}
FILE = {"path": "practice/case.json", "kind": "case", "format": "json", "bytes": 12, "modified_at": "2026-11-04T07:50:00Z",
        "day": "practice", "too_big": False, "problem": None, "text": None}


def test_a_row_of_a_record_that_lacks_a_key_is_null_and_one_without_a_story_time_has_no_such_key() -> None:
    row = dict(DRAFT, role=None, note=None)
    assert sent(FeedbackDraft, row) == row
    assert "story_at" not in sent(FeedbackDraft, row)


def test_a_decision_whose_draft_is_gone_is_shown_with_what_was_out_of_date() -> None:
    row = dict(DRAFT, standing="gone", out_of_date={"settings": ["the borrow limit"], "items": ["5:XLON"]})
    assert sent(FeedbackDraft, row) == row


@pytest.mark.parametrize("change", [{"standing": "stale"}, {"decision": "hold"}, {"extra": 1}])
def test_a_word_or_a_key_the_view_never_gives_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(FeedbackDraft).validate_python(dict(DRAFT, **change))


def test_a_note_whose_record_names_nothing_it_is_about_is_null() -> None:
    note = {"id": 1, "about": None, "text": "On it.", "by": "Tom Baker", "role": None, "at": "2026-11-04T07:50:00Z"}
    assert sent(FeedbackNote, note) == note


@pytest.mark.parametrize("document", [[1, 2], "text", 3, None, {"said": {"draft": "Broker.md"}}])
def test_a_file_of_feedback_is_any_json_it_holds(document: object) -> None:
    assert sent(FeedbackFileContents, dict(FILE, document=document)) == dict(FILE, document=document)


def test_a_decision_made_on_the_command_line_has_no_role() -> None:
    record = {"draft": "Broker.md", "sha256": "0" * 64, "decision": "rejected", "by": "Ana Ruiz", "role": None,
              "at": "2026-11-04T07:50:00Z", "note": "", "edited": False, "text": None}
    assert sent(DraftDecided, {"ok": True, "record": record}) == {"ok": True, "record": record}


def test_an_approval_of_a_persons_own_version_keeps_it_with_its_digest() -> None:
    record = {"draft": "Broker.md", "sha256": "0" * 64, "decision": "approved", "by": "Ana Ruiz", "role": "aomc_analyst",
              "at": "2026-11-04T07:50:00Z", "note": "", "edited": True, "text": "# To Broker\n\nMine.\n", "text_sha256": "1" * 64}
    assert sent(DraftDecided, {"ok": True, "record": record}) == {"ok": True, "record": record}
    row = dict(DRAFT, edited=True, text="# To Broker\n\nMine.\n")
    assert sent(FeedbackDraft, row) == row


@pytest.mark.parametrize("change", [{"edited": None}, {"text": 5}])
def test_a_row_says_whether_it_was_edited_never_null(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(FeedbackDraft).validate_python(dict(DRAFT, **change))


def test_a_history_that_cannot_be_read_is_null_never_empty() -> None:
    kept = {"where": None, "intact": None, "sentence": None, "rows": None, "tables": None, "latest": None, "page": 1, "pages": 1,
            "sealed": None, "problems": [{"part": "where", "sentence": "config/history.json cannot be read."}]}
    assert sent(KeptHistory, kept) == kept
