"""The records of a CSV (premarket/core/csvio.py): the one place that says where a record starts, which lines it covers and what text it is.
The engine's reader, the history's fingerprints and the app's cell edits all stand on it. Every file and sentence here is made up."""
from __future__ import annotations

import io
import unittest

import support
from premarket.core import csvio

# A byte order mark, Windows endings, a blank line, a quoted cell that runs over two lines, a bare \r as an old Mac ends a line, and no
# ending after the last record.
NASTY = ("\ufeffName,Note,Amount\r\n"                              # line 1 (the byte order mark is not part of it)
         "Alpha,plain,1\r\n"                                      # line 2
         "\r\n"                                                   # line 3: a line and no record
         'Beta,"a note that\r\nruns over two lines",2\r\n'        # lines 4 and 5: one record, which starts at line 4
         "Gamma,lone,3\r"                                         # line 6
         "Delta,last, 4")                                         # line 7: no ending


def shown(found):
    return [(record.start, record.end, record.cells, record.raw) for record in found]


def read(text):
    return shown(csvio.records(text.encode("utf-8")))


class ARecordIsTheLinesItCoversItsCellsAndItsText(unittest.TestCase):
    def test_each_record_with_the_lines_it_covers_its_cells_and_its_text_as_the_file_has_it(self):
        self.assertEqual(read(NASTY), [
            (1, 1, ["Name", "Note", "Amount"], "Name,Note,Amount\r\n"),
            (2, 2, ["Alpha", "plain", "1"], "Alpha,plain,1\r\n"),
            (4, 5, ["Beta", "a note that\r\nruns over two lines", "2"], 'Beta,"a note that\r\nruns over two lines",2\r\n'),
            (6, 6, ["Gamma", "lone", "3"], "Gamma,lone,3\r"),
            (7, 7, ["Delta", "last", " 4"], "Delta,last, 4"),
        ])

    def test_a_blank_line_is_a_line_and_no_record(self):
        self.assertEqual([start for start, _, _, _ in read("a,b\n\n\nc,d\n")], [1, 4])

    def test_a_byte_order_mark_is_not_part_of_the_first_line(self):
        self.assertEqual(read("\ufeffid,qty\n"), [(1, 1, ["id", "qty"], "id,qty\n")])

    def test_no_file_and_a_file_of_blank_lines_have_no_record(self):
        self.assertEqual(read(""), [])
        self.assertEqual(read("\n\r\n"), [])


class TheRecordsOfTextKeepTheBlankLines(unittest.TestCase):
    def test_every_record_of_the_lines_is_given_and_a_blank_line_has_no_cells(self):
        found = csvio.records_of(io.StringIO("a,b\n\n\"c\nd\",e\n", newline=""))
        self.assertEqual(shown(found), [(1, 1, ["a", "b"], "a,b\n"), (2, 2, [], "\n"), (3, 4, ["c\nd", "e"], '"c\nd",e\n')])

    def test_the_lines_are_taken_as_they_are_the_byte_order_mark_is_for_the_caller_to_deal_with(self):
        found = csvio.records_of(io.StringIO("\ufeffid\n", newline=""))
        self.assertEqual(shown(found), [(1, 1, ["\ufeffid"], "\ufeffid\n")])


class TheFileIsReadAsFarAsTheCallerGoes(unittest.TestCase):
    def test_a_caller_that_stops_never_reaches_text_further_on(self):
        data = b"a,b\nc,d\n" + b"e,f\n" * 50000 + b"\xff\xfe\n"          # not UTF-8, far past the records the caller wants
        records = csvio.records(data)
        self.assertEqual([next(records).start, next(records).start], [1, 2])
        with self.assertRaises(csvio.BadCell):                          # it is in the file: only a caller that goes on finds it
            for _ in records:
                pass


class TextThatIsNotACsvIsRefusedAndNeverGuessed(unittest.TestCase):
    TOO_LONG = b'a,b\n"' + b"x" * 200000 + b'",c\n'

    def test_text_that_is_not_utf8_is_a_bad_cell_in_words_and_a_value_error(self):
        with self.assertRaises(csvio.BadCell) as caught:
            list(csvio.records(b"a,b\n\xff\xfe,c\n"))
        self.assertEqual(str(caught.exception), "the text is not UTF-8")
        self.assertIsInstance(caught.exception, ValueError)

    def test_a_cell_too_long_for_the_reader_is_a_bad_cell_in_words(self):
        with self.assertRaises(csvio.BadCell) as caught:
            list(csvio.records(self.TOO_LONG))
        self.assertIn("the CSV reader says: field larger than field limit", str(caught.exception))
        with self.assertRaises(csvio.BadCell):
            list(csvio.records_of(io.StringIO(self.TOO_LONG.decode("utf-8"), newline="")))


class AFileIsATable(support.TempCase):
    def write(self, data):
        path = self.tmp / "t.csv"
        path.write_bytes(data)
        return path

    def test_the_header_is_the_first_record_with_its_cells_trimmed_and_the_rows_are_the_rest(self):
        table = csvio.read_table(self.write(b"\n id , qty \nA,1\n\nB\n"))
        self.assertEqual((table.header, [(row.line, row.raw) for row in table]),
                         (["id", "qty"], [(3, {"id": "A", "qty": "1"}), (5, {"id": "B", "qty": ""})]))
        self.assertEqual(csvio.column_names([" a", "b ", "c"]), ["a", "b", "c"])

    def test_a_file_that_is_not_utf8_could_not_be_read_and_says_which(self):
        with self.assertRaises(csvio.BadCell) as caught:
            csvio.read_table(self.write(b"a,b\n\xff\xfe,2\n"))
        self.assertEqual(str(caught.exception), "t.csv could not be read: the text is not UTF-8")

    def test_a_cell_too_long_for_the_reader_could_not_be_read_and_says_which(self):
        with self.assertRaises(csvio.BadCell) as caught:
            csvio.read_table(self.write(TextThatIsNotACsvIsRefusedAndNeverGuessed.TOO_LONG))
        self.assertTrue(str(caught.exception).startswith("t.csv could not be read: the CSV reader says: field larger than"), str(caught.exception))

    def test_a_file_with_no_record_is_empty(self):
        for data in (b"", b"\n\n"):
            with self.subTest(data=data), self.assertRaises(csvio.BadCell) as caught:
                csvio.read_table(self.write(data))
            self.assertEqual(str(caught.exception), "t.csv is empty (no header line)")


if __name__ == "__main__":
    unittest.main()
