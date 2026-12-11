"""How the App writes a JSON answer (desk/core/answers.py), and the one file it sends (GET /logs/export): as the engine's server writes
JSON, with every folder of this machine taken out of every text in it, the names of its fields too, before it is written. A Windows path
holds backslashes, which JSON writes doubled: an answer scrubbed after it was written held C:\\\\Users\\\\... where the scrubber looks for
C:\\Users\\..., and the folder went out whole."""
from __future__ import annotations

import json

import pytest
from desk_support import strings_in
from fastapi.testclient import TestClient
from logs_support import DESK, PRACTICE, a_desk_line, written
from premarket.practice.common import ApiError, Scrubber

from desk.core.answers import json_bytes, refusal_body
from desk.core.context import DeskContext

# (the repo folder as the system writes it, a file in it, and that file as an answer says it)
ROOTS = ((r"C:\Users\ana\premarket-agent", r"C:\Users\ana\premarket-agent\runs\practice\pack.json", r"runs\practice\pack.json"),
         ("/home/ana/premarket-agent", "/home/ana/premarket-agent/runs/practice/pack.json", "runs/practice/pack.json"))


@pytest.mark.parametrize(("root", "in_it", "said"), ROOTS, ids=["windows", "posix"])
def test_every_text_of_an_answer_is_said_without_the_folder_whatever_the_system_writes_in_a_path(root: str, in_it: str,
                                                                                                said: str) -> None:
    content = {"file": in_it, "lines": [f"could not read {in_it}", {"deeper": (in_it, 3)}], in_it: 1, "count": 2, "none": None}
    written = json_bytes(Scrubber(root), content).decode("utf-8")
    assert json.loads(written) == {"file": said, "lines": [f"could not read {said}", {"deeper": [said, 3]}], said: 1, "count": 2,
                                   "none": None}
    assert "premarket-agent" not in written


@pytest.mark.parametrize(("root", "in_it", "said"), ROOTS, ids=["windows", "posix"])
def test_a_refusal_that_names_a_file_names_it_without_the_folder(root: str, in_it: str, said: str) -> None:
    error = ApiError(409, "unreadable", f"{in_it} cannot be read. Nothing was recorded.")
    assert json.loads(refusal_body(Scrubber(root), error)) == {"error": {"code": "unreadable",
                                                                          "message": f"{said} cannot be read. Nothing was recorded."}}


@pytest.mark.parametrize("case", ROOTS, ids=["windows", "posix"])
def test_the_logs_export_names_a_file_without_the_folder_whatever_the_system_writes_in_a_path(
        client: TestClient, context: DeskContext, monkeypatch: pytest.MonkeyPatch, case: tuple[str, str, str]) -> None:
    root, in_it, said = case
    monkeypatch.setattr(context, "scrub", Scrubber(root))          # the App as it scrubs when it runs from that folder
    written(context.root, DESK, a_desk_line(kind="blocked", blocked=True,
                                            text=f"refused a note on London: {in_it} cannot be read. Nothing was recorded."))
    answer = client.get(f"/api/logs/export?day={PRACTICE}")
    assert answer.status_code == 200, answer.text[:300]
    texts = list(strings_in([json.loads(line) for line in answer.text.splitlines()]))
    assert any(said in text for text in texts), "the file the desk log names is in the export"
    assert not any(root in text for text in texts), [text for text in texts if root in text]
