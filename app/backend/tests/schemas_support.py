"""What the response models' tests (tests/join/test_schemas*.py) share: every answer recorded under app/contract/real/, the answers recorded
for one endpoint, a value as the App sends it once its model has checked it, and the check that a model's JSON schema is its row of the
contract's table (app/contract/keys.json, in the language of tests/contract_support.py), one sentence for each way it is not."""
from __future__ import annotations

import json
from typing import Any

from contract_support import RECORDED, endpoint_of, split_key
from pydantic import TypeAdapter

from desk.schemas import ENDPOINTS

RECORDS = [json.loads(path.read_text(encoding="utf-8")) for path in sorted(RECORDED.glob("*.json"))]
LINES = {endpoint.name for endpoint in ENDPOINTS if endpoint.lines}     # answers of JSON lines: the model is the model of one line
Schema = dict[str, Any]


def answers_of(endpoint: str) -> list[Any]:
    """Every answer recorded for an endpoint when it said yes. An answer of JSON lines is recorded as the list of its lines, and each line
    is an answer of the model."""
    found = [record["answer"] for record in RECORDS
             if record["status"] == 200 and endpoint_of(record["method"], record["path"]) == endpoint]
    return [line for answer in found for line in answer] if endpoint in LINES else found


def sent_back(model: TypeAdapter[Any], value: Any) -> Any:  # noqa: ANN401 - a JSON value
    """The value as the App sends it, once the model has checked it."""
    return model.dump_python(model.validate_python(value), mode="json")


def sent(model: Any, value: Any) -> Any:  # noqa: ANN401 - a model's type and a JSON value
    """The value as the App sends it, once the model of this type has checked it."""
    return sent_back(TypeAdapter(model), value)


def resolved(schema: Schema, defs: Schema) -> Schema:
    """The schema a `$ref` points at, followed to the end; a schema with no `$ref` is itself."""
    while "$ref" in schema:
        schema = defs[schema["$ref"].rsplit("/", 1)[1]]
    return schema


def allows_null(schema: Schema, defs: Schema) -> bool:
    """True when the schema takes null: it is the null type, or null is one of its choices."""
    schema = resolved(schema, defs)
    return schema.get("type") == "null" or any(resolved(choice, defs).get("type") == "null" for choice in schema.get("anyOf", []))


def not_null(schema: Schema, defs: Schema) -> Schema:
    """The schema with its null choice taken away: its one other choice, or the schema itself when there is not exactly one."""
    schema = resolved(schema, defs)
    choices = [resolved(choice, defs) for choice in schema.get("anyOf", []) if resolved(choice, defs).get("type") != "null"]
    return choices[0] if len(choices) == 1 else schema


def unlike(shape: object, schema: Schema, defs: Schema, where: str) -> list[str]:
    """Every way a model's schema is not the table's shape, one sentence each."""
    if shape == "*":
        return []
    found = not_null(schema, defs)
    if isinstance(shape, list):
        return unlike(shape[0], found["items"], defs, f"{where}[]")
    assert isinstance(shape, dict)
    if list(shape) == ["*"]:
        return unlike(shape["*"], found["additionalProperties"], defs, f"{where}.*")
    named = {split_key(written)[0]: written for written in shape}
    properties, required = found.get("properties", {}), set(found.get("required", []))
    problems = [] if found.get("additionalProperties") is False else [f"{where} takes keys the table does not name"]
    if set(properties) != set(named):
        problems.append(f"{where}: the model names {sorted(properties)}, the table {sorted(named)}")
    for key, written in named.items():
        if key not in properties:
            continue
        _, may_be_absent, may_be_null = split_key(written)
        if may_be_absent == (key in required):
            problems.append(f"{where}.{key}: the table says it {'may' if may_be_absent else 'may not'} be absent")
        if may_be_null and not allows_null(properties[key], defs):
            problems.append(f"{where}.{key}: the table says it may be null")
        problems += unlike(shape[written], properties[key], defs, f"{where}.{key}")
    return problems
