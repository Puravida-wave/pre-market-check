"""The time of a person's decision in the App: `at` is the real time it was recorded, in UTC, in both modes. The practice story's time is
`story_at`, beside it, on a sample day only; a day the desk made itself has no story. A draft (POST /drafts/decision), a hold (POST
/board/decision) and a word on an explanation (POST /explanations/decision) are each read back as the record, GET /feedback and GET
/morning show them. What GET /meta says of a sample day and of the desk's own is held in tests/test_session.py."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from deciding_support import (
    ANALYST,
    DRAFT,
    TRADER,
    change,
    draft_digest,
    explained_by_the_agent,
    morning_to_decide,
    run_checks,
    save_the_desk,
)
from desk_support import PRACTICE, UTC_STAMP, done
from fastapi.testclient import TestClient

from desk.core.context import DeskContext

OWN_DAY = "live"                       # a day of the desk's own: the inputs of a sample day under a name that is not one
STORY_OF_A_WORD, STORY_OF_A_HOLD = "07:54", "07:55"
A_HOLD_ROW = ["at", "by", "decision", "market", "role", "story_at"]


@pytest.fixture
def saved(context: DeskContext) -> DeskContext:
    """The sandbox's copy with the analyst, the trader and the engineer saved."""
    save_the_desk(context.root)
    return context


@pytest.fixture
def real(real_client: TestClient) -> DeskContext:
    """The App in real mode on a repo of this test's own, with the desk saved there."""
    context: DeskContext = real_client.app.state.context
    save_the_desk(context.root)
    return context


def make_the_desks_own_day(root: Path) -> None:
    """A day that is not one of the workshop's sample days: the inputs of another, under a name of the desk's own."""
    shutil.copytree(root / "inputs" / "best_case", root / "inputs" / OWN_DAY)


def on_file(root: Path, day: str, name: str) -> Any:  # noqa: ANN401 - a record file as JSON
    return json.loads((root / "runs" / day / name).read_text(encoding="utf-8"))


def approve(client: TestClient, context: DeskContext, day: str) -> dict[str, Any]:
    """The analyst approves the draft of a morning to decide on: the record the answer gives."""
    morning_to_decide(context, day)
    body = {"day": day, "draft": DRAFT, "by": ANALYST, "decision": "approved", "sha256": draft_digest(context, day=day)}
    record: dict[str, Any] = done(change(client, context, "POST", "/api/drafts/decision", body))["record"]
    return record


def hold(client: TestClient, context: DeskContext, day: str) -> dict[str, Any]:
    """After the checks, the trader holds the first market the board lets a person decide: its row as GET /feedback shows it."""
    run_checks(context, day)
    market = next(market for market in done(client.get(f"/api/board?day={day}"))["markets"] if market["decidable"])
    body = {"day": day, "market": market["mic"], "decision": "hold", "by": TRADER, "digest": market["digest"]}
    done(change(client, context, "POST", "/api/board/decision", body))
    shown: dict[str, Any] = done(client.get(f"/api/feedback?day={day}"))["hold_or_trade"][0]
    return shown


def confirm(client: TestClient, context: DeskContext, day: str) -> dict[str, Any]:
    """The agent explained one item away and the number check passed; the analyst confirms the explanation as the morning shows it. The
    record the answer gives, which is the one on file."""
    explained_by_the_agent(context, day=day)
    shown = done(client.get(f"/api/morning?day={day}"))["decide"]["explanations"][0]
    body = {"day": day, "item_id": shown["item_id"], "decision": "confirmed", "by": ANALYST, "note": "Seen.", "digest": shown["digest"]}
    record: dict[str, Any] = done(change(client, context, "POST", "/api/explanations/decision", body))["record"]
    assert record == on_file(context.root, day, "confirmations.json")[-1]
    return record


# ---- on a sample day -----------------------------------------------------------------------------------------------------------------
def test_on_a_sample_day_a_decision_on_a_draft_has_the_real_time_and_the_storys_beside_it(client: TestClient, saved: DeskContext) -> None:
    record = approve(client, saved, PRACTICE)
    assert UTC_STAMP.fullmatch(record["at"])
    assert record["story_at"] == STORY_OF_A_WORD
    shown = done(client.get(f"/api/feedback?day={PRACTICE}"))["drafts"][0]
    assert (shown["at"], shown["story_at"]) == (record["at"], STORY_OF_A_WORD)


