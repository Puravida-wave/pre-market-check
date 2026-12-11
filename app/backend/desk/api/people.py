"""Who is at the desk: GET /desk (the people saved and what each role may decide) and PUT /desk (a person says who they are).

PUT is `changing` (desk/core/changes.py): every check comes first, then the desk log's line, then config/people.json, under the write lock;
a refusal is one blocked line and nothing written. Saying who you are is not a decision on the record, so the history does not take it in
after (`recording` is for those). PUT takes its body as `body: ChangeBody`."""
from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter

from desk.api.params import A_CHANGE, refusals
from desk.core.changes import changing, reading
from desk.core.checks import ChangeBody
from desk.core.context import Context
from desk.schemas.decisions import Desk
from desk.services import records
from desk.views.desk import desk_answer

router = APIRouter(prefix="/api", tags=["people"])


@router.get("/desk", responses=refusals(HTTPStatus.CONFLICT))
def get_desk(ctx: Context) -> Desk:
    """The people saved at the desk and what each role may decide, as the workshop app's GET /desk, with `problems`: one sentence for the
    people saved under a name the name rule refuses, who are left out. 409 `desk_unreadable` when the desk's file cannot be read."""
    with reading(ctx):
        return desk_answer(ctx.source)


@router.put("/desk", responses=refusals(*A_CHANGE))
def put_desk(ctx: Context, body: ChangeBody) -> Desk:
    """`{"name", "role", "codes"?, "by"}`: a person says who they are, under their own name. It writes config/people.json and nothing else,
    and answers like GET. 400 `bad_desk`, 400 `name_needed`, 403 `only_your_own_role`."""
    with changing(ctx, body) as desk:
        records.save_person(desk, body)
        return desk_answer(desk.source)
