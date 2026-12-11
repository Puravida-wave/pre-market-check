"""The agent stage through the Claude Agent SDK. Every test injects a fake `claude_agent_sdk` module: nothing here
installs the package, starts Claude Code, reads a key or makes a call. The guard hook is the real script."""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import types
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from unittest import mock

import support
from support import capture
from premarket.agent import record as agent_record, run as agent_run, stage as agent_stage
from premarket.launch import agent_sdk, lab
from guard_support import decide

SETTINGS = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))


# ---- a stand-in for the package ------------------------------------------------------------------------------
@dataclass
class TextBlock:
    text: str


@dataclass
class ThinkingBlock:
    thinking: str
    signature: str = ""


@dataclass
class ToolUseBlock:
    id: str
    name: str
    input: dict


@dataclass
class ToolResultBlock:
    tool_use_id: str
    content: str = ""
    is_error: bool = False


@dataclass
class AssistantMessage:
    content: list
    model: str = "claude"
    parent_tool_use_id: str = None


@dataclass
class SystemMessage:
    subtype: str
    data: dict = field(default_factory=dict)


@dataclass
class ResultMessage:
    subtype: str = "success"
    duration_ms: int = 504000
    duration_api_ms: int = 400000
    is_error: bool = False
    num_turns: int = 31
    session_id: str = "s1"
    total_cost_usd: float = 0.4321
    usage: dict = None
    result: str = None
    permission_denials: list = None
    errors: list = None
    model_usage: dict = None


@dataclass
class HookMatcher:
    matcher: str = None
    hooks: list = field(default_factory=list)
    timeout: float = None


@dataclass
class ClaudeAgentOptions:
    cwd: str = None
    setting_sources: list = None
    system_prompt: object = None
    permission_mode: str = None
    allowed_tools: list = None
    max_turns: int = None
    max_budget_usd: float = None
    hooks: dict = None
    env: dict = None
    model: str = None
    disallowed_tools: list = None


class ClaudeSDKError(Exception):
    pass


class CLIConnectionError(ClaudeSDKError):
    pass


class CLINotFoundError(CLIConnectionError):
    pass


class ProcessError(ClaudeSDKError):
    def __init__(self, message, exit_code=None, stderr=None):
        super().__init__(message)
        self.exit_code, self.stderr = exit_code, stderr


class ResultError(ProcessError):
    pass


class CLIJSONDecodeError(ClaudeSDKError):
    pass


INIT = SystemMessage("init", {"skills": ["premarket-run"], "slash_commands": ["compact", "premarket-run"]})


def finished(**changes):
    return ResultMessage(**changes)


def fake_sdk(messages=(), error=None):
    """The package, as far as the runner uses it. module.calls holds (prompt, options) for every query."""
    module = types.ModuleType("claude_agent_sdk")
    module.calls = []
    for thing in (TextBlock, ThinkingBlock, ToolUseBlock, ToolResultBlock, AssistantMessage, SystemMessage, ResultMessage,
                  HookMatcher, ClaudeAgentOptions, ClaudeSDKError, CLIConnectionError, CLINotFoundError, ProcessError,
                  ResultError, CLIJSONDecodeError):
        setattr(module, thing.__name__, thing)

    async def query(*, prompt, options):
        module.calls.append((prompt, options))
        for message in messages:
            if isinstance(message, BaseException):
                raise message
            yield message
        if error is not None:
            raise error
    module.query = query
    return module


class Folder(support.TempCase):
    """A small repo folder: the day, the skill, the guard hook and the settings of this one."""

    def setUp(self):
        super().setUp()
        self.root = self.tmp / "repo"
        (self.root / "inputs" / "practice").mkdir(parents=True)
        helpers = sorted(path.relative_to(support.REPO_ROOT).as_posix() for path in (support.REPO_ROOT / ".claude" / "agents").glob("*.md"))
        for name in [".claude/skills/premarket-run/SKILL.md", ".claude/hooks/guard.py", ".claude/hooks/stop.py", ".claude/settings.json",
                     "config/flags.json"] + helpers:
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(str(support.REPO_ROOT / name), str(self.root / name))
        support.copy_hooklib(self.root)
        environment = mock.patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX"):
            os.environ.pop(name, None)

    def run_agent(self, sdk, day="practice", recheck=False):
        """(exit code, what it printed, what it complained about) with `sdk` as the installed package."""
        with mock.patch.dict(sys.modules, {"claude_agent_sdk": sdk}):
            return capture(agent_sdk.run_agent, self.root, day, recheck)

    def log(self):
        return [json.loads(line) for line in (self.root / "runs" / "agent.log.jsonl").read_text(encoding="utf-8").splitlines()]

    def options_of(self, sdk=None):
        sdk = sdk or fake_sdk([INIT, finished()])
        self.run_agent(sdk)
        return sdk.calls[0][1]


