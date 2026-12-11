"""The area `people` (desk/api/people.py): who is at the desk. GET /desk answers as the workshop app's own desk, and the join (tests/join/)
holds what the capture records of it; PUT /desk saves a person under their own name, writes config/people.json and one line of the desk log
and nothing else, and answers like GET; every refusal the contract lists is one plain sentence and nothing written.

And one rule for a person's name, at every door of the App: who decides, who notes, who sets a limit, who says who they are, who makes the
sandbox again, and the actor of every line of the desk log. premarket/core/names.py is the rule: a name may hold any character a person can
see,
and is refused only for one nobody can see. A note or a reason is held to a rule of its own, which lets joiners and soft hyphens through."""
from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from deciding_support import ANALYST, TRADER, change, morning_to_decide, run_checks, save_the_desk, what_changed
from desk_support import PRACTICE, UTC_STAMP, changed_between, client_of, desk_log, files_of, refused, strings_in
from fastapi.testclient import TestClient
from premarket.core import people
from premarket.ledger import history
from premarket.ledger.history import history_folder

from desk.core.context import DeskContext, Options, open_context
from desk.main import create_app
from desk.settings import Settings

DESK = "/api/desk"
PEOPLE = "config/people.json"
ASKS = (("Ola Trader", "execution_trader", True, "Ola Trader"), ("Eli Engineer", "engineer", False, "Eli Engineer"),
        ("  zoe   ANALYST ", "aomc_analyst", True, "zoe analyst"))


def put(client: TestClient, context: DeskContext, body: object) -> httpx.Response:
    return change(client, context, "PUT", DESK, body)


def saying(name: str = TRADER, role: object = "execution_trader", by: object = TRADER, **more: object) -> dict[str, Any]:
    return dict({"name": name, "role": role, "by": by}, **more)


def without_set_at(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{key: value for key, value in entry.items() if key != "set_at"} for entry in entries]


# ---- GET /desk ---------------------------------------------------------------------------------------------------------------------
def test_the_desk_is_the_workshop_apps_desk_with_its_problems(client: TestClient, context: DeskContext) -> None:
    answer = client.get(DESK)
    assert answer.status_code == 200
    assert answer.json() == dict(people.desk_view(context.root / "config"), problems=[])
    assert sorted(answer.json()["roles"]) == ["aomc_analyst", "engineer", "execution_trader"]
    meta = client.get("/api/meta").json()
    assert (meta["people"], meta["roles"]) == (answer.json()["people"], answer.json()["roles"])


def test_a_desk_file_that_cannot_be_read_is_refused_in_one_sentence(client: TestClient, context: DeskContext) -> None:
    (context.root / "config" / "desk.json").write_text("not json", encoding="utf-8")
    refused(client.get(DESK), 409, "desk_unreadable")


# ---- PUT /desk ---------------------------------------------------------------------------------------------------------------------
def test_saying_who_you_are_writes_what_the_engine_writes_and_answers_like_get(client: TestClient, context: DeskContext,
                                                                                tmp_path: Path) -> None:
    scratch = tmp_path / "scratch"
    shutil.copytree(context.root / "config", scratch / "config")
    for name, role, codes, by in ASKS:
        expected = people.save_person(scratch, name, role, codes, by)
        answer = put(client, context, saying(name, role, by, codes=codes))
        assert answer.status_code == 200, answer.text
        assert answer.json() == client.get(DESK).json()
        assert without_set_at(answer.json()["people"]) == without_set_at(expected["people"])
        assert UTC_STAMP.fullmatch(answer.json()["people"][-1]["set_at"])
    assert "story_at" in client.get(DESK).json()["people"][-1]


