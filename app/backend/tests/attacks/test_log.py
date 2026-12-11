"""Attacks on the desk log, the record of who did what: one request is one whole line, no request writes a line for somebody else, the
line is on the log before its record is on file, and a change the log cannot take is not made. Each is asked in the sandbox and on the
record."""
from __future__ import annotations

import json
import uuid
from typing import Any
from unittest import mock

from attacking_support import ABOUT_NO_DAY, CHANGES, READS, STALE, ZED, Attacked, refused_as
from deciding_support import ANALYST, ENGINEER, STRANGER, morning_to_decide, run_checks, write_draft
from desk_support import DESK_LOG, LIMIT, PRACTICE
from fastapi import FastAPI
from fastapi.routing import APIRoute
from premarket.practice.wall import TOKEN_HEADER

LONG_AGO = "1999-01-01T00:00:00Z"
LINE_BREAKS = ("\n", "\r\n", "\r", "\u2028", "\u2029", "\x85", "\x0b", "\x0c", "\x1c", "\x1d", "\x1e")
FORGED_LINE = '{"actor":"Ana Ruiz","kind":"decision","blocked":false}'
KEY_READERS = ("/api/tests/score", "/api/tests/path")                                       # the two that read the answer keys
# Marks made for this run, so that no file holds one before a test writes it: the copy of the repo holds the App's tests too.
RUN = uuid.uuid4().hex
WORDS = f"WORDS-{RUN} what the broker said off the record"
FEEDBACK_MARK, KEY_MARK, REFERENCE_MARK = (f"{what}-{RUN}" for what in ("FEEDBACK", "KEY", "REFERENCE"))
NOT_FOR_THE_AGENT = {"feedback/practice/zz_case.json": FEEDBACK_MARK, "evals/golden/zz_canary.json": KEY_MARK,
                     "evals/reference/zz_canary.json": REFERENCE_MARK}
NOTES, APPROVALS = "feedback/notes/practice.json", "runs/practice/approvals.json"
NO_ROOM = (28, "No space left on device")


def test_every_change_of_the_app_is_among_the_changes_the_attacks_send(app: FastAPI) -> None:
    routes = {(method, route.path) for route in app.routes if isinstance(route, APIRoute) for method in route.methods - {"GET"}}
    assert routes == {(method, path) for method, path, _ in CHANGES}


