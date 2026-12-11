"""The contract's answers and bodies as types (desk/schemas), for every row of the contract's table, whichever area it is in.

Every row is declared in desk/schemas (`ENDPOINTS`) or served by a router, and a router answers with the declared model. Each answer model
is its row of app/contract/keys.json (tests/schemas_support.py `unlike`); every answer and every body recorded for the endpoint
(app/contract/real/*.json) fits its model strictly, with no key more or less, and is sent back exactly as it came; the App's own endpoints'
answers at the workshop's start state fit too (they are Python, not JSON: a tuple of the SDK's is checked here). The API document holds
every endpoint, the body of every change and every model by name."""
from __future__ import annotations

import inspect
import json
from typing import Any

import pytest
from contract_support import REFUSAL, TABLE, endpoint_of, shape_of
from desk_support import PRACTICE
from fastapi import Response
from fastapi.routing import APIRoute
from premarket.practice.common import ApiError
from pydantic import TypeAdapter
from schemas_support import RECORDS, answers_of, sent_back, unlike

from desk.api import api
from desk.core.context import DeskContext
from desk.openapi import document
from desk.schemas import ENDPOINTS
from desk.schemas.endpoints import Endpoint

DECLARED = {endpoint.name: endpoint for endpoint in ENDPOINTS}
ROUTED = {f"{method} {route.path}": route for route in api.routes if isinstance(route, APIRoute) for method in route.methods}
NEVER_SAID_YES = {"POST /api/sandbox/saved-run"}      # recorded only as refusals: a recorded copy holds no saved run
# What each GET asks of the App's endpoint at the workshop's start state, besides the day: a field of the query.
ASKED = {"GET /api/days/{day}/file": {"path": "borrow_check.csv"}}
NO_RUN_YET = {"GET /api/board", "GET /api/overview"}   # refused before the checks have run, as recorded
# GET /feedback/file opens only a file the folder's listing gave, and the start state's folder is not the one recorded: its recorded
# answers, one parsed JSON and one text, hold its model. GET /processes/{id} gives only a process this App started, and the start state
# has started none: its recorded answers (the checks, a stopped run of the agents) hold its model.
ASKED_ELSEWHERE = {"GET /api/feedback/file", "GET /api/processes/{id}"}
AT_THE_START = sorted(name for name in DECLARED if name.startswith("GET ") and name not in NO_RUN_YET | ASKED_ELSEWHERE)


def model_of(endpoint: Endpoint) -> TypeAdapter[Any]:
    return TypeAdapter(endpoint.answer)


def bodies_of(name: str) -> list[Any]:
    """Every body recorded for a change that was taken. A refused change's body may be wrong on purpose."""
    return [record["sent"] for record in RECORDS
            if record["status"] == 200 and "sent" in record and endpoint_of(record["method"], record["path"]) == name]


def test_every_row_of_the_contract_is_declared_or_served() -> None:
    rows = sorted(row for row in TABLE if row != REFUSAL)
    assert [row for row in rows if row not in DECLARED and row not in ROUTED] == []
    assert sorted(name for name in DECLARED if name not in TABLE) == []


def test_a_router_answers_with_the_declared_model() -> None:
    for name, route in ROUTED.items():
        if name in DECLARED:
            assert route.response_model is DECLARED[name].answer, name


@pytest.mark.parametrize("name", sorted(DECLARED))
def test_the_answer_model_is_its_contract_row(name: str) -> None:
    schema = model_of(DECLARED[name]).json_schema(mode="serialization")
    assert unlike(shape_of(name), schema, schema.get("$defs", {}), name) == []


@pytest.mark.parametrize("name", sorted(DECLARED))
def test_every_recorded_answer_fits_and_goes_back_as_it_came(name: str) -> None:
    answers = answers_of(name)
    assert bool(answers) is (name not in NEVER_SAID_YES), f"{name}: {len(answers)} answers recorded"
    model = model_of(DECLARED[name])
    for answer in answers:
        assert sent_back(model, answer) == answer


@pytest.mark.parametrize("name", sorted(name for name, endpoint in DECLARED.items() if endpoint.body is not None))
def test_every_recorded_body_fits_and_goes_back_as_it_came(name: str) -> None:
    model = TypeAdapter(DECLARED[name].body)
    for body in bodies_of(name):
        assert sent_back(model, body) == body


def test_a_get_takes_no_body_and_a_change_always_declares_one() -> None:
    for name, endpoint in DECLARED.items():
        assert (endpoint.body is None) is (endpoint.method == "GET"), name


def the_apps_answer(context: DeskContext, name: str) -> Any:  # noqa: ANN401 - a JSON value
    """The App's endpoint of a GET, called as its router calls it, for the day: Python values, before any JSON. The one answer that is a
    file to download comes as its text."""
    endpoint = ROUTED[name].endpoint
    day = {"day": PRACTICE} if "day" in inspect.signature(endpoint).parameters else {}
    answer = endpoint(context, **day, **ASKED.get(name, {}))
    return {"text": answer.body.decode("utf-8")} if isinstance(answer, Response) else answer


@pytest.mark.parametrize("name", AT_THE_START)
def test_the_apps_answer_at_the_start_fits(context: DeskContext, name: str) -> None:
    """At the workshop's start state the App's endpoint answers with what the model takes, a tuple of the SDK's included."""
    answer, model = the_apps_answer(context, name), model_of(DECLARED[name])
    lines = [json.loads(line) for line in answer["text"].splitlines()] if DECLARED[name].lines else [answer]
    assert lines, f"{name} answered no line, so nothing was checked"
    for line in lines:
        model.validate_python(line)


@pytest.mark.parametrize("name", sorted(NO_RUN_YET))
def test_before_the_checks_have_run_the_board_is_refused(context: DeskContext, name: str) -> None:
    with pytest.raises(ApiError) as refused:
        the_apps_answer(context, name)
    assert refused.value.code == "no_run"


def test_the_document_holds_every_endpoint_with_its_answer_and_the_body_of_every_change() -> None:
    found = document()
    paths, schemas = found["paths"], found["components"]["schemas"]
    for name, endpoint in DECLARED.items():
        operation = paths[endpoint.path][endpoint.method.lower()]
        answered = operation["responses"]["200"]["content"]
        assert list(answered) == [endpoint.media_type], name
        if endpoint.body is not None:
            body = operation["requestBody"]["content"]["application/json"]["schema"]
            assert body == {"$ref": f"#/components/schemas/{endpoint.body.__name__}"}, name
        else:
            assert "requestBody" not in operation, name
    for name in ("Overview", "Morning", "Pipeline", "PipelineFile", "DayFile", "CsvFile", "Feedback", "Logs", "Controls", "Agents",
                 "Scheduler", "Terminal", "KeptHistory", "Evals", "ChecksBody", "Schedule"):
        assert name in schemas, name
    assert "422" not in json.dumps([operation["responses"] for path in paths.values() for operation in path.values()])


def test_every_model_has_a_name_of_its_own() -> None:
    """Two models of one name are written by FastAPI under their module's long name, and one model that reads and writes differently
    twice (-Input, -Output): the frontend names its types by the short name, so neither may happen."""
    schemas = document()["components"]["schemas"]
    assert [name for name in schemas if "__" in name or name.endswith(("-Input", "-Output"))] == []
