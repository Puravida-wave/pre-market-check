"""The morning's models (desk/schemas/sdk.py, pipeline.py, day_file.py, tools.py) where the recordings do not reach: the SDK's tuples, the
words the engine never says, and the key of an input file that is there only when the file was cut. tests/join/test_schemas_endpoints.py
holds every model to its contract row and to every recorded answer."""
from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError
from schemas_support import sent

from desk.schemas.day_file import DayFile
from desk.schemas.pipeline import PipelineBlock
from desk.schemas.sdk import MorningFinding, MorningWaiting
from desk.schemas.tools import Scored

CSV = {"path": "borrow_check.csv", "kind": "csv", "header": ["mic", "status"], "rows": [{"line": 2, "cells": ["XLON", ""]}]}
FACT = {"text": "The feed is down.", "sources": ({"file": "alerts_check.csv", "line": 2},)}
FINDING = {"finding_id": "F-1", "title": "Feed down", "state": "discrepancy", "owner": "Platform Support", "blocking": True,
           "scope": "XLON", "observed": "down", "expected": "up", "facts": (FACT,), "guesses": (), "explanation": "",
           "next_action": "Look into it.", "recheck": "15 minutes", "item_ids": ("5:XLON_MD_Primary",)}


def test_the_sdks_tuples_are_taken_and_sent_as_lists() -> None:
    finding = sent(MorningFinding, FINDING)
    assert finding["facts"] == [{"text": "The feed is down.", "sources": [{"file": "alerts_check.csv", "line": 2}]}]
    assert finding["guesses"] == []
    assert finding["item_ids"] == ["5:XLON_MD_Primary"]


def test_a_text_is_not_a_list_of_texts() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(MorningWaiting).validate_python({"drafts": "Broker.md", "explanations": ()})


def test_a_cut_file_says_so_and_a_whole_one_has_no_such_key() -> None:
    assert sent(DayFile, CSV) == CSV
    assert sent(DayFile, dict(CSV, truncated=True)) == dict(CSV, truncated=True)


def test_an_input_file_is_a_table_or_lines_never_both() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(DayFile).validate_python(dict(CSV, kind="text"))
    with pytest.raises(ValidationError):
        TypeAdapter(DayFile).validate_python({"path": "notes.md", "kind": "pdf", "lines": []})


def test_a_number_is_sent_as_the_view_gave_it() -> None:
    assert sent(PipelineBlock, {"id": 1, "name": "Load", "steps": [1, 2], "message": "ok"})["id"] == 1


def test_an_answer_the_engine_never_gives_is_refused() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(Scored).validate_python({"ok": False, "report": "", "lines": []})