def test_it_writes_the_people_file_and_one_line_of_the_log_and_nothing_else(client: TestClient, context: DeskContext,
                                                                             settings: Settings) -> None:
    before, given = files_of(context.root), files_of(settings.root)
    assert put(client, context, saying(codes=True)).status_code == 200
    assert changed_between(before, files_of(context.root)) == [PEOPLE, "runs/desk.log.jsonl"]
    assert changed_between(given, files_of(settings.root)) == []
    lines = desk_log(context.root)
    assert [(line["actor"], line["kind"], line["blocked"]) for line in lines] == [(TRADER, "decision", False)]
    assert TRADER in lines[0]["text"]
    assert "Execution trader" in lines[0]["text"]


def test_saying_who_you_are_is_not_a_record_the_history_takes_in(client: TestClient, context: DeskContext) -> None:
    kept = history_folder(context.root)
    shutil.rmtree(kept, ignore_errors=True)
    assert put(client, context, saying()).status_code == 200
    assert not kept.exists()


def test_without_codes_a_person_keeps_what_they_saved(client: TestClient, context: DeskContext) -> None:
    put(client, context, saying())
    assert client.get(DESK).json()["people"][-1]["codes"] is False
    put(client, context, saying(codes=True))
    put(client, context, saying(role="engineer"))
    saved = [entry for entry in client.get(DESK).json()["people"] if entry["name"] == TRADER]
    assert [(entry["role"], entry["codes"]) for entry in saved] == [("engineer", True)]


def test_a_person_is_saved_once_and_the_others_stay(client: TestClient, context: DeskContext) -> None:
    before = client.get(DESK).json()["people"]
    put(client, context, saying())
    put(client, context, saying("ola  TRADER", "aomc_analyst", "ola  TRADER"))
    after = client.get(DESK).json()["people"]
    assert after[:len(before)] == before
    assert [(entry["name"], entry["role"]) for entry in after[len(before):]] == [("ola TRADER", "aomc_analyst")]


def test_a_role_is_saved_by_the_person_it_is_about(client: TestClient, context: DeskContext) -> None:
    before = files_of(context.root)
    message = refused(put(client, context, saying(by="Ana Ruiz")), 403, "only_your_own_role")
    assert message.endswith("Nothing was changed.")
    assert what_changed(context.root, before) == []
    lines = desk_log(context.root)
    assert [(line["actor"], line["kind"], line["blocked"]) for line in lines] == [("Ana Ruiz", "blocked", True)]
    assert f"cannot save a role for {TRADER}" in lines[0]["text"]


@pytest.mark.parametrize("role", ["wizard", "", None, 7, "AOMC_ANALYST", ["engineer"], {"a": 1}])
def test_a_role_that_is_not_one_of_the_desks_is_refused(client: TestClient, context: DeskContext, role: object) -> None:
    before = files_of(context.root)
    assert "aomc_analyst" in refused(put(client, context, saying(role=role)), 400, "bad_desk")
    assert what_changed(context.root, before) == []


def test_codes_that_is_not_true_or_false_is_refused(client: TestClient, context: DeskContext) -> None:
    before = files_of(context.root)
    refused(put(client, context, saying(role="engineer", codes="yes")), 400, "bad_desk")
    assert what_changed(context.root, before) == []


@pytest.mark.parametrize("by", [None, "", "   ", "NAME", "Your name", 7])
def test_a_name_is_needed(client: TestClient, context: DeskContext, by: object) -> None:
    body = saying()
    if by is None:
        del body["by"]
    else:
        body["by"] = by
    before = files_of(context.root)
    refused(put(client, context, body), 400, "name_needed")
    assert what_changed(context.root, before) == []


def test_a_name_too_long_to_be_one_is_refused(client: TestClient, context: DeskContext) -> None:
    before = files_of(context.root)
    refused(put(client, context, saying(by="x" * 81)), 400, "bad_name_text")
    assert what_changed(context.root, before) == []


def test_a_body_that_is_not_an_object_is_refused(client: TestClient, context: DeskContext) -> None:
    before = files_of(context.root)
    refused(put(client, context, [1]), 400, "bad_body")
    assert what_changed(context.root, before) == []


