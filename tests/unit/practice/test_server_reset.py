"""The reset from the app (GET and POST /api/reset): what it would put back and remove, who may press it and when, the start state
after it, the one line it leaves as the start of the new record, and what the app itself lets go of (the feed, the last run, the
terminal's program)."""
from __future__ import annotations

import json
import os
import queue
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from premarket.agent import stage as agent_stage
from premarket.launch import lab
from premarket.practice import routes
from premarket.practice import terminal as terminal_module
from premarket.practice.common import ApiError
from server_support import ServerCase, fake_claude, wait_for

BORROW = "borrow.min_approval_ratio"
ANA = {"by": "Ana Silva"}
TEXT = "put the workshop back to its start state: the runs, the decisions and the record of blocks before it are gone"


class ResetCase(ServerCase):
    def preview(self):
        answer = self.get("/api/reset")
        self.assertEqual(answer.status, 200, answer.text)
        return answer.json

    def reset(self, body=ANA):
        return self.post("/api/reset", body)

    def limit(self):
        return json.loads((self.repo / "config" / "thresholds.json").read_text(encoding="utf-8"))["borrow"]["min_approval_ratio"]

    def hook(self, **record):
        """One line in the hook's log, as the guard writes it for a call."""
        (self.repo / "runs").mkdir(exist_ok=True)
        with open(str(self.repo / "runs" / ".activity.jsonl"), "a", encoding="utf-8") as log:
            log.write(json.dumps(dict({"ts": "2026-11-17T10:00:00Z", "session": "t1", "session_id": "t1", "reason": None, "agent": None},
                                      **record)) + "\n")

    def feed(self, after=0):
        return self.get("/api/activity?after=%d" % after).json

    def texts(self):
        return [event["text"] for event in self.feed()["events"]]

    def log_lines(self):
        path = self.repo / "runs" / ".activity.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.is_file() else []

    def nothing_was_reset(self):
        self.assertTrue((self.repo / "runs" / "practice" / "run.json").is_file())
        self.assertTrue((self.repo / "config" / "people.json").is_file())


class TheReset(ResetCase):
    def test_it_says_first_what_it_would_put_back_what_it_would_remove_and_which_record_goes_and_changes_nothing(self):
        self.assertEqual(self.preview(), {"replaces": [], "removes": ["config/people.json"], "record": []})   # the people a test case registers
        self.assertEqual(self.put("/api/settings", {"key": BORROW, "value": 0.85, "by": "Ana Silva"}).status, 200)
        self.run_day("practice")
        self.hook(tool="Bash", summary="python3 -m premarket approve practice Broker.md --by Ana", blocked=True, reason="Only a named person approves.")
        self.post("/api/board/decision", {"market": "XLON", "decision": "hold", "by": "Ana Silva"})
        seen = self.preview()
        self.assertEqual(seen["replaces"], ["config/thresholds.json"])
        self.assertEqual(seen["removes"], ["config/people.json", "runs/"])
        self.assertIn("runs/.activity.jsonl", seen["record"])                    # the record of calls and blocks goes with the runs
        self.assertEqual([path for path in seen["record"] if not (self.repo / path).is_file()], [])
        self.assertEqual(self.limit(), 0.85)                                    # looking changes nothing
        self.nothing_was_reset()

    def test_it_asks_for_the_name_of_the_person_who_resets_and_does_nothing_without_one(self):
        self.run_day("practice")
        for body, sentence in (({}, "Say who makes this change, with your own name. Nothing was changed."),
                               (None, "Say who makes this change, with your own name. Nothing was changed."),
                               ({"by": "  "}, "Say who makes this change, with your own name. Nothing was changed."),
                               ({"by": "NAME"}, "Put your own name, not NAME. Nothing was changed.")):
            answer = self.reset(body)
            self.assertEqual((answer.status, answer.error["code"], answer.error["message"]), (400, "name_needed", sentence), body)
        self.nothing_was_reset()

    def test_it_puts_the_start_state_back_the_limit_unset_nobody_registered_and_no_run(self):
        self.put("/api/settings", {"key": BORROW, "value": 0.85, "by": "Ana Silva"})
        self.run_day("practice")
        answer = self.reset()
        self.assertEqual(answer.status, 200, answer.text)
        self.assertEqual((answer.json["ok"], answer.json["by"]), (True, "Ana Silva"))
        self.assertIn("removed config/people.json", answer.json["changed"])
        self.assertIsNone(self.limit())
        self.assertFalse((self.repo / "config" / "people.json").exists())
        self.assertEqual([path.name for path in (self.repo / "runs").iterdir()], [".activity.jsonl"])     # the new record, and no run
        self.assertEqual(self.preview(), {"replaces": [], "removes": ["runs/"], "record": ["runs/.activity.jsonl"]})
        self.assertIsNone(self.get("/api/runs/practice").json["run"])           # the app shows no run after it

    def test_it_passes_the_same_checks_as_every_other_write_a_call_without_the_token_is_refused(self):
        answer = self.api("POST", "/api/reset", ANA, token=False)
        self.assertEqual(answer.status, 403, answer.text)
        self.assertTrue((self.repo / "config" / "people.json").is_file())


