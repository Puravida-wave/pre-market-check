"""A file nested far deeper than JSON is ever written is not JSON: the file is unreadable, said in one sentence, never a 500. The agent
may write findings.json (and the pack and the drafts), so a file nested a thousand deep is a file the desk must meet. The engine's one
reader (premarket/core/atomic.py `read_json`) says None for it, and every screen that reads such a file answers as it answers for any file
that cannot be read.

tests/test_deep_json.py in the repo root's tests/ holds the engine's side (the readers of the engine and of Practice)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from deciding_support import run_checks
from desk_support import PRACTICE
from fastapi.testclient import TestClient
from premarket.core import atomic

from desk.core.context import DeskContext

DEPTH = 1000          # past the depth the json module reads: it raises RecursionError, not ValueError
SCREENS = (f"/api/morning?day={PRACTICE}", f"/api/board?day={PRACTICE}", f"/api/overview?day={PRACTICE}", f"/api/pipeline?day={PRACTICE}")


def nested(depth: int = DEPTH) -> str:
    return "[" * depth + "]" * depth


def test_the_engines_reader_says_none_for_a_file_nested_too_deep_to_read(tmp_path: Path) -> None:
    deep = tmp_path / "deep.json"
    deep.write_text(nested(), encoding="utf-8")
    assert atomic.read_json(deep) is None


def answered(client: TestClient, screen: str) -> tuple[int, Any]:
    """(the status, the answer without its `version`, which is the fingerprint of the files as they are) of a screen."""
    answer = client.get(screen)
    body = answer.json()
    body.pop("version", None)
    return answer.status_code, body


@pytest.mark.parametrize("screen", SCREENS)
def test_a_findings_file_nested_a_thousand_deep_is_answered_as_a_findings_file_that_is_not_json(
        client: TestClient, context: DeskContext, screen: str) -> None:
    run_checks(context)
    findings = context.root / "runs" / PRACTICE / "findings.json"
    findings.write_text("{", encoding="utf-8")
    broken = answered(client, screen)
    findings.write_text(nested(), encoding="utf-8")
    deep = answered(client, screen)
    assert broken[0] == 200, broken
    assert deep == broken
