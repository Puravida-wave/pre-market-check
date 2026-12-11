"""Every response model is its contract row, and fits every answer recorded for it.

The table is app/contract/keys.json (its language: tests/contract_support.py). A model names exactly the keys of its row at every depth and
forbids any other; a key the row says may be absent ("a?") is the model's only key that is not required; a value the row says may be null
("a|null") is nullable in the model. Then every answer recorded for the endpoint (app/contract/real/*.json) passes the model, strictly, and
every refusal recorded anywhere passes the refusal model. The check of a model against its row is tests/schemas_support.py `unlike`."""
from __future__ import annotations

import pytest
from contract_support import REFUSAL, TABLE, shape_of
from fastapi.routing import APIRoute
from pydantic import TypeAdapter
from schemas_support import RECORDS, answers_of, unlike

from desk.api import api
from desk.schemas.common import Refusal

MODELS = {f"GET {route.path}": route.response_model for route in api.routes
          if isinstance(route, APIRoute) and "GET" in route.methods and route.response_model is not None}


@pytest.mark.parametrize("endpoint", sorted(MODELS))
def test_the_model_is_its_contract_row(endpoint: str) -> None:
    schema = TypeAdapter(MODELS[endpoint]).json_schema(mode="serialization")
    assert unlike(shape_of(endpoint), schema, schema.get("$defs", {}), endpoint) == []


@pytest.mark.parametrize("endpoint", sorted(MODELS))
def test_every_recorded_answer_fits_the_model(endpoint: str) -> None:
    answers = answers_of(endpoint)
    assert answers, f"nothing was recorded for {endpoint}"
    model = TypeAdapter(MODELS[endpoint])
    for answer in answers:
        model.validate_python(answer)


def test_every_recorded_refusal_fits_the_refusal_model_and_its_row() -> None:
    refusals = [record["answer"] for record in RECORDS if record["status"] >= 400]
    assert refusals
    model = TypeAdapter(Refusal)
    for answer in refusals:
        model.validate_python(answer)
    schema = model.json_schema(mode="serialization")
    assert unlike(TABLE[REFUSAL], schema, schema.get("$defs", {}), REFUSAL) == []
