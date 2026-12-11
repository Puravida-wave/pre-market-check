"""What one run of the agent was, and how it ended: the settings every start passes, the record that keeps what ran, the status the
board reads, and the switch that turns the stage off. `claude` is a small program of this test that prints what Claude Code
prints: no model is started and no key is read."""
from __future__ import annotations

import json
import os
import stat
import sys
import unittest
from pathlib import Path
from unittest import mock

import support
from support import capture
from premarket.agent import record as agent_record, run as agent_run, stage as agent_stage
from premarket.launch import commands

CLAUDE_PROGRAM = '''#!%(python)s
import json, os, sys, time
if os.environ.get("FAKE_CLAUDE_OUT"):
    with open(os.environ["FAKE_CLAUDE_OUT"], "w") as handle:
        json.dump({"argv": sys.argv[1:], "env": dict(os.environ), "cwd": os.getcwd()}, handle)
mode = os.environ.get("FAKE_CLAUDE_MODE", "success")
print(json.dumps({"type": "system", "subtype": "init", "session_id": "session-7", "claude_code_version": "2.1.290",
                  "skills": ["premarket-run"], "slash_commands": ["premarket-run"]}), flush=True)
print(json.dumps({"type": "assistant", "session_id": "session-7", "message": {"content": [{"type": "text", "text": "Looking into it."}]}}), flush=True)
if mode == "sleep":
    time.sleep(60)
if mode == "crash":
    sys.exit(3)
subtype = {"max_turns": "error_max_turns", "budget": "error_max_budget_usd", "error": "error_during_execution"}.get(mode, "success")
print(json.dumps({"type": "result", "subtype": subtype, "is_error": subtype != "success", "session_id": "session-7", "num_turns": 31,
                  "duration_ms": 504000, "total_cost_usd": 0.4321, "permission_denials": [{"tool_name": "Bash"}],
                  "modelUsage": {"claude-opus-5-5": {"costUSD": 0.4}, "claude-sonnet-5-5": {"costUSD": 0.03}}}), flush=True)
'''


class Run(support.TempCase):
    """A folder with the guard, the stop check and the settings, and a `claude` that behaves as the test asks."""

    def setUp(self):
        super().setUp()
        self.root = support.copy_guard(self.tmp / "repo")
        for name in (".claude/skills/premarket-run/SKILL.md", "agent.json"):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_bytes((support.REPO_ROOT / name).read_bytes())
        self.script = self.tmp / "claude"
        self.script.write_text(CLAUDE_PROGRAM % {"python": sys.executable}, encoding="utf-8")
        self.script.chmod(self.script.stat().st_mode | stat.S_IXUSR)
        self.seen = self.tmp / "seen.json"
        patch = mock.patch.dict(os.environ, {"FAKE_CLAUDE_OUT": str(self.seen)})
        patch.start()
        self.addCleanup(patch.stop)

    def start(self, mode="success", step="agent", version=(2, 1, 284), **more):
        """Run the agent step the way `./pm agent` does, with this test's claude. Returns (exit code, output, errors)."""
        os.environ["FAKE_CLAUDE_MODE"] = mode
        command = commands.with_run_options(commands.step_command(step, "practice"), self.root)
        return capture(commands.run_command, command, self.root, which=lambda name: str(self.script), version_of=lambda program: version,
                       **more)

    def log(self):
        return agent_record.read_records(self.root)

    def status(self):
        return agent_stage.read_status(self.root, "practice")


