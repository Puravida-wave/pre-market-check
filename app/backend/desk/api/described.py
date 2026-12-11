"""The routes the API document is made from (desk/openapi.py): every route the App serves, each change with the body desk/schemas
declares for it (`ENDPOINTS`). Every declared endpoint is served: tests/test_api.py holds the routes to the contract's table.

A router's own route is the document's (its summary, its refusals). A change takes its body as `ChangeBody` and its endpoint judges it,
so a router does not say what the page sends: a change is described by its router's route with the body its declaration names. A described
route is only described: it is never served."""
from __future__ import annotations

import inspect
import re
from collections.abc import Sequence
from typing import Annotated, Any, NoReturn

from fastapi import Body, Path, Query
from fastapi.responses import JSONResponse, Response
from fastapi.routing import APIRoute
from starlette.routing import BaseRoute

from desk.schemas import ENDPOINTS
from desk.schemas.endpoints import JSON_LINES, Endpoint

DAY_IN_PATH = "The day's name: a folder under inputs/."


class JsonLines(Response):
    """An answer of JSON lines, one model a line. Only its media type is used, to describe it."""

    media_type = JSON_LINES


def parameters(endpoint: Endpoint) -> list[inspect.Parameter]:
    """The fields of an endpoint as FastAPI reads them from a signature: the day in the path, the fields of the query, and the body."""
    found = [inspect.Parameter(name, inspect.Parameter.KEYWORD_ONLY, annotation=Annotated[str, Path(description=DAY_IN_PATH)])
             for name in re.findall(r"{(\w+)}", endpoint.path)]
    found += [inspect.Parameter(field.name, inspect.Parameter.KEYWORD_ONLY, default=None,
                                annotation=Annotated[str | None, Query(description=field.description)]) for field in endpoint.query]
    if endpoint.body is not None:
        found.append(inspect.Parameter("body", inspect.Parameter.KEYWORD_ONLY, annotation=Annotated[endpoint.body, Body()]))
    return found


def as_served(route: APIRoute) -> dict[str, Any]:
    """What a router says of its route, which the document keeps: its name (and so its operation id), its words and its refusals."""
    return {"name": route.name, "operation_id": route.operation_id, "tags": route.tags, "summary": route.summary,
            "description": route.description, "response_description": route.response_description, "responses": route.responses,
            "status_code": route.status_code, "deprecated": route.deprecated, "openapi_extra": route.openapi_extra}


def described_route(endpoint: Endpoint, served: APIRoute) -> APIRoute:
    """The route that describes a served change, as its router says it, with the fields its declaration names. Its endpoint is never
    called: FastAPI reads the fields from the endpoint's signature, so it is a stand-in that carries them."""

    def not_served(**_: object) -> NoReturn:
        raise NotImplementedError(f"{endpoint.name} is described here, not served")

    not_served.__signature__ = inspect.Signature(parameters(endpoint))  # type: ignore[attr-defined]  # what FastAPI reads the fields from
    return APIRoute(endpoint.path, not_served, methods=[endpoint.method], response_model=endpoint.answer,
                    response_class=JsonLines if endpoint.lines else JSONResponse, **as_served(served))


def names_of(route: BaseRoute) -> list[str]:
    """The rows of the contract's table a route serves: `POST /api/checks`."""
    return [f"{method} {route.path}" for method in sorted(route.methods)] if isinstance(route, APIRoute) else []


def described(served: Sequence[BaseRoute]) -> list[BaseRoute]:
    """The routes of the document: each router's own, and a change's with its body."""
    declared = {endpoint.name: endpoint for endpoint in ENDPOINTS}
    found: list[BaseRoute] = []
    for route in served:
        change = next((declared[name] for name in names_of(route) if name in declared and declared[name].body is not None), None)
        found.append(described_route(change, route) if isinstance(route, APIRoute) and change is not None else route)
    return found
