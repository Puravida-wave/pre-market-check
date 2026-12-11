"""The history and GET /history keep and show no value of the client's files: the App's side of the leak that
tests/unit/ledger/test_history_canary.py
holds for the engine. A canary is planted in a bank row and an alert row of the practice day's files, in a copy of the repo; the checks run,
a person confirms an explanation of the item whose id holds it, and the history is read through the App. The canary is in no column of no
table of the history, in no byte of its file or of a sealed file, and in no answer of GET /history, on any page.

A row an older history holds (written before an item was kept as a fingerprint) holds the item's id as the file had it, in its source. It is
never rewritten, so the App's answer must not say it: the page says the file, as its line never said the item (history_words.py)."""
from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import history_support
import pytest
from deciding_support import ANALYST, explanation_digest, morning_to_decide, passed_cite_check, save_the_desk
from desk_support import PRACTICE, done
from premarket.ledger import history
from premarket.ledger import sources as history_sources
from premarket.sdk import Desk as EngineDesk
from processes_support import Desk, desk_of

from desk.settings import Settings

CANARY = "CANARY-acct-7781-41000"
BANK, ALERT = "UBS " + CANARY, "PositionReconciler_EU " + CANARY
EVIDENCE = "runs/practice/evidence.json"


def plant(root: Path) -> None:
    """The canary in the key cell of one bank row and one alert row of the practice day's inputs, in the copy."""
    for name, cell in (("borrow_check.csv", "UBS"), ("alerts_check.csv", "PositionReconciler_EU")):
        path = root / "inputs" / PRACTICE / name
        text = path.read_text(encoding="utf-8")
        assert text.count(cell) == 1, name
        path.write_text(text.replace(cell, f"{cell} {CANARY}"), encoding="utf-8")


@pytest.fixture
def desk(real_settings: Settings, own_repo: Path) -> Iterator[Desk]:
    """The App in real mode on a copy of the repo whose inputs hold the canary, with an analyst saved."""
    plant(own_repo)
    with desk_of(real_settings) as opened:
        save_the_desk(opened.root)
        yield opened


def pages(desk: Desk) -> list[dict[str, Any]]:
    """Every page of GET /history, as the App answers it."""
    first: dict[str, Any] = desk.read("/api/history?page=1")
    return [first] + [desk.read(f"/api/history?page={number}") for number in range(2, first["pages"] + 1)]


def confirmed_item(desk: Desk) -> str:
    """Run the checks, let the agent explain the item whose id holds the canary, and have a person confirm it: the item's id."""
    morning_to_decide(desk.app)
    item = next(item for item in EngineDesk(desk.root).items(PRACTICE, "missing_evidence") if CANARY in item.item_id)
    entry = {"item_id": item.item_id, "engine_state": item.state, "finding_id": "F-1", "explanation": "Not answered.", "citations": []}
    passed_cite_check(desk.root, PRACTICE, (entry,))
    done(desk.post("/api/explanations/decision", {"day": PRACTICE, "item_id": item.item_id, "decision": "confirmed", "by": ANALYST,
                                                  "note": "", "digest": explanation_digest(desk.app, item.item_id)}))
    return str(item.item_id)


def test_the_canary_is_in_no_table_no_file_of_the_history_and_no_page_of_the_answer(desk: Desk) -> None:
    item_id = confirmed_item(desk)
    assert CANARY in item_id
    answers = pages(desk)
    assert len(answers) > 1
    assert CANARY.lower() not in json.dumps(answers).lower()
    history.seal(desk.root)
    folder = history.history_folder(desk.root)
    assert history_support.found_in(folder, CANARY) == []
    counts = {table["table"]: table["rows"] for table in answers[0]["tables"]}
    assert counts["flags"] > 0
    assert counts["decisions"] == 1                      # the history does hold the item: the search is not empty-handed
    subjects = [json.loads(row.body)["subject"] for row in history_support.rows_in(folder) if row.table_name == "decisions"]
    assert subjects == [history_support.kept_id(item_id)]


def test_a_flag_is_said_by_the_file_it_comes_from_and_never_by_its_item(desk: Desk) -> None:
    desk.run_checks()
    history.sync(desk.root)
    flags = [row for answer in pages(desk) for row in answer["latest"] if row["table"] == "flags"]
    assert len(flags) > 1
    assert {row["source"] for row in flags} == {EVIDENCE}
    assert all(row["what"].startswith("check ") for row in flags)


def test_a_row_an_older_history_holds_with_the_item_as_the_file_had_it_is_said_by_its_file_only(desk: Desk) -> None:
    """Old rows are append-only and never rewritten: what they hold stays in the database, and the App does not say it."""
    desk.run_checks()
    history.sync(desk.root)
    old_id = f"3:{BANK}"
    old = {"day": PRACTICE, "run": "practice-20261104T074500Z", "check": "3", "check_name": "Borrow", "item_id": old_id,
           "state": "discrepancy", "owner": "Broker", "cites": [], "shape": 2}
    with history.open_store(history.history_folder(desk.root), create=False) as store, store.writing():
        store.append(history.link(store.tail(), "flags", f"practice-20261104T074500Z/{old_id}", "2026-11-04T08:00:00Z",
                                  f"{EVIDENCE}#{old_id}", history_sources.canonical(old), 0))
    newest = desk.read("/api/history?page=1")["latest"][0]
    assert (newest["table"], newest["source"], newest["what"].startswith("check 3 Borrow")) == ("flags", EVIDENCE, True)
    assert CANARY.lower() not in json.dumps(pages(desk)).lower()
    assert history_support.found_in(history.history_folder(desk.root), CANARY) != []      # still in the row, which is never rewritten


def test_the_source_of_a_row_that_is_not_a_flag_is_said_as_the_history_keeps_it(desk: Desk) -> None:
    desk.run_checks()
    history.sync(desk.root)
    sources = {row["table"]: row["source"] for answer in pages(desk) for row in answer["latest"]}
    assert sources["runs"] == "runs/practice/run.json"
    assert sources["read_receipts"].startswith("runs/practice/run.json#")
