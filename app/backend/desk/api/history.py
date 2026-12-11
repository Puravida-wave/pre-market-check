"""The record kept for good: GET /history, read only. Asking never syncs, seals or writes anything, and never makes the history's folder.
The day is checked as for every endpoint of a day; a page that is not a whole number from 1, or past the last, is 400 `bad_page`."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from desk.api.params import A_DAY, Day, refusals
from desk.core.asked import day_named, page_asked
from desk.core.changes import reading
from desk.core.context import Context
from desk.core.refusals import no_such_page
from desk.schemas.decisions import PAGE, KeptHistory
from desk.views.history import NoSuchPageError, history_answer

router = APIRouter(prefix="/api", tags=["history"])

Page = Annotated[str | None, Query(description=PAGE.description)]


@router.get("/history", responses=refusals(*A_DAY))
def get_history(ctx: Context, day: Day = None, page: Page = None) -> KeptHistory:
    """Whether the history is intact, as `history verify` finds it, and its sentence; the twelve tables with their rows; the newest rows,
    25 to a page, each with one plain line of what it records; what is sealed. A history that is not there or cannot be opened answers
    with each part null and its reason in `problems`. 400 `bad_page` for a page that is not a whole number from 1, or past the last."""
    with reading(ctx):
        day_named(ctx, day)
        asked = page_asked(page)
        try:
            return history_answer(ctx.source, asked)
        except NoSuchPageError as problem:
            raise no_such_page(asked, problem.pages) from problem
