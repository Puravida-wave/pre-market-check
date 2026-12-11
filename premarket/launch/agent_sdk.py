"""The agent stage, started from Python through the Claude Agent SDK.

    python3 -m premarket.launch.agent_sdk practice              investigate the day: the skill /premarket-run practice
    python3 -m premarket.launch.agent_sdk practice --recheck    after new files arrive: only what changed

`./pm agent practice --sdk` and a schedule with "agent_runtime": "sdk" start exactly this. The default is still Claude
Code on the command line (`claude -p`, see premarket/launch/commands.py). This is the other way, for a system that runs by
itself: Python starts the agent, the agent investigates in the background, and a person decides in the app.

How it asks the SDK to run the agent (`claude_agent_sdk.query`):
  - in this folder, with the repo's own CLAUDE.md, .claude/settings.json, skill and helpers (setting_sources=["project"]);
  - the Claude Code system prompt, as `claude -p` has it;
  - permission_mode "dontAsk": a call that no rule allows is refused, and nobody is asked. Never bypassPermissions;
  - allowed_tools: what .claude/settings.json allows, plus the helpers, the skill and Read(/**), which is reading inside this
    folder and nowhere else (a rule that starts with / is anchored at the folder the settings are in; Grep and Glob are
    covered by the Read rule, and a Grep(path) or Glob(path) rule would match nothing);
  - model, max_turns and max_budget_usd from the job card, agent.json "run" (premarket/agent/run.py, which `claude -p` reads
    too), so a run does not depend on the model each person has set, and cannot go on for ever: one that outlives max_minutes
    is stopped and ends as a failure;
  - env: the stage's environment (agent_run.STAGE_ENVIRONMENT): PREMARKET_HEADLESS=1, so the guard hook refuses any change to the
    code and the briefs the engine would run, and the rest that keeps the stage tight: only the four named helpers, no helper of
    a helper, a cap on helpers at once, no workflows, no forks, no automatic memory. They are passed here and not left to
    .claude/settings.json, because variables there wait until a person trusts the folder. disallowed_tools adds the same deny
    rules as the settings. Never the SDK's equivalent of `--bare`: it skips the hooks, so the guard would not run;
  - the switch in config/flags.json: with the agent stage switched off it does not start, says so and exits 0.

It does not start (exit code 2) when the guard hook does not answer the way Claude Code starts it (premarket/launch/headless.py).

The guard hook (.claude/hooks/guard.py) holds twice. The settings run it before every tool call, as for `claude -p`.
And an in-process hook of the SDK asks the same script about the same call, so the block holds even if the settings
hooks behave differently under the SDK. There is one set of rules: the script. Only the settings hook writes the
activity log (runs/.activity.jsonl) that the app shows, so a call is not logged twice.

What it records. It prints plain lines like `./pm agent` does. When the agent ends it adds one line to
runs/agent.log.jsonl (what ran: the models that served it, the versions, the session, the cost the SDK estimates, the limits
and a fingerprint of the settings) and writes runs/<day>/agent_status.json (premarket/agent/record.py). `./pm export` reads it.

The SDK is optional. It is imported in load_sdk() and nowhere else, so the rest of the engine runs without it. Without
it this says how to install it and what to set, and exits with 127. Exit codes: 0 finished (or the agent stage is switched
off), 1 the agent stopped with an error, 2 it could not start (a mistake in the day, the folder or the settings), 127 no SDK,
130 stopped by a person. Python 3.9 runs everything here except the package, which needs 3.10.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

from premarket.agent import record as agent_record, run as agent_run, stage as agent_stage
from premarket.launch import headless, signin
from premarket.launch.commands import ROOT, assistant_lines, result_text, skill_prompt
from premarket.days.reading import DAY_NAME
from premarket.core.textutil import PM, clip, complain, plural, say

SKILL = "premarket-run"
SKILL_FILE = ".claude/skills/%s/SKILL.md" % SKILL
GUARD_FILE = ".claude/hooks/guard.py"
GUARD_SECONDS = 30          # a guard that does not answer in this time refuses the call

MISSING = ("The Claude Agent SDK is not installed on this machine, so the agent cannot start this way. Install it with: "
           "python3 -m pip install \"claude-agent-sdk>=0.2.140\" (the package needs Python 3.10 or later), or, in this folder, "
           "python3 -m pip install -e \".[sdk]\". It also needs ANTHROPIC_API_KEY set in the environment, or your "
           "Bedrock or Vertex settings. Nothing was started. `%s agent` without --sdk still starts Claude Code." % PM)
NO_KEY = ("None of ANTHROPIC_API_KEY, ANTHROPIC_AUTH_TOKEN, CLAUDE_CODE_USE_BEDROCK or CLAUDE_CODE_USE_VERTEX is set here. "
          "If the agent stops at once, set one of them.")

# Why a run ended badly, by the subtype of the SDK's result. The limits' sentences are premarket/agent/run.py's.
REASONS = dict(agent_run.REASONS, error_during_execution="Something went wrong while it worked.")
CREDENTIALS_HINT = "Check that ANTHROPIC_API_KEY (or your Bedrock or Vertex settings) is set."
# What the SDK's own exceptions mean, most specific first: a CLINotFoundError is a CLIConnectionError, and a ResultError
# is a ProcessError. A name this version of the SDK does not have is skipped.
PROBLEMS = (
    ("CLINotFoundError", "The Claude Code program the SDK starts was not found. Reinstall the SDK with `python3 -m pip "
                         "install --upgrade claude-agent-sdk`."),
    ("CLIConnectionError", "The SDK could not reach Claude Code. " + CREDENTIALS_HINT),
    ("ResultError", "Claude Code ended the run with an error."),
    ("ProcessError", "Claude Code stopped with exit code %(exit_code)s. " + CREDENTIALS_HINT),
    ("CLIJSONDecodeError", "Claude Code printed something the SDK could not read. Update the SDK with `python3 -m pip "
                           "install --upgrade claude-agent-sdk`."),
    ("ClaudeSDKError", "The SDK stopped with an error: %(message)s"))


class OutOfTime(Exception):
    """The run was stopped because it took longer than it is allowed. The message says so, in a plain sentence."""


class AgentSdkError(Exception):
    """The agent cannot start, and the message says why in plain words."""


class SdkMissing(AgentSdkError):
    """The claude-agent-sdk package is not installed."""


# ---- before it starts ----------------------------------------------------------------------------------------
def load_sdk():
    """The claude_agent_sdk package, imported here and nowhere else."""
    try:
        import claude_agent_sdk
    except ImportError:
        raise SdkMissing(MISSING)
    return claude_agent_sdk


def read_settings(root):
    """The job card's "run" settings over the defaults. Raises AgentSdkError with a plain sentence when they cannot be used."""
    try:
        return agent_run.read_run_config(root)
    except agent_run.RunConfigError as problem:
        raise AgentSdkError(str(problem))