def test_a_line_break_in_a_name_makes_no_second_line_and_no_line_of_another_person(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    market, digest = desk.a_market_to_decide(), desk.digest_of_draft()
    for mark in LINE_BREAKS:
        by = f"Mallory{mark}{FORGED_LINE}"
        before = len(desk.log_records())
        asked = (desk.put("/api/desk", {"name": by, "role": "engineer", "by": by}),
                 desk.put("/api/settings", {"key": LIMIT, "value": 7, "by": by}),
                 desk.post("/api/board/decision", desk.board_body(market, by=by)), desk.post("/api/notes", desk.note_body(by=by)),
                 desk.post("/api/drafts/decision", desk.draft_body(by=by, sha256=digest)))
        assert len(desk.whole_lines()) - before == len(asked), repr(mark)
    lines = desk.whole_lines()
    assert [line for line in lines if line["actor"] == ANALYST] == []
    assert len(desk.read(f"/api/logs?day={PRACTICE}")["desk"]["events"]) == len(lines)
    assert desk.records(APPROVALS) == []


def test_a_forged_line_inside_a_note_or_a_reason_stays_inside_it(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    forged = (f'Seen.\n{{"ts":"{LONG_AGO}","actor":"Ana Ruiz","kind":"decision","text":"approved Broker.md. Nothing was sent.",'
              '"blocked":false}')
    noted = desk.post("/api/notes", desk.note_body(text=forged, by=STRANGER))
    rejected = desk.post("/api/drafts/decision", desk.draft_body(by="Ben Okoye", decision="rejected", note=forged))
    assert (noted.status_code, rejected.status_code) == (200, 200), noted.text + rejected.text
    assert [(line["actor"], line["kind"]) for line in desk.whole_lines()] == [(STRANGER, "note"), ("Ben Okoye", "decision")]
    assert [note["text"] for note in desk.json_of(NOTES)] == [forged]
    assert [(record["decision"], record["note"]) for record in desk.json_of(APPROVALS)] == [("rejected", forged)]


def test_a_draft_named_with_a_line_separator_cannot_hide_or_add_a_line(desk: Attacked) -> None:
    name = "Bro\u2028ker.md"            # the agent names its drafts, and the guard lets any name that ends in .md through
    write_draft(desk.root, name, "# To Broker\n\nOne line.\n", PRACTICE)
    body = desk.draft_body(draft=name, decision="rejected", note="No.", sha256=desk.digest_of_draft(name))
    answer = desk.post("/api/drafts/decision", body)
    assert answer.status_code == 200, answer.text
    assert [(line["kind"], line["actor"]) for line in desk.whole_lines()] == [("decision", ANALYST), ("blocked", "the history")]
    assert [record["draft"] for record in desk.json_of(APPROVALS)] == [name]


def test_the_words_of_a_note_are_kept_in_the_notes_file_and_nowhere_the_agent_reads(desk: Attacked) -> None:
    run_checks(desk.app)
    refused_as(desk.post("/api/notes", desk.note_body(text=WORDS, about={"kind": "market", "id": "XNOPE"})), (404, "not_in_this_run"))
    assert desk.files_holding(WORDS) == []
    assert desk.post("/api/notes", desk.note_body(text=WORDS)).status_code == 200
    assert desk.files_holding(WORDS) == [NOTES]


def test_what_the_agent_may_not_read_is_never_written_where_it_reads(desk: Attacked) -> None:
    for name, mark in NOT_FOR_THE_AGENT.items():
        (desk.root / name).parent.mkdir(parents=True, exist_ok=True)
        (desk.root / name).write_text(json.dumps({"words": mark}), encoding="utf-8")
    morning_to_decide(desk.app)
    for path in READS:
        for mark in (KEY_MARK, REFERENCE_MARK):
            assert mark not in desk.get(path).text, path
    assert [answer.status_code for answer in desk.every_kind_of_change()] == [200] * 5
    for path in KEY_READERS:
        desk.post(path, {"day": PRACTICE, "by": ANALYST})
    for name, mark in NOT_FOR_THE_AGENT.items():
        assert desk.files_holding(mark) == [name], mark


def test_at_its_size_limit_the_log_takes_no_change_and_no_change_is_made_without_it(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    line = {"ts": "2026-11-04T07:00:00Z", "source": "person", "actor": ANALYST, "kind": "note", "text": "left a note", "detail": None,
            "blocked": False, "day": PRACTICE}
    log = desk.root / DESK_LOG
    log.write_text((json.dumps(line) + "\n") * 400, encoding="utf-8")
    desk.app.store.limit_bytes = log.stat().st_size
    seen = desk.seen()
    asked = [(method, path, body if path in ABOUT_NO_DAY else {**body, "day": PRACTICE}) for method, path, body in CHANGES]
    for method, path, body in [*asked, ("POST", "/api/drafts/decision", desk.draft_body()), ("POST", "/api/notes", desk.note_body())]:
        refused_as(desk.api(method, path, body), (409, "log_full"), about=path)
    desk.put("/api/desk", ZED, headers={TOKEN_HEADER: None})
    desk.put("/api/desk", ZED, headers={"Origin": "https://evil.example"})
    desk.nothing_written(seen)
    assert desk.get(f"/api/logs?day={PRACTICE}").status_code == 200


def test_a_decision_whose_line_cannot_be_written_is_not_recorded(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    seen = desk.seen()
    with mock.patch.object(desk.app.store, "write", side_effect=OSError(*NO_ROOM)):
        asked = desk.every_kind_of_change()
    for answer in asked:
        refused_as(answer, (503, "log_unwritable"), (409, "log_unwritable"))
    assert desk.changed_since(seen) == []


def test_the_line_is_in_the_log_before_the_record_is_on_file(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    start, lines_at = len(desk.log_records()), {}
    with desk.watching_records(lambda name: lines_at.setdefault(name, len(desk.log_records()) - start)):
        answers = desk.every_kind_of_change()
    assert [answer.status_code for answer in answers] == [200] * 5
    # The App stopped between the two leaves a line and no record, never a record and no line: each record found its own line there.
    assert lines_at == {APPROVALS: 1, "runs/practice/board_decisions.json": 2, NOTES: 3, "config/people.json": 4,
                        "config/thresholds.json": 5}


def test_a_record_that_cannot_be_put_on_file_is_refused_and_a_second_line_says_so(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    seen = desk.seen()

    def no_room(name: str) -> None:
        raise OSError(NO_ROOM[0], f"{NO_ROOM[1]}: {name}")

    with desk.watching_records(no_room):
        answers = desk.every_kind_of_change()
    for answer in answers:
        refused_as(answer, (503, "record_unwritable"))
    assert desk.changed_since(seen) == [DESK_LOG]
    assert len(desk.whole_lines()) - seen.lines == 2 * len(answers)


def refused_changes(desk: Attacked) -> tuple[tuple[str, str, dict[str, Any], tuple[int, str]], ...]:
    """One change for each check that can refuse one, with the refusal the contract names: (method, path, body, (status, code))."""
    item, digest = desk.an_explanation_to_confirm()
    market = desk.a_market_to_decide()
    word = {"day": PRACTICE, "item_id": item, "decision": "refused", "by": ANALYST, "digest": digest}
    drafts, board, words, notes = "/api/drafts/decision", "/api/board/decision", "/api/explanations/decision", "/api/notes"
    return (("POST", drafts, desk.draft_body(by=ENGINEER), (403, "role_not_allowed")),
            ("POST", drafts, desk.draft_body(by=""), (400, "name_needed")),
            ("POST", drafts, desk.draft_body(decision="maybe"), (400, "bad_decision")),
            ("POST", drafts, desk.draft_body(draft="Nobody.md"), (404, "draft_not_found")),
            ("POST", drafts, desk.draft_body(decision="rejected", sha256=STALE), (409, "draft_changed")),
            ("POST", drafts, desk.draft_body(), (409, "approval_blocked")),       # an explanation still waits for a person
            ("POST", board, desk.board_body(market, by=ANALYST), (403, "role_not_allowed")),
            ("POST", board, desk.board_body("XNOPE"), (404, "market_not_found")),
            ("POST", board, desk.board_body(market, decision="sell"), (400, "bad_decision")),
            ("POST", board, desk.board_body(market, digest=STALE), (409, "board_changed")),
            ("POST", words, {**word, "by": STRANGER}, (403, "person_not_saved")),
            ("POST", words, {**word, "item_id": "0:Nobody"}, (404, "not_explained")),
            ("POST", words, {**word, "digest": STALE}, (409, "explanation_changed")),
            ("POST", notes, desk.note_body(about={"kind": "market", "id": "XNOPE"}), (404, "not_in_this_run")),
            ("POST", notes, desk.note_body(text=""), (400, "bad_note")),
            ("PUT", "/api/settings", {"key": "no.such.limit", "value": 1, "by": ANALYST}, (400, "bad_setting")),
            ("PUT", "/api/settings", {"key": LIMIT, "value": "a lot", "by": ANALYST}, (400, "bad_setting")),
            ("PUT", "/api/desk", {**ZED, "role": "owner of everything"}, (400, "bad_desk")),
            ("PUT", "/api/desk", {**ZED, "by": ANALYST}, (403, "only_your_own_role")))


def test_after_a_refusal_by_any_check_no_line_says_the_change_was_made(desk: Attacked) -> None:
    for method, path, body, refusal in refused_changes(desk):
        seen = desk.seen()
        refused_as(desk.api(method, path, body), refusal, about=(path, refusal))
        desk.no_record(seen, (path, refusal))
        assert [line["blocked"] for line in desk.whole_lines()[seen.lines:]] == [True], (path, refusal)

