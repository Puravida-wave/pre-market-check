"""Every error behind the wall answers in the one refusal shape, {"error": {"code", "message"}}: a refusal of an endpoint (ApiError),
FastAPI's own 404 and 405, and a field of the address that is not what the endpoint takes. A refusal at the wall is counted on the desk log
here as at the wall itself. An answer that breaks its own response model is a bug: it reaches the wall, which answers 500 `internal`."""
from __future__ import annotations

from http import HTTPStatus

from anyio import to_thread
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from premarket.practice.common import ApiError
from premarket.practice.wall import bad_request, method_not_allowed, not_found
from starlette.exceptions import HTTPException

from desk.core.answers import refusal
from desk.core.context import get_context
from desk.core.refusals import count_at_the_wall


async def on_refusal(request: Request, error: Exception) -> Response:
    """A refusal: counted when it is one of the wall's, then answered."""
    if not isinstance(error, ApiError):        # Starlette hands a handler the error it was registered for
        raise error
    context = get_context(request)
    await to_thread.run_sync(count_at_the_wall, context, error.code)
    return refusal(context, error)


async def on_routing(request: Request, error: Exception) -> Response:
    """FastAPI's router found no endpoint for the address (404) or none for the method (405). Its Allow header does not go out: the
    answer is the refusal alone."""
    if isinstance(error, HTTPException) and error.status_code == HTTPStatus.NOT_FOUND:
        return await on_refusal(request, not_found())
    if isinstance(error, HTTPException) and error.status_code == HTTPStatus.METHOD_NOT_ALLOWED:
        return await on_refusal(request, method_not_allowed(request.method))
    raise error                                # no endpoint raises HTTPException: any other one is a bug, answered at the wall


async def on_bad_field(request: Request, error: Exception) -> Response:
    """A field of the address that is not what the endpoint takes. Every endpoint takes its fields as text and its endpoint judges
    them, so this is a field FastAPI could not read at all."""
    if not isinstance(error, RequestValidationError):
        raise error
    return await on_refusal(request, bad_request())


def install_refusals(app: FastAPI) -> None:
    """Answer every refusal the same way: the App's own (ApiError), FastAPI's routing (404, 405) and a field it could not read."""
    app.add_exception_handler(ApiError, on_refusal)
    app.add_exception_handler(HTTPException, on_routing)
    app.add_exception_handler(RequestValidationError, on_bad_field)
