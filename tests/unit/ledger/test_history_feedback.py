"""What the history takes of feedback/: a receipt of each notes file (the file, how many notes it holds and its sha256) and nothing a note says.
The history folder is walled off from the agent as feedback/ is, but the text stays out until a person turns KEEP_FEEDBACK_TEXT on and rewrites
the receipt-only tests below: until then no text taken from feedback/ may be in the history: not in a row, not in the database file, not in a
sealed file. Every note and sentence here is made up."""
from __future__ import annotations

import hashlib
import json
import unittest
from unittest import mock

import history_support as made_up
import support
from premarket.ledger import history, sources as history_sources


class TheNotesOfTheDeskLeaveOnlyAReceipt(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.notes = self.root / "feedback" / "notes" / "practice.json"

    def test_the_history_holds_the_receipt_of_the_notes_file_and_nothing_of_what_it_says(self):
        self.sync()
        (row,) = self.rows_of("feedback_cases")
        self.assertEqual(json.loads(row.body), {"day": "practice", "kind": "note_file", "file": "feedback/notes/practice.json", "notes": 1,
                                                "sha256": hashlib.sha256(self.notes.read_bytes()).hexdigest()})
        self.assertEqual((row.record_key, row.source, row.replaces), ("feedback/notes/practice.json", "feedback/notes/practice.json", 0))

    def test_no_column_body_or_view_of_the_history_holds_a_note_or_what_it_is_about(self):
        self.write("feedback/proposals/2026-11-04-made-up.md", "A made-up proposal: Zurich is to be chased by the desk.\n")
        self.write_json("feedback/practice/case.json", {"example": False, "lesson": "A made-up case: the Zurich line was late."})
        self.sync()
        everything = json.dumps([[str(value) for value in row] for row in self.sql("SELECT * FROM history")])
        for table in made_up.TABLES:
            everything += json.dumps(self.sql("SELECT * FROM %s" % table))
        for forbidden in made_up.NOTE_ONLY + ("Zurich",):
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, everything)
                self.assertNotIn(forbidden.encode("ascii"), (self.folder() / history.DATABASE).read_bytes())

    def test_no_sealed_file_holds_it_and_verify_still_passes(self):
        self.sync()
        sealed = history.seal(self.root, now=made_up.NOW)
        text = sealed.path.read_text(encoding="ascii")
        for forbidden in made_up.NOTE_ONLY:
            with self.subTest(forbidden=forbidden):
                self.assertNotIn(forbidden, text)
        verdict = history.verify(self.root)
        self.assertEqual((verdict.problems, verdict.rows, verdict.sealed_rows), ((), 20, 20))

    def test_a_notes_file_that_changed_is_a_new_receipt_that_replaces_the_one_before(self):
        self.sync()
        self.write_json("feedback/notes/practice.json", [made_up.NOTE, dict(made_up.NOTE, id=2, text="Another made-up sentence.")])
        self.assertEqual(self.sync(made_up.LATER).added, {"feedback_cases": 1})
        first, second = self.rows_of("feedback_cases")
        self.assertEqual((second.replaces, json.loads(second.body)["notes"]), (first.seq, 2))
        self.assertNotEqual(json.loads(first.body)["sha256"], json.loads(second.body)["sha256"])
        self.assertNotIn("Another made-up sentence", second.body)
        self.assertEqual(self.sync(made_up.LATER).added, {})

    def test_a_file_of_no_notes_is_a_receipt_of_none(self):
        self.write_json("feedback/notes/practice.json", [])
        self.sync()
        self.assertEqual(json.loads(self.rows_of("feedback_cases")[0].body)["notes"], 0)

    def test_a_notes_file_that_cannot_be_read_is_said_and_never_taken_for_empty(self):
        self.notes.write_text("{not json", encoding="utf-8")
        result = self.sync()
        self.assertEqual(self.rows_of("feedback_cases"), [])
        self.assertEqual(len(result.problems), 1)
        self.assertIn("feedback/notes/practice.json", result.problems[0])
        self.assertNotIn("not json", result.problems[0])

    def test_the_one_switch_in_the_code_is_what_turns_the_text_on_later(self):
        self.assertIs(history_sources.KEEP_FEEDBACK_TEXT, False)                # as shipped: fail closed
        with mock.patch.object(history_sources, "KEEP_FEEDBACK_TEXT", True):
            self.sync()
        (note,) = self.bodies_of("feedback_cases")
        self.assertEqual((note["text"], note["by"], note["about"]), (made_up.NOTE_SENTENCE, made_up.NOTE_ONLY[1], {"kind": "item", "id": made_up.NOTE_ONLY[2]}))


class NothingElseTakesTextFromFeedback(made_up.MadeUpRepo):
    """The other sources are logs and records under runs/, config/ and memory/. They are read, with feedback/ full of made-up text, and none of
    that text is in the history."""

    def test_the_only_place_the_sources_open_feedback_is_the_notes_receipt(self):
        source = (support.REPO_ROOT / "premarket" / "ledger" / "sources.py").read_text(encoding="utf-8")
        self.assertEqual(source.count('"feedback"'), 1, "history/sources.py names feedback/ in one place only")

    def test_a_proposal_a_case_and_a_note_leave_nothing_of_their_text_in_any_table(self):
        self.make_the_morning()
        self.write("feedback/proposals/2026-11-04-made-up.md", "A made-up proposal about the Zurich line.\n")
        self.write_json("feedback/practice/case.json", {"example": False, "lesson": "The Zurich line was late."})
        self.sync()
        for row in self.rows():
            self.assertNotIn("Zurich", row.body)
            self.assertNotIn(made_up.NOTE_SENTENCE, row.body)


if __name__ == "__main__":
    unittest.main()
