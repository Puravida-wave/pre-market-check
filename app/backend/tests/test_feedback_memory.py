"""The memory and what the decisions became, as GET /feedback shows them, on a copy of each test's own: the day's memory is
memory/<day>.json as a named person approved it, letter for letter; a memory file that cannot be read is null with a sentence that names
it; and the labelled cases are counted, each change to a skill that waits for a person being named with the time it was written.

Every file a test makes is in the context's copy; the folder's own files are seen only through the App's answer."""
from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from typing import Any

from desk_support import PRACTICE, UTC_STAMP, done
from fastapi.testclient import TestClient
from premarket.core.timeutil import iso_z

from desk.core.context import DeskContext

FEEDBACK = f"/api/feedback?day={PRACTICE}"
ISSUE_KEYS = ("issue_id", "item_ids", "text", "source", "opened_on", "recheck_before", "approved_by", "approved_at")   # the contract's
APPROVED = {"issue_id": "M-2", "item_ids": ["3:UBS"], "text": "UBS has not answered the borrow request; recheck before 08:00.",
            "source": {"file": "context/handover.md", "line": 20}, "opened_on": "2026-11-04", "recheck_before": "08:00",
            "approved_by": "Ana Ruiz", "approved_at": "2026-11-04T07:40:00Z"}
PROPOSAL = "proposals/2026-12-01-borrow-followup.md"
WRITTEN_AT = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)


def feedback(client: TestClient) -> dict[str, Any]:
    shown: dict[str, Any] = done(client.get(FEEDBACK))
    return shown


def memory_file(context: DeskContext) -> Any:  # noqa: ANN401 - the day's memory as JSON
    return json.loads((context.root / "memory" / f"{PRACTICE}.json").read_text(encoding="utf-8"))


def test_the_days_memory_is_the_file_a_named_person_approved_letter_for_letter(client: TestClient, context: DeskContext) -> None:
    shipped = memory_file(context)
    assert feedback(client)["memory"] == {"example": shipped["example"],
                                          "issues": [{key: issue.get(key) for key in ISSUE_KEYS} for issue in shipped["open_issues"]]}
    (context.root / "memory" / f"{PRACTICE}.json").write_text(json.dumps({"example": False, "open_issues": [APPROVED]}), encoding="utf-8")
    shown = feedback(client)
    assert shown["memory"] == {"example": False, "issues": [APPROVED]}
    assert shown["problems"] == []


def test_a_memory_file_that_cannot_be_read_is_null_with_a_sentence_that_names_it(client: TestClient, context: DeskContext) -> None:
    path = context.root / "memory" / f"{PRACTICE}.json"
    for held in ("not json", json.dumps({"example": False, "open_issues": "M-2"})):
        path.write_text(held, encoding="utf-8")
        shown = feedback(client)
        assert shown["memory"] is None, held
        sentences = [problem["sentence"] for problem in shown["problems"] if problem["part"] == "memory"]
        assert len(sentences) == 1, held
        assert f"{PRACTICE}.json" in sentences[0], held
        assert str(context.root) not in sentences[0]


def test_the_cases_are_counted_and_each_proposal_is_named_with_the_time_it_was_written(client: TestClient, context: DeskContext) -> None:
    before = feedback(client)["learning"]
    proposal, case = context.root / "feedback" / PROPOSAL, context.root / "feedback" / PRACTICE / "case_two.json"
    for path, text in ((proposal, "A change to the skill, for a named person to merge.\n"), (case, json.dumps({"draft": "Broker.md"}))):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    os.utime(proposal, (WRITTEN_AT.timestamp(), WRITTEN_AT.timestamp()))
    after = feedback(client)["learning"]
    assert after["cases"] == before["cases"] + 1
    assert [entry for entry in after["proposals"] if entry not in before["proposals"]] == [
        {"path": PROPOSAL, "modified_at": iso_z(WRITTEN_AT)}]
    for entry in after["proposals"]:
        assert entry["path"].startswith("proposals/"), entry
        assert UTC_STAMP.fullmatch(entry["modified_at"]), entry


def test_the_cases_and_proposals_are_counted_over_the_whole_folder_not_only_the_files_listed(client: TestClient,
                                                                                            context: DeskContext) -> None:
    """The listing stops at 200 files and the folder is walked in name order, so a proposal under proposals/ comes after the cases of
    practice/: what the decisions became is counted over every file, the listing's limit aside."""
    before = feedback(client)["learning"]
    cases = 251
    for number in range(cases):
        case = context.root / "feedback" / PRACTICE / f"case_{number:03d}.json"
        case.parent.mkdir(parents=True, exist_ok=True)
        case.write_text(json.dumps({"draft": "Broker.md"}), encoding="utf-8")
    proposal = context.root / "feedback" / PROPOSAL
    proposal.parent.mkdir(parents=True, exist_ok=True)
    proposal.write_text("A change to the skill, for a named person to merge.\n", encoding="utf-8")
    shown = feedback(client)
    assert len(shown["folder"]["files"]) == 200
    assert shown["folder"]["left_out"] > 0
    assert shown["learning"]["cases"] == before["cases"] + cases
    assert PROPOSAL in [entry["path"] for entry in shown["learning"]["proposals"]]
