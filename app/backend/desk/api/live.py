"""The live log of a day: GET /live, one running log of everything at once (what each process the App started prints, the checks'
steps, the agents' own words and how their run ended, the guard's calls and the stop check, the desk log, when each process started and
how it ended), what still runs beside it, and a cursor that gets only the lines since (desk/views/live.py). A read: no token, nothing
written."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from desk.api.params import A_DAY, Day, refusals
from desk.core.asked import day_named
from desk.core.changes import reading
from desk.core.context import Context
from desk.core.refusals import not_a_cursor
from desk.schemas.live import AFTER, Live
from desk.views.live import live_answer
from desk.views.live_cursor import NotACursorError

router = APIRouter(prefix="/api", tags=["live"])
After = Annotated[str | None, Query(description=AFTER.description)]


@router.get("/live", responses=refusals(*A_DAY))
def get_live(ctx: Context, day: Day = None, after: After = None) -> Live:
    """Read only: no token, nothing written. The day's running log, oldest first: without `after`, its latest 200 lines; with `after`,
    the cursor of an earlier answer, the lines since it, at most 500 (the newest), and in `missed` how many after it this answer does
    not give. `running` is every process the App started that still runs, of the day and of no day. A log that cannot be read leaves its
    lines out, with its sentence in `problems`. 400 `bad_cursor` for a cursor that does not parse, is not one this server gave for the
    day, or names what it no longer holds: read again with no `after`."""
    with reading(ctx):
        named = day_named(ctx, day)
        try:
            return live_answer(ctx, named, after)
        except NotACursorError as problem:
            raise not_a_cursor() from problem