class AClaudeCodeThatIsTooOld(Run):
    """The runner does not start a run on a Claude Code older than the pinned models need (the minimum and the sentence are
    `./pm ready`'s), and says so on the day and in the log."""

    def test_an_older_claude_code_starts_nothing_and_the_day_says_it_is_unavailable(self):
        code, out, err = self.start(version=(2, 1, 283))
        self.assertEqual(code, 127)
        self.assertFalse(self.seen.exists())                          # claude was never started
        self.assertIn("Claude Code 2.1.283 is older than 2.1.284, which the pinned models need", err)
        self.assertIn("claude update", err)                           # the way to fix it, as `ready` says it
        status = self.status()
        self.assertEqual(status["state"], "unavailable")
        self.assertEqual(status["reason"], "Claude Code 2.1.283 is older than 2.1.284, which the pinned models need: it would stop a "
                                           "run at once with an unknown model.")
        (line,) = self.log()
        self.assertEqual((line["outcome"], line["day"], line["mode"], line["runtime"]), ("failed", "practice", "run", "cli"))
        self.assertIn("older than 2.1.284", line["note"])

    def test_the_recheck_is_refused_the_same_way(self):
        self.assertEqual(self.start(step="recheck", version=(2, 1, 98))[0], 127)
        self.assertFalse(self.seen.exists())
        self.assertEqual(self.log()[0]["mode"], "recheck")

    def test_the_minimum_and_a_newer_one_start_and_a_version_that_cannot_be_told_is_not_a_reason_to_refuse(self):
        for version in ((2, 1, 284), (2, 2, 0), (3, 0, 0), None):
            code, out, err = self.start(version=version)
            self.assertEqual(code, 0, (version, err))
            self.assertTrue(self.seen.exists(), version)
            self.seen.unlink()
            self.assertEqual(self.status()["state"], "ran", version)

    def test_a_run_that_started_has_its_version_in_the_record(self):
        self.start(version=(2, 1, 290))
        self.assertEqual(self.log()[0]["claude_code_version"], "2.1.290")         # the start message says the same here


