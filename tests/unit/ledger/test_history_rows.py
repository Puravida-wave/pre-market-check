"""The fingerprint of a row a check cited (premarket/ledger/rows.py): the sha256 of the row's text as the input file has it, so a person can
prove what a check saw by hashing the source. The lines it counts are the lines the engine cites (premarket/core/csvio.py), whatever the file's
line endings. Every file and sentence here is made up."""
from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

import history_support as made_up
import support  # noqa: F401 - the tests' own helpers put the repo on the path
from premarket.core import csvio
from premarket.ledger.rows import is_receipt_of, record_fingerprints

# One file with every way a line can end and a record can run: a byte order mark, Windows endings, a blank line, a quoted cell that runs
# over two lines, a quote inside a cell, a bare \r as an old Mac ends a line, and no ending after the last record.
NASTY = ("\ufeffName,Note,Amount\r\n"                  # line 1 (the byte order mark is not part of it)
         "Alpha,plain,1\r\n"                          # line 2
         "\r\n"                                       # line 3: no record, but a line
         'Beta,"a note that\r\nruns over two lines",2\r\n'      # lines 4 and 5: one record, which starts at line 4
         'Gamma,"has ""quotes"" in it",3\n'           # line 6
         "Delta,lone,4\r"                             # line 7
         "Epsilon,last, 5")                           # line 8: no ending
ROWS = {1: "Name,Note,Amount", 2: "Alpha,plain,1", 4: 'Beta,"a note that\r\nruns over two lines",2', 6: 'Gamma,"has ""quotes"" in it",3', 7: "Delta,lone,4",
        8: "Epsilon,last, 5"}


class TheFingerprintIsOfTheRowAsTheFileHasIt(unittest.TestCase):
    def test_each_row_is_the_sha256_of_its_text_without_its_line_ending(self):
        found = record_fingerprints(NASTY.encode("utf-8"), set(range(1, 12)))
        self.assertEqual(found, {line: made_up.sha_of(text) for line, text in ROWS.items()})

    def test_a_row_that_runs_over_two_lines_is_one_row_at_the_line_it_starts_on(self):
        found = record_fingerprints(NASTY.encode("utf-8"), {4, 5})
        self.assertEqual(found, {4: made_up.sha_of(ROWS[4])})           # line 5 is inside the row, not a row

    def test_a_blank_line_and_a_line_past_the_end_are_no_row(self):
        self.assertEqual(record_fingerprints(NASTY.encode("utf-8"), {3, 9, 500}), {})

    def test_only_the_rows_asked_for_are_given(self):
        self.assertEqual(record_fingerprints(NASTY.encode("utf-8"), {6}), {6: made_up.sha_of(ROWS[6])})
        self.assertEqual(record_fingerprints(NASTY.encode("utf-8"), set()), {})

    def test_the_lines_are_the_lines_the_engine_cites(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "nasty.csv"
            path.write_bytes(NASTY.encode("utf-8"))
            cited = {row.line for row in csvio.read_table(path)}
        self.assertEqual(cited, set(ROWS) - {1})
        self.assertEqual(set(record_fingerprints(NASTY.encode("utf-8"), set(range(2, 12)))), cited)

    def test_it_is_the_hash_a_person_gets_from_the_line_of_the_file(self):
        data = "id,qty\nA-1,100\nB-2,250\n".encode("utf-8")
        second_line = data.split(b"\n")[2].decode("utf-8")
        self.assertEqual(record_fingerprints(data, {3}), {3: made_up.sha_of(second_line)})

    def test_text_that_is_not_utf8_and_a_cell_too_long_for_the_reader_are_a_value_error_and_never_a_guess(self):
        with self.assertRaises(ValueError):
            record_fingerprints(b"a,b\n\xff\xfe,c\n", {2})
        with self.assertRaises(ValueError):
            record_fingerprints(b'a,b\n"' + b"x" * 200000 + b'",c\n', {2})


class TheReceiptSaysWhetherItIsTheFileTheRunRead(unittest.TestCase):
    DATA = b"id,qty\nA-1,100\n"

    def test_the_first_characters_of_the_sha256_are_the_receipt(self):
        self.assertTrue(is_receipt_of(self.DATA, made_up.receipt_of(self.DATA)))
        self.assertTrue(is_receipt_of(self.DATA, made_up.receipt_of(self.DATA).upper()))
        self.assertTrue(is_receipt_of(self.DATA, hashlib.sha256(self.DATA).hexdigest()))

    def test_another_file_is_not_the_one_the_receipt_is_of(self):
        self.assertFalse(is_receipt_of(self.DATA + b"B-2,250\n", made_up.receipt_of(self.DATA)))

    def test_a_receipt_that_is_missing_short_or_not_text_is_no_receipt(self):
        for receipt in (None, "", "ab", 12, ["x"], made_up.receipt_of(self.DATA)[:11]):
            with self.subTest(receipt=receipt):
                self.assertFalse(is_receipt_of(self.DATA, receipt))


if __name__ == "__main__":
    unittest.main()
