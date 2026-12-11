"""What a person records: a word on an explanation, hold or trade, a limit, who they are. A decision on a draft needs nothing of the
desk's own, so its endpoint calls the workshop app's `decide` (premarket/practice/runs.py) itself.

Each one is the workshop app's own code, so the dashboard and the workshop never answer differently."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.core import people
from premarket.practice.board import decide_board
from premarket.practice.common import ApiError
from premarket.practice.desk import put_desk, put_settings
from premarket.practice.runs import confirm

from desk.services.who import need_saved
from desk.services.words import limit_set
from desk.views.board import market_digest

if TYPE_CHECKING:
    from pathlib import Path

    from premarket.core.recording import Recording

    from desk.core.context import DeskApp


def confirm_explanation(app: DeskApp, day: str, body: dict[str, Any]) -> dict[str, Any]:
    """Record a saved person's word on one explanation of the agent: the same code as `premarket confirm`, for a person the desk has
    saved, so the record carries a role. The desk's roles file names no role for this, so any saved person may."""
    need_saved(app, body)
    return confirm(app, day, body)


def hold_or_trade(app: DeskApp, day: str, body: dict[str, Any], shown: str) -> dict[str, Any]:
    """Record an execution trader's hold or trade for a market of a day, when the market is still as the person read it (`shown` is
    the digest they read)."""
    return decide_board(app, body, day, same_board=lambda market: need_same_market(market, shown))


def need_same_market(market: dict[str, Any], shown: str) -> None:
    """Refuse (409 `board_changed`) when the market is not the one the person read: its digest is no longer `shown`."""
    if market_digest(market) != shown.strip().lower():
        raise ApiError(409, "board_changed",
                       "{} changed after you read the board. Read it again before you decide. Nothing was recorded.".format(market["name"]))


def set_limit(app: DeskApp, body: dict[str, Any]) -> dict[str, Any]:
    """Set one of the desk's limits under the person's own name: the same code and the same answers as `premarket set`."""
    return put_settings(app, body, says=limit_set)


def save_person(app: DeskApp, body: object) -> dict[str, Any]:
    """Say who a person is: their name, role and whether they code. It writes config/people.json and nothing else."""
    return put_desk(app, body, prepare=person_to_save)


def person_to_save(root: Path, name: object, role: object, codes: object, by: str) -> tuple[dict[str, Any], dict[str, Any], Recording]:
    """What `put_desk` needs to save a person in config/people.json alone: the entry, the roles and the change that saves it. Someone
    who does not say whether they code keeps what they saved, else False."""
    if codes is None:
        saved = people.person_named(root / "config", name)
        codes = saved is not None and saved.get("codes") is True
    return people.prepare_saved_person(root, name, role, codes, by)
