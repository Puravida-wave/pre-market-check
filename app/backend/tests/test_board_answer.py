"""The board's `answer` (GET /board, desk/views/board.py): the server's one sentence that answers "Can I trade each market at its open?",
so the page counts and composes nothing.

It names each market of the board by its name with its status in the engine's words, grouped by status, in the order of their open as the
run read it (`open_utc` of the evidence sheet, the same as GET /overview's markets): markets that open at the same time keep the board's
order, and a closed market comes last, as it has no open left today; then, after a semicolon, the first open of the markets that are not
closed. When every market is ready it says so in that same sentence. Before the checks have run there is no board to answer from: the
refusal's own sentence says so, and the page shows it.

The runs are the engine's own, on the days of the repo, at the times the tests ask; a board where every market is ready happens on none of
them, so that one is asked of the view with the board as the seam gives it."""
from __future__ import annotations

from typing import Any

from deciding_support import run_checks
from desk_support import PRACTICE, read, refused
from fastapi.testclient import TestClient

from desk.core.context import DeskContext
from desk.views.board import board_answer

READY = "ready_with_exceptions"
AGENT = {"state": "not_started", "reason": "The agents have not started, so these are the findings of code alone."}


def answer_of(client: TestClient, context: DeskContext, day: str, at: str | None) -> str:
    """The board's answer after the day's checks ran at `at` (HH:MM), or at the day's own time when None."""
    run_checks(context, day, at)
    answer: str = read(client, f"/api/board?day={day}")["answer"]
    return answer


def seam_board(*markets: tuple[str, str, str, str | None]) -> dict[str, Any]:
    """What the seam gives for a board of these markets, each (mic, name, status, open_utc) and nothing against it."""
    board = {"at": "07:55", "markets": [{"mic": mic, "name": name, "status": status, "blockers": []} for mic, name, status, _ in markets],
             "borrow": [], "decisions": [], "agent": AGENT}
    return {"board": board, "borrow_item_ids": [], "damage": {}, "opens": {mic: at for mic, _, _, at in markets}}


def test_markets_of_mixed_statuses_are_named_in_groups_of_their_status_in_the_order_of_their_open(client: TestClient,
                                                                                                    context: DeskContext) -> None:
    assert answer_of(client, context, PRACTICE, "14:15") == (
        "London and New York are not ready; Xetra is ready with exceptions; Tokyo is closed; "
        "the first open is London and Xetra at 08:00 UTC.")


def test_when_every_market_is_ready_it_says_so_and_gives_the_first_open_in_one_sentence() -> None:
    found = seam_board(("XNAS", "New York", READY, "2026-11-04T14:30:00Z"), ("XLON", "London", READY, "2026-11-04T08:00:00Z"),
                       ("XTKS", "Tokyo", READY, "2026-11-04T00:00:00Z"))
    assert board_answer(found)["answer"] == (
        "Every market can trade at its open: Tokyo, London and New York are ready with exceptions; "
        "the first open is Tokyo at 00:00 UTC.")


def test_a_closed_market_comes_last_is_never_the_first_open_and_every_market_is_not_said_to_trade(client: TestClient,
                                                                                                   context: DeskContext) -> None:
    assert answer_of(client, context, "best_case", "14:15") == (
        "London, Xetra, XPAR and New York are ready with exceptions; Tokyo and XHKG are closed; "
        "the first open is London, Xetra and XPAR at 08:00 UTC.")


def test_before_the_checks_have_run_the_answer_is_the_refusals_own_plain_sentence(client: TestClient) -> None:
    message = refused(client.get(f"/api/board?day={PRACTICE}"), 409, "no_run")
    assert message == f"There is no run for {PRACTICE} yet, so there is nothing for the board to show. Run the checks first."


def test_a_market_the_run_gives_no_open_comes_after_those_it_does_and_no_time_is_made_up_for_it() -> None:
    found = seam_board(("XLON", "London", "not_ready", None), ("XETR", "Xetra", READY, "2026-11-04T08:00:00Z"),
                       ("XNAS", "New York", READY, "not a time"))
    assert board_answer(found)["answer"] == (
        "Xetra and New York are ready with exceptions; London is not ready; the first open is Xetra at 08:00 UTC.")
    assert board_answer(seam_board(("XLON", "London", "not_ready", None)))["answer"] == "London is not ready."


def test_an_open_time_out_of_range_is_no_open_time_and_never_a_server_error() -> None:
    # Year 1 at +05:00 is before the first moment a time in UTC can hold: parsing it overflows. It is a time the run cannot mean.
    found = seam_board(("XLON", "London", "not_ready", "0001-01-01T00:00:00+05:00"), ("XETR", "Xetra", READY, "2026-11-04T08:00:00Z"))
    assert board_answer(found)["answer"] == "Xetra is ready with exceptions; London is not ready; the first open is Xetra at 08:00 UTC."


def test_a_board_with_no_market_says_so_and_never_that_every_market_can_trade() -> None:
    assert board_answer(seam_board())["answer"] == "The board has no market."


def test_two_markets_that_open_at_the_same_time_are_one_first_open_in_the_boards_order(client: TestClient,
                                                                                         context: DeskContext) -> None:
    assert answer_of(client, context, PRACTICE, None) == (
        "London is not ready; Xetra is ready with exceptions; New York is not due yet; Tokyo is closed; "
        "the first open is London and Xetra at 08:00 UTC.")
