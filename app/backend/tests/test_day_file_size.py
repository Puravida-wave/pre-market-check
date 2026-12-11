"""GET /api/days/{day}/file never answers more than a person reads: a table has at most MAX_ROWS rows, MAX_COLUMNS columns and MAX_CELLS
cells (premarket/days/files.py, which Practice's file viewer uses too), and a table that was cut says so with `truncated`. A row is padded
to the columns shown, never to the header's width, so a small file with a wide header is a small answer. The rows and lines cut at 5,000
are in tests/test_morning.py; the engine's side of the same limits is tests/unit/days/test_day_files.py in the repo root's tests/."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from desk_support import done
from fastapi.testclient import TestClient
from premarket.days.files import MAX_CELLS, MAX_COLUMNS, MAX_ROWS

from desk.core.context import DeskContext

A_FILE = "/api/days/practice/file?path="
WIDE = "wide.csv"
MOST_BYTES = 2 * 1024 * 1024        # what a page of the most cells the limits allow comes to, with room to spare


def write_table(context: DeskContext, header_width: int, rows: list[str]) -> Path:
    """inputs/practice/wide.csv in the context's copy: a header of `header_width` names, then the rows as given."""
    path = context.root / "inputs" / "practice" / WIDE
    path.write_text(",".join(f"c{n}" for n in range(header_width)) + "\n" + "".join(f"{row}\n" for row in rows), encoding="utf-8")
    return path


def test_a_few_kilobytes_with_a_wide_header_and_thousands_of_short_rows_are_a_small_answer_that_says_it_is_cut(
        client: TestClient, context: DeskContext) -> None:
    """The file a person could not mean to open: 2,000 columns and 5,000 rows of one cell, 21 KB, which answered 30 MB."""
    path = write_table(context, 2000, ["x"] * MAX_ROWS)
    assert path.stat().st_size < 25 * 1024
    answer = client.get(A_FILE + WIDE)
    shown = done(answer)
    assert len(shown["header"]) == MAX_COLUMNS
    assert shown["truncated"] is True
    assert sum(len(row["cells"]) for row in shown["rows"]) <= MAX_CELLS
    assert all(len(row["cells"]) == MAX_COLUMNS for row in shown["rows"])
    assert len(answer.content) < MOST_BYTES


def test_a_header_one_column_past_the_limit_is_cut_with_every_row_still_shown(client: TestClient, context: DeskContext) -> None:
    write_table(context, MAX_COLUMNS + 1, ["a,b", "c"])
    shown = done(client.get(A_FILE + WIDE))
    assert (len(shown["header"]), shown["truncated"], len(shown["rows"])) == (MAX_COLUMNS, True, 2)


def test_a_table_with_more_cells_than_the_limit_shows_the_rows_that_fit_from_the_top(client: TestClient, context: DeskContext) -> None:
    width = MAX_CELLS // MAX_ROWS + 1
    write_table(context, width, ["x"] * MAX_ROWS)
    shown = done(client.get(A_FILE + WIDE))
    assert shown["truncated"] is True
    assert [row["line"] for row in shown["rows"]] == list(range(2, MAX_CELLS // width + 2))


def test_a_table_the_limits_hold_whole_is_sent_whole_with_no_truncated(client: TestClient, context: DeskContext) -> None:
    width = MAX_CELLS // MAX_ROWS
    write_table(context, width, ["x"] * MAX_ROWS)
    shown = done(client.get(A_FILE + WIDE))
    assert (len(shown["header"]), len(shown["rows"]), "truncated" in shown) == (width, MAX_ROWS, False)


def test_an_ordinary_file_is_sent_as_it_always_was(client: TestClient) -> None:
    shown = done(client.get(A_FILE + quote("borrow_check.csv", safe="")))
    assert sorted(shown) == ["header", "kind", "path", "rows"]
    assert all(len(row["cells"]) == len(shown["header"]) for row in shown["rows"])
