"""A file the engine writes and the App reads in part is held, where it is read, against what the App takes of it.

The files are the evidence sheet of the run (evidence.json), the workflow of the data (workflow.json) and the number check's result
(citation_check.json); the models are in desk/schemas/engine_files.py and the holds in desk/sources/run.py.

A file of the right shape whose values are of the wrong kind says what the same file cut in the middle says: the part that rests on it
is null with its sentence, or the answer is the refusal a file it rests on whole is, 409 `unreadable`. It is never a 500, and never
"the checks have not run" or "the number check has not run" for a file that is there.

The files are the ones the engine's own code writes, so a test that spoils one proves the same file fitted a moment before."""
from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from deciding_support import change
from desk_support import PRACTICE
from fastapi.testclient import TestClient
from misfit_support import DAY, Mutate, a_morning_decided, at_top, file_of, screens, sentences_of

from desk.core.context import DeskContext

EVIDENCE, WORKFLOW, CITATION = "evidence.json", "workflow.json", "citation_check.json"
SCREENS = {
    EVIDENCE: ("/api/morning", "/api/overview", "/api/pipeline", "/api/board", "/api/evals", "/api/logs"),
    WORKFLOW: ("/api/pipeline", "/api/overview", "/api/logs"),
    CITATION: ("/api/morning", "/api/evals", "/api/overview", "/api/pipeline", "/api/board"),
}


def inside(path: tuple[str | int, ...], key: str, value: object) -> Mutate:
    """A change to a document: the object at the end of `path` (keys and positions) holds `value` under `key`."""
    def mutate(document: Any) -> None:  # noqa: ANN401 - a JSON document
        for step in path:
            document = document[step]
        document[key] = value
    return mutate


def an_item(key: str, value: object) -> Mutate:
    """The first item of the first check holds `value` under `key`."""
    return inside(("checks", 0, "items", 0), key, value)


def a_check(key: str, value: object) -> Mutate:
    """The first check holds `value` under `key`."""
    return inside(("checks", 0), key, value)


def a_market(key: str, value: object) -> Mutate:
    """The first market holds `value` under `key`."""
    return inside(("markets", 0), key, value)


def a_thread(key: str, value: object) -> Mutate:
    """The first thread holds `value` under `key`."""
    return inside(("threads", 0), key, value)


def a_step(key: str, value: object) -> Mutate:
    """The first step of the workflow holds `value` under `key`."""
    return inside(("steps", 0), key, value)


def a_block(key: str, value: object) -> Mutate:
    """The first block of the workflow holds `value` under `key`."""
    return inside(("blocks", 0), key, value)


SPOILED: dict[str, dict[str, Mutate]] = {
    EVIDENCE: {
        "an item whose id is a number": an_item("item_id", 5),
        "an item whose state is a list": an_item("state", ["x"]),
        "an item whose route is a number": an_item("route_hint", 5),
        "an item that blocks as a word": an_item("blocking", "yes"),
        "a check whose name is a number": a_check("name", 5), "a check whose items are text": a_check("items", "x"),
        "a market whose mic is a number": a_market("mic", 4), "a market whose phase is a number": a_market("phase", 5),
        "a market whose minutes are text": a_market("minutes_to_open", "x"),
        "a market whose valid day is a word": a_market("is_valid_day", "yes"),
        "a thread whose items are text": a_thread("item_ids", "x"), "a thread whose key is a number": a_thread("key", 7),
        "checks that are text": at_top("checks", "x"), "markets that are text": at_top("markets", "x"),
    },
    WORKFLOW: {
        "a line that is a number": at_top("one_line", 5), "a block whose id is a list": a_block("id", ["x"]),
        "a block whose steps are text": a_block("steps", "x"), "a step whose who nobody is": a_step("who", "robot"),
        "a step whose number is text": a_step("n", "1"), "a step whose production is a number": a_step("production", 5),
        "a step whose key is a number": a_step("key", 5), "steps that are text": at_top("steps", "x"),
    },
    CITATION: {
        "an ok that is a word": at_top("ok", "yes"), "failures that are a number": at_top("failures", 5),
        "a failure that is text": at_top("failures", ["x"]),
        "a failure whose rule is a list": at_top("failures", [{"rule": [], "where": "a", "message": "b"}]),
        "counts that are text": at_top("counts", "x"), "a status that is a number": at_top("status", 5),
        "an out of date that is text": at_top("out_of_date", "x"), "explained that is text": at_top("explained_by_agent", "x"),
    },
}
CASES = [(name, how, spoil) for name, spoils in SPOILED.items() for how, spoil in spoils.items()]
SAYS = {
    EVIDENCE: ("/api/morning", "evidence.json cannot be read as the evidence sheet of the run, so it is not shown."),
    WORKFLOW: ("/api/pipeline", "workflow.json cannot be read as the workflow of the data, so it is not shown."),
    CITATION: ("/api/morning", "citation_check.json cannot be read as the number check's result, so it is not shown."),
}