class TheRecordOfAReset(ResetCase):
    """A reset removes the record of calls, blocks and decisions with the runs, so it leaves the first line of the new one."""

    def test_the_first_line_of_the_new_log_and_of_the_feed_says_who_reset_when_and_what_was_removed(self):
        self.put("/api/settings", {"key": BORROW, "value": 0.85, "by": "Ana Silva"})
        self.run_day("practice")
        refused = "python3 -m premarket approve practice Broker.md --by Ana"
        self.hook(tool="Bash", summary=refused, blocked=True, reason="Only a named person approves.")
        wait_for(lambda: "was blocked from running %s" % refused in self.texts())
        before = self.feed()
        page = self.app.bus.subscribe()
        started = datetime.now(timezone.utc).replace(microsecond=0)
        self.assertEqual(self.reset().status, 200)
        lines = self.log_lines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(sorted(lines[0]), ["by", "kind", "removed", "replaced", "ts"])
        self.assertEqual((lines[0]["kind"], lines[0]["by"], lines[0]["replaced"]), ("reset", "Ana Silva", ["config/thresholds.json"]))
        self.assertEqual([name for name in ("config/people.json", "runs/.activity.jsonl", "runs/practice") if name not in lines[0]["removed"]], [])
        self.assertGreaterEqual(datetime.strptime(lines[0]["ts"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc), started)
        after = self.feed()
        self.assertEqual(len(after["events"]), 1)                              # the old events are gone, and this is the first new one
        event = after["events"][0]
        self.assertEqual((event["source"], event["actor"], event["kind"], event["text"], event["seq"], event["blocked"]),
                         ("person", "Ana Silva", "command", TEXT, before["next"], False))
        self.assertIn("Removed: ", event["detail"])
        self.assertIn("runs/practice", event["detail"])
        self.assertIn("Put back as shipped: config/thresholds.json.", event["detail"])
        self.assertNotIn("run", event)
        told = []
        while True:
            try:
                told.append(page.messages.get_nowait()[:2])
            except queue.Empty:
                break
        self.assertIn(("reset", {"next": before["next"]}), told)               # every open page drops what it holds

    def test_the_line_is_still_the_start_of_the_record_when_the_app_starts_again_and_after_what_comes_next(self):
        from premarket.practice.app import App
        self.run_day("practice")
        self.assertEqual(self.reset().status, 200)
        self.hook(tool="Read", summary="CLAUDE.md", path="CLAUDE.md", blocked=False)      # the new log goes on after the line
        wait_for(lambda: self.texts() == [TEXT, "read CLAUDE.md"])
        again = App(self.repo)
        again.watcher.look_at_log()
        self.assertEqual([(event["source"], event["actor"], event["text"]) for event in again.store.since(0)[0]],
                         [("person", "Ana Silva", TEXT), ("hook", "agent", "read CLAUDE.md")])

    def test_the_line_is_not_taken_for_an_agent_at_work(self):
        self.run_day("practice")
        self.assertEqual(self.reset().status, 200)
        self.assertIsNone(lab.seconds_since_the_agent_acted(self.repo))        # the finished example can be loaded straight after


class WhatTheAppLetsGoOf(ResetCase):
    def test_the_last_run_is_forgotten(self):
        program = fake_claude(self.tmp / "bin", [json.dumps({"type": "system", "subtype": "init", "session_id": "s1"}),
                                                 json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "Done."})])
        self.app.agent.executable = str(program)
        self.run_day("practice")
        self.assertEqual(self.post("/api/agent/start", {"scenario": "practice"}).status, 202)
        ended = wait_for(lambda: self.get("/api/agent").json["running"] is False and self.get("/api/agent").json, timeout=20)
        self.assertEqual((ended["scenario"], ended["exit_code"]), ("practice", 0))
        self.assertEqual(self.reset().status, 200)
        now = self.get("/api/agent").json
        self.assertEqual((now["running"], now["scenario"], now["started_at"], now["finished_at"], now["last_text"]),
                         (False, None, None, None, None))
        self.assertEqual(self.texts(), [TEXT])

    @unittest.skipUnless(terminal_module.available(), "the terminal needs macOS or Linux")
    def test_the_terminals_program_is_stopped_and_the_next_opening_is_a_new_one_on_a_clean_screen(self):
        folder = self.tmp / "terminal_bin"
        folder.mkdir()
        (folder / "claude").write_text("#!/bin/sh\necho \"conversation of $$\"\nwhile read line; do echo \"got:$line\"; done\n", encoding="utf-8")
        (folder / "claude").chmod(0o755)
        for patcher in (mock.patch.dict(os.environ, {"PATH": str(folder) + os.pathsep + os.environ.get("PATH", os.defpath)}),
                        mock.patch.object(terminal_module, "INSTALL_PLACES", ())):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(self.app.terminal.stop)

        def screen():
            return "".join(chunk["data"] for chunk in self.get("/api/terminal").json["chunks"])
        first = self.post("/api/terminal/start", {"cols": 80, "rows": 24, "command": "claude"}).json
        self.assertTrue(first["running"])
        wait_for(lambda: "conversation of %d" % first["pid"] in screen())
        self.assertEqual(self.reset().status, 200)
        stopped = self.get("/api/terminal").json
        self.assertEqual((stopped["running"], stopped["pid"], stopped["command"], stopped["chunks"]), (False, None, None, []))
        again = self.post("/api/terminal/start", {"cols": 80, "rows": 24, "command": "claude"}).json
        self.assertTrue(again["running"])
        self.assertNotEqual(again["pid"], first["pid"])
        wait_for(lambda: "conversation of %d" % again["pid"] in screen())
        self.assertNotIn("conversation of %d" % first["pid"], screen())                   # nothing of the old session is left to read