class WhatItAsksFor(Folder):
    def test_it_runs_the_skill_for_the_day_in_the_repo_folder_with_the_projects_own_settings(self):
        sdk = fake_sdk([INIT, finished()])
        code, out, err = self.run_agent(sdk)
        self.assertEqual((code, err), (0, ""))
        (prompt, options), = sdk.calls
        self.assertEqual(prompt, "/premarket-run practice")
        self.assertEqual(options.cwd, str(self.root))
        self.assertEqual(options.setting_sources, ["project"])
        self.assertEqual(options.system_prompt, {"type": "preset", "preset": "claude_code"})

    def test_a_recheck_asks_for_the_recheck(self):
        sdk = fake_sdk([INIT, finished()])
        self.run_agent(sdk, recheck=True)
        self.assertEqual(sdk.calls[0][0], "/premarket-run recheck practice")

    def test_a_call_no_rule_allows_is_refused_and_nothing_loosens_it(self):
        options = self.options_of()
        self.assertEqual(options.permission_mode, "dontAsk")
        for name in vars(options):
            self.assertNotIn("bypass", str(getattr(options, name)).lower(), name)
        self.assertNotIn("bypassPermissions", Path(agent_sdk.__file__).read_text(encoding="utf-8").replace(
            "Never bypassPermissions", ""))

    def test_it_pre_approves_what_the_settings_allow_and_what_the_skill_and_helpers_need(self):
        options = self.options_of()
        self.assertEqual(options.allowed_tools, list(agent_run.ALLOWED_TOOLS))
        for rule in SETTINGS["permissions"]["allow"]:
            self.assertIn(rule, agent_run.ALLOWED_TOOLS)           # one list in the settings, and this one mirrors it
        for tool in ("Agent", "Skill", "Read(/**)", "Bash(python3 -m premarket *)", "Edit(/runs/**)"):
            self.assertIn(tool, agent_run.ALLOWED_TOOLS)
        for rule in SETTINGS["permissions"]["deny"] + SETTINGS["permissions"]["ask"]:
            self.assertNotIn(rule, agent_run.ALLOWED_TOOLS)
        for tool in agent_run.ALLOWED_TOOLS:
            self.assertFalse(tool.startswith(("WebFetch", "WebSearch", "mcp__")), tool)

    def test_reading_is_scoped_to_this_folder_and_no_rule_for_a_tool_matches_nothing(self):
        # A bare Read, Grep or Glob would read any file of the machine. A rule that starts with / is anchored at the folder
        # of the settings, and the permissions docs say Read(path) also covers Grep and Glob, while Grep(path), Glob(path)
        # and Write(path) match nothing: Edit(path) is what covers every tool that writes.
        for tool in ("Read", "Grep", "Glob"):
            self.assertNotIn(tool, agent_run.ALLOWED_TOOLS)
        for rule in agent_run.ALLOWED_TOOLS:
            self.assertFalse(rule.startswith(("Grep(", "Glob(", "Write(")), rule)
        self.assertEqual([rule for rule in agent_run.ALLOWED_TOOLS if rule.startswith("Read")], ["Read(/**)"])

    def test_the_agent_is_marked_as_one_nobody_watches_and_so_is_the_guard_asked_in_process(self):
        self.assertEqual(self.options_of().env["PREMARKET_HEADLESS"], "1")
        seen = {}

        async def fake_exec(*argv, **options):
            seen.update(options["env"])
            raise OSError("not started")
        with mock.patch.object(asyncio, "create_subprocess_exec", fake_exec):
            asyncio.run(agent_sdk.ask_guard(self.root, {"tool_name": "Bash", "tool_input": {"command": "ls"}}))
        self.assertEqual((seen["PREMARKET_HEADLESS"], seen["PREMARKET_ACTIVITY"]), ("1", "off"))

    def test_the_stage_is_kept_tight_through_the_environment_the_sdk_is_given(self):
        # Variables in .claude/settings.json wait until a person trusts the folder, so each one is passed in the environment of the run.
        env = self.options_of().env
        self.assertEqual(env, agent_run.stage_environment())
        for name, value in (("CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS", "1"),       # only the four named helpers
                            ("CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH", "1"),           # a helper cannot start a helper
                            ("CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS", "4"),           # at most four at once
                            ("CLAUDE_CODE_DISABLE_WORKFLOWS", "1"),                  # no dynamic workflows
                            ("CLAUDE_CODE_FORK_SUBAGENT", "0"),                      # no forks
                            ("CLAUDE_CODE_DISABLE_AUTO_MEMORY", "1"),                # Claude Code's automatic memory is off
                            ("CLAUDE_CODE_SIMPLE", "")):                             # never bare mode
            self.assertEqual(env.get(name), value, name)

    def test_the_helpers_and_workflows_that_are_not_wanted_are_denied_by_name_to_the_sdk_as_in_the_settings(self):
        options = self.options_of()
        self.assertEqual(options.disallowed_tools, agent_run.denied_agents())
        for rule in ("Agent(claude)", "Agent(claude-code-guide)", "Agent(statusline-setup)", "Agent(general-purpose)", "Agent(Explore)",
                     "Agent(Plan)", "Agent(web-fetch)", "Agent(fork)", "Agent(judge)", "Workflow"):
            self.assertIn(rule, options.disallowed_tools)
            self.assertIn(rule, SETTINGS["permissions"]["deny"])          # the settings deny them too, before the folder is trusted
        self.assertFalse(set(options.disallowed_tools) & set(options.allowed_tools))
        self.assertIs(SETTINGS["autoMemoryEnabled"], False)

    def test_the_hooks_are_never_switched_off_the_way_bare_mode_would(self):
        # --bare skips every hook, the guard with them. The SDK has no option for it, but the environment has CLAUDE_CODE_SIMPLE.
        options = self.options_of()
        self.assertEqual(options.env["CLAUDE_CODE_SIMPLE"], "")            # bare mode is off, whatever the shell says
        self.assertNotIn("bare", " ".join(map(str, vars(options).values())).lower())
        self.assertEqual(list(options.hooks), ["PreToolUse"])
        self.assertEqual(options.setting_sources, ["project"])           # so the settings' own hooks, guard and stop check, run

    def test_it_does_not_start_when_the_guard_hook_does_not_hold(self):
        for damage, words in ((lambda root: (root / ".claude/hooks/guard.py").write_text("import sys\nsys.exit(0)\n"),
                               "did not refuse a test call to the web"),
                              (lambda root: (root / ".claude/settings.json").write_text("{}"), "does not run the guard hook before")):
            shutil.copy(str(support.REPO_ROOT / ".claude/hooks/guard.py"), str(self.root / ".claude/hooks/guard.py"))
            shutil.copy(str(support.REPO_ROOT / ".claude/settings.json"), str(self.root / ".claude/settings.json"))
            damage(self.root)
            sdk = fake_sdk([INIT, finished()])
            code, out, err = self.run_agent(sdk)
            self.assertEqual(code, 2, words)
            self.assertIn("The agent was not started: ", err)
            self.assertIn(words, err)
            self.assertEqual(sdk.calls, [], words)
            self.assertEqual((self.log()[-1]["outcome"], self.log()[-1]["models"]), ("failed", []))      # a run that never began is on record too
            self.assertTrue(self.log()[-1]["note"].startswith("The agent was not started: "))
            self.assertEqual(agent_stage.read_status(self.root, "practice")["state"], "not_started")

    def write_run(self, run):
        (self.root / "agent.json").write_text(json.dumps({"name": "x", "run": run}), encoding="utf-8")

    def test_the_model_the_turns_and_the_spending_come_from_the_job_card_with_defaults(self):
        options = self.options_of()
        self.assertEqual((options.model, options.max_turns, options.max_budget_usd), ("claude-opus-5-5", 100, 10.0))
        self.write_run({"model": "claude-sonnet-4-5", "max_turns": 40, "max_budget_usd": 2.5})
        options = self.options_of()
        self.assertEqual((options.model, options.max_turns, options.max_budget_usd), ("claude-sonnet-4-5", 40, 2.5))

    def test_the_shipped_card_says_the_defaults(self):
        self.assertEqual(agent_sdk.read_settings(support.REPO_ROOT), agent_run.DEFAULTS)

    def test_the_settings_that_cannot_be_used_stop_it_with_a_plain_sentence_before_anything_starts(self):
        for run, words in (({"max_turns": 5, "turns": 3}, "does not know: turns"),
                           ({"max_turns": 0}, "max_turns must be a number above 0"),
                           ({"max_turns": True}, "max_turns must be a number above 0"),
                           ({"max_turns": 2.5}, "max_turns must be a whole number"),
                           ({"max_minutes": 0}, "max_minutes must be a number above 0"),
                           ({"max_budget_usd": -1}, "max_budget_usd must be a number above 0"),
                           ({"max_budget_usd": "5"}, "max_budget_usd must be a number above 0"),
                           ({"model": "fable 2"}, "model must be a plain model name like opus"), ({"model": ""}, "model must be a plain"),
                           ({"model": "--help"}, "model must be a plain"), ({"model": "a/b"}, "model must be a plain"),
                           ({"model": 5}, "model must be a plain"), ([1], "must hold one block")):
            self.write_run(run)
            sdk = fake_sdk([INIT, finished()])
            code, out, err = self.run_agent(sdk)
            self.assertEqual(code, 2, run)
            self.assertIn(words, err)
            self.assertIn("agent.json (run)", err)
            self.assertEqual(sdk.calls, [], run)
        (self.root / "agent.json").write_text("{nope", encoding="utf-8")
        self.assertIn("agent.json cannot be read", self.run_agent(fake_sdk([INIT, finished()]))[2])

    def test_a_run_that_outlives_its_minutes_is_stopped_and_fails_in_plain_words(self):
        async def slow(*, prompt, options):
            yield INIT
            await asyncio.sleep(30)
        sdk = fake_sdk([INIT])
        sdk.query = slow
        with mock.patch.object(agent_run, "seconds_allowed", lambda settings: 0.2):
            code, out, err = self.run_agent(sdk)
        self.assertEqual(code, 1)
        self.assertIn("It ran out of time: it is allowed 30 minutes and was stopped.", err)
        self.assertIn("raise run.max_minutes in agent.json", err)
        record = self.log()[-1]
        self.assertEqual(record["outcome"], "failed")
        self.assertIn("ran out of time", record["note"])

    def test_it_says_what_it_will_do_and_where_it_stops(self):
        _, out, _ = self.run_agent(fake_sdk([INIT, finished()]))
        self.assertIn("through the Claude Agent SDK, in this folder, with the repo's own rules and guard", out)
        self.assertIn("A call no rule allows is refused: nobody is asked. It stops at 100 turns, 30 minutes or $10.00.", out)

    def test_it_notes_when_no_key_is_set_and_never_shows_one(self):
        self.assertIn("None of ANTHROPIC_API_KEY", self.run_agent(fake_sdk([INIT, finished()]))[1])
        os.environ["ANTHROPIC_API_KEY"] = "sk-ant-not-a-real-key"
        code, out, err = self.run_agent(fake_sdk([INIT, finished()]))
        self.assertNotIn("None of ANTHROPIC_API_KEY", out)
        self.assertNotIn("sk-ant-not-a-real-key", out + err)


