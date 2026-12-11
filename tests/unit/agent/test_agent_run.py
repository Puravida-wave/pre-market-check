"""How the agent is run, in one place: the model and the limits every runner takes from the job card, agent.json "run"."""
from __future__ import annotations

import json
import unittest
from unittest import mock

import support
from support import capture
from premarket.agent import run as agent_run
from premarket.launch import commands
from premarket.agent.run import RunConfigError, read_run_config

OPUS = ["--model", "claude-opus-5-5", "--max-turns", "100", "--max-budget-usd", "10"]


class TheCard(support.TempCase):
    def write(self, run, name="agent.json"):
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"name": "x", "run": run} if name == "agent.json" else run), encoding="utf-8")

    def test_without_a_card_or_a_block_the_defaults_are_the_pinned_opus_100_turns_30_minutes_and_10_dollars(self):
        self.assertEqual(read_run_config(self.tmp), {"model": "claude-opus-5-5", "max_turns": 100, "max_minutes": 30, "max_budget_usd": 10.0})
        (self.tmp / "agent.json").write_text(json.dumps({"name": "x"}), encoding="utf-8")
        self.assertEqual(read_run_config(self.tmp)["model"], "claude-opus-5-5")

    def test_the_shipped_cards_say_the_same_run_so_every_start_state_runs_alike(self):
        for name in ("agent.json", "workshop/start/agent.json"):
            card = json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))
            self.assertEqual(card["run"], {"model": "claude-opus-5-5", "max_turns": 100, "max_minutes": 30, "max_budget_usd": 10}, name)
        self.assertEqual(read_run_config(support.REPO_ROOT), agent_run.DEFAULTS)
        self.assertFalse((support.REPO_ROOT / "config" / "agent_run.json").exists())

    def test_a_block_over_the_defaults(self):
        self.write({"model": "claude-sonnet-4-5", "max_turns": 40, "max_minutes": 12, "max_budget_usd": 2.5})
        self.assertEqual(read_run_config(self.tmp), {"model": "claude-sonnet-4-5", "max_turns": 40, "max_minutes": 12, "max_budget_usd": 2.5})
        self.write({"model": "sonnet"})
        self.assertEqual(read_run_config(self.tmp), dict(agent_run.DEFAULTS, model="sonnet"))

    def test_a_plain_name_or_a_model_id_is_a_model(self):
        for model in ("opus", "sonnet", "haiku", "Opus", "claude-opus-4-5", "claude-sonnet-4-5-20250929", "opus[1m]", "claude-opus-4-5[1m]"):
            self.write({"model": model})
            self.assertEqual(read_run_config(self.tmp)["model"], model)

    def test_anything_that_could_be_another_option_or_a_path_or_a_command_is_not(self):
        for model in ("", " opus", "opus ", "opus 4", "-x", "--model", "--help", "a/b", "../x", "opus;ls", "$(ls)", "x" * 70, 5, None,
                      ["opus"], True, "opus[", "opus[]", "opus[1m"):
            self.write({"model": model})
            with self.assertRaises(RunConfigError, msg=repr(model)) as caught:
                read_run_config(self.tmp)
            self.assertIn("agent.json (run): model must be a plain model name like opus, or a model id like claude-opus-4-5.", str(caught.exception))

    def test_a_limit_that_is_not_a_sensible_number_is_refused_in_plain_words(self):
        for run, words in (({"max_turns": 0}, "max_turns must be a number above 0 and up to 1000"),
                           ({"max_turns": True}, "max_turns must be a number"), ({"max_turns": 2.5}, "max_turns must be a whole number"),
                           ({"max_turns": 1001}, "max_turns must be a number"), ({"max_minutes": 0}, "max_minutes must be a number above 0 and up to 1440"),
                           ({"max_minutes": "30"}, "max_minutes must be a number"), ({"max_minutes": 1.5}, "max_minutes must be a whole number"),
                           ({"max_budget_usd": -1}, "max_budget_usd must be a number above 0 and up to 1000"),
                           ({"max_budget_usd": "5"}, "max_budget_usd must be a number"), ({"turns": 3}, "a setting the runner does not know: turns")):
            self.write(run)
            with self.assertRaises(RunConfigError, msg=run) as caught:
                read_run_config(self.tmp)
            self.assertIn("agent.json (run)", str(caught.exception))
            self.assertIn(words, str(caught.exception))
        self.write([1])
        with self.assertRaises(RunConfigError):
            read_run_config(self.tmp)

    def test_a_card_that_cannot_be_read_is_said_plainly(self):
        (self.tmp / "agent.json").write_text("{nope", encoding="utf-8")
        with self.assertRaises(RunConfigError) as caught:
            read_run_config(self.tmp)
        self.assertIn("agent.json cannot be read", str(caught.exception))

    def test_a_card_without_a_block_and_a_folder_without_a_card_run_on_the_defaults(self):
        (self.tmp / "agent.json").write_text(json.dumps({"name": "x"}), encoding="utf-8")
        self.assertEqual(read_run_config(self.tmp), agent_run.DEFAULTS)
        (self.tmp / "agent.json").unlink()
        self.assertEqual(read_run_config(self.tmp), agent_run.DEFAULTS)

    def test_the_words_claude_is_given_and_the_sentences_for_a_limit(self):
        self.assertEqual(agent_run.options_for_claude(agent_run.DEFAULTS), OPUS)
        self.assertEqual(agent_run.options_for_claude(dict(agent_run.DEFAULTS, max_budget_usd=2.5))[-2:], ["--max-budget-usd", "2.5"])
        self.assertEqual(agent_run.seconds_allowed(agent_run.DEFAULTS), 1800)
        self.assertIn("all 100 turns it is allowed", agent_run.reason_for("error_max_turns", agent_run.DEFAULTS))
        self.assertIn("spending limit of $10.00", agent_run.reason_for("error_max_budget_usd", agent_run.DEFAULTS))
        self.assertIn("raise run.max_turns in agent.json", agent_run.reason_for("error_max_turns", agent_run.DEFAULTS))
        self.assertIsNone(agent_run.reason_for("success", agent_run.DEFAULTS))
        self.assertIn("allowed 30 minutes and was stopped", agent_run.OUT_OF_TIME % agent_run.DEFAULTS)


