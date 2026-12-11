"""The history read for a screen (premarket/ledger/history.py): how many rows each table holds, the newest rows first, and the one sentence for
what a check found. Everything here only reads: the database file, and the folder it is in, are as they were after each call."""
from __future__ import annotations

import os
import unittest

import history_support as made_up
from premarket.ledger import history
from premarket.ledger.history import Verdict

BROKEN = "Row 12 was changed after it was written: its fingerprint does not match what it holds."


class TheRowsOfEachTable(made_up.MadeUpRepo):
    def open(self):
        return history.open_store(self.folder(), create=False, read_only=True)

    def test_each_table_with_rows_says_how_many(self):
        self.make_the_morning()
        self.sync()
        with self.open() as store:
            self.assertEqual(store.counts(), made_up.ROWS_OF_THE_MORNING)

    def test_a_table_with_no_rows_is_not_in_the_count_and_is_never_a_zero_the_database_gave(self):
        self.make_the_morning()
        (self.root / "runs" / "skill_versions.jsonl").unlink()
        self.sync()
        expected = {table: rows for table, rows in made_up.ROWS_OF_THE_MORNING.items() if table != "skill_versions"}
        with self.open() as store:
            self.assertEqual(store.counts(), expected)

    def test_a_history_with_no_rows_counts_nothing(self):
        history.sync(self.root, now=made_up.NOW)
        with self.open() as store:
            self.assertEqual(store.counts(), {})


class TheNewestRows(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.sync()

    def newest(self, count, skip=0):
        with history.open_store(self.folder(), create=False, read_only=True) as store:
            return [row.seq for row in store.newest(count, skip)]

    def test_they_come_newest_first(self):
        self.assertEqual(self.newest(5), [20, 19, 18, 17, 16])

    def test_a_page_after_the_ones_skipped_runs_on_where_the_last_stopped(self):
        self.assertEqual(self.newest(5, 5), [15, 14, 13, 12, 11])

    def test_the_last_page_is_what_is_left(self):
        self.assertEqual(self.newest(5, 18), [2, 1])

    def test_past_the_end_is_nothing_and_so_is_a_count_of_none(self):
        self.assertEqual((self.newest(5, 20), self.newest(5, 99), self.newest(0)), ([], [], []))

    def test_they_are_the_rows_of_the_history_as_it_holds_them(self):
        with history.open_store(self.folder(), create=False, read_only=True) as store:
            every = list(store.rows())
            self.assertEqual(store.newest(20), list(reversed(every)))

    def test_a_count_or_a_skip_below_nought_is_refused_because_the_database_would_read_it_as_no_limit(self):
        with history.open_store(self.folder(), create=False, read_only=True) as store:
            for count, skip in ((-1, 0), (5, -1)):
                with self.assertRaises(ValueError):
                    store.newest(count, skip)


class ReadingChangesNothing(made_up.MadeUpRepo):
    def folder_as_it_is(self):
        """The file of the database as it is on disk and everything beside it: (name, bytes, the time it was last written)."""
        names = sorted(os.listdir(str(self.folder())))
        return [(name, (self.folder() / name).read_bytes(), os.stat(str(self.folder() / name)).st_mtime_ns) for name in names]

    def test_counting_and_reading_the_newest_leave_the_folder_exactly_as_it_was(self):
        self.make_the_morning()
        self.sync()
        before = self.folder_as_it_is()
        with history.open_store(self.folder(), create=False, read_only=True) as store:
            store.counts()
            store.newest(10, 3)
            history.check(store, self.folder())
        self.assertEqual(self.folder_as_it_is(), before)


class TheSentenceOfACheck(unittest.TestCase):
    def test_an_intact_history_says_how_many_rows_it_holds(self):
        self.assertEqual(history.verdict_sentence(Verdict(1085, ())), "History intact: 1085 rows.")

    def test_one_row_and_no_row_are_said_as_they_are(self):
        self.assertEqual([history.verdict_sentence(Verdict(rows, ())) for rows in (1, 0)],
                         ["History intact: 1 row.", "History intact: 0 rows."])

    def test_a_history_that_is_not_intact_says_the_first_thing_that_is_wrong_with_the_row_it_names(self):
        self.assertEqual(history.verdict_sentence(Verdict(11, (BROKEN,))), BROKEN)

    def test_more_than_one_problem_says_how_many_more_and_where_to_see_them(self):
        said = history.verdict_sentence(Verdict(11, (BROKEN, "The trigger history_refuses_update is missing.")))
        self.assertEqual(said, BROKEN + " Also found: 1 more problem. Run `python3 -m premarket history verify` for all of them.")
        said = history.verdict_sentence(Verdict(11, (BROKEN, "a", "b")))
        self.assertIn("Also found: 2 more problems.", said)


if __name__ == "__main__":
    unittest.main()