def check_folder(root, day):
    """Raises AgentSdkError when this folder cannot run the agent: no such day, no skill, no guard hook."""
    if not DAY_NAME.fullmatch(day):
        raise AgentSdkError("A day is a name like practice: letters, digits and underscore. %r is not." % day)
    if not (root / "inputs" / day).is_dir():
        raise AgentSdkError("There is no day called %s in inputs/." % day)
    for name, what in ((SKILL_FILE, "the Chief's skill"), (GUARD_FILE, "the guard hook")):
        if not (root / name).is_file():
            raise AgentSdkError("%s is not in this folder (%s), so the agent will not start." % (what, name))


# ---- the guard, in process -----------------------------------------------------------------------------------
async def ask_guard(root, call):
    """The reason guard.py blocks this call, or None when it lets the call through to the permission rules.

    It runs the same script the settings run, with the same input: there is no second copy of the rules. A guard that
    cannot be started, or does not answer in time, blocks. It writes no activity line here: the settings hook does."""
    environment = dict(headless.environment(dict(os.environ, CLAUDE_PROJECT_DIR=str(root))), PREMARKET_ACTIVITY="off")
    process = None
    try:
        process = await asyncio.create_subprocess_exec(
            sys.executable, str(root / GUARD_FILE), cwd=str(root), env=environment, stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE)
        _, error = await asyncio.wait_for(process.communicate(json.dumps(call, default=str).encode("utf-8")), GUARD_SECONDS)
    except (OSError, asyncio.TimeoutError):
        if process is not None and process.returncode is None:
            process.kill()
            await process.wait()
        return "the guard hook could not be asked, so the call is refused."
    if process.returncode == 0:
        return None
    return error.decode("utf-8", "replace").strip() or "the guard hook refused this call."


