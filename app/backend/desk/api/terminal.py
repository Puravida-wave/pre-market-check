"""The Terminal: what its panel says (GET /terminal), and one line a saved person types (POST /terminal).

A line is two changes, so no lock is held while it runs. The first checks the person, the line and that nothing else works on the day,
says the line on the desk log, then has it judged (the guard hook's own decision for a line, called and never copied; the stage's switch
and the runner's own checks for a question) and starts it, as a list of words with no shell, under the write lock with the copy held, as
every change is. The line then runs, up to its time limit, with nothing held; the second says on the desk log how it ended. A reset of the
sandbox in between is refused, because the line is a process this App started. What judges and starts a line is desk/services/terminal.py
and desk/sources/terminal.py."""
from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter

from desk.api.params import A_DAYS_CHANGE, refusals
from desk.core.asked import body_of, day_of
from desk.core.changes import changing, reading
from desk.core.checks import ChangeBody
from desk.core.context import Context
from desk.schemas.processes import LineRan, Terminal
from desk.services import terminal
from desk.views.terminal import terminal_answer

router = APIRouter(prefix="/api", tags=["terminal"])


@router.get("/terminal", responses=refusals(HTTPStatus.CONFLICT))
def get_terminal(ctx: Context) -> Terminal:
    """The lines the guard hook allows, each with a few words, the last 50 lines typed (oldest first, from the desk log), and whether a
    question to Claude can be asked now, with the model and the cost limit it runs under. Changes nothing."""
    with reading(ctx):
        return terminal_answer(ctx)


@router.post("/terminal", responses=refusals(*A_DAYS_CHANGE))
def post_terminal(ctx: Context, body: ChangeBody) -> LineRan:
    """`{"day"?, "line", "by"}`: a saved person runs one line, and is answered when it has ended: what it printed (its last 64 KB, and
    whether there was more), its exit code, how long it took, and a question's cost. 400 `bad_line`; 403 `person_not_saved` and
    `refused_by_guard` with the hook's own sentence; 409 `run_in_progress`, and for a question `agent_off`, `agent_unavailable` and
    `unreadable`; 503 `engine_not_started`."""
    with changing(ctx, body) as desk:
        fields = body_of(body)
        typed, running = terminal.begin_line(desk, day_of(desk, fields), fields)
    ran = ctx.terminal.ended(running)
    with changing(ctx, body, ends_work=True) as desk:      # how the line ended is said, however long another change holds the lock
        return terminal.end_line(desk, typed, ran)
