"""GET /api/start on the App (desk/api/session.py `get_start`): the places that run, answered by the code both servers share
(premarket/practice/places.py). Alone, the App lists itself with the address it is bound to and its mode, and nothing is left to choose.
Beside Practice, as `python3 -m desk --with-practice` puts them once both are bound, both list Practice and then the App. The answer
needs no token, holds no token of either app, and changes nothing. Practice's side is held by tests/unit/practice/test_server_places.py, and
the command
that starts both by tests/test_launch_practice.py."""
from __future__ import annotations

import json
import re
import urllib.request
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from desk_support import PORT, client_of, snapshot
from fastapi.testclient import TestClient
from premarket.practice import create_server
from premarket.practice.places import APP, PRACTICE, Places

from desk.core.context import DeskContext, open_context
from desk.main import create_app
from desk.settings import REAL, SANDBOX, Settings

KEYS = ["id", "sentence", "title", "url"]
ADDRESS = f"http://127.0.0.1:{PORT}"


def places_of(client: TestClient) -> list[dict[str, Any]]:
    answer = client.get("/api/start")
    assert answer.status_code == 200, answer.text[:300]
    assert list(answer.json()) == ["places"]
    places: list[dict[str, Any]] = answer.json()["places"]
    return places


# ---- the App alone -----------------------------------------------------------------------------------------------------------------
def test_it_lists_itself_with_the_address_it_is_bound_to_and_its_mode(client: TestClient, context: DeskContext) -> None:
    found = places_of(client)
    assert len(found) == 1
    assert sorted(found[0]) == sorted([*KEYS, "mode"])
    assert (found[0]["id"], found[0]["title"], found[0]["url"], found[0]["mode"]) == (APP, "App", ADDRESS, context.mode)


def test_its_sentence_is_one_sentence_in_plain_words(client: TestClient) -> None:
    assert re.match(r"^[A-Z][^.\n]+\.$", places_of(client)[0]["sentence"])


def test_on_the_record_it_says_that_the_record_is_the_desks(real_client: TestClient) -> None:
    assert places_of(real_client)[0]["mode"] == REAL


# ---- the App beside Practice -------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Beside:
    """The App, in a mode, and Practice started on a repo of the test's own: both bound, neither told about the other yet."""

    client: TestClient
    context: DeskContext
    practice: Any         # Practice's running server (premarket/practice: `.app`, `.url`)
    repo: Path

    def together(self) -> None:
        """Tell both servers about each other, as the command does once both are bound."""
        Places({PRACTICE: self.practice.app, APP: self.context}).share()

    def practice_text(self) -> str:
        """The body of Practice's answer to GET /api/start."""
        with urllib.request.urlopen(self.practice.url + "/api/start", timeout=30) as reply:
            text: str = reply.read().decode("utf-8")
            return text

    def asked(self) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """What each server answers to GET /api/start: (the App's, Practice's)."""
        return places_of(self.client), json.loads(self.practice_text())["places"]


@pytest.fixture(params=[SANDBOX, REAL])
def beside(request: pytest.FixtureRequest, repo: Path, own_repo: Path, tmp_path: Path) -> Iterator[Beside]:
    mode = request.param
    settings = Settings(root=repo if mode == SANDBOX else own_repo, mode=mode, port=PORT)
    context = open_context(settings)
    practice = create_server(own_repo, 0, claude=str(tmp_path / "no-such-claude"), interval=0.1)
    try:
        practice.start()
        with client_of(create_app(settings, context)) as client:
            yield Beside(client, context, practice, own_repo)
    finally:
        practice.stop()
        context.stop()


def test_before_they_are_told_each_lists_itself_alone(beside: Beside) -> None:
    mine, theirs = beside.asked()
    assert [place["id"] for place in mine] == [APP]
    assert [place["id"] for place in theirs] == [PRACTICE]


def test_once_told_both_give_the_same_places_practice_first(beside: Beside) -> None:
    beside.together()
    mine, theirs = beside.asked()
    assert mine == theirs
    assert [place["id"] for place in mine] == [PRACTICE, APP]
    assert [place["url"] for place in mine] == [beside.practice.url, ADDRESS]


def test_each_address_is_the_one_its_server_is_bound_to_and_has_nothing_in_it_but_the_port(beside: Beside) -> None:
    beside.together()
    urls = [place["url"] for place in beside.asked()[0]]
    assert [url for url in urls if not re.fullmatch(r"http://127\.0\.0\.1:\d+", url)] == []
    assert {int(url.rsplit(":", 1)[1]) for url in urls} == {PORT, beside.practice.app.port}


def test_only_the_app_says_a_mode(beside: Beside) -> None:
    beside.together()
    practice, app = beside.asked()[0]
    assert "mode" not in practice
    assert app["mode"] == beside.context.mode


def test_the_answer_holds_no_token_of_either_app(beside: Beside) -> None:
    beside.together()
    for text in (beside.client.get("/api/start").text, beside.practice_text()):
        assert beside.context.token not in text
        assert beside.practice.app.token not in text


def test_asking_changes_nothing_in_the_data_or_the_repo(beside: Beside) -> None:
    beside.together()
    before = snapshot(beside.context.root, beside.repo)
    beside.asked()
    assert snapshot(beside.context.root, beside.repo) == before
