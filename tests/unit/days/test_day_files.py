"""A day's file shown as a table (premarket/days/files.py), and how much of it. A small file must never become a huge answer: a table is
at most MAX_ROWS rows, at most MAX_COLUMNS columns and at most MAX_CELLS cells, and a table cut by any of the three says so
(`truncated`). A row is padded only to the width that is shown, never to the width the header has.

A file is read row by row: its rows are never all held at once (see ABigFileIsNeverHeldWhole).

The App's side of the same answer (GET /api/days/{day}/file) is app/backend/tests/test_day_file_size.py."""
from __future__ import annotations

import json
import shutil
import tempfile
import tracemalloc
import unittest
from pathlib import Path

from server_support import ServerCase

from premarket.days.files import MAX_CELLS, MAX_COLUMNS, MAX_FILE_BYTES, MAX_ROWS, DayFileRefused, count_lines, read_day_file
from premarket.days.names import trading_date

NAME = "table.csv"


# A file read for an answer is held three times over: its bytes (5 MB), its text (5 MB as ASCII) and the CSV reader's own copy of the text
# (4 bytes a character at most, 20 MB), and the answer is under 1 MB. That is about 31 MB, and 31 MB is what was measured. The bound is
# twice it, and far under the 850 MB that holding the Record of every row of a file that size took.
PEAK_BYTES = 64 * 1024 * 1024