def test_a_desk_file_that_cannot_be_read_saves_nobody(client: TestClient, context: DeskContext) -> None:
    (context.root / "config" / "desk.json").write_text("not json", encoding="utf-8")
    before = files_of(context.root)
    assert refused(put(client, context, saying(role="engineer")), 400, "bad_desk").endswith("Nothing was changed.")
    assert what_changed(context.root, before) == []


def test_at_its_size_limit_the_desk_log_saves_nobody(settings: Settings) -> None:
    full = open_context(settings, Options(log_limit=10))
    try:
        (full.root / "runs").mkdir(exist_ok=True)
        (full.root / "runs" / "desk.log.jsonl").write_text("x" * 20, encoding="utf-8")
        before = files_of(full.root)
        with client_of(create_app(settings, full)) as asking:
            assert "is full" in refused(put(asking, full, saying()), 409, "log_full")
        assert changed_between(before, files_of(full.root)) == []
    finally:
        full.stop()


def test_in_real_mode_it_writes_the_repos_own_people_file(real_settings: Settings) -> None:
    real = open_context(real_settings)
    try:
        before = files_of(real_settings.root)
        with client_of(create_app(real_settings, real)) as asking:
            assert put(asking, real, saying(codes=False)).status_code == 200
        assert changed_between(before, files_of(real_settings.root)) == [PEOPLE, "runs/desk.log.jsonl"]
    finally:
        real.stop()


# ---- one rule for a person's name, at every door -------------------------------------------------------------------------------------
UNSEEN = ("Ana\N{ZERO WIDTH SPACE}Ruiz", "Ana\N{RIGHT-TO-LEFT OVERRIDE}Ruiz", "\N{ZERO WIDTH NO-BREAK SPACE}Ana Ruiz",
          "Ana\N{SOFT HYPHEN}Ruiz", "Ana\N{WORD JOINER}Ruiz", "Ana\x07Ruiz", "Ana\N{ZERO WIDTH JOINER}Ruiz",
          "Ana\N{LEFT-TO-RIGHT MARK}Ruiz", "Ana\N{ARABIC LETTER MARK}Ruiz")      # a letter nobody can see: zero width, direction, control
HIDDEN = [char for twin in UNSEEN for char in twin if char not in "Ana Ruiz"]       # the letter each of them hides
VISIBLE = ("Ana Silva (AOMC)", "Nina_New", "Ruiz, Ana", "ana@desk.example", "Ana/Ruiz", "O'Neil-Ruiz Jr.", "Ana: late shift", "Ana <b>",
           "李安娜")
BLANK = ("", "   ", None, 7)
PLACEHOLDERS = ("name", "NAME", " Your  Name ", "your_name", "<name>")
BORROW = "borrow.min_approval_ratio"
Door = Callable[[object], httpx.Response]


def note_by(by: object, text: str = "Seen.") -> dict[str, Any]:
    return {"day": PRACTICE, "about": {"kind": "market", "id": "XLON"}, "text": text, "by": by}


@pytest.fixture
def doors(client: TestClient, context: DeskContext) -> dict[str, Door]:
    """The doors that take a name in `by`, each with a request that is right in every way but the name: on a morning to decide on, with
    the desk's people saved."""
    save_the_desk(context.root)
    morning_to_decide(context)
    draft = client.get(f"/api/morning?day={PRACTICE}").json()["decide"]["drafts"][0]
    market = next(market for market in client.get(f"/api/board?day={PRACTICE}").json()["markets"] if market["decidable"])
    return {
        "a draft": lambda by: change(client, context, "POST", "/api/drafts/decision", {
            "day": PRACTICE, "draft": draft["name"], "decision": "rejected", "by": by, "sha256": draft["sha256"]}),
        "hold or trade": lambda by: change(client, context, "POST", "/api/board/decision", {
            "day": PRACTICE, "market": market["mic"], "decision": "hold", "by": by, "digest": market["digest"]}),
        "a note": lambda by: change(client, context, "POST", "/api/notes", note_by(by)),
        "a limit": lambda by: change(client, context, "PUT", "/api/settings", {"key": BORROW, "value": 0.85, "by": by}),
        "a person": lambda by: put(client, context, saying(TRADER, "execution_trader", by)),
        "a reset": lambda by: change(client, context, "POST", "/api/sandbox/reset", {"by": by}),
    }


