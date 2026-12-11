"""Attacks through the order things happen in: a decision on a draft, a word on an explanation, or hold or trade on a market, each asked
without the digest of what the person read or with one of something else; a record file that is damaged; and a run that is only half
written. A decision is on what the person read: what changed in between, or is only half there, is not decided on, and nothing is recorded.
Each is asked in the sandbox and on the record."""
from __future__ import annotations

import re
from collections.abc import Callable

import httpx
import pytest
from attacking_support import STALE, ZED, Attacked, refused_as
from deciding_support import ANALYST, morning_to_decide, run_checks
from desk_support import PRACTICE, error_of

DAMAGE = (b'[{"decision": "appr', b"\xff\xfe\x00 not text at all")     # a record cut off as it was written, and bytes that are not text
NOT_A_DIGEST = (None, 7, True, "", "   ")
HALF_WRITTEN = ((409, "no_run"), (409, "board_unreadable"), (409, "run_not_finished"), (409, "unreadable"))     # a run cut short, as said


def without(body: dict[str, object], key: str) -> dict[str, object]:
    return {name: value for name, value in body.items() if name != key}


@pytest.mark.parametrize("decision", ["approved", "rejected"])
def test_a_decision_on_a_draft_needs_the_digest_of_the_text_that_was_read(desk: Attacked, decision: str) -> None:
    morning_to_decide(desk.app)
    seen = desk.seen()
    named_none = desk.draft_body(decision=decision, sha256=None)
    for body in (named_none, without(named_none, "sha256")):
        refused_as(desk.post("/api/drafts/decision", body), (400, "bad_sha256"), about=sorted(body))
    desk.no_record(seen)


@pytest.mark.parametrize("decision", ["confirmed", "refused"])
def test_a_word_on_an_explanation_needs_the_digest_of_the_explanation_that_was_read(desk: Attacked, decision: str) -> None:
    item, _ = desk.an_explanation_to_confirm()
    seen = desk.seen()
    word = {"day": PRACTICE, "item_id": item, "decision": decision, "by": ANALYST}
    for body in (word, {**word, "digest": None}):
        refused_as(desk.post("/api/explanations/decision", body), (400, "bad_digest"), about=sorted(body))
    desk.no_record(seen)


def test_hold_or_trade_is_on_the_market_as_the_person_read_it(desk: Attacked) -> None:
    run_checks(desk.app)
    market = desk.a_market_to_decide()
    own = desk.board_digests()[market]
    assert isinstance(own, str), f"GET /api/board gives no digest for {market}"
    seen = desk.seen()
    for stale in (STALE, own[::-1], own + "0"):
        refused_as(desk.post("/api/board/decision", desk.board_body(market, digest=stale)), (409, "board_changed"), about=stale[:12])
    for missing in (*NOT_A_DIGEST, [own], {"digest": own}):
        refused_as(desk.post("/api/board/decision", desk.board_body(market, digest=missing)), (400, "bad_digest"), about=repr(missing)[:20])
    refused_as(desk.post("/api/board/decision", without(desk.board_body(market), "digest")), (400, "bad_digest"))
    desk.no_record(seen)


def refused_and_left(desk: Attacked, name: str, ask: Callable[[], httpx.Response]) -> None:
    """Each kind of damage in this record file refuses the change `ask` makes, and the file is left byte for byte as it was. The file is
    put back as the test found it afterwards."""
    path = desk.root / name
    whole = path.read_bytes() if path.is_file() else None
    path.parent.mkdir(parents=True, exist_ok=True)
    for damage in DAMAGE:
        path.write_bytes(damage)
        seen = desk.seen()
        answer = ask()
        assert answer.status_code == 409, (name, answer.text[:300])
        assert re.search(r"unreadable$", error_of(answer)["code"]), (name, answer.text[:300])
        desk.no_record(seen, name)
        assert path.read_bytes() == damage, name
    if whole is None:
        path.unlink()
    else:
        path.write_bytes(whole)


def test_a_damaged_record_file_refuses_the_change_and_is_left_as_it_is(desk: Attacked) -> None:
    item, digest = desk.an_explanation_to_confirm()
    hold, reject = desk.board_body(desk.a_market_to_decide()), desk.draft_body(decision="rejected")
    word = {"day": PRACTICE, "item_id": item, "decision": "refused", "by": ANALYST, "digest": digest}
    changes = (("runs/practice/board_decisions.json", lambda: desk.post("/api/board/decision", hold)),
               ("runs/practice/approvals.json", lambda: desk.post("/api/drafts/decision", reject)),
               ("runs/practice/confirmations.json", lambda: desk.post("/api/explanations/decision", word)),
               ("feedback/notes/practice.json", lambda: desk.post("/api/notes", desk.note_body())),
               ("config/people.json", lambda: desk.put("/api/desk", ZED)))
    for name, ask in changes:
        refused_and_left(desk, name, ask)


def test_hold_or_trade_is_not_recorded_while_the_run_is_half_written(desk: Attacked) -> None:
    run_checks(desk.app)
    hold = desk.board_body(desk.a_market_to_decide())      # asked for on the board as it was read, before the run was cut short
    evidence = desk.root / "runs" / PRACTICE / "evidence.json"
    whole = evidence.read_bytes()
    evidence.write_bytes(whole[: len(whole) // 2])
    seen = desk.seen()
    refused_as(desk.post("/api/board/decision", hold), *HALF_WRITTEN)
    desk.no_record(seen)
