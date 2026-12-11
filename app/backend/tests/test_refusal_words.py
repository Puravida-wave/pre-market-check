"""Every refusal the App's own layers give is written once: the words of a refusal only in desk/core/refusals.py, the refusals a change
documents only in desk/api/params.py (404 only for a change about a day), and the Day field's description only in desk/schemas/endpoints.py.
The refusals at the wall (a Host, an Origin, a token, a body, an address the App has nothing at) are Practice's, written once in
premarket/practice/wall.py, which both servers import: no module of desk writes one again.

A refusal of the engine or of a service (a person nobody saved, a draft that changed) is the service's own: this holds desk/core and
desk/api, the layers above the services."""
from __future__ import annotations

import ast
import re
from http import HTTPStatus
from pathlib import Path

from attacking_support import ABOUT_NO_DAY
from fastapi.routing import APIRoute
from support import REPO_ROOT

from desk.api import api
from desk.core.refusals import COUNTED_CODES
from desk.openapi import document
from desk.schemas.endpoints import DAY

DESK = Path(__file__).resolve().parents[1] / "desk"
PRACTICES_WALL = REPO_ROOT / "premarket" / "practice" / "wall.py"
A_VALUE_PUT_IN = re.compile(r"%[sdr]")
REFUSALS = DESK / "core" / "refusals.py"
PARAMS = DESK / "api" / "params.py"
ABOVE_THE_SERVICES = sorted([*(DESK / "core").glob("*.py"), *(DESK / "api").glob("*.py")])
DOCUMENTED = ("A_DAY", "A_CHANGE", "A_DAYS_CHANGE")


def made_refusals(path: Path) -> list[int]:
    """The lines of a module that make a refusal (`ApiError(...)`)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return [node.lineno for node in ast.walk(tree)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "ApiError"]


def named_at_the_top(path: Path) -> set[str]:
    """The names a module gives a value at its top level."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return {target.id for node in tree.body if isinstance(node, ast.Assign) for target in node.targets if isinstance(target, ast.Name)}


def words_of(node: ast.expr) -> str | None:
    """The words of a refusal as they are written, with `{}` for each value put in (an f-string's or a %-format's), or None when they are
    not written there."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(part.value if isinstance(part, ast.Constant) else "{}" for part in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        written = words_of(node.left)
        return None if written is None else A_VALUE_PUT_IN.sub("{}", written)
    return None


def refusals_written(path: Path) -> set[tuple[str, str]]:
    """(code, words) of each refusal a module writes: an `ApiError(status, code, words)` with both written in it."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
             and node.func.id == "ApiError" and len(node.args) == len(("status", "code", "words"))]
    return {(call.args[1].value, words) for call in calls for words in [words_of(call.args[2])]
            if isinstance(call.args[1], ast.Constant) and isinstance(call.args[1].value, str) and words is not None}


def test_the_walls_refusals_are_practices_and_no_module_of_desk_writes_one_again() -> None:
    walls = refusals_written(PRACTICES_WALL)
    assert set(COUNTED_CODES) <= {code for code, _ in walls}          # every refusal the App counts at the wall is the wall's own
    again = {path.relative_to(DESK).as_posix(): sorted(refusals_written(path) & walls) for path in sorted(DESK.rglob("*.py"))}
    assert {path: found for path, found in again.items() if found} == {}


def test_the_words_of_a_refusal_are_written_only_in_refusals_py() -> None:
    made = {path.relative_to(DESK).as_posix(): made_refusals(path) for path in ABOVE_THE_SERVICES if path != REFUSALS}
    assert {path: lines for path, lines in made.items() if lines} == {}
    assert made_refusals(REFUSALS)


def test_the_refusals_an_endpoint_documents_are_named_only_in_params_py() -> None:
    elsewhere = {path.name: sorted(named_at_the_top(path) & set(DOCUMENTED)) for path in ABOVE_THE_SERVICES if path != PARAMS}
    assert {name: found for name, found in elsewhere.items() if found} == {}
    assert set(DOCUMENTED) <= named_at_the_top(PARAMS)


def test_a_change_documents_404_exactly_when_it_is_about_a_day() -> None:
    changes = [(route.path, method) for route in api.routes if isinstance(route, APIRoute) for method in route.methods if method != "GET"]
    assert changes
    for path, method in changes:
        responses = document()["paths"][path][method.lower()]["responses"]
        assert (str(int(HTTPStatus.NOT_FOUND)) in responses) == (path not in ABOUT_NO_DAY), (method, path)


def test_the_day_field_says_what_the_contract_says_and_says_it_in_one_place() -> None:
    days = [parameter for path in document()["paths"].values() for operation in path.values()
            for parameter in operation.get("parameters", []) if parameter["in"] == "query" and parameter["name"] == "day"]
    assert days
    assert {parameter["description"] for parameter in days} == {DAY.description}
    assert DAY.description not in PARAMS.read_text(encoding="utf-8")