def test_a_name_with_a_letter_nobody_can_see_is_refused_at_every_door_and_the_refusal_says_why(context: DeskContext,
                                                                                               doors: dict[str, Door]) -> None:
    before = files_of(context.root)
    for door, ask in doors.items():
        for by in UNSEEN:
            assert "cannot be seen" in refused(ask(by), 400, "bad_name_text"), (door, by)
    assert what_changed(context.root, before) == []


def test_a_blank_name_is_name_needed_and_so_is_a_placeholder_however_it_is_spaced_or_cased(context: DeskContext,
                                                                                           doors: dict[str, Door]) -> None:
    before = files_of(context.root)
    for ask in doors.values():
        for by in BLANK + PLACEHOLDERS:
            refused(ask(by), 400, "name_needed")
    assert what_changed(context.root, before) == []


@pytest.mark.usefixtures("doors")
def test_every_name_a_person_can_see_is_a_name_at_every_door(client: TestClient, context: DeskContext) -> None:
    for by in VISIBLE:
        for method, path, body in (("PUT", DESK, saying(by, "aomc_analyst", by)), ("POST", "/api/notes", note_by(by)),
                                   ("PUT", "/api/settings", {"key": BORROW, "value": 0.85, "by": by})):
            assert change(client, context, method, path, body).status_code == 200, (path, by)
    saved = [person["name"] for person in client.get(DESK).json()["people"]]
    assert [by for by in VISIBLE if " ".join(by.split()) not in saved] == []


def test_a_name_longer_than_the_limit_is_refused_with_its_own_sentence(doors: dict[str, Door]) -> None:
    assert "too long" in refused(doors["a note"]("A" * 81), 400, "bad_name_text")


def test_a_refusal_is_a_line_under_someone_when_the_name_is_not_one_and_under_the_name_when_it_is(client: TestClient,
                                                                                                  context: DeskContext,
                                                                                                  doors: dict[str, Door]) -> None:
    for by in UNSEEN + BLANK + PLACEHOLDERS:
        doors["a note"](by)
    change(client, context, "PUT", "/api/settings", {"key": BORROW, "value": 5, "by": "  Ana    Ruiz "})
    assert {line["actor"] for line in desk_log(context.root) if line["blocked"]} == {"someone", ANALYST}


def history_rows(root: Path) -> list[str]:
    """The body of every row of the history of a data folder, oldest first."""
    with history.open_store(history_folder(root), create=False, read_only=True) as store:
        return [row.body for row in store.rows()]


def test_no_line_of_the_log_and_no_record_holds_a_name_nobody_can_read(context: DeskContext, doors: dict[str, Door]) -> None:
    """Each door refuses the name, the desk log takes one line for it under `someone`, and nothing else is written: no record, and no row
    of the history. A line is read as JSON too: a file may write a letter as its escape, and the raw text would not show it."""
    history.sync(context.root)
    lines, before, rows = len(desk_log(context.root)), files_of(context.root), history_rows(context.root)
    for ask in doors.values():
        for by in UNSEEN:
            refused(ask(by), 400, "bad_name_text")
    added = desk_log(context.root)[lines:]
    assert [(line["actor"], line["blocked"]) for line in added] == [("someone", True)] * (len(doors) * len(UNSEEN))
    said = [text for line in desk_log(context.root) for text in strings_in(line)]
    assert [repr(char) for char in HIDDEN if any(char in text for text in said)] == []
    assert what_changed(context.root, before) == []
    assert history_rows(context.root) == rows
    for path in context.root.rglob("*"):
        if path.is_file() and path.suffix in (".json", ".jsonl"):
            text = path.read_text(encoding="utf-8", errors="replace")
            assert [repr(char) for char in HIDDEN if char in text] == [], path.name


