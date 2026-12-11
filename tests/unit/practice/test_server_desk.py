"""What the desk owns and reads every morning: its limits, when the system runs by itself, and what waits for a person."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import threading
from unittest import mock

import support  # noqa: F401  (puts the repo on the path)
from premarket.launch import lab
from server_support import DECIDERS, ServerCase

BORROW = "borrow.min_approval_ratio"
BROKER = "recheck.borrow_broker_side"
WORKSHOP_LABELS = ["Lowest share of a borrow request you accept", "Check a broker again after"]


class DeskCase(ServerCase):
    """A server whose repo copy is in the workshop's start state: the borrow limit unset."""

    def setUp(self):
        super().setUp()
        with contextlib.redirect_stdout(io.StringIO()):
            lab.command_workshop(self.repo, True)   # the reset between groups also forgets who was at the desk
        self.register(*DECIDERS)

    def config(self, name):
        return json.loads((self.repo / "config" / name).read_text(encoding="utf-8"))


class Settings(DeskCase):
    def test_the_list_names_the_limit_unset_and_the_broker_recheck_at_15_minutes(self):
        answer = self.get("/api/settings")
        self.assertEqual(answer.status, 200)
        self.assertEqual(answer.json, {"settings": [
            {"key": BORROW, "label": WORKSHOP_LABELS[0], "value": None, "set_by": "", "set_at": "", "why": "",
             "file": "config/thresholds.json"},
            {"key": BROKER, "label": WORKSHOP_LABELS[1], "value": 15, "unit": "minutes", "set_by": "", "set_at": "", "why": "",
             "file": "config/routing.json"}]})

    def test_a_person_sets_the_limit_and_the_answer_is_the_setting(self):
        answer = self.put("/api/settings", {"key": BORROW, "value": 0.85, "by": "Ana Silva", "why": "the room's number"})
        self.assertEqual(answer.status, 200, answer.text)
        self.assertEqual({key: answer.json[key] for key in ("key", "label", "value", "set_by", "why", "file")},
                         {"key": BORROW, "label": WORKSHOP_LABELS[0], "value": 0.85, "set_by": "Ana Silva",
                          "why": "the room's number", "file": "config/thresholds.json"})
        self.assertRegex(answer.json["set_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(self.get("/api/settings").json["settings"][0], answer.json)
        self.assertEqual(self.config("thresholds.json")["borrow"]["min_approval_ratio"], 0.85)

    def test_it_writes_what_the_command_line_writes(self):
        self.put("/api/settings", {"key": BROKER, "value": "10", "by": "Ana"})
        route = self.config("routing.json")["routes"]["borrow_broker_side"]
        self.assertEqual((route["recheck_minutes"], route["_source"].startswith("Set by Ana at ")), (10, True))
        self.put("/api/settings", {"key": BORROW, "value": "none", "by": "Ana"})
        self.assertIsNone(self.config("thresholds.json")["borrow"]["min_approval_ratio"])

    def test_a_refusal_is_a_400_with_a_plain_message_and_nothing_is_written(self):
        before = {name: (self.repo / "config" / name).read_bytes() for name in ("thresholds.json", "routing.json")}
        for body, message in (
                ({"key": BORROW, "value": 85, "by": "Ana"}, "must be a number above 0 and up to 1"),
                ({"key": BORROW, "value": 0.85, "by": "NAME"}, "Put your own name, not NAME. Nothing was changed."),
                ({"key": BORROW, "value": 0.85, "by": ""}, "Say who sets it, with your own name. Nothing was changed."),
                ({"key": BORROW, "value": 0.85}, "Say who sets it"),
                ({"key": BROKER, "value": 500, "by": "Ana"}, "Minutes must be a whole number from 1 to 120."),
                ({"key": "recheck.nowhere", "value": 10, "by": "Ana"}, "There is no route called 'nowhere'"),
                ({"key": "alerts.red_levels", "value": 1, "by": "Ana"}, "I do not know the setting 'alerts.red_levels'"),
                ({"key": BORROW, "value": 0.85, "by": "Ana", "why": "w" * 301}, "The reason is too long")):
            answer = self.put("/api/settings", body)
            self.assertEqual((answer.status, answer.error["code"]), (400, "bad_setting"), body)
            self.assertIn(message, answer.error["message"], body)
        self.assertEqual(self.put("/api/settings", {"value": 1, "by": "Ana"}).error["code"], "bad_setting")
        self.assertEqual(self.api("PUT", "/api/settings", [1]).status, 400)
        self.assertEqual({name: (self.repo / "config" / name).read_bytes() for name in before}, before)

    def test_it_needs_the_token(self):
        answer = self.put("/api/settings", {"key": BORROW, "value": 0.85, "by": "Ana"}, token=False)
        self.assertEqual(answer.status, 403)
        self.assertIsNone(self.config("thresholds.json")["borrow"]["min_approval_ratio"])

    def test_a_setting_is_one_line_in_the_activity_feed_under_the_persons_name(self):
        self.put("/api/settings", {"key": BORROW, "value": 0.85, "by": "Ana Silva"})
        events = self.get("/api/activity").json["events"]
        self.assertIn(("Ana Silva", "set lowest share of a borrow request you accept to 0.85"),
                      [(event["actor"], event["text"]) for event in events])

    def test_the_engine_follows_what_the_person_set_once_the_rule_is_built(self):
        with contextlib.redirect_stdout(io.StringIO()):
            lab.command_solve(self.repo, "3", True)
        self.run_day("practice")
        self.assertEqual(self.items("practice")["3:J.P. Morgan"]["state"], "missing_evidence")   # no limit set, no verdict
        self.put("/api/settings", {"key": BORROW, "value": 0.85, "by": "Ana Silva"})
        self.run_day("practice")
        item = self.items("practice")["3:J.P. Morgan"]
        self.assertEqual((item["state"], item["owner"]), ("discrepancy", "Broker"))
        self.assertEqual(item["expected"], "approved borrow of at least 0.85 of requested")
        self.assertTrue(item["expected_source"].startswith("config/thresholds.json borrow.min_approval_ratio (Set by Ana Silva at "))
        self.put("/api/settings", {"key": BORROW, "value": 0.75, "by": "Ana Silva"})
        self.run_day("practice")
        self.assertEqual(self.items("practice")["3:J.P. Morgan"]["state"], "completed")


class Schedule(DeskCase):
    def schedule(self):
        return self.get("/api/schedule")

    def test_without_a_schedule_of_its_own_the_example_is_shown_and_flagged(self):
        answer = self.schedule()
        self.assertEqual(answer.status, 200, answer.text)
        shown = answer.json
        self.assertEqual((shown["day"], shown["timezone"], shown["is_example"]), ("practice", "UTC", True))
        self.assertEqual(shown["jobs"], [{"name": "London", "at": "07:00", "steps": ["run", "agent", "cite"]},
                                         {"name": "New York", "at": "13:30", "steps": ["recheck"]}])
        self.assertEqual(shown["last"], [])
        self.assertEqual(len(shown["next"]), 5)
        for run in shown["next"]:
            self.assertEqual(sorted(run), ["at", "job", "local"])
            self.assertRegex(run["at"], r"^\d{4}-\d\d-\d\dT(07:00|13:30):00Z$")
        self.assertEqual({run["job"] for run in shown["next"]}, {"London", "New York"})
        self.assertEqual([run["at"] for run in shown["next"]], sorted(run["at"] for run in shown["next"]))

    def test_saving_the_schedule_writes_one_file_and_installs_nothing_and_starts_nothing(self):
        def tree():
            return {str(path.relative_to(self.repo)): path.read_bytes() for path in self.repo.rglob("*")
                    if path.is_file() and "__pycache__" not in path.parts and path.name != ".activity.jsonl"
                    and "node_modules" not in path.parts}
        before, threads = tree(), threading.active_count()
        refuse = AssertionError("saving the schedule started a process")
        with mock.patch.object(subprocess, "Popen", side_effect=refuse), mock.patch.object(subprocess, "run", side_effect=refuse), \
                mock.patch.object(os, "system", side_effect=refuse), mock.patch.object(os, "execv", side_effect=refuse), \
                mock.patch.object(os, "fork", side_effect=refuse, create=True):
            answer = self.put("/api/schedule", {"jobs": [{"name": "London", "at": "07:00", "steps": ["run", "agent", "cite"]},
                                                         {"name": "New York", "at": "13:30", "steps": ["recheck"]}], "by": "Ana Silva"})
        self.assertEqual(answer.status, 200, answer.text)
        after = tree()
        changed = {name for name in set(before) | set(after) if before.get(name) != after.get(name)}
        self.assertEqual(changed, {"config/schedule.json"})                      # no crontab, no launchd plist, no lock, no log
        self.assertFalse((self.repo / "runs" / "schedule.lock").exists())
        self.assertEqual(threading.active_count(), threads)                       # no scheduler thread: nothing runs by itself yet
        self.assertEqual(self.get("/api/schedule").json["last"], [])              # and nothing ran

    def test_the_last_runs_come_from_the_schedulers_log_newest_first(self):
        records = [{"job": "London", "day": "practice", "started_at": "2026-11-0%dT07:00:02Z" % number,
                    "finished_at": "2026-11-0%dT07:08:30Z" % number, "steps": [{"step": "run", "exit_code": 0, "seconds": 1}],
                    "outcome": "done" if number != 5 else "failed", "waiting": {"drafts": 2, "to_confirm": 1},
                    "trigger": "schedule"} for number in range(1, 8)]
        records.append({"job": "New York", "day": "practice", "started_at": "2026-11-07T13:31:00Z", "finished_at": "2026-11-07T13:31:00Z",
                        "steps": [], "outcome": "missed", "scheduled_for": "2026-11-07T13:30:00Z", "trigger": "schedule"})
        (self.repo / "runs").mkdir(exist_ok=True)
        (self.repo / "runs/schedule.log.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        last = self.schedule().json["last"]
        self.assertEqual(len(last), 5)
        self.assertEqual(last[0], {"job": "New York", "outcome": "missed", "started_at": "2026-11-07T13:31:00Z",
                                   "finished_at": "2026-11-07T13:31:00Z", "scheduled_for": "2026-11-07T13:30:00Z"})
        self.assertEqual([entry["started_at"][:10] for entry in last], ["2026-11-07", "2026-11-07", "2026-11-06", "2026-11-05", "2026-11-04"])
        self.assertEqual(last[3]["outcome"], "failed")

    def test_a_person_sets_the_times_and_the_file_keeps_the_rest_of_the_settings(self):
        jobs = [{"name": "London", "at": "06:45", "steps": ["run", "agent", "cite"]},
                {"name": "New York", "at": "13:15", "steps": ["recheck"]}]
        answer = self.put("/api/schedule", {"jobs": jobs, "by": "Ana Silva"})
        self.assertEqual(answer.status, 200, answer.text)
        self.assertEqual((answer.json["is_example"], answer.json["jobs"]), (False, jobs))
        self.assertEqual(answer.json, self.schedule().json)
        written = self.config("schedule.json")
        self.assertEqual((written["day"], written["weekdays"], written["jobs"]), ("practice", ["Mon", "Tue", "Wed", "Thu", "Fri"], jobs))
        self.assertRegex(written["_source"], r"^Set by Ana Silva at \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ\.$")
        text = (self.repo / "config/schedule.json").read_text(encoding="utf-8")
        self.assertIn('"weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri"],', text)
        self.assertIn('{"name": "London", "at": "06:45", "steps": ["run", "agent", "cite"]},', text)
        # The next two runs are the two jobs, soonest first. Which of them is the sooner depends on the time of day the test runs at.
        upcoming = [run["at"] for run in answer.json["next"][:2]]
        self.assertEqual(sorted(at[11:16] for at in upcoming), ["06:45", "13:15"])
        self.assertEqual(upcoming, sorted(upcoming))

    def test_a_second_set_changes_the_jobs_and_keeps_what_the_person_changed_before(self):
        self.put("/api/schedule", {"jobs": [{"name": "London", "at": "06:45", "steps": ["run"]}], "by": "Ana"})
        document = self.config("schedule.json")
        document["late_after_minutes"] = 45
        (self.repo / "config/schedule.json").write_text(json.dumps(document), encoding="utf-8")
        self.put("/api/schedule", {"jobs": [{"name": "London", "at": "06:30", "steps": ["run"]}], "by": "Ben"})
        written = self.config("schedule.json")
        self.assertEqual((written["late_after_minutes"], written["jobs"][0]["at"]), (45, "06:30"))
        self.assertTrue(written["_source"].startswith("Set by Ben at "))

    def test_the_same_rules_as_the_command_line_refuse_a_bad_schedule_in_plain_words(self):
        good = [{"name": "London", "at": "07:00", "steps": ["run"]}]
        for jobs, message in (
                ([{"name": "London", "at": "7 o'clock", "steps": ["run"]}], "is not a time. Write it in 24 hour HH:MM"),
                ([{"name": "London", "at": "07:00", "steps": ["approve"]}], "a job never approves. A person decides."),
                ([{"name": "London", "at": "07:00", "steps": ["agnet"]}], "Did you mean 'agent'?"),
                ([{"name": "London", "at": "07:00", "steps": []}], "steps"),
                ([{"at": "07:00", "steps": ["run"]}], "needs a name"),
                ([{"name": "London", "at": "07:00", "steps": ["run"], "colour": "red"}], "I do not know 'colour'"),
                ([good[0], dict(good[0], at="08:00")], "another job has the same name"),
                ([], "at least one job"), (None, "at least one job"), ("London 07:00", "at least one job")):
            answer = self.put("/api/schedule", {"jobs": jobs, "by": "Ana"})
            self.assertEqual((answer.status, answer.error["code"]), (400, "bad_schedule"), jobs)
            self.assertIn(message, answer.error["message"], jobs)
        self.assertFalse((self.repo / "config/schedule.json").exists())

    def test_a_name_is_needed_and_the_names_on_the_menu_do_not_count(self):
        good = [{"name": "London", "at": "07:00", "steps": ["run"]}]
        for body in ({"jobs": good}, {"jobs": good, "by": ""}, {"jobs": good, "by": "NAME"}, {"jobs": good, "by": "Your name"}):
            answer = self.put("/api/schedule", body)
            self.assertEqual((answer.status, answer.error["code"]), (400, "name_needed"), body)
        self.assertEqual(self.api("PUT", "/api/schedule", [1]).status, 400)
        self.assertFalse((self.repo / "config/schedule.json").exists())

    def test_it_needs_the_token_and_a_schedule_that_cannot_be_read_is_said_plainly(self):
        good = [{"name": "London", "at": "07:00", "steps": ["run"]}]
        self.assertEqual(self.put("/api/schedule", {"jobs": good, "by": "Ana"}, token=False).status, 403)
        (self.repo / "config/schedule.json").write_text("{not json", encoding="utf-8")
        answer = self.schedule()
        self.assertEqual((answer.status, answer.error["code"]), (409, "schedule_unusable"))
        self.assertIn("is not valid JSON", answer.error["message"])
        self.assertNoMachinePaths(answer.text)

    def test_it_is_one_line_in_the_activity_feed_under_the_persons_name(self):
        self.put("/api/schedule", {"jobs": [{"name": "London", "at": "07:00", "steps": ["run"]}], "by": "Ana Silva"})
        events = self.get("/api/activity").json["events"]
        self.assertIn(("Ana Silva", "set when the system runs by itself: London at 07:00"),
                      [(event["actor"], event["text"]) for event in events])


class Today(DeskCase):
    def test_with_no_run_nothing_waits_and_with_no_schedule_set_no_run_is_next(self):
        answer = self.get("/api/today")
        self.assertEqual(answer.status, 200)
        self.assertEqual({key: answer.json[key] for key in ("day", "waiting", "drafts", "to_confirm", "notes")},
                         {"day": "practice", "waiting": 0, "drafts": [], "to_confirm": [], "notes": []})
        self.assertFalse((self.repo / "config" / "schedule.json").exists())
        self.assertTrue(self.get("/api/schedule").json["is_example"])
        self.assertIsNone(answer.json["next_run"])             # the example's times are not a run: nobody started it by itself

    def test_once_a_person_has_set_the_schedule_the_next_run_is_the_schedules(self):
        self.put("/api/schedule", {"jobs": [{"name": "London", "at": "07:00", "steps": ["run"]}], "by": "Ana Silva"})
        answer = self.get("/api/today")
        self.assertEqual(sorted(answer.json["next_run"]), ["at", "job", "local"])
        self.assertEqual(answer.json["next_run"], self.get("/api/schedule").json["next"][0])

    def test_the_drafts_to_decide_and_the_explanations_to_confirm_are_counted_and_listed(self):
        entry = {"item_id": "5:XLON_MD_Primary", "engine_state": "discrepancy", "finding_id": "F-1",
                 "explanation": "A known maintenance window.", "citations": []}
        self.write_draft("Broker.md", day="practice")
        self.write_draft("Platform Support.md", day="practice")
        self.passed_cite_check("practice", explained=[entry])
        today = self.get("/api/today").json
        self.assertEqual(today["waiting"], 3)
        self.assertEqual([(d["name"], d["state"]) for d in today["drafts"]], [("Broker.md", "waiting"), ("Platform Support.md", "waiting")])
        self.assertEqual(sorted(today["drafts"][0]), ["at", "by", "name", "problems", "state"])
        self.assertTrue(today["drafts"][0]["problems"])   # the gate is closed until the explanation is confirmed
        self.assertEqual([(e["item_id"], e["engine_state"], e["state"]) for e in today["to_confirm"]],
                         [("5:XLON_MD_Primary", "discrepancy", "waiting")])

    def test_what_a_person_has_decided_no_longer_waits(self):
        self.write_draft("Broker.md", day="practice")
        self.write_draft("Platform Support.md", day="practice")
        self.passed_cite_check("practice")
        self.assertEqual(self.get("/api/today").json["waiting"], 2)
        answer = self.post("/api/runs/practice/approvals", {"draft": "Broker.md", "decision": "approved", "by": "Ana Silva"})
        self.assertEqual(answer.status, 200, answer.text)
        today = self.get("/api/today").json
        self.assertEqual((today["waiting"], [d["name"] for d in today["drafts"]]), (1, ["Platform Support.md"]))

    def test_it_is_about_the_practice_day_and_says_what_it_could_not_read(self):
        self.write_draft("Broker.md", day="lab_day")
        self.assertEqual(self.get("/api/today").json["waiting"], 0)
        (self.repo / "runs/practice").mkdir(parents=True)
        (self.repo / "runs/practice/approvals.json").write_text("{not json", encoding="utf-8")
        self.write_draft("Broker.md", day="practice")
        notes = self.get("/api/today").json["notes"]
        self.assertEqual(len(notes), 1)
        self.assertIn("cannot be read", notes[0])

    def test_a_schedule_that_cannot_be_used_leaves_the_queue_and_no_next_run(self):
        (self.repo / "config/schedule.json").write_text("{not json", encoding="utf-8")
        today = self.get("/api/today").json
        self.assertEqual((today["waiting"], today["next_run"]), (0, None))
