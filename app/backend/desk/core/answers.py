"""How the App answers: JSON written as the engine's server writes it (premarket.practice.common.to_json: UTF-8, compact, NaN as null),
every text in it scrubbed of this machine's folders before it is written, and a refusal in the one refusal shape. It is scrubbed before,
as the desk log scrubs a line before it writes it, because writing doubles a backslash: a Windows folder in written JSON is no longer the
folder the scrubber knows."""
from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from fastapi import Response
from premarket.practice.common import ApiError, to_json

if TYPE_CHECKING:
    from desk.core.context import DeskContext

JSON = "application/json; charset=utf-8"
Scrub = Callable[[str], str]


def scrubbed(scrub: Scrub, value: object) -> object:
    """`value` with every text in it scrubbed, the names of an object's fields too, ready to be written as JSON. Anything else in it (a
    number, true, false, null) is kept as it is."""
    if isinstance(value, str):
        return scrub(value)
    if isinstance(value, dict):
        return {scrubbed(scrub, key): scrubbed(scrub, item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [scrubbed(scrub, item) for item in value]
    return value


def json_bytes(scrub: Scrub, content: object) -> bytes:
    """The bytes of a JSON answer: every text in it scrubbed, then written by to_json."""
    return to_json(scrubbed(scrub, content)).encode("utf-8")


def scrubbed_json(scrub: Scrub) -> type[Response]:
    """The App's answer class (FastAPI's `default_response_class`): what an endpoint returns, once its response model has checked it,
    goes out as JSON scrubbed with this launch's scrubber. One class for each App, because the scrubber is the launch's."""

    class ScrubbedJSON(Response):
        media_type = JSON

        def render(self, content: object) -> bytes:
            return json_bytes(scrub, content)

    return ScrubbedJSON


def refusal_body(scrub: Scrub, error: ApiError) -> bytes:
    """A refusal as the bytes of its answer, {"error": {"code", "message"}}, with this machine taken out."""
    return json_bytes(scrub, {"error": {"code": error.code, "message": error.message}})


def refusal(context: DeskContext, error: ApiError) -> Response:
    """A refusal as an answer: its status, and {"error": {"code", "message"}}."""
    return Response(refusal_body(context.scrub, error), status_code=error.status, media_type=JSON)
