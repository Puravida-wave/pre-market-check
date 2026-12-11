"""What the desk log says of a change a person made in the App: one plain sentence under the person's name, in the words the screens use.
A market is said by the name the board gives it (POST /notes), a limit by its label with its unit (PUT /settings), and the line of every
other kind is pinned as a person reads it: a person saved (PUT /desk), a hold (POST /board/decision), a draft (POST /drafts/decision), an
explanation (POST /explanations/decision), the checks (POST /checks), a reset (POST /sandbox/reset) and a refusal. Every change is sent as
the page sends it, and every file a test changes is in the context's copy."""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from deciding_support import (
    ANALYST,
    TRADER,
    change,
    explained_by_the_agent,
    explanation_digest,
    lines_after,
    morning_to_decide,
    run_checks,
    save_the_desk,
)
from desk_support import PRACTICE, changed_between, desk_log, done, files_of, refused
from fastapi.testclient import TestClient
from premarket.practice.desk import setting_said
from premarket.sdk import Desk

from desk.core.context import DeskContext

LONDON = {"kind": "market", "id": "XLON"}
BORROW, RECHECK = "borrow.min_approval_ratio", "recheck.borrow_broker_side"
BORROW_LABEL = "Lowest share of a borrow request you accept"
FINANCING = "Financing & Stock Loan.md"
NOTHING_SENT = "Nothing was sent."


def said(root: Path) -> tuple[str, str]:
    """(who, what) of the last line of the desk log."""
    line = desk_log(root)[-1]
    return line["actor"], line["text"]


def left_by(root: Path, ask: Callable[[], object]) -> list[tuple[str, str, str]]:
    """The (kind, who, what) of the lines one change leaves on the desk log."""
    before = len(desk_log(root))
    ask()
    return [(line["kind"], line["actor"], line["text"]) for line in lines_after(root, before)]


def note(client: TestClient, context: DeskContext, about: dict[str, str] = LONDON, day: str = PRACTICE) -> httpx.Response:
    return change(client, context, "POST", "/api/notes", {"day": day, "about": about, "text": "Platform Support is on it.", "by": ANALYST})


def set_limit(client: TestClient, context: DeskContext, key: str, value: object) -> dict[str, Any]:
    """A limit set by the analyst: the limit as the answer of the PUT shows it."""
    shown: dict[str, Any] = done(change(client, context, "PUT", "/api/settings", {"key": key, "value": value, "by": ANALYST}))
    return shown


def edit_blocking(root: Path, edit: Callable[[dict[str, Any]], object]) -> None:
    """Change config/blocking.json of the copy: `edit` is given its document."""
    path = root / "config" / "blocking.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    edit(document)
    path.write_text(json.dumps(document), encoding="utf-8")


# ---- a note names what it is about ---------------------------------------------------------------------------------------------------
@pytest.fixture
def ran(context: DeskContext) -> DeskContext:
    """The checks have run on the practice morning: a note needs a run."""
    run_checks(context)
    return context


def test_a_note_on_a_market_says_the_name_the_board_gives_it_and_not_its_code(client: TestClient, ran: DeskContext) -> None:
    done(note(client, ran))
    assert said(ran.root) == (ANALYST, "left a note on London")


def test_a_market_that_counts_as_another_line_is_said_by_that_lines_name(client: TestClient, ran: DeskContext) -> None:
    run_checks(ran, "best_case")
    done(note(client, ran, {"kind": "market", "id": "XNYS"}, day="best_case"))
    assert said(ran.root) == (ANALYST, "left a note on New York")


def test_the_name_is_the_one_the_desks_list_gives_now_and_no_other(client: TestClient, ran: DeskContext) -> None:
    edit_blocking(ran.root, lambda document: document["markets"][0].update(name="London Stock Exchange"))
    done(note(client, ran))
    assert said(ran.root) == (ANALYST, "left a note on London Stock Exchange")


def test_a_market_the_list_does_not_name_is_said_by_its_code_as_the_board_says_it(client: TestClient, ran: DeskContext) -> None:
    edit_blocking(ran.root, lambda document: document.update(markets=document["markets"][1:]))
    board = done(client.get(f"/api/board?day={PRACTICE}"))["markets"]
    assert ("XLON", "XLON") in [(market["mic"], market["name"]) for market in board]
    done(note(client, ran))
    assert said(ran.root) == (ANALYST, "left a note on XLON")


def test_a_note_on_an_item_says_the_item_as_the_screens_name_it(client: TestClient, ran: DeskContext) -> None:
    item = Desk(ran.root).items(PRACTICE)[0].item_id
    done(note(client, ran, {"kind": "item", "id": item}))
    assert said(ran.root) == (ANALYST, f"left a note on item {item}")


def test_a_list_that_cannot_be_read_refuses_the_note_and_changes_nothing_but_the_log(client: TestClient, ran: DeskContext) -> None:
    (ran.root / "config" / "blocking.json").write_text("not json", encoding="utf-8")
    before = files_of(ran.root)
    message = refused(note(client, ran), 409, "notes_unreadable")
    assert "blocking.json" in message
    assert message.endswith("Nothing was recorded."), message
    assert changed_between(before, files_of(ran.root)) == ["runs/desk.log.jsonl"]
    assert [(line["kind"], line["blocked"]) for line in desk_log(ran.root)] == [("blocked", True)]


# ---- a limit is said by its label and its unit ---------------------------------------------------------------------------------------
@pytest.mark.parametrize(("key", "value", "words"), [
    (RECHECK, 20, "set check a broker again after to 20 minutes"),
    (RECHECK, 1, "set check a broker again after to 1 minute"),                    # one minute is not minutes
    (BORROW, 0.85, "set lowest share of a borrow request you accept to 0.85"),     # a share has no unit to say
], ids=["minutes-with-their-unit", "one-minute", "a-share"])
def test_a_limit_is_said_by_its_label_as_the_controls_show_it_and_its_unit(client: TestClient, context: DeskContext, key: str,
                                                                          value: object, words: str) -> None:
    set_limit(client, context, key, value)
    assert said(context.root) == (ANALYST, words)


