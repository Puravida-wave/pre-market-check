"""Every day under inputs/ has an engine answer key, or is listed here as exempt with the reason. The practice key holds what a person has read."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

import make_golden
import support

GOLDEN = support.REPO_ROOT / "evals" / "golden"
# A day with no engine key, and why. A new folder under inputs/ needs a key (python3 tests/make_golden.py) or a line here.
EXEMPT = {
    "lab_day": "a fixture of the tests (tests/fixtures/lab_day), not a day the product ships: nothing scores it",
}


def key_of(day):
    return json.loads((GOLDEN / ("%s.engine.json" % day)).read_text(encoding="utf-8"))


class EveryDayHasAKey(unittest.TestCase):
    def test_every_folder_under_inputs_has_an_engine_key_or_is_exempt_with_a_reason(self):
        days = sorted(path.name for path in support.INPUTS.iterdir() if path.is_dir())
        keyed = sorted(path.name[:-len(".engine.json")] for path in GOLDEN.glob("*.engine.json"))
        self.assertEqual([day for day in days if day not in keyed and day not in EXEMPT], [], "a day with no engine key and no reason")
        for day, reason in EXEMPT.items():
            self.assertIn(day, days, "an exemption for a day that is gone: take it off the list")
            self.assertNotIn(day, keyed, "%s has a key now: take it off the exempt list" % day)
            self.assertGreater(len(reason), 20)

    def test_every_key_says_the_settings_it_is_scored_with(self):
        for path in sorted(GOLDEN.glob("*.engine.json")):
            with self.subTest(key=path.name):
                key = json.loads(path.read_text(encoding="utf-8"))
                self.assertIn("settings", key)
                self.assertIn("borrow.min_approval_ratio", key["settings"])

    def test_the_keys_are_what_make_golden_writes(self):
        for day in ("practice", "sample_day"):
            expected = make_golden.golden_practice() if day == "practice" else make_golden.golden_from_engine(day)
            self.assertEqual(key_of(day), expected, day)
        for day in support.SCENARIOS:
            self.assertEqual(key_of(day), make_golden.golden_for(day), day)


class ThePracticeKey(unittest.TestCase):
    """The outcomes of the practice morning at 07:45 with no borrow limit, as the chapters teach them (docs/learning-map.md)."""

    def test_it_is_scored_at_0745_with_the_borrow_limit_unset(self):
        key = key_of("practice")
        self.assertEqual(key["settings"], {"borrow.min_approval_ratio": None})
        self.assertNotIn("unbuilt", key)   # with no limit the engine with the rule and the engine without it agree

    def test_the_outcomes_a_person_has_read_against_the_files(self):
        items = key_of("practice")["item_states"]
        expected = {
            "3:UBS": "missing_evidence", "3:J.P. Morgan": "missing_evidence",   # no limit set, no verdict
            "3:Morgan Stanley": "completed", "3:Barclays": "completed",
            "5:XLON_MD_Primary": "discrepancy", "5:ENG-003": "not_yet_due", "10:ENG-003": "not_yet_due",
            "5:ALPHA_REV_02": "completed", "6b:RI-000781": "completed", "6b:RI-000782": "discrepancy", "6b:RI-000783": "known_explanation",
            "2:AAPL.OQ": "discrepancy", "2b:MT-0004514": "discrepancy", "11:XLON": "completed", "0:XLON": "completed",
        }
        for item_id, state in expected.items():
            self.assertEqual(items[item_id], state, item_id)

    def test_score_gives_full_marks_whatever_limit_the_desk_has_set_because_the_key_brings_its_own(self):
        key = key_of("practice")
        total = len(key["item_states"])
        for limit in (None, 0.85, 0.5):
            with self.subTest(live_limit=limit):
                folder = Path(tempfile.mkdtemp(prefix="premarket_score_"))
                self.addCleanup(shutil.rmtree, str(folder), True)
                code, text = support.run_cli("score", "practice", "--inputs-dir", str(support.INPUTS), "--runs-dir", str(folder),
                                             "--config", support.config_with({"borrow.min_approval_ratio": limit}))
                self.assertEqual(code, 0, text)
                self.assertIn("Engine item states    %d/%d" % (total, total), text)
                self.assertIn("Engine check states   %d/%d" % (len(key["check_states"]), len(key["check_states"])), text)

    def test_scoring_writes_the_scorecard_and_leaves_the_runs_evidence_alone(self):
        folder = Path(tempfile.mkdtemp(prefix="premarket_score_"))
        self.addCleanup(shutil.rmtree, str(folder), True)
        support.run_cli("score", "practice", "--inputs-dir", str(support.INPUTS), "--runs-dir", str(folder))
        self.assertEqual(sorted(path.name for path in (folder / "practice").iterdir()), ["scorecard.md"])


if __name__ == "__main__":
    unittest.main()
