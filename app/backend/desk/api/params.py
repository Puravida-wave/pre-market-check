"""The fields of an address the endpoints share, and the refusals each endpoint documents, each named once.

Every field is taken as text and judged in the engine's words (desk/core/asked.py: a day name that is not one is 400 `bad_name`, a day that
is not there 404 `day_not_found`), so FastAPI itself never refuses a field. A field says what it is in the words desk/schemas declares."""
from __future__ import annotations

from http import HTTPStatus
from typing import Annotated, Any

from fastapi import Query

from desk.schemas.common import Refusal
from desk.schemas.endpoints import DAY

Day = Annotated[str | None, Query(description=DAY.description)]

# A read of a day: a day name that is not one (400), no such day (404), a file that cannot be read (409).
A_DAY = (HTTPStatus.BAD_REQUEST, HTTPStatus.NOT_FOUND, HTTPStatus.CONFLICT)
# A change: a body, a name, a word or a line that is not one, or a body the wall refuses (400); no token, another site, a person nobody
# saved, a role that may not, the real record for a tool of the sandbox, or a line the guard hook refuses (403); what was read has changed,
# anything else at work on the day, the desk log full or a file the change needs that cannot be read (409); the desk log or the record
# that cannot be written, or a command that cannot be started (503).
A_CHANGE = (HTTPStatus.BAD_REQUEST, HTTPStatus.FORBIDDEN, HTTPStatus.CONFLICT, HTTPStatus.SERVICE_UNAVAILABLE)
# A change about a day may also name a day, a market, a draft or an item that is not there (404). A change that names no day (who is at
# the desk, a limit, the scheduler, the reset of the copy) has nothing that is not found.
A_DAYS_CHANGE = (*A_CHANGE, HTTPStatus.NOT_FOUND)


def refusals(*statuses: HTTPStatus) -> dict[int | str, dict[str, Any]]:
    """The `responses` of an endpoint: each refusal it may answer, in the one refusal shape."""
    return {int(status): {"model": Refusal, "description": status.phrase} for status in statuses}
