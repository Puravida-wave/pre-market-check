"""What the desk said: GET /feedback (every decision on record for a day, newest first, the notes, the memory a person approved, what the
decisions became and the listing of the feedback folder) and GET /feedback/file (one file of that listing, by a path it gave). Each is a
read: the copy is held, a file that cannot be read is 409 `unreadable` and a file the listing does not give 404 `file_not_found`."""
from __future__ import annotations

from http import HTTPStatus
from typing import Annotated

from fastapi import APIRouter, Query

from desk.api.params import A_DAY, Day, refusals
from desk.core.asked import day_named
from desk.core.changes import reading
from desk.core.context import Context
from desk.schemas.decisions import FEEDBACK_FILE, Feedback, FeedbackFileContents
from desk.views.feedback import feedback_answer

router = APIRouter(prefix="/api", tags=["feedback"])

FilePath = Annotated[str | None, Query(description=FEEDBACK_FILE.description)]


@router.get("/feedback", responses=refusals(*A_DAY))
def get_feedback(ctx: Context, day: Day = None) -> Feedback:
    """Every decision on a draft, word on an explanation, hold or trade and note of the day, newest first; each part null, with its
    sentence in `problems`, when its record cannot be read, never an empty list. The listing of the feedback folder (up to 200 files,
    without their contents), the open issues a person approved for the day (`memory`) and what the decisions became (`learning`)."""
    with reading(ctx):
        return feedback_answer(ctx.source, day_named(ctx, day))


@router.get("/feedback/file", responses=refusals(HTTPStatus.NOT_FOUND, HTTPStatus.CONFLICT))
def get_feedback_file(ctx: Context, path: FilePath = None) -> FeedbackFileContents:
    """One file of the feedback folder, by a path the listing gave: its row, with its JSON parsed (`document`) or its text, up to 256 KB.
    404 `file_not_found` for any other path."""
    with reading(ctx):
        return ctx.source.feedback.file(path, ctx.source.days.names())
