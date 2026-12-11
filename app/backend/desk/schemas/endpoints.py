"""The rows of the contract's table as the API document declares them (docs/dashboard/contract.md, "Endpoints"): each endpoint's method and
path, the model of its answer, the model of the body a change sends, and the fields of its address.

Each area module ends with its `ENDPOINTS`, and desk/schemas/__init__.py gathers them, one line an area. A router answers with the model
declared here (tests/join/test_schemas_endpoints.py holds it to that). desk/openapi.py writes every declared endpoint into the API
document, so the frontend has every path and type before its router is written, and the body of every change, which the routers do
not declare (a change takes its body as `ChangeBody` and its endpoint judges it): the body model says what the page sends, it checks
nothing."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

JSON = "application/json"
JSON_LINES = "application/x-ndjson"


@dataclass(frozen=True)
class Field:
    """A field of an address's query. Each is text, and its endpoint judges it, so none is required by the document."""

    name: str
    description: str


DAY = Field("day", "The day's name: a folder under inputs/. Without it, the day the App opened on.")


@dataclass(frozen=True)
class Endpoint:
    """One row of the contract's table. `answer` is the response model (for JSON lines, the model of one line); `body` is what a change
    sends, None for a GET; `query` the fields of the address; a part of the path is named in `path` (`{day}`)."""

    method: Literal["GET", "POST", "PUT"]
    path: str
    answer: Any
    body: Any = None
    query: tuple[Field, ...] = ()
    media_type: str = JSON

    @property
    def name(self) -> str:
        """The row's name in the contract's table: `GET /api/board`."""
        return f"{self.method} {self.path}"

    @property
    def lines(self) -> bool:
        """True for an answer of JSON lines, one model a line."""
        return self.media_type == JSON_LINES
