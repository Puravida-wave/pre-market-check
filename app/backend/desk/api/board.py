"""The board of a day: GET /board, the engine's board (premarket/review/board.py) as desk/views/board.py answers it."""
from __future__ import annotations

from fastapi import APIRouter

from desk.api.params import A_DAY, Day, refusals
from desk.core.asked import day_named, from_seam
from desk.core.changes import reading
from desk.core.context import Context
from desk.schemas.board import Board
from desk.views.board import board_answer

router = APIRouter(prefix="/api", tags=["board"])


@router.get("/board", responses=refusals(*A_DAY))
def get_board(ctx: Context, day: Day = None) -> Board:
    """The 07:55 board of a day: each market with its blockers, whether a hold or trade can be recorded for it now and its digest, the
    borrow rows, the holds and trades on record and the agents' state. 409 `no_run` before the checks have run."""
    with reading(ctx):
        named = day_named(ctx, day)
        return board_answer(from_seam(lambda: ctx.source.run.board(named)))