class TheRunIsKeptToThisRepo(support.TempCase):
    """`claude -p` is started with the words that make a run the same on every machine: the person's own Claude Code settings,
    helpers and connectors are left out, a call no rule allows is refused, and the allow list is the SDK runner's."""

    def words(self, step="agent"):
        return commands.with_run_options(commands.step_command(step, "practice"), self.tmp).argv()

    def test_the_project_settings_only_no_connector_the_project_did_not_name_and_a_call_no_rule_allows_is_refused(self):
        words = self.words()
        self.assertEqual(words[words.index("--setting-sources") + 1], "project")
        self.assertIn("--strict-mcp-config", words)
        self.assertEqual(words[words.index("--permission-mode") + 1], "dontAsk")
        for step in ("agent", "recheck"):
            self.assertEqual(self.words(step)[self.words(step).index("--setting-sources"):][:5],
                             ["--setting-sources", "project", "--strict-mcp-config", "--permission-mode", "dontAsk"])
        for loosened in ("--bare", "--dangerously-skip-permissions", "bypassPermissions", "acceptEdits", "--mcp-config",
                         "--add-dir", "user", "local"):
            self.assertNotIn(loosened, words)

    def test_the_stage_flags_are_exactly_these(self):
        self.assertEqual(agent_run.stage_flags(), support.STAGE_WORDS)
        self.assertEqual(self.words()[-len(support.STAGE_WORDS) - len(OPUS):-len(OPUS)], support.STAGE_WORDS)
        self.assertEqual(self.words()[-len(OPUS):], OPUS)

    def test_the_allow_list_is_the_one_the_sdk_runner_passes(self):
        from premarket.launch import agent_sdk
        words = self.words()
        allowed = words[words.index("--allowedTools") + 1:words.index("--model")]
        self.assertEqual(allowed, list(agent_run.ALLOWED_TOOLS))
        class Options:
            def __init__(self, **given):
                self.__dict__.update(given)
        class Sdk:
            ClaudeAgentOptions = Options
            class HookMatcher:
                def __init__(self, hooks):
                    self.hooks = hooks
        options = agent_sdk.build_options(Sdk, self.tmp, agent_run.DEFAULTS)
        self.assertEqual(options.allowed_tools, allowed)
        self.assertEqual((options.permission_mode, options.setting_sources), ("dontAsk", ["project"]))

    def test_what_a_run_needs_is_allowed_and_what_it_must_not_do_is_not(self):
        allowed = agent_run.ALLOWED_TOOLS
        for need in ("Bash(python3 -m premarket *)", "Edit(/runs/**)", "Agent", "Skill", "Read(/**)"):
            self.assertIn(need, allowed)
        settings = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]
        for rule in settings["allow"]:
            self.assertIn(rule, allowed)
        for rule in settings["deny"] + settings["ask"]:
            self.assertNotIn(rule, allowed)
        for rule in allowed:
            self.assertFalse(rule.startswith(("WebFetch", "WebSearch", "mcp__", "Write(", "Grep(", "Glob(")), rule)
        self.assertEqual([rule for rule in allowed if rule.startswith("Read")], ["Read(/**)"])      # this folder, not any path


