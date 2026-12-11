"""What a person writes in the app: the answer keys."""
from __future__ import annotations

import json
import unittest

from server_support import ServerCase


class Handover(ServerCase):
    def test_writing_the_note_makes_the_file_and_it_says_what_engineering_must_add_to_each_step(self):
        self.assertFalse((self.repo / "runs" / "handover.md").exists())
        written = self.post("/api/handover").json
        self.assertTrue(written["ok"])
        text = written["text"]
        self.assertTrue(text.startswith("# Handover: "))
        self.assertIn("## What Engineering must add, step by step", text)
        self.assertNotRegex(text, r"Build-along|of 16|parts? built|Built here")
        self.assertEqual(written["path"], "runs/handover.md")
        self.assertEqual((self.repo / "runs" / "handover.md").read_text(encoding="utf-8"), text)
        self.assertNoMachinePaths(text, "the handover note")

    def test_the_note_on_record_is_read_without_writing_it_and_says_so_when_there_is_none(self):
        before = self.get("/api/handover")
        self.assertEqual((before.status, before.json), (200, {"ok": True, "written": False, "text": None, "path": "runs/handover.md"}))
        self.assertFalse((self.repo / "runs" / "handover.md").exists())           # reading writes nothing
        written = self.post("/api/handover").json
        self.assertEqual(sorted(written), ["ok", "path", "text", "written"])
        self.assertEqual(self.get("/api/handover").json, written)                 # the same shape and the same text
        note = self.repo / "runs" / "handover.md"
        note.write_text("# Handover: written from a terminal\n", encoding="utf-8")  # as `python3 -m premarket handover` leaves it
        stamp = note.stat().st_mtime_ns
        read = self.get("/api/handover").json
        self.assertEqual((read["written"], read["text"]), (True, "# Handover: written from a terminal\n"))
        self.assertEqual(note.stat().st_mtime_ns, stamp)

    def test_writing_the_note_is_one_line_of_the_engine_in_the_feed_and_reading_it_is_none(self):
        before = self.get("/api/activity").json["next"]
        self.get("/api/handover")
        self.assertEqual(self.get("/api/activity").json["next"], before)
        self.post("/api/handover")
        events = self.get("/api/activity?after=%d" % before).json["events"]
        self.assertEqual([(event["source"], event["actor"], event["kind"], event["text"]) for event in events],
                         [("engine", "engine", "command", "wrote the handover note (runs/handover.md)")])
        self.assertNotIn("run", events[0])                                        # it is the app's own doing, not the agents' run

    def test_the_note_counts_the_scorecards_it_finds(self):
        self.run_day("worst_case")
        self.post("/api/runs/worst_case/score")
        self.assertIn("**worst_case**", self.post("/api/handover").json["text"])


class AnswerKey(ServerCase):
    KEY = {"expected_findings": [{"name": "UBS borrow response missing", "item_ids_any": ["3:UBS"], "state": "missing_evidence",
                                  "owner_contains": "Broker", "blocking": False, "must_link": ["5:BorrowRunner_UBS"]}],
           "expected_reviews": [{"item_id": "6b:RI-000781", "verdict": "matches"}]}

    def test_a_day_without_a_key_says_so(self):
        answer = self.get("/api/answer-key/lab_day")
        self.assertEqual((answer.status, answer.error["code"]), (404, "no_answer_key"))
        self.assertEqual(self.get("/api/answer-key/nope").status, 404)

    def test_a_person_writes_the_key_and_reads_it_back(self):
        answer = self.put("/api/answer-key/lab_day", dict(self.KEY, by="Ana Silva"))
        self.assertEqual(answer.json["expected_findings"], self.KEY["expected_findings"])
        path = self.repo / "evals/golden/lab_day.agent.json"
        written = json.loads(path.read_text()).pop("_written")
        self.assertEqual((written["by"], written["story_at"]), ("Ana Silva", "07:50"))   # the real UTC time is kept as well
        self.assertRegex(written["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual({key: value for key, value in json.loads(path.read_text()).items() if key != "_written"}, self.KEY)
        self.assertEqual(self.get("/api/answer-key/lab_day").json, dict(self.KEY, written=written))
        self.run_day()
        self.write_findings()
        score = self.post("/api/runs/lab_day/score").json
        self.assertIn({"label": "Findings covered", "got": 1, "of": 1}, score["lines"])   # the plain finding for 3:UBS covers it
        self.assertIn({"label": "Owners right", "got": 0, "of": 1}, score["lines"])       # but its owner is the default, not Broker
        self.assertIn({"label": "Links right", "got": 0, "of": 1}, score["lines"])        # and it does not link the alert

    def test_the_readme_of_an_existing_key_is_kept(self):
        before = json.loads((self.repo / "evals/golden/worst_case.agent.json").read_text())
        (self.repo / "evals/golden/practice.agent.json").write_bytes((self.repo / "evals/golden/worst_case.agent.json").read_bytes())
        self.put("/api/answer-key/practice", {"by": "Ana Silva", "expected_findings": before["expected_findings"][:2],
                                              "expected_reviews": before["expected_reviews"]})
        after = json.loads((self.repo / "evals/golden/practice.agent.json").read_text())
        self.assertEqual(after["_readme"], before["_readme"])
        self.assertEqual(len(after["expected_findings"]), 2)

    def test_the_key_is_written_only_under_a_persons_own_name_and_the_feed_says_who(self):
        for body in (dict(self.KEY), dict(self.KEY, by=""), dict(self.KEY, by="NAME")):
            answer = self.put("/api/answer-key/lab_day", body)
            self.assertEqual((answer.status, answer.error["code"]), (400, "name_needed"), body)
        self.assertFalse((self.repo / "evals/golden/lab_day.agent.json").exists())
        self.put("/api/answer-key/lab_day", dict(self.KEY, by="Ana Silva"))
        last = self.get("/api/activity").json["events"][-1]
        self.assertEqual((last["source"], last["actor"], last["scenario"]), ("person", "Ana Silva", "lab_day"))
        self.assertTrue(last["text"].startswith("wrote the answer key for lab_day: "))

    def test_a_key_the_scorer_cannot_use_is_refused(self):
        for key in ({"expected_findings": "x"}, {"expected_findings": [1]}, {"expected_findings": [{}]},
                    {"expected_findings": [{"item_ids_any": []}]}, {"expected_findings": [{"item_ids_any": "3:X"}]},
                    {"expected_findings": [{"item_ids_any": ["3:X"], "state": "fine"}]},
                    {"expected_findings": [{"item_ids_any": ["3:X"], "blocking": "yes"}]},
                    {"expected_findings": [{"item_ids_any": ["3:X"], "surprise": 1}]},
                    {"expected_findings": [{"item_ids_any": ["3:X"], "name": 5}]},
                    {"expected_reviews": [{"item_id": "3:X"}]}, {"expected_reviews": [{"item_id": "3:X", "verdict": 5}]},
                    {"expected_reviews": [{"item_id": "3:X", "verdict": "ok", "x": 1}]}, {"expected_reviews": "x"}):
            answer = self.put("/api/answer-key/lab_day", dict(key, by="Ana Silva"))
            self.assertEqual((answer.status, answer.error["code"]), (400, "bad_answer_key"), key)
        self.assertFalse((self.repo / "evals/golden/lab_day.agent.json").exists())


if __name__ == "__main__":
    unittest.main()