def test_a_limit_put_back_to_unset_says_nothing_and_never_zero(client: TestClient, context: DeskContext) -> None:
    set_limit(client, context, BORROW, 0.85)
    set_limit(client, context, BORROW, "none")
    assert said(context.root) == (ANALYST, "set lowest share of a borrow request you accept to nothing")


def test_the_line_says_the_limit_as_the_answer_of_the_put_has_it(client: TestClient, context: DeskContext) -> None:
    shown = set_limit(client, context, RECHECK, 45)
    assert said(context.root)[1] == f"set {shown['label'].lower()} to {shown['value']} {shown['unit']}"
    shown = set_limit(client, context, BORROW, 0.5)
    assert said(context.root)[1] == f"set {shown['label'].lower()} to {shown['value']}"
    assert "unit" not in shown


def test_the_label_is_in_lower_case_inside_a_sentence_as_the_workshop_app_spells_it(client: TestClient, context: DeskContext) -> None:
    shown = set_limit(client, context, BORROW, 0.85)
    assert shown["label"] == BORROW_LABEL                      # the Controls screen shows the label as it is
    assert said(context.root)[1] == setting_said(shown)        # and a line of the log says it as the workshop app's own line does


# ---- every other kind of line reads as one plain sentence ----------------------------------------------------------------------------
def test_a_person_saved_is_said_with_their_name_and_the_role_as_the_desk_screen_names_it(client: TestClient, context: DeskContext) -> None:
    body = {"name": TRADER, "role": "execution_trader", "by": TRADER}
    lines = left_by(context.root, lambda: done(change(client, context, "PUT", "/api/desk", body)))
    assert lines == [("decision", TRADER, "saved who they are: Ola Trader, Execution trader")]


def test_a_hold_names_the_market_and_says_nothing_was_sent(client: TestClient, ran: DeskContext) -> None:
    save_the_desk(ran.root)
    london = next(market for market in done(client.get(f"/api/board?day={PRACTICE}"))["markets"] if market["mic"] == "XLON")
    body = {"day": PRACTICE, "market": "XLON", "decision": "hold", "by": TRADER, "digest": london["digest"]}
    lines = left_by(ran.root, lambda: done(change(client, ran, "POST", "/api/board/decision", body)))
    assert lines == [("decision", TRADER, f"decided to hold London. {NOTHING_SENT}")]


def decide_draft(client: TestClient, context: DeskContext, name: str, decision: str) -> Any:  # noqa: ANN401 - an answer's JSON
    """The analyst's word on a draft, carrying the digest of the text as the morning shows it now."""
    shown = {draft["name"]: draft["sha256"] for draft in done(client.get(f"/api/morning?day={PRACTICE}"))["decide"]["drafts"]}
    body = {"day": PRACTICE, "draft": name, "by": ANALYST, "decision": decision, "note": "", "sha256": shown[name]}
    return done(change(client, context, "POST", "/api/drafts/decision", body))


def test_a_draft_is_approved_or_rejected_by_its_name_and_says_nothing_was_sent(client: TestClient, context: DeskContext) -> None:
    save_the_desk(context.root)
    morning_to_decide(context, drafts=("Broker.md", FINANCING))
    lines = left_by(context.root, lambda: decide_draft(client, context, "Broker.md", "approved"))
    lines += left_by(context.root, lambda: decide_draft(client, context, FINANCING, "rejected"))
    assert lines == [("decision", ANALYST, f"approved Broker.md. {NOTHING_SENT}"),
                     ("decision", ANALYST, f"rejected {FINANCING}. {NOTHING_SENT}")]


def test_an_explanation_is_confirmed_or_refused_by_the_id_the_screens_show(client: TestClient, context: DeskContext) -> None:
    save_the_desk(context.root)
    item = explained_by_the_agent(context)["item_id"]
    body = {"day": PRACTICE, "item_id": item, "by": ANALYST, "decision": "refused", "note": "No.",
            "digest": explanation_digest(context, item)}
    lines = left_by(context.root, lambda: done(change(client, context, "POST", "/api/explanations/decision", body)))
    assert lines == [("decision", ANALYST, f"refused the agent's explanation of {item}.")]


def test_the_checks_are_said_under_the_persons_name_with_the_day_by_its_name(client: TestClient, context: DeskContext) -> None:
    save_the_desk(context.root)
    lines = left_by(context.root, lambda: done(change(client, context, "POST", "/api/checks", {"day": PRACTICE, "by": ANALYST})))
    assert lines == [("command", ANALYST, "ran the checks, steps 1 to 6, for practice")]


def test_a_reset_is_said_under_the_persons_name(client: TestClient, context: DeskContext) -> None:
    lines = left_by(context.root, lambda: done(change(client, context, "POST", "/api/sandbox/reset", {"by": ANALYST})))
    assert lines == [("command", ANALYST, "made the sandbox again from the repo: what was decided in the old copy is gone")]


def test_a_refusal_is_one_sentence_that_starts_with_was_refused_and_ends_with_what_it_left_alone(client: TestClient,
                                                                                                 context: DeskContext) -> None:
    body = {"key": RECHECK, "value": 500, "by": ANALYST}
    lines = left_by(context.root, lambda: change(client, context, "PUT", "/api/settings", body))
    assert lines == [("blocked", ANALYST, "was refused: Minutes must be a whole number from 1 to 120.")]
