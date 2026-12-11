"""GET /history: the record kept for good, as the page shows it: whether it is intact, how many rows each of its twelve tables holds, its
newest rows 25 to a page with one plain line for each, and what is sealed. A part that cannot be read is null with its sentence in
`problems`, never an empty list or a 0 that looks like nothing."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.ledger.sources import ITEM_MARK, TABLES

from desk.views.history_words import what_of
from desk.views.pieces import Problems

if TYPE_CHECKING:
    from desk.sources import Source

PAGE_SIZE = 25
NOT_KNOWN = "The history holds %d rows in tables this program does not know, so the counts of the twelve do not add up to its rows."


class NoSuchPageError(Exception):
    """The page asked for is past the last one. `pages` is how many pages there are."""

    def __init__(self, pages: int) -> None:
        super().__init__(f"There are {pages:d} pages.")
        self.pages = pages


def pages_of(rows: int | None) -> int:
    """How many pages `rows` rows make: at least 1, so that a history with no row, or none that could be read, has its one page."""
    return max(1, (rows + PAGE_SIZE - 1) // PAGE_SIZE) if rows is not None else 1


def table_rows(counts: dict[str, int] | None, problems: Problems) -> list[dict[str, Any]] | None:
    """The twelve tables in the schema's order, each with its rows, a table with none at 0. A row in a table of none of the twelve is
    said."""
    if counts is None:
        return None
    unknown = sum(rows for table, rows in counts.items() if table not in TABLES)
    if unknown:
        problems.add("tables", NOT_KNOWN % unknown)
    return [{"table": table, "rows": counts.get(table, 0)} for table in TABLES]


def source_of(table: str, source: str) -> str:
    """Where a row came from, as the page says it. A flag's source ends in the item it is about (`runs/<day>/evidence.json#<item>`), and the
    page never says the item, as its line never does: a row written before the history kept an item as a fingerprint holds the item's id as
    the file has it, a value of the client's file, and is never rewritten. The page says the file, whichever row it is."""
    return source.partition(ITEM_MARK)[0] if table == "flags" else source


def latest_rows(source: Source, page: int) -> list[dict[str, Any]]:
    """The rows of one page, newest first, each with its line."""
    found = source.history.newest(PAGE_SIZE, (page - 1) * PAGE_SIZE)
    return [{"seq": row["seq"], "table": row["table"], "at": row["at"], "source": source_of(row["table"], row["source"]),
             "what": what_of(row["table"], row["fields"])} for row in found]


def history_answer(source: Source, page: int) -> dict[str, Any]:
    """The answer for one page. Raises NoSuchPageError for a page past the last. `rows` and `tables` come from one count, so they agree; the
    check that says whether the history is intact is a read of its own."""
    problems, reader = Problems(), source.history
    where = problems.take("where", reader.where)
    verdict = problems.take("intact", reader.verdict)
    counts = problems.take_for(("rows", "tables", "latest"), reader.counts)
    rows = sum(counts.values()) if counts is not None else None
    pages = pages_of(rows)
    if page > pages:
        raise NoSuchPageError(pages)
    latest = problems.take("latest", lambda: latest_rows(source, page)) if counts is not None else None
    return {"where": where, "intact": verdict["intact"] if verdict else None, "sentence": verdict["sentence"] if verdict else None,
            "rows": rows, "tables": table_rows(counts, problems), "latest": latest, "page": page, "pages": pages,
            "sealed": problems.take("sealed", reader.sealed), "problems": problems.list()}
