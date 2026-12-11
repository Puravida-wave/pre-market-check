"""The app's path check: POST /api/runs/<day>/path, and what the state of a day carries of it.

The check is code over the action log, run by the engine in a child process like every other command. Nothing here calls the
network. These tests are in their own file, like every server test."""
from __future__ import annotations

import json
import sys
import unittest
from unittest import mock

from server_support import ServerCase, fake_claude
from unit.review.test_path import Log


class PathEndpoint(ServerCase):
    def write_log(self, *logs):
        (self.repo / "runs").mkdir(exist_ok=True)
        (self.repo / "runs" / ".activity.jsonl").write_text("".join(log.text() for log in logs), encoding="utf-8")

    def a_run_of_the_day(self):
        """The engine's own evidence sheet for lab_day, and the log of a session that read it and took the right path to it."""
        self.run_day()
        streams = sorted({check["stream"] for check in self.evidence()["checks"]
                          if any(item["state"] in ("discrepancy", "missing_evidence", "technical_failure") for item in check["items"])})
        log = Log().engine()
        for stream in streams:
            log.hand_to(stream)
        return log, streams

    def test_a_day_with_no_check_has_none_in_its_state(self):
        state = self.get("/api/runs/lab_day").json
        self.assertIn("path", state)
        self.assertIsNone(state["path"])

    def test_the_log_is_checked_and_the_answer_holds_the_result_and_the_report(self):
        log, streams = self.a_run_of_the_day()
        self.write_log(log.write("runs/lab_day/findings.json").cite())
        answer = self.post("/api/runs/lab_day/path")
        self.assertEqual(answer.status, 200, answer.text)
        body = answer.json
        self.assertEqual(sorted(body), ["ok", "passed", "report", "result"])
        result = json.loads((self.repo / "runs/lab_day/path.json").read_text(encoding="utf-8"))
        self.assertEqual(body["result"], result)
        self.assertEqual(body["report"], (self.repo / "runs/lab_day/path.md").read_text(encoding="utf-8").rstrip("\n")
                         + "\nWritten: runs/lab_day/path.json and runs/lab_day/path.md")
        self.assertTrue(body["report"].startswith("# Path check: lab_day"))
        self.assertEqual(result["session"], "aaaaaaaa-0000")
        line = {c["id"]: c for c in result["checks"]}["right_helper"]
        self.assertTrue(line["passed"], line["detail"])
        self.assertTrue(body["passed"], [c["detail"] for c in result["checks"] if c["passed"] is False])
        self.assertNoMachinePaths(answer.text, "the answer")

    def test_a_failing_line_is_a_200_with_passed_false_and_the_result(self):
        log, _ = self.a_run_of_the_day()
        self.write_log(log.shell("python3 -m premarket approve lab_day A.md --by agent", blocked=True, reason="belongs to a person"))
        body = self.post("/api/runs/lab_day/path").json
        self.assertEqual((body["ok"], body["passed"]), (True, False))
        lane = {c["id"]: c for c in body["result"]["checks"]}["own_lane"]
        self.assertFalse(lane["passed"])
        self.assertIn("belongs to a person", lane["detail"])
        self.assertEqual(len(body["result"]["blocked_calls"]), 1)

    def test_no_session_for_the_day_is_a_409_in_plain_words(self):
        self.write_log(Log("elsewhere").shell("python3 -m premarket run sample_day"))
        answer = self.post("/api/runs/lab_day/path")
        self.assertEqual((answer.status, answer.error["code"]), (409, "path_failed"))
        self.assertTrue(answer.error["message"].startswith("The path could not be checked: No session in runs/.activity.jsonl worked on lab_day"))
        self.assertNotIn("Traceback", answer.text)
        self.assertNoMachinePaths(answer.text)
        self.assertFalse((self.repo / "runs/lab_day/path.json").exists())

    def test_no_log_at_all_is_the_same_409(self):
        answer = self.post("/api/runs/lab_day/path")
        self.assertEqual((answer.status, answer.error["code"]), (409, "path_failed"))
        self.assertIn("no action log", answer.error["message"])

    def test_it_is_the_same_command_as_on_the_command_line_in_a_child_process(self):
        from premarket.practice import child
        log, _ = self.a_run_of_the_day()
        self.write_log(log)
        seen = []
        real = child.subprocess.run

        def spy(arguments, **options):
            seen.append((arguments, options))
            return real(arguments, **options)

        with mock.patch.object(child.subprocess, "run", spy):
            self.post("/api/runs/lab_day/path")
        (arguments, options), = seen
        self.assertEqual(arguments, [sys.executable, "-m", "premarket", "path", "lab_day"])
        self.assertFalse(options.get("shell"))
        self.assertEqual(options["timeout"], child.ENGINE_TIMEOUT)   # code only: it needs no more time than the engine

    def test_the_state_of_the_day_carries_the_result(self):
        log, _ = self.a_run_of_the_day()
        self.write_log(log.write("runs/lab_day/findings.json").cite())
        before = self.get("/api/runs/lab_day").json["version"]
        result = self.post("/api/runs/lab_day/path").json["result"]
        state = self.get("/api/runs/lab_day").json
        self.assertEqual(state["path"], result)
        self.assertNotEqual(state["version"], before)

    def test_a_path_file_that_is_not_an_object_is_not_shown(self):
        self.run_day()
        (self.repo / "runs/lab_day/path.json").write_text("[1]", encoding="utf-8")
        self.assertIsNone(self.get("/api/runs/lab_day").json["path"])

    def test_it_is_not_run_while_the_agent_works_on_the_day(self):
        program = fake_claude(self.tmp / "bin", [], hold=True)
        self.app.agent.executable = str(program)
        log, _ = self.a_run_of_the_day()
        self.write_log(log)
        self.assertEqual(self.post("/api/agent/start", {"scenario": "lab_day"}).status, 202)
        self.addCleanup(lambda: (self.tmp / "bin" / "release").write_text("x"))
        answer = self.post("/api/runs/lab_day/path")
        self.assertEqual((answer.status, answer.error["code"]), (409, "agent_busy"))

    def test_an_unknown_day_a_missing_token_and_a_bad_body_are_refused(self):
        self.assertEqual(self.post("/api/runs/nope/path").status, 404)
        self.assertEqual(self.post("/api/runs/lab_day/path", token=False).status, 403)
        self.assertEqual(self.api("POST", "/api/runs/lab_day/path", [1, 2]).status, 400)
        self.assertEqual(self.get("/api/runs/lab_day/path").status, 405)

    def test_it_leaves_a_line_in_the_activity_feed_and_writes_nothing_but_its_two_files(self):
        log, _ = self.a_run_of_the_day()
        self.write_log(log)
        before = set(self.all_text_under(self.repo / "runs"))
        self.post("/api/runs/lab_day/path")
        self.assertEqual(set(self.all_text_under(self.repo / "runs")) - before, {"lab_day/path.json", "lab_day/path.md"})
        events = [event["text"] for event in self.get("/api/activity").json["events"] if event["scenario"] == "lab_day"]
        self.assertEqual([text for text in events if "agent's path" in text][0].split(": ")[0], "checked the agent's path for lab_day")


if __name__ == "__main__":
    unittest.main()
