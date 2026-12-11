"""The area `decisions` (desk/api/decisions.py): what a person decides in the App. A hold or trade (POST /board/decision), a draft approved
or rejected (POST /drafts/decision), an explanation of the agent's confirmed or refused (POST /explanations/decision) and a note
(POST /notes): the join (tests/join/) holds what the capture records of each, and each is recorded under the person's own name and role, on
the digest of what they read, its desk-log line first, the history then taking in what was recorded; and each refusal the contract lists is
one plain sentence, one blocked line and nothing recorded."""
from __future__ import annotations

import hashlib
import shutil
from typing import Any

import httpx
import pytest
from deciding_support import (
    ANALYST,
    DRAFT,
    ENGINEER,
    NOTHING_RECORDED,
    TRADER,
    change,
    draft_digest,
    explained_by_the_agent,
    explanation_digest,
    lines_after,
    morning_to_decide,
    note_on,
    on_file,
    passed_cite_check,
    run_checks,
    save_the_desk,
    what_changed,
    write_draft,
    write_findings,
)
from desk_support import PRACTICE, UTC_STAMP, changed_between, client_of, desk_log, done, files_of, refused
from fastapi.testclient import TestClient
from premarket.ledger.history import history_folder

from desk.core.context import DeskContext, Options, open_context
from desk.main import create_app
from desk.settings import Settings

BOARD, DRAFTS, EXPLANATIONS, NOTES = "/api/board/decision", "/api/drafts/decision", "/api/explanations/decision", "/api/notes"
DUE = ("not_ready", "ready_with_exceptions")         # a market a hold or trade can be recorded for
SHUT = ("closed", "not_due_yet")


@pytest.fixture(autouse=True)
def the_desk(context: DeskContext) -> None:
    """Every test's copy has an analyst, a trader and an engineer saved, as each would save themselves."""
    save_the_desk(context.root)


def post(client: TestClient, context: DeskContext, path: str, body: object) -> httpx.Response:
    return change(client, context, "POST", path, body)


def refusals_since(context: DeskContext, before: int) -> list[dict[str, Any]]:
    return [line for line in lines_after(context.root, before) if line["blocked"]]


# ---- hold or trade -----------------------------------------------------------------------------------------------------------------
def board_of(client: TestClient, day: str = PRACTICE) -> dict[str, Any]:
    answer: dict[str, Any] = done(client.get(f"/api/board?day={day}"))
    return answer


def market_with(client: TestClient, statuses: tuple[str, ...], day: str = PRACTICE) -> dict[str, Any]:
    return next(market for market in board_of(client, day)["markets"] if market["status"] in statuses)


def hold(read: dict[str, Any], decision: str = "hold", by: str = TRADER, day: str = PRACTICE, **changed: object) -> dict[str, Any]:
    """A hold or trade of a market as the person read it on the board: its mic and its digest."""
    return dict({"day": day, "market": read["mic"], "decision": decision, "by": by, "digest": read["digest"]}, **changed)


