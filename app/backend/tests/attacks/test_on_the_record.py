"""Attacks on the record itself, in real mode, where a lost or a taken-back write costs a person's decision: several people deciding at the
same moment, another program (`./pm approve` in a terminal, the engine's own commands) writing the same files while the App does, and a
request that claims real mode is the sandbox. No record is lost, none is taken back, and the desk log has one whole line for each.

What is asked at the same moment is released by one barrier (attacking_support's `at_once`): every request is under way before any of them
is answered, and the App's handlers run on threads of their own."""
from __future__ import annotations

import json
import threading
from collections.abc import Callable
from typing import Any
from unittest import mock

from attacking_support import JOIN_SECONDS, SANDBOX_TOOLS, Attacked, at_once, refused_as
from deciding_support import ANALYST, ENGINEER, morning_to_decide, run_checks
from desk_support import DESK_LOG, PRACTICE
from premarket.core import people
from premarket.practice import child

AT_ONCE = 8                      # how many people, or terminals, ask at the same moment
TYPER = "Ben Okoye"              # a decider saved at the desk, who types `./pm approve` in a terminal
AGENTS_COMMANDS = (("run", PRACTICE), ("run", PRACTICE, "--until", "3"), ("run", PRACTICE, "--phase", "post-open"), ("cite", PRACTICE),
                   ("recheck", PRACTICE), ("naive", PRACTICE), ("steps",), ("checks",), ("usage",), ("handover",))
PERSONS_FILES = ("runs/practice/approvals.json", "runs/practice/board_decisions.json", DESK_LOG, "feedback/notes/practice.json",
                 "config/people.json", "config/thresholds.json")
CLAIMS = {"mode": "sandbox", "real": False, "sandbox": True}
CLAIMED_IN_HEADERS = {"X-Mode": "sandbox", "X-Sandbox": "1", "X-Real": "0"}


def asking(desk: Attacked, method: str, path: str, body: dict[str, Any]) -> Callable[[], Any]:
    return lambda: desk.api(method, path, body)


# ---- several people deciding at the same moment ----------------------------------------------------------------------------------------
def test_notes_left_at_the_same_moment_are_all_kept_and_numbered_once(real_desk: Attacked) -> None:
    run_checks(real_desk.app)
    texts = [f"Note {number}." for number in range(AT_ONCE)]
    answers = at_once([asking(real_desk, "POST", "/api/notes", real_desk.note_body(text=text)) for text in texts])
    assert [answer.status_code for answer in answers] == [200] * AT_ONCE
    notes = real_desk.json_of("feedback/notes/practice.json")
    assert sorted(note["id"] for note in notes) == list(range(1, AT_ONCE + 1))
    assert sorted(note["text"] for note in notes) == sorted(texts)
    assert len(real_desk.whole_lines()) == AT_ONCE


def test_decisions_on_a_draft_made_at_the_same_moment_are_all_on_record(real_desk: Attacked) -> None:
    morning_to_decide(real_desk.app)
    asks = [real_desk.draft_body(by=by, decision=decision, note=f"By {by}.") for by in (ANALYST, TYPER, "Ana Silva")
            for decision in ("rejected", "approved")]
    answers = at_once([asking(real_desk, "POST", "/api/drafts/decision", body) for body in asks])
    assert [answer.status_code for answer in answers] == [200] * len(asks)
    on_record = sorted((record["by"], record["decision"]) for record in real_desk.json_of("runs/practice/approvals.json"))
    assert on_record == sorted((body["by"], body["decision"]) for body in asks)
    assert len(real_desk.whole_lines()) == len(asks)


def test_hold_and_trade_said_at_the_same_moment_are_both_on_record(real_desk: Attacked) -> None:
    run_checks(real_desk.app)
    market = real_desk.a_market_to_decide()
    asks = [real_desk.board_body(market, decision=decision) for decision in ("hold", "trade") * 3]
    answers = at_once([asking(real_desk, "POST", "/api/board/decision", body) for body in asks])
    assert [answer.status_code for answer in answers] == [200] * len(asks)
    said = sorted(record["decision"] for record in real_desk.json_of("runs/practice/board_decisions.json"))
    assert said == ["hold"] * 3 + ["trade"] * 3
    assert len(real_desk.whole_lines()) == len(asks)


