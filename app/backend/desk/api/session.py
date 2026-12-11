"""What a page needs to start: the token (for a development server), the places that run, the App's first answer and the day's version.
Each read holds the copy (a file that cannot be read is 409 `unreadable`), and its answer is checked against its response model."""
from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter, Depends
from premarket.practice.places import APP, places_of

from desk.api.params import A_DAY, Day, refusals
from desk.core.asked import day_named
from desk.core.changes import reading
from desk.core.checks import same_origin
from desk.core.context import Context
from desk.schemas.session import Meta, Session, Start, Version
from desk.views.meta import meta_answer
from desk.views.morning import version_answer

router = APIRouter(prefix="/api", tags=["session"])


@router.get("/session", dependencies=[Depends(same_origin)], responses=refusals(HTTPStatus.FORBIDDEN))
def get_session(ctx: Context) -> Session:
    """The token a page sends with a change, for a development server. A page of this server, or none, may ask: the built page has the
    token in its <meta name="app-token">."""
    return {"token": ctx.token}


@router.get("/start")
def get_start(ctx: Context) -> Start:
    """The places that run, for the start page. It holds no token and needs none."""
    return places_of(ctx, APP).answer()


@router.get("/meta", responses=refusals(HTTPStatus.CONFLICT))
def get_meta(ctx: Context) -> Meta:
    """The mode, the days, the states, the owners, who is at the desk, the job card and the limits."""
    with reading(ctx):
        return meta_answer(ctx.source)


@router.get("/version", responses=refusals(*A_DAY))
def get_version(ctx: Context, day: Day = None) -> Version:
    """A short text that changes when anything the screens show for the day changes: the page asks it every few seconds."""
    with reading(ctx):
        return version_answer(ctx.source, day_named(ctx, day))
