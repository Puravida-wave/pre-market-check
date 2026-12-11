"""How the desk controls the system: GET /controls, and PUT /settings, a person setting one of the desk's limits under their own name. The
change records: its line on the desk log before its record, one blocked line for a refusal, and the history taking in what it recorded."""
from __future__ import annotations

from fastapi import APIRouter
from premarket.practice.common import need_person

from desk.api.params import A_CHANGE, A_DAY, Day, refusals
from desk.core.asked import body_of, day_named
from desk.core.changes import reading, recording
from desk.core.checks import ChangeBody
from desk.core.context import Context
from desk.schemas.controls import Controls, ControlsLimit
from desk.services import records
from desk.views.controls import controls_answer

router = APIRouter(prefix="/api", tags=["controls"])


@router.get("/controls", responses=refusals(*A_DAY))
def get_controls(ctx: Context, day: Day = None) -> Controls:
    """Each control read from the file that holds it: the limits, the alert levels, the blocking list, the owners, the roles and the
    people, the locked actions, the agent stage, the limits of a run, the schedule, the job card, whether the day has an answer key, the
    harness, the agents, what the runs have cost and the handover. A part that cannot be read is null, and `problems` says why."""
    with reading(ctx):
        return controls_answer(ctx.source, day_named(ctx, day))


@router.put("/settings", responses=refusals(*A_CHANGE))
def put_setting(ctx: Context, body: ChangeBody) -> ControlsLimit:
    """{"key", "value", "by", "why"?}: a person sets one of the desk's limits under their own name, by the same code as `./pm set`.
    `value` is the text the person typed. Answers the setting as `limits` of GET /controls shows it; a bad one is 400 `bad_setting`."""
    with recording(ctx, body) as desk:
        fields = body_of(body)
        need_person(fields)
        return records.set_limit(desk, fields)