class WhatItShows(Folder):
    def test_what_the_agent_says_and_does_becomes_the_same_plain_lines_as_the_command_line_path(self):
        blocks = [TextBlock("Step 8.   I looked at\nthe borrow check."),
                  ThinkingBlock("private"),
                  ToolUseBlock("t1", "Bash", {"command": "python3 -m premarket run practice"}),
                  ToolUseBlock("t2", "Read", {"file_path": "inputs/practice/borrow_check.csv"}),
                  ToolUseBlock("t3", "Write", {"file_path": "runs/practice/findings.json"}),
                  ToolUseBlock("t4", "Agent", {"subagent_type": "prices-positions"}),
                  ToolUseBlock("t5", "Skill", {"skill": "premarket-run"}),
                  ToolResultBlock("t1", "not shown")]
        code, out, _ = self.run_agent(fake_sdk([INIT, AssistantMessage(blocks), finished()]))
        self.assertEqual(code, 0)
        lines = out.splitlines()
        wanted = ["Agent: Step 8. I looked at the borrow check.", "  runs python3 -m premarket run practice",
                  "  reads inputs/practice/borrow_check.csv", "  writes runs/practice/findings.json",
                  "  hands work to prices-positions", "  uses the skill premarket-run"]
        self.assertEqual(lines[lines.index(wanted[0]):][:6], wanted)
        self.assertNotIn("private", out)
        self.assertNotIn("not shown", out)

    def test_the_result_line_gives_the_time_the_turns_and_the_estimated_cost(self):
        _, out, _ = self.run_agent(fake_sdk([INIT, finished()]))
        self.assertEqual(out.splitlines()[-1], "The agent finished (8 min 24 s, 31 turns, cost $0.43).")

    def test_a_result_with_no_cost_leaves_the_cost_out(self):
        _, out, _ = self.run_agent(fake_sdk([INIT, finished(total_cost_usd=None, num_turns=1)]))
        self.assertEqual(out.splitlines()[-1], "The agent finished (8 min 24 s, 1 turn).")

    def test_calls_the_rules_refused_are_counted(self):
        denied = [{"tool_name": "Bash", "tool_input": {"command": "curl example.com"}}]
        _, out, _ = self.run_agent(fake_sdk([INIT, finished(permission_denials=denied)]))
        self.assertIn("1 call was refused by the rules.", out)
        self.assertEqual(self.log()[0]["refused"], 1)

    def test_a_start_message_without_the_skill_stops_it_before_it_does_anything(self):
        started = SystemMessage("init", {"skills": ["other"], "slash_commands": ["compact"]})
        sdk = fake_sdk([started, AssistantMessage([TextBlock("I will do it anyway")]), finished()])
        code, out, err = self.run_agent(sdk)
        self.assertEqual(code, 2)
        self.assertIn("The skill premarket-run did not load", err)
        self.assertNotIn("I will do it anyway", out)
        self.assertEqual(self.log()[0]["outcome"], "failed")

    def test_a_start_message_that_lists_nothing_is_not_a_reason_to_stop(self):
        self.assertEqual(self.run_agent(fake_sdk([SystemMessage("init", {}), finished()]))[0], 0)
        self.assertTrue(agent_sdk.skill_loaded({"skills": ["/premarket-run"]}))
        self.assertFalse(agent_sdk.skill_loaded({"slash_commands": ["compact"]}))


