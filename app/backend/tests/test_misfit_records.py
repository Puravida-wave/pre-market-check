"""A record file that does not fit its model is a record file that cannot be read (docs/dashboard/contract.md): what people decided
(approvals, confirmations, the holds and trades, the notes), the memory of a day and the record of the run (run.json) are each held where
they are read (desk/sources/decided.py, memory.py, run.py). A file of the right shape whose values are of the wrong kind says what the
same file cut in the middle says: the part of the answer that rests on it is null with its sentence, or the answer is the refusal that
a file it rests on whole is, 409 `unreadable`. It is never a 500, never a list that looks like "nothing was decided", never a guess at
what a value meant.

The files are the ones the App's own changes and the engine's own code write, so a test that spoils one proves the same file fitted a
moment before. Every file a test spoils is in the context's copy."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from deciding_support import ANALYST, change
from desk_support import PRACTICE
from fastapi.testclient import TestClient
from misfit_support import DAY, Mutate, a_morning_decided, at_top, file_of, first_row, screens, sentences_of

from desk.core.context import DeskContext

SCREENS = {
    "approvals.json": ("/api/feedback", "/api/morning", "/api/overview"),
    "confirmations.json": ("/api/feedback", "/api/morning", "/api/overview"),
    "board_decisions.json": ("/api/feedback", "/api/overview", "/api/board"),
    f"notes/{PRACTICE}.json": ("/api/feedback",),
    f"memory/{PRACTICE}.json": ("/api/feedback",),
    "run.json": ("/api/morning", "/api/pipeline", "/api/overview", "/api/evals", "/api/logs"),
}


def first_issue(key: str, value: object) -> Mutate:
    """A spoil: the first open issue of the memory holds `value` under `key`."""
    def spoil(document: Any) -> None:  # noqa: ANN401 - a JSON document
        document["open_issues"][0][key] = value
    return spoil


NOTES, MEMORY = f"notes/{PRACTICE}.json", f"memory/{PRACTICE}.json"
SPOILED: dict[str, dict[str, Mutate]] = {
    "approvals.json": {"by a number": first_row("by", 5), "a word nobody uses": first_row("decision", "maybe"),
                       "a time that is a number": first_row("at", 7), "a note that is a number": first_row("note", 3),
                       "a draft that is a list": first_row("draft", ["x"]), "out of date that is text": first_row("out_of_date", "x")},
    "confirmations.json": {"by a number": first_row("by", 5), "a word nobody uses": first_row("decision", "perhaps"),
                           "an item that is a number": first_row("item_id", 3), "an item that is a list": first_row("item_id", ["x"])},
    "board_decisions.json": {"by a number": first_row("by", 5), "a word nobody uses": first_row("decision", "maybe"),
                             "a market that is a number": first_row("market", 4)},
    NOTES: {"a text that is a number": first_row("text", 5), "an about that is text": first_row("about", "x"),
            "an id that is text": first_row("id", "x")},
    MEMORY: {"item ids that are text": first_issue("item_ids", "x"), "a text that is a number": first_issue("text", 5),
             "a source that is text": first_issue("source", "x"), "an approver that is a number": first_issue("approved_by", 5)},
    "run.json": {"a phase that is a number": at_top("phase", 5), "a step that is a list": at_top("until", [1]),
                 "a start that is a number": at_top("started_at", 5), "an id that is a number": at_top("run_id", 7),
                 "a clock that is a number": at_top("clock_utc", 3), "an input whose file is a number": at_top("inputs", [{"file": 3}]),
                 "inputs that are text": at_top("inputs", "x")},
}
CASES = [(name, how, spoil) for name, spoils in SPOILED.items() for how, spoil in spoils.items()]


@pytest.fixture
def decided(client: TestClient, context: DeskContext) -> Path:
    """The morning of `a_morning_decided`: every record file as its writer writes it."""
    return a_morning_decided(client, context)


@pytest.mark.parametrize(("name", "spoil"), [(name, spoil) for name, _, spoil in CASES],
                         ids=[f"{name}|{how}" for name, how, _ in CASES])
def test_a_record_file_with_a_value_of_the_wrong_kind_is_said_as_a_file_cut_in_the_middle_is_and_never_a_500(
        client: TestClient, decided: Path, name: str, spoil: Mutate) -> None:
    path, urls = file_of(decided, name), SCREENS[name]
    assert sentences_of(client, urls) == []
    original = path.read_text(encoding="utf-8")
    document = json.loads(original)
    spoil(document)
    path.write_text(json.dumps(document), encoding="utf-8")
    spoiled, said = screens(client, urls), sentences_of(client, urls)
    path.write_text(original[:20], encoding="utf-8")
    cut = screens(client, urls)
    assert all(code != 500 for code, *_ in spoiled.values()), spoiled
    assert spoiled == cut
    assert said, "the screens say nothing of a file they cannot read"
    assert all(path.name in sentence and "cannot be read" in sentence for sentence in said), said


SAYS = {
    "approvals.json": ("/api/feedback", "drafts", "approvals.json cannot be read as the decisions on drafts, so it is not shown."),
    "confirmations.json": ("/api/feedback", "explanations", "confirmations.json cannot be read as the confirmations, so it is not shown."),
    "board_decisions.json": ("/api/board", "decisions",
                             "board_decisions.json cannot be read as the hold or trade decisions, so it is not shown."),
    NOTES: ("/api/feedback", "notes", f"{PRACTICE}.json cannot be read as the notes, so it is not shown."),
    MEMORY: ("/api/feedback", "memory", f"{PRACTICE}.json cannot be read as the memory of the day, so it is not shown."),
    "run.json": ("/api/morning", "run", "run.json cannot be read as the record of the run, so it is not shown."),
}


@pytest.mark.parametrize("name", list(SAYS))
def test_the_sentence_of_a_record_file_that_does_not_fit_names_the_file_and_what_it_was_read_as(
        client: TestClient, decided: Path, name: str) -> None:
    url, part, sentence = SAYS[name]
    spoil = next(iter(SPOILED[name].values()))
    path = file_of(decided, name)
    document = json.loads(path.read_text(encoding="utf-8"))
    spoil(document)
    path.write_text(json.dumps(document), encoding="utf-8")
    answer = client.get(url, params=DAY).json()
    assert answer[part] is None
    assert [problem["sentence"] for problem in answer["problems"] if problem["part"] == part] == [sentence]


def test_a_note_is_never_added_to_a_notes_file_that_does_not_fit_and_the_file_is_left_as_it_is(
        client: TestClient, context: DeskContext, decided: Path) -> None:
    path = file_of(decided, NOTES)
    document = json.loads(path.read_text(encoding="utf-8"))
    first_row("text", 5)(document)
    path.write_text(json.dumps(document), encoding="utf-8")
    before = path.read_bytes()
    body = {"day": PRACTICE, "about": {"kind": "market", "id": "XLON"}, "text": "Another.", "by": ANALYST}
    answer = change(client, context, "POST", "/api/notes", body)
    assert (answer.status_code, answer.json()["error"]["code"]) == (409, "notes_unreadable"), answer.text[:300]
    assert answer.json()["error"]["message"].startswith(f"{PRACTICE}.json cannot be read as the notes, so it is not shown.")
    assert path.read_bytes() == before
