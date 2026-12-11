"""A file that cannot be read is said so, never shown as nothing: the two screens a person decides on (GET /morning and GET /board)
answer a part they cannot read as null or by its own sentence, with an entry in `problems`, and a file of the wrong shape is never a
500 on any screen. Each is asked of the App's endpoints across its areas.

Every file a test damages is in the context's copy."""
from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from deciding_support import ANALYST, change, morning_to_decide, run_checks, save_the_desk
from desk_support import PRACTICE, read, refused
from fastapi.testclient import TestClient

from desk.core.context import DeskContext
from desk.sources.unreadable import UnreadableError

MORNING, BOARD = f"/api/morning?day={PRACTICE}", f"/api/board?day={PRACTICE}"
SCREENS = (MORNING, BOARD, f"/api/evals?day={PRACTICE}", f"/api/pipeline?day={PRACTICE}", f"/api/version?day={PRACTICE}",
           f"/api/feedback?day={PRACTICE}", f"/api/logs?day={PRACTICE}")
LISTED_NOT_READ, OPEN = 0o444, 0o755     # a folder whose names can be listed and whose files cannot be looked at, and one that is open


def parts(answer: dict[str, Any]) -> dict[str, str]:
    """{part: sentence} of an answer's problems."""
    return {problem["part"]: problem["sentence"] for problem in answer["problems"]}


def cut(path: Path, text: str | None = None) -> None:
    """A file damaged: `text` in its place, or its first 20 characters when None."""
    path.write_text(text if text is not None else path.read_text(encoding="utf-8")[:20], encoding="utf-8")


@pytest.fixture
def damaged(client: TestClient, context: DeskContext) -> Path:
    """A day with a run and a draft that was approved, for a test to damage one file of: the day's folder."""
    save_the_desk(context.root)
    morning_to_decide(context)
    draft = read(client, MORNING)["decide"]["drafts"][0]
    body = {"day": PRACTICE, "draft": draft["name"], "decision": "approved", "by": ANALYST, "sha256": draft["sha256"]}
    assert change(client, context, "POST", "/api/drafts/decision", body).status_code == 200
    return context.root / "runs" / PRACTICE


# ---- the morning ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", [None, "{}", "[1]"])
def test_an_approvals_file_that_cannot_be_read_does_not_make_an_approved_draft_look_as_waiting_with_no_word_of_it(
        client: TestClient, damaged: Path, text: str | None) -> None:
    cut(damaged / "approvals.json", text)
    morning = read(client, MORNING)
    assert morning["decide"] is None
    assert "approvals.json" in parts(morning)["decide"]
    assert morning["morning"]["waiting"]["drafts"], "what waits is still listed: the page counts it"


def test_a_confirmations_file_that_cannot_be_read_is_said_too(client: TestClient, damaged: Path) -> None:
    cut(damaged / "confirmations.json", "[{")
    morning = read(client, MORNING)
    assert morning["decide"] is None
    assert "confirmations.json" in parts(morning)["decide"]


def test_a_number_check_that_cannot_be_read_is_not_a_number_check_that_has_not_run(client: TestClient, damaged: Path) -> None:
    cut(damaged / "citation_check.json")
    morning = read(client, MORNING)
    assert "citation_check.json" in parts(morning)["number_check"]
    assert morning["number_check"]["sentence"] == parts(morning)["number_check"]
    assert "has not run" not in morning["number_check"]["sentence"]


def test_a_run_record_that_cannot_be_read_leaves_the_rest_of_the_morning_in_place(client: TestClient, damaged: Path) -> None:
    cut(damaged / "run.json")
    morning = read(client, MORNING)
    assert morning["run"] is None
    assert "run.json" in parts(morning)["run"]
    assert morning["decide"]["drafts"]


def test_an_evidence_sheet_that_cannot_be_read_says_so_and_the_day_still_has_a_run(client: TestClient, damaged: Path) -> None:
    cut(damaged / "evidence.json")
    assert "evidence.json" in parts(read(client, MORNING))["evidence"]
    days = {day["name"]: day for day in read(client, "/api/meta")["days"]}
    assert days[PRACTICE]["has_run"] is True


def test_a_file_of_the_wrong_shape_is_never_a_500_on_any_screen(client: TestClient, context: DeskContext, damaged: Path) -> None:
    cut(damaged / "evidence.json", json.dumps({"checks": [{}], "markets": [{}]}))
    for path in SCREENS:
        answer = client.get(path)
        assert answer.status_code < 500, (path, answer.text[:200])
    note = change(client, context, "POST", "/api/notes",
                  {"day": PRACTICE, "about": {"kind": "market", "id": "XLON"}, "text": "Seen.", "by": ANALYST})
    assert note.status_code < 500, note.text[:200]