def test_on_a_sample_day_a_hold_has_the_real_time_and_the_storys_beside_it_and_the_row_is_the_contracts(client: TestClient,
                                                                                                         saved: DeskContext) -> None:
    shown = hold(client, saved, PRACTICE)
    assert sorted(shown) == A_HOLD_ROW
    assert UTC_STAMP.fullmatch(shown["at"])
    assert shown["story_at"] == STORY_OF_A_HOLD


def test_on_a_sample_day_a_word_on_an_explanation_has_both_times_like_the_other_two(client: TestClient, saved: DeskContext) -> None:
    record = confirm(client, saved, PRACTICE)
    assert UTC_STAMP.fullmatch(record["at"])
    assert record["story_at"] == STORY_OF_A_WORD
    shown = done(client.get(f"/api/feedback?day={PRACTICE}"))["explanations"][0]
    assert (shown["at"], shown["story_at"]) == (record["at"], STORY_OF_A_WORD)
    said = done(client.get(f"/api/morning?day={PRACTICE}"))["decide"]["explanations"][0]["confirmation"]
    assert (said["at"], said["story_at"]) == (record["at"], STORY_OF_A_WORD)


# ---- on the desk's own day -----------------------------------------------------------------------------------------------------------
def test_on_the_desks_own_day_a_decision_on_a_draft_has_the_real_time_and_no_story(client: TestClient, saved: DeskContext) -> None:
    make_the_desks_own_day(saved.root)
    record = approve(client, saved, OWN_DAY)
    assert UTC_STAMP.fullmatch(record["at"])
    assert "story_at" not in record
    assert "story_at" not in done(client.get(f"/api/feedback?day={OWN_DAY}"))["drafts"][0]


def test_on_the_desks_own_day_a_hold_has_the_real_time_and_no_story(client: TestClient, saved: DeskContext) -> None:
    make_the_desks_own_day(saved.root)
    shown = hold(client, saved, OWN_DAY)
    assert UTC_STAMP.fullmatch(shown["at"])
    assert "story_at" not in shown
    assert "story_at" not in on_file(saved.root, OWN_DAY, "board_decisions.json")[0]


def test_on_the_desks_own_day_a_word_on_an_explanation_has_the_real_time_and_no_story(client: TestClient, saved: DeskContext) -> None:
    make_the_desks_own_day(saved.root)
    record = confirm(client, saved, OWN_DAY)
    assert UTC_STAMP.fullmatch(record["at"])
    assert "story_at" not in record
    assert "story_at" not in done(client.get(f"/api/feedback?day={OWN_DAY}"))["explanations"][0]
    assert "story_at" not in done(client.get(f"/api/morning?day={OWN_DAY}"))["decide"]["explanations"][0]["confirmation"]


# ---- in real mode --------------------------------------------------------------------------------------------------------------------
def test_in_real_mode_a_sample_day_keeps_the_storys_time_beside_the_real_one(real_client: TestClient, real: DeskContext) -> None:
    shown = hold(real_client, real, PRACTICE)
    assert UTC_STAMP.fullmatch(shown["at"])
    assert shown["story_at"] == STORY_OF_A_HOLD


def test_in_real_mode_a_word_on_an_explanation_of_a_sample_day_has_both_times(real_client: TestClient, real: DeskContext) -> None:
    record = confirm(real_client, real, PRACTICE)
    assert UTC_STAMP.fullmatch(record["at"])
    assert record["story_at"] == STORY_OF_A_WORD


def test_in_real_mode_the_desks_own_day_has_the_real_time_only(real_client: TestClient, real: DeskContext) -> None:
    make_the_desks_own_day(real.root)
    shown = hold(real_client, real, OWN_DAY)
    assert UTC_STAMP.fullmatch(shown["at"])
    assert "story_at" not in shown


# ---- a hold the workshop app recorded ------------------------------------------------------------------------------------------------
def test_a_hold_with_the_storys_time_as_at_is_shown_with_the_real_time_as_at(client: TestClient, context: DeskContext) -> None:
    """Under `start --real` both apps write the same record: the workshop's own hold keeps the story's time as `at`, and the App still says
    the real time as `at` and the story's as `story_at`."""
    run_checks(context)
    (context.root / "runs" / PRACTICE / "board_decisions.json").write_text(json.dumps([
        {"market": "XLON", "decision": "hold", "by": TRADER, "role": "execution_trader", "at": STORY_OF_A_HOLD,
         "recorded_at": "2026-11-04T07:55:10Z"}]), encoding="utf-8")
    shown = done(client.get(f"/api/feedback?day={PRACTICE}"))["hold_or_trade"][0]
    assert (shown["at"], shown["story_at"]) == ("2026-11-04T07:55:10Z", STORY_OF_A_HOLD)
    assert sorted(shown) == A_HOLD_ROW
