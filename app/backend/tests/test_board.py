"""The area `board` (desk/api/board.py): the join (tests/join/) holds what the capture records of GET /board, and GET /board refuses
before the checks have run and for a day that is not one.

And the board the App shows is the board the engine builds (premarket/review/board.py, called here as the engine calls it), its markets,
their
status and what is against each, on every kind of day. The App adds two things to a market, whether a hold or trade can be recorded now
and its digest, and nothing else: what is left equals the engine's, key for key. A board that cannot be read is in tests/test_damage.py."""
from __future__ import annotations

from pathlib import Path
from typing import Any, NamedTuple

import pytest
from deciding_support import run_checks
from desk_support import PORT, client_of, not_a_day, refused
from fastapi.testclient import TestClient
from premarket.core import story
from premarket.days.reading import read_evidence
from premarket.review import board

from desk.core.context import DeskContext, open_context
from desk.main import create_app
from desk.settings import SANDBOX, Settings

DAYS = (("practice", None), ("practice", "14:15"), ("worst_case", None), ("best_case", None))   # a day, and the time its checks ran at
ADDED_BY_THE_DESK = ("decidable", "digest")
STATUSES = {"closed", "not_due_yet", "not_ready", "ready_with_exceptions"}
WITH_SOMETHING_TO_DECIDE = {"not_ready", "ready_with_exceptions"}    # a market closed or not due yet has nothing to hold or trade yet


class Boards(NamedTuple):
    """What GET /board answered for a day's run, and what the engine answers for the same run."""

    shown: dict[str, Any]
    engines: dict[str, Any]


ByDay = dict[tuple[str, str | None], Boards]      # the boards of each (day, time) of DAYS


def engines_board(root: Path, day: str, at: str | None) -> dict[str, Any]:
    """What the engine answers for the run on file: no note of the agents, no hold or trade, at the time the checks were run for."""
    folder = root / "runs" / day
    when = at or story.moment(root / "config", "board")
    found: dict[str, Any] = board.build_board(root / "config", read_evidence(folder), None, [], board.agent_status(folder), when)
    return found


def boards_after_the_checks(client: TestClient, context: DeskContext, day: str, at: str | None) -> Boards:
    """Run a day's checks at a time and take both boards at once: a run of the same day at another time replaces the one before."""
    run_checks(context, day, at)
    answer = client.get(f"/api/board?day={day}")
    assert answer.status_code == 200, answer.text[:300]
    return Boards(answer.json(), engines_board(context.root, day, at))


@pytest.fixture(scope="module")
def boards(repo: Path) -> ByDay:
    """Both boards of each kind of day, on an App of this module's own over a sandbox copy of the shared repo: the checks run once."""
    settings = Settings(root=repo, mode=SANDBOX, port=PORT)
    opened = open_context(settings)
    try:
        with client_of(create_app(settings, opened)) as client:
            return {(day, at): boards_after_the_checks(client, opened, day, at) for day, at in DAYS}
    finally:
        opened.stop()


def without_the_desks_own(markets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{key: value for key, value in market.items() if key not in ADDED_BY_THE_DESK} for market in markets]


# ---- the engine's board --------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("day", "at"), DAYS)
def test_the_markets_their_status_and_their_blockers_are_the_engines(boards: ByDay, day: str, at: str | None) -> None:
    shown, engines = boards[day, at]
    assert without_the_desks_own(shown["markets"]) == engines["markets"]
    assert shown["at"] == engines["at"]


def test_on_these_days_every_status_is_tried_and_some_market_has_something_against_it(boards: ByDay) -> None:
    markets = [market for shown, _ in boards.values() for market in shown["markets"]]
    assert {market["status"] for market in markets} == STATUSES
    assert sum(len(market["blockers"]) for market in markets) > 0


@pytest.mark.parametrize(("day", "at"), DAYS)
def test_the_borrow_rows_are_the_engines(boards: ByDay, day: str, at: str | None) -> None:
    shown, engines = boards[day, at]
    assert [{key: value for key, value in row.items() if key != "item_id"} for row in shown["borrow"]] == engines["borrow"]


@pytest.mark.parametrize(("day", "at"), DAYS)
def test_a_hold_or_trade_can_be_recorded_for_a_market_exactly_when_it_has_something_to_decide(boards: ByDay, day: str,
                                                                                                at: str | None) -> None:
    markets = boards[day, at].shown["markets"]
    assert markets
    assert [(market["mic"], market["decidable"]) for market in markets] == [
        (market["mic"], market["status"] in WITH_SOMETHING_TO_DECIDE) for market in markets]


# ---- refusals ------------------------------------------------------------------------------------------------------------------------
def test_before_the_checks_have_run_there_is_no_board(client: TestClient) -> None:
    message = refused(client.get("/api/board?day=practice"), 409, "no_run")
    assert "practice" in message


@pytest.mark.parametrize(("day", "status", "code"), not_a_day())
def test_a_day_that_is_not_one_is_refused(client: TestClient, day: str, status: int, code: str) -> None:
    refused(client.get(f"/api/board?day={day}"), status, code)