class EverySettingIsPassed(Run):
    """The stage is kept tight the same way for both ways of starting the agent: through the environment of the process."""

    def test_each_setting_of_the_stage_reaches_claude_code_in_its_environment(self):
        self.assertEqual(self.start()[0], 0)
        seen = json.loads(self.seen.read_text(encoding="utf-8"))["env"]
        wanted = {"PREMARKET_HEADLESS": "1",                              # nobody is at the keyboard
                  "CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS": "1",         # only the four named helpers
                  "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1",            # a helper cannot start a helper
                  "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS": "4",            # at most four at once
                  "CLAUDE_CODE_DISABLE_WORKFLOWS": "1",                   # no dynamic workflows
                  "CLAUDE_CODE_FORK_SUBAGENT": "0",                       # no forks
                  "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",                 # no automatic memory
                  "CLAUDE_CODE_SIMPLE": "",                               # never bare mode: it would switch the guard off
                  "PREMARKET_ACTIVITY": "on"}                             # the guard's log is on: the stop check reads it
        self.assertEqual(wanted, agent_run.stage_environment())
        for name, value in wanted.items():
            with self.subTest(setting=name):
                self.assertEqual(seen.get(name), value)

    def test_a_shell_that_loosens_a_setting_does_not_reach_the_agent(self):
        loosened = {"CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "9", "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "0", "CLAUDE_CODE_DISABLE_WORKFLOWS": "0",
                    "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS": "99", "CLAUDE_CODE_FORK_SUBAGENT": "1", "PREMARKET_HEADLESS": "0",
                    "CLAUDE_CODE_SIMPLE": "1"}
        with mock.patch.dict(os.environ, loosened):
            self.assertEqual(self.start()[0], 0)
        seen = json.loads(self.seen.read_text(encoding="utf-8"))["env"]
        for name, value in agent_run.stage_environment().items():
            self.assertEqual(seen[name], value, name)

    def test_the_model_and_the_turn_and_spending_caps_come_from_the_card_and_there_is_never_a_bare_mode(self):
        self.start()
        argv = json.loads(self.seen.read_text(encoding="utf-8"))["argv"]
        self.assertEqual(argv[argv.index("--model") + 1], "claude-opus-5-5")
        self.assertEqual(argv[argv.index("--max-turns") + 1], "100")
        self.assertEqual(argv[argv.index("--max-budget-usd") + 1], "10")
        self.assertNotIn("--bare", argv)       # it would skip the hooks, and the guard with them
        self.assertNotIn("--bare", Path(commands.__file__).read_text(encoding="utf-8").replace("`--bare`", ""))
        self.assertEqual(json.loads(self.seen.read_text(encoding="utf-8"))["env"].get("CLAUDE_CODE_SIMPLE"), "")   # bare mode is off, whatever the shell says
        self.assertEqual(Path(json.loads(self.seen.read_text(encoding="utf-8"))["cwd"]).resolve(), self.root.resolve())

    def test_the_deny_rules_that_keep_the_helpers_to_the_four_are_in_every_copy_of_the_settings(self):
        copies = (".claude/settings.json", "workshop/start/.claude/settings.json")
        for name in copies:
            settings = json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))
            for rule in agent_run.denied_agents():
                self.assertIn(rule, settings["permissions"]["deny"], "%s lacks %s" % (name, rule))
            self.assertIs(settings["autoMemoryEnabled"], False, name)
        self.assertEqual(agent_run.denied_agents(), ["Agent(claude)", "Agent(claude-code-guide)", "Agent(statusline-setup)",
                                                     "Agent(general-purpose)", "Agent(Explore)", "Agent(Plan)", "Agent(web-fetch)",
                                                     "Agent(fork)", "Agent(judge)", "Workflow"])

    def test_the_four_helpers_are_the_only_agents_and_each_is_pinned_and_read_only(self):
        agents = sorted(path.stem for path in (support.REPO_ROOT / ".claude" / "agents").glob("*.md"))
        self.assertEqual(agents, sorted(agent_run.HELPERS + ("judge",)))
        for name in agent_run.HELPERS:
            text = (support.REPO_ROOT / (".claude/agents/%s.md" % name)).read_text(encoding="utf-8")
            head = text.split("---")[1]
            self.assertIn("\ntools: Read, Grep, Glob\n", head, name)
            self.assertIn("\nmodel: %s\n" % agent_run.HELPER_MODEL, head, name)
            self.assertNotIn("suggested_owner", text, name)
            self.assertIn("suggested_route", text, name)
        judge = (support.REPO_ROOT / ".claude" / "agents" / "judge.md").read_text(encoding="utf-8").split("---")[1]
        self.assertIn("\nmodel: claude-opus-5-5\n", judge)