def test_a_trader_holds_a_market_and_the_answer_is_the_board_with_the_hold_on_record(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    market = market_with(client, DUE)
    answer = done(post(client, context, BOARD, hold(market)))
    assert [(found["market"], found["decision"], found["by"]) for found in answer["decisions"]] == [(market["mic"], "hold", TRADER)]
    assert answer == board_of(client)
    record = on_file(context, "runs", PRACTICE, "board_decisions.json")
    assert [(found["market"], found["decision"], found["by"], found["role"]) for found in record] == [
        (market["mic"], "hold", TRADER, "execution_trader")]
    assert UTC_STAMP.fullmatch(record[0]["at"])
    assert [(line["kind"], line["actor"], line["blocked"], line["day"]) for line in desk_log(context.root)] == [
        ("decision", TRADER, False, PRACTICE)]


def test_a_second_word_on_a_market_is_kept_after_the_first(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    market = market_with(client, DUE)
    done(post(client, context, BOARD, hold(market)))
    done(post(client, context, BOARD, hold(market_with(client, DUE), decision="trade")))
    assert [found["decision"] for found in on_file(context, "runs", PRACTICE, "board_decisions.json")] == ["hold", "trade"]


def test_a_market_that_changed_after_it_was_read_is_not_decided(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    market = market_with(client, DUE)
    write_findings(context.root)                 # the agents' findings pass the number check: the blockers now carry their notes
    passed_cite_check(context.root)
    assert next(found for found in board_of(client)["markets"] if found["mic"] == market["mic"])["digest"] != market["digest"]
    before, lines = files_of(context.root), len(desk_log(context.root))
    message = refused(post(client, context, BOARD, hold(market)), 409, "board_changed")
    assert NOTHING_RECORDED in message
    assert what_changed(context.root, before) == []
    assert len(refusals_since(context, lines)) == 1


@pytest.mark.parametrize("digest", [None, "", 5, "absent"])
def test_a_hold_or_trade_needs_the_digest_of_the_market_that_was_read(client: TestClient, context: DeskContext, digest: object) -> None:
    run_checks(context)
    body = hold(market_with(client, DUE))
    if digest == "absent":
        del body["digest"]
    else:
        body["digest"] = digest
    before = files_of(context.root)
    assert NOTHING_RECORDED in refused(post(client, context, BOARD, body), 400, "bad_digest")
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize("by", [ENGINEER, ANALYST, "Nobody Saved"])
def test_only_an_execution_trader_may_hold_or_trade(client: TestClient, context: DeskContext, by: str) -> None:
    run_checks(context)
    before, lines = files_of(context.root), len(desk_log(context.root))
    assert "Execution trader" in refused(post(client, context, BOARD, hold(market_with(client, DUE), by=by)), 403, "role_not_allowed")
    assert what_changed(context.root, before) == []
    assert [(line["actor"], line["kind"]) for line in refusals_since(context, lines)] == [(by, "blocked")]


def test_a_market_that_is_closed_or_not_due_yet_has_nothing_to_decide(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    shut = [market for market in board_of(client)["markets"] if market["status"] in SHUT]
    assert shut
    before = files_of(context.root)
    for market in shut:
        assert NOTHING_RECORDED in refused(post(client, context, BOARD, hold(market)), 409, "nothing_to_decide"), market["mic"]
    assert what_changed(context.root, before) == []


def test_before_the_checks_have_run_there_is_no_board_to_decide_on(client: TestClient, context: DeskContext) -> None:
    body = {"day": PRACTICE, "market": "XLON", "decision": "hold", "by": TRADER, "digest": "0" * 64}
    refused(post(client, context, BOARD, body), 409, "no_run")


@pytest.mark.parametrize(("changed", "status", "code"), [
    ({"market": "XNOPE"}, 404, "market_not_found"), ({"decision": "wait"}, 400, "bad_decision"), ({"market": 5}, 400, "bad_market"),
    ({"by": "NAME"}, 400, "name_needed"), ({"day": "nowhere"}, 404, "day_not_found"), ({"day": "../x"}, 400, "bad_name")])
def test_the_other_refusals_of_a_hold_or_trade(client: TestClient, context: DeskContext, changed: dict[str, object], status: int,
                                               code: str) -> None:
    run_checks(context)
    before = files_of(context.root)
    refused(post(client, context, BOARD, hold(market_with(client, DUE), **changed)), status, code)
    assert what_changed(context.root, before) == []


# ---- a draft -----------------------------------------------------------------------------------------------------------------------
def decision_on(context: DeskContext, **changed: object) -> dict[str, Any]:
    return dict({"day": PRACTICE, "draft": DRAFT, "by": ANALYST, "decision": "approved", "note": "", "sha256": draft_digest(context)},
                **changed)


def test_an_analyst_approves_the_text_they_read_under_their_name_and_role(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    answer = done(post(client, context, DRAFTS, decision_on(context, note="Checked with the broker.")))
    record = answer["record"]
    assert answer["ok"] is True
    assert (record["draft"], record["decision"], record["by"], record["role"], record["note"], record["sha256"]) == (
        DRAFT, "approved", ANALYST, "aomc_analyst", "Checked with the broker.", draft_digest(context))
    assert on_file(context, "runs", PRACTICE, "approvals.json") == [record]
    lines = desk_log(context.root)
    assert [(line["kind"], line["actor"], line["blocked"], line["day"]) for line in lines] == [("decision", ANALYST, False, PRACTICE)]
    assert DRAFT in lines[0]["text"]
    assert "Nothing was sent" in lines[0]["text"]


def test_a_decision_changes_no_other_file_of_the_run(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    run = context.root / "runs" / PRACTICE
    before = files_of(run)
    done(post(client, context, DRAFTS, decision_on(context)))
    after = files_of(run)
    assert sorted(set(after) - set(before)) == ["approvals.json"]
    assert [path for path in before if after.get(path) != before[path]] == []


def test_a_reject_is_never_blocked_and_keeps_its_reason(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    (context.root / "runs" / PRACTICE / "citation_check.json").unlink()
    record = done(post(client, context, DRAFTS, decision_on(context, decision="rejected", note="Wrong owner.")))["record"]
    assert (record["decision"], record["note"]) == ("rejected", "Wrong owner.")


@pytest.mark.parametrize("by", [ENGINEER, TRADER, "Nobody Saved"])
def test_only_an_aomc_analyst_may_decide_a_draft(client: TestClient, context: DeskContext, by: str) -> None:
    morning_to_decide(context)
    before, lines = files_of(context.root), len(desk_log(context.root))
    message = refused(post(client, context, DRAFTS, decision_on(context, by=by)), 403, "role_not_allowed")
    assert "nothing was recorded" in message.lower()
    assert what_changed(context.root, before) == []
    refusals = refusals_since(context, lines)
    assert [line["kind"] for line in refusals] == ["blocked"]
    assert "AOMC analyst" in refusals[0]["text"]


def test_an_approval_waits_for_a_passed_number_check_and_says_why(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    (context.root / "runs" / PRACTICE / "citation_check.json").unlink()
    before, lines = files_of(context.root), len(desk_log(context.root))
    message = refused(post(client, context, DRAFTS, decision_on(context)), 409, "approval_blocked")
    assert NOTHING_RECORDED in message
    assert "You can still reject it" in message
    assert what_changed(context.root, before) == []
    assert "was refused" in refusals_since(context, lines)[0]["text"]


def test_a_draft_that_changed_after_it_was_read_is_not_decided(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    stale = draft_digest(context)
    write_draft(context.root, DRAFT, "# To Broker\n\nA different line.\n")
    passed_cite_check(context.root)
    before = files_of(context.root)
    assert NOTHING_RECORDED in refused(post(client, context, DRAFTS, decision_on(context, sha256=stale)), 409, "draft_changed")
    assert what_changed(context.root, before) == []
    done(post(client, context, DRAFTS, decision_on(context)))


@pytest.mark.parametrize("by", [None, "", "   ", "NAME", "Your name", 7])
def test_a_decision_needs_a_name_and_a_placeholder_is_not_one(client: TestClient, context: DeskContext, by: object) -> None:
    morning_to_decide(context)
    before = files_of(context.root)
    refused(post(client, context, DRAFTS, decision_on(context, by=by)), 400, "name_needed")
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize("decision", ["approved", "rejected"])
@pytest.mark.parametrize("sha256", [None, "", 5, "absent"])
def test_a_decision_needs_the_digest_of_the_text_that_was_read(client: TestClient, context: DeskContext, decision: str,
                                                               sha256: object) -> None:
    morning_to_decide(context)
    body = decision_on(context, decision=decision)
    if sha256 == "absent":
        del body["sha256"]
    else:
        body["sha256"] = sha256
    before = files_of(context.root)
    assert NOTHING_RECORDED in refused(post(client, context, DRAFTS, body), 400, "bad_sha256")
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize(("changed", "status", "code"), [
    ({"decision": "maybe"}, 400, "bad_decision"), ({"note": "x" * 501}, 400, "bad_note"), ({"note": "bell\x07"}, 400, "bad_note"),
    ({"draft": "Nobody.md"}, 404, "draft_not_found"), ({"day": "nowhere"}, 404, "day_not_found")])
def test_the_other_refusals_of_a_decision_on_a_draft(client: TestClient, context: DeskContext, changed: dict[str, object], status: int,
                                                     code: str) -> None:
    morning_to_decide(context)
    before = files_of(context.root)
    refused(post(client, context, DRAFTS, decision_on(context, **changed)), status, code)
    assert what_changed(context.root, before) == []


AGENT_DRAFT = "# To Broker\n\nOne line.\n"          # what morning_to_decide writes for DRAFT


def test_an_analyst_approves_their_own_version_and_the_agents_draft_stays_as_it_was(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    draft = context.root / "runs" / PRACTICE / "drafts" / DRAFT
    agent = draft.read_bytes()
    mine = AGENT_DRAFT + "Please answer before the open.\n"
    record = done(post(client, context, DRAFTS, decision_on(context, text=mine)))["record"]
    assert (record["decision"], record["edited"], record["text"], record["sha256"]) == ("approved", True, mine, draft_digest(context))
    assert record["text_sha256"] == hashlib.sha256(mine.encode("utf-8")).hexdigest()
    assert draft.read_bytes() == agent
    assert on_file(context, "runs", PRACTICE, "approvals.json") == [record]


@pytest.mark.parametrize("text", [AGENT_DRAFT, "absent"])
def test_an_approval_of_the_draft_as_it_is_is_not_an_edit(client: TestClient, context: DeskContext, text: str) -> None:
    morning_to_decide(context)
    body = decision_on(context) if text == "absent" else decision_on(context, text=text)
    record = done(post(client, context, DRAFTS, body))["record"]
    assert (record["edited"], record["text"]) == (False, None)
    assert "text_sha256" not in record


@pytest.mark.parametrize("changed", [{"text": ""}, {"text": "  \n "}, {"text": "x" * 20001}, {"text": 5}, {"text": None},
                                     {"text": "My words \ud800."}, {"decision": "rejected", "text": "My own words."}])
def test_a_version_that_is_blank_too_long_or_sent_with_a_rejection_is_refused(client: TestClient, context: DeskContext,
                                                                               changed: dict[str, object]) -> None:
    morning_to_decide(context)
    before, lines = files_of(context.root), len(desk_log(context.root))
    assert NOTHING_RECORDED in refused(post(client, context, DRAFTS, decision_on(context, **changed)), 400, "bad_text")
    assert what_changed(context.root, before) == []
    assert [line["kind"] for line in refusals_since(context, lines)] == ["blocked"]


def test_a_version_of_20000_characters_is_kept(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    text = "x" * 20000
    assert done(post(client, context, DRAFTS, decision_on(context, text=text)))["record"]["text"] == text


def test_the_persons_version_is_held_to_the_number_check_and_nothing_is_recorded(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    before = files_of(context.root)
    mine = AGENT_DRAFT + "The approval is 123.45% of the request.\n"
    message = refused(post(client, context, DRAFTS, decision_on(context, text=mine)), 409, "approval_blocked")
    assert "Your version" in message
    assert "123.45%" in message
    assert NOTHING_RECORDED in message
    assert what_changed(context.root, before) == []


def test_the_sha256_is_still_the_agents_draft_as_it_was_read(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    mine = AGENT_DRAFT + "Mine.\n"
    body = decision_on(context, text=mine, sha256=hashlib.sha256(mine.encode("utf-8")).hexdigest())
    refused(post(client, context, DRAFTS, body), 409, "draft_changed")


def test_the_day_in_the_body_is_the_day_decided_and_without_one_the_day_the_app_opened_on(client: TestClient, context: DeskContext) -> None:
    morning_to_decide(context)
    morning_to_decide(context, "best_case")
    done(post(client, context, DRAFTS, decision_on(context, day="best_case", sha256=draft_digest(context, day="best_case"))))
    assert len(on_file(context, "runs", "best_case", "approvals.json")) == 1
    assert on_file(context, "runs", PRACTICE, "approvals.json") is None
    body = decision_on(context)
    del body["day"]
    done(post(client, context, DRAFTS, body))
    assert len(on_file(context, "runs", PRACTICE, "approvals.json")) == 1


# ---- an explanation of the agent's -------------------------------------------------------------------------------------------------
def word_on(context: DeskContext, entry: dict[str, Any], **changed: object) -> dict[str, Any]:
    return dict({"day": PRACTICE, "item_id": entry["item_id"], "decision": "confirmed", "by": ANALYST, "note": "",
                 "digest": explanation_digest(context, entry["item_id"])}, **changed)


def test_a_saved_person_confirms_an_explanation_and_the_record_carries_their_role(client: TestClient, context: DeskContext) -> None:
    entry = explained_by_the_agent(context)
    answer = done(post(client, context, EXPLANATIONS, word_on(context, entry, note="Seen it.")))
    record = answer["record"]
    assert answer["ok"] is True
    assert (record["item_id"], record["decision"], record["by"], record["role"], record["note"]) == (
        entry["item_id"], "confirmed", ANALYST, "aomc_analyst", "Seen it.")
    assert UTC_STAMP.fullmatch(record["at"])
    assert [(line["kind"], line["actor"], line["blocked"]) for line in desk_log(context.root)] == [("decision", ANALYST, False)]


def test_any_saved_person_may_give_a_word_and_a_refusal_is_kept(client: TestClient, context: DeskContext) -> None:
    entry = explained_by_the_agent(context)
    word = word_on(context, entry, by=ENGINEER, decision="refused", note="Not enough.")
    record = done(post(client, context, EXPLANATIONS, word))["record"]
    assert (record["by"], record["role"], record["decision"]) == (ENGINEER, "engineer", "refused")


def test_a_word_is_a_saved_persons(client: TestClient, context: DeskContext) -> None:
    entry = explained_by_the_agent(context)
    before, lines = files_of(context.root), len(desk_log(context.root))
    message = refused(post(client, context, EXPLANATIONS, word_on(context, entry, by="Nobody Saved")), 403, "person_not_saved")
    assert NOTHING_RECORDED in message
    assert "Say who you are first: click your name in the top bar." in message
    assert what_changed(context.root, before) == []
    assert len(refusals_since(context, lines)) == 1


def test_an_explanation_that_changed_after_it_was_read_is_not_confirmed(client: TestClient, context: DeskContext) -> None:
    entry = explained_by_the_agent(context)
    stale = explanation_digest(context, entry["item_id"])
    passed_cite_check(context.root, PRACTICE, (dict(entry, explanation="It answered, honestly."),))
    before = files_of(context.root)
    message = refused(post(client, context, EXPLANATIONS, word_on(context, entry, digest=stale)), 409, "explanation_changed")
    assert NOTHING_RECORDED in message
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize("decision", ["confirmed", "refused"])
@pytest.mark.parametrize("digest", [None, "", 5, "absent"])
def test_a_word_needs_the_digest_of_the_explanation_that_was_read(client: TestClient, context: DeskContext, decision: str,
                                                                   digest: object) -> None:
    entry = explained_by_the_agent(context)
    body = word_on(context, entry, decision=decision)
    if digest == "absent":
        del body["digest"]
    else:
        body["digest"] = digest
    before = files_of(context.root)
    assert NOTHING_RECORDED in refused(post(client, context, EXPLANATIONS, body), 400, "bad_digest")
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize(("changed", "status", "code"), [
    ({"item_id": "3:Nobody"}, 404, "not_explained"), ({"decision": "maybe"}, 400, "bad_decision"), ({"by": "NAME"}, 400, "name_needed"),
    ({"item_id": 5}, 400, "bad_item")])
def test_the_other_refusals_of_a_word_on_an_explanation(client: TestClient, context: DeskContext, changed: dict[str, object], status: int,
                                                        code: str) -> None:
    entry = explained_by_the_agent(context)
    before = files_of(context.root)
    refused(post(client, context, EXPLANATIONS, word_on(context, entry, **changed)), status, code)
    assert what_changed(context.root, before) == []


# ---- what every one of these changes does ------------------------------------------------------------------------------------------
def a_body_for_each(client: TestClient, context: DeskContext) -> dict[str, dict[str, Any]]:
    """A body each change of this area would record, on a morning with an explanation waiting for a word: the draft is rejected, because
    an approval waits for that word and a reject never waits."""
    entry = explained_by_the_agent(context)
    return {BOARD: hold(market_with(client, DUE)), DRAFTS: decision_on(context, decision="rejected"), EXPLANATIONS: word_on(context, entry),
            NOTES: note_on()}


@pytest.mark.parametrize("path", [BOARD, DRAFTS, EXPLANATIONS, NOTES])
def test_the_history_takes_in_what_was_recorded_and_nothing_of_a_refusal(client: TestClient, context: DeskContext, path: str) -> None:
    bodies = a_body_for_each(client, context)
    kept = history_folder(context.root)
    shutil.rmtree(kept, ignore_errors=True)         # the copy's own history, made again by the change below
    refused(post(client, context, path, dict(bodies[path], by="NAME")), 400, "name_needed")
    assert not kept.exists(), "a refused change brought the history up to date"
    done(post(client, context, path, bodies[path]))
    answer = done(client.get("/api/history"))
    assert (answer["intact"], answer["problems"]) == (True, []), answer
    assert answer["rows"] > 0


@pytest.mark.parametrize("path", [BOARD, DRAFTS, EXPLANATIONS, NOTES])
def test_a_body_that_is_not_an_object_is_refused(client: TestClient, context: DeskContext, path: str) -> None:
    before = files_of(context.root)
    refused(post(client, context, path, [1]), 400, "bad_body")
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize("path", [BOARD, DRAFTS, EXPLANATIONS, NOTES])
def test_at_its_size_limit_the_desk_log_takes_no_decision(settings: Settings, path: str) -> None:
    full = open_context(settings, Options(log_limit=10))
    try:
        save_the_desk(full.root)
        with client_of(create_app(settings, full)) as asking:
            body = a_body_for_each(asking, full)[path]
            (full.root / "runs" / "desk.log.jsonl").write_text("x" * 20, encoding="utf-8")
            before = files_of(full.root)
            assert "is full" in refused(post(asking, full, path, body), 409, "log_full")
        assert changed_between(before, files_of(full.root)) == []          # the desk log too: a full log takes no line
    finally:
        full.stop()
