"""GET /evals: what a person's score, path check and judge wrote for a day, and every day as a case (desk/views/evals.py). What the path
check and the AI judge wrote is in desk/schemas/judged.py."""
from __future__ import annotations

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT, Problem
from desk.schemas.endpoints import DAY, Endpoint
from desk.schemas.judged import EvalsJudge, PathResult
from desk.schemas.run import NumberCheck
from desk.schemas.sdk import ScoreLine


@with_config(STRICT)
class Score(TypedDict):
    """The day's score line by line, the scorecard's text and when it was written, then the run it scored and whether that is the run
    on record: `run_id` as the scorecard names it (null when it names none), `current` true when it is run.json's run, false when it is
    an earlier run, null when that cannot be told (the scorecard names no run, or there is no run on record), and `sentence`, which says
    which in one sentence. Never told by the time the scorecard was written."""

    lines: list[ScoreLine]
    text: str
    at: str
    run_id: str | None
    current: bool | None
    sentence: str


@with_config(STRICT)
class EvalCase(TypedDict):
    """One day under inputs/: whether it has a run, the time it was judged at, its score and its items by state."""

    day: str
    about: str | None
    has_run: bool
    at: str | None
    has_answer_key: bool
    score_lines: list[ScoreLine] | None
    item_counts: dict[str, int]


@with_config(STRICT)
class Evals(TypedDict):
    """What a person's score, path check and judge wrote for a day, and every day as a case. Nothing here is computed. `judge` is
    runs/<day>/judge.json with the `labels` a person gave, as the judge wrote it."""

    day: str
    has_answer_key: bool
    score: Score | None
    path: PathResult | None
    judge: EvalsJudge | None
    number_check: NumberCheck
    cases: list[EvalCase]
    problems: list[Problem]

ENDPOINTS = (Endpoint("GET", "/api/evals", Evals, query=(DAY,)),)
