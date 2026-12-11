"""The readers the app and the SDK share: what a run's files say, as plain values, and never an error for a file that is not there."""
from __future__ import annotations

import json
import unittest

import support
from premarket.core import atomic
from premarket.days import reading


class ReadingFiles(support.TempCase):
    def test_a_file_that_is_missing_or_not_what_it_should_be_reads_as_nothing(self):
        self.assertIsNone(reading.read_json(self.tmp / "nope.json"))
        self.assertIsNone(reading.read_text(self.tmp / "nope.md"))
        (self.tmp / "bad.json").write_text("{nope")
        (self.tmp / "evidence.json").write_text(json.dumps({"checks": "x"}))
        self.assertIsNone(reading.read_json(self.tmp / "bad.json"))
        self.assertIsNone(reading.read_evidence(self.tmp))
        (self.tmp / "evidence.json").write_text(json.dumps({"checks": []}))
        self.assertEqual(reading.read_evidence(self.tmp), {"checks": []})

    def test_a_json_file_is_read_in_one_place_and_the_app_reads_it_through_the_same_function(self):
        base = support.REPO_ROOT / "premarket"
        defined = sorted(path.relative_to(base).as_posix() for path in base.rglob("*.py")
                         if "\ndef read_json(" in path.read_text(encoding="utf-8"))
        self.assertEqual(defined, ["core/atomic.py"])
        self.assertIs(reading.read_json, atomic.read_json)

    def test_the_rows_of_an_evidence_sheet(self):
        evidence = support.evidence_for("sample_day")
        self.assertEqual([row["mic"] for row in reading.market_rows(evidence)], [m["mic"] for m in evidence["markets"]])
        checks = reading.check_rows(evidence)
        self.assertEqual([row["check_id"] for row in checks], [c["check_id"] for c in evidence["checks"]])
        self.assertEqual(sum(sum(row["counts"].values()) for row in checks), sum(len(c["items"]) for c in evidence["checks"]))

    def test_the_lines_of_a_scorecard_that_carry_a_score(self):
        text = "# Scorecard\nFound 4/5\nOutcome right 3 / 5\n  indented 1/1\n- a note 2/2\nno score here\n"
        self.assertEqual(reading.score_lines(text), [{"label": "Found", "got": 4, "of": 5}, {"label": "Outcome right", "got": 3, "of": 5}])
        self.assertEqual(reading.score_lines(None), [])


class WhatWaitsForAPerson(unittest.TestCase):
    """One filter for the app's queue, the SDK's value and `./pm review`'s count."""

    INFO = {"drafts": [{"name": "A.md", "state": "waiting"}, {"name": "B.md", "state": "changed"},
                       {"name": "C.md", "state": "approved"}, {"name": "D.md", "state": "rejected"}],
            "explained": [{"item_id": "3:UBS", "state": "waiting"}, {"item_id": "5:X", "state": "confirmed"},
                          {"item_id": "5:Y", "state": "refused"}]}

    def test_a_draft_waits_while_it_is_waiting_or_changed_after_a_decision(self):
        self.assertEqual([d["name"] for d in reading.drafts_to_decide(self.INFO)], ["A.md", "B.md"])

    def test_an_explanation_waits_until_it_is_confirmed_or_refused(self):
        self.assertEqual([e["item_id"] for e in reading.explanations_to_confirm(self.INFO)], ["3:UBS"])

    def test_the_count_the_command_line_prints_is_the_same_filter(self):
        self.assertEqual(reading.counts(self.INFO), {"drafts": 2, "to_confirm": 1})


if __name__ == "__main__":
    unittest.main()
