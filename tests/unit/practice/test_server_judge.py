"""The app's AI judge: POST /api/runs/<day>/judge, and what the state of a day carries of it.

The model is tests/fake_judge.py, run by the engine in a child process like every other command. Nothing here calls the network.
These tests are in their own file, like every server test."""
from __future__ import annotations

import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

from server_support import ServerCase, fake_claude
from unit.judge.test_judge import GOOD

FAKE = Path(__file__).resolve().parents[2] / "fake_judge.py"


class JudgeEndpoint(ServerCase):
    def setUp(self):
        super().setUp()
        document = json.loads((self.repo / "config" / "judge.json").read_text(encoding="utf-8"))
        document.update(backend="command", runs=2, command=[sys.executable, str(FAKE), "--state", str(self.tmp / "state")])
        (self.repo / "config" / "judge.json").write_text(json.dumps(document), encoding="utf-8")

    def test_a_day_with_no_judging_has_none_in_its_state(self):
        state = self.get("/api/runs/lab_day").json
        self.assertIn("judge", state)
        self.assertIsNone(state["judge"])

    def test_the_drafts_are_graded_and_the_answer_holds_the_result_and_the_report(self):
        self.write_draft("Broker.md", GOOD)
        answer = self.post("/api/runs/lab_day/judge")
        self.assertEqual(answer.status, 200, answer.text)
        body = answer.json
        self.assertEqual(sorted(body), ["ok", "passed", "report", "result"])
        self.assertTrue(body["ok"] and body["passed"])
        result = json.loads((self.repo / "runs/lab_day/judge.json").read_text(encoding="utf-8"))
        self.assertEqual(body["result"], result)
        self.assertEqual(result["drafts"][0]["sha256"], hashlib.sha256(GOOD.encode()).hexdigest())
        self.assertEqual(body["report"], (self.repo / "runs/lab_day/judge.md").read_text(encoding="utf-8").rstrip("\n") + "\nWritten: runs/lab_day/judge.json and runs/lab_day/judge.md")
        self.assertIn("ADVISORY", body["report"])
        self.assertIn("UNCALIBRATED", body["report"])
        self.assertNoMachinePaths(body["report"], "the judge report")
        self.assertNoMachinePaths(answer.text, "the answer")

    def test_a_grade_that_is_not_clean_still_gives_the_result_and_says_passed_false(self):
        self.write_draft("Broker.md", GOOD + "\n[[fail: clear_ask]]\n")
        body = self.post("/api/runs/lab_day/judge").json
        self.assertEqual((body["ok"], body["passed"]), (True, False))
        self.assertEqual(body["result"]["summary"]["failed"], 1)

    def test_a_judge_that_could_not_grade_says_why_in_plain_words(self):
        self.write_draft("Broker.md", GOOD + "\n[[refuse]]\n")
        answer = self.post("/api/runs/lab_day/judge")
        self.assertEqual((answer.status, answer.error["code"]), (409, "judge_failed"))
        self.assertTrue(answer.error["message"].startswith("The judge could not grade: "))
        self.assertIn("refusal", answer.error["message"])
        self.assertNotIn("Traceback", answer.text)
        self.assertNoMachinePaths(answer.text)
        self.assertFalse((self.repo / "runs/lab_day/judge.json").exists())

    def test_no_drafts_is_a_409_not_a_crash(self):
        answer = self.post("/api/runs/lab_day/judge")
        self.assertEqual((answer.status, answer.error["code"]), (409, "judge_failed"))
        self.assertIn("There are no drafts to judge", answer.error["message"])

    def test_a_setting_the_judge_cannot_use_is_said_as_the_command_says_it(self):
        # A setting the judge refuses stops it before any call: nothing here can reach the network, whatever this machine has.
        document = json.loads((self.repo / "config" / "judge.json").read_text(encoding="utf-8"))
        document["runz"] = 3
        (self.repo / "config" / "judge.json").write_text(json.dumps(document), encoding="utf-8")
        self.write_draft("Broker.md", GOOD)
        answer = self.post("/api/runs/lab_day/judge")
        self.assertEqual((answer.status, answer.error["code"]), (409, "judge_failed"))
        self.assertEqual(answer.error["message"], "The judge could not grade: config/judge.json has a setting the judge does not know: runz.")

    def test_it_is_the_same_command_as_on_the_command_line_and_runs_in_a_child_process_with_a_longer_time(self):
        from premarket.practice import child
        self.write_draft("Broker.md", GOOD)
        seen = []
        real = child.subprocess.run

        def spy(arguments, **options):
            seen.append((arguments, options))
            return real(arguments, **options)

        with mock.patch.object(child.subprocess, "run", spy):
            self.post("/api/runs/lab_day/judge")
        (arguments, options), = seen
        self.assertEqual(arguments, [sys.executable, "-m", "premarket", "judge", "lab_day"])
        self.assertFalse(options.get("shell"))
        self.assertEqual(options["timeout"], child.JUDGE_TIMEOUT)
        self.assertGreater(child.JUDGE_TIMEOUT, child.ENGINE_TIMEOUT)
        self.assertNotIn("PYTHONPATH", options["env"])

    def test_the_engine_keeps_its_own_time_for_the_other_commands(self):
        from premarket.practice import child
        seen = []
        real = child.subprocess.run

        def spy(arguments, **options):
            seen.append(options["timeout"])
            return real(arguments, **options)

        with mock.patch.object(child.subprocess, "run", spy):
            self.post("/api/runs/lab_day/engine", {"until": 1})
        self.assertEqual(seen, [child.ENGINE_TIMEOUT])

    def test_a_judge_that_takes_too_long_is_stopped_and_the_day_is_not_stuck(self):
        from premarket.practice import child
        self.write_draft("Broker.md", GOOD)
        with mock.patch.object(child, "JUDGE_TIMEOUT", 0.001):
            answer = self.post("/api/runs/lab_day/judge")
        self.assertEqual((answer.status, answer.error["code"]), (503, "engine_timeout"))
        self.assertEqual(self.post("/api/runs/lab_day/judge").status, 200)

    def test_the_state_of_the_day_carries_the_result_and_its_calibration(self):
        self.write_draft("Broker.md", GOOD)
        result = self.post("/api/runs/lab_day/judge").json["result"]
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(state["judge"], result)
        self.assertEqual(state["judge"]["calibration"]["status"], "uncalibrated")      # nobody has labelled drafts yet

    def test_a_judge_file_that_is_not_an_object_is_not_shown(self):
        self.write_draft("Broker.md", GOOD)
        (self.repo / "runs/lab_day/judge.json").write_text("[1, 2]", encoding="utf-8")
        self.assertIsNone(self.get("/api/runs/lab_day").json["judge"])

    def test_the_version_follows_the_judge_files(self):
        self.write_draft("Broker.md", GOOD)
        before = self.get("/api/runs/lab_day").json["version"]
        self.post("/api/runs/lab_day/judge")
        self.assertNotEqual(self.get("/api/runs/lab_day").json["version"], before)

    def test_the_judge_is_not_run_while_the_agent_works_on_the_day(self):
        program = fake_claude(self.tmp / "bin", [], hold=True)
        self.app.agent.executable = str(program)
        self.write_draft("Broker.md", GOOD)
        self.assertEqual(self.post("/api/agent/start", {"scenario": "lab_day"}).status, 202)
        self.addCleanup(lambda: (self.tmp / "bin" / "release").write_text("x"))
        answer = self.post("/api/runs/lab_day/judge")
        self.assertEqual((answer.status, answer.error["code"]), (409, "agent_busy"))
        self.assertFalse((self.repo / "runs/lab_day/judge.json").exists())

    def test_an_unknown_day_a_missing_token_and_a_bad_body_are_refused(self):
        self.assertEqual(self.post("/api/runs/nope/judge").status, 404)
        self.assertEqual(self.post("/api/runs/lab_day/judge", token=False).status, 403)
        self.assertEqual(self.api("POST", "/api/runs/lab_day/judge", [1, 2]).status, 400)
        self.assertEqual(self.get("/api/runs/lab_day/judge").status, 405)

    def test_what_the_agent_wrote_is_graded_but_the_drafts_themselves_are_not_touched(self):
        path = self.write_draft("Broker.md", GOOD)
        before = path.read_bytes()
        self.post("/api/runs/lab_day/judge")
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse((self.repo / "runs/lab_day/approvals.json").exists())   # judging decides nothing

    def test_it_leaves_a_line_in_the_activity_feed(self):
        self.write_draft("Broker.md", GOOD)
        self.post("/api/runs/lab_day/judge")
        events = [event for event in self.get("/api/activity").json["events"] if event["scenario"] == "lab_day"]
        self.assertEqual([event["text"] for event in events if "AI judge" in event["text"]],
                         ["ran the AI judge on lab_day: every draft passed every criterion"])


if __name__ == "__main__":
    unittest.main()