def peak_of(call):
    """(what `call` returned, the most memory in bytes that Python held at once while it ran)."""
    tracemalloc.start()
    try:
        returned = call()
        return returned, tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def filled(head, row, size=MAX_FILE_BYTES):
    """The bytes of a CSV file that begins with `head` and is `row` over and over, as many times as keep it within `size`."""
    return head + row * ((size - len(head)) // len(row))


class ABigFileIsNeverHeldWhole(unittest.TestCase):
    """The biggest file the apps open (5 MB) of the shortest rows is millions of rows. What is shown of it is a few thousand, so what is
    held while it is read is the file and the answer: never a row more than the one being read."""

    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="premarket_big_"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)

    def test_a_file_of_two_and_a_half_million_one_cell_rows_is_shown_from_its_start_within_the_bound(self):
        (self.folder / NAME).write_bytes(filled(b"h\n", b"x\n"))
        shown, peak = peak_of(lambda: read_day_file(self.folder, NAME))
        self.assertEqual((len(shown["rows"]), shown["truncated"]), (MAX_ROWS, True))
        self.assertLess(peak, PEAK_BYTES)

    def test_a_text_of_over_a_million_short_lines_is_shown_from_its_start_within_the_bound(self):
        (self.folder / "notes.txt").write_bytes(filled(b"", b"ab\n"))
        shown, peak = peak_of(lambda: read_day_file(self.folder, "notes.txt"))
        self.assertEqual((len(shown["lines"]), shown["truncated"]), (MAX_ROWS, True))
        self.assertLess(peak, PEAK_BYTES)

    def test_a_file_that_the_csv_reader_cannot_read_far_past_what_is_shown_is_still_refused(self):
        (self.folder / NAME).write_bytes(filled(b"h\n", b"x\n", MAX_FILE_BYTES // 2) + b'"' + b"y" * 200000 + b'"\n')
        with self.assertRaises(DayFileRefused) as caught:
            read_day_file(self.folder, NAME)
        self.assertEqual(caught.exception.code, "not_text")

    def test_the_trading_date_of_a_day_is_found_without_holding_its_rows(self):
        (self.folder / "trading_hours.csv").write_bytes(filled(b"TradingDate\n", b"2026-11-04\n") + b"2026-11-05\n")
        found, peak = peak_of(lambda: trading_date(self.folder))
        self.assertEqual(found, "2026-11-05")
        self.assertLess(peak, PEAK_BYTES)


class Shown(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp(prefix="premarket_files_"))
        self.addCleanup(shutil.rmtree, str(self.folder), True)

    def table(self, header, rows):
        """The answer for a CSV file with this header (a list of names) and these rows (a list of lists of cells)."""
        lines = [",".join(header)] + [",".join(row) for row in rows]
        (self.folder / NAME).write_text("\n".join(lines) + "\n", encoding="utf-8")
        return read_day_file(self.folder, NAME)

    def test_a_table_the_page_can_show_whole_is_sent_whole_as_it_always_was(self):
        shown = self.table(["Bank", "Requested", "Approved"], [["UBS", "1"], ["Barclays", "2", "3"], ["Goldman", "4", "5", "extra"]])
        self.assertEqual(shown, {"path": NAME, "kind": "csv", "header": ["Bank", "Requested", "Approved"], "rows": [
            {"line": 2, "cells": ["UBS", "1", ""]},
            {"line": 3, "cells": ["Barclays", "2", "3"]},
            {"line": 4, "cells": ["Goldman", "4", "5", "extra"]}]})
        self.assertEqual(list(shown), ["path", "kind", "header", "rows"])

    def test_a_table_at_every_limit_is_whole(self):
        columns = ["c%d" % n for n in range(MAX_COLUMNS)]
        shown = self.table(columns, [["x"] * MAX_COLUMNS] * (MAX_CELLS // MAX_COLUMNS))
        self.assertEqual((len(shown["header"]), len(shown["rows"]), "truncated" in shown), (MAX_COLUMNS, MAX_CELLS // MAX_COLUMNS, False))

    def test_a_table_of_the_most_rows_at_the_widest_the_rows_allow_is_whole(self):
        width = MAX_CELLS // MAX_ROWS
        shown = self.table(["c%d" % n for n in range(width)], [["x"] * width] * MAX_ROWS)
        self.assertEqual((len(shown["rows"]), "truncated" in shown), (MAX_ROWS, False))

    def test_a_header_wider_than_the_limit_is_cut_and_says_so_with_every_row_still_shown(self):
        shown = self.table(["c%d" % n for n in range(MAX_COLUMNS + 1)], [["a", "b"], ["c"]])
        self.assertEqual((len(shown["header"]), shown["truncated"]), (MAX_COLUMNS, True))
        self.assertEqual([len(row["cells"]) for row in shown["rows"]], [MAX_COLUMNS, MAX_COLUMNS])
        self.assertEqual(shown["rows"][0]["cells"][:3], ["a", "b", ""])

    def test_a_row_wider_than_the_limit_is_cut_and_says_so(self):
        shown = self.table(["a", "b"], [["x"] * (MAX_COLUMNS + 5), ["y"]])
        self.assertEqual((len(shown["rows"][0]["cells"]), shown["truncated"]), (MAX_COLUMNS, True))
        self.assertEqual(shown["rows"][1]["cells"], ["y", ""])

    def test_a_row_longer_than_its_header_but_within_the_limit_keeps_its_cells(self):
        shown = self.table(["a", "b"], [["1", "2", "3", "4"]])
        self.assertEqual((shown["rows"][0]["cells"], "truncated" in shown), (["1", "2", "3", "4"], False))

    def test_a_table_with_more_cells_than_the_limit_shows_the_rows_that_fit_and_says_it_is_cut(self):
        width = MAX_CELLS // MAX_ROWS + 1
        shown = self.table(["c%d" % n for n in range(width)], [["x"] * width] * MAX_ROWS)
        self.assertEqual(shown["truncated"], True)
        self.assertEqual(len(shown["rows"]), MAX_CELLS // width)
        self.assertEqual([row["line"] for row in shown["rows"]][:2], [2, 3])
        self.assertLessEqual(sum(len(row["cells"]) for row in shown["rows"]), MAX_CELLS)

    def test_a_small_file_with_a_wide_header_and_many_one_cell_rows_is_not_a_huge_answer(self):
        """The file a person could not mean to open: a 2,000 column header and 5,000 rows of one cell is 21 KB, and was 30 MB of answer."""
        shown = self.table(["c%d" % n for n in range(2000)], [["x"]] * MAX_ROWS)
        cells = sum(len(row["cells"]) for row in shown["rows"])
        self.assertLessEqual((len(shown["header"]), cells), (MAX_COLUMNS, MAX_CELLS))
        self.assertTrue(shown["truncated"])
        self.assertLess(len(json.dumps(shown)), 2 * 1024 * 1024)

    def test_a_table_with_more_rows_than_the_limit_says_so_as_before(self):
        shown = self.table(["a", "b"], [["1", "2"]] * (MAX_ROWS + 1))
        self.assertEqual((len(shown["rows"]), shown["truncated"]), (MAX_ROWS, True))

    def test_a_table_with_no_rows_or_no_header(self):
        self.assertEqual(self.table(["a", "b"], []), {"path": NAME, "kind": "csv", "header": ["a", "b"], "rows": []})
        (self.folder / NAME).write_text("\n\n", encoding="utf-8")
        self.assertEqual(read_day_file(self.folder, NAME), {"path": NAME, "kind": "csv", "header": [], "rows": []})

    def test_the_lines_of_a_text_are_the_ones_str_splitlines_gives_whatever_ends_them_and_wherever_the_text_is_cut_to_read_them(self):
        endings = ["\n", "\r\n", "\r", "\x0b", "\x0c", "\u2028", "\x85"]
        for lines in (MAX_ROWS - 1, MAX_ROWS, MAX_ROWS + 1, 40000):
            for width in (0, 1, 7, 100):
                text = "".join("%s%s" % ("w" * width, endings[n % len(endings)]) for n in range(lines))
                (self.folder / "notes.txt").write_text(text, encoding="utf-8", newline="")
                shown = read_day_file(self.folder, "notes.txt")
                self.assertEqual(shown["lines"], text.splitlines()[:MAX_ROWS], (lines, width))
                self.assertEqual(shown.get("truncated", False), len(text.splitlines()) > MAX_ROWS, (lines, width))

    def test_the_lines_of_a_text_are_counted_as_str_splitlines_counts_them_wherever_the_text_is_cut_to_count_them(self):
        pieces = ["a", "", "bc", "\n", "\r\n", "\r", "\x0b", "\x0c", "\x1c", "\u2028", "\u2029", "\x85", "d e", "\n\n", "\r\r\n"]
        for seed in range(30):
            text = "".join(pieces[(seed * 7 + n * 5 + n * n) % len(pieces)] for n in range(60 + seed))
            for chunk in (1, 2, 3, 5, 8, 64, 10000):
                self.assertEqual(count_lines(text, chunk), len(text.splitlines()), (seed, chunk))
        self.assertEqual((count_lines(""), count_lines("one"), count_lines("one\n"), count_lines("\n")), (0, 1, 1, 1))

    def test_a_text_with_more_lines_than_the_limit_says_so_as_before(self):
        (self.folder / "notes.txt").write_text("".join("line %d\n" % n for n in range(MAX_ROWS + 1)), encoding="utf-8")
        shown = read_day_file(self.folder, "notes.txt")
        self.assertEqual((len(shown["lines"]), shown["truncated"]), (MAX_ROWS, True))
        (self.folder / "notes.txt").write_text("".join("line %d\n" % n for n in range(MAX_ROWS)), encoding="utf-8")
        self.assertNotIn("truncated", read_day_file(self.folder, "notes.txt"))


class Practice(ServerCase):
    """Practice's own page (GET /api/scenarios/<day>/file) sends the same table."""

    def test_a_small_file_with_a_wide_header_is_a_small_answer_and_says_it_is_cut(self):
        header = ",".join("c%d" % n for n in range(2000))
        (self.repo / "inputs" / "lab_day" / "wide.csv").write_text(header + "\n" + "x\n" * MAX_ROWS, encoding="utf-8")
        answer = self.get("/api/scenarios/lab_day/file?path=wide.csv")
        self.assertEqual(answer.status, 200, answer.text[:200])
        shown = answer.json
        self.assertEqual((len(shown["header"]), shown["truncated"]), (MAX_COLUMNS, True))
        self.assertLessEqual(sum(len(row["cells"]) for row in shown["rows"]), MAX_CELLS)
        self.assertLess(len(answer.raw), 2 * 1024 * 1024)

    def test_the_list_of_a_day_counts_the_rows_of_a_big_file_without_holding_them(self):
        (self.repo / "inputs" / "lab_day" / "big.csv").write_bytes(filled(b"a,b,c\n", b"1,2,3\n"))
        answer, peak = peak_of(lambda: self.get("/api/scenarios/lab_day/files"))
        big = next(entry for entry in answer.json["files"] if entry["path"] == "big.csv")
        self.assertEqual((big["rows"], big["columns"]), ((MAX_FILE_BYTES - 6) // 6, 3))
        self.assertLess(peak, PEAK_BYTES)

    def test_an_ordinary_file_is_sent_as_it_was_with_no_word_of_a_cut(self):
        shown = self.get("/api/scenarios/lab_day/file?path=borrow_check.csv").json
        self.assertEqual(sorted(shown), ["header", "kind", "path", "rows"])


if __name__ == "__main__":
    unittest.main()
