"""What holds for every endpoint of the App, whichever area it is in: the App serves exactly the contract's table of endpoints, in its
order, a read writes nothing (asked so that it reads what it serves, and answers it), its answers were recorded (tests/join/ holds the App
to them, with no folder of this machine in them), and the API document names it."""
from __future__ import annotations

import json
import re

import httpx
import pytest
from contract_support import TABLE
from deciding_support import ANALYST, change, save_the_desk
from desk_support import JSON, PRACTICE, changed_between, done, files_of
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from golden_support import recorded
from support import REPO_ROOT

from desk.api import api
from desk.core.context import DeskContext
from desk.openapi import document
from desk.settings import Settings

GETS = sorted(f"GET {route.path}" for route in api.routes if isinstance(route, APIRoute) and "GET" in route.methods)
PATH_PART = re.compile(r"\{\w+\}")
CONTRACT = REPO_ROOT / "docs" / "dashboard" / "contract.md"
CONTRACT_ROW = re.compile(r"^\| `(GET|POST|PUT) (/[^?`\s]*)", re.MULTILINE)      # a row of its table of endpoints: `GET /version?day=`
NDJSON = "application/x-ndjson; charset=utf-8"           # GET /logs/export: a file of JSON lines, one object a line
A_NOTE = "practice/a_note_to_read.md"                    # a file of the feedback folder the test puts there for GET /feedback/file
OPENS = {"GET /api/days/{day}/file": {"path": "borrow_check.csv"}, "GET /api/feedback/file": {"path": A_NOTE}}   # the file a read opens


def the_contracts_table() -> list[str]:
    """The rows of the contract's table of endpoints (docs/dashboard/contract.md, "Endpoints"), in its order, as the App names them."""
    return [f"{method} /api{path}" for method, path in CONTRACT_ROW.findall(CONTRACT.read_text(encoding="utf-8"))]


def served() -> list[str]:
    """The App's routes, in the order it serves them and the API document lists them."""
    return [f"{method} {route.path}" for route in api.routes if isinstance(route, APIRoute) for method in sorted(route.methods)]


def test_the_apps_reads_are_exactly_the_contracts_table_of_endpoints_in_its_order() -> None:
    table = the_contracts_table()
    assert [row for row in served() if row.startswith("GET ")] == [row for row in table if row.startswith("GET ")]
    assert served() == table                     # the changes too, so the API document lists every endpoint in the contract's order
    assert [row for row in table if row not in TABLE] == []          # each a row of the key table the join holds the answers to


def a_morning_with_a_run(client: TestClient, context: DeskContext) -> dict[str, str]:
    """What every read has to read: the checks run on the practice morning through the App, by a saved person, and a note in the feedback
    folder. The parts of an address a read is asked at: `{day}` the practice morning, `{id}` the process of that run."""
    save_the_desk(context.root)
    ran = done(change(client, context, "POST", "/api/checks", {"day": PRACTICE, "by": ANALYST}))
    note = context.root / "feedback" / A_NOTE
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text("# Seen\n\nThe broker answered late.\n", encoding="utf-8")
    return {"{day}": PRACTICE, "{id}": str(ran["process"])}


def documents_of(answer: httpx.Response) -> list[object]:
    """What a read answered, read as JSON: its one document, or each line of the log's export, a file of JSON lines."""
    if answer.headers["content-type"] == NDJSON:
        return [json.loads(line) for line in answer.text.splitlines()]
    assert answer.headers["content-type"] == JSON, answer.headers
    return [answer.json()]


@pytest.mark.parametrize("endpoint", GETS)
def test_a_read_writes_nothing(client: TestClient, context: DeskContext, settings: Settings, endpoint: str) -> None:
    """Each read is asked so that it reads what it serves, on a morning the checks ran on, and answers it: a read the App refused would
    write nothing whatever the read itself does."""
    parts = a_morning_with_a_run(client, context)
    before, given = files_of(context.root), files_of(settings.root)
    answer = client.get(PATH_PART.sub(lambda part: parts[part.group(0)], endpoint.split(" ", 1)[1]),
                        params={"day": PRACTICE, **OPENS.get(endpoint, {})})
    assert answer.status_code == 200, (endpoint, answer.text[:300])
    documents = documents_of(answer)
    assert documents, endpoint
    assert all(isinstance(document, dict) for document in documents), (endpoint, answer.text[:300])
    assert changed_between(before, files_of(context.root)) == []
    assert changed_between(given, files_of(settings.root)) == []


@pytest.mark.parametrize("endpoint", GETS)
def test_every_endpoint_was_held_to_its_recorded_answers(endpoint: str) -> None:
    assert recorded(endpoint), f"{endpoint} has no recorded answer to be held to"



def test_the_api_document_names_every_endpoint_and_only_the_apps_own_refusals(app: FastAPI) -> None:
    paths = document()["paths"]
    for endpoint in GETS:
        assert "get" in paths[endpoint.split(" ", 1)[1]], endpoint
    assert "422" not in str([operation["responses"] for path in paths.values() for operation in path.values()])
    assert app.openapi_url is None
