"""The role gate: what it is and what it is not. A role is the one a person saved, in an app with no sign-in. The record of a decision keeps
the name and the role as saved at that moment; a role is saved by the person it is about; the command line is not gated."""
from __future__ import annotations

import json
import unittest

import support
from premarket.core import people
from unit.practice.test_server_people import DeskCase

BROKER = "Broker.md"


class OnlyYourOwnRole(DeskCase):
    """PUT /api/desk saves the name and the role of one person, and `by` must be that person: nobody saves a role for someone else."""

    def saved(self):
        return {person["name"]: person["role"] for person in self.get("/api/desk").json["people"]}

    def test_saving_a_role_for_someone_else_is_refused_and_changes_nothing(self):
        self.say("Ana Ruiz", "aomc_analyst")
        before = (self.repo / "config" / "people.json").read_bytes()
        card = (self.repo / "agent.json").read_bytes()
        answer = self.put("/api/desk", {"name": "Ana Ruiz", "role": "engineer", "codes": True, "by": "Ben Okoye"})
        self.assertEqual((answer.status, answer.error["code"]), (403, "only_your_own_role"))
        self.assertEqual(answer.error["message"], "A role is saved by the person it is about: Ben Okoye cannot save a role for Ana Ruiz. "
                                                  "Nothing was changed.")
        self.assertEqual((self.repo / "config" / "people.json").read_bytes(), before)
        self.assertEqual((self.repo / "agent.json").read_bytes(), card)
        self.assertEqual(self.saved(), {"Ana Ruiz": "aomc_analyst"})

    def test_a_new_person_cannot_be_saved_by_another_either(self):
        answer = self.put("/api/desk", {"name": "Ana Ruiz", "role": "aomc_analyst", "codes": True, "by": "Ben Okoye"})
        self.assertEqual((answer.status, answer.error["code"]), (403, "only_your_own_role"))
        self.assertEqual(self.saved(), {})

    def test_the_same_person_in_other_letters_or_spaces_is_the_same_person(self):
        self.say("Ana Ruiz", "aomc_analyst")
        answer = self.put("/api/desk", {"name": "Ana Ruiz", "role": "engineer", "codes": True, "by": "  ana   RUIZ "})
        self.assertEqual(answer.status, 200, answer.text)
        self.assertEqual(self.saved(), {"Ana Ruiz": "engineer"})

    def test_a_placeholder_or_an_empty_name_is_still_the_old_refusal_and_not_this_one(self):
        for body, code in (({"name": "NAME", "role": "engineer", "codes": True, "by": "Ana Silva"}, "bad_desk"),
                           ({"name": "", "role": "engineer", "codes": True, "by": "Ana Silva"}, "bad_desk"),
                           ({"name": "Ana Silva", "role": "engineer", "codes": True, "by": "NAME"}, "name_needed")):
            self.assertEqual(self.put("/api/desk", body).error["code"], code, body)

    def test_the_refusal_is_a_line_in_the_feed_like_any_other_refusal(self):
        self.put("/api/desk", {"name": "Ana Ruiz", "role": "engineer", "codes": True, "by": "Ben Okoye"})
        events = self.get("/api/activity?after=0").json["events"] if self.get("/api/activity?after=0").status == 200 else []
        self.assertTrue(any(event.get("blocked") and "role" in event["text"] for event in events), events)

    def test_the_rule_is_the_functions_own_so_nothing_reaches_the_file_another_way(self):
        with self.assertRaises(people.OnlyYourOwnRole):
            people.put_person(self.repo, "Ana Ruiz", "engineer", True, "Ben Okoye")
        self.assertFalse((self.repo / "config" / "people.json").exists() and "Ana" in (self.repo / "config" / "people.json").read_text())
        people.put_person(self.repo, "Ana Ruiz", "engineer", True, "ana ruiz")


