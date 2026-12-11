"""SAMPLE 4 of 6: an API route. Copy this file to test one endpoint of the desk App (app/backend/desk/api/).

The App is asked in-process, through FastAPI's TestClient, as a page of its own address asks it: nothing is bound to a port. The fixtures
are in tests/conftest.py and a test takes them by name:
  * `client` is a TestClient over the App in the sandbox: the App copies the repo once, and whatever a test does is done to that copy;
  * the helpers `done` and `refused` (tests/desk_support.py) assert the status and the shape of an answer for you and give back the JSON or
    the refusal's words, so a test never forgets to check that the answer worked.
A test of a route says three things: what the answer holds; what the route refuses, and how (the refusal is always
`{"error": {"code", "message"}}`); and, for a change, what the copy of the repo holds afterwards. This route only reads:
GET /api/days/{day}/file gives one input file of a day as a table.

Run only this file (from the repo root):
    cd app/backend && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:../.. python3 -m pytest -q -p no:cacheprovider \
        tests/samples/test_sample_route.py
"""
from __future__ import annotations

from desk_support import PRACTICE, done, refused
from fastapi.testclient import TestClient

FILE = "/api/days/{day}/file"
ALERTS = "alerts_check.csv"


def test_a_file_of_a_day_is_answered_as_a_table_and_each_row_says_its_line_in_the_file(client: TestClient) -> None:
    table = done(client.get(FILE.format(day=PRACTICE), params={"path": ALERTS}))
    assert table["kind"] == "csv"
    assert table["header"] == ["category", "level", "acknowledged", "alertObjectName", "timestamp"]
    assert table["rows"][0] == {"line": 2, "cells": ["Feed", "Critical", "False", "XLON_MD_Primary", "2026-11-04T07:42:18Z"]}


def test_a_file_the_day_does_not_have_is_refused_with_a_code_and_a_sentence_for_a_person(client: TestClient) -> None:
    said = refused(client.get(FILE.format(day=PRACTICE), params={"path": "nope.csv"}), 404, "file_not_found")
    assert said == "This day has no file with that name."


def test_a_path_that_leaves_the_day_is_refused_the_same_way_as_a_file_that_is_not_there(client: TestClient) -> None:
    refused(client.get(FILE.format(day=PRACTICE), params={"path": "../../config/thresholds.json"}), 404, "file_not_found")


def test_a_day_that_is_not_there_is_refused_before_any_file_is_looked_for(client: TestClient) -> None:
    said = refused(client.get(FILE.format(day="nope"), params={"path": ALERTS}), 404, "day_not_found")
    assert said == "There is no day called nope."
