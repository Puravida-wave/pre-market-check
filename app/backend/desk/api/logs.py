"""The logs of a day: GET /logs, and GET /logs/export, the day's timeline as a file to download for an audit.

The export is the one answer that is not JSON. It goes out as the engine's server sends a file to download (premarket/practice/handler.py
`send_download`): JSON lines with the charset, with `Content-Disposition: attachment; filename="<name>"`. Each line is written as every
answer is (desk/core/answers.py), every text in it scrubbed of this machine before it is written, and held to the response model of one
line, as every other answer is held to its model: a line that does not fit is a bug, answered 500 `internal`. A refusal is the refusal
shape, as for every endpoint."""
from __future__ import annotations

from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import APIRouter, Query, Response
from pydantic import TypeAdapter

from desk.api.params import A_DAY, Day, refusals
from desk.core.answers import Scrub, json_bytes
from desk.core.asked import day_named, newest_first
from desk.core.changes import reading
from desk.core.context import Context
from desk.schemas.endpoints import JSON_LINES
from desk.schemas.logs import ORDER, ExportLine, Logs
from desk.views.logs import export_rows, logs_answer

router = APIRouter(prefix="/api", tags=["logs"])

ONE_LINE: TypeAdapter[Any] = TypeAdapter(ExportLine)
Order = Annotated[str | None, Query(description=ORDER.description)]


def a_file() -> dict[int | str, dict[str, Any]]:
    """The `responses` of the export's 200 in the OpenAPI document: JSON lines to download, each line the model of one line. Made
    afresh each time it is asked for, so no module holds a mapping that could be changed."""
    return {200: {"description": "The day's timeline as JSON lines, to download: a first line with the day, the run, the time it was "
                                 "written and the mode, then one row of `timeline` a line, oldest first.",
                  "content": {JSON_LINES: {"schema": {"$ref": "#/components/schemas/ExportLine"}}}}}


@router.get("/logs", responses=refusals(*A_DAY))
def get_logs(ctx: Context, day: Day = None, order: Order = None) -> Logs:
    """The end of the guard's log in the workshop app's words, the runs of the agents of the day, the schedule, what people did here
    (the desk log, with its size against the size at which it is full), and the day's timeline the Logs screen shows, oldest first or,
    with `order=newest`, newest first. A log that cannot be read makes its part null with its sentence in `problems`, never an empty one,
    and the other parts are still shown. 400 `bad_order` for an order that is neither `oldest` nor `newest`."""
    with reading(ctx):
        named = day_named(ctx, day)
        return logs_answer(ctx.source, named, ctx.log, newest_first(order))


@router.get("/logs/export", response_model=ExportLine, response_class=Response, responses={**a_file(), **refusals(*A_DAY)})
def get_logs_export(ctx: Context, day: Day = None) -> Response:
    """The day's timeline for an audit, as a file to download. It writes nothing on the server."""
    with reading(ctx):
        named = day_named(ctx, day)
        rows = export_rows(ctx.source, named, ctx.log, ctx.mode)
    return download(ctx.scrub, f"timeline-{named}.jsonl", rows)


def download(scrub: Scrub, name: str, rows: Sequence[object]) -> Response:
    """A file to save rather than show: one row a line, each written as every answer is, scrubbed of this machine first; JSON lines with
    the charset, and the name to save it under. Each line is held to the model of one line first."""
    lines = [json_bytes(scrub, row) for row in rows]
    for line in lines:
        ONE_LINE.validate_json(line)
    return Response(b"".join(line + b"\n" for line in lines), media_type=f"{JSON_LINES}; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
