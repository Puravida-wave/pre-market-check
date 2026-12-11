"""The results of a cell of the matrix (GET /overview), as the result's dialog shows them: each item with the draft that carries it and its
blocker on the board, and the markets the cell's results stop. The server joins them, so the page joins nothing.

A draft carries the findings of its owner: runs/<day>/drafts/<owner>.md carries every item of a finding whose `owner` it is named after
(premarket/review/verify.py, rule 6). The item's own routing owner does not say it: an item no finding names is carried by no draft, even
when a
draft is written to its owner."""
from __future__ import annotations

import json
from typing import Any

from deciding_support import passed_cite_check, run_checks, write_draft, write_findings
from desk_support import PRACTICE, read
from fastapi.testclient import TestClient

from desk.core.context import DeskContext

OVERVIEW, BOARD = f"/api/overview?day={PRACTICE}", f"/api/board?day={PRACTICE}"
ELSEWHERE = "Treasury"            # an owner no item of the day has: a finding moved to it is carried by its draft alone


def cells_of(overview: dict[str, Any]) -> list[dict[str, Any]]:
    return [cell for row in overview["matrix"]["rows"] for cell in row["cells"]]


def first_blockers(board: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """{item: its blocker on the first market of the board that lists it}."""
    found: dict[str, dict[str, Any]] = {}
    for market in board["markets"]:
        for blocker in market["blockers"]:
            found.setdefault(blocker["item"], blocker)
    return found


def test_each_result_of_a_cell_names_the_draft_that_carries_it_its_blocker_and_the_markets_it_stops(client: TestClient,
                                                                                                       context: DeskContext) -> None:
    run_checks(context)
    write_findings(context.root)
    path = context.root / "runs" / PRACTICE / "findings.json"
    document = json.loads(path.read_text(encoding="utf-8"))
    shown = {item_id for cell in cells_of(read(client, OVERVIEW)) for item_id in cell["item_ids"]}
    moved = next(finding for finding in document["findings"] if set(finding["item_ids"]) & shown)
    kept_owner, moved["owner"] = moved["owner"], ELSEWHERE
    path.write_text(json.dumps(document), encoding="utf-8")
    evidence = json.loads((context.root / "runs" / PRACTICE / "evidence.json").read_text(encoding="utf-8"))
    owners = {item["owner"] for check in evidence["checks"] for item in check["items"] if item.get("owner")} | {ELSEWHERE}
    for owner in owners:                                   # a draft to every owner of the day, findings or none
        write_draft(context.root, f"{owner}.md")
    passed_cite_check(context.root)

    overview, board = read(client, OVERVIEW), read(client, BOARD)
    carried = {}
    for finding in document["findings"]:
        for item_id in finding["item_ids"]:
            carried.setdefault(item_id, f"{finding['owner']}.md")
    blockers = first_blockers(board)
    for cell in cells_of(overview):
        assert [item["item_id"] for item in cell["items"]] == cell["item_ids"]
        for item in cell["items"]:
            assert item["draft"] == carried.get(item["item_id"]), item["item_id"]
            assert item["blocker"] == blockers.get(item["item_id"]), item["item_id"]
        assert cell["stops"] == [market["mic"] for market in board["markets"]
                                 if any(blocker["blocks"] and blocker["item"] in cell["item_ids"] for blocker in market["blockers"])]
    results = [item for cell in cells_of(overview) for item in cell["items"]]
    assert any(item["draft"] == f"{ELSEWHERE}.md" for item in results)
    assert not any(item["draft"] == f"{kept_owner}.md" and item["item_id"] in moved["item_ids"] for item in results)
    assert any(item["draft"] is None for item in results), "an item no finding names is carried by no draft"
    assert any(cell["stops"] for cell in cells_of(overview)), "the practice morning has a result that stops a market"


def test_before_the_agents_wrote_anything_no_draft_carries_a_result(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    overview = read(client, OVERVIEW)
    assert all(item["draft"] is None for cell in cells_of(overview) for item in cell["items"])
    assert [cell["item_ids"] for cell in cells_of(overview)] == [[item["item_id"] for item in cell["items"]]
                                                                 for cell in cells_of(overview)]
