"""GET /evals: what a person's score, path check and judge wrote, and whether a day has an answer key. Nothing here is computed."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.days.reading import score_lines, scored_run

from desk.views.pieces import Problems, number_check

if TYPE_CHECKING:
    from desk.sources import Source

OF_THE_RUN = "This score is of the run on record, %s."
OF_AN_EARLIER_RUN = "This score is of an earlier run, %s, not of the run on record. Score the day again to score the run on record."
OF_NO_RUN_NOW = "This score is of %s, and there is no run on record now."
NO_RUN_NAMED = ("The scorecard does not name the run it scored, so whether it is of the run on record cannot be told. Score the day "
                "again to know.")


def lines_of(card: str | None) -> list[dict[str, Any]] | None:
    """The lines of a scorecard, each with its label and how many it got right of how many, or None when the day was not scored."""
    return None if card is None else score_lines(card)


def case_rows(source: Source) -> list[dict[str, Any]]:
    """One line for every day under inputs/: whether it has a run, the time it was judged at, its score and its items by state."""
    rows = []
    for day in source.days.rows():
        case = source.run.case_of(day["name"])
        rows.append({"day": day["name"], "about": day["about"], "has_run": case["has_run"], "at": case["at"],
                     "has_answer_key": source.days.has_answer_key(day["name"]), "score_lines": lines_of(case["card"]),
                     "item_counts": case["item_counts"]})
    return rows


def of_which_run(scored: str | None, on_record: str | None) -> tuple[bool | None, str]:
    """Whether the run a scorecard names is the run on record, and the sentence that says so: told by the runs' ids alone."""
    if scored is None:
        return None, NO_RUN_NAMED
    if on_record is None:
        return None, OF_NO_RUN_NOW % scored
    return (True, OF_THE_RUN % scored) if scored == on_record else (False, OF_AN_EARLIER_RUN % scored)


def score_view(source: Source, day: str) -> dict[str, Any] | None:
    """The score of a day line by line, with the scorecard's text and when it was written, the run it scored and whether that is the
    run on record, or None when the day was not scored."""
    card = source.run.scorecard(day)
    if card is None:
        return None
    record, scored = source.run.record(day), scored_run(card)
    current, sentence = of_which_run(scored, None if record is None else record.get("run_id") or None)
    return {"lines": lines_of(card), "text": card, "at": source.run.scorecard_at(day), "run_id": scored, "current": current,
            "sentence": sentence}


def number_check_of(source: Source, day: str, problems: Problems) -> dict[str, Any]:
    """The number check of a day. A result that cannot be read is none with the sentence that says so, also in `problems`: it is never
    "has not run"."""
    citation = problems.take("number_check", lambda: source.run.citation(day))
    return number_check(citation, problems.sentence_of("number_check"))


def evals_answer(source: Source, day: str) -> dict[str, Any]:
    """The three levels for a day: the score line by line, the path check and the AI grader's marks, then the number check and the
    cases. A file that is there and cannot be read is null with a sentence in `problems`: it never reads as "not judged"."""
    problems, run = Problems(), source.run
    path = problems.take("path", lambda: run.path_check(day))
    judge = problems.take("judge", lambda: run.judge_result(day))
    return {"day": day, "has_answer_key": source.days.has_answer_key(day), "score": problems.take("score", lambda: score_view(source, day)),
            "path": path,
            "judge": None if judge is None else dict(judge, labels=problems.take("labels", source.marks.of)),
            "number_check": number_check_of(source, day, problems), "cases": case_rows(source), "problems": problems.list()}
