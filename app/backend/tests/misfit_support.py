"""What the tests of a file that does not fit its model share: the files a real morning leaves, each as the engine's own code writes it, and
the way a test spoils one.

The path check is made by the App's own tool over a guard log and a run of the agents; the judge's result and its marks beside a draft are
made by the engine's own judge, with the tests' stand-in for its model (tests/fake_judge.py, the "command" backend), so that a file a test
spoils is a file that fitted first. A person's marks on the drafts and a calibration are written as the engine's `judge label` and `judge
calibrate` write them, by hand, since they need a person and many drafts."""
from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import support
from deciding_support import (
    ANALYST,
    DRAFT,
    TRADER,
    change,
    draft_digest,
    explained_by_the_agent,
    explanation_digest,
    run_checks,
    save_the_desk,
    write_draft,
)
from desk_support import PRACTICE
from fastapi.testclient import TestClient
from httpx import Response
from logs_support import GUARD, RUNS, a_call, a_run, written

from desk.core.context import DeskContext

FAKE_JUDGE = Path(support.__file__).with_name("fake_judge.py")        # the judge's model, as the engine's own tests have it
BROKER = "Broker"
ABOUT_UBS = "# To Broker\n\nSubject: UBS\n\nUBS has not answered. `borrow_check.csv:5`\n"
LABELS = Path("evals") / "golden" / "judge_labels.json"
CALIBRATION = "judge_calibration.json"
Spoil = Callable[[dict[str, Any]], dict[str, Any]]
Mutate = Callable[[Any], None]            # a change to a document, made where it is
Screen = tuple[int, str | None, list[str], list[str]]
DAY = {"day": PRACTICE}


def path_asked(client: TestClient, context: DeskContext, *calls: dict[str, Any]) -> Response:
    """The checks ran, a run of the agents is on record with these calls of the guard's log, and a person asked for the path check: the
    answer of POST /tests/path, whatever it is."""
    save_the_desk(context.root)
    run_checks(context)
    written(context.root, GUARD, *calls)
    written(context.root, RUNS, a_run())
    return change(client, context, "POST", "/api/tests/path", {"day": PRACTICE, "by": ANALYST})


def path_checked(client: TestClient, context: DeskContext) -> Path:
    """The path check ran over the calls of a run, as the hook writes them: the file the engine wrote, `runs/practice/path.json`."""
    answer = path_asked(client, context, a_call(1, "python3 -m premarket run practice", tool="Bash", session_id="s-1"),
                        a_call(2, "runs/practice/evidence.json", session_id="s-1"))
    assert answer.status_code == 200, answer.text[:300]
    return context.root / "runs" / PRACTICE / "path.json"


def judged(context: DeskContext) -> Path:
    """The checks ran, the agents left a draft for the Broker, and the judge marked it: `runs/practice/judge.json`, with the marks beside
    the draft (`drafts/Broker.marks.json`), as `python3 -m premarket judge practice` writes them."""
    root = context.root
    run_checks(context)
    settings = json.loads((root / "config" / "judge.json").read_text(encoding="utf-8"))
    settings.update(backend="command", runs=1, workers=1, command=[sys.executable, str(FAKE_JUDGE), "--state", str(root / "judge-state")])
    (root / "config" / "judge.json").write_text(json.dumps(settings), encoding="utf-8")
    write_draft(root, f"{BROKER}.md", ABOUT_UBS)
    code, said = support.run_cli("judge", PRACTICE, "--runs-dir", str(root / "runs"), "--config", str(root / "config" / "thresholds.json"))
    assert code in (0, 1), said          # 1 is a draft that did not pass every question: a mark, not a failure
    return root / "runs" / PRACTICE / "judge.json"


def marked_by_a_person(root: Path) -> Path:
    """A person's marks on the Broker's draft, for every question of the rubric, in the judge's labels file: as `judge label` writes it."""
    rubric = json.loads((root / "evals" / "rubric.json").read_text(encoding="utf-8"))
    key = f"{PRACTICE}/{BROKER}.md@0123456789ab"
    rows = [{"draft_key": key, "criterion": criterion["id"], "label": "pass", "by": ANALYST, "at": "2026-11-23T09:00:00Z", "note": ""}
            for criterion in rubric["criteria"]]
    labels = {"drafts": {key: {"day": PRACTICE, "draft": f"{BROKER}.md", "sha256": "0" * 64, "text": ABOUT_UBS}}, "labels": rows}
    (root / LABELS).write_text(json.dumps(labels), encoding="utf-8")
    return root / LABELS


