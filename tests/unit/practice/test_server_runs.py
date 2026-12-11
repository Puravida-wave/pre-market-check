"""The runs: the state of a day's run, and the commands that make it. Every command is the engine's own code."""
from __future__ import annotations

import json
import os
import shutil
import sys
import threading
import time
import unittest
from unittest import mock

import support
from premarket.core import settings
from server_support import ServerCase, copy_of_the_repo

STEPS = ["trigger", "context", "load", "checks", "classify", "findings", "chief", "investigate", "correlate", "drafts",
         "cite", "judge", "approval", "hold_or_trade", "recheck", "remember"]


def statuses(state):
    return [step["status"] for step in state["steps"]]


class State(ServerCase):
    def test_a_day_with_no_run_is_all_idle_and_empty(self):
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(sorted(state), sorted(["scenario", "version", "run", "steps", "canvas", "markets", "checks", "totals",
                                                "threads", "findings", "citation_check", "drafts", "explained", "changes",
                                                "scorecard", "judge", "path", "history", "agent"]))
        self.assertEqual(state["scenario"], "lab_day")
        self.assertIsNone(state["run"])
        self.assertEqual([step["key"] for step in state["steps"]], STEPS)
        self.assertEqual(statuses(state), ["idle"] * 16)
        self.assertEqual([step["n"] for step in state["steps"]], list(range(1, 17)))
        self.assertEqual(state["steps"][0]["who"], "code")
        for key in ("canvas", "totals", "findings", "citation_check", "changes", "scorecard", "judge", "path"):
            self.assertIsNone(state[key], key)
        for key in ("markets", "checks", "threads", "drafts", "history"):
            self.assertEqual(state[key], [], key)

    def test_an_input_the_reader_cannot_read_is_a_file_that_could_not_be_read_and_never_a_500(self):
        path = self.repo / "inputs/lab_day/borrow_check.csv"
        for what, data in (("not UTF-8", b"id,\xff\xfe\nA,1\n"), ("a cell too long for the reader", b'"' + b"x" * 200000 + b'",b\n')):
            with self.subTest(what):
                path.write_bytes(data)
                answer = self.get("/api/runs/lab_day")
                self.assertEqual(answer.status, 200, answer.text)
                self.assertEqual(statuses(answer.json), ["idle"] * 16)

    def test_after_the_engine_the_load_step_names_the_file_it_could_not_read(self):
        (self.repo / "inputs/lab_day/borrow_check.csv").write_bytes(b"id,\xff\xfe\nA,1\n")
        self.run_day()
        step = self.get("/api/runs/lab_day").json["steps"][2]
        self.assertEqual((step["key"], step["status"]), ("load", "done"))
        self.assertTrue(step["summary"].endswith("; 1 unreadable"), step["summary"])
        self.assertEqual((step["validation"]["ok"], step["validation"]["detail"]), (False, "borrow_check.csv could not be read."))

    def test_the_state_says_whether_the_agents_ran_in_the_block_the_board_sends(self):
        from premarket.agent import stage as agent_stage
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(state["agent"]["state"], "not_started")
        self.assertEqual(sorted(state["agent"]), ["reason", "state"])
        written = agent_stage.write_status(self.repo, "lab_day", "ran", "The agent finished and wrote its findings.")
        self.assertEqual(self.get("/api/runs/lab_day").json["agent"],
                         {"state": "ran", "reason": "The agent finished and wrote its findings.", "at": written["at"]})
        written = agent_stage.write_status(self.repo, "lab_day", "ran", "These notes are from the saved run.", saved=True)
        self.assertEqual(self.get("/api/runs/lab_day").json["agent"],
                         {"state": "ran", "reason": "These notes are from the saved run.", "at": written["at"], "saved": True})
        agent_stage.write_status(self.repo, "lab_day", "off", agent_stage.SWITCHED_OFF)
        self.assertEqual(self.get("/api/runs/lab_day").json["agent"]["state"], "off")

    def test_each_draft_carries_the_judges_marks_or_null(self):
        self.run_day()
        self.write_draft("Broker.md")
        self.write_draft("Execution desk.md", "# To the desk\n")
        marks = {"draft": "Broker.md", "sha256": "x", "judged_at": "2026-11-04T07:50:00Z", "model": "claude-opus-5-5", "criteria": []}
        (self.repo / "runs/lab_day/drafts/Broker.marks.json").write_text(json.dumps(marks), encoding="utf-8")
        (self.repo / "runs/lab_day/drafts/Execution desk.marks.json").write_text("not json", encoding="utf-8")
        drafts = {d["name"]: d for d in self.get("/api/runs/lab_day").json["drafts"]}
        self.assertEqual(drafts["Broker.md"]["marks"], marks)
        self.assertIsNone(drafts["Execution desk.md"]["marks"])
        self.assertEqual(sorted(drafts), ["Broker.md", "Execution desk.md"])        # a marks file is not a draft

    def test_after_the_engine_the_state_has_steps_markets_checks_and_the_canvas(self):
        self.run_day()
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(statuses(state), ["done"] * 6 + ["idle"] * 10)
        self.assertEqual(state["steps"][0]["summary"], "auto-phase run for lab_day, trading date 2026-11-04")
        self.assertEqual(state["run"]["phase"], "auto")
        self.assertRegex(state["run"]["run_id"], r"^lab_day-\d{8}T\d{6}Z$")
        self.assertEqual(len(state["markets"]), 7)
        self.assertEqual(sorted(state["markets"][0])[:4], ["captured_at_utc", "close_utc", "connectivity_due", "exchange"])
        self.assertEqual(state["markets"][0]["phase"], "pre_open")
        self.assertEqual(len(state["checks"]), 18)
        check = next(c for c in state["checks"] if c["check_id"] == "3")
        self.assertEqual((check["name"], check["stream"]), ("Borrow", "prices-positions"))
        self.assertEqual(check["counts"], {"completed": 2, "missing_evidence": 3})        # no limit is set: a partial approval has no verdict
        self.assertEqual(sum(check["counts"].values()), len(check["items"]))
        item = next(i for i in check["items"] if i["item_id"] == "3:UBS")
        for key in ("state", "observed", "expected", "owner", "route_hint", "needs_agent_review", "evidence"):
            self.assertIn(key, item)
        self.assertEqual(item["evidence"][0]["file"], "borrow_check.csv")
        self.assertEqual(item["evidence"][0]["line"], 5)
        self.assertEqual(state["totals"]["items"], sum(len(c["items"]) for c in state["checks"]))
        self.assertEqual(state["totals"]["flags"], state["canvas"]["totals"]["flags"])
        self.assertEqual(sum(state["totals"]["item_states"].values()), state["totals"]["items"])
        self.assertEqual(sorted(state["canvas"]), ["cardHead", "flow", "totals"])         # what the app reads of it, and nothing else
        self.assertEqual(state["canvas"]["totals"]["files"], 22)
        self.assertEqual(state["canvas"]["flow"], "22 files → %d flags → ? findings → 0 sent" % state["canvas"]["totals"]["flags"])

    def test_an_early_stop_marks_only_the_steps_that_ran(self):
        self.run_day(until=3)
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(statuses(state), ["done"] * 3 + ["idle"] * 13)
        self.assertEqual(state["checks"], [])
        self.assertIsNone(state["canvas"])

    def test_the_version_changes_when_a_file_changes_and_unchanged_answers_with_nothing(self):
        first = self.get("/api/runs/lab_day").json["version"]
        self.assertEqual(self.get("/api/runs/lab_day").json["version"], first)
        self.assertEqual(self.get("/api/runs/lab_day?version=" + first).json, {"unchanged": True})
        self.run_day()
        second = self.get("/api/runs/lab_day").json["version"]
        self.assertNotEqual(first, second)
        self.assertEqual(self.get("/api/runs/lab_day?version=" + first).json["version"], second)
        self.assertEqual(self.get("/api/runs/lab_day?version=" + second).json, {"unchanged": True})
        self.write_findings()
        self.assertNotEqual(self.get("/api/runs/lab_day").json["version"], second)
        (self.repo / "runs" / "lab_day" / "history").mkdir(parents=True, exist_ok=True)
        (self.repo / "runs" / "lab_day" / "history" / "x.txt").write_text("a")
        third = self.get("/api/runs/lab_day").json["version"]
        (self.repo / "runs" / "lab_day" / "history" / "x.txt").write_text("ab")
        self.assertNotEqual(self.get("/api/runs/lab_day").json["version"], third)
        self.assertEqual(self.get("/api/runs/lab_day?version=").json["version"], self.get("/api/runs/lab_day").json["version"])

    def test_the_version_of_a_day_with_other_days_running_does_not_move(self):
        self.run_day("lab_day")
        version = self.get("/api/runs/lab_day").json["version"]
        self.run_day("sample_day")
        self.assertEqual(self.get("/api/runs/lab_day").json["version"], version)

    def test_the_steps_follow_the_files_the_agent_and_a_person_leave(self):
        self.run_day()
        document = self.write_findings()
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(statuses(state), ["done"] * 9 + ["idle"] * 4 + ["waiting"] + ["idle"] * 2)     # the board is as full as it will be: hold or trade waits
        self.assertEqual(state["findings"]["findings"], document["findings"])
        self.assertIn("investigators", state["steps"][7]["summary"])
        cite = self.post("/api/runs/lab_day/cite").json
        self.assertTrue(cite["passed"])
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(statuses(state), ["done"] * 9 + ["idle", "done", "idle", "idle", "waiting", "idle", "idle"])   # the drafts come before the number check
        self.assertEqual(state["citation_check"], cite["result"])
        self.assertRegex(state["steps"][10]["summary"], r"^\d+ of \d+ citations hold\.$")
        self.write_draft("Broker.md")
        self.write_draft("Execution desk.md", "# To the desk\n")
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(statuses(state)[9:], ["done", "done", "idle", "waiting", "waiting", "idle", "idle"])   # a person waits for the words, and for the board
        self.assertEqual([(d["name"], d["owner"], d["decision"]) for d in state["drafts"]],
                         [("Broker.md", "Broker", None), ("Execution desk.md", "Execution desk", None)])
        self.assertEqual(state["drafts"][0]["text"], "# To Broker\n\nOne line.\n")
        self.assertEqual(len(state["drafts"][0]["sha256"]), 64)
        self.assertTrue(all(draft["blocked"] for draft in state["drafts"]))   # written after the cite check
        self.assertTrue(self.post("/api/runs/lab_day/cite").json["passed"])
        state = self.get("/api/runs/lab_day").json
        self.assertEqual([draft["blocked"] for draft in state["drafts"]], [[], []])
        for draft in state["drafts"]:
            self.post("/api/runs/lab_day/approvals", {"draft": draft["name"], "by": "Ana Ruiz", "decision": "approved",
                                                      "sha256": draft["sha256"]})
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(statuses(state)[9:], ["done", "done", "idle", "done", "waiting", "idle", "idle"])
        self.assertEqual(state["steps"][12]["summary"], "2 of 2 drafts decided by a person. 0 sent.")
        self.assertEqual(state["drafts"][0]["decision"]["standing"], "current")
        self.assertEqual(state["canvas"]["totals"]["approved"], 2)
        self.post("/api/runs/lab_day/recheck")
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(statuses(state), ["done"] * 11 + ["idle", "done", "waiting", "done", "idle"])    # no judge yet, and nobody has decided hold or trade
        self.assertIn("changes.md", (self.repo / "runs/lab_day/changes.md").name)
        self.assertTrue(state["changes"].startswith("# Changes since"))

    def test_a_draft_edited_after_it_was_decided_is_waiting_again(self):
        self.run_day()
        self.write_findings()
        path = self.write_draft()
        self.passed_cite_check()
        self.post("/api/runs/lab_day/approvals", {"draft": "Broker.md", "by": "Ana Ruiz", "decision": "approved"})
        self.assertEqual(statuses(self.get("/api/runs/lab_day").json)[12], "done")
        path.write_text(path.read_text() + "One more line the person never saw.\n")
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(state["steps"][12]["status"], "waiting")
        self.assertEqual(state["drafts"][0]["decision"]["standing"], "changed")
        self.assertEqual(state["drafts"][0]["decision"]["by"], "Ana Ruiz")

    def test_a_failed_cite_check_is_a_failed_step(self):
        self.run_day()
        document = self.write_findings()
        document["findings"][0]["citations"][0]["value"] = "this is not in the file"
        (self.repo / "runs/lab_day/findings.json").write_text(json.dumps(document))
        answer = self.post("/api/runs/lab_day/cite").json
        self.assertFalse(answer["passed"])
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(state["steps"][10]["status"], "failed")
        self.assertIn("failed", state["steps"][10]["summary"])

    def test_the_scorecard_lines_are_the_lines_that_carry_a_score(self):
        self.run_day()
        folder = self.repo / "runs/lab_day"
        (folder / "scorecard.md").write_text(
            "Scorecard: lab_day\n\nEngine check states   17/18\nEngine item states    90/91\n  - item 3:X: expected a, engine says b\n"
            "\nFindings covered      3/3\nOwners right          0/0\nAgent: not scored 1/2 (needs x)\n  - a line 4/5 that is indented\n"
            "Written: runs/lab_day/x 3/4 y\n", encoding="utf-8")
        card = self.get("/api/runs/lab_day").json["scorecard"]
        self.assertEqual(card["lines"], [{"label": "Engine check states", "got": 17, "of": 18},
                                         {"label": "Engine item states", "got": 90, "of": 91},
                                         {"label": "Findings covered", "got": 3, "of": 3},
                                         {"label": "Owners right", "got": 0, "of": 0}])
        self.assertTrue(card["text"].startswith("Scorecard: lab_day"))

    def test_the_history_lists_earlier_runs_newest_first(self):
        for _ in range(3):
            self.run_day()
        history = self.get("/api/runs/lab_day").json["history"]
        self.assertEqual(len(history), 2)
        self.assertEqual(sorted(history[0]), ["at", "phase", "run_id", "started_at"])
        self.assertGreaterEqual((history[0]["started_at"], history[0]["run_id"]), (history[1]["started_at"], history[1]["run_id"]))

    def test_a_damaged_file_in_a_run_does_not_break_the_answer(self):
        self.run_day()
        for name in ("findings.json", "citation_check.json", "approvals.json"):
            (self.repo / "runs/lab_day" / name).write_text("{not json", encoding="utf-8")
        state = self.get("/api/runs/lab_day").json
        self.assertIsNone(state["findings"])
        self.assertIsNone(state["citation_check"])
        self.assertEqual(state["steps"][6]["status"], "done")   # findings.json is there, whatever it holds
        (self.repo / "runs/lab_day/evidence.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.get("/api/runs/lab_day").status, 200)

    def test_nothing_in_the_state_is_a_path_of_this_machine(self):
        self.run_day()
        self.write_findings()
        self.post("/api/runs/lab_day/cite")
        self.assertNoMachinePaths(self.get("/api/runs/lab_day").text, "the run state")


class Engine(ServerCase):
    def test_it_runs_steps_one_to_six_and_says_what_each_did(self):
        answer = self.post("/api/runs/lab_day/engine", {"until": 6, "phase": "auto"})
        lines = answer.json["lines"]
        self.assertEqual([(line["n"], line["key"]) for line in lines], list(enumerate(STEPS[:6], start=1)))
        self.assertEqual(lines[0]["summary"], "auto-phase run for lab_day, trading date 2026-11-04")
        self.assertEqual(lines[5]["summary"], "6 flags with file and line, 1 candidate thread -> runs/lab_day/evidence.md")
        self.assertTrue(answer.json["ok"])
        folder = self.repo / "runs/lab_day"
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["evidence", "evidence.json", "evidence.md", "run.json"])
        self.assertEqual(json.loads((self.repo / "runs/last.json").read_text())["scenario"], "lab_day")

    def test_it_writes_what_the_command_line_writes(self):
        import subprocess
        self.run_day("lab_day")
        twin = copy_of_the_repo(self.tmp / "twin")
        done = subprocess.run([sys.executable, "-m", "premarket", "run", "lab_day"], cwd=str(twin), capture_output=True, text=True,
                              timeout=120, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(done.returncode, 0, done.stderr)
        mine = json.loads((self.repo / "runs/lab_day/evidence.json").read_text())
        theirs = json.loads((twin / "runs/lab_day/evidence.json").read_text())
        for document in (mine, theirs):
            document.pop("generated_at")
        self.assertEqual(mine, theirs)
        mine_run = json.loads((self.repo / "runs/lab_day/run.json").read_text())
        theirs_run = json.loads((twin / "runs/lab_day/run.json").read_text())
        for document in (mine_run, theirs_run):
            for key in ("run_id", "started_at", "finished_at"):
                document.pop(key)
        self.assertEqual(mine_run, theirs_run)   # the summaries match too: no path of this machine in run.json
        self.assertTrue((self.repo / "runs/lab_day/evidence.md").is_file())

    def test_nothing_the_engine_writes_names_this_machine(self):
        self.run_day()
        self.run_day(phase="post-open")
        for name, text in self.all_text_under(self.repo / "runs").items():
            self.assertNoMachinePaths(text, name)

    def test_the_phase_is_the_one_asked_for(self):
        self.run_day(phase="post-open")
        self.assertEqual(self.get("/api/runs/lab_day").json["run"]["phase"], "post-open")
        self.assertEqual(self.evidence()["phase"], "post-open")
        self.assertEqual({m["phase"] for m in self.evidence()["markets"] if m["is_valid_day"]}, {"in_session"})

    def test_a_second_run_moves_the_first_to_history(self):
        self.run_day()
        self.run_day()
        self.assertEqual(len(list((self.repo / "runs/lab_day/history").iterdir())), 1)

    def test_the_practice_morning_is_judged_at_its_own_clock_and_at_the_time_asked(self):
        answer = self.post("/api/runs/practice/engine")
        self.assertEqual(answer.json["lines"][0]["summary"],
                         "auto-phase run for practice, trading date 2026-11-04, every market judged at 07:45 UTC")
        self.assertEqual(self.items("practice")["10:ENG-003"]["state"], "not_yet_due")
        self.assertEqual(self.get("/api/runs/practice").json["run"]["at"], None)
        answer = self.post("/api/runs/practice/engine", {"at": "14:15"})
        self.assertEqual(answer.json["lines"][0]["summary"],
                         "auto-phase run for practice, trading date 2026-11-04, every market judged at 14:15 UTC")
        self.assertEqual(self.items("practice")["10:ENG-003"]["state"], "discrepancy")
        self.assertEqual(self.get("/api/runs/practice").json["run"]["at"], "14:15")
        self.assertEqual({m["captured_at_utc"] for m in self.get("/api/runs/practice").json["markets"]}, {"2026-11-04T14:15:00Z"})

    def test_the_clock_is_one_line_in_the_activity_feed(self):
        self.post("/api/runs/practice/engine", {"at": "14:15"})
        events = self.get("/api/activity").json["events"]
        self.assertIn("ran steps 1 to 6 for practice at 14:15", [event["text"] for event in events])

    def test_a_time_that_is_not_hh_mm_is_refused_before_anything_runs(self):
        for at in ("7.45", "24:00", "noon", 745, True, ["07:45"], ""):
            answer = self.post("/api/runs/practice/engine", {"at": at})
            self.assertEqual((answer.status, answer.error["code"]), (400, "bad_at"), at)
            self.assertEqual(answer.error["message"], "The time must be written HH:MM, like 07:45.")
        self.assertFalse((self.repo / "runs/practice").exists())

    def test_bad_requests_are_refused_before_anything_runs(self):
        for body, code in (({"until": 0}, "bad_until"), ({"until": 7}, "bad_until"), ({"until": "6"}, "bad_until"),
                           ({"until": True}, "bad_until"), ({"until": 2.5}, "bad_until"), ({"phase": "noon"}, "bad_phase"),
                           ({"phase": 3}, "bad_phase")):
            answer = self.post("/api/runs/lab_day/engine", body)
            self.assertEqual((answer.status, answer.error["code"]), (400, code), body)
        self.assertEqual(self.api("POST", "/api/runs/lab_day/engine", [1]).status, 400)
        self.assertFalse((self.repo / "runs/lab_day").exists())

    def test_a_day_with_a_broken_file_still_runs_and_says_which_check_stopped(self):
        self.copy_day()
        (self.repo / "inputs/second_day/feed_health_check.csv").write_bytes(b"")
        answer = self.post("/api/runs/second_day/engine", {})
        self.assertEqual(answer.status, 200, answer.text)
        self.assertIn("stopped on an error", next(l["summary"] for l in answer.json["lines"] if l["key"] == "checks"))

    def test_two_requests_never_run_the_engine_on_the_same_day_at_once(self):
        from premarket.practice import child
        real = child.cli
        inside, overlap, order = [], [], []

        def slow(app, *arguments):
            inside.append(arguments[1])
            if len(inside) > 1:
                overlap.append(list(inside))
            order.append("in")
            time.sleep(0.4)
            result = real(app, *arguments)
            order.append("out")
            inside.pop()
            return result

        answers = []
        with mock.patch("premarket.practice.child.cli", slow):
            threads = [threading.Thread(target=lambda: answers.append(self.post("/api/runs/lab_day/engine", {"until": 1})))
                       for _ in range(3)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(60)
        self.assertEqual([a.status for a in answers], [200, 200, 200])
        self.assertEqual(overlap, [])
        self.assertEqual(order, ["in", "out"] * 3)
        self.assertEqual(len(list((self.repo / "runs/lab_day/history").iterdir())), 2)

    def test_different_days_do_not_wait_for_each_other(self):
        from premarket.practice import child
        real = child.cli
        both_inside = threading.Barrier(2, timeout=30)      # each call waits here for the other: they must be inside together

        def together(app, *arguments):
            both_inside.wait()
            return real(app, *arguments)

        answers = []
        with mock.patch("premarket.practice.child.cli", together):
            threads = [threading.Thread(target=lambda day=day: answers.append(self.post("/api/runs/%s/engine" % day, {"until": 1})))
                       for day in ("lab_day", "sample_day")]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(60)
        self.assertEqual(sorted(a.status for a in answers), [200, 200])      # a day that waited for the other would break the barrier

    def test_reading_a_run_waits_for_the_engine_to_finish_with_it(self):
        from premarket.practice import child
        real = child.cli
        writing = threading.Event()

        def slow(app, *arguments):
            writing.set()
            time.sleep(0.5)
            return real(app, *arguments)

        with mock.patch("premarket.practice.child.cli", slow):
            writer = threading.Thread(target=lambda: self.post("/api/runs/lab_day/engine", {}))
            writer.start()
            self.assertTrue(writing.wait(30))        # the engine is at work: the read below has to wait for it
            state = self.get("/api/runs/lab_day").json
            writer.join(60)
        self.assertEqual(statuses(state), ["done"] * 6 + ["idle"] * 10)   # never half a run


class FreshProcess(ServerCase):
    """Traders change the engine's own files while the app runs. Every command must see the change at once."""

    RULE = "workshop/finished/chapter-3/premarket/checks/check_03_borrow.py"
    UNBUILT_RULE = "workshop/unbuilt/chapter-3/premarket/checks/check_03_borrow.py"

    def setUp(self):
        super().setUp()
        self.take_the_rule_out()      # each test starts with the borrow check without its rule, as after `lab unbuild 3`

    def take_the_rule_out(self):
        shutil.copyfile(str(self.repo / self.UNBUILT_RULE), str(self.repo / "premarket/checks/check_03_borrow.py"))

    def put_the_rule_in_place(self):
        shutil.copyfile(str(self.repo / self.RULE), str(self.repo / "premarket/checks/check_03_borrow.py"))
        settings.change_setting(self.repo / "config", "borrow.min_approval_ratio", 0.9, "Ana Silva")   # the limit is empty until a person sets it

    def state_of_morgan(self):
        return self.items()["3:J.P. Morgan"]["state"]

    def test_a_check_changed_while_the_app_runs_is_the_check_that_runs(self):
        self.run_day()
        self.assertEqual(self.state_of_morgan(), "missing_evidence")    # no approval-ratio rule yet, and no limit: no verdict
        self.put_the_rule_in_place()                                      # the rule and the limit are in place, the app is not restarted
        self.run_day()
        self.assertEqual(self.state_of_morgan(), "discrepancy")
        item = next(i for c in self.get("/api/runs/lab_day").json["checks"] if c["check_id"] == "3" for i in c["items"] if i["item_id"] == "3:J.P. Morgan")
        self.assertEqual(item["state"], "discrepancy")
        self.assertEqual(item["evidence"][0]["file"], "borrow_check.csv")

    def test_and_so_does_a_check_that_is_taken_away_again(self):
        self.put_the_rule_in_place()
        self.run_day()
        self.assertEqual(self.state_of_morgan(), "discrepancy")
        self.take_the_rule_out()
        self.run_day()
        self.assertEqual(self.state_of_morgan(), "completed")           # a limit is set and the rule is not there to use it

    def test_the_thresholds_are_read_fresh_too(self):
        self.put_the_rule_in_place()
        self.run_day()
        self.assertEqual(self.state_of_morgan(), "discrepancy")
        thresholds = json.loads((self.repo / "config/thresholds.json").read_text())
        thresholds["borrow"]["min_approval_ratio"] = 0.5
        (self.repo / "config/thresholds.json").write_text(json.dumps(thresholds))
        self.run_day()
        self.assertEqual(self.state_of_morgan(), "completed")

    def test_cite_sees_the_changed_check_too(self):
        self.run_day()
        self.write_findings()
        self.assertTrue(self.post("/api/runs/lab_day/cite").json["passed"])
        self.put_the_rule_in_place()
        answer = self.post("/api/runs/lab_day/cite").json
        self.assertEqual(self.state_of_morgan(), "discrepancy")          # cite rebuilds the evidence sheet
        self.assertFalse(answer["passed"])                                 # and the old findings do not cover the new flag
        self.assertIn("3:J.P. Morgan", answer["report"] + json.dumps(answer["result"]))

    def test_recheck_sees_the_changed_check_too(self):
        self.run_day()
        self.run_day()   # the run before goes to history, and is what the recheck compares with
        self.put_the_rule_in_place()
        report = self.post("/api/runs/lab_day/recheck").json["report"]
        self.assertIn("`3:J.P. Morgan`: missing_evidence -> discrepancy", report)

    def test_score_sees_the_changed_check_too(self):
        unbuilt = (self.repo / "premarket/checks/check_03_borrow.py").read_bytes()
        start_thresholds = (self.repo / "config/thresholds.json").read_bytes()
        self.put_the_rule_in_place()
        self.run_day()
        evidence = self.evidence()
        golden = {"check_states": {c["check_id"]: c["state"] for c in evidence["checks"]},
                  "item_states": {i["item_id"]: i["state"] for c in evidence["checks"] for i in c["items"]}}
        (self.repo / "evals/golden/lab_day.engine.json").write_text(json.dumps(golden), encoding="utf-8")
        self.assertEqual(self.post("/api/runs/lab_day/score").json["lines"][1], {"label": "Engine item states", "got": 91, "of": 91})
        (self.repo / "premarket/checks/check_03_borrow.py").write_bytes(unbuilt)
        (self.repo / "config/thresholds.json").write_bytes(start_thresholds)
        self.assertEqual(self.post("/api/runs/lab_day/score").json["lines"][1], {"label": "Engine item states", "got": 89, "of": 91})
        self.put_the_rule_in_place()
        self.assertEqual(self.post("/api/runs/lab_day/score").json["lines"][1], {"label": "Engine item states", "got": 91, "of": 91})

    def test_every_command_is_a_new_process_in_the_repo_folder_with_no_shell(self):
        import subprocess
        from premarket.practice import child
        seen = []
        real = subprocess.run

        def spy(arguments, **options):
            seen.append((arguments, options))
            return real(arguments, **options)

        self.run_day()
        self.write_findings()
        with mock.patch.object(child.subprocess, "run", spy):
            self.post("/api/runs/lab_day/engine", {"until": 2, "phase": "post-open"})
            self.post("/api/runs/lab_day/cite")
            self.post("/api/runs/lab_day/recheck")
            self.post("/api/runs/lab_day/score")
        self.assertEqual([arguments[3] for arguments, _ in seen], ["run", "cite", "recheck", "score"])
        for arguments, options in seen:
            self.assertEqual(arguments[:3], [sys.executable, "-m", "premarket"])
            self.assertTrue(all(isinstance(word, str) for word in arguments))
            self.assertFalse(options.get("shell"))
            self.assertEqual(os.path.realpath(options["cwd"]), os.path.realpath(str(self.repo)))
            self.assertEqual(options["env"]["PYTHONDONTWRITEBYTECODE"], "1")
            self.assertNotIn("PYTHONPATH", options["env"])
            self.assertIsNotNone(options["timeout"])
        self.assertEqual(seen[0][0][4:], ["lab_day", "--until", "2", "--phase", "post-open"])

    def test_a_run_that_takes_too_long_is_stopped_and_said_plainly(self):
        from premarket.practice import child
        with mock.patch.object(child, "ENGINE_TIMEOUT", 0.001):
            answer = self.post("/api/runs/lab_day/engine", {})
        self.assertEqual((answer.status, answer.error["code"]), (503, "engine_timeout"))
        self.assertTrue(answer.error["message"].startswith("The engine did not finish in "))
        self.assertEqual(self.get("/api/meta").status, 200)
        self.assertEqual(self.post("/api/runs/lab_day/engine", {"until": 1}).status, 200)   # and the day is not stuck

    def test_a_run_that_fails_says_what_the_command_said(self):
        shutil.rmtree(str(self.repo / "config"))
        answer = self.post("/api/runs/lab_day/engine", {})
        self.assertEqual((answer.status, answer.error["code"]), (409, "run_failed"))
        self.assertTrue(answer.error["message"].startswith("The run could not finish: "))
        self.assertNotIn("Traceback", answer.text)
        self.assertNoMachinePaths(answer.text)

    def test_the_app_process_never_loads_the_code_that_computes(self):
        script = (
            "import json, sys, urllib.request\n"
            "from premarket.practice import create_server\n"
            "run = create_server(sys.argv[1], 0, interval=0.1).start()\n"
            "def call(method, path, body=None):\n"
            "    headers = {'Content-Type': 'application/json', 'X-App-Token': run.app.token}\n"
            "    data = json.dumps(body).encode() if body is not None else None\n"
            "    return urllib.request.urlopen(urllib.request.Request(run.url + path, data=data, method=method, headers=headers)).read()\n"
            "for path in ('/api/meta', '/api/today', '/api/runs/lab_day', '/api/ready', '/api/source?path=agent.json'):\n"
            "    call('GET', path)\n"
            "call('POST', '/api/runs/lab_day/engine', {})\n"
            "call('POST', '/api/runs/lab_day/recheck', {})\n"
            "call('POST', '/api/runs/lab_day/score', {})\n"
            "call('GET', '/api/runs/lab_day')\n"
            "loaded = sorted(name for name in sys.modules if name.startswith('premarket.') and any(part in\n"
            "                ('checks', 'steps', 'runner', 'correlate', 'context', 'verify', 'diffing', 'score', 'report', 'items') for part in name.split('.')[1:]))\n"
            "run.stop()\n"
            "print(json.dumps(loaded))\n")
        import subprocess
        done = subprocess.run([sys.executable, "-c", script, str(self.repo)], cwd=str(self.repo), capture_output=True, text=True,
                              timeout=120, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PREMARKET_ACTIVITY="off"))
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout.strip().splitlines()[-1]), [])

    def test_the_app_never_imports_the_code_it_would_have_to_reload(self):
        import ast
        base = support.REPO_ROOT / "premarket" / "practice"
        computing = {"pipeline.steps", "checks", "pipeline.runner", "pipeline.correlate", "core.context", "review.verify", "pipeline.diffing",
                     "days.score", "pipeline.report", "core.items"}
        for path in sorted(base.glob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else (
                    [node.module] + [node.module + "." + a.name for a in node.names]
                    if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module else [])
                for name in names:
                    parts = name.split(".")
                    self.assertFalse(parts[0] == "premarket" and len(parts) > 1 and (parts[1] in computing or ".".join(parts[1:3]) in computing),
                                     "%s imports %s" % (path.name, name))


class Cite(ServerCase):
    def test_before_the_agent_has_written_findings_it_says_so(self):
        self.run_day()
        answer = self.post("/api/runs/lab_day/cite")
        self.assertEqual((answer.status, answer.error["code"]), (409, "no_findings"))
        self.assertEqual(answer.error["message"], "The agent has not written findings for this day yet, so there is nothing to check.")
        self.assertFalse((self.repo / "runs/lab_day/citation_check.json").exists())

    def test_clean_findings_pass_and_the_report_is_what_the_command_line_prints(self):
        self.run_day()
        self.write_findings()
        answer = self.post("/api/runs/lab_day/cite").json
        self.assertTrue(answer["ok"] and answer["passed"])
        self.assertEqual(answer["result"], json.loads((self.repo / "runs/lab_day/citation_check.json").read_text()))
        self.assertTrue(answer["report"].startswith("Cite check: lab_day (runs/lab_day/findings.json)"))
        self.assertIn("Result: PASS", answer["report"])
        self.assertTrue(answer["report"].endswith("Written: runs/lab_day/citation_check.json"))
        self.assertNoMachinePaths(answer["report"], "the cite report")
        import subprocess
        done = subprocess.run([sys.executable, "-m", "premarket", "cite", "lab_day"], cwd=str(self.repo), capture_output=True, text=True,
                              timeout=120, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(done.stdout.rstrip("\n"), answer["report"])   # the app shows what the command prints

    def test_findings_that_do_not_hold_fail_and_the_report_says_which_rule(self):
        self.run_day()
        document = self.write_findings()
        document["findings"][0]["citations"][0]["line"] = 999
        (self.repo / "runs/lab_day/findings.json").write_text(json.dumps(document))
        answer = self.post("/api/runs/lab_day/cite").json
        self.assertTrue(answer["ok"])
        self.assertFalse(answer["passed"])
        self.assertIn("Result: FAIL", answer["report"])
        self.assertTrue(answer["result"]["failures"])

    def test_findings_that_are_not_json_fail_in_plain_words(self):
        self.run_day()
        (self.repo / "runs/lab_day/findings.json").write_text("{oops", encoding="utf-8")
        answer = self.post("/api/runs/lab_day/cite").json
        self.assertFalse(answer["passed"])
        self.assertIn("not valid JSON", answer["report"])

    def test_it_uses_the_phase_of_the_run_on_record(self):
        self.run_day(phase="post-open")
        self.write_findings()
        self.assertTrue(self.post("/api/runs/lab_day/cite").json["passed"])
        self.assertEqual(self.evidence()["phase"], "post-open")
        self.assertEqual(self.post("/api/runs/lab_day/cite", {"phase": "bogus"}).status, 400)


class Recheck(ServerCase):
    def test_the_first_recheck_has_nothing_to_compare_with_and_a_later_one_lists_what_changed(self):
        first = self.post("/api/runs/practice/recheck").json
        self.assertIn("There is no earlier run to compare with", first["report"])
        self.assertTrue(first["report"].endswith("Written: runs/practice/changes.md"))
        self.assertTrue((self.repo / "runs/practice/changes.md").is_file())
        self.put("/api/scenarios/practice/cell", {"by": "Ana Silva", "path": "borrow_check.csv", "line": 6, "column": "BorrowUtilisationStats.ApprovedBorrowDollars",
                                                  "value": ""})
        second = self.post("/api/runs/practice/recheck").json["report"]
        self.assertIn("`3:Barclays`: completed -> missing_evidence", second)
        self.assertNoMachinePaths(second)
        self.assertEqual(self.get("/api/runs/practice").json["changes"], (self.repo / "runs/practice/changes.md").read_text())


class RecheckAt(ServerCase):
    def test_a_recheck_at_1415_lists_the_order_router_turning_from_not_yet_due_to_a_discrepancy(self):
        self.run_day("practice")
        report = self.post("/api/runs/practice/recheck", {"at": "14:15"}).json["report"]
        self.assertIn("`10:ENG-003`: not_yet_due -> discrepancy", report)
        self.assertEqual(self.get("/api/runs/practice").json["run"]["at"], "14:15")

    def test_a_bad_time_is_refused(self):
        answer = self.post("/api/runs/practice/recheck", {"at": "25:00"})
        self.assertEqual((answer.status, answer.error["code"]), (400, "bad_at"))


class Score(ServerCase):
    def test_a_day_with_answer_keys_is_scored_and_the_lines_are_parsed(self):
        self.run_day("worst_case")
        answer = self.post("/api/runs/worst_case/score").json
        self.assertTrue(answer["ok"])
        labels = [line["label"] for line in answer["lines"]]
        self.assertEqual(labels[:2], ["Engine check states", "Engine item states"])
        for line in answer["lines"]:
            self.assertTrue(isinstance(line["got"], int) and isinstance(line["of"], int) and line["got"] <= line["of"])
        self.assertTrue(answer["report"].startswith("Scorecard: worst_case"))
        self.assertTrue(answer["report"].endswith("Written: runs/worst_case/scorecard.md"))
        self.assertEqual(self.get("/api/runs/worst_case").json["scorecard"]["lines"], answer["lines"])
        self.assertNoMachinePaths(answer["report"])

    def test_a_day_without_an_answer_key_says_so_and_has_no_lines(self):
        self.copy_day()
        answer = self.post("/api/runs/second_day/score").json
        self.assertEqual(answer["lines"], [])
        self.assertIn("no golden file evals/golden/second_day.engine.json", answer["report"])
        self.assertNoMachinePaths(answer["report"])

    def test_the_agent_part_is_scored_when_findings_and_a_key_exist(self):
        self.run_day("worst_case")
        (self.repo / "runs/worst_case/findings.json").write_text(json.dumps({"scenario": "worst_case", "findings": [], "reviewed": []}))
        labels = [line["label"] for line in self.post("/api/runs/worst_case/score").json["lines"]]
        self.assertIn("Findings covered", labels)


class Decisions(ServerCase):
    def setUp(self):
        super().setUp()
        self.run_day()
        self.write_draft("Broker.md")
        self.write_draft("Financing & Stock Loan.md", "# Another\n")
        self.passed_cite_check()

    def decide(self, **change):
        body = {"draft": "Broker.md", "by": "Ana Ruiz", "decision": "approved", "note": ""}
        body.update(change)
        return self.post("/api/runs/lab_day/approvals", body)

    def records(self):
        path = self.repo / "runs/lab_day/approvals.json"
        return json.loads(path.read_text()) if path.is_file() else []

    def test_a_person_approves_a_draft_and_the_record_keeps_the_text_they_saw(self):
        answer = self.decide(note="Checked with the broker.")
        record = answer.json["record"]
        self.assertTrue(answer.json["ok"])
        self.assertEqual((record["draft"], record["decision"], record["by"], record["note"]),
                         ("Broker.md", "approved", "Ana Ruiz", "Checked with the broker."))
        import hashlib
        self.assertEqual(record["sha256"], hashlib.sha256((self.repo / "runs/lab_day/drafts/Broker.md").read_bytes()).hexdigest())
        self.assertRegex(record["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(self.records(), [record])

    def test_it_is_the_same_record_as_premarket_approve_writes(self):
        self.decide()
        other = copy_of_the_repo(self.tmp / "twin")
        for kind, source in (("lab_day", None),):
            support.run_cli("run", "lab_day", "--inputs-dir", str(other / "inputs"), "--runs-dir", str(other / "runs"))
        (other / "runs/lab_day/drafts").mkdir()
        (other / "runs/lab_day/drafts/Broker.md").write_text((self.repo / "runs/lab_day/drafts/Broker.md").read_text())
        support.passed_cite_check(other / "runs", "lab_day", other / "inputs")   # the command uses the default config
        code, _ = support.run_cli("approve", "lab_day", "Broker.md", "--by", "Ana Ruiz", "--inputs-dir", str(other / "inputs"),
                                  "--runs-dir", str(other / "runs"))
        self.assertEqual(code, 0)
        mine, theirs = self.records()[0], json.loads((other / "runs/lab_day/approvals.json").read_text())[0]
        self.assertEqual(sorted(mine), sorted(theirs))
        for key in ("draft", "sha256", "decision", "by", "note"):
            self.assertEqual(mine[key], theirs[key], key)

    def test_a_rejection_and_a_second_decision_are_both_kept_in_order(self):
        self.decide(decision="rejected", note="Wrong broker.")
        self.decide(decision="approved")
        self.assertEqual([r["decision"] for r in self.records()], ["rejected", "approved"])
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(state["drafts"][0]["decision"]["decision"], "approved")   # the latest one counts

    def test_a_draft_name_with_spaces_and_symbols_works(self):
        answer = self.decide(draft="Financing & Stock Loan.md")
        self.assertEqual(answer.status, 200)
        self.assertEqual(self.decide(draft="Financing & Stock Loan").status, 200)   # the same name without .md

    def test_a_name_is_needed_and_nothing_is_recorded_without_one(self):
        for by in ("", "   ", None, 5, [], "\t\n"):
            answer = self.decide(by=by)
            self.assertEqual((answer.status, answer.error["code"]), (400, "name_needed"), by)
            self.assertEqual(answer.error["message"], "Type your name to record a decision. Nothing was recorded.")
        self.assertEqual(self.post("/api/runs/lab_day/approvals", {"draft": "Broker.md", "decision": "approved"}).status, 400)
        self.assertEqual(self.records(), [])

    def test_a_placeholder_is_not_a_name_for_a_decision_or_a_confirmation(self):
        for by in ("NAME", "name", "Your name", "your_name", "<name>", "  YourName "):
            answer = self.decide(by=by)
            self.assertEqual((answer.status, answer.error["code"]), (400, "name_needed"), by)
            self.assertEqual(answer.error["message"], "Put your own name, not %s. Nothing was recorded." % by.strip())
            confirmed = self.post("/api/runs/lab_day/confirmations", {"item_id": "5:BorrowRunner_UBS", "decision": "confirmed", "by": by})
            self.assertEqual((confirmed.status, confirmed.error["code"]), (400, "name_needed"), by)
        self.assertEqual(self.records(), [])
        self.assertEqual(self.decide(by="Nameer Khan").status, 200)    # a name that only starts with one is a name

    def test_the_name_is_stripped_and_bounded(self):
        self.assertEqual(self.decide(by="  Ana Ruiz  ").json["record"]["by"], "Ana Ruiz")
        self.assertEqual(self.decide(by="A" * 81).status, 400)
        self.assertEqual(self.decide(by="Ana\x00").status, 400)

    def test_a_bad_decision_note_or_draft_is_refused_and_nothing_is_recorded(self):
        for change, code, status in (({"decision": "maybe"}, "bad_decision", 400), ({"decision": None}, "bad_decision", 400),
                                     ({"decision": "APPROVED"}, "bad_decision", 400), ({"note": 5}, "bad_note", 400),
                                     ({"note": "x" * 501}, "bad_note", 400), ({"draft": "Nope.md"}, "draft_not_found", 404),
                                     ({"draft": ""}, "draft_not_found", 404), ({"draft": None}, "draft_not_found", 404),
                                     ({"draft": "../findings.json"}, "draft_not_found", 404),
                                     ({"draft": "drafts/Broker.md"}, "draft_not_found", 404),
                                     ({"draft": "../../inputs/lab_day/context/handover.md"}, "draft_not_found", 404),
                                     ({"draft": str(self.repo / "runs/lab_day/drafts/Broker.md")}, "draft_not_found", 404),
                                     ({"sha256": 5}, "bad_sha256", 400)):
            answer = self.decide(**change)
            self.assertEqual((answer.status, answer.error["code"]), (status, code), change)
            self.assertTrue(answer.error["message"].endswith("Nothing was recorded."), answer.error)
        self.assertEqual(self.records(), [])

    def test_a_draft_that_changed_since_it_was_opened_is_not_approved(self):
        import hashlib
        shown = hashlib.sha256((self.repo / "runs/lab_day/drafts/Broker.md").read_bytes()).hexdigest()
        (self.repo / "runs/lab_day/drafts/Broker.md").write_text("# To Broker\n\nA different text.\n")
        answer = self.decide(sha256=shown)
        self.assertEqual((answer.status, answer.error["code"]), (409, "draft_changed"))
        self.assertEqual(self.records(), [])
        fresh = hashlib.sha256((self.repo / "runs/lab_day/drafts/Broker.md").read_bytes()).hexdigest()
        answer = self.decide(sha256=fresh)
        self.assertEqual((answer.status, answer.error["code"]), (409, "approval_blocked"))   # not cite-checked yet
        self.assertIn("This draft changed after the last cite check", answer.error["message"])
        self.passed_cite_check()
        self.assertEqual(self.decide(sha256=fresh).status, 200)

    def test_unreadable_decisions_on_record_are_not_overwritten(self):
        (self.repo / "runs/lab_day/approvals.json").write_text('{"not": "a list"}')
        answer = self.decide()
        self.assertEqual((answer.status, answer.error["code"]), (409, "approvals_unreadable"))
        self.assertEqual((self.repo / "runs/lab_day/approvals.json").read_text(), '{"not": "a list"}')
        self.assertNoMachinePaths(answer.text)

    def test_a_decision_changes_no_other_file_of_the_run(self):
        before = self.all_text_under(self.repo / "runs/lab_day")
        self.decide()
        after = self.all_text_under(self.repo / "runs/lab_day")
        self.assertEqual(sorted(set(after) - set(before)), ["approvals.json"])
        self.assertEqual({k: v for k, v in after.items() if k != "approvals.json"}, before)


if __name__ == "__main__":
    unittest.main()
