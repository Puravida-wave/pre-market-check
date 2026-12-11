"""The contract's key table and its language, and where a recorded answer belongs: what the join (tests/join/), the golden answers and the
response models' tests share.

The table is app/contract/keys.json, so the page's tests read the same one, and the recorded answers are app/contract/real/*.json
(tests/capture/ writes them). The table's language:

    "*"                   any value: the contract names no keys inside
    {"a": ..., "b": ...}  an object with exactly these keys
    "a?"                  the key may be absent          "a|null"   the value may be null
    [shape]               a list of that shape           {"*": shape}   an object whose keys are data (a role's id)
    "=GET /api/board"     the shape of another row
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

CONTRACT = Path(__file__).resolve().parents[2] / "contract"      # app/contract
KEYS = CONTRACT / "keys.json"
RECORDED = CONTRACT / "real"
TABLE: dict[str, Any] = json.loads(KEYS.read_text(encoding="utf-8"))
REFUSAL, ANY = "a refusal", "*"
A_FILE_OF_A_DAY = re.compile(r"^/api/days/[^/]+/file$")
A_PROCESS = re.compile(r"^/api/processes/[^/]+$")

Shape = Any
"""A shape of the table: "*", a dict of written keys, a one-item list, or "=<another row>"."""


# ---- the table's language ----------------------------------------------------------------------------------------------------------
def split_key(written: str) -> tuple[str, bool, bool]:
    """(the key, it may be absent, it may be null) of a key as the table writes it: `unit?`, `sandbox|null`."""
    plain = written.removesuffix("|null")
    return plain.rstrip("?"), plain.endswith("?"), written.endswith("|null")


def is_another_row(shape: Shape) -> bool:
    """True for a row that says it has the shape of another row: "=GET /api/board"."""
    return isinstance(shape, str) and shape.startswith("=")


def shape_of(endpoint: str, table: dict[str, Any] | None = None) -> Shape:
    """The shape of an endpoint's answer. A row that says "=GET /api/board" has the shape of that row."""
    table = TABLE if table is None else table
    shape = table[endpoint]
    return table[shape[1:]] if is_another_row(shape) else shape


def every_key(shape: Shape) -> list[tuple[str, bool, bool]]:
    """(the key, it may be absent, it may be null) of every key a shape names, at any depth."""
    if isinstance(shape, list):
        return every_key(shape[0])
    if not isinstance(shape, dict):
        return []
    here = [split_key(written) for written in shape if written != ANY]
    return here + [key for inner in shape.values() for key in every_key(inner)]


def differences(shape: Shape, value: object, where: str) -> list[str]:
    """Every way a value is not the shape the contract names, one sentence each: a key that is missing, a key nobody named, a list
    or an object that is not one. [] when it is exactly the shape."""
    if shape == ANY:
        return []
    if isinstance(shape, list):
        if not isinstance(value, list):
            return [f"{where} is not a list, and the contract says it is one."]
        return [line for n, item in enumerate(value) for line in differences(shape[0], item, f"{where}[{n}]")]
    if not isinstance(value, dict):
        return [f"{where} is not an object with keys, and the contract names its keys."]
    if list(shape) == [ANY]:
        return [line for key, item in value.items() for line in differences(shape[ANY], item, f"{where}.{key}")]
    return key_differences(shape, value, where)


def key_differences(shape: dict[str, Shape], value: dict[str, Any], where: str) -> list[str]:
    """differences() for an object whose keys the contract names."""
    found: list[str] = []
    named = set()
    for written, inner in shape.items():
        key, may_be_absent, may_be_null = split_key(written)
        named.add(key)
        if key not in value:
            found += [] if may_be_absent else [f"{where} has no `{key}`, which the contract names."]
        elif not (value[key] is None and may_be_null):
            found += differences(inner, value[key], f"{where}.{key}")
    return found + [f"{where} has `{key}`, which the contract does not name." for key in value if key not in named]


# ---- where a recorded answer belongs ------------------------------------------------------------------------------------------------
def endpoint_of(method: str, path: str) -> str:
    """The row of the table a request belongs to: its method and its path, without the query, with `{day}` for the day and `{id}` for
    a process's id."""
    plain = path.split("?", 1)[0]
    if A_FILE_OF_A_DAY.match(plain):
        plain = "/api/days/{day}/file"
    elif A_PROCESS.match(plain):
        plain = "/api/processes/{id}"
    return f"{method} {plain}"


def shape_for(record: dict[str, Any]) -> Shape:
    """The shape the contract names for a recorded answer: the endpoint's own when the server said yes, a refusal's when it did not."""
    return TABLE[REFUSAL] if record["status"] >= 400 else shape_of(endpoint_of(record["method"], record["path"]))


def files_of(folder: Path) -> dict[str, bytes]:
    """{name: bytes} of the recorded files in a folder. {} when the folder is not there."""
    return {path.name: path.read_bytes() for path in sorted(folder.glob("*.json"))}


def records_of(folder: Path) -> dict[str, dict[str, Any]]:
    """{name without .json: the record} of the recorded files in a folder."""
    return {name.removesuffix(".json"): json.loads(raw.decode("utf-8")) for name, raw in files_of(folder).items()}
