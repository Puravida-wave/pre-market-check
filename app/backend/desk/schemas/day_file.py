"""GET /days/{day}/file: one input file of a day, as a table with line numbers or as lines of text (premarket/days/files.py)."""
from __future__ import annotations

from typing import Annotated, Literal, NotRequired

from pydantic import Field, with_config
from typing_extensions import TypeAliasType, TypedDict

from desk.schemas.common import STRICT
from desk.schemas.endpoints import Endpoint
from desk.schemas.endpoints import Field as QueryField


@with_config(STRICT)
class CsvRow(TypedDict):
    """A row of a table with its line in the file. An empty cell is empty, never a zero."""

    line: int
    cells: list[str]


@with_config(STRICT)
class CsvFile(TypedDict):
    """A CSV file as a table: at most its first 5,000 rows, its first 100 columns and 200,000 cells, so a wider table shows fewer rows.
    `truncated` is there, true, when the file has more rows or columns than are shown."""

    path: str
    kind: Literal["csv"]
    header: list[str]
    rows: list[CsvRow]
    truncated: NotRequired[bool]


@with_config(STRICT)
class TextFile(TypedDict):
    """Any other file, as its lines of text, at most its first 5,000. `truncated` is there, true, when the file has more lines than are
    shown."""

    path: str
    kind: Literal["text"]
    lines: list[str]
    truncated: NotRequired[bool]


DayFile = TypeAliasType("DayFile", Annotated[CsvFile | TextFile, Field(discriminator="kind")])
"""One input file of a day, as a table with line numbers or as lines of text."""

INPUT_FILE = QueryField("path", "The file's path in the day's folder.")
ENDPOINTS = (Endpoint("GET", "/api/days/{day}/file", DayFile, query=(INPUT_FILE,)),)
