"""What a day leaves for later (premarket/days/remembered.py): the cases of feedback/<day>/ and the open issues of memory/<day>.json."""
from __future__ import annotations

import json
import os
import unittest
from unittest import mock

import support
from premarket.days import remembered

ISSUE = {"issue_id": "M-1", "item_ids": ["3:UBS"], "text": "UBS has not answered; recheck before 08:00.", "approved_by": "Ana Silva",
         "approved_at": "2026-11-04T07:50:00Z"}


class Folder(support.TempCase):
    def put(self, relative, text="{}"):
        path = self.tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


class TheCasesOfADay(Folder):
    def test_a_day_with_no_folder_has_no_cases(self):
        self.assertEqual(remembered.cases_of(self.tmp, "practice"), 0)

    def test_every_file_in_the_days_folder_is_a_case_at_any_depth(self):
        self.put("feedback/practice/broker-rejected.json", '{"draft": "Broker.md"}')
        self.put("feedback/practice/later/platform-support.json")
        self.assertEqual(remembered.cases_of(self.tmp, "practice"), 2)

    def test_a_file_that_is_not_json_is_a_case_too(self):
        self.put("feedback/practice/what-the-desk-said.txt", "Too long.\n")
        self.assertEqual(remembered.cases_of(self.tmp, "practice"), 1)

    def test_a_case_the_workshop_ships_as_an_example_is_not_counted(self):
        self.put("feedback/practice/example.json", json.dumps({"example": True, "draft": "Broker.md"}))
        self.assertEqual(remembered.cases_of(self.tmp, "practice"), 0)
        self.put("feedback/practice/own.json", json.dumps({"example": False}))
        self.assertEqual(remembered.cases_of(self.tmp, "practice"), 1)

    def test_what_is_not_this_days_case_is_not_counted(self):
        self.put("feedback/notes/practice.json")                 # the notes people left, kept apart
        self.put("feedback/practice/notes/on-xlon.json")
        self.put("feedback/proposals/2026-11-30-escalation-draft.md", "A change to a skill.\n")
        self.put("feedback/sample_day/broker-rejected.json")     # another day's
        self.assertEqual(remembered.cases_of(self.tmp, "practice"), 0)

    def test_a_link_is_never_followed(self):
        outside = self.put("elsewhere/case.json")
        folder = self.tmp / "feedback" / "practice"
        folder.mkdir(parents=True)
        os.symlink(str(outside), str(folder / "link.json"))
        os.symlink(str(outside.parent), str(folder / "folder"))
        self.assertEqual(remembered.cases_of(self.tmp, "practice"), 0)

    def test_a_day_folder_that_is_itself_a_link_holds_no_cases(self):
        outside = self.put("elsewhere/case.json")
        (self.tmp / "feedback").mkdir()
        os.symlink(str(outside.parent), str(self.tmp / "feedback" / "practice"))
        self.assertEqual(remembered.cases_of(self.tmp, "practice"), 0)

    def test_a_folder_that_cannot_be_listed_is_unreadable_and_not_none(self):
        self.put("feedback/practice/case.json")

        def failing(top, followlinks, onerror):
            onerror(OSError("Permission denied"))
            return iter(())
        with mock.patch("premarket.days.remembered.os.walk", failing):
            with self.assertRaises(remembered.Unreadable) as stopped:
                remembered.cases_of(self.tmp, "practice")
        self.assertEqual(str(stopped.exception), "feedback/ cannot be listed, so its cases are not counted.")


class TheMemoryOfADay(Folder):
    def memory(self, **document):
        self.put("memory/practice.json", json.dumps(dict({"day": "practice", "open_issues": [ISSUE]}, **document)))

    def test_a_day_with_no_file_has_no_open_issues(self):
        self.assertEqual(remembered.open_issues_of(self.tmp, "practice"), [])

    def test_the_open_issues_come_as_the_file_has_them(self):
        self.memory()
        self.assertEqual(remembered.open_issues_of(self.tmp, "practice"), [ISSUE])

    def test_the_example_the_workshop_ships_is_not_an_open_issue(self):
        self.memory(example=True)
        self.assertEqual(remembered.open_issues_of(self.tmp, "practice"), [])

    def test_a_file_that_is_not_a_list_of_open_issues_is_unreadable_and_not_empty(self):
        for text in ("{not json", "[]", '{"open_issues": "UBS"}', '{"open_issues": ["UBS"]}', '{"example": true}'):
            with self.subTest(text=text):
                self.put("memory/practice.json", text)
                with self.assertRaises(remembered.Unreadable):
                    remembered.open_issues_of(self.tmp, "practice")

    def test_the_sentence_names_the_file_and_what_is_wrong_with_it(self):
        self.put("memory/practice.json", "{not json")
        with self.assertRaises(remembered.Unreadable) as stopped:
            remembered.open_issues_of(self.tmp, "practice")
        self.assertEqual(str(stopped.exception), "memory/practice.json is there and cannot be read, so its open issues are not shown.")
        self.put("memory/practice.json", "[]")
        with self.assertRaises(remembered.Unreadable) as stopped:
            remembered.open_issues_of(self.tmp, "practice")
        self.assertEqual(str(stopped.exception), "memory/practice.json has no list of open issues, so they are not shown.")


if __name__ == "__main__":
    unittest.main()