class WhatIsRecorded(Run):
    def test_a_good_run_keeps_what_ran_the_models_the_versions_the_session_the_cost_the_limits_and_the_settings(self):
        self.assertEqual(self.start()[0], 0)
        record, = self.log()
        self.assertEqual({key: record[key] for key in ("day", "mode", "runtime", "outcome", "subtype", "turns", "cost_usd", "refused",
                                                      "session_id", "claude_code_version", "sdk_version", "models", "duration_s")},
                         {"day": "practice", "mode": "run", "runtime": "cli", "outcome": "done", "subtype": "success", "turns": 31,
                          "cost_usd": 0.4321, "refused": 1, "session_id": "session-7", "claude_code_version": "2.1.290",
                          "sdk_version": None, "models": ["claude-opus-5-5", "claude-sonnet-5-5"], "duration_s": 504.0})
        self.assertEqual(sorted(record["model_usage"]), ["claude-opus-5-5", "claude-sonnet-5-5"])
        self.assertEqual(record["limits"], {"max_turns": 100, "max_minutes": 30, "max_budget_usd": 10})
        self.assertRegex(record["settings_fingerprint"], r"^[0-9a-f]{64}$")
        for key in ("started_at", "finished_at"):
            self.assertRegex(record[key], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_the_version_is_the_one_the_start_message_names_else_the_one_the_program_gave_when_asked(self):
        self.start()
        self.assertEqual(self.log()[0]["claude_code_version"], "2.1.290")           # the start message of this claude: the one that ran
        record = agent_record.Recorder(self.root, "practice", "run", "cli", agent_run.DEFAULTS)
        record.claude_code_version = "2.1.284"                                      # `claude --version`, asked before the run
        record.feed({"type": "system", "subtype": "init"})                          # a start message that does not say
        self.assertEqual(record.claude_code_version, "2.1.284")
        record.feed({"type": "system", "subtype": "init", "claude_code_version": "2.1.301"})
        self.assertEqual(record.claude_code_version, "2.1.301")

    def test_a_recheck_is_recorded_as_one(self):
        self.start(step="recheck")
        self.assertEqual(self.log()[0]["mode"], "recheck")

    def test_the_fingerprint_is_the_same_for_the_same_settings_and_moves_with_each_file_that_shapes_a_run(self):
        first = agent_record.settings_fingerprint(self.root)
        self.assertEqual(first, agent_record.settings_fingerprint(self.root))
        for name, change in ((".claude/settings.json", lambda text: text.replace('"autoMemoryEnabled": false', '"autoMemoryEnabled": true')),
                             (".claude/hooks/guard.py", lambda text: text + "\n# changed\n"),
                             (".claude/skills/premarket-run/SKILL.md", lambda text: text + "\nchanged\n"),
                             ("agent.json", lambda text: text.replace('"max_turns": 100', '"max_turns": 50'))):
            path = self.root / name
            original = path.read_text(encoding="utf-8")
            path.write_text(change(original), encoding="utf-8")
            self.assertNotEqual(agent_record.settings_fingerprint(self.root), first, name)
            path.write_text(original, encoding="utf-8")
        self.assertEqual(agent_record.settings_fingerprint(self.root), first)

    def test_the_environment_and_the_deny_rules_are_part_of_the_fingerprint(self):
        first = agent_record.settings_fingerprint(self.root)
        with mock.patch.dict(agent_run.STAGE_ENVIRONMENT, {"CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "3"}):
            self.assertNotEqual(agent_record.settings_fingerprint(self.root), first)
        with mock.patch.object(agent_run, "DENIED", agent_run.DENIED[:-1]):
            self.assertNotEqual(agent_record.settings_fingerprint(self.root), first)

    def test_the_log_keeps_every_run_and_a_line_that_is_not_a_run_is_skipped(self):
        self.start()
        self.start(step="recheck")
        with open(str(self.root / agent_record.LOG), "a", encoding="utf-8") as handle:
            handle.write('not json\n[1]\n{"no": "day"}\n')
        self.assertEqual([r["mode"] for r in agent_record.read_records(self.root, "practice")], ["run", "recheck"])
        self.assertEqual(agent_record.read_records(self.root, "lab_day"), [])

    def test_a_record_that_cannot_be_written_does_not_fail_the_run(self):
        (self.root / "runs").write_text("a file where the folder should be", encoding="utf-8")
        code, out, err = self.start()
        self.assertEqual(code, 0)
        self.assertIn("could not be written", err)


class TheStatusTheBoardReads(Run):
    def test_a_finished_run_is_ran_and_the_file_has_exactly_the_shape_the_board_reads(self):
        self.start()
        status = self.status()
        self.assertEqual(sorted(status), ["at", "reason", "state"])
        self.assertEqual(status["state"], "ran")
        self.assertEqual(status["reason"], "The agent finished and wrote its findings.")
        self.assertRegex(status["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(sorted(json.loads((self.root / "runs" / "practice" / "agent_status.json").read_text())), ["at", "reason", "state"])

    def test_the_run_that_is_going_shows_as_not_started_so_an_earlier_run_is_never_taken_for_it(self):
        agent_stage.write_status(self.root, "practice", "ran", "The agent finished and wrote its findings.")
        record = agent_record.Recorder(self.root, "practice", "recheck", "cli", agent_run.DEFAULTS)
        record.begin()
        self.assertEqual(self.status()["state"], "not_started")
        self.assertIn("starting", self.status()["reason"])

    def test_a_run_that_reaches_a_limit_is_over_budget_and_says_which(self):
        for mode, words in (("max_turns", "used all 100 turns it is allowed"), ("budget", "reached its spending limit of $10.00")):
            code, out, err = self.start(mode)
            self.assertEqual(code, 1, mode)
            self.assertEqual(self.status()["state"], "over_budget", mode)
            self.assertIn(words, self.status()["reason"])
            self.assertEqual(self.log()[-1]["outcome"], "failed")

    def test_a_run_that_outlives_its_minutes_is_over_budget_too(self):
        with mock.patch.object(agent_run, "seconds_allowed", lambda settings: 1):
            code, out, err = self.start("sleep")
        self.assertEqual(code, 1)
        self.assertEqual(self.status()["state"], "over_budget")
        self.assertIn("ran out of time: it is allowed 30 minutes", self.status()["reason"])

    def test_claude_code_that_fails_or_dies_is_unavailable_with_one_plain_sentence(self):
        for mode in ("error", "crash"):
            code, out, err = self.start(mode)
            self.assertNotEqual(code, 0, mode)
            status = self.status()
            self.assertEqual(status["state"], "unavailable", mode)
            self.assertNotIn("\n", status["reason"])
            self.assertEqual(self.log()[-1]["outcome"], "failed")

    def test_no_claude_code_is_unavailable_and_the_run_is_still_on_record(self):
        command = commands.with_run_options(commands.step_command("agent", "practice"), self.root)
        code, out, err = capture(commands.run_command, command, self.root, which=lambda name: None)
        self.assertEqual(code, 127)
        self.assertEqual(self.status()["state"], "unavailable")
        self.assertIn("Claude Code was not found on this machine", self.status()["reason"])
        self.assertEqual(self.log()[-1]["outcome"], "failed")

    def test_a_guard_that_does_not_hold_means_it_was_not_started(self):
        (self.root / ".claude/hooks/guard.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        code, out, err = self.start()
        self.assertEqual(code, 2)
        self.assertEqual(self.status()["state"], "not_started")
        self.assertIn("The agent was not started", self.status()["reason"])
        self.assertFalse(self.seen.exists())       # claude was never started

    def test_a_job_card_that_cannot_be_used_means_it_was_not_started(self):
        (self.root / "agent.json").write_text(json.dumps({"run": {"model": "--bad"}}), encoding="utf-8")
        command = commands.step_command("agent", "practice")
        code, out, err = capture(commands.run_command, command, self.root, which=lambda name: str(self.script))
        self.assertEqual(code, 2)
        self.assertEqual(self.status()["state"], "not_started")
        self.assertFalse(self.seen.exists())

    def test_a_person_pressing_ctrl_c_is_unavailable_and_logged_as_stopped(self):
        record = agent_record.Recorder(self.root, "practice", "run", "cli", agent_run.DEFAULTS)
        record.finish(130, "stopped by a person")
        self.assertEqual(self.status()["state"], "unavailable")
        self.assertIn("A person stopped the agent", self.status()["reason"])
        self.assertEqual(self.log()[-1]["outcome"], "stopped")

    def test_only_the_first_finish_writes(self):
        record = agent_record.Recorder(self.root, "practice", "run", "cli", agent_run.DEFAULTS)
        self.assertIsNotNone(record.finish(0))
        self.assertIsNone(record.finish(1, "later"))
        self.assertEqual(len(self.log()), 1)

    def test_the_notes_of_the_saved_run_say_so_with_one_more_key_and_a_status_of_the_persons_own_agents_never_does(self):
        agent_stage.write_status(self.root, "practice", "ran", "These notes are from the saved run.", saved=True)
        saved = self.status()
        self.assertEqual(sorted(saved), ["at", "reason", "saved", "state"])
        self.assertIs(saved["saved"], True)
        agent_stage.write_status(self.root, "practice", "ran", "The agent finished and wrote its findings.")
        self.assertNotIn("saved", self.status())
        self.assertNotIn("saved", json.loads((self.root / "runs" / "practice" / "agent_status.json").read_text()))
        (self.root / "runs" / "practice" / "agent_status.json").write_text(json.dumps(
            {"state": "ran", "reason": "x", "at": "y", "saved": "yes"}), encoding="utf-8")
        self.assertNotIn("saved", self.status())          # only true means saved

    def test_loading_the_saved_run_writes_the_status_the_same_way_with_its_time(self):
        from premarket.review import saved
        self.root.joinpath("docs", "example-runs").mkdir(parents=True)
        for name in ("practice",):
            (self.root / "docs" / "example-runs" / name).mkdir()
            (self.root / "docs" / "example-runs" / name / "findings.json").write_text('{"findings": []}', encoding="utf-8")
        saved.load_saved_run(self.root, "practice")
        status = self.status()
        self.assertEqual((status["state"], status["saved"]), ("ran", True))
        self.assertRegex(status["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_a_state_that_is_not_one_of_the_five_is_refused(self):
        with self.assertRaises(ValueError):
            agent_stage.write_status(self.root, "practice", "maybe", "x")
        self.assertEqual(agent_stage.STATES, ("ran", "off", "unavailable", "over_budget", "not_started"))

    def test_a_status_that_is_not_the_shape_is_read_as_none(self):
        folder = self.root / "runs" / "practice"
        folder.mkdir(parents=True)
        for text in ("not json", "[1]", json.dumps({"state": "ran"}), json.dumps({"state": "maybe", "reason": "x", "at": "y"})):
            (folder / "agent_status.json").write_text(text, encoding="utf-8")
            self.assertIsNone(agent_stage.read_status(self.root, "practice"), text)


class ForARunnerThatReadsTheStreamItself(Run):
    """The app reads Claude Code's stream itself, so it hands the recorder each message and says how the process ended."""

    def recorder(self):
        return agent_record.Recorder(self.root, "practice", "run", "cli", agent_run.DEFAULTS)

    def test_each_way_the_process_can_end_is_one_status_and_one_line_of_the_log(self):
        success = {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 0.5, "num_turns": 9, "duration_ms": 9000}
        cases = (
            ("ran", dict(messages=[success], code=0)),
            ("over_budget", dict(messages=[dict(success, subtype="error_max_turns", is_error=True)], code=0)),
            ("over_budget", dict(messages=[dict(success, subtype="error_max_budget_usd", is_error=True)], code=0)),
            ("over_budget", dict(messages=[], code=-15, out_of_time=True)),
            ("unavailable", dict(messages=[success], code=0, stopped=True)),
            ("unavailable", dict(messages=[], code=3)),
            ("unavailable", dict(messages=[dict(success, is_error=True)], code=0)),
            ("unavailable", dict(messages=[], code=0)),                    # it exited cleanly and never said how it ended
        )
        for state, how in cases:
            record = self.recorder()
            for message in how["messages"]:
                record.feed(message)
            record.finish_stream(how["code"], stopped=how.get("stopped", False), out_of_time=how.get("out_of_time", False))
            self.assertEqual(self.status()["state"], state, how)
        self.assertEqual(len(self.log()), len(cases))
        self.assertEqual([line["outcome"] for line in self.log()], ["done", "failed", "failed", "failed", "stopped", "failed", "failed", "failed"])

    def test_a_message_of_a_shape_it_does_not_know_is_ignored(self):
        record = self.recorder()
        for message in (None, [1], "x", {"type": "assistant"}, {"type": "result", "modelUsage": "not a dict", "num_turns": True}):
            record.feed(message)
        record.finish_stream(1)
        self.assertEqual(self.log()[0]["models"], [])
        self.assertIsNone(self.log()[0]["turns"])


class TheKillSwitch(Run):
    """config/flags.json: one setting turns the agent stage off. The checks' findings still go out."""

    def set_flag(self, text):
        (self.root / "config").mkdir(exist_ok=True)
        (self.root / "config" / "flags.json").write_text(text, encoding="utf-8")

    def test_only_a_switch_that_says_true_starts_the_agent_and_the_repo_ships_it_that_way(self):
        self.set_flag(json.dumps({"agent_enabled": True}))
        self.assertIsNone(agent_stage.switched_off(self.root))
        self.assertIsNone(agent_stage.switched_off(support.REPO_ROOT))
        for name in ("config/flags.json", "workshop/start/config/flags.json"):
            self.assertEqual(json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))["agent_enabled"], True, name)

    def test_the_copy_the_reset_installs_is_the_file_in_use(self):
        self.assertEqual((support.REPO_ROOT / "config" / "flags.json").read_bytes(),
                         (support.REPO_ROOT / "workshop" / "start" / "config" / "flags.json").read_bytes())

    def test_a_switch_that_is_missing_keeps_the_agent_off_and_says_what_to_write(self):
        (self.root / "config" / "flags.json").unlink()
        reason = agent_stage.switched_off(self.root)
        self.assertIn("config/flags.json is missing, so the agent stage stays off", reason)
        self.assertIn('{"agent_enabled": true}', reason)
        self.assertNotIn("\n", reason)

    def test_a_link_that_points_nowhere_is_a_missing_switch_too(self):
        (self.root / "config" / "flags.json").unlink()
        (self.root / "config" / "flags.json").symlink_to(self.tmp / "nowhere.json")
        self.assertIn("is missing, so the agent stage stays off", agent_stage.switched_off(self.root))

    def test_a_file_without_the_exact_key_keeps_the_agent_off_whatever_else_it_says(self):
        for text in ("{}", '{"Agent_Enabled": false}', '{"agent_enabld": false}', '{"enabled": false}', '{"agent_enabled ": true}',
                     '{"AGENT_ENABLED": true}', '{"_about": "x"}'):
            self.set_flag(text)
            reason = agent_stage.switched_off(self.root)
            self.assertIn("has no agent_enabled setting, so the agent stage stays off", reason, text)
            self.assertIn('"agent_enabled": true', reason, text)

    def test_every_other_switch_that_cannot_be_read_or_is_not_true_or_false_stays_off_as_before(self):
        for text in ("", "\ufeff{\"agent_enabled\": true}", '{"agent_enabled": true,}', "null", "[]", '"agent_enabled"', '{"agent_enabled": "false"}',
                     '{"agent_enabled": 0}', '{"agent_enabled": 1}', '{"agent_enabled": null}', '{"agent_enabled": [true]}'):
            self.set_flag(text)
            self.assertIsNotNone(agent_stage.switched_off(self.root), text)
        (self.root / "config" / "flags.json").unlink()
        (self.root / "config" / "flags.json").mkdir()
        self.assertIsNotNone(agent_stage.switched_off(self.root))              # a folder is not a switch

    def test_no_runner_starts_the_agent_without_the_switch_and_each_says_why(self):
        (self.root / "config" / "flags.json").unlink()
        ran = []
        code, out, err = capture(commands.launch, commands.step_command("agent", "practice"), self.root, runner=lambda c, r: ran.append(c) or 0)
        self.assertEqual((code, ran), (0, []))
        self.assertIn("config/flags.json is missing, so the agent stage stays off", out)
        self.assertEqual(self.status()["state"], "off")
        from premarket.launch import headless
        self.assertTrue(headless.guard_problem(self.root).startswith("The agent was not started: config/flags.json is missing"))

    def test_switched_off_the_agent_does_not_start_says_so_and_succeeds(self):
        self.set_flag(json.dumps({"agent_enabled": False}))
        ran = []
        code, out, err = capture(commands.launch, commands.step_command("agent", "practice"), self.root, runner=lambda c, r: ran.append(c) or 0)
        self.assertEqual((code, ran, err), (0, [], ""))
        self.assertIn("The agent stage is switched off in config/flags.json", out)
        self.assertNotIn("Running:", out)
        self.assertEqual(self.status()["state"], "off")
        self.assertIn("The findings of the checks are still there", self.status()["reason"])
        self.assertFalse((self.root / agent_record.LOG).exists())       # nothing ran, so there is no run to record

    def test_a_recheck_and_the_scheduler_are_held_by_it_too(self):
        self.set_flag(json.dumps({"agent_enabled": False}))
        ran = []
        with mock.patch.object(commands, "run_command", lambda command, root: ran.append(command) or 0):
            for step in ("agent", "recheck"):
                code, out, err = capture(commands.run_step, step, "practice", self.root)
                self.assertEqual(code, 0, step)
        self.assertEqual(ran, [])

    def test_the_checks_do_not_wait_for_the_agent_and_cite_finds_nothing_to_check_without_failing(self):
        self.set_flag(json.dumps({"agent_enabled": False}))
        code, out, err = capture(commands.launch, commands.step_command("agent", "practice"), self.root)
        self.assertEqual(code, 0)
        # the engine step is another command and does not read the switch: its findings are written whatever it says
        runs = self.tmp / "runs"
        code, text = support.run_cli("run", "practice", "--runs-dir", str(runs), "--inputs-dir", str(support.INPUTS))
        self.assertEqual(code, 0, text)
        self.assertTrue((runs / "practice" / "evidence.json").is_file())
        agent_stage.write_status(self.tmp, "practice", "off", agent_stage.SWITCHED_OFF)
        code, text = support.run_cli("cite", "practice", "--runs-dir", str(runs), "--inputs-dir", str(support.INPUTS))
        self.assertEqual(code, 0, text)
        self.assertIn("The agent stage is switched off, so there are no findings to check", text)
        self.assertFalse((runs / "practice" / "findings.json").exists())

    def test_an_unreadable_switch_or_one_that_is_not_true_or_false_keeps_the_agent_off(self):
        for text, words in (("not json", "cannot be read"), ("[1]", "cannot be read"), ('{"agent_enabled": "yes"}', "must say true or false"),
                            ('{"agent_enabled": null}', "must say true or false"), ('{"agent_enabled": 1}', "must say true or false")):
            self.set_flag(text)
            reason = agent_stage.switched_off(self.root)
            self.assertIn(words, reason, text)
            self.assertIn("stays off", reason)

    def test_the_agent_cannot_change_the_switch_and_no_runner_can_be_loosened_by_it(self):
        from guard_support import decide
        for tool in ("Write", "Edit", "MultiEdit"):
            code, message = decide(tool, file_path="config/flags.json")
            self.assertEqual(code, 2, tool)
            self.assertIn("Whether the agent stage runs at all is the desk's decision", message)
        for command in ("python3 -m premarket set agent_enabled false --by Claude", "./pm set agent_enabled false --by Claude"):
            self.assertEqual(decide("Bash", command=command)[0], 2, command)
        settings = json.loads((support.REPO_ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
        self.assertIn("Edit(/config/**)", settings["permissions"]["deny"])           # the rules cover it when the hook cannot start


class WhenThePackageIsNotThere(unittest.TestCase):
    def test_the_version_of_the_sdk_is_none_without_the_package_and_never_raises(self):
        with mock.patch.dict(sys.modules, {"importlib.metadata": None}):
            self.assertIsNone(agent_record.sdk_version())

    def test_models_come_from_the_usage_in_name_order(self):
        self.assertEqual(agent_record.models_of({"b": {}, "a": {}}), ["a", "b"])
        self.assertEqual(agent_record.models_of(None), [])
        self.assertEqual(agent_record.first_sentence("It used all 100 turns. If the morning needs more, raise it."), "It used all 100 turns.")


if __name__ == "__main__":
    unittest.main()
