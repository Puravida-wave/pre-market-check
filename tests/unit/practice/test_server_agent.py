"""The agent runner: the person's own Claude Code, started from the app, and what it prints, in plain words."""
from __future__ import annotations

import json
import os
import subprocess
import unittest
from unittest import mock

import support  # noqa: F401  (puts the repo on the path)
from premarket.agent import run as agent_run
from premarket.launch import claude_run, signin
from premarket.core import textutil
from premarket.practice import agent as agent_module
from server_support import ServerCase, Stream, fake_claude, seen_by, wait_for


def line(**value):
    return json.dumps(value)


def assistant(*blocks):
    return line(type="assistant", message={"role": "assistant", "content": list(blocks)})


def text(words):
    return {"type": "text", "text": words}


def tool(name, call_id=None, **given):
    return {"type": "tool_use", "id": call_id or "toolu_" + name, "name": name, "input": given}


def hooked(tool_name, summary, **more):
    """What the guard hook writes for a call it judged."""
    return dict({"ts": "2026-11-17T10:00:00Z", "session": "s1", "session_id": "s1", "tool": tool_name, "summary": summary,
                 "blocked": False, "reason": None, "agent": None}, **more)


def said(*blocks, parent=None):
    """An assistant line of the stream, with its session, and the call it answers when a specialist speaks."""
    return line(type="assistant", session_id="s1", parent_tool_use_id=parent, message={"role": "assistant", "content": list(blocks)})


INIT = line(type="system", subtype="init", session_id="s1")


RESULT = line(type="result", subtype="success", duration_ms=504000, total_cost_usd=2.89, result="Done: 3 drafts.", is_error=False)


class AgentCase(ServerCase):
    hook_logs = False   # True: the guard hook logs the calls, as it does when the repo's settings are in force

    def setUp(self):
        super().setUp()
        # By default the hook is not logging, so the stream is the whole record of the run.
        patcher = mock.patch.dict(os.environ, {} if self.hook_logs else {"PREMARKET_ACTIVITY": "off"})
        patcher.start()
        self.addCleanup(patcher.stop)
        if self.hook_logs:
            os.environ.pop("PREMARKET_ACTIVITY", None)

    def start_fake(self, lines, **options):
        self.program = fake_claude(self.tmp / "bin", lines, **options)
        self.app.agent.executable = str(self.program)
        if options.get("hold"):
            self.addCleanup(lambda: (self.tmp / "bin" / "release").write_text("x"))
        return self.program

    def begin(self, scenario="lab_day", mode="run"):
        answer = self.post("/api/agent/start", {"scenario": scenario, "mode": mode})
        self.assertEqual(answer.status, 202, answer.text)
        return answer.json

    def finished(self):
        return wait_for(lambda: self.get("/api/agent").json["running"] is False and self.get("/api/agent").json, timeout=20)

    def feed(self):
        return self.get("/api/activity").json["events"]

    def run_and_read(self, lines, pause=0.1, **options):
        """Run the fake agent to its end and return the feed. It pauses between lines, as a real run does: the
        hook's line for a call comes a moment after the stream's line, never before the app has read that."""
        self.start_fake(lines, pause=pause, **options)
        self.begin()
        self.finished()
        return self.feed()


