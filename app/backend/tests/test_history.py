"""The area `history` (desk/api/history.py): GET /history, the record kept for good, read only. The join (tests/join/) holds what the
capture records of it; a history that is not there yet, or whose settings cannot be used, is 200 with each part null and its reason in
`problems`, and is never made by asking; a page that is not one is 400 `bad_page`. Each test works on the context's copy, whose own
history it removes first: the copy of the repo brings one along."""
from __future__ import annotations

import json
import shutil
from typing import Any

import pytest
from deciding_support import run_checks
from desk_support import changed_between, done, files_of, not_a_day, refused
from fastapi.testclient import TestClient
from premarket.ledger import history

from desk.core.context import DeskContext
from desk.core.refusals import NOT_A_PAGE, ONLY_ONE, PAST_THE_LAST
from desk.sources.history import NONE_IN_THE_COPY

KEYS = ["intact", "latest", "page", "pages", "problems", "rows", "sealed", "sentence", "tables", "where"]
PAGE = 25


@pytest.fixture(autouse=True)
def no_history_yet(context: DeskContext) -> None:
    shutil.rmtree(history.history_folder(context.root), ignore_errors=True)


def read(client: TestClient, query: str = "") -> dict[str, Any]:
    found: dict[str, Any] = done(client.get(f"/api/history{query}"))
    return found


def test_a_history_that_is_not_there_yet_is_null_with_the_reason_and_asking_does_not_make_it(client: TestClient,
                                                                                             context: DeskContext) -> None:
    before = files_of(context.root)
    found = read(client)
    assert sorted(found) == KEYS
    assert {key: found[key] for key in KEYS if key != "problems"} == {
        "where": "history", "intact": None, "sentence": None, "rows": None, "tables": None, "latest": None, "page": 1, "pages": 1,
        "sealed": None}
    assert sorted(found["problems"], key=lambda problem: problem["part"]) == [
        {"part": part, "sentence": NONE_IN_THE_COPY} for part in ("intact", "latest", "rows", "tables")]
    assert refused(client.get("/api/history?page=2"), 400, "bad_page") == ONLY_ONE % 2
    assert changed_between(before, files_of(context.root)) == []
    assert not history.history_folder(context.root).exists()


def test_a_history_brought_up_to_date_is_intact_and_holds_its_tables_and_newest_rows(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    history.sync(context.root)
    found = read(client)
    assert sorted(found) == KEYS
    assert (found["where"], found["intact"], found["page"], found["sealed"], found["problems"]) == ("history", True, 1, None, [])
    assert len(found["tables"]) == 12
    assert found["rows"] == sum(table["rows"] for table in found["tables"])
    assert found["sentence"].startswith(f"History intact: {found['rows']} row")
    assert found["pages"] == -(-found["rows"] // PAGE) > 1
    assert len(found["latest"]) == PAGE
    last = read(client, f"?page={found['pages']}")
    assert len(last["latest"]) == found["rows"] - PAGE * (found["pages"] - 1)
    assert read(client, "?day=practice&page=1") == found


@pytest.mark.parametrize("page", ["0", "-1", "x", "", "1.5", "%2B1", "1e2", "%D9%A3", "99999999999999999999"])
def test_a_page_that_is_not_a_whole_number_from_one_is_refused(client: TestClient, page: str) -> None:
    assert refused(client.get(f"/api/history?page={page}"), 400, "bad_page") == NOT_A_PAGE


def test_a_page_past_the_last_is_refused_and_says_where_the_pages_run(client: TestClient, context: DeskContext) -> None:
    history.sync(context.root)
    pages = read(client)["pages"]
    message = refused(client.get(f"/api/history?page={pages + 1}"), 400, "bad_page")
    assert message == (ONLY_ONE % (pages + 1) if pages == 1 else PAST_THE_LAST % (pages + 1, pages))


def test_a_settings_file_that_cannot_be_used_is_said_and_the_page_still_answers(client: TestClient, context: DeskContext) -> None:
    (context.root / "config" / "history.json").write_text("{not json", encoding="utf-8")
    found = read(client)
    assert [found[key] for key in ("where", "intact", "rows", "tables", "latest")] == [None] * 5
    assert {problem["part"] for problem in found["problems"]} == {"where", "intact", "rows", "tables", "latest", "sealed"}
    assert {problem["sentence"].startswith("config/history.json cannot be read") for problem in found["problems"]} == {True}
    assert not (context.root / "history").exists()


def test_the_folder_is_the_one_the_settings_name(client: TestClient, context: DeskContext) -> None:
    (context.root / "config" / "history.json").write_text(json.dumps({"folder": "kept/history"}), encoding="utf-8")
    history.sync(context.root)
    assert (read(client)["where"], read(client)["intact"]) == ("kept/history", True)


@pytest.mark.parametrize(("day", "status", "code"), not_a_day("..%2Fetc"))
def test_a_day_that_is_not_one_is_refused_as_every_endpoint_of_a_day_refuses_it(client: TestClient, day: str, status: int,
                                                                                code: str) -> None:
    refused(client.get(f"/api/history?day={day}"), status, code)


def test_asking_any_page_of_a_history_writes_nothing(client: TestClient, context: DeskContext) -> None:
    history.sync(context.root)
    history.seal(context.root)
    before = files_of(context.root)
    statuses = [client.get(f"/api/history{query}").status_code for query in ("", "?page=999999", "?page=x")]
    assert statuses == [200, 400, 400]
    assert changed_between(before, files_of(context.root)) == []
