"""The engine's tools a person starts: POST /checks, /tests/score and /tests/path in both modes, and in the sandbox alone POST
/sandbox/saved-run and /sandbox/reset. Each is `changing` (the write lock, the copy held for reading, the desk log's line before the
command and one blocked line for a refusal), and the reset is `replacing`, which holds nothing of the copy because the copy is made again
once every reader has left.

A tool of the sandbox refuses first in real mode, 403 `sandbox_only`, before anything else is looked at. Each takes its body as
`body: ChangeBody`: the wall's checks of a change, then the services judge the JSON."""
from __future__ import annotations

from fastapi import APIRouter
from premarket.practice.common import need_person

from desk.api.params import A_CHANGE, A_DAYS_CHANGE, refusals
from desk.core.asked import body_of, day_of, optional_body_of
from desk.core.changes import changing, replacing
from desk.core.checks import ChangeBody
from desk.core.context import Context
from desk.schemas.tools import ChecksRan, PathChecked, SandboxMadeAgain, SavedRunLoaded, Scored
from desk.services import tools

router = APIRouter(prefix="/api", tags=["tools"])


@router.post("/checks", responses=refusals(*A_DAYS_CHANGE))
def post_checks(ctx: Context, body: ChangeBody) -> ChecksRan:
    """`{"day"?, "by", "at"?}`: a saved person runs the checks, steps 1 to 6, by the same code as `./pm run <day>`, in the copy in sandbox
    mode and on the repo in real mode, at the day's own clock or, in the copy alone, at a time of day written HH:MM (400 `bad_at`; 403
    `sandbox_only` in real mode). 403 `person_not_saved`; 409 `run_in_progress` while anything else works on the day."""
    with changing(ctx, body) as desk:
        fields = body_of(body)
        return tools.run_checks(desk, day_of(desk, fields), fields)


@router.post("/tests/score", responses=refusals(*A_DAYS_CHANGE))
def post_score(ctx: Context, body: ChangeBody) -> Scored:
    """`{"day"?, "by"}`: a saved person scores the day's run against its answer key, by the same code as `./pm score <day>`. 409 `no_run`
    before the checks have run, 409 `no_answer_key` for a day with no key."""
    with changing(ctx, body) as desk:
        fields = body_of(body)
        return tools.score_run(desk, day_of(desk, fields), fields)


@router.post("/tests/path", responses=refusals(*A_DAYS_CHANGE))
def post_path(ctx: Context, body: ChangeBody) -> PathChecked:
    """`{"day"?, "by"}`: a saved person checks the path of the agents over the run's log, by the same code as `./pm path <day>`. 409
    `no_run` before the checks have run."""
    with changing(ctx, body) as desk:
        fields = body_of(body)
        return tools.check_path(desk, day_of(desk, fields), fields)


@router.post("/sandbox/saved-run", responses=refusals(*A_DAYS_CHANGE))
def post_saved_run(ctx: Context, body: ChangeBody) -> SavedRunLoaded:
    """Sandbox only. `{"day"?}`, or no body: load the saved run into the copy, then the number check and the path check over it, as the
    workshop app's `use-saved` does. 404 `no_saved_run`; 409 `saved_run_refused` once a person has decided something on the day."""
    with changing(ctx, body) as desk:
        tools.need_sandbox(desk)
        return tools.load_saved_run(desk, day_of(desk, optional_body_of(body)))


@router.post("/sandbox/reset", responses=refusals(*A_CHANGE))
def post_reset(ctx: Context, body: ChangeBody) -> SandboxMadeAgain:
    """Sandbox only. `{"by"}`: make the copy again from the repo. What was decided in the old copy goes with it. 409 `run_in_progress`
    while anything this App started works in the copy, 409 `day_busy` when a request still reads it after the wait."""
    with replacing(ctx, body) as desk:
        tools.need_sandbox(desk)
        return tools.reset_sandbox(desk, need_person(body))
