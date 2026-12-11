"""A scorecard names the run it scored, the run on record when `score` ran (runs/<day>/run.json's run_id), right under its title, so
whoever reads it later can tell whether it is of the run on record now without guessing by time. The line carries no score, so the
readers of the score's lines skip it."""
from __future__ import annotations

import argparse
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import support
from premarket.days import reading, score

DAY = "lab_day"
RUN_ID = "lab_day-20261211T075604Z"


def scorecard_of(folder: Path) -> str:
    """Score DAY with an empty folder of keys (nothing of evals/ is read), and give the scorecard it wrote."""
    args = argparse.Namespace(scenario=DAY, golden_dir=str(folder / "keys"), out=str(folder / "runs"), data_dir=str(folder / "inputs"),
                              config=str(support.REPO_ROOT / "config" / "thresholds.json"), phase="auto")
    with redirect_stdout(io.StringIO()):
        score.command_score(args)
    return (folder / "runs" / DAY / "scorecard.md").read_text(encoding="utf-8")


class TheScorecardNamesTheRunItScored(unittest.TestCase):
    def test_the_run_on_record_is_named_under_the_title_and_is_no_line_of_the_score(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "runs" / DAY).mkdir(parents=True)
            (Path(folder) / "runs" / DAY / "run.json").write_text(json.dumps({"run_id": RUN_ID}), encoding="utf-8")
            card = scorecard_of(Path(folder))
        self.assertEqual(card.splitlines()[:3], ["Scorecard: %s" % DAY, "Run scored: %s" % RUN_ID, ""])
        self.assertEqual(reading.scored_run(card), RUN_ID)
        self.assertEqual(reading.score_lines(card), [])

    def test_with_no_run_on_record_no_run_is_named(self):
        for record in (None, "not json", json.dumps({"run_id": ""}), json.dumps(["a list"])):
            with self.subTest(record=record), tempfile.TemporaryDirectory() as folder:
                (Path(folder) / "runs" / DAY).mkdir(parents=True)
                if record is not None:
                    (Path(folder) / "runs" / DAY / "run.json").write_text(record, encoding="utf-8")
                card = scorecard_of(Path(folder))
                self.assertEqual(card.splitlines()[:2], ["Scorecard: %s" % DAY, ""])
                self.assertIsNone(reading.scored_run(card))

    def test_a_scorecard_written_before_it_named_its_run_names_none(self):
        self.assertIsNone(reading.scored_run("Scorecard: worst_case\n\nEngine check states   18/18\n"))
        self.assertIsNone(reading.scored_run("Scorecard: worst_case\n\n  - Run scored: %s\n" % RUN_ID))


if __name__ == "__main__":
    unittest.main()
