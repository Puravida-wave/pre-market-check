"""You and your desk (GET and PUT /api/desk), the roles that gate the decisions, and what the Your controls panel reads."""
from __future__ import annotations

import contextlib
import io
import json
import unittest

import support
from premarket import lab
from premarket.controls import LOCKED
from server_support import ServerCase


class DeskCase(ServerCase):
    def setUp(self):
        super().setUp()
        with contextlib.redirect_stdout(io.StringIO()):
            lab.command_workshop(self.repo, True)   # the state the room starts from: limit unset, empty job card, no one registered

    def config(self, name):
        return json.loads((self.repo / "config" / name).read_text(encoding="utf-8"))

    def say(self, name, role, codes=True, by=None):
        return self.put("/api/desk", {"name": name, "role": role, "codes": codes, "by": by or name})


class TheDesk(DeskCase):
    def test_nobody_is_there_until_someone_says_who_they_are_and_the_roles_say_what_each_may_decide(self):
        view = self.get("/api/desk").json
        self.assertEqual(view["people"], [])
        self.assertEqual(view["roles"], {"aomc_analyst": {"label": "AOMC analyst", "may": ["approve_drafts"]},
                                         "execution_trader": {"label": "Execution trader", "may": ["decide_hold_or_trade"]},
                                         "engineer": {"label": "Engineer", "may": []}})

    def test_saving_who_you_are_records_you_with_both_times_and_the_do_you_code_answer(self):
        answer = self.say("Ana Silva", "aomc_analyst", codes=False)
        self.assertEqual(answer.status, 200, answer.text)
        person = answer.json["people"][0]
        self.assertEqual((person["name"], person["role"], person["codes"], person["story_at"]), ("Ana Silva", "aomc_analyst", False, "07:45"))
        self.assertRegex(person["set_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")   # the real UTC time is kept as well
        self.assertEqual(self.get("/api/desk").json["people"], answer.json["people"])
        self.assertEqual(self.config("people.json")["people"][0]["name"], "Ana Silva")

    def test_saving_again_under_the_same_name_changes_that_person_and_adds_nobody(self):
        self.say("Ana Silva", "engineer")
        self.say("ana  silva", "aomc_analyst", codes=True)
        people = self.get("/api/desk").json["people"]
        self.assertEqual([(p["name"], p["role"]) for p in people], [("ana silva", "aomc_analyst")])

    def test_it_puts_the_name_and_role_on_the_job_card_and_keeps_the_owner_that_is_there(self):
        self.say("Ana Silva", "aomc_analyst")
        card = json.loads((self.repo / "agent.json").read_text())
        self.assertEqual((card["built_by"], card["owner"], card["deputy_owner"]), ("Ana Silva, AOMC analyst", "Ana Silva", ""))
        self.say("Tom Reed", "execution_trader")
        card = json.loads((self.repo / "agent.json").read_text())
        self.assertEqual((card["built_by"], card["owner"]), ("Tom Reed, Execution trader", "Ana Silva"))

    def test_it_makes_sure_the_routing_table_holds_the_desks_procedure_owners_and_leaves_the_limit_unset(self):
        routing = self.config("routing.json")
        routing["routes"]["feed_connectivity"]["owner"] = "Somebody Else"
        del routing["routes"]["risk_instruction"]
        (self.repo / "config" / "routing.json").write_text(json.dumps(routing), encoding="utf-8")
        self.say("Ana Silva", "engineer")
        routes = self.config("routing.json")["routes"]
        self.assertEqual({route: routes[route]["owner"] for route in ("feed_connectivity", "market_access", "borrow_broker_side",
                                                                       "alpha_or_forecasting", "risk_instruction")},
                         {"feed_connectivity": "Platform Support", "market_access": "ATI", "borrow_broker_side": "Broker",
                          "alpha_or_forecasting": "Forecasting support", "risk_instruction": "Execution desk"})
        self.assertIsNone(self.config("thresholds.json")["borrow"]["min_approval_ratio"])

    def test_it_says_in_plain_words_what_is_wrong_and_changes_nothing(self):
        for body, code in (({"name": "Ana Silva", "role": "boss", "codes": True, "by": "Ana Silva"}, "bad_desk"),
                           ({"name": "Ana Silva", "role": "engineer", "codes": "yes", "by": "Ana Silva"}, "bad_desk"),
                           ({"name": "NAME", "role": "engineer", "codes": True, "by": "Ana Silva"}, "bad_desk"),
                           ({"name": "Ana Silva", "role": "engineer", "codes": True, "by": "NAME"}, "name_needed"),
                           ({"name": "", "role": "engineer", "codes": True, "by": "Ana Silva"}, "bad_desk")):
            answer = self.put("/api/desk", body)
            self.assertEqual((answer.status, answer.error["code"]), (400, code), body)
            self.assertTrue(answer.error["message"].endswith("Nothing was changed.") or code == "name_needed", answer.error["message"])
        self.assertFalse((self.repo / "config" / "people.json").exists())

    def test_it_needs_the_token(self):
        self.assertEqual(self.put("/api/desk", {"name": "Ana Silva", "role": "engineer", "codes": True, "by": "Ana Silva"}, token=False).status, 403)

    def test_saving_is_one_line_in_the_activity_feed(self):
        self.say("Ana Silva", "aomc_analyst")
        events = self.get("/api/activity").json["events"]
        self.assertIn(("Ana Silva", "saved who they are: Ana Silva, AOMC analyst"), [(e["actor"], e["text"]) for e in events])


class TheRolesGateTheDecisions(DeskCase):
    def draft(self):
        self.run_day("lab_day")
        self.write_findings("lab_day")
        self.write_draft("Broker.md")
        self.passed_cite_check("lab_day")

    def approve(self, by, decision="approved"):
        return self.post("/api/runs/lab_day/approvals", {"draft": "Broker.md", "by": by, "decision": decision, "note": "read it"})

    def test_an_aomc_analyst_approves_and_the_record_carries_both_times(self):
        self.draft()
        self.say("Ana Silva", "aomc_analyst")
        answer = self.approve("Ana Silva")
        self.assertEqual(answer.status, 200, answer.text)
        record = answer.json["record"]
        self.assertEqual((record["by"], record["decision"], record["story_at"]), ("Ana Silva", "approved", "07:54"))
        self.assertRegex(record["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        decision = next(d for d in self.get("/api/runs/lab_day").json["drafts"] if d["name"] == "Broker.md")["decision"]
        self.assertEqual(decision["story_at"], "07:54")

    def test_an_engineer_may_not_approve_or_reject_and_the_refusal_is_one_sentence_on_the_record(self):
        self.draft()
        self.say("Ben Okoye", "engineer")
        for decision in ("approved", "rejected"):
            answer = self.approve("Ben Okoye", decision)
            self.assertEqual((answer.status, answer.error["code"]), (403, "role_not_allowed"))
            self.assertEqual(answer.error["message"], "Only AOMC analyst may approve or reject a draft, and Ben Okoye is saved as Engineer. Nothing was recorded.")
        self.assertFalse((self.repo / "runs" / "lab_day" / "approvals.json").exists())
        refusals = [e for e in self.get("/api/activity").json["events"] if e["blocked"] and e["actor"] == "Ben Okoye"]
        self.assertEqual(len(refusals), 2)
        self.assertEqual(refusals[0]["text"], "was refused: Only AOMC analyst may approve or reject a draft, and Ben Okoye is saved as Engineer.")

    def test_someone_who_has_not_said_who_they_are_may_not_decide(self):
        self.draft()
        answer = self.approve("Stranger Danger")
        self.assertEqual(answer.status, 403)
        self.assertEqual(answer.error["message"], "Stranger Danger has not said who they are, so nothing was recorded. Step 0 saves your name and "
                                                  "your role, and only AOMC analyst may approve or reject a draft.")

    def test_an_execution_trader_decides_hold_or_trade_and_may_not_approve_a_draft(self):
        self.draft()
        self.say("Tom Reed", "execution_trader")
        self.assertEqual(self.approve("Tom Reed").status, 403)
        self.run_day("practice")
        held = self.post("/api/board/decision", {"market": "XLON", "decision": "hold", "by": "Tom Reed"})
        self.assertEqual(held.status, 200, held.text)

    def test_an_aomc_analyst_may_not_decide_hold_or_trade(self):
        self.run_day("practice")
        self.say("Ana Silva", "aomc_analyst")
        answer = self.post("/api/board/decision", {"market": "XLON", "decision": "trade", "by": "Ana Silva"})
        self.assertEqual((answer.status, answer.error["code"]), (403, "role_not_allowed"))
        self.assertEqual(answer.error["message"], "Only Execution trader may decide hold or trade, and Ana Silva is saved as AOMC analyst. Nothing was recorded.")


class YourControls(DeskCase):
    def test_every_part_is_empty_until_its_chapter_has_run(self):
        controls = self.get("/api/controls").json
        self.assertEqual(controls["alert_levels"], ["Critical", "Error"])
        self.assertIsNone(controls["borrow_limit"])
        self.assertEqual(controls["answer_key"], {"written": False, "by": ""})
        self.assertEqual(controls["job_card"], {"ready_by": "", "owner": "", "deputy": ""})
        self.assertIn({"route": "market_access", "owner": "ATI"}, controls["owners"])

    def test_it_fills_in_as_a_person_sets_things(self):
        self.say("Ana Silva", "aomc_analyst")
        self.put("/api/settings", {"key": "borrow.min_approval_ratio", "value": 0.85, "by": "Ana Silva"})
        self.put("/api/answer-key/practice", {"expected_findings": [{"item_ids_any": ["3:UBS"], "state": "missing_evidence"}],
                                              "expected_reviews": [], "by": "Ana Silva"})
        controls = self.get("/api/controls").json
        self.assertEqual({key: controls["borrow_limit"][key] for key in ("value", "set_by", "set_at")},
                         {"value": 0.85, "set_by": "Ana Silva", "set_at": "07:46"})   # the story time; recorded_at keeps the real one
        self.assertRegex(controls["borrow_limit"]["recorded_at"], r"^\d{4}-")
        self.assertEqual(controls["answer_key"], {"written": True, "by": "Ana Silva"})
        self.assertEqual(controls["job_card"]["owner"], "Ana Silva")
        self.assertEqual(self.get("/api/settings").json["settings"][0]["story_at"], "07:46")

    def test_each_locked_action_names_the_guard_rule_and_the_deny_rule_that_hold_it(self):
        actions = self.get("/api/controls").json["locked_actions"]
        self.assertEqual(actions, [dict(entry) for entry in LOCKED])
        guard = (support.REPO_ROOT / ".claude" / "hooks" / "guard.py").read_text(encoding="utf-8")
        deny = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
        for entry in actions:
            self.assertIn(entry["hook"], guard, entry["action"])
            self.assertTrue(entry["deny"] in deny or entry["deny"].startswith("None"), entry["action"])
        self.assertGreaterEqual(len(actions), 6)


if __name__ == "__main__":
    unittest.main()