def calibrated(root: Path) -> Path:
    """What the last calibration measured, in `runs/judge_calibration.json`, as far as the App reads it."""
    criterion = {"id": "facts_cited", "catch_rate": 1.0, "pass_rate": 0.9, "kappa": 0.8, "agreement": 0.95,
                 "fail_labels": 3, "pass_labels": 5}
    record = {"status": "calibrated", "reason": "It agrees with the desk.", "labelled_drafts": 8, "overall_agreement": 0.95,
              "criteria": [criterion]}
    path = root / "runs" / CALIBRATION
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


def spoil(path: Path, spoiled: Spoil) -> None:
    """The JSON object in a file, changed by `spoiled`, written back."""
    document = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(spoiled(document)), encoding="utf-8")


def without(*keys: str) -> Spoil:
    """The object without these keys."""
    return lambda document: {key: value for key, value in document.items() if key not in keys}


def with_(**given: object) -> Spoil:
    """The object with these keys set."""
    return lambda document: {**document, **given}


def first_row(key: str, value: object) -> Mutate:
    """A spoil: the first row of a file that holds a list holds `value` under `key`."""
    def spoil(document: Any) -> None:  # noqa: ANN401 - a JSON document
        document[0][key] = value
    return spoil


def at_top(key: str, value: object) -> Mutate:
    """A spoil: the document, an object, holds `value` under `key`."""
    def spoil(document: Any) -> None:  # noqa: ANN401 - a JSON document
        document[key] = value
    return spoil


def a_morning_decided(client: TestClient, context: DeskContext) -> Path:
    """A morning on which a person confirmed what the agent explained, approved a draft, held a market and left a note on it, and a memory
    the desk approved: every record file as its writer writes it. The folder of the copy."""
    save_the_desk(context.root)
    entry = explained_by_the_agent(context)
    said = {"day": PRACTICE, "by": ANALYST}
    confirmed = change(client, context, "POST", "/api/explanations/decision", dict(
        said, item_id=entry["item_id"], decision="confirmed", note="Seen.", digest=explanation_digest(context, entry["item_id"])))
    approved = change(client, context, "POST", "/api/drafts/decision", dict(
        said, draft=DRAFT, decision="approved", note="Fine.", sha256=draft_digest(context)))
    market = next(found for found in client.get("/api/board", params=DAY).json()["markets"] if found["mic"] == "XLON")
    held = change(client, context, "POST", "/api/board/decision", dict(
        DAY, market="XLON", decision="hold", by=TRADER, digest=market["digest"]))
    noted = change(client, context, "POST", "/api/notes", dict(said, about={"kind": "market", "id": "XLON"}, text="Waiting."))
    assert [answer.status_code for answer in (confirmed, approved, held, noted)] == [200, 200, 200, 200]
    return context.root


def file_of(root: Path, name: str) -> Path:
    """The file the table of a test names, in the copy: the workflow at the root, the notes under feedback/, the memory under its folder,
    any other file of the day under runs/<day>/."""
    if name.startswith("notes/"):
        return root / "feedback" / name
    return root / name if name.startswith("memory/") or name == "workflow.json" else root / "runs" / PRACTICE / name


def screens(client: TestClient, names: tuple[str, ...]) -> dict[str, Screen]:
    """What each screen says: its status, the code of its refusal, the parts it has a problem with, and the parts that are null."""
    found: dict[str, Screen] = {}
    for name in names:
        answer = client.get(name, params=DAY)
        body = answer.json()
        refusal = body["error"]["code"] if answer.status_code != 200 else None
        found[name] = (answer.status_code, refusal, sorted(problem["part"] for problem in body.get("problems", [])),
                       sorted(key for key, value in body.items() if value is None))
    return found


def sentences_of(client: TestClient, names: tuple[str, ...]) -> list[str]:
    """Every sentence the screens say in `problems` or in a refusal."""
    said: list[str] = []
    for name in names:
        body = client.get(name, params=DAY).json()
        said += [problem["sentence"] for problem in body.get("problems", [])]
        said += [body["error"]["message"]] if "error" in body else []
    return said
