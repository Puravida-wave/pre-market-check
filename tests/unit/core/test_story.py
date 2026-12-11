"""The story clock: what a person records shows the time of the story (07:46), and the record keeps the real UTC time as well."""
from __future__ import annotations

import json
import shutil
import unittest
from datetime import datetime, timezone

import support
from premarket.core import story
from premarket.core.settings import BORROW_LIMIT, change_setting, read_setting


class TheStoryClock(support.TempCase):
    def config(self):
        folder = self.tmp / "config"
        shutil.copytree(support.REPO_ROOT / "config", folder)
        return folder

    def test_the_story_says_the_time_of_each_thing_a_person_records(self):
        found = story.read_story(support.REPO_ROOT / "config")
        self.assertEqual(found["clock"], "07:45")
        self.assertEqual(found["moments"]["setting:borrow.min_approval_ratio"], "07:46")
        self.assertEqual(story.moment(support.REPO_ROOT / "config", "draft_decision"), "07:54")
        self.assertIsNone(story.moment(support.REPO_ROOT / "config", "no such moment"))

    def test_a_setting_keeps_the_real_time_and_shows_the_story_time(self):
        folder = self.config()
        real = datetime(2026, 12, 1, 10, 3, 9, tzinfo=timezone.utc)
        shown = change_setting(folder, BORROW_LIMIT, 0.85, "Ana Silva", "the room's number", now=real)
        self.assertEqual((shown["set_at"], shown["story_at"]), ("2026-12-01T10:03:09Z", "07:46"))
        again = read_setting(folder, BORROW_LIMIT)
        self.assertEqual((again["set_at"], again["story_at"], again["set_by"]), ("2026-12-01T10:03:09Z", "07:46", "Ana Silva"))
        self.assertEqual(json.loads((folder / "thresholds.json").read_text())["borrow"]["_story_at"], "07:46")

    def test_a_setting_nobody_has_set_has_no_story_time(self):
        self.assertNotIn("story_at", read_setting(self.config(), BORROW_LIMIT))

    def test_the_story_time_does_not_change_what_the_rules_read(self):
        # Who set a limit, when and the story time are notes: the fingerprint is of the values, so it holds the same in any state of
        # the repo.
        folder = self.config()
        thresholds = str(folder / "thresholds.json")
        change_setting(folder, BORROW_LIMIT, 0.85, "Ana Silva", now=datetime(2026, 12, 1, 10, 3, 9, tzinfo=timezone.utc))
        a = support.build_evidence("practice", support.INPUTS, thresholds)
        change_setting(folder, BORROW_LIMIT, 0.85, "Ben Okoye", "the same number again", now=datetime(2026, 12, 1, 11, 0, 0, tzinfo=timezone.utc))
        b = support.build_evidence("practice", support.INPUTS, thresholds)
        self.assertEqual(a["settings_fingerprint"], b["settings_fingerprint"])
        change_setting(folder, BORROW_LIMIT, 0.8, "Ben Okoye", "a new number")
        self.assertNotEqual(a["settings_fingerprint"], support.build_evidence("practice", support.INPUTS, thresholds)["settings_fingerprint"])

    def test_a_story_without_a_moment_leaves_the_setting_without_one(self):
        folder = self.config()
        (folder / "story.json").write_text(json.dumps({"clock": "07:45", "moments": {}}), encoding="utf-8")
        self.assertNotIn("story_at", change_setting(folder, BORROW_LIMIT, 0.85, "Ana Silva"))

    def test_the_cli_records_the_story_time_of_a_decision_next_to_the_real_one(self):
        runs = self.tmp / "runs"
        (runs / "practice" / "drafts").mkdir(parents=True)
        (runs / "practice" / "drafts" / "Broker.md").write_text("One line.\n", encoding="utf-8")
        support.passed_cite_check(runs, "practice", support.INPUTS)
        code, text = support.run_cli("approve", "practice", "Broker.md", "--by", "Ana Silva", "--reject", "--note", "no",
                                     "--inputs-dir", str(support.INPUTS), "--runs-dir", str(runs))
        self.assertEqual(code, 0, text)
        record = json.loads((runs / "practice" / "approvals.json").read_text())[0]
        self.assertEqual(record["story_at"], "07:54")
        self.assertRegex(record["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")


if __name__ == "__main__":
    unittest.main()
