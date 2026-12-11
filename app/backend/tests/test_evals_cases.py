"""What GET /evals says of the answer keys, the score and the cases, on a copy of each test's own: a key is said to be there by its file
alone and is never opened; after the sandbox's score the lines are the scorecard's own, line by line, with its text and the time it was
written, never one blended number; and the cases are one line for every day under inputs/, each with what that day has.

The checks and the score are the engine's own commands, started through the App's own tools (POST /checks and POST /tests/score) by a
person saved on the desk."""
from __future__ import annotations

import json
from datetime import UTC, datetime

from deciding_support import ANALYST, change, save_the_desk
from desk_support import PRACTICE, done, read
from fastapi.testclient import TestClient
from premarket.core.timeutil import iso_z

from desk.core.context import DeskContext

EVALS, MORNING = f"/api/evals?day={PRACTICE}", f"/api/morning?day={PRACTICE}"
CHECKS, SCORE = "/api/checks", "/api/tests/score"
NEVER_OPENED = "not JSON, and a key is never opened"
NEW_DAY = "zz_new_day"            # a day a person added under inputs/, with nothing done yet


def scored(client: TestClient, context: DeskContext) -> dict[str, object]:
    """The practice morning's checks run and scored by a saved analyst, through the App's tools: the score's answer."""
    save_the_desk(context.root)
    done(change(client, context, "POST", CHECKS, {"day": PRACTICE, "by": ANALYST}))
    answer: dict[str, object] = done(change(client, context, "POST", SCORE, {"day": PRACTICE, "by": ANALYST}))
    return answer


def test_a_key_is_said_to_be_there_by_its_file_alone_and_is_never_opened(client: TestClient, context: DeskContext) -> None:
    day = next(case["day"] for case in read(client, EVALS)["cases"] if not case["has_answer_key"])
    key = context.root / "evals" / "golden" / f"{day}.agent.json"
    key.write_text(NEVER_OPENED, encoding="utf-8")
    shown = read(client, f"/api/evals?day={day}")
    assert shown["has_answer_key"] is True
    assert [case["has_answer_key"] for case in shown["cases"] if case["day"] == day] == [True]
    assert read(client, f"/api/controls?day={day}")["has_answer_key"] is True
    assert NEVER_OPENED not in json.dumps(shown)
    assert shown["problems"] == []
    key.unlink()
    assert read(client, f"/api/evals?day={day}")["has_answer_key"] is False


def test_after_the_sandbox_score_the_lines_are_the_scorecards_own_with_its_text_and_time_and_never_blended(client: TestClient,
                                                                                                          context: DeskContext) -> None:
    lines = scored(client, context)["lines"]
    score = read(client, EVALS)["score"]
    scorecard = context.root / "runs" / PRACTICE / "scorecard.md"
    assert sorted(score) == ["at", "current", "lines", "run_id", "sentence", "text"]
    assert score["text"] == scorecard.read_text(encoding="utf-8")
    assert score["lines"] == lines
    assert score["lines"], "the score has no line"
    for line in score["lines"]:
        assert sorted(line) == ["got", "label", "of"]
        assert line["label"].strip(), line
    assert score["at"] == iso_z(datetime.fromtimestamp(scorecard.stat().st_mtime, UTC))


def run_on_record(context: DeskContext) -> str:
    """The id of the run on record of the practice day, as run.json has it."""
    found: str = json.loads((context.root / "runs" / PRACTICE / "run.json").read_text(encoding="utf-8"))["run_id"]
    return found


def test_a_score_of_the_run_on_record_says_so_by_the_run_it_names(client: TestClient, context: DeskContext) -> None:
    scored(client, context)
    score = read(client, EVALS)["score"]
    assert (score["run_id"], score["current"]) == (run_on_record(context), True)
    assert score["sentence"] == f"This score is of the run on record, {run_on_record(context)}."


def test_after_the_checks_run_again_the_score_says_it_is_of_an_earlier_run(client: TestClient, context: DeskContext) -> None:
    scored(client, context)
    earlier = run_on_record(context)
    done(change(client, context, "POST", CHECKS, {"day": PRACTICE, "by": ANALYST}))
    assert run_on_record(context) != earlier
    score = read(client, EVALS)["score"]
    assert (score["run_id"], score["current"]) == (earlier, False)
    assert score["sentence"] == (f"This score is of an earlier run, {earlier}, not of the run on record. Score the day again to score "
                                 "the run on record.")


def test_a_scorecard_that_names_no_run_is_never_held_to_the_run_on_record_by_its_time(client: TestClient, context: DeskContext) -> None:
    scored(client, context)
    card = context.root / "runs" / PRACTICE / "scorecard.md"
    card.write_text(f"Scorecard: {PRACTICE}\n\nEngine check states   18/18\n", encoding="utf-8")
    score = read(client, EVALS)["score"]
    assert (score["run_id"], score["current"]) == (None, None)
    assert score["sentence"] == ("The scorecard does not name the run it scored, so whether it is of the run on record cannot be told. "
                                 "Score the day again to know.")


def test_a_score_whose_run_is_gone_names_it_and_holds_it_to_nothing(client: TestClient, context: DeskContext) -> None:
    scored(client, context)
    named = run_on_record(context)
    (context.root / "runs" / PRACTICE / "run.json").unlink()
    score = read(client, EVALS)["score"]
    assert (score["run_id"], score["current"]) == (named, None)
    assert score["lines"], "the score is shown"
    assert score["sentence"] == f"This score is of {named}, and there is no run on record now."


def test_the_cases_are_one_line_for_every_day_under_inputs_each_with_what_that_day_has(client: TestClient, context: DeskContext) -> None:
    (context.root / "inputs" / NEW_DAY).mkdir()
    (context.root / "inputs" / NEW_DAY / "borrow_check.csv").write_text("PrimeBrokerBankName\nUBS\n", encoding="utf-8")
    lines = scored(client, context)["lines"]
    cases = {case["day"]: case for case in read(client, EVALS)["cases"]}
    days = sorted(path.name for path in (context.root / "inputs").iterdir() if path.is_dir() and not path.name.startswith("."))
    assert sorted(cases) == days
    assert len(cases) == len(read(client, EVALS)["cases"])
    assert cases[NEW_DAY] == {"day": NEW_DAY, "about": None, "has_run": False, "at": None, "has_answer_key": False, "score_lines": None,
                              "item_counts": {}}
    practice = cases[PRACTICE]
    assert (practice["has_run"], practice["at"], practice["has_answer_key"], practice["score_lines"]) == (True, "07:45", True, lines)
    assert practice["item_counts"] == read(client, MORNING)["morning"]["item_counts"]
