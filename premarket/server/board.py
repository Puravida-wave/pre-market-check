"""The 07:55 board and the hold or trade decision. Code sets every status (premarket/board.py); this file asks and answers."""
from __future__ import annotations

from premarket import board, gate, people, story
from premarket.reading import read_evidence, read_json
from premarket.server.common import ApiError, need_name, need_object, need_person
from premarket.server.days import PRACTICE, need_day
from premarket.server.desk import need_may


def board_time(app, evidence):
    """The time the board is for: the story's board time when the run was judged at the day's own clock, else the run's own clock."""
    own = evidence.get("clock_utc")
    day_clock = story.read_story(app.root / "config")["clock"]
    return (story.moment(app.root / "config", "board") or own or "") if own in (None, day_clock) else own


def make_board(app, name):
    need_day(app, name)
    folder = app.runs / name
    evidence = read_evidence(folder)
    if evidence is None:
        raise ApiError(409, "no_run", "There is no run for %s yet, so there is nothing for the board to show. Run the checks first." % name)
    record = read_json(folder / "run.json")
    if isinstance(record, dict) and isinstance(record.get("until"), int) and record["until"] < 6:
        raise ApiError(409, "run_not_finished", "The checks for %s have run to step %d, and the board needs step 6, where code lists what it "
                       "found against each market. Run the checks to the end first." % (name, record["until"]))
    findings = read_json(folder / "findings.json")
    held = gate.checked_notes(folder, app.inputs / name, app.root / "config")    # the agents' words are shown only once code has checked them
    check = read_json(folder / "citation_check.json")
    behind = check.get("out_of_date") if isinstance(check, dict) and isinstance(check.get("out_of_date"), dict) else {}
    try:
        return board.build_board(app.root / "config", evidence, findings if isinstance(findings, dict) else None,
                                 board.read_decisions(folder), board.agent_status(folder), board_time(app, evidence), held,
                                 gate.what_moved(behind))
    except board.BoardError as problem:
        raise ApiError(409, "board_unreadable", str(problem))


def get_board(app, day):
    return make_board(app, need_name(day if day is not None else PRACTICE))


def decide_board(app, body):
    """The execution trader's decision, hold or trade, for one market, under their name. Any other role is refused."""
    body = need_object(body)
    by = need_person(body)
    decision, market = body.get("decision"), body.get("market")
    if decision not in board.DECISION_WORDS:
        raise ApiError(400, "bad_decision", "The decision must be hold or trade. Nothing was recorded.")
    if not isinstance(market, str):
        raise ApiError(400, "bad_market", "Say which market. Nothing was recorded.")
    need_may(app, by, people.DECIDE_HOLD_OR_TRADE, PRACTICE)
    with app.day_lock(PRACTICE):
        current = make_board(app, PRACTICE)
        entry = next((m for m in current["markets"] if m["mic"] == market), None)
        if entry is None:
            raise ApiError(404, "market_not_found", "The board has no market called %s. Nothing was recorded." % market[:20])
        if entry["status"] in ("closed", "not_due_yet"):
            raise ApiError(409, "nothing_to_decide", "%s is %s, so there is nothing to hold or trade yet. Nothing was recorded." % (
                entry["name"], "closed" if entry["status"] == "closed" else "not due yet"))
        who = people.person_named(app.root / "config", by)
        record = board.record_decision(app.runs / PRACTICE, app.root / "config", market, decision, who["name"], who["role"])
    app.store.add("person", record["by"], "decision", "decided to %s %s. Nothing was sent." % (decision, entry["name"]), scenario=PRACTICE)
    return make_board(app, PRACTICE)