class EveryLauncherPassesIt(support.TempCase):
    def test_a_command_that_starts_claude_code_gets_the_model_and_the_limits_and_no_other_command_does(self):
        self.assertEqual(commands.with_run_options(commands.step_command("agent", "practice"), self.tmp).shown(),
                         support.with_stage('claude -p "/premarket-run practice" --output-format stream-json --verbose --model '
                                            "claude-opus-5-5 --max-turns 100 --max-budget-usd 10"))
        (self.tmp / "agent.json").write_text(json.dumps({"run": {"model": "sonnet", "max_turns": 30}}), encoding="utf-8")
        recheck = commands.with_run_options(commands.step_command("recheck", "practice", "13:30"), self.tmp)
        self.assertEqual(recheck.shown(), support.with_stage('PREMARKET_AT=13:30 claude -p "/premarket-run recheck practice" '
                                                             "--output-format stream-json --verbose --model sonnet --max-turns 30 "
                                                             "--max-budget-usd 10"))
        self.assertEqual(commands.with_run_options(recheck, self.tmp).words, recheck.words)             # never twice
        for step in ("run", "cite", "judge"):
            command = commands.step_command(step, "practice")
            self.assertIs(commands.with_run_options(command, self.tmp), command)
        sdk = commands.step_command("agent", "practice", runtime="sdk")
        self.assertIs(commands.with_run_options(sdk, self.tmp), sdk)           # the SDK runner reads the card itself

    def test_the_command_the_person_sees_is_the_command_that_runs(self):
        support.copy_switch(self.tmp)
        ran = []
        code, out, err = capture(commands.launch, commands.step_command("agent", "practice"), self.tmp,
                                 runner=lambda command, root: ran.append(command.argv()) or 0)
        self.assertEqual(code, 0)
        self.assertIn(support.with_stage('Running: claude -p "/premarket-run practice" --output-format stream-json --verbose --model '
                                         "claude-opus-5-5 --max-turns 100 --max-budget-usd 10"), out)
        self.assertEqual(ran[0][-6:], OPUS)

    def test_settings_that_cannot_be_used_stop_the_command_with_a_plain_sentence_and_run_nothing(self):
        (self.tmp / "agent.json").write_text(json.dumps({"run": {"model": "--bad"}}), encoding="utf-8")
        ran = []
        code, out, err = capture(commands.launch, commands.step_command("agent", "practice"), self.tmp,
                                 runner=lambda command, root: ran.append(command) or 0)
        self.assertEqual((code, ran, out), (2, [], ""))
        self.assertIn("agent.json (run): model must be a plain model name like opus", err)

    def test_the_scheduler_and_its_cron_lines_carry_them_too(self):
        support.copy_switch(self.tmp)
        (self.tmp / "agent.json").write_text(json.dumps({"run": {"model": "sonnet"}}), encoding="utf-8")
        ran = []
        with mock.patch.object(commands, "run_command", lambda command, root: ran.append(command.shown()) or 0):
            capture(commands.run_step, "agent", "practice", self.tmp)
        self.assertEqual(ran, [support.with_stage('claude -p "/premarket-run practice" --output-format stream-json --verbose --model '
                                                  "sonnet --max-turns 100 --max-budget-usd 10")])


class AgentThatOutlivesItsMinutes(support.TempCase):
    """A run over its time is stopped and ends as a failure with a plain sentence. It never hangs the command or the app."""

    def test_the_command_line_stops_it_says_why_and_fails(self):
        import stat
        import sys
        support.copy_guard(self.tmp)
        script = self.tmp / "claude"
        script.write_text("#!%s\nimport time\ntime.sleep(60)\n" % sys.executable, encoding="utf-8")
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        with mock.patch.object(agent_run, "seconds_allowed", lambda settings: 1):
            code, out, err = capture(commands.run_command, commands.step_command("agent", "practice"), self.tmp, which=lambda name: str(script))
        self.assertEqual(code, 1)
        self.assertIn("It ran out of time: it is allowed 30 minutes and was stopped.", err)


if __name__ == "__main__":
    unittest.main()