def guard_hook(root):
    """A PreToolUse callback for the SDK. It only ever denies: a call it lets through is left to the permission rules."""
    async def callback(input_data, tool_use_id, context):
        reason = await ask_guard(root, input_data)
        if reason is None:
            return {}
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                       "permissionDecisionReason": reason}}
    return callback


def build_options(sdk, root, settings):
    return sdk.ClaudeAgentOptions(
        cwd=str(root),
        setting_sources=["project"],
        system_prompt={"type": "preset", "preset": "claude_code"},
        permission_mode="dontAsk",
        allowed_tools=list(agent_run.ALLOWED_TOOLS),
        model=settings["model"],
        env=agent_run.stage_environment(),
        disallowed_tools=agent_run.denied_agents(),
        max_turns=settings["max_turns"],
        max_budget_usd=settings["max_budget_usd"],
        hooks={"PreToolUse": [sdk.HookMatcher(hooks=[guard_hook(root)])]})


# ---- while it works ------------------------------------------------------------------------------------------
def block_of(sdk, block):
    """One block of an assistant message as the dict commands.assistant_lines reads. Thinking and results are not shown."""
    if isinstance(block, sdk.TextBlock):
        return {"type": "text", "text": block.text}
    if isinstance(block, sdk.ToolUseBlock):
        return {"type": "tool_use", "name": block.name, "input": block.input}
    return {}


def skill_loaded(data):
    """False only when the start message lists skills or commands and the Chief's skill is in none of them.

    Without the skill the SDK would send "/premarket-run practice" to the model as plain text."""
    lists = [data.get(key) for key in ("skills", "slash_commands") if isinstance(data.get(key), list)]
    return not lists or any(str(name).lstrip("/") == SKILL for names in lists for name in names)


async def investigate(sdk, prompt, options, show, recorder):
    """Start the agent and show what it does. Returns (its ResultMessage or None, the SDK's exception or None).

    The stream is closed by hand: contextlib.aclosing needs Python 3.10, and the engine runs on 3.9."""
    result = None
    messages = sdk.query(prompt=prompt, options=options)
    try:
        async for message in messages:
            if isinstance(message, sdk.SystemMessage) and message.subtype == "init":
                data = message.data if isinstance(message.data, dict) else {}
                recorder.init(data)
                if not skill_loaded(data):
                    raise AgentSdkError("The skill %s did not load, so the agent was stopped before it did anything. "
                                        "Is this the repo folder, with .claude/skills/ in it?" % SKILL)
            elif isinstance(message, sdk.AssistantMessage):
                for line in assistant_lines([block_of(sdk, block) for block in message.content]):
                    show(line)
            elif isinstance(message, sdk.ResultMessage):
                result = message
                recorder.sdk_result(message)
    except sdk.ClaudeSDKError as problem:
        return result, problem
    finally:
        await messages.aclose()
    return result, None


async def investigate_within(sdk, prompt, options, show, settings, recorder):
    """investigate, stopped when it outlives max_minutes. Then the run has no result, and `problem` says it ran out of time.

    The run is cancelled from a timer, in the same task, so an interruption of a person still ends it the way it did."""
    task, late = asyncio.current_task(), []
    timer = asyncio.get_running_loop().call_later(agent_run.seconds_allowed(settings), lambda: (late.append(True), task.cancel()))
    try:
        return await investigate(sdk, prompt, options, show, recorder)
    except asyncio.CancelledError:
        if not late:
            raise
        return None, OutOfTime(agent_run.OUT_OF_TIME % settings)
    finally:
        timer.cancel()


# ---- when it ends --------------------------------------------------------------------------------------------
def problem_text(sdk, problem):
    """One plain sentence for an exception of the SDK."""
    if isinstance(problem, OutOfTime):
        return str(problem)
    facts = {"exit_code": getattr(problem, "exit_code", None), "message": clip(problem, 200)}
    for name, sentence in PROBLEMS:
        kind = getattr(sdk, name, None)
        if isinstance(kind, type) and isinstance(problem, kind):
            return sentence % facts
    return PROBLEMS[-1][1] % facts


def result_reason(result, settings):
    """Why the SDK's result says the run ended badly, in a sentence, with what the agent said about it."""
    reason = REASONS.get(result.subtype, "It stopped with an error.") % settings
    said = [result.result] if isinstance(result.result, str) else []
    said += [str(error) for error in (getattr(result, "errors", None) or [])[:3]]
    return reason + (" It said: " + clip(" ".join(said), 300) if said else "")