class TheRecordKeepsTheNameAndTheRoleAsSaved(DeskCase):
    def setUp(self):
        super().setUp()
        self.run_day()
        self.say("Ana Ruiz", "aomc_analyst")
        self.say("Ben Okoye", "engineer")
        self.write_draft(BROKER)
        self.passed_cite_check()

    def approve(self, by, decision="approved"):
        return self.post("/api/runs/lab_day/approvals", {"draft": BROKER, "by": by, "decision": decision, "note": ""})

    def records(self, name="approvals.json"):
        return json.loads((self.repo / "runs" / "lab_day" / name).read_text(encoding="utf-8"))

    def test_the_app_records_the_saved_spelling_of_the_name_and_the_saved_role(self):
        answer = self.approve("ana  RUIZ")
        self.assertEqual(answer.status, 200, answer.text)
        record = self.records()[0]
        self.assertEqual((record["by"], record["role"]), ("Ana Ruiz", "aomc_analyst"))
        self.assertEqual(sorted(record), ["at", "by", "decision", "draft", "edited", "note", "role", "sha256", "story_at", "text"])
        self.assertEqual((record["edited"], record["text"]), (False, None))      # the draft approved as the agent wrote it
        self.assertEqual(answer.json["record"], record)

    def test_the_role_stays_what_it_was_when_the_person_changes_it_afterwards(self):
        self.approve("Ana Ruiz")
        self.say("Ana Ruiz", "engineer")
        self.assertEqual(self.records()[0]["role"], "aomc_analyst")              # what she was when she decided
        answer = self.approve("Ana Ruiz")
        self.assertEqual((answer.status, answer.error["code"]), (403, "role_not_allowed"))      # and what she is now decides the next one
        self.assertEqual(len(self.records()), 1)

    def test_a_name_that_was_never_saved_decides_nothing_in_the_app(self):
        answer = self.approve("Nobody Saved")
        self.assertEqual((answer.status, answer.error["code"]), (403, "role_not_allowed"))
        self.assertEqual(self.records() if (self.repo / "runs/lab_day/approvals.json").exists() else [], [])

    def test_the_drafts_view_shows_the_role_of_the_decision(self):
        self.approve("Ana Ruiz")
        draft = next(d for d in self.get("/api/runs/lab_day").json["drafts"] if d["name"] == BROKER)
        self.assertEqual((draft["decision"]["by"], draft["decision"]["role"]), ("Ana Ruiz", "aomc_analyst"))

    def test_a_confirmation_keeps_the_saved_name_the_role_and_the_story_time(self):
        self.passed_cite_check(explained=[{"item_id": "5:Example", "engine_state": "discrepancy", "finding_id": "F-1",
                                           "explanation": "A restart was planned.", "citations": []}])
        digest = next(e for e in self.get("/api/runs/lab_day").json["explained"] if e["item_id"] == "5:Example")["digest"]
        answer = self.post("/api/runs/lab_day/confirmations", {"item_id": "5:Example", "digest": digest, "decision": "confirmed",
                                                               "by": "ana ruiz", "note": ""})
        self.assertEqual(answer.status, 200, answer.text)
        record = answer.json["record"]
        self.assertEqual((record["by"], record["role"]), ("Ana Ruiz", "aomc_analyst"))
        self.assertRegex(record["story_at"], r"^\d\d:\d\d$")
        self.assertEqual(self.records("confirmations.json")[0], record)
        shown = next(e for e in self.get("/api/runs/lab_day").json["explained"] if e["item_id"] == "5:Example")["confirmation"]
        self.assertEqual((shown["by"], shown["role"], shown["story_at"]), ("Ana Ruiz", "aomc_analyst", record["story_at"]))

    def test_a_confirmation_has_no_role_rule_of_its_own_so_an_engineer_may_confirm_as_the_desk_says(self):
        # config/desk.json names no role that may confirm: the gate is the role a person saved, and a confirmation only needs a saved person.
        self.passed_cite_check(explained=[{"item_id": "5:Example", "engine_state": "discrepancy", "finding_id": "F-1",
                                           "explanation": "A restart was planned.", "citations": []}])
        digest = next(e for e in self.get("/api/runs/lab_day").json["explained"] if e["item_id"] == "5:Example")["digest"]
        answer = self.post("/api/runs/lab_day/confirmations", {"item_id": "5:Example", "digest": digest, "decision": "confirmed",
                                                               "by": "Ben Okoye", "note": ""})
        self.assertEqual(answer.status, 200, answer.text)
        self.assertEqual((answer.json["record"]["by"], answer.json["record"]["role"]), ("Ben Okoye", "engineer"))

    def test_a_confirmation_by_a_name_nobody_saved_is_recorded_as_typed_with_no_role_and_no_rule_is_made_up(self):
        self.passed_cite_check(explained=[{"item_id": "5:Example", "engine_state": "discrepancy", "finding_id": "F-1",
                                           "explanation": "A restart was planned.", "citations": []}])
        digest = next(e for e in self.get("/api/runs/lab_day").json["explained"] if e["item_id"] == "5:Example")["digest"]
        answer = self.post("/api/runs/lab_day/confirmations", {"item_id": "5:Example", "digest": digest, "decision": "confirmed",
                                                               "by": "Nobody Saved", "note": ""})
        self.assertEqual(answer.status, 200, answer.text)
        self.assertEqual((answer.json["record"]["by"], answer.json["record"]["role"]), ("Nobody Saved", None))

    def test_the_command_line_is_not_gated_and_records_a_saved_person_as_saved_and_anyone_else_as_typed(self):
        code, text = support.run_cli("approve", "lab_day", BROKER, "--by", "ana ruiz", "--runs-dir", str(self.repo / "runs"),
                                     "--inputs-dir", str(self.repo / "inputs"), "--config", str(self.repo / "config" / "thresholds.json"))
        self.assertEqual(code, 0, text)
        code, text = support.run_cli("approve", "lab_day", BROKER, "--by", "Nobody Saved", "--reject", "--note", "x",
                                     "--runs-dir", str(self.repo / "runs"), "--inputs-dir", str(self.repo / "inputs"),
                                     "--config", str(self.repo / "config" / "thresholds.json"))
        self.assertEqual(code, 0, text)
        first, second = self.records()
        self.assertEqual((first["by"], first["role"]), ("Ana Ruiz", "aomc_analyst"))
        self.assertEqual((second["by"], second["role"]), ("Nobody Saved", None))


class TheBoardDecisionAlreadyKeepsThem(DeskCase):
    def test_the_hold_or_trade_record_has_the_saved_name_and_role(self):
        self.say("Tom Reed", "execution_trader")
        self.run_day("practice")
        answer = self.post("/api/board/decision", {"market": "XLON", "decision": "hold", "by": "tom  reed"})
        self.assertEqual(answer.status, 200, answer.text)
        record = json.loads((self.repo / "runs" / "practice" / "board_decisions.json").read_text(encoding="utf-8"))[0]
        self.assertEqual((record["by"], record["role"]), ("Tom Reed", "execution_trader"))


if __name__ == "__main__":
    unittest.main()