class Starting(AgentCase):
    def test_before_anything_the_agent_is_idle(self):
        self.assertEqual(self.get("/api/agent").json, {
            "available": False, "running": False, "scenario": None, "mode": None, "started_at": None, "finished_at": None,
            "exit_code": None, "cost_usd": None, "duration_s": None, "last_text": None})

    def test_it_does_not_start_when_the_guard_hook_does_not_hold_and_says_so_in_plain_words(self):
        self.start_fake([RESULT])
        (self.repo / ".claude/hooks/guard.py").unlink()
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "guard_not_working"))
        self.assertIn("The agent was not started: .claude/hooks/guard.py is missing, so nothing the agent does is blocked.",
                      answer.error["message"])
        self.assertFalse(self.get("/api/agent").json["running"])
        self.assertFalse((self.tmp / "bin" / "seen.json").exists())
        self.assertEqual(self.feed(), [])

    def test_it_does_not_start_when_a_person_has_switched_the_agent_stage_off_and_says_so_in_one_sentence(self):
        self.start_fake([RESULT])
        (self.repo / "config" / "flags.json").write_text(json.dumps({"agent_enabled": False}), encoding="utf-8")
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (409, "agent_switched_off"))
        self.assertEqual(answer.error["message"], "The agent stage is switched off in config/flags.json, so nothing has been looked "
                                                  "into yet.")
        self.assertFalse(self.get("/api/agent").json["running"])
        self.assertFalse((self.tmp / "bin" / "seen.json").exists())
        status = json.loads((self.repo / "runs/lab_day/agent_status.json").read_text())
        self.assertEqual(status["state"], "off")
        self.assertTrue(status["reason"].startswith("The agent stage is switched off in config/flags.json"))
        (self.repo / "config" / "flags.json").write_text(json.dumps({"agent_enabled": True}), encoding="utf-8")
        self.assertEqual(self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"}).status, 202)
        self.finished()

    def test_a_flags_file_that_cannot_be_read_keeps_it_off_with_the_same_code(self):
        self.start_fake([RESULT])
        (self.repo / "config" / "flags.json").write_text("{nope", encoding="utf-8")
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (409, "agent_switched_off"))
        self.assertIn("cannot be read", answer.error["message"])

    def test_it_does_not_start_on_a_claude_code_that_is_too_old_and_says_so_on_the_day(self):
        self.start_fake([RESULT])
        self.app.agent.claude_version = lambda program: (2, 1, 98)
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "claude_too_old"))
        self.assertIn("Claude Code 2.1.98 is older than 2.1.284, which the pinned models need", answer.error["message"])
        self.assertFalse(self.get("/api/agent").json["running"])
        self.assertFalse((self.tmp / "bin" / "seen.json").exists())
        status = json.loads((self.repo / "runs/lab_day/agent_status.json").read_text())
        self.assertEqual(status["state"], "unavailable")
        self.app.agent.claude_version = lambda program: None                    # it cannot be told: go on
        self.assertEqual(self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"}).status, 202)
        self.finished()

    def test_the_command_it_starts_has_the_same_flags_as_the_one_pm_agent_shows(self):
        self.start_fake([RESULT])
        self.begin()
        self.finished()
        argv = seen_by(self.program)["argv"]
        self.assertEqual(argv[:5], ["-p", "/premarket-run lab_day", "--output-format", "stream-json", "--verbose"])
        self.assertEqual(argv[5:5 + len(support.STAGE_WORDS)], support.STAGE_WORDS)
        self.assertEqual(argv[5 + len(support.STAGE_WORDS):], ["--model", "claude-opus-5-5", "--max-turns", "100", "--max-budget-usd", "10"])

    def test_a_guard_that_lets_everything_through_is_not_a_guard(self):
        self.start_fake([RESULT])
        (self.repo / ".claude/hooks/guard.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "guard_not_working"))
        self.assertIn("did not refuse a test call to the web (exit 0)", answer.error["message"])

    def test_claude_not_found_is_said_in_one_sentence_and_nothing_starts(self):
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "claude_not_found"))
        self.assertEqual(answer.error["message"], "Claude Code was not found on this machine.")
        self.assertFalse(self.get("/api/agent").json["running"])
        self.assertEqual(self.feed(), [])

    def test_it_starts_claude_code_in_the_repo_folder_and_loosens_nothing(self):
        self.start_fake([RESULT])
        status = self.begin()
        self.assertTrue(status["running"] or self.finished())
        self.finished()
        seen = seen_by(self.program)
        self.assertEqual(seen["argv"], ["-p", "/premarket-run lab_day", "--output-format", "stream-json", "--verbose"]
                         + support.STAGE_WORDS + ["--model", "claude-opus-5-5", "--max-turns", "100", "--max-budget-usd", "10"])
        self.assertEqual(os.path.realpath(seen["cwd"]), os.path.realpath(str(self.repo)))
        argv = seen["argv"]
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "dontAsk")      # a call no rule allows is refused
        for word in argv:
            for loosened in ("dangerously", "bypass", "acceptEdits", "yolo", "--bare", "--add-dir", "--mcp-config", "--tools"):
                self.assertNotIn(loosened, word)

    def test_it_is_marked_as_a_run_nobody_watches_so_the_hook_refuses_code_and_brief_changes(self):
        self.start_fake([RESULT])
        self.begin()
        self.finished()
        self.assertEqual(seen_by(self.program)["headless"], "1")
        self.assertNotIn("PREMARKET_HEADLESS", os.environ)      # the app's own environment is not changed

    def test_it_passes_every_setting_of_the_stage_in_the_environment_of_the_run_whatever_the_shell_says(self):
        from premarket.agent import run as agent_run
        loosened = {"CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "9", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "0", "CLAUDE_CODE_SIMPLE": "1"}
        with mock.patch.dict(os.environ, loosened):
            self.start_fake([RESULT])
            self.begin()
            self.finished()
        environment = seen_by(self.program)["environment"]
        for name, value in agent_run.stage_environment().items():
            self.assertEqual(environment.get(name, ""), value, name)
        self.assertEqual(environment["CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS"], "4")

    def test_it_starts_with_the_model_of_the_repo_and_not_the_one_each_person_has_set(self):
        card = json.loads((self.repo / "agent.json").read_text(encoding="utf-8"))
        card["run"] = {"model": "claude-sonnet-4-5", "max_turns": 40, "max_budget_usd": 2.5}
        (self.repo / "agent.json").write_text(json.dumps(card), encoding="utf-8")
        self.start_fake([RESULT])
        self.begin()
        self.finished()
        argv = seen_by(self.program)["argv"]
        self.assertEqual(argv[-6:], ["--model", "claude-sonnet-4-5", "--max-turns", "40", "--max-budget-usd", "2.5"])

    def test_settings_for_the_run_that_cannot_be_used_stop_it_before_anything_starts(self):
        card = json.loads((self.repo / "agent.json").read_text(encoding="utf-8"))
        card["run"] = {"model": "not a model"}
        (self.repo / "agent.json").write_text(json.dumps(card), encoding="utf-8")
        self.start_fake([RESULT])
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (409, "agent_config_unusable"))
        self.assertIn("agent.json (run): model must be a plain model name like opus", answer.error["message"])
        self.assertFalse(self.get("/api/agent").json["running"])
        self.assertFalse((self.tmp / "bin" / "seen.json").exists())

    def test_a_recheck_names_the_recheck_in_the_prompt(self):
        self.start_fake([RESULT])
        self.begin("worst_case", "recheck")
        self.finished()
        self.assertEqual(seen_by(self.program)["argv"][1], "/premarket-run recheck worst_case")

    def test_the_default_mode_is_run(self):
        self.start_fake([RESULT])
        self.assertEqual(self.post("/api/agent/start", {"scenario": "lab_day"}).status, 202)
        self.finished()
        self.assertEqual(seen_by(self.program)["argv"][1], "/premarket-run lab_day")

    def test_no_shell_and_no_command_is_built_from_the_request(self):
        self.start_fake([RESULT])
        with mock.patch.object(claude_run.subprocess, "Popen", wraps=subprocess.Popen) as popen:
            self.begin()
            self.finished()
        arguments, options = popen.call_args
        self.assertIsInstance(arguments[0], list)
        self.assertFalse(options.get("shell", False))
        self.assertEqual(options["stdin"], subprocess.DEVNULL)
        self.assertEqual(arguments[0][0], str(self.program))

    def test_a_bad_request_is_refused_before_anything_starts(self):
        self.start_fake([RESULT])
        for body, status in (({"scenario": "lab_day", "mode": "fly"}, 400), ({"scenario": "lab_day", "mode": None}, 400),
                             ({"mode": "run"}, 400), ({"scenario": None}, 400), ({"scenario": 5}, 400),
                             ({"scenario": "../x"}, 400), ({"scenario": "lab_day; ls"}, 400), ({"scenario": "nope"}, 404),
                             ({"scenario": "$(id)"}, 400), ({"scenario": "lab_day\n"}, 400)):
            self.assertEqual(self.post("/api/agent/start", body).status, status, body)
        self.assertEqual(self.api("POST", "/api/agent/start", [1]).status, 400)
        self.assertFalse((self.tmp / "bin" / "seen.json").exists())
        self.assertFalse(self.get("/api/agent").json["running"])

    def test_a_second_start_while_one_runs_is_refused(self):
        self.start_fake([assistant(text("Working."))], hold=True)
        self.begin()
        answer = self.post("/api/agent/start", {"scenario": "worst_case", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (409, "agent_running"))
        self.assertEqual(answer.error["message"], "The agent is already running. Wait for it to finish.")
        self.assertEqual(self.get("/api/agent").json["scenario"], "lab_day")
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()
        self.assertEqual(self.post("/api/agent/start", {"scenario": "worst_case", "mode": "run"}).status, 202)
        self.finished()
        self.assertEqual(self.get("/api/agent").json["scenario"], "worst_case")

    def test_two_starts_at_once_start_one(self):
        self.start_fake([], hold=True)
        import threading
        answers = []
        threads = [threading.Thread(target=lambda: answers.append(self.post("/api/agent/start", {"scenario": "lab_day"}).status))
                   for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        self.assertEqual(sorted(answers), [202, 409, 409, 409])


class SigningIn(AgentCase):
    """A Claude Code that is signed out would fail a moment into the run. The app says so before it starts one."""

    def setUp(self):
        super().setUp()
        environment = mock.patch.dict(os.environ)       # whatever key or cloud account this laptop has set stays out of it
        environment.start()
        self.addCleanup(environment.stop)
        for name in signin.CREDENTIALS:
            os.environ.pop(name, None)
        self.asked = []
        self.answer = False

    def ask(self, program):
        self.asked.append(program)
        return self.answer

    def start_asking(self, lines=(RESULT,), **options):
        self.start_fake(list(lines), **options)
        self.app.agent.signed_in = self.ask

    def test_a_signed_out_claude_is_refused_with_the_sentence_ready_gives_and_nothing_starts(self):
        self.start_asking()
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "claude_not_signed_in"))
        self.assertEqual(answer.error["message"], signin.not_signed_in())
        self.assertIn("Type `claude` in this terminal, then /login", answer.error["message"])
        self.assertEqual(self.asked, [str(self.program)])
        self.assertFalse((self.tmp / "bin" / "seen.json").exists())      # the stand-in claude was never started
        self.assertFalse(self.get("/api/agent").json["running"])
        self.assertEqual(self.feed(), [])

    def test_a_recheck_is_refused_the_same_way(self):
        self.start_asking()
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "recheck"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "claude_not_signed_in"))

    def test_a_signed_in_claude_starts(self):
        self.answer = True
        self.start_asking()
        self.begin()
        self.finished()
        self.assertEqual(self.asked, [str(self.program)])

    def test_an_answer_that_cannot_be_read_does_not_stop_the_run(self):
        self.answer = None
        self.start_asking()
        self.begin()
        self.finished()
        self.assertEqual(len(self.asked), 1)

    def test_a_key_or_a_cloud_account_in_the_environment_lets_it_start_without_asking(self):
        self.start_asking()
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "not-a-real-key"}):
            self.begin()
        self.finished()
        self.assertEqual(self.asked, [])

    def test_a_missing_claude_is_still_said_in_its_own_words_and_nobody_is_asked(self):
        self.app.agent.signed_in = self.ask
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((answer.status, answer.error["code"]), (503, "claude_not_found"))
        self.assertEqual(self.asked, [])

    def test_a_run_that_is_going_is_not_asked_again(self):
        self.answer = True
        self.start_asking(hold=True)
        self.begin()
        second = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual((second.status, second.error["code"]), (409, "agent_running"))
        self.assertEqual(len(self.asked), 1)
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()

    def test_the_real_question_is_one_short_command_with_the_process_mocked(self):
        run = mock.Mock(return_value=mock.Mock(stdout='{"loggedIn": false}'))
        self.start_fake([RESULT])
        self.app.agent.signed_in = lambda program: signin.claude_signed_in(program, run)
        answer = self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual(answer.error["code"], "claude_not_signed_in")
        self.assertEqual(run.call_args.args[0], [str(self.program), "auth", "status"])


