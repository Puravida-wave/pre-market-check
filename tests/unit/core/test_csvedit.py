"""Changing a CSV and leaving every other byte as it was (premarket/core/csvedit.py). The rows are the records the engine reads
(premarket/core/csvio.py): the same lines, whatever the line endings. Every file and sentence here is made up."""
from __future__ import annotations

import unittest

import support
from premarket.core import csvedit, csvio

BOM_BYTES = b"\xef\xbb\xbf"
TEXT = ("Name,Note,Amount\r\n"                                      # line 1
        "Alpha,plain,1\r\n"                                         # line 2
        "\r\n"                                                      # line 3: a line and no row
        'Beta,"a note that\r\nruns over two lines",2\r\n'           # lines 4 and 5: one row, which starts at line 4
        "Gamma,lone,3\r"                                            # line 6
        "Delta,last, 4")                                            # line 7: no ending


class TheRowsAreTheRowsTheEngineReads(support.TempCase):
    def test_each_row_has_the_lines_it_covers_its_cells_and_its_text_and_a_blank_line_is_a_row_with_no_cells(self):
        self.assertEqual([(row.start, row.end, row.cells, row.raw) for row in csvedit.parse(TEXT)], [
            (1, 1, ["Name", "Note", "Amount"], "Name,Note,Amount\r\n"),
            (2, 2, ["Alpha", "plain", "1"], "Alpha,plain,1\r\n"),
            (3, 3, [], "\r\n"),
            (4, 5, ["Beta", "a note that\r\nruns over two lines", "2"], 'Beta,"a note that\r\nruns over two lines",2\r\n'),
            (6, 6, ["Gamma", "lone", "3"], "Gamma,lone,3\r"),
            (7, 7, ["Delta", "last", " 4"], "Delta,last, 4"),
        ])

    def test_the_data_rows_start_on_the_lines_the_engine_cites(self):
        path = self.tmp / "t.csv"
        path.write_bytes(TEXT.encode("utf-8"))
        header, rows = csvedit.table(csvedit.parse(TEXT))
        self.assertEqual(header, ["Name", "Note", "Amount"])
        self.assertEqual([row.start for row in rows], [row.line for row in csvio.read_table(path)])


class TheByteOrderMarkStaysWithTheFile(unittest.TestCase):
    def test_the_mark_is_the_one_character_and_the_text_goes_without_it_and_comes_back_with_it(self):
        self.assertEqual(csvedit.BOM.encode("utf-8"), BOM_BYTES)
        self.assertEqual(csvedit.decode(BOM_BYTES + b"a,b\n"), ("a,b\n", True))
        self.assertEqual(csvedit.decode(b"a,b\n"), ("a,b\n", False))
        self.assertEqual(csvedit.encode("a,b\n", True), BOM_BYTES + b"a,b\n")

    def test_a_changed_cell_leaves_the_mark_the_line_endings_and_every_other_cell_as_they_were(self):
        data = BOM_BYTES + b'name,a,b\r\n"x, y",1,2\r\nplain,3,4'
        changed, before = csvedit.set_cell(data, 3, "b", "9")
        self.assertEqual((changed, before), (BOM_BYTES + b'name,a,b\r\n"x, y",1,2\r\nplain,3,9', "4"))

    def test_a_header_that_carries_the_mark_in_its_text_is_read_without_it(self):
        header, _ = csvedit.table(csvedit.parse(csvedit.BOM + "name,a\n1,2\n"))
        self.assertEqual(header, ["name", "a"])


class AFileTheReaderCannotReadIsUnsafeToChange(unittest.TestCase):
    TOO_LONG = '"' + "x" * 200000 + '",b\n'

    def test_parse_refuses_it_in_a_sentence(self):
        with self.assertRaises(csvedit.Unsafe) as caught:
            csvedit.parse(self.TOO_LONG)
        self.assertEqual(str(caught.exception), "This file cannot be read as a CSV, so the app will not change it.")

    def test_a_change_to_it_is_refused_and_not_made(self):
        with self.assertRaises(csvedit.Unsafe):
            csvedit.set_cell(self.TOO_LONG.encode("utf-8"), 1, "b", "9")
        with self.assertRaises(csvedit.Unsafe):
            csvedit.set_cell(b"a,b\n\xff\xfe,2\n", 2, "b", "9")

    def test_a_value_too_long_for_the_reader_is_refused_before_it_is_written(self):
        with self.assertRaises(csvedit.Unsafe):
            csvedit.set_cell(b"a,b\n1,2\n", 2, "b", "x" * 200000)


if __name__ == "__main__":
    unittest.main()