# ---- the board -----------------------------------------------------------------------------------------------------------------------
def test_an_evidence_sheet_that_cannot_be_read_is_not_a_day_with_no_run(client: TestClient, damaged: Path) -> None:
    cut(damaged / "evidence.json")
    message = refused(client.get(BOARD), 409, "unreadable")
    assert "evidence.json" in message
    assert "Run the checks" not in message


def test_a_record_of_holds_that_cannot_be_read_is_null_with_its_sentence_never_an_empty_list(client: TestClient, damaged: Path) -> None:
    cut(damaged / "board_decisions.json", '[{"market": ')
    board = read(client, BOARD)
    assert board["decisions"] is None
    assert "board_decisions.json" in parts(board)["decisions"]


# ---- the first answer ----------------------------------------------------------------------------------------------------------------
def test_a_routing_table_that_cannot_be_read_is_owners_null_with_a_sentence_never_an_empty_list(client: TestClient,
                                                                                               context: DeskContext) -> None:
    assert read(client, "/api/meta")["owners"]
    cut(context.root / "config" / "routing.json", "{")
    meta = read(client, "/api/meta")
    assert meta["owners"] is None
    assert "owners" in [problem["part"] for problem in meta["problems"]]
    assert read(client, f"/api/controls?day={PRACTICE}")["owners"] is None


# ---- the other screens ---------------------------------------------------------------------------------------------------------------
@pytest.mark.usefixtures("damaged")
def test_a_workflow_that_lacks_a_key_or_is_damaged_is_said_and_never_a_500(client: TestClient, context: DeskContext) -> None:
    path = context.root / "workflow.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    document.pop("one_line", None)
    path.write_text(json.dumps(document), encoding="utf-8")
    answer = client.get(f"/api/pipeline?day={PRACTICE}")
    assert answer.status_code < 500, answer.text[:200]
    cut(path, "{")
    answer = client.get(f"/api/pipeline?day={PRACTICE}")
    assert answer.status_code < 500, answer.text[:200]
    assert "workflow.json" in answer.json()["error"]["message"]


def test_a_scorecard_that_is_not_text_is_a_problem_and_not_a_day_that_was_not_scored(client: TestClient, context: DeskContext,
                                                                                     damaged: Path) -> None:
    scored = change(client, context, "POST", "/api/tests/score", {"day": PRACTICE, "by": ANALYST})
    assert scored.status_code == 200, scored.text[:300]
    (damaged / "scorecard.md").write_bytes(b"\xff\xfe\x00 not text")
    evals = read(client, f"/api/evals?day={PRACTICE}")
    assert evals["score"] is None
    assert "score" in parts(evals)


# ---- a file of feedback/ that cannot be looked at ------------------------------------------------------------------------------------
@pytest.fixture
def cannot_be_looked_at(context: DeskContext) -> Iterator[Path]:
    """After the checks, a file of feedback/ that the App is not allowed to look at: its folder lets the names be listed and nothing more.
    The folder is opened again when the test ends, so the copy can be taken away."""
    run_checks(context)
    case = context.root / "feedback" / PRACTICE / "case.json"
    case.parent.mkdir(parents=True, exist_ok=True)
    case.write_text(json.dumps({"draft": "Broker.md"}), encoding="utf-8")
    case.parent.chmod(LISTED_NOT_READ)
    try:
        yield case
    finally:
        case.parent.chmod(OPEN)


@pytest.mark.usefixtures("cannot_be_looked_at")
def test_the_morning_and_the_version_still_answer(client: TestClient) -> None:
    for path in (MORNING, f"/api/version?day={PRACTICE}"):
        answer = client.get(path)
        assert answer.status_code == 200, (path, answer.text[:200])


@pytest.mark.usefixtures("cannot_be_looked_at")
def test_the_folder_lists_the_file_with_its_sentence_and_the_file_itself_answers_with_the_same_sentence(client: TestClient) -> None:
    row = next(row for row in read(client, f"/api/feedback?day={PRACTICE}")["folder"]["files"] if row["path"] == "practice/case.json")
    assert row["problem"]
    opened = read(client, "/api/feedback/file?path=practice/case.json")
    assert (opened["path"], opened["problem"]) == ("practice/case.json", row["problem"])


# ---- the names that cannot decide ----------------------------------------------------------------------------------------------------
def test_a_people_file_that_cannot_be_read_is_said_so_and_is_not_no_names_to_refuse(context: DeskContext) -> None:
    """The seam's own answer: through the endpoints the desk's file is read first and refuses first, so only the seam shows that a
    people file that cannot be read is never "nobody to refuse"."""
    cut(context.root / "config" / "people.json", "{")
    with pytest.raises(UnreadableError, match=r"people\.json"):
        context.source.config.refused_names()           # the seam, which is the context's own


def test_the_answers_that_ask_it_still_say_it_once_each(client: TestClient, context: DeskContext) -> None:
    cut(context.root / "config" / "people.json", "{")
    assert [problem["part"] for problem in read(client, "/api/meta")["problems"]] == ["roles", "people"]
    refused(client.get("/api/desk"), 409, "desk_unreadable")