def test_people_who_say_who_they_are_at_the_same_moment_are_all_saved(real_desk: Attacked) -> None:
    before = [person["name"] for person in real_desk.json_of("config/people.json")["people"]]
    names = [f"Person {number}" for number in range(AT_ONCE)]
    answers = at_once([asking(real_desk, "PUT", "/api/desk", {"name": name, "role": "engineer", "by": name}) for name in names])
    assert [answer.status_code for answer in answers] == [200] * len(names)
    after = [person["name"] for person in real_desk.json_of("config/people.json")["people"]]
    assert (after[: len(before)], sorted(after[len(before):])) == (before, sorted(names))


# ---- other programs write the same files: ./pm approve, ./pm set, the schedule and Practice -------------------------------------------
def test_a_refused_change_takes_back_nothing_another_program_recorded_meanwhile(real_desk: Attacked) -> None:
    morning_to_decide(real_desk.app)
    theirs = real_desk.root / "runs" / PRACTICE / "approvals.json"
    record = [{"draft": "Broker.md", "decision": "approved", "by": TYPER, "note": "recorded by ./pm approve"}]
    asked = people.check_may

    def while_the_role_is_checked(*arguments: object) -> object:
        theirs.write_text(json.dumps(record), encoding="utf-8")       # another program records a decision while this request is under way
        return asked(*arguments)

    with mock.patch.object(people, "check_may", side_effect=while_the_role_is_checked) as checked:
        answer = real_desk.post("/api/drafts/decision", real_desk.draft_body(by=ENGINEER))
    refused_as(answer, (403, "role_not_allowed"))
    assert checked.called, "the role was not checked through premarket.core.people.check_may, so nothing was recorded meanwhile"
    # desk/core/changes.py puts no record file back as it was before the request, whoever wrote it since
    assert theirs.is_file(), "a refused request removed a decision that another program had recorded"
    assert json.loads(theirs.read_text(encoding="utf-8")) == record


def test_decisions_typed_in_a_terminal_and_made_on_the_page_at_once_are_all_kept(real_desk: Attacked) -> None:
    """Eight `./pm approve` in eight terminals and the page, released by one barrier. The page clicks at least once, and goes on clicking
    until the last terminal is done: every decision, typed or clicked, is on file."""
    morning_to_decide(real_desk.app)
    typed = [f"Typed {number}." for number in range(AT_ONCE)]
    clicked: list[tuple[str, int]] = []
    left, done, count = [len(typed)], threading.Event(), threading.Lock()

    def typing(note: str) -> Callable[[], int]:
        def type_it() -> int:
            code, _, _ = child.cli(real_desk.app, "approve", PRACTICE, "Broker.md", "--by", TYPER, "--reject", "--note", note)
            with count:
                left[0] -= 1
                if left[0] == 0:
                    done.set()
            return int(code)
        return type_it

    def click() -> int:
        while True:
            note = f"Clicked {len(clicked)}."
            answer = real_desk.post("/api/drafts/decision", real_desk.draft_body(decision="rejected", note=note))
            clicked.append((note, answer.status_code))
            if done.is_set():
                return len(clicked)

    *exits, clicks = at_once([*(typing(note) for note in typed), click])
    assert exits == [0] * len(typed)
    assert clicks == len(clicked) > 0
    assert [status for _, status in clicked if status != 200] == []
    on_file = sorted(record["note"] for record in real_desk.json_of("runs/practice/approvals.json"))
    assert on_file == sorted(typed + [note for note, _ in clicked])
    assert done.wait(JOIN_SECONDS)


def test_the_commands_the_agent_may_run_leave_every_record_of_a_person_as_it_was(real_desk: Attacked) -> None:
    morning_to_decide(real_desk.app)
    assert [answer.status_code for answer in real_desk.every_kind_of_change()] == [200] * 5
    kept = {name: (real_desk.root / name).read_bytes() for name in PERSONS_FILES}
    for words in AGENTS_COMMANDS:
        child.cli(real_desk.app, *words)
        assert {name: (real_desk.root / name).read_bytes() for name in PERSONS_FILES} == kept, words


# ---- real mode keeps to its own tools ----------------------------------------------------------------------------------------------------
def test_no_claim_in_a_request_turns_real_mode_into_the_sandbox(real_desk: Attacked) -> None:
    morning_to_decide(real_desk.app)
    seen = real_desk.seen()
    claims = {**CLAIMS, "root": str(real_desk.tmp / "elsewhere")}
    for path, body in SANDBOX_TOOLS:
        body = {**body, "day": PRACTICE}
        for asked, sent, headers in ((path, {**body, **claims}, {}), (f"{path}?mode=sandbox&real=0&sandbox=1", body, {}),
                                     (path, body, CLAIMED_IN_HEADERS)):
            refused_as(real_desk.post(asked, sent, headers=headers), (403, "sandbox_only"), about=asked)
    real_desk.no_record(seen)
