"""`verify` and `seal`: a history that is whole says so, and every way of changing it, with the file in your hands, is found. The tampering
here is done the way a person with the file would do it: with the database's own tools and with a byte editor."""
from __future__ import annotations

import dataclasses
import json
import os
import re
import unittest

import history_support as made_up
from premarket.ledger import history
from premarket.ledger.history import HistoryError


class AnIntactHistory(made_up.MadeUpRepo):
    def test_a_history_nobody_touched_says_so_and_counts_its_rows(self):
        self.make_the_morning()
        self.sync()
        verdict = history.verify(self.root)
        self.assertEqual((verdict.rows, verdict.problems), (20, ()))
        self.assertEqual(verdict.sealed_rows, 0)

    def test_a_history_with_no_rows_is_intact_too(self):
        history.sync(self.root, now=made_up.NOW)
        self.assertEqual(history.verify(self.root).rows, 0)

    def test_no_history_at_all_is_not_a_history_to_check(self):
        with self.assertRaises(history.NoHistory):
            history.verify(self.root)


class ChangingTheDatabaseFile(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.sync()

    def first_problem(self):
        verdict = history.verify(self.root)
        self.assertNotEqual(verdict.problems, ())
        return verdict.problems[0]

    def row_number_of(self, table, ending):
        return next(row.seq for row in self.rows_of(table) if row.record_key.endswith(ending))

    def test_a_byte_edited_in_the_file_is_found_at_its_row(self):
        path = self.folder() / history.DATABASE
        data = path.read_bytes()
        marker = b'"state":"missing_evidence"'
        self.assertEqual(data.count(marker), 1)
        path.write_bytes(data.replace(marker, b'"state":"cleared_evidence"'))
        problem = self.first_problem()
        self.assertIn("Row %d" % self.row_number_of("flags", made_up.kept_id("3:UBS")), problem)
        self.assertIn("changed", problem)

    def test_a_dropped_trigger_and_a_changed_row_are_both_found(self):
        approval = self.rows_of("decisions")[0]
        self.sql("DROP TRIGGER history_refuses_update")
        self.sql("UPDATE history SET body = replace(body, 'approved', 'rejected') WHERE seq = ?", approval.seq)
        verdict = history.verify(self.root)
        text = "\n".join(verdict.problems)
        self.assertIn("history_refuses_update", text)
        self.assertIn("Row %d was changed" % approval.seq, text)

    def test_a_dropped_trigger_alone_is_found_though_no_row_changed(self):
        self.sql("DROP TRIGGER history_refuses_delete")
        verdict = history.verify(self.root)
        self.assertEqual(len(verdict.problems), 1)
        self.assertIn("history_refuses_delete", verdict.problems[0])
        self.assertEqual(verdict.rows, 20)

    def test_a_trigger_changed_so_that_it_refuses_nothing_is_found(self):
        self.sql("DROP TRIGGER history_refuses_update")
        self.sql("CREATE TRIGGER history_refuses_update BEFORE UPDATE ON history BEGIN SELECT 1; END")
        self.assertIn("history_refuses_update", self.first_problem())

    def test_a_trigger_added_by_someone_is_found(self):
        self.sql("CREATE TRIGGER quietly AFTER INSERT ON history BEGIN SELECT 1; END")
        self.assertIn("quietly", self.first_problem())

    def test_a_row_removed_from_the_middle_is_found(self):
        self.sql("DROP TRIGGER history_refuses_delete")
        self.sql("DELETE FROM history WHERE seq = 7")
        text = "\n".join(history.verify(self.root).problems)
        self.assertIn("after row 6 comes row 8", text)

    def test_a_row_swapped_for_another_with_its_fingerprint_worked_out_again_is_found_at_the_next_row(self):
        self.sql("DROP TRIGGER history_refuses_update")
        row = self.rows()[4]
        changed = dataclasses.replace(row, body='{"changed":true}')
        changed = dataclasses.replace(changed, hash=history.row_hash(changed))
        self.sql("UPDATE history SET body = ?, hash = ? WHERE seq = 5", changed.body, changed.hash)
        text = "\n".join(history.verify(self.root).problems)
        self.assertIn("Row 6", text)
        self.assertIn("does not follow row 5", text)

    def test_a_row_that_says_it_replaces_a_row_of_another_record_is_found(self):
        self.sql("DROP TRIGGER history_refuses_update")
        row = self.rows()[9]
        wrong = dataclasses.replace(row, replaces=2)
        wrong = dataclasses.replace(wrong, hash=history.row_hash(wrong))
        self.sql("UPDATE history SET replaces = 2, hash = ? WHERE seq = 10", wrong.hash)
        self.assertIn("Row 10 replaces row 2", "\n".join(history.verify(self.root).problems))

    def test_a_file_that_is_not_a_database_is_said_and_not_a_crash(self):
        (self.folder() / history.DATABASE).write_bytes(b"this is not a database file at all" * 200)
        verdict = history.verify(self.root)
        self.assertEqual(verdict.rows, 0)
        self.assertIn("not a history database", verdict.problems[0])

    def test_a_database_with_another_table_definition_is_found(self):
        self.sql("ALTER TABLE history ADD COLUMN extra TEXT")
        text = "\n".join(history.verify(self.root).problems)
        self.assertIn("table history", text)

    def test_a_sync_refuses_to_add_to_a_database_whose_triggers_were_dropped(self):
        self.sql("DROP TRIGGER history_refuses_delete")
        self.add_line("runs/desk.log.jsonl", made_up.DESK_LINES[0])
        with self.assertRaises(HistoryError) as refused:
            self.sync(made_up.LATER)
        self.assertIn("history verify", str(refused.exception))
        self.assertEqual(len(self.rows()), 20)


class Sealing(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.sync()

    def sealed_folder(self):
        return self.folder() / "sealed"

    def sealed_names(self):
        return sorted(path.name for path in self.sealed_folder().iterdir())

    def lines_of(self, name):
        return [json.loads(line) for line in (self.sealed_folder() / name).read_text(encoding="utf-8").splitlines()]

    def test_a_seal_writes_the_rows_so_far_to_a_new_file_named_for_the_first_and_last_row(self):
        sealed = history.seal(self.root, now=made_up.LATER)
        self.assertEqual((sealed.first, sealed.last, sealed.rows), (1, 20, 20))
        self.assertEqual(self.sealed_names(), ["0000000001-0000000020.jsonl"])
        lines = self.lines_of("0000000001-0000000020.jsonl")
        self.assertEqual(len(lines), 21)
        self.assertEqual(lines[:-1], [dataclasses.asdict(row) for row in self.rows()])

    def test_the_last_line_carries_the_chain_hash_of_the_last_row(self):
        history.seal(self.root, now=made_up.LATER)
        last = self.lines_of("0000000001-0000000020.jsonl")[-1]
        self.assertEqual(last, {"seal": {"first_seq": 1, "last_seq": 20, "rows": 20, "chain_hash": self.rows()[-1].hash,
                                         "sealed_at": "2026-11-04T09:00:00Z"}})

    def test_sealing_twice_adds_only_the_rows_added_since_and_never_rewrites_a_sealed_file(self):
        history.seal(self.root, now=made_up.NOW)
        first = self.sealed_folder() / "0000000001-0000000020.jsonl"
        kept = first.read_bytes()
        self.add_line("runs/desk.log.jsonl", dict(made_up.DESK_LINES[0], ts="2026-11-04T08:30:00Z"))
        self.add_line("runs/desk.log.jsonl", dict(made_up.DESK_LINES[0], ts="2026-11-04T08:31:00Z"))
        self.sync(made_up.LATER)
        second = history.seal(self.root, now=made_up.LATER)
        self.assertEqual((second.first, second.last, second.rows), (21, 22, 2))
        self.assertEqual(self.sealed_names(), ["0000000001-0000000020.jsonl", "0000000021-0000000022.jsonl"])
        self.assertEqual(first.read_bytes(), kept)
        rows = self.lines_of("0000000021-0000000022.jsonl")
        self.assertEqual([row["seq"] for row in rows[:-1]], [21, 22])
        self.assertEqual(rows[0]["prev_hash"], self.rows()[19].hash)       # the new file carries on from the old one's last row
        self.assertEqual(history.verify(self.root).sealed_rows, 22)

    def test_nothing_new_is_not_sealed_again(self):
        history.seal(self.root, now=made_up.NOW)
        again = history.seal(self.root, now=made_up.LATER)
        self.assertEqual((again.path, again.rows), (None, 0))
        self.assertEqual(self.sealed_names(), ["0000000001-0000000020.jsonl"])

    def test_a_sealed_file_that_is_already_there_is_never_overwritten(self):
        taken = self.sealed_folder() / "0000000001-0000000020.jsonl"
        self.sealed_folder().mkdir(parents=True)
        taken.write_text("someone else's file\n", encoding="utf-8")
        with self.assertRaises(HistoryError):
            history.seal(self.root, now=made_up.LATER)
        self.assertEqual(taken.read_text(encoding="utf-8"), "someone else's file\n")
        self.assertEqual(self.sealed_names(), ["0000000001-0000000020.jsonl"])

    def test_a_sealed_file_is_read_only(self):
        history.seal(self.root, now=made_up.NOW)
        mode = (self.sealed_folder() / "0000000001-0000000020.jsonl").stat().st_mode
        self.assertEqual(mode & 0o222, 0)

    def test_a_history_that_is_not_intact_is_not_sealed(self):
        self.sql("DROP TRIGGER history_refuses_delete")
        with self.assertRaises(HistoryError) as refused:
            history.seal(self.root, now=made_up.NOW)
        self.assertIn("not intact", str(refused.exception))
        self.assertFalse(self.sealed_folder().exists())


class VerifyingAgainstTheSealedFiles(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.sync()
        history.seal(self.root, now=made_up.NOW)
        self.sealed = self.folder() / "sealed" / "0000000001-0000000020.jsonl"

    def text(self):
        return "\n".join(history.verify(self.root).problems)

    def trigger_sql(self, name):
        return self.sql("SELECT sql FROM sqlite_master WHERE name = ?", name)[0][0]

    def test_a_sealed_history_is_intact_and_says_how_much_is_sealed(self):
        verdict = history.verify(self.root)
        self.assertEqual((verdict.rows, verdict.problems, verdict.sealed_rows, verdict.sealed_files), (20, (), 20, 1))

    def test_a_live_row_that_differs_from_its_sealed_copy_is_found_though_the_chain_was_worked_out_again(self):
        update = self.trigger_sql("history_refuses_update")
        self.sql("DROP TRIGGER history_refuses_update")
        previous = self.rows()[1].hash                                   # row 2 stays as it was; rows 3 to 20 are written again
        for row in self.rows()[2:]:
            body = '{"rewritten":true}' if row.seq == 3 else row.body
            fixed = dataclasses.replace(row, body=body, prev_hash=previous)
            fixed = dataclasses.replace(fixed, hash=history.row_hash(fixed))
            self.sql("UPDATE history SET body = ?, prev_hash = ?, hash = ? WHERE seq = ?", fixed.body, fixed.prev_hash, fixed.hash, row.seq)
            previous = fixed.hash
        self.sql(update)                                                 # and the trigger is put back, as it was
        text = self.text()
        self.assertIn("0000000001-0000000020.jsonl", text)
        self.assertIn("row 3", text)
        self.assertIn("differs", text)

    def test_a_row_changed_in_a_sealed_database_is_found_at_its_row_and_the_sealed_copy_says_so_too(self):
        row = next(row for row in self.rows_of("flags") if row.record_key.endswith(made_up.kept_id("3:UBS")))
        path = self.folder() / history.DATABASE
        data = path.read_bytes()
        marker = b'"state":"missing_evidence"'
        self.assertEqual(data.count(marker), 1)
        path.write_bytes(data.replace(marker, b'"state":"cleared_evidence"'))
        problems = history.verify(self.root).problems
        self.assertEqual(len(problems), 2, problems)
        self.assertIn("Row %d was changed" % row.seq, problems[0])
        self.assertIn("row %d differs from the row in the database" % row.seq, problems[1])
        self.assertNotIn("sealed files hold", " ".join(problems))        # the rows are all there: none is "missing" because one is bad

    def test_rows_removed_from_the_end_of_the_database_after_a_seal_are_found(self):
        delete = self.trigger_sql("history_refuses_delete")
        self.sql("DROP TRIGGER history_refuses_delete")
        self.sql("DELETE FROM history WHERE seq > 12")
        self.sql(delete)
        text = self.text()
        self.assertIn("12 rows", text)
        self.assertIn("sealed files hold 20", text)

    def test_a_sealed_file_that_was_changed_is_found(self):
        os.chmod(str(self.sealed), 0o644)
        data = self.sealed.read_text(encoding="utf-8")
        self.sealed.write_text(data.replace("Ana Silva", "Ana Smith", 1), encoding="utf-8")
        text = self.text()
        self.assertIn("0000000001-0000000020.jsonl", text)

    def test_a_sealed_file_that_is_gone_leaves_a_gap_that_is_found(self):
        self.add_line("runs/desk.log.jsonl", dict(made_up.DESK_LINES[0], ts="2026-11-04T08:30:00Z"))
        self.sync(made_up.LATER)
        history.seal(self.root, now=made_up.LATER)
        os.chmod(str(self.sealed), 0o644)
        self.sealed.unlink()
        self.assertIn("starts at row 21", self.text())

    def test_a_seal_whose_last_line_is_missing_is_found(self):
        os.chmod(str(self.sealed), 0o644)
        lines = self.sealed.read_text(encoding="utf-8").splitlines()
        self.sealed.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
        self.assertIn("no seal line", self.text())

    def test_a_database_that_is_gone_while_sealed_files_remain_is_found(self):
        (self.folder() / history.DATABASE).unlink()
        verdict = history.verify(self.root)
        self.assertEqual(verdict.rows, 0)
        self.assertIn("history.db", verdict.problems[0])
        self.assertIn("20", verdict.problems[0])

    def test_a_file_in_the_sealed_folder_that_is_no_seal_is_found(self):
        (self.folder() / "sealed" / "notes.txt").write_text("hello", encoding="utf-8")
        self.assertIn("notes.txt", self.text())

    def test_the_names_of_the_files_sort_in_the_order_they_are_loaded(self):
        self.assertTrue(re.fullmatch(r"\d{10}-\d{10}\.jsonl", self.sealed.name))


if __name__ == "__main__":
    unittest.main()