def failure(sdk, result, problem, settings):
    """A sentence for why the run failed, or None when it finished well."""
    if result is None:
        return problem_text(sdk, problem) if problem else "The agent stopped without saying how it ended."
    if result.is_error or result.subtype != "success":
        return result_reason(result, settings)    # a ResultError after it says the same again: not repeated
    return problem_text(sdk, problem) if problem else None


def figures(result, wall):
    """(seconds, turns, cost in dollars) from the SDK's result. The cost is an estimate. Without a result, the wall clock."""
    if result is None:
        return wall, None, None
    return result.duration_ms / 1000.0, result.num_turns, result.total_cost_usd


def say_end(code, reason, result, seconds, turns, cost):
    """How the run ended, in plain lines: the same result line as `./pm agent`, then why when it went wrong."""
    if code == 130:
        say()
        say("Stopped.")
        return
    if code != 2:       # 2 never started the agent: there is no result to report
        say(result_text(code == 1, seconds if result is not None else None, cost, turns))
    if reason:
        complain(reason)
    if getattr(result, "permission_denials", None):
        say("%s refused by the rules. The guard says why in runs/.activity.jsonl." % plural(
            len(result.permission_denials), "call was", "calls were"))


def not_started(root, day, state, reason):
    """The status of a run that never began, when the day is a day of this folder and so can have one."""
    if DAY_NAME.fullmatch(day) and (root / "inputs" / day).is_dir():
        try:
            agent_stage.write_status(root, day, state, agent_record.first_sentence(reason))
        except OSError as problem:
            complain("The agent's status could not be written: %s." % (problem.strerror or problem))


def run_agent(root, day, recheck=False, load=load_sdk):
    """Run the skill for one day through the SDK. Returns the exit code (see the top of this file)."""
    root = Path(root)
    off = agent_stage.switched_off(root) if DAY_NAME.fullmatch(day) else None
    if off is not None:
        not_started(root, day, agent_stage.OFF, off)
        say(off)
        return 0
    try:
        sdk = load()
        check_folder(root, day)
        settings = read_settings(root)
    except SdkMissing as problem:
        complain(str(problem))
        not_started(root, day, agent_stage.UNAVAILABLE, str(problem))
        return 127
    except AgentSdkError as problem:
        complain(str(problem))
        not_started(root, day, agent_stage.NOT_STARTED, str(problem))
        return 2
    recorder = agent_record.Recorder(root, day, "recheck" if recheck else "run", "sdk", settings)
    recorder.begin()
    problem = headless.guard_problem(root)
    if problem:
        complain(problem)
        recorder.finish(2, problem)
        return 2
    say("The agent starts from Python through the Claude Agent SDK, in this folder, with the repo's own rules and guard.")
    say("A call no rule allows is refused: nobody is asked. It stops at %s, %s or $%.2f." % (
        plural(settings["max_turns"], "turn"), plural(settings["max_minutes"], "minute"), settings["max_budget_usd"]))
    if not signin.credentials_in():
        say(NO_KEY)
    began = time.monotonic()
    result, error, reason, code = None, None, None, 0
    try:
        prompt = skill_prompt("recheck" if recheck else "agent", day)
        result, error = asyncio.run(investigate_within(sdk, prompt, build_options(sdk, root, settings), say, settings, recorder))
        reason = failure(sdk, result, error, settings)
        code = 1 if reason else 0
    except KeyboardInterrupt:
        reason, code = "stopped by a person", 130
    except AgentSdkError as stopped:
        reason, code = str(stopped), 2
    seconds, turns, cost = figures(result, time.monotonic() - began)
    say_end(code, reason, result, seconds, turns, cost)
    recorder.took(seconds)
    recorder.finish(code, reason, out_of_time=isinstance(error, OutOfTime))
    return code


def main(argv=None, load=load_sdk):
    parser = argparse.ArgumentParser(prog="python3 -m premarket.launch.agent_sdk", allow_abbrev=False,
                                     description="Start the agent from Python through the Claude Agent SDK. A person "
                                                 "still decides: it never approves, confirms or sends anything.")
    parser.add_argument("day", help="a day in inputs/, like practice")
    parser.add_argument("--recheck", action="store_true", help="after new files arrive: only what changed")
    parser.add_argument("--root", default=str(ROOT), help="the repo to use (default: this one)")
    args = parser.parse_args(argv)
    return run_agent(args.root, args.day, args.recheck, load)


if __name__ == "__main__":
    sys.exit(main())
