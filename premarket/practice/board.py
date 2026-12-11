"""The 07:55 board and the hold or trade decision. Code sets every status (premarket/review/board.py); this file asks and answers."""
from __future__ import annotations

from premarket.review import board
from premarket.days import board as day_board
from premarket.core import people
from premarket.practice.common import ApiError, need_name, need_object, need_person, record_change
from premarket.practice.days import PRACTICE, need_day
from premarket.practice.desk import need_may, saved_person


def make_board(app, name):
    need_day(app, name)
    try:
        return day_board.make_day_board(app.root, app.runs, app.inputs, name)
    except day_board.NoRun as problem:
        raise ApiError(409, "no_run", str(problem))
    except day_board.RunNotFinished as problem:
        raise ApiError(409, "run_not_finished", str(problem))
    except board.BoardError as problem:
        raise ApiError(409, "board_unreadable", str(problem))


def get_board(app, day):
    return make_board(app, need_name(day if day is not None else PRACTICE))


SHUT = ("closed", "not_due_yet")      # a market in one of these has nothing to hold or trade yet


def is_decidable(entry):
    """True when a hold or trade can be recorded for this market of the board now. The board's answer and the decision both ask this."""
    return entry["status"] not in SHUT


def decision_times(app, day):
    """How the time of a hold or trade is written, as `board.prepare_decision` takes it: None for the workshop app, which keeps the story's
    time as `at`. An app that keeps the real record (`app.real_record`) writes the real time as `at` and the story's beside it, when it
    has one for this day."""
    if not app.real_record:
        return None
    moment = app.story_moment("board_decision", day)
    return lambda real: dict({"at": real}, **({"story_at": moment} if moment else {}))


def decide_board(app, body, day=PRACTICE, same_board=None):
    """The execution trader's decision, hold or trade, for one market of a day, under their name. Any other role is refused.
    The workshop app decides on the practice morning. The dashboard names the day, and gives `same_board`: a function that is called
    with the market's entry as the board holds it now, before anything is recorded, and refuses (raises) when the person read another."""
    body = need_object(body)
    by = need_person(body)
    decision, market = body.get("decision"), body.get("market")
    if decision not in board.DECISION_WORDS:
        raise ApiError(400, "bad_decision", "The decision must be hold or trade. Nothing was recorded.")
    if not isinstance(market, str):
        raise ApiError(400, "bad_market", "Say which market. Nothing was recorded.")
    need_may(app, by, people.DECIDE_HOLD_OR_TRADE, day)
    with app.day_lock(day):
        current = make_board(app, day)
        entry = next((m for m in current["markets"] if m["mic"] == market), None)
        if entry is None:
            raise ApiError(404, "market_not_found", "The board has no market called %s. Nothing was recorded." % market[:20])
        if same_board is not None:
            same_board(entry)
        if not is_decidable(entry):
            raise ApiError(409, "nothing_to_decide", "%s is %s, so there is nothing to hold or trade yet. Nothing was recorded." % (
                entry["name"], "closed" if entry["status"] == "closed" else "not due yet"))
        who = saved_person(app, by)
        try:
            with board.prepare_decision(app.runs / day, app.root / "config", market, decision, who["name"], who["role"],
                                        times=decision_times(app, day)) as change:
                record_change(app, change, who["name"], "decision", "decided to %s %s. Nothing was sent." % (decision, entry["name"]),
                              scenario=day)
        except board.BoardError as problem:
            raise ApiError(409, "decisions_unreadable", str(problem))
    return make_board(app, day)