class NothingIsResetWhileSomethingWorks(ResetCase):
    def start_the_agents(self, day):
        program = fake_claude(self.tmp / "bin", [], hold=True)
        self.app.agent.executable = str(program)
        self.assertEqual(self.post("/api/agent/start", {"scenario": day}).status, 202)
        self.addCleanup(lambda: (self.tmp / "bin" / "release").write_text("x"))

    def test_it_is_refused_while_the_agents_work_whichever_day_they_work_on_and_nothing_is_let_go_of(self):
        for day in ("practice", "lab_day"):
            self.run_day(day)
        self.start_the_agents("lab_day")
        before = self.feed()
        self.assertTrue(before["events"])
        answer = self.reset()
        self.assertEqual((answer.status, answer.error["code"], answer.error["message"]),
                         (409, "agent_busy", "The agents are working on lab_day. Wait for them to finish. Nothing was reset."))
        self.nothing_was_reset()
        self.assertTrue((self.repo / "runs" / "lab_day" / "run.json").is_file())
        self.assertEqual(self.feed()["events"], before["events"])
        self.assertTrue(self.get("/api/agent").json["running"])

    def test_it_is_refused_while_a_run_that_this_app_did_not_start_works_and_not_for_a_status_a_dead_run_left(self):
        self.run_day("practice")
        self.run_day("worst_case")
        agent_stage.write_status(self.repo, "worst_case", agent_stage.NOT_STARTED, agent_stage.STARTING)     # as a run says when it begins
        answer = self.reset()
        self.assertEqual((answer.status, answer.error["code"], answer.error["message"]),
                         (409, "agent_busy", "The agents are working on worst_case. Wait for them to finish. Nothing was reset."))
        self.nothing_was_reset()
        ago = lambda **gone: datetime.now(timezone.utc) - timedelta(**gone)
        agent_stage.write_status(self.repo, "worst_case", agent_stage.NOT_STARTED, agent_stage.STARTING, now=ago(minutes=5))
        self.assertEqual(self.reset().status, 409)                             # begun five minutes ago, and the log cannot say more
        self.hook(tool="Read", summary="inputs/worst_case/alerts_check.csv", blocked=False, ts=ago(seconds=10).strftime("%Y-%m-%dT%H:%M:%SZ"))
        self.assertEqual(self.reset().status, 409)                             # a call ten seconds ago: it is at work
        (self.repo / "runs" / ".activity.jsonl").unlink()
        self.hook(tool="Read", summary="inputs/worst_case/alerts_check.csv", blocked=False, ts=ago(minutes=3).strftime("%Y-%m-%dT%H:%M:%SZ"))
        agent_stage.write_status(self.repo, "practice", agent_stage.NOT_STARTED, agent_stage.STARTING, now=ago(hours=2))
        self.assertEqual(self.reset().status, 200)                             # silent for three minutes: a run that died left that status

    def test_a_check_or_a_decision_under_way_is_waited_for(self):
        self.run_day("practice")
        held, release = threading.Event(), threading.Event()

        def a_check():
            with self.app.day_lock("practice"):
                held.set()
                release.wait(10)
        check = threading.Thread(target=a_check)
        check.start()
        self.addCleanup(release.set)
        self.assertTrue(held.wait(5))
        threading.Timer(0.5, release.set).start()
        began = time.monotonic()
        answer = self.reset()
        self.assertEqual(answer.status, 200, answer.text)
        self.assertGreaterEqual(time.monotonic() - began, 0.4)                 # it waited for the day
        check.join(5)

    def test_one_that_does_not_end_in_time_refuses_the_reset_and_nothing_is_removed(self):
        self.run_day("practice")
        held, release = threading.Event(), threading.Event()

        def a_long_check():
            with self.app.day_lock("practice"):
                held.set()
                release.wait(10)
        check = threading.Thread(target=a_long_check)
        check.start()
        self.addCleanup(lambda: (release.set(), check.join(5)))
        self.assertTrue(held.wait(5))
        with mock.patch.object(routes, "RESET_WAIT", 0.3):
            answer = self.reset()
        self.assertEqual((answer.status, answer.error["code"], answer.error["message"]),
                         (409, "day_busy", "A check or a decision is still under way on the morning of practice. Try again when it has "
                                           "finished. Nothing was reset."))
        self.nothing_was_reset()

    def test_a_number_check_and_a_reset_at_the_same_moment_both_end_in_a_plain_answer(self):
        self.run_day("practice")
        self.post("/api/runs/practice/use-saved")
        answers = {}
        check = threading.Thread(target=lambda: answers.update(cite=self.post("/api/runs/practice/cite")))
        check.start()
        time.sleep(0.05)
        answers["reset"] = self.reset()
        check.join(60)
        self.assertEqual(answers["reset"].status, 200, answers["reset"].text)
        self.assertIn(answers["cite"].status, (200, 409), answers["cite"].text)
        if answers["cite"].status == 409:                                      # the reset came first: there is nothing left to check
            self.assertEqual(answers["cite"].error["code"], "no_findings")
        self.assertNotIn("FileNotFoundError", answers["cite"].text)

    def test_the_agents_cannot_start_between_the_resets_look_and_its_work(self):
        self.run_day("practice")
        program = fake_claude(self.tmp / "bin", [], hold=True)
        self.app.agent.executable = str(program)
        self.addCleanup(lambda: (self.tmp / "bin" / "release").write_text("x"))
        real, tried = routes.child.cli, {}

        def in_the_gap(app, *arguments, **options):
            try:
                app.agent.start("practice", "run")
            except ApiError as refusal:
                tried.update(code=refusal.code, message=refusal.message)
            return real(app, *arguments, **options)
        with mock.patch.object(routes.child, "cli", side_effect=in_the_gap):
            self.assertEqual(self.reset().status, 200)
        self.assertEqual(tried, {"code": "not_now", "message": "The workshop is being reset. Start the agents when it is done."})
        self.assertFalse(self.get("/api/agent").json["running"])
        self.assertEqual(self.post("/api/agent/start", {"scenario": "practice"}).status, 202)      # and when it is done, they start


if __name__ == "__main__":
    unittest.main()