class Reading(AgentCase):
    FULL = [
        line(type="system", subtype="init", session_id="s1", tools=["Bash"]),
        "this line is not JSON at all",
        "",
        assistant(text("I will run the engine first."), tool("Bash", command="python3 -m premarket run lab_day")),
        line(type="user", message={"content": [{"type": "tool_result", "tool_use_id": "toolu_Bash", "content": "ok"}]}),
        assistant(tool("Read", file_path="@REPO@/runs/lab_day/evidence.json")),
        assistant(tool("Grep", pattern="UBS", path="inputs/lab_day")),
        assistant(tool("Glob", pattern="**/*.md")),
        assistant(tool("Write", file_path="@REPO@/runs/lab_day/findings.json", content="x")),
        assistant(tool("Edit", file_path="runs/lab_day/drafts/Broker.md", old_string="a", new_string="b")),
        assistant(tool("Agent", subagent_type="prices-positions", description="Look into the borrow items", prompt="x")),
        assistant(tool("Skill", skill="premarket-run", args="lab_day")),
        assistant(tool("Bash", command="curl example.com")),
        line(type="weird", payload=[1, 2, 3]),
        RESULT]

    def test_each_line_becomes_one_event_in_plain_words(self):
        lines = [entry.replace("@REPO@", str(self.repo)) for entry in self.FULL]
        self.start_fake(lines)
        self.begin()
        self.finished()
        events = [e for e in self.feed() if e["source"] == "agent"]
        self.assertEqual([(e["kind"], e["text"]) for e in events], [
            ("start", "started a run of lab_day"),
            ("say", "I will run the engine first."),
            ("command", "ran python3 -m premarket run lab_day"),
            ("read", "read runs/lab_day/evidence.json"),
            ("search", 'searched for "UBS" in inputs/lab_day'),
            ("search", "looked for files named **/*.md"),
            ("write", "wrote runs/lab_day/findings.json"),
            ("write", "edited runs/lab_day/drafts/Broker.md"),
            ("delegate", "handed work to prices-positions"),
            ("command", "started the skill premarket-run lab_day"),
            ("command", "ran curl example.com"),
            ("finish", "finished (8 min 24 s, cost $2.89).")])
        self.assertTrue(all(e["actor"] == "agent" and e["blocked"] is False for e in events))
        self.assertEqual({e["scenario"] for e in events}, {"lab_day"})
        finish = events[-1]
        self.assertEqual((finish["cost_usd"], finish["duration_s"], finish["detail"]), (2.89, 504.0, "Done: 3 drafts."))
        self.assertEqual(events[8]["detail"], "Look into the borrow items")
        self.assertNoMachinePaths(json.dumps(events), "the feed")

    def test_the_status_after_the_run_has_the_cost_the_length_and_the_last_thing_said(self):
        self.start_fake([assistant(text("First.")), assistant(text("Second, and last.")), RESULT])
        self.begin()
        status = self.finished()
        self.assertEqual((status["running"], status["scenario"], status["mode"], status["exit_code"]), (False, "lab_day", "run", 0))
        self.assertEqual((status["cost_usd"], status["duration_s"], status["last_text"]), (2.89, 504.0, "Second, and last."))
        self.assertRegex(status["started_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertRegex(status["finished_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertTrue(status["available"])

    def test_the_status_while_it_runs(self):
        self.start_fake([assistant(text("Working on it."))], hold=True)
        self.begin("lab_day", "recheck")
        status = wait_for(lambda: self.get("/api/agent").json["last_text"] and self.get("/api/agent").json)
        self.assertEqual((status["running"], status["scenario"], status["mode"], status["finished_at"], status["exit_code"]),
                         (True, "lab_day", "recheck", None, None))
        self.assertEqual(status["last_text"], "Working on it.")

    def test_shapes_nobody_expected_are_skipped_and_the_run_goes_on(self):
        lines = ["{not json", "[]", "42", '"text"', "null", "true", "{}", line(type=None), line(type=5),
                 line(type="assistant"), line(type="assistant", message=None), line(type="assistant", message=[]),
                 line(type="assistant", message={"content": None}), line(type="assistant", message={"content": 7}),
                 line(type="assistant", message={"content": [None, 5, "x", [], {"type": "text"}, {"type": "text", "text": None},
                                                             {"type": "tool_use"}, {"type": "tool_use", "name": 5},
                                                             {"type": "tool_use", "name": "Bash", "input": "not a dict"},
                                                             {"type": "tool_use", "name": "Bash", "input": {"command": 5}},
                                                             {"type": "tool_use", "name": "Read", "input": {"file_path": None}}]}),
                 line(type="assistant", message={"content": "plain words as a string"}),
                 line(type="result", subtype=None, duration_ms="soon", total_cost_usd=None, result=5),
                 line(type="stream_event", event={"x": 1}), line(type="assistant", message={"content": [text("Still here.")]})]
        self.start_fake(lines)
        self.begin()
        status = self.finished()
        self.assertEqual(status["exit_code"], 0)
        events = [e for e in self.feed() if e["source"] == "agent"]
        self.assertIn("plain words as a string", [e["text"] for e in events])
        self.assertIn("Still here.", [e["text"] for e in events])
        self.assertEqual([e["kind"] for e in events].count("finish"), 1)
        self.assertEqual(self.get("/api/meta").status, 200)

    def test_a_very_long_line_is_skipped_and_the_next_one_is_read(self):
        self.start_fake([assistant(text("x" * 5000)), assistant(text("After the long one."))])
        with mock.patch.object(textutil, "LINE_LIMIT", 1000):
            self.begin()
            self.finished()
        texts = [e["text"] for e in self.feed()]
        self.assertIn("After the long one.", texts)
        self.assertFalse([t for t in texts if t.startswith("xxxx" * 10) and len(t) > 450])

    def test_a_result_that_says_error_is_a_finish_that_says_so(self):
        self.start_fake([line(type="result", subtype="error_max_turns", duration_ms=1400, total_cost_usd=0.5, is_error=True)])
        self.begin()
        self.finished()
        finish = [e for e in self.feed() if e["kind"] == "finish"]
        self.assertEqual([e["text"] for e in finish], ["stopped with an error (1 s, cost $0.50)."])

    def test_it_ends_without_a_result_line_and_the_exit_code_says_how(self):
        self.start_fake([assistant(text("Hello."))], code=0)
        self.begin()
        self.finished()
        self.assertEqual([e["text"] for e in self.feed() if e["kind"] == "finish"], ["finished."])

    def test_a_failure_shows_the_last_line_of_its_error_stream(self):
        self.start_fake([], code=3, error_text="Not signed in. Run claude and sign in.")
        self.begin()
        status = self.finished()
        self.assertEqual(status["exit_code"], 3)
        finish = [e for e in self.feed() if e["kind"] == "finish"][0]
        self.assertEqual(finish["text"], "stopped with an error (exit code 3).")
        self.assertEqual(finish["detail"], "Not signed in. Run claude and sign in.")

    def test_the_pages_are_told_when_the_agent_starts_says_something_and_ends(self):
        stream = Stream(self)
        wait_for(lambda: stream.of("agent"))
        self.start_fake([assistant(text("Halfway there.")), RESULT], pause=0.15)
        self.begin()
        self.finished()
        wait_for(lambda: any(not s["running"] for s in stream.of("agent")[1:]))
        statuses = stream.of("agent")
        self.assertEqual(statuses[0]["running"], False)
        self.assertTrue(statuses[1]["running"])
        self.assertIn("Halfway there.", [s["last_text"] for s in statuses])
        self.assertEqual(statuses[-1]["running"], False)
        self.assertEqual(statuses[-1]["cost_usd"], 2.89)
        kinds = [e["kind"] for e in stream.of("activity")]
        self.assertEqual(kinds[0], "start")
        self.assertEqual(kinds[-1], "finish")

    def test_the_steps_show_which_one_the_agent_is_on(self):
        self.run_day()
        self.start_fake([], hold=True)
        self.begin()
        steps = self.get("/api/runs/lab_day").json["steps"]
        self.assertEqual([s["status"] for s in steps], ["done"] * 6 + ["active"] + ["idle"] * 9)
        self.assertEqual([s["status"] for s in self.get("/api/runs/sample_day").json["steps"]], ["idle"] * 16)   # another day
        self.write_findings()
        self.assertEqual([s["status"] for s in self.get("/api/runs/lab_day").json["steps"]][9], "active")   # the first not done
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()
        self.assertNotIn("active", [s["status"] for s in self.get("/api/runs/lab_day").json["steps"]])

    def test_a_recheck_is_on_the_last_step(self):
        self.run_day()
        self.start_fake([], hold=True)
        self.begin("lab_day", "recheck")
        steps = self.get("/api/runs/lab_day").json["steps"]
        self.assertEqual([s["n"] for s in steps if s["status"] == "active"], [15])


class OneRecord(AgentCase):
    """When the app starts the agent, the hook line is the record of a tool call: each call shows once."""

    hook_logs = True

    def test_each_tool_call_is_one_event_and_it_is_the_hooks(self):
        repo = str(self.repo)
        events = self.run_and_read([
            INIT, said(text("Starting.")),
            {"line": said(tool("Bash", "b1", command="python3 -m premarket run lab_day")),
             "hook": hooked("Bash", "python3 -m premarket run lab_day")},
            {"line": said(tool("Agent", "d1", subagent_type="prices-positions", description="Borrow", prompt="x")),
             "hook": hooked("Agent", "handed work to prices-positions", subagent_type="prices-positions", description="Borrow")},
            {"line": said(tool("Read", "r1", file_path=repo + "/runs/lab_day/evidence.json")),
             "hook": hooked("Read", "runs/lab_day/evidence.json", path="runs/lab_day/evidence.json", agent="prices-positions",
                            agent_type="prices-positions")},
            {"line": said(tool("Grep", "g1", pattern="UBS", path="inputs")), "hook": hooked("Grep", "inputs", pattern="UBS", path="inputs")},
            {"line": said(tool("Write", "w1", file_path="runs/lab_day/findings.json")),
             "hook": hooked("Write", "runs/lab_day/findings.json", path="runs/lab_day/findings.json")},
            RESULT])
        from_stream = [e for e in events if e["source"] == "agent"]
        from_hook = [e for e in events if e["source"] == "hook"]
        self.assertEqual([e["kind"] for e in from_stream], ["start", "say", "finish"])   # only what the hook cannot know
        self.assertEqual([(e["kind"], e["text"], e["actor"]) for e in from_hook], [
            ("command", "ran python3 -m premarket run lab_day", "agent"), ("delegate", "handed work to prices-positions", "agent"),
            ("read", "read runs/lab_day/evidence.json", "prices-positions"), ("search", 'searched for "UBS" in inputs', "agent"),
            ("write", "wrote runs/lab_day/findings.json", "agent")])
        counts = {}
        for event in events:
            counts[(event["kind"], event["text"])] = counts.get((event["kind"], event["text"]), 0) + 1
        self.assertEqual([key for key, number in counts.items() if number > 1], [])
        self.assertEqual({(e["source"], e["kind"]) for e in events if e["kind"] in ("read", "search", "delegate", "write")},
                         {("hook", "read"), ("hook", "search"), ("hook", "delegate"), ("hook", "write")})

    def test_the_feed_is_in_the_order_things_happened(self):
        events = self.run_and_read([
            INIT, said(text("First I read it.")),
            {"line": said(tool("Read", "r1", file_path="runs/lab_day/evidence.json")), "hook": hooked("Read", "runs/lab_day/evidence.json", path="runs/lab_day/evidence.json")},
            said(text("Now I know more.")),
            {"line": said(tool("Bash", "b1", command="python3 -m premarket cite lab_day")), "hook": hooked("Bash", "python3 -m premarket cite lab_day")},
            said(text("All done.")), RESULT])
        self.assertEqual([(e["source"], e["kind"]) for e in events], [
            ("agent", "start"), ("agent", "say"), ("hook", "read"), ("agent", "say"), ("hook", "command"), ("agent", "say"),
            ("agent", "finish")])

    def test_a_specialist_stays_the_actor_when_only_the_stream_knows_who_made_the_call(self):
        events = self.run_and_read([
            INIT, {"line": said(tool("Agent", "d1", subagent_type="risk-changes", description="Look at the limits")),
                   "hook": hooked("Agent", "handed work to risk-changes", subagent_type="risk-changes")},
            said(text("Reading the instructions."), parent="d1"),
            {"line": said(tool("Read", "r1", file_path="inputs/lab_day/risk_instructions.csv"), parent="d1"),
             "hook": hooked("Read", "inputs/lab_day/risk_instructions.csv", path="inputs/lab_day/risk_instructions.csv")},   # the hook did not say who
            {"line": said(tool("Read", "r2", file_path="inputs/lab_day/risk_settings_check.csv")),
             "hook": hooked("Read", "inputs/lab_day/risk_settings_check.csv", path="inputs/lab_day/risk_settings_check.csv")},   # the main agent
            RESULT])
        said_by = {e["text"]: (e["source"], e["actor"]) for e in events}
        self.assertEqual(said_by["Reading the instructions."], ("agent", "risk-changes"))
        self.assertEqual(said_by["read inputs/lab_day/risk_instructions.csv"], ("hook", "risk-changes"))
        self.assertEqual(said_by["read inputs/lab_day/risk_settings_check.csv"], ("hook", "agent"))
        self.assertEqual(said_by["handed work to risk-changes"], ("hook", "agent"))

    def test_a_blocked_call_is_only_the_hooks_blocked_event_with_its_reason(self):
        events = self.run_and_read([
            INIT, {"line": said(tool("Bash", "b1", command="curl example.com")),
                   "hook": hooked("Bash", "curl example.com", blocked=True, reason="only the engine commands may run: no.")}, RESULT])
        mine = [e for e in events if "curl" in e["text"]]
        self.assertEqual([(e["source"], e["kind"], e["blocked"], e["detail"]) for e in mine],
                         [("hook", "blocked", True, "only the engine commands may run: no.")])
        self.assertEqual(mine[0]["text"], "was blocked from running curl example.com")

    def test_a_hook_line_that_comes_before_the_streams_line_is_not_doubled(self):
        events = self.run_and_read([INIT, {"line": said(tool("Read", "r1", file_path="inputs/lab_day/trading_hours.csv")),
                                           "hook": hooked("Read", "inputs/lab_day/trading_hours.csv", path="inputs/lab_day/trading_hours.csv"),
                                           "hook_first": True}, RESULT])
        self.assertEqual([(e["source"], e["kind"]) for e in events if e["kind"] == "read"], [("hook", "read")])

    def test_the_hook_is_matched_by_call_id_when_it_logs_one(self):
        events = self.run_and_read([
            INIT, {"line": said(tool("Read", "toolu_A", file_path="inputs/lab_day/a.csv")),
                   "hook": hooked("Read", "something else entirely", path="inputs/lab_day/a.csv", call_id="toolu_A")}, RESULT])
        self.assertEqual([e["source"] for e in events if e["kind"] == "read"], ["hook"])

    def test_a_run_whose_stream_names_no_session_is_still_matched(self):
        events = self.run_and_read([line(type="assistant", message={"content": [tool("Read", "r1", file_path="inputs/lab_day/a.csv")]})
                                    if False else
                                    {"line": line(type="assistant", message={"content": [tool("Read", "r1", file_path="inputs/lab_day/a.csv")]}),
                                     "hook": hooked("Read", "inputs/lab_day/a.csv", path="inputs/lab_day/a.csv")}, RESULT])
        self.assertEqual([e["source"] for e in events if e["kind"] == "read"], ["hook"])

    def test_the_hooks_lines_of_another_session_are_not_swallowed(self):
        with mock.patch.object(agent_module, "GRACE", 0.3):
            self.start_fake([INIT, {"line": said(tool("Read", "r1", file_path="inputs/lab_day/a.csv")),
                                    "hook": hooked("Read", "inputs/lab_day/a.csv", path="inputs/lab_day/a.csv", session="someone-else",
                                                   session_id="someone-else")}], hold=True)
            self.begin()
            self.assertTrue(wait_for(lambda: len([e for e in self.feed() if e["kind"] == "read"]) == 2, timeout=10))
            (self.tmp / "bin" / "release").write_text("x")
            self.finished()
        self.assertEqual(sorted(e["source"] for e in self.feed() if e["kind"] == "read"), ["agent", "hook"])

    def test_a_call_the_hook_never_logged_is_in_the_feed_before_the_end(self):
        events = self.run_and_read([INIT, said(tool("Read", "r1", file_path="inputs/lab_day/a.csv")), RESULT])
        self.assertEqual([(e["source"], e["kind"]) for e in events], [("agent", "start"), ("agent", "read"), ("agent", "finish")])

    def test_a_hook_that_logs_nothing_is_given_up_on_and_the_feed_is_not_empty(self):
        with mock.patch.object(agent_module, "GRACE", 0.3):
            self.start_fake([INIT] + [said(tool("Read", "r%d" % number, file_path="inputs/lab_day/f%d.csv" % number)) for number in range(3)],
                            hold=True)
            self.begin()
            self.assertTrue(wait_for(lambda: len([e for e in self.feed() if e["kind"] == "read"]) == 3, timeout=10))
            self.assertTrue(self.app.agent._silent)
            (self.tmp / "bin" / "release").write_text("x")
            self.finished()
        reads = [e for e in self.feed() if e["kind"] == "read"]
        self.assertEqual([e["source"] for e in reads], ["agent"] * 3)
        self.assertEqual(len({e["text"] for e in reads}), 3)

    def test_with_the_hook_off_the_stream_is_the_record_at_once(self):
        with mock.patch.dict(os.environ, {"PREMARKET_ACTIVITY": "off"}):
            self.start_fake([INIT, said(tool("Read", "r1", file_path="inputs/lab_day/a.csv"))], hold=True)
            self.begin()
            self.assertTrue(wait_for(lambda: [e for e in self.feed() if e["kind"] == "read"], timeout=3))   # well inside the grace time
            self.assertFalse(self.app.agent._hook_logs)
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()

    def test_with_the_hook_not_in_the_settings_the_stream_is_the_record_at_once(self):
        self.app.agent.guard_check = lambda root: None    # the runner would refuse such a folder: this is about the feed
        settings = json.loads((self.repo / ".claude/settings.json").read_text())
        self.assertIn("hooks", settings)
        del settings["hooks"]
        (self.repo / ".claude/settings.json").write_text(json.dumps(settings), encoding="utf-8")
        self.start_fake([INIT, said(tool("Read", "r1", file_path="inputs/lab_day/a.csv"))], hold=True)
        self.begin()
        self.assertTrue(wait_for(lambda: [e for e in self.feed() if e["kind"] == "read"], timeout=3))
        self.assertFalse(self.app.agent._hook_logs)
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()

    def test_the_hook_wired_in_the_repos_settings_is_what_makes_the_app_wait_for_it(self):
        self.start_fake([INIT], hold=True)
        self.begin()
        self.assertTrue(self.app.agent._hook_logs)
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()

    def test_the_to_do_list_is_the_agents_note_to_itself(self):
        events = self.run_and_read([INIT, {"line": said(tool("TodoWrite", "t1", todos=[])), "hook": hooked("TodoWrite", "TodoWrite")}, RESULT])
        todo = [e for e in events if e["text"] == "updated its to-do list"]
        self.assertEqual([(e["source"], e["kind"]) for e in todo], [("hook", "say")])

    def test_the_to_do_list_is_a_say_from_the_stream_too(self):
        with mock.patch.dict(os.environ, {"PREMARKET_ACTIVITY": "off"}):
            events = self.run_and_read([INIT, said(tool("TodoWrite", "t1", todos=[])), RESULT])
        self.assertEqual([(e["source"], e["kind"]) for e in events if e["text"] == "updated its to-do list"], [("agent", "say")])


class TheRunsOwnEvents(AgentCase):
    """Every event of the agents' run carries `run: true`, from the lead's first call on and its helpers' calls with it. A person's
    own Claude Code in the terminal is another session: its lines never carry it, whatever helper it uses."""

    hook_logs = True

    def hook(self, **record):
        """One more line in the hook's log, as the guard writes it for a call of some session."""
        (self.repo / "runs").mkdir(exist_ok=True)
        with open(str(self.repo / "runs" / ".activity.jsonl"), "a", encoding="utf-8") as log:
            log.write(json.dumps(dict({"ts": "2026-11-17T10:00:00Z", "blocked": False, "reason": None, "agent": None}, **record)) + "\n")

    def seen(self, text):
        return wait_for(lambda: next((event for event in self.feed() if event["text"] == text), None))

    def test_the_leads_first_call_is_marked_before_any_helper_has_made_one(self):
        self.start_fake([INIT, {"line": said(tool("Bash", "b1", command="python3 -m premarket run lab_day")),
                                "hook": hooked("Bash", "python3 -m premarket run lab_day", call_id="b1")}], hold=True)
        self.begin()
        first = self.seen("ran python3 -m premarket run lab_day")
        self.assertEqual((first["source"], first["actor"], first["session"], first["run"]), ("hook", "agent", "s1", True))
        self.assertTrue(all(event.get("run") is True for event in self.feed()), self.feed())     # the start line is the run's too

    def test_a_call_of_the_terminals_own_claude_code_during_a_run_is_not_marked_also_when_it_uses_a_helper(self):
        self.start_fake([INIT, {"line": said(tool("Read", "r1", file_path="inputs/lab_day/a.csv")),
                                "hook": hooked("Read", "inputs/lab_day/a.csv", path="inputs/lab_day/a.csv", call_id="r1")}], hold=True)
        self.begin()
        self.assertTrue(self.seen("read inputs/lab_day/a.csv")["run"])
        self.hook(session="terminal-1", session_id="terminal-1", tool="Read", summary="CLAUDE.md", path="CLAUDE.md")
        self.hook(session="terminal-1", session_id="terminal-1", tool="Agent", summary="handed work to risk-changes",
                  subagent_type="risk-changes", description="look")
        self.hook(session="terminal-1", session_id="terminal-1", tool="Read", summary="inputs/lab_day/b.csv", path="inputs/lab_day/b.csv",
                  agent="risk-changes", agent_type="risk-changes", agent_id="a1")
        own = [self.seen("read CLAUDE.md"), self.seen("handed work to risk-changes"), self.seen("read inputs/lab_day/b.csv")]
        self.assertEqual([(event["source"], event["actor"], event["session"]) for event in own],
                         [("hook", "agent", "terminal-1"), ("hook", "agent", "terminal-1"), ("hook", "risk-changes", "terminal-1")])
        for event in own:
            self.assertNotIn("run", event)

    def test_a_helper_of_the_run_is_marked_and_what_the_run_says_is_marked(self):
        events = self.run_and_read([
            INIT, said(text("Starting.")),
            {"line": said(tool("Agent", "d1", subagent_type="risk-changes", description="Look at the limits")),
             "hook": hooked("Agent", "handed work to risk-changes", subagent_type="risk-changes", call_id="d1")},
            {"line": said(tool("Read", "r1", file_path="inputs/lab_day/risk_instructions.csv"), parent="d1"),
             "hook": hooked("Read", "inputs/lab_day/risk_instructions.csv", path="inputs/lab_day/risk_instructions.csv", call_id="r1",
                            agent="risk-changes", agent_type="risk-changes", agent_id="a1")},
            RESULT])
        self.assertEqual(sorted({event["source"] for event in events}), ["agent", "hook"])
        self.assertTrue(all(event.get("run") is True for event in events), events)
        self.assertIn(("hook", "risk-changes"), [(event["source"], event["actor"]) for event in events])

    def test_a_write_in_a_persons_own_session_is_asked_for_and_not_done_and_a_write_of_the_run_is_done(self):
        self.start_fake([INIT, {"line": said(tool("Edit", "e1", file_path="runs/lab_day/findings.json")),
                                "hook": hooked("Edit", "runs/lab_day/findings.json", path="runs/lab_day/findings.json", call_id="e1")},
                         {"line": said(tool("Edit", "e2", file_path="premarket/checks/check_03_borrow.py")),
                          "hook": hooked("Edit", "premarket/checks/check_03_borrow.py", path="premarket/checks/check_03_borrow.py", call_id="e2")}],
                        hold=True)
        self.begin()
        for path in ("runs/lab_day/findings.json", "premarket/checks/check_03_borrow.py"):      # nobody is asked in a run nobody watches
            done = self.seen("edited %s" % path)
            self.assertEqual((done["kind"], done["run"], "asked" in done), ("write", True, False))
        own = {"session": "terminal-1", "session_id": "terminal-1"}
        self.hook(tool="Edit", summary="tests/test_borrow_rule.py", path="tests/test_borrow_rule.py", **own)
        self.hook(tool="Write", summary=".claude/agents/prices-positions.md", path=".claude/agents/prices-positions.md", **own)
        self.hook(tool="NotebookEdit", summary="notes.ipynb", path="notes.ipynb", **own)
        for text in ("asked to edit tests/test_borrow_rule.py", "asked to write .claude/agents/prices-positions.md", "asked to edit notes.ipynb"):
            asked = self.seen(text)                                         # the person may still say no: nothing says it was written
            self.assertEqual((asked["kind"], asked["asked"], asked["blocked"], "run" in asked), ("write", True, False, False))
        self.assertNotIn("edited tests/test_borrow_rule.py", [event["text"] for event in self.feed()])

    def test_in_a_persons_session_a_write_the_settings_allow_without_a_question_a_block_and_a_command_keep_their_words(self):
        own = {"session": "terminal-1", "session_id": "terminal-1"}
        self.hook(tool="Edit", summary="runs/practice/findings.json", path="runs/practice/findings.json", **own)        # Edit(/runs/**) is allowed
        self.hook(tool="Edit", summary="inputs/practice/alerts_check.csv", path="inputs/practice/alerts_check.csv", blocked=True,
                  reason="The morning's files are evidence as they arrived.", **own)
        self.hook(tool="Bash", summary="python3 -m premarket cite practice", **own)
        self.hook(tool="Read", summary="CLAUDE.md", path="CLAUDE.md", **own)
        self.seen("read CLAUDE.md")
        events = [event for event in self.feed() if event["source"] == "hook"]
        self.assertEqual([(event["kind"], event["text"]) for event in events], [
            ("write", "edited runs/practice/findings.json"), ("blocked", "was blocked from editing inputs/practice/alerts_check.csv"),
            ("command", "ran python3 -m premarket cite practice"), ("read", "read CLAUDE.md")])
        for event in events:
            self.assertNotIn("asked", event)

    def test_a_run_on_record_keeps_its_mark_when_the_app_starts_again_and_reads_the_log_anew(self):
        from premarket.practice.app import App
        self.run_and_read([INIT, {"line": said(tool("Read", "r1", file_path="inputs/lab_day/a.csv")),
                                  "hook": hooked("Read", "inputs/lab_day/a.csv", path="inputs/lab_day/a.csv", call_id="r1")}, RESULT])
        self.hook(session="terminal-1", session_id="terminal-1", tool="Read", summary="CLAUDE.md", path="CLAUDE.md")
        again = App(self.repo)                                          # nothing of the first app's memory
        again.watcher.look_at_log()
        marks = {event["text"]: event.get("run") for event in again.store.since(0)[0]}
        self.assertEqual(marks, {"read inputs/lab_day/a.csv": True, "read CLAUDE.md": None})

    def test_the_lines_of_a_loaded_saved_run_are_marked(self):
        import shutil
        from premarket.review import saved
        shutil.copytree(str(support.REPO_ROOT / "docs" / "example-runs" / "practice"), str(self.repo / "docs" / "example-runs" / "practice"))
        added = saved.add_saved_calls(self.repo, "practice")
        self.hook(session="terminal-1", session_id="terminal-1", tool="Read", summary="CLAUDE.md", path="CLAUDE.md")
        self.seen("read CLAUDE.md")
        lines = [event for event in self.feed() if event["source"] == "hook"]
        self.assertEqual(len(lines), added + 1)
        self.assertEqual([event.get("run") for event in lines], [True] * added + [None])
        self.assertEqual({event["session"] for event in lines[:-1]}, {"saved-practice-run"})


class VersionFollowsTheAgent(AgentCase):
    """A page that holds an old version must be told when the agent starts or ends, even if no file changed."""

    def statuses(self, day="lab_day"):
        return [s["status"] for s in self.get("/api/runs/%s" % day).json["steps"]]

    def test_the_version_changes_when_the_agent_starts_and_when_it_ends_with_no_file_touched(self):
        self.run_day()
        self.start_fake([assistant(text("Working."))], hold=True)
        stream = Stream(self)
        wait_for(lambda: stream.of("agent"))
        idle = self.get("/api/runs/lab_day").json
        self.assertEqual(idle["steps"][6]["status"], "idle")
        self.begin()
        running = self.get("/api/runs/lab_day").json
        self.assertEqual(running["steps"][6]["status"], "active")                    # step 7 is the first not done
        self.assertNotEqual(running["version"], idle["version"])
        # a page holding the old version is not told "unchanged"
        self.assertEqual(self.get("/api/runs/lab_day?version=" + idle["version"]).json["steps"][6]["status"], "active")
        self.assertEqual(self.get("/api/runs/lab_day?version=" + running["version"]).json, {"unchanged": True})
        self.assertTrue(wait_for(lambda: any(c["version"] == running["version"] for c in stream.of("change"))))
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()
        done = self.get("/api/runs/lab_day").json
        self.assertNotEqual(done["version"], running["version"])
        self.assertNotIn("active", [s["status"] for s in done["steps"]])
        self.assertEqual(done["steps"][6]["status"], "idle")
        told = self.get("/api/runs/lab_day?version=" + running["version"]).json
        self.assertEqual((told.get("unchanged"), told["version"]), (None, done["version"]))
        self.assertTrue(wait_for(lambda: any(c["version"] == done["version"] for c in stream.of("change"))))
        self.assertEqual({c["scenario"] for c in stream.of("change")}, {"lab_day"})
        self.assertEqual(sorted(path.name for path in (self.repo / "runs/lab_day").iterdir()),
                         ["agent_status.json", "evidence", "evidence.json", "evidence.md", "run.json"])   # the agent touched nothing: the runner wrote its status

    def test_a_stopped_agent_changes_the_version_too(self):
        self.run_day()
        self.start_fake([], hold=True)
        self.begin()
        running = self.get("/api/runs/lab_day").json["version"]
        self.app.agent.shutdown()
        self.finished()
        self.assertNotEqual(self.get("/api/runs/lab_day").json["version"], running)

    def test_another_days_version_does_not_follow_the_agent(self):
        self.run_day("sample_day")
        version = self.get("/api/runs/sample_day").json["version"]
        self.start_fake([], hold=True)
        self.begin("lab_day")
        self.assertEqual(self.get("/api/runs/sample_day").json["version"], version)
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()

    def test_a_day_with_no_run_folder_is_announced_when_the_agent_starts_on_it(self):
        stream = Stream(self)
        wait_for(lambda: stream.of("agent"))
        before = self.get("/api/runs/sample_day").json["version"]
        self.start_fake([], hold=True)
        self.begin("sample_day")
        changes = wait_for(lambda: [c for c in stream.of("change") if c["scenario"] == "sample_day"])
        self.assertTrue(changes)
        self.assertEqual(changes[-1]["version"], self.get("/api/runs/sample_day").json["version"])
        self.assertNotEqual(changes[-1]["version"], before)
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()

    def test_the_waiting_step_comes_back_when_the_agent_leaves_a_draft(self):
        self.run_day()
        self.write_findings()
        self.start_fake([], hold=True)
        self.begin()
        running = self.get("/api/runs/lab_day").json
        self.assertEqual(running["steps"][9]["status"], "active")
        self.write_draft()                     # the agent's draft is a file, so this one changes the version anyway
        (self.tmp / "bin" / "release").write_text("x")
        self.finished()
        after = self.get("/api/runs/lab_day").json
        self.assertEqual([s["status"] for s in after["steps"]][9:], ["done", "idle", "idle", "waiting", "waiting", "idle", "idle"])
        self.assertNotEqual(after["version"], running["version"])


class TheRecord(AgentCase):
    """A run started in the app leaves what `./pm agent` leaves: the day's status (runs/<day>/agent_status.json, which the board
    reads) and one line of runs/agent.log.jsonl, written by the same code (premarket/launch/claude_run.py and premarket/agent/record.py)."""

    STARTED = line(type="system", subtype="init", session_id="s1", claude_code_version="2.1.290")
    ENDED = line(type="result", subtype="success", session_id="s1", duration_ms=504000, total_cost_usd=2.89, num_turns=31,
                 is_error=False, modelUsage={"claude-opus-5-5": {"costUSD": 2.5}, "claude-sonnet-5-5": {"costUSD": 0.39}})
    KEYS = ["claude_code_version", "cost_usd", "day", "duration_s", "finished_at", "limits", "mode", "model_usage", "models", "note",
            "outcome", "refused", "runtime", "sdk_version", "session_id", "settings_fingerprint", "skills", "started_at", "subtype",
            "turns"]

    def status(self, day="lab_day"):
        return json.loads((self.repo / "runs" / day / "agent_status.json").read_text(encoding="utf-8"))

    def log(self):
        return [json.loads(text) for text in (self.repo / "runs" / "agent.log.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_the_status_says_starting_while_it_works_and_ran_when_it_is_done(self):
        self.start_fake([self.STARTED], hold=True)
        self.begin()
        self.assertEqual(self.status()["state"], "not_started")
        self.assertIn("starting", self.status()["reason"])
        self.assertFalse((self.repo / "runs" / "agent.log.jsonl").exists())
        self.start_fake([self.STARTED, self.ENDED])
        self.app.agent.shutdown()
        self.finished()
        self.begin()
        self.finished()
        self.assertEqual({key: self.status()[key] for key in ("state", "reason")}, {"state": "ran", "reason": "The agent finished and wrote its findings."})

    def test_one_line_of_the_log_keeps_what_ran_and_how_it_ended(self):
        self.start_fake([self.STARTED, self.ENDED])
        self.begin()
        self.finished()
        (record,) = self.log()
        self.assertEqual(sorted(record), self.KEYS)
        self.assertEqual((record["day"], record["mode"], record["runtime"], record["outcome"]), ("lab_day", "run", "cli", "done"))
        self.assertEqual((record["session_id"], record["claude_code_version"], record["turns"], record["cost_usd"], record["duration_s"]),
                         ("s1", "2.1.290", 31, 2.89, 504.0))
        self.assertEqual(record["models"], ["claude-opus-5-5", "claude-sonnet-5-5"])
        self.assertEqual(record["limits"], {"max_turns": 100, "max_minutes": 30, "max_budget_usd": 10})
        self.assertRegex(record["settings_fingerprint"], r"^[0-9a-f]{64}$")
        self.assertNoMachinePaths(json.dumps(record), "the log line")

    def test_a_recheck_is_recorded_as_one(self):
        self.start_fake([self.STARTED, self.ENDED])
        self.begin(mode="recheck")
        self.finished()
        self.assertEqual(self.log()[0]["mode"], "recheck")

    def test_a_run_that_fails_is_a_failed_line_and_the_agent_is_unavailable(self):
        self.start_fake([self.STARTED], code=3, error_text="Something broke.")
        self.begin()
        self.finished()
        (record,) = self.log()
        self.assertEqual((record["outcome"], record["note"]), ("failed", "Claude Code stopped with an error (exit code 3)."))
        self.assertEqual(self.status()["state"], "unavailable")

    def test_a_run_that_hits_a_limit_says_which_in_the_status(self):
        self.start_fake([line(type="result", subtype="error_max_turns", is_error=True, duration_ms=1000, total_cost_usd=1.0)], code=1)
        self.begin()
        self.finished()
        self.assertEqual(self.status()["state"], "over_budget")
        self.assertIn("all 100 turns it is allowed", self.status()["reason"])
        self.assertEqual(self.log()[0]["subtype"], "error_max_turns")

    def test_a_run_that_is_closed_with_the_app_is_a_stopped_line(self):
        self.start_fake([self.STARTED], hold=True)
        self.begin()
        wait_for(lambda: self.app.agent._run.recorder.session_id)
        self.app.agent.shutdown()
        self.finished()
        self.assertEqual(self.log()[0]["outcome"], "stopped")
        self.assertEqual(self.status()["state"], "unavailable")

    def test_a_run_that_did_not_start_is_on_the_record_as_one_that_did_not(self):
        (self.repo / ".claude/hooks/guard.py").unlink()
        self.start_fake([self.ENDED])
        self.post("/api/agent/start", {"scenario": "lab_day", "mode": "run"})
        self.assertEqual(self.status()["state"], "not_started")
        self.assertIn("guard.py is missing", self.status()["reason"])
        self.assertEqual(self.log()[0]["outcome"], "failed")

    def test_the_status_of_a_day_is_the_one_the_board_reads(self):
        self.run_day("practice")
        self.start_fake([self.STARTED, self.ENDED])
        self.begin("practice")
        self.finished()
        self.assertEqual(self.get("/api/board?day=practice").json["agent"]["state"], "ran")
        (self.repo / "config" / "flags.json").write_text(json.dumps({"agent_enabled": False}), encoding="utf-8")
        self.assertEqual(self.post("/api/agent/start", {"scenario": "practice", "mode": "run"}).error["code"], "agent_switched_off")
        self.assertEqual(self.get("/api/board?day=practice").json["agent"]["state"], "off")


class Stopping(AgentCase):
    def test_closing_the_app_stops_the_agent_and_the_feed_says_so(self):
        self.start_fake([assistant(text("Working."))], hold=True)
        self.begin()
        wait_for(lambda: self.get("/api/agent").json["last_text"])
        self.app.agent.shutdown()
        status = self.finished()
        self.assertFalse(status["running"])
        self.assertNotEqual(status["exit_code"], 0)
        self.assertNotIn("stopped", status)           # nothing in the page stops a run, so the state has no such field
        self.assertEqual([e["text"] for e in self.feed() if e["kind"] == "finish"], ["was stopped when the app closed."])
        self.app.agent.shutdown()                    # again: nothing to stop
        self.assertFalse(self.get("/api/agent").json["running"])

    def test_a_run_that_fails_by_itself_and_a_new_run_starts_clean(self):
        self.start_fake([RESULT], code=3)
        self.begin()
        status = self.finished()
        self.assertEqual(status["exit_code"], 3)
        self.start_fake([assistant(text("Working."))], hold=True)
        self.begin()
        self.app.agent.shutdown()
        self.assertNotEqual(self.finished()["exit_code"], 0)
        self.start_fake([RESULT])
        self.assertIsNone(self.begin()["exit_code"])      # the answer to the start itself already says it is a new run
        self.finished()

    def test_a_run_that_outlives_its_minutes_is_stopped_and_ends_as_a_failure_and_not_a_hang(self):
        self.start_fake([assistant(text("Working."))], hold=True)
        with mock.patch.object(agent_run, "seconds_allowed", lambda settings: 1.0):
            self.begin()
            status = self.finished()
        self.assertFalse(status["running"])
        self.assertNotEqual(status["exit_code"], 0)
        finish = [e for e in self.feed() if e["kind"] == "finish"]
        self.assertEqual([e["text"] for e in finish], ["stopped with an error: it ran out of time."])
        self.assertIn("allowed 30 minutes and was stopped", finish[0]["detail"])
        self.assertIn("raise run.max_minutes in agent.json", finish[0]["detail"])

    def test_a_run_that_reaches_a_limit_says_which_one_in_plain_words(self):
        for subtype, words in (("error_max_turns", "all 100 turns it is allowed"), ("error_max_budget_usd", "spending limit of $10.00")):
            self.start_fake([line(type="result", subtype=subtype, is_error=True, duration_ms=1000, total_cost_usd=1.0)], code=1)
            self.begin()
            self.finished()
            finish = [e for e in self.feed() if e["kind"] == "finish"][-1]
            self.assertTrue(finish["text"].startswith("stopped with an error"), finish)
            self.assertIn(words, finish["detail"])

    def test_closing_the_app_does_not_leave_claude_code_running(self):
        self.start_fake([], hold=True)
        self.begin()
        process = self.app.agent._run.process
        self.assertIsNone(process.poll())
        self.running.stop()
        self.assertTrue(wait_for(lambda: process.poll() is not None, timeout=10))


if __name__ == "__main__":
    unittest.main()