@pytest.mark.usefixtures("doors")
def test_a_twin_with_a_letter_nobody_can_see_is_not_a_second_person_and_spacing_and_capitals_are_one_person(
        client: TestClient, context: DeskContext) -> None:
    count = len(client.get(DESK).json()["people"])
    for twin in UNSEEN:
        assert put(client, context, saying(twin, "engineer", twin)).status_code == 400, twin
    assert len(client.get(DESK).json()["people"]) == count
    assert put(client, context, saying("ola   TRADER", "execution_trader", "ola   TRADER")).status_code == 200
    assert len(client.get(DESK).json()["people"]) == count


@pytest.mark.usefixtures("doors")
def test_a_name_saved_before_the_rule_that_the_rule_refuses_is_said_on_meta_and_on_the_desk(client: TestClient,
                                                                                            context: DeskContext) -> None:
    path = context.root / "config" / "people.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    hidden = {"name": "Zoe\N{ZERO WIDTH SPACE}Analyst", "role": "aomc_analyst", "codes": True, "set_at": "2026-11-04T07:45:00Z"}
    document["people"].append(hidden)
    path.write_text(json.dumps(document), encoding="utf-8")
    for where in ("/api/meta", DESK):
        found = {problem["part"]: problem["sentence"] for problem in client.get(where).json()["problems"]}
        assert "cannot be seen" in found["people"], where


# ---- a note or a reason: the text a person writes beside a decision ------------------------------------------------------------------
NOTE_TEXTS = ("pasted\N{SOFT HYPHEN}text", "family \N{MAN}\N{ZERO WIDTH JOINER}\N{WOMAN}\N{ZERO WIDTH JOINER}\N{GIRL}",
              "zwnj \N{ZERO WIDTH NON-JOINER} here", "tab\tand\nline")
NOT_IN_A_NOTE = ("a\N{RIGHT-TO-LEFT OVERRIDE}b", "a\N{LEFT-TO-RIGHT ISOLATE}b", "a\N{LEFT-TO-RIGHT MARK}b", "a\N{ARABIC LETTER MARK}b",
                 "a\N{LINE SEPARATOR}b", "a\N{PARAGRAPH SEPARATOR}b", "a\x07b", "a\x00b")


def a_note(client: TestClient, context: DeskContext, text: str) -> httpx.Response:
    return change(client, context, "POST", "/api/notes", note_by(ANALYST, text))


def test_joiners_and_soft_hyphens_and_emoji_are_let_through(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    assert [a_note(client, context, text).status_code for text in NOTE_TEXTS] == [200] * len(NOTE_TEXTS)


def test_a_direction_control_a_line_separator_or_a_control_character_is_refused_with_the_sentence_for_the_character(
        client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    for text in NOT_IN_A_NOTE:
        message = refused(a_note(client, context, text), 400, "bad_note")
        assert "character" in message, repr(text)
        assert "500" not in message, repr(text)


def test_a_note_that_is_too_long_has_its_own_sentence(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    assert "500" in refused(a_note(client, context, "x" * 501), 400, "bad_note")


def test_a_reason_for_a_limit_is_held_to_the_same_rule(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    body = {"key": BORROW, "value": 0.85, "by": ANALYST, "why": "the room\N{SOFT HYPHEN}s number \N{MAN}\N{ZERO WIDTH JOINER}\N{WOMAN}"}
    assert change(client, context, "PUT", "/api/settings", body).status_code == 200
    answer = change(client, context, "PUT", "/api/settings", dict(body, why="a\N{RIGHT-TO-LEFT OVERRIDE}b"))
    assert answer.status_code == 400
    assert "character" in answer.json()["error"]["message"]
