"""The morning of a day as the screens read it: GET /morning, /overview, /pipeline, /evals and /days/{day}/file. Each is a read (the copy
held; a file that cannot be read is 409 `unreadable`), and its answer is checked against its response model on the way out."""
from __future__ import annotations

from typing import Annotated
from urllib.parse import unquote

from fastapi import APIRouter, Path, Query

from desk.api.params import A_DAY, Day, refusals
from desk.core.asked import day_named, from_seam
from desk.core.changes import reading
from desk.core.context import Context
from desk.schemas.day_file import INPUT_FILE, DayFile
from desk.schemas.evals import Evals
from desk.schemas.morning import Morning
from desk.schemas.overview import Overview
from desk.schemas.pipeline import Pipeline
from desk.views.evals import evals_answer
from desk.views.morning import morning_answer
from desk.views.overview import overview_answer
from desk.views.pipeline import pipeline_answer

router = APIRouter(prefix="/api", tags=["morning"])

DayInPath = Annotated[str, Path(description="The day's name: a folder under inputs/.")]
FileOfTheDay = Annotated[str | None, Query(description=INPUT_FILE.description)]


@router.get("/morning", responses=refusals(*A_DAY))
def get_morning(ctx: Context, day: Day = None) -> Morning:
    """The morning of a day (`./pm export <day> --json`), its run, the agents' state, the number check, what the last recheck changed, the
    threads, and what a decision on a draft or an explanation needs. A day with no run has `morning.has_run` false and `run` null."""
    with reading(ctx):
        return morning_answer(ctx.source, day_named(ctx, day))


@router.get("/overview", responses=refusals(*A_DAY))
def get_overview(ctx: Context, day: Day = None) -> Overview:
    """What the Board draws for a day, worked out by the server: the regions, the clock, the matrix of checks, the borrow banks, the run,
    what waits for a person, the sources and the decisions. 409 `no_run` before the checks have run."""
    with reading(ctx):
        named = day_named(ctx, day)
        return from_seam(lambda: overview_answer(ctx.source, named))


@router.get("/pipeline", responses=refusals(*A_DAY))
def get_pipeline(ctx: Context, day: Day = None) -> Pipeline:
    """The run of a day as a pipeline: each step of workflow.json with its status and the workshop app's sentence, where the run stands,
    its totals and the inputs it read. A day with no run has every step idle and `totals` null."""
    with reading(ctx):
        return pipeline_answer(ctx.source, day_named(ctx, day))


@router.get("/evals", responses=refusals(*A_DAY))
def get_evals(ctx: Context, day: Day = None) -> Evals:
    """The score, the path check and the judge a person made for a day, the number check, and one line for every day under inputs/.
    Nothing here is computed, and an answer key's contents are never sent: only whether there is one."""
    with reading(ctx):
        return evals_answer(ctx.source, day_named(ctx, day))


@router.get("/days/{day}/file", responses=refusals(*A_DAY))
def get_day_file(ctx: Context, day: DayInPath, path: FileOfTheDay = None) -> DayFile:
    """One input file of a day as a table with line numbers, as the workshop app's GET /scenarios/{day}/file answers it: an empty cell is
    empty, never a zero. 400 `bad_path` without a path, 404 `file_not_found` for a path the day's own listing did not give."""
    with reading(ctx):
        # The wall routes by the address as it was sent (desk/core/wall.py), so the day comes as it was written: it is decoded once, here.
        return from_seam(lambda: ctx.source.days.file(unquote(day), path))
