"""What the tests of a person's changes share: the people the desk has saved, a morning with something to decide on, and a change sent
as the page sends one.

The data is made by the engine and by the helpers the repo's tests make it with (tests/support.py), by import:
the checks run as the App's own tool runs them (premarket.practice.child.cli), a person is saved by the engine's own writer
(premarket.core.people.save_person), and the findings, the drafts and the passed number check are the repo's test helpers'. Everything is
written
in the context's copy of the repo."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import support
from desk_support import DESK_LOG, PRACTICE, changed_between, desk_log, digest_of, files_of
from fastapi.testclient import TestClient
from premarket.core import people
from premarket.practice import child
from premarket.sdk import Desk

from desk.core.context import DeskContext

ANALYST, TRADER, ENGINEER = "Ana Ruiz", "Ola Trader", "Eli Engineer"
STRANGER = "Mallory Nobody"          # a person nobody saved
SAVED = ((ANALYST, "aomc_analyst"), (TRADER, "execution_trader"), (ENGINEER, "engineer"))
DRAFT = "Broker.md"
NOTHING_RECORDED = "Nothing was recorded"      # in every refusal of a change


def save_the_desk(root: Path) -> None:
    """An AOMC analyst, an execution trader and an engineer, each saved under their own name as they would save themselves."""
    for name, role in SAVED:
        people.save_person(root, name, role, True, name)


def run_checks(context: DeskContext, day: str = PRACTICE, at: str | None = None) -> None:
    """The engine's steps 1 to 6 for a day, run in the copy as the App's own tool runs them: at the time of day `at` (HH:MM, the
    engine's `--at`), or at the day's own time when None."""
    code, out, err = child.cli(context, "run", day, *(["--at", at] if at else []))
    assert code == 0, err or out


def write_draft(root: Path, name: str = DRAFT, text: str = "# To Broker\n\nOne line.\n", day: str = PRACTICE) -> Path:
    folder = root / "runs" / day / "drafts"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(text, encoding="utf-8")
    return folder / name


def passed_cite_check(root: Path, day: str = PRACTICE, explained: tuple[dict[str, Any], ...] = ()) -> None:
    """What a passing number check leaves for the files as they are now."""
    support.passed_cite_check(root / "runs", day, root / "inputs", root / "config", explained)


def write_findings(root: Path, day: str = PRACTICE) -> None:
    """The agents' findings, built from the day's evidence so that they pass every rule of the number check."""
    evidence = json.loads((root / "runs" / day / "evidence.json").read_text(encoding="utf-8"))
    (root / "runs" / day / "findings.json").write_text(json.dumps(support.clean_findings(evidence)), encoding="utf-8")


def morning_to_decide(context: DeskContext, day: str = PRACTICE, drafts: tuple[str, ...] = (DRAFT,)) -> None:
    """The checks have run, the agents' findings pass the number check and there are drafts: what a decision needs."""
    run_checks(context, day)
    write_findings(context.root, day)
    for name in drafts:
        write_draft(context.root, name, f"# To {Path(name).stem}\n\nOne line.\n", day)
    passed_cite_check(context.root, day)


def explained_by_the_agent(context: DeskContext, explanation: str = "It has not answered.", day: str = PRACTICE) -> dict[str, Any]:
    """A morning of `day` to decide on, with one item the agent explained, for a person to confirm or refuse: the entry of the number
    check."""
    morning_to_decide(context, day)
    item = Desk(context.root).items(day, "missing_evidence")[0]
    entry = {"item_id": item.item_id, "engine_state": item.state, "finding_id": "F-1", "explanation": explanation, "citations": []}
    passed_cite_check(context.root, day, (entry,))
    return entry


def explanation_digest(context: DeskContext, item_id: str) -> str:
    """The digest of an explanation as the server gives it to the page now (its seam's own fingerprint)."""
    return context.source.feedback.digests(PRACTICE)[item_id]


def draft_digest(context: DeskContext, name: str = DRAFT, day: str = PRACTICE) -> str:
    return digest_of(context.root / "runs" / day / "drafts" / name)


def change(client: TestClient, context: DeskContext, method: str, path: str, body: object) -> httpx.Response:
    """A change as the page sends it: JSON, with the launch's token."""
    return client.request(method, path, content=json.dumps(body).encode("utf-8"),
                          headers={"Content-Type": "application/json", "X-App-Token": context.token})


def lines_after(root: Path, before: int) -> list[dict[str, Any]]:
    """The lines the desk log took after its first `before` lines."""
    return desk_log(root)[before:]


def what_changed(root: Path, before: dict[str, bytes]) -> list[str]:
    """The files under the copy that are new, gone or different since `before` (files_of), the desk log left out: a refusal is a line
    on the desk log and nothing else, so for a refusal this is []."""
    return [path for path in changed_between(before, files_of(root)) if path != DESK_LOG]


def on_file(context: DeskContext, *parts: str) -> Any:  # noqa: ANN401 - a record as JSON
    """The JSON file at `parts` under the copy, or None when there is none."""
    path = context.root.joinpath(*parts)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def note_on(**changed: object) -> dict[str, Any]:
    """A note on London as the page sends one, by the analyst, with `changed` put over it."""
    about = {"kind": "market", "id": "XLON"}
    return dict({"day": PRACTICE, "about": about, "text": "Platform Support is on it.", "by": ANALYST}, **changed)