class WhatItRecords(Folder):
    def test_a_good_run_adds_one_line_with_the_duration_the_turns_and_the_estimated_cost(self):
        self.run_agent(fake_sdk([INIT, finished()]))
        record, = self.log()
        self.assertEqual({key: record[key] for key in ("day", "mode", "runtime", "outcome", "subtype", "duration_s", "turns",
                                                       "cost_usd", "refused", "note")},
                         {"day": "practice", "mode": "run", "runtime": "sdk", "outcome": "done", "subtype": "success",
                          "duration_s": 504.0, "turns": 31, "cost_usd": 0.4321, "refused": 0, "note": ""})
        for key in ("started_at", "finished_at"):
            self.assertRegex(record[key], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")

    def test_each_run_adds_a_line_and_never_replaces_one(self):
        self.run_agent(fake_sdk([INIT, finished()]))
        self.run_agent(fake_sdk([INIT, finished(num_turns=7)]), recheck=True)
        first, second = self.log()
        self.assertEqual((first["mode"], first["turns"], second["mode"], second["turns"]), ("run", 31, "recheck", 7))
        self.assertEqual([r["mode"] for r in agent_record.read_records(self.root, "practice")], ["run", "recheck"])
        self.assertEqual(agent_record.read_records(self.root, "lab_day"), [])

    def test_it_writes_nothing_else_and_nothing_the_app_has_to_change_for(self):
        self.run_agent(fake_sdk([INIT, finished()]))
        written = sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*") if path.is_file())
        self.assertEqual([name for name in written if not name.startswith((".claude/", "inputs/", "config/"))],     # config/flags.json is the switch
                         ["runs/agent.log.jsonl", "runs/practice/agent_status.json"])
        self.assertEqual([name for name in written if name.startswith("config/")], ["config/flags.json"])

    def test_a_line_that_is_not_a_run_is_skipped_when_the_log_is_read(self):
        (self.root / "runs").mkdir()
        (self.root / "runs" / "agent.log.jsonl").write_text('not json\n[1]\n{"no": "day"}\n{"day": "practice"}\n', encoding="utf-8")
        self.assertEqual(agent_record.read_records(self.root, "practice"), [{"day": "practice"}])


class WhatItKeepsAndSays(Folder):
    """The record keeps what ran, and the status is what the board reads, as for the command line."""

    def test_the_record_keeps_the_models_the_versions_the_session_the_limits_and_the_fingerprint(self):
        init = SystemMessage("init", {"skills": ["premarket-run"], "slash_commands": ["premarket-run"], "claude_code_version": "2.1.290"})
        usage = {"claude-opus-5-5": {"costUSD": 0.4}, "claude-sonnet-5-5": {"costUSD": 0.03}}
        with mock.patch.object(agent_record, "sdk_version", lambda: "0.3.326"):
            self.run_agent(fake_sdk([init, finished(session_id="session-9", model_usage=usage)]))
        record, = self.log()
        self.assertEqual((record["session_id"], record["claude_code_version"], record["sdk_version"], record["runtime"]),
                         ("session-9", "2.1.290", "0.3.326", "sdk"))
        self.assertEqual(record["models"], ["claude-opus-5-5", "claude-sonnet-5-5"])
        self.assertEqual(record["model_usage"], usage)
        self.assertEqual(record["limits"], {"max_turns": 100, "max_minutes": 30, "max_budget_usd": 10})
        self.assertEqual(record["settings_fingerprint"], agent_record.settings_fingerprint(self.root))

    def test_a_good_run_is_ran_and_a_limit_is_over_budget_and_an_error_is_unavailable(self):
        self.run_agent(fake_sdk([INIT, finished()]))
        self.assertEqual(agent_stage.read_status(self.root, "practice")["state"], "ran")
        for subtype, state in (("error_max_turns", "over_budget"), ("error_max_budget_usd", "over_budget"), ("error_during_execution", "unavailable")):
            self.run_agent(fake_sdk([INIT, finished(subtype=subtype, is_error=True)]))
            self.assertEqual(agent_stage.read_status(self.root, "practice")["state"], state, subtype)

    def test_running_out_of_time_is_over_budget(self):
        async def slow(*, prompt, options):
            yield INIT
            await asyncio.sleep(30)
        sdk = fake_sdk([INIT])
        sdk.query = slow
        with mock.patch.object(agent_run, "seconds_allowed", lambda settings: 0.2):
            self.run_agent(sdk)
        status = agent_stage.read_status(self.root, "practice")
        self.assertEqual(status["state"], "over_budget")
        self.assertIn("ran out of time", status["reason"])

    def test_a_stopped_run_and_a_missing_start_message_are_unavailable_and_not_started(self):
        self.run_agent(fake_sdk([INIT, KeyboardInterrupt()]))
        self.assertEqual(agent_stage.read_status(self.root, "practice")["state"], "unavailable")
        started = SystemMessage("init", {"skills": ["other"], "slash_commands": ["compact"]})
        self.run_agent(fake_sdk([started, finished()]))
        self.assertEqual(agent_stage.read_status(self.root, "practice")["state"], "not_started")

    def test_with_the_agent_stage_switched_off_it_does_not_start_says_so_and_succeeds(self):
        (self.root / "config" / "flags.json").write_text(json.dumps({"agent_enabled": False}), encoding="utf-8")
        sdk = fake_sdk([INIT, finished()])
        code, out, err = self.run_agent(sdk)
        self.assertEqual((code, sdk.calls, err), (0, [], ""))
        self.assertIn("The agent stage is switched off in config/flags.json", out)
        self.assertEqual(agent_stage.read_status(self.root, "practice")["state"], "off")
        self.assertFalse((self.root / agent_record.LOG).exists())
        # it is held before the package is looked for, so a laptop without the package still says it is off
        with mock.patch.dict(sys.modules, {"claude_agent_sdk": None}):
            code, out, err = capture(agent_sdk.run_agent, self.root, "practice")
        self.assertEqual((code, err), (0, ""))

    def test_the_stream_is_closed_by_hand_so_it_works_on_python_3_9_and_is_closed_even_when_it_fails(self):
        import contextlib
        self.assertNotIn("aclosing", Path(agent_sdk.__file__).read_text(encoding="utf-8").replace("contextlib.aclosing needs", ""))
        closed = []

        async def stream(*, prompt, options):
            try:
                yield INIT
                raise ClaudeSDKError("the stream broke")
            finally:
                closed.append(True)
        sdk = fake_sdk([INIT])
        sdk.query = stream
        code, out, err = self.run_agent(sdk)
        self.assertEqual((code, closed), (1, [True]))
        self.assertTrue(hasattr(contextlib, "closing"))       # the replacement needs nothing newer than 3.9

    def test_the_package_in_the_sdk_extra_is_only_asked_of_python_3_10_and_later(self):
        text = (support.REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("python_version >= '3.10'", text)
        self.assertIn('requires-python = ">=3.9"', text)


class WhenItGoesWrong(Folder):
    def fails(self, message):
        sdk = fake_sdk([INIT, message])
        code, out, err = self.run_agent(sdk)
        self.assertEqual(code, 1)
        self.assertIn("The agent stopped with an error", out)
        self.assertNotIn("Traceback", out + err)
        self.assertEqual(self.log()[-1]["outcome"], "failed")
        return err

    def test_it_ran_out_of_turns(self):
        err = self.fails(finished(subtype="error_max_turns", is_error=True, num_turns=100))
        self.assertIn("It used all 100 turns it is allowed and was cut off.", err)
        self.assertIn("raise run.max_turns in agent.json", err)

    def test_it_ran_out_of_money(self):
        err = self.fails(finished(subtype="error_max_budget_usd", is_error=True, total_cost_usd=10.02))
        self.assertIn("It reached its spending limit of $10.00 and was cut off.", err)
        self.assertIn("raise run.max_budget_usd in agent.json", err)

    def test_something_went_wrong_while_it_worked(self):
        self.assertIn("Something went wrong while it worked.", self.fails(finished(subtype="error_during_execution", is_error=True)))

    def test_a_result_that_says_error_with_a_success_subtype_is_a_failure_and_says_what_it_said(self):
        err = self.fails(finished(subtype="success", is_error=True, result="Invalid API key. Please run /login", num_turns=1))
        self.assertIn("It stopped with an error. It said: Invalid API key. Please run /login", err)

    def test_a_subtype_it_does_not_know_is_still_a_failure_with_a_plain_sentence(self):
        self.assertIn("It stopped with an error.", self.fails(finished(subtype="error_something_new", errors=["odd"])))

    def test_a_result_error_after_a_failed_result_is_not_said_twice(self):
        sdk = fake_sdk([INIT, finished(subtype="error_max_turns", is_error=True)], error=ResultError("error", 1))
        code, out, err = self.run_agent(sdk)
        self.assertEqual(code, 1)
        self.assertEqual(err.count("It used all"), 1)
        self.assertNotIn("Claude Code ended the run with an error", err)

    def test_the_exceptions_of_the_sdk_each_get_a_plain_sentence(self):
        for error, words in ((CLINotFoundError("no binary"), "The Claude Code program the SDK starts was not found"),
                             (CLIConnectionError("no talk"), "The SDK could not reach Claude Code. Check that ANTHROPIC_API_KEY"),
                             (ProcessError("died", exit_code=3), "Claude Code stopped with exit code 3. Check that ANTHROPIC_API_KEY"),
                             (ResultError("result", exit_code=1), "Claude Code ended the run with an error."),
                             (CLIJSONDecodeError("garbled"), "Claude Code printed something the SDK could not read"),
                             (ClaudeSDKError("something else"), "The SDK stopped with an error: something else")):
            sdk = fake_sdk([INIT, AssistantMessage([TextBlock("working")])], error=error)
            code, out, err = self.run_agent(sdk)
            self.assertEqual(code, 1, error)
            self.assertIn(words, err)
            self.assertIn("The agent stopped with an error.", out)
            self.assertNotIn("Traceback", out + err)
            self.assertEqual(self.log()[-1]["outcome"], "failed", error)
            self.assertNotIn("(8 min", out)       # no result came, so no time is claimed

    def test_a_stream_that_ends_without_a_result_is_a_failure(self):
        code, out, err = self.run_agent(fake_sdk([INIT, AssistantMessage([TextBlock("hello")])]))
        self.assertEqual(code, 1)
        self.assertIn("The agent stopped without saying how it ended.", err)

    def test_a_person_pressing_ctrl_c_stops_it_with_130_and_it_is_logged_as_stopped(self):
        code, out, err = self.run_agent(fake_sdk([INIT, KeyboardInterrupt()]))
        self.assertEqual((code, err), (130, ""))
        self.assertTrue(out.rstrip().endswith("Stopped."))
        self.assertEqual(self.log()[0]["outcome"], "stopped")


class BeforeItStarts(Folder):
    def refused(self, sdk, **options):
        code, out, err = self.run_agent(sdk, **options)
        self.assertEqual(sdk.calls, [])
        written = sorted(path.relative_to(self.root).as_posix() for path in (self.root / "runs").rglob("*") if path.is_file())
        self.assertEqual([name for name in written if not name.endswith("/agent_status.json")], [])   # only the status of a run that never began
        return code, err

    def test_a_day_is_a_name_and_never_text_that_could_change_the_prompt(self):
        for day in ("../x", "practice now", "practice; ls", "", "p/q", "prac\ntice"):
            code, err = self.refused(fake_sdk([INIT, finished()]), day=day)
            self.assertEqual(code, 2, repr(day))
            self.assertIn("A day is a name like practice", err)

    def test_a_day_that_is_not_in_inputs_is_refused(self):
        code, err = self.refused(fake_sdk([INIT, finished()]), day="held_out")
        self.assertEqual(code, 2)
        self.assertIn("There is no day called held_out in inputs/.", err)

    def test_a_folder_without_the_skill_or_the_guard_hook_does_not_start_the_agent(self):
        for name, words in ((".claude/skills/premarket-run/SKILL.md", "the Chief's skill is not in this folder"),
                            (".claude/hooks/guard.py", "the guard hook is not in this folder")):
            (self.root / name).rename(self.root / (name + ".away"))
            code, err = self.refused(fake_sdk([INIT, finished()]))
            self.assertEqual(code, 2, name)
            self.assertIn(words, err)
            (self.root / (name + ".away")).rename(self.root / name)

    def test_a_missing_package_says_exactly_how_to_install_it_and_what_to_set_and_starts_nothing(self):
        with mock.patch.dict(sys.modules, {"claude_agent_sdk": None}):       # what a missing package looks like to import
            code, out, err = capture(agent_sdk.run_agent, self.root, "practice")
        self.assertEqual((code, out), (127, ""))
        for words in ("The Claude Agent SDK is not installed", 'python3 -m pip install "claude-agent-sdk>=0.2.140"',
                      'python3 -m pip install -e ".[sdk]"', "needs Python 3.10 or later", "ANTHROPIC_API_KEY",
                      "Bedrock or Vertex", "Nothing was started", "./pm agent` without --sdk still starts Claude Code"):
            self.assertIn(words, err)
        self.assertEqual(agent_stage.read_status(self.root, "practice")["state"], "unavailable")
        self.assertFalse((self.root / "runs" / "agent.log.jsonl").exists())

    def test_the_install_line_is_the_one_pyproject_declares(self):
        text = (support.REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("[project.optional-dependencies]", text)
        self.assertIn('sdk = ["claude-agent-sdk>=0.2.140; python_version >= \'3.10\'"]', text)   # the package needs 3.10: the engine does not
        self.assertIn("dependencies = []", text)     # the SDK is optional: the engine still needs nothing

    def test_importing_the_engine_and_the_command_line_never_imports_the_package(self):
        done = subprocess.run([sys.executable, "-c", "import premarket.cli.cli, premarket.cli.shortcuts, premarket.schedule, "
                               "premarket.launch.agent_sdk, premarket.sdk, sys; assert 'claude_agent_sdk' not in sys.modules"],
                              cwd=str(support.REPO_ROOT), capture_output=True, text=True, timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def test_the_command_takes_a_day_and_a_recheck_flag(self):
        sdk = fake_sdk([INIT, finished()])
        with mock.patch.dict(sys.modules, {"claude_agent_sdk": sdk}):
            code, _, _ = capture(agent_sdk.main, ["practice", "--recheck", "--root", str(self.root)])
        self.assertEqual((code, sdk.calls[0][0]), (0, "/premarket-run recheck practice"))
        with self.assertRaises(SystemExit):
            capture(agent_sdk.main, ["--root", str(self.root)])


class TheGuardInProcess(Folder):
    """The same script the settings run, asked about the same call, so the block holds under the SDK as under claude -p."""

    def verdict(self, tool, **given):
        callback = agent_sdk.guard_hook(self.root)      # the one build_options registers (checked below), asked on its own
        return asyncio.run(callback({"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": given,
                                     "tool_use_id": "t1", "cwd": str(self.root)}, "t1", None))

    def denied(self, tool, **given):
        answer = self.verdict(tool, **given)
        self.assertEqual(answer["hookSpecificOutput"]["hookEventName"], "PreToolUse")
        self.assertEqual(answer["hookSpecificOutput"]["permissionDecision"], "deny")
        return answer["hookSpecificOutput"]["permissionDecisionReason"]

    def test_the_hook_is_registered_for_every_tool_before_a_call_runs(self):
        options = self.options_of()
        matcher, = options.hooks["PreToolUse"]
        self.assertIsNone(matcher.matcher)           # no matcher: every tool
        self.assertEqual(len(matcher.hooks), 1)
        self.assertEqual(list(options.hooks), ["PreToolUse"])

    def test_the_settings_still_run_the_hook_and_the_runner_loads_them(self):
        self.assertTrue(all(lab.hook_wired(SETTINGS, tool) for tool in ("Bash", "Write", "Edit")))
        self.assertEqual(self.options_of().setting_sources, ["project"])
        self.assertEqual(SETTINGS["permissions"]["disableBypassPermissionsMode"], "disable")

    def test_what_the_guard_blocks_is_denied_with_the_guards_own_words(self):
        self.assertIn("only the engine commands may run", self.denied("Bash", command="curl example.com"))
        self.assertTrue(self.denied("Bash", command="python3 -m premarket approve practice Broker.md --by Claude").startswith(
            "Blocked by the guard hook: Only a named person approves"))
        self.assertIn("The limits belong to the desk", self.denied("Bash", command="python3 -m premarket set borrow.min_approval_ratio 0.5 --by Claude"))
        self.assertIn("evidence as they arrived", self.denied("Edit", file_path="inputs/practice/alerts_check.csv"))
        self.assertIn("The limits belong to the desk", self.denied("Write", file_path="config/judge.json"))
        self.assertIn("answers", self.denied("Read", file_path="evals/golden/practice.agent.json"))
        self.assertIn("connectors are switched off", self.denied("mcp__mail__send", to="desk"))

    def test_what_the_guard_lets_through_is_left_to_the_permission_rules(self):
        for tool, given in (("Bash", {"command": "python3 -m premarket run practice"}),
                            ("Bash", {"command": "python3 -m premarket cite practice"}),
                            ("Write", {"file_path": "runs/practice/findings.json"}),
                            ("Read", {"file_path": "inputs/practice/borrow_check.csv"}),
                            ("Agent", {"subagent_type": "prices-positions", "description": "look"}),
                            ("Skill", {"skill": "premarket-run"})):
            self.assertEqual(self.verdict(tool, **given), {}, (tool, given))     # never an allow: the rules still decide

    def test_a_guard_that_cannot_answer_blocks(self):
        (self.root / ".claude" / "hooks" / "guard.py").write_text("import sys\nsys.exit(1)\n", encoding="utf-8")
        self.assertEqual(self.denied("Bash", command="python3 -m premarket run practice"), "the guard hook refused this call.")
        (self.root / ".claude" / "hooks" / "guard.py").write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
        with mock.patch.object(agent_sdk, "GUARD_SECONDS", 0.5):
            self.assertIn("could not be asked", self.denied("Bash", command="python3 -m premarket run practice"))

    def test_it_asks_the_guard_in_the_repo_folder_and_never_writes_the_activity_line_the_settings_hook_writes(self):
        self.denied("Bash", command="curl example.com")
        self.verdict("Bash", command="python3 -m premarket run practice")
        self.assertFalse((self.root / "runs" / ".activity.jsonl").exists())


class TheGuardKeepsTheAgentOut(unittest.TestCase):
    """The agent never runs the SDK runner, ./pm or the export: they start the agent, or show answers a person keeps."""

    def test_the_commands_are_blocked_whatever_the_flags(self):
        for command in ("python3 -m premarket.launch.agent_sdk practice", "python3 -m premarket.launch.agent_sdk practice --recheck",
                        "python -m premarket.launch.agent_sdk practice", "python3 premarket/launch/agent_sdk.py practice",
                        "./pm agent practice --sdk", "./pm recheck practice --sdk", "./pm morning practice --sdk",
                        "./pm export practice", "./pm export practice --json", "sh pm export practice",
                        "python3 -m premarket export practice", "python3 -m premarket export held_out --json",
                        "python3 -m premarket export practice --json --root /tmp",
                        "python3 -m premarket export practice > runs/practice/findings.json",
                        "python3 -m premarket.cli.shortcuts export practice",
                        "python3 -c 'from premarket.sdk import Desk; print(Desk().morning(\"held_out\"))'",
                        "pip install claude-agent-sdk", "python3 -m pip install -e .[sdk]", "export ANTHROPIC_API_KEY=x"):
            code, message = decide("Bash", command=command)
            self.assertEqual(code, 2, command)
            self.assertIn("Blocked by the guard hook", message, command)

    def test_the_engine_commands_the_skill_uses_still_run(self):
        for command in ("python3 -m premarket run practice", "python3 -m premarket cite practice",
                        "python3 -m premarket recheck practice"):
            self.assertEqual(decide("Bash", command=command)[0], 0, command)

    def test_the_agent_cannot_write_the_runner_the_data_sdk_their_settings_or_their_record(self):
        for path in ("premarket/launch/agent_sdk.py", "premarket/sdk.py", "runs/agent.log.jsonl",
                     "runs/.activity.jsonl", "pyproject.toml"):
            for tool in ("Write", "Edit"):
                self.assertEqual(decide(tool, file_path=path)[0], 2, (tool, path))


if __name__ == "__main__":
    unittest.main()
