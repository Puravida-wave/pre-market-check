"""The parts of GET /overview made from the items of the run's evidence sheet: the region an item is of, the count of each state, the matrix
of every check by region and the borrow of every bank.

A region is one the Region column of trading_hours.csv names, as the run's market rows carry it (`Market.region`). An item is of the regions
it names, and of the region of each market it names. Every state is the engine's, counted in the engine's order (premarket/core/states.py
`ALL_STATES`), and no state is ranked above another. An item of no region (a broker, a service, an alpha) is in no cell of the matrix.

Each item of a cell carries what the result's dialog shows of it (`Carriers`): the draft that carries it, its blocker on the board, and the
markets the cell's items stop. A draft carries the findings of its owner (runs/<day>/drafts/<owner>.md, as the number check reads it,
premarket/review/verify.py): an item is carried by the draft of the owner of a finding that names it, and by none when no finding names
it."""
from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from premarket.checks.check_03_borrow import APPROVED, REQUESTED
from premarket.checks.check_03_borrow import CHECK_ID as BORROW
from premarket.core.states import ALL_STATES
from premarket.review.board import borrow_row, listed

from desk.views.pieces import state_words

Row = dict[str, Any]


def regions_in_order(markets: Iterable[Row]) -> list[str]:
    """The regions the run's market rows name, in the order of trading_hours.csv, each once. A row with no region names none."""
    return list(dict.fromkeys(row["region"] for row in markets if isinstance(row.get("region"), str) and row["region"]))


def region_of_market(markets: Iterable[Row]) -> dict[str, str]:
    """{mic: its region} for each market row that names a region."""
    return {row["mic"]: row["region"] for row in markets if isinstance(row.get("region"), str) and row["region"]}


def regions_of(item: Row, region_of: dict[str, str]) -> set[str]:
    """The regions an item is of: the ones its ids name, and the region of each market its ids name."""
    ids = item.get("ids") if isinstance(item.get("ids"), dict) else {}
    named = {region for region in ids.get("region") or [] if isinstance(region, str)}
    return named | {region_of[mic] for mic in ids.get("market") or [] if mic in region_of}


def state_counts(items: Sequence[Row], every: bool = False) -> list[Row]:
    """[{"state", "count"}] in the engine's order: every state, with 0 for one no item has, when `every`; else only the states the items
    have."""
    counted = [{"state": state, "count": sum(1 for item in items if item.get("state") == state)} for state in ALL_STATES]
    return counted if every else [count for count in counted if count["count"]]


@dataclass(frozen=True)
class Carriers:
    """What the morning and the board say of each item: the draft that carries it (by name), its blocker (on the first market of the board
    that lists it), and each market with the items that stop it, in the board's order."""

    drafts: Mapping[str, str] = field(default_factory=dict)
    blockers: Mapping[str, Row] = field(default_factory=dict)
    stopped: Sequence[tuple[str, frozenset[str]]] = ()


def drafts_carrying(morning: Row) -> dict[str, str]:
    """{item id: the name of the draft that carries it}, from the SDK's morning: the draft of the owner of the first finding that names the
    item and has one."""
    named = {draft["owner"]: draft["name"] for draft in morning["drafts"]}
    carried: dict[str, str] = {}
    for finding in morning["findings"]:
        draft = named.get(finding["owner"])
        if draft is not None:
            carried.update((item_id, draft) for item_id in finding["item_ids"] if item_id not in carried)
    return carried


def carriers_of(morning: Row | None, board: Row | None) -> Carriers:
    """The Carriers of a day, from the SDK's morning (its findings and drafts, `morning` of GET /morning) and the board as GET /board
    answers it. A part not given carries nothing."""
    drafts = drafts_carrying(morning) if morning is not None else {}
    blockers: dict[str, Row] = {}
    stopped: list[tuple[str, frozenset[str]]] = []
    for market in board["markets"] if board is not None else ():
        for blocker in market["blockers"]:
            blockers.setdefault(blocker["item"], blocker)
        stopped.append((market["mic"], frozenset(blocker["item"] for blocker in market["blockers"] if blocker["blocks"])))
    return Carriers(drafts, blockers, stopped)


def cell_of(items: Sequence[Row], region: str, carriers: Carriers) -> Row:
    """One cell of the matrix: the states its items have, and the `observed` of the first item on the board, else of the first item; its
    items, each with the draft that carries it and its blocker; and the markets its items stop. A cell with no item has no counts and no
    line: the check has no row there."""
    shown = next((item for item in items if listed(item)), items[0]) if items else None
    ids = [item["item_id"] for item in items]
    return {"region": region, "counts": state_counts(items), "line": shown.get("observed") if shown is not None else None,
            "item_ids": ids,
            "items": [{"item_id": item_id, "draft": carriers.drafts.get(item_id), "blocker": carriers.blockers.get(item_id)}
                      for item_id in ids],
            "stops": [mic for mic, blocking in carriers.stopped if blocking.intersection(ids)]}


def totals_line(checks: Sequence[Row], regions: Sequence[str], items: dict[str, Row]) -> str:
    """One line over the matrix: how many checks, how many regions, and its results by state in the engine's words."""
    words = [f"{count['count']:d} {state_words(count['state'])}" for count in state_counts(list(items.values()))]
    return " · ".join([f"{len(checks):d} checks", f"{len(regions):d} regions", *([", ".join(words)] if words else [])])


def matrix_part(checks: Sequence[Row], regions: Sequence[str], region_of: dict[str, str], carriers: Carriers) -> Row:
    """Every check of the procedure in the engine's order, one cell for each region."""
    rows, shown = [], {}
    for check in checks:
        cells = []
        for region in regions:
            items = [item for item in check["items"] if region in regions_of(item, region_of)]
            shown.update((item["item_id"], item) for item in items)
            cells.append(cell_of(items, region, carriers))
        rows.append({"check": check["check_id"], "name": check.get("name"), "cells": cells})
    return {"totals": totals_line(checks, regions, shown), "regions": list(regions), "rows": rows}


def region_counts(items: Sequence[Row], region: str, region_of: dict[str, str]) -> list[Row]:
    """The count of each of the engine's states among a region's items, every state included."""
    return state_counts([item for item in items if region in regions_of(item, region_of)], every=True)


def cited_cells(item: Row) -> Row:
    """The cells of the row an item was judged on, as the file has them, or {} when it cites none."""
    cited = next((ref for ref in item.get("evidence") or [] if isinstance(ref, dict) and isinstance(ref.get("fields"), dict)), None)
    return cited["fields"] if cited is not None else {}


def bank_row(item: Row) -> Row:
    """One bank of the borrow check: the board's row for it, the amounts asked and approved as the file has them, and the share and limit
    the check read. A blank cell, and a share or a limit the check did not reach, is null: never 0."""
    cells, read = cited_cells(item), (item.get("rule") or {}).get("inputs") or {}
    return dict(borrow_row(item), requested=cells.get(REQUESTED) or None, approved=cells.get(APPROVED) or None,
                share=read.get("ratio"), limit=read.get("limit"))


def borrow_part(checks: Sequence[Row]) -> list[Row]:
    """Every bank of the borrow check in its order, completed ones too."""
    return [bank_row(item) for check in checks if check["check_id"] == BORROW for item in check["items"]]