@pytest.fixture
def decided(client: TestClient, context: DeskContext) -> Path:
    """The morning of `a_morning_decided`: the checks ran, the agents explained an item, a person decided."""
    return a_morning_decided(client, context)


def spoiled(path: Path, mutate: Mutate) -> None:
    """The JSON file at `path` written again with `mutate` made to it."""
    document = json.loads(path.read_text(encoding="utf-8"))
    mutate(document)
    path.write_text(json.dumps(document), encoding="utf-8")


@pytest.mark.parametrize(("name", "mutate"), [(name, mutate) for name, _, mutate in CASES],
                         ids=[f"{name}|{how}" for name, how, _ in CASES])
def test_an_engine_file_with_a_value_of_the_wrong_kind_is_said_as_a_file_cut_in_the_middle_is_and_never_a_500(
        client: TestClient, decided: Path, name: str, mutate: Mutate) -> None:
    path, urls = file_of(decided, name), SCREENS[name]
    assert sentences_of(client, urls) == []
    original = path.read_text(encoding="utf-8")
    spoiled(path, mutate)
    held, said = screens(client, urls), sentences_of(client, urls)
    path.write_text(original[:20], encoding="utf-8")
    cut = screens(client, urls)
    assert all(code != 500 for code, *_ in held.values()), held
    assert held == cut
    assert said, "the screens say nothing of a file they cannot read"
    assert all(path.name in sentence and "cannot be read" in sentence for sentence in said), said


@pytest.mark.parametrize("name", list(SAYS))
def test_the_sentence_of_an_engine_file_that_does_not_fit_names_the_file_and_what_it_was_read_as(
        client: TestClient, decided: Path, name: str) -> None:
    url, sentence = SAYS[name]
    spoiled(file_of(decided, name), next(iter(SPOILED[name].values())))
    answer = client.get(url, params=DAY).json()
    said = [problem["sentence"] for problem in answer.get("problems", [])] + [answer.get("error", {}).get("message")]
    assert sentence in said, said


def test_a_number_check_that_does_not_fit_is_not_a_number_check_that_has_not_run_in_the_evals_either(
        client: TestClient, decided: Path) -> None:
    spoiled(file_of(decided, CITATION), at_top("failures", 5))
    answer = client.get("/api/evals", params=DAY).json()
    assert answer["number_check"]["status"] == "none"
    assert answer["number_check"]["sentence"] == SAYS[CITATION][1]
    assert [problem["part"] for problem in answer["problems"]] == ["number_check"]


@pytest.mark.usefixtures("decided")
def test_a_note_can_still_be_left_when_the_engines_files_fit(client: TestClient, context: DeskContext) -> None:
    body = {"day": PRACTICE, "about": {"kind": "market", "id": "XLON"}, "text": "Again.", "by": "Ana Ruiz"}
    assert change(client, context, "POST", "/api/notes", body).status_code == 200


def cut(path: Path) -> None:
    """The file at `path` cut in the middle: its first 20 characters."""
    path.write_text(path.read_text(encoding="utf-8")[:20], encoding="utf-8")


@pytest.mark.parametrize("damage", [cut, lambda path: spoiled(path, at_top("failures", 5))], ids=["cut", "does not fit"])
def test_a_board_made_while_the_number_check_cannot_be_read_says_why_the_agents_notes_are_held_back(
        client: TestClient, decided: Path, damage: Callable[[Path], None]) -> None:
    before = client.get("/api/board", params=DAY).json()
    assert before["problems"] == []
    damage(file_of(decided, CITATION))
    answer = client.get("/api/board", params=DAY)
    board = answer.json()
    assert answer.status_code == 200
    assert [problem["part"] for problem in board["problems"]] == ["number_check"]
    assert CITATION in board["problems"][0]["sentence"]
    assert "cannot be read" in board["problems"][0]["sentence"]
    assert board["decisions"] == before["decisions"]


def test_a_board_made_before_the_agents_ran_says_nothing_of_a_number_check_that_is_not_there(client: TestClient, decided: Path) -> None:
    file_of(decided, CITATION).unlink()
    assert client.get("/api/board", params=DAY).json()["problems"] == []


def test_a_day_whose_holds_and_number_check_cannot_be_read_says_of_what_waits_only_what_hides_it(client: TestClient, decided: Path) -> None:
    cut(file_of(decided, "board_decisions.json"))
    cut(file_of(decided, CITATION))
    problems = client.get("/api/overview", params=DAY).json()["problems"]
    waiting = [problem["sentence"] for problem in problems if problem["part"] == "waiting"]
    assert waiting
    assert all("board_decisions.json" in sentence and CITATION not in sentence for sentence in waiting), waiting
