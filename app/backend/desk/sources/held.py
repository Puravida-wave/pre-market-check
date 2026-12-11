"""The one rule for every file the App reads: what a file says is held against the model of what the App makes of it, where it is read.

A file that does not fit its model is a file that cannot be read (docs/dashboard/contract.md). The App never guesses what it meant, and
never answers 500 for it. A whole file (a result, a record) that does not fit is UnreadableError, named by its own name, so its part of
the answer is null with its sentence in `problems`. A line of a log that does not fit is damaged, exactly as a line that is not JSON is: it
is left out and counted (`Tail.damaged`), and the answer says how many.

The models are the response models in desk/schemas, strict and with no key to spare, so a row fits when it holds every key of the model,
each of its kind, and nothing else. A reader shapes the row as its answer gives it (the keys of the model, an amount as text) and holds
that: a key the file does not hold is `None` in the row, and the model says whether `None` is allowed there. A file the engine writes
whole and the App reads in part (the evidence sheet, the workflow, the number check's result: desk/schemas/engine_files.py) is held as
it is, against a model of the keys the App takes, each of its kind, which lets the engine's other keys be."""
from __future__ import annotations

from collections.abc import Collection, Sequence
from typing import Any, TypeVar

from pydantic import TypeAdapter, ValidationError

from desk.sources.unreadable import UnreadableError

MISFIT = "{} cannot be read as {}, so it is not shown."
ROW = TypeVar("ROW")


def keys_of(model: Any) -> tuple[str, ...]:  # noqa: ANN401 - a TypedDict class
    """The keys of a model, in its own order: the keys of the row a reader shapes, so a key is named once, in the model."""
    return tuple(model.__annotations__)


def shaped(keys: Sequence[str], record: dict[str, Any], optional: Collection[str] = ()) -> dict[str, Any]:
    """The row an answer gives for a record: the keys, each as the record holds it, a key the record lacks as None. A key in `optional` is
    one the model does not require (a time of the story, a note of the number check): it is left out when the record lacks it."""
    return {key: record.get(key) for key in keys if key in record or key not in optional}


def fits(model: TypeAdapter[Any], row: object) -> bool:
    """True when `row` is what the model says it is."""
    try:
        model.validate_python(row)
    except ValidationError:
        return False
    return True


def split(model: TypeAdapter[Any], rows: Sequence[ROW]) -> tuple[list[ROW], int]:
    """(the rows that fit the model, in their order, and how many did not)."""
    kept = [row for row in rows if fits(model, row)]
    return kept, len(rows) - len(kept)


def whole(model: TypeAdapter[Any], document: Any, name: str, what: str) -> Any:  # noqa: ANN401 - a JSON document, whatever it holds
    """`document` when it fits the model of `what` ("the judge's result"); UnreadableError, named by the file's own name, when it does
    not. A file that is not there is None, and stays None: it is no file, and no misfit."""
    if document is not None and not fits(model, document):
        raise UnreadableError(MISFIT.format(name, what))
    return document
