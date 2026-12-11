"""How the agent is run, in one place: which model, how far it may go, and how tight the stage is. Every runner reads it.

    agent.json    "run": {"model": "claude-opus-5-5", "max_turns": 100, "max_minutes": 30, "max_budget_usd": 10}

The model id and the budgets are versioned with the card, in git, and only a person changes them: the card is on the "ask"
list of .claude/settings.json, and the guard hook refuses a run that nobody watches. `claude -p` (the app, `./pm agent`, the
scheduler) gets `--model`, `--max-turns` and `--max-budget-usd`, and the Agent SDK runner (premarket/launch/agent_sdk.py) gets
`model=`, `max_turns=` and `max_budget_usd=`. Without a model a run would use whatever model the person's own
~/.claude/settings.json names, and it fails at once when that name is one the installed Claude Code does not know. The
card names a full model name, because a short one (opus, sonnet) moves to a newer model over time.

How tight the stage is does not come from the card. STAGE_ENVIRONMENT and DENIED are fixed here, and both ways of starting the
agent take them from here: the helpers are the four named ones (the built-in helpers are off), a helper cannot start a helper
(depth 1), at most four helpers work at once, dynamic workflows are off, forks are denied, and Claude Code's automatic memory
is off, so a run starts from the repo's files and nothing else. Variables set in .claude/settings.json wait until a person
trusts the folder, and a run nobody watches never asks, so they are passed in the environment of the process instead (`claude
-p` gets them from premarket/launch/headless.py, the SDK runner as `ClaudeAgentOptions.env`). The deny rules are in the settings too,
and the settings stay the wall when the environment is lost. Never `--bare`: it skips the hooks, so the guard would not run.

`claude -p` is also kept to this repo by its flags (stage_flags): the project's settings, helpers and skills only (not the person's
own in ~/.claude), no connector the project did not name, `dontAsk` so a call no rule allows is refused, and the same allow list
the SDK runner passes (ALLOWED_TOOLS).

A run that goes over a limit does not hang: Claude Code ends it with a result that says which limit (REASONS), and the runners
stop one that outlives max_minutes. Either way the run ends as a failure, with a plain sentence.
"""
from __future__ import annotations

import re
from pathlib import Path

from premarket.core.atomic import parse_json

CARD = "agent.json"
DEFAULTS = {"model": "claude-opus-5-5", "max_turns": 100, "max_minutes": 30, "max_budget_usd": 10.0}
HELPERS = ("systems-connectivity", "prices-positions", "risk-changes", "forecasts-alphas")    # the only helpers a run may start
HELPER_MODEL = "claude-sonnet-5-5"
# Set for every run of the agent. The name of each variable is Claude Code's own (docs: environment variables, sub-agents,
# memory, workflows). Each stands for one rule of the stage, and tests/unit/agent/test_agent_run.py checks that each one is passed.
STAGE_ENVIRONMENT = {
    "PREMARKET_HEADLESS": "1",                                  # nobody is at the keyboard: the guard refuses changes to code and briefs
    "CLAUDE_AGENT_SDK_DISABLE_BUILTIN_AGENTS": "1",            # no helper that Claude Code brings itself: only the named four
    "CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH": "1",               # a helper cannot start a helper
    "CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS": str(len(HELPERS)),  # at most the four work at once
    "CLAUDE_CODE_DISABLE_WORKFLOWS": "1",                      # no dynamic workflow that starts many helpers from a script
    "CLAUDE_CODE_FORK_SUBAGENT": "0",                          # no fork of the lead's own conversation
    "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1",                    # nothing the agent learns is kept by Claude Code: only memory/ is
    "CLAUDE_CODE_SIMPLE": "",                                  # never bare mode: it skips the hooks, so the guard would not run
    "PREMARKET_ACTIVITY": "on",                                # the guard's log is on: the stop check learns from it what the run wrote
}
# Denied by name in .claude/settings.json (the deny rules apply before the folder is trusted) and given to the SDK as well.
DENIED = ("Agent(claude)", "Agent(claude-code-guide)", "Agent(statusline-setup)", "Agent(general-purpose)", "Agent(Explore)",
          "Agent(Plan)", "Agent(web-fetch)", "Agent(fork)", "Agent(judge)", "Workflow")
# What a run of the agent may use without being asked, whichever way it is started: the SDK runner passes it as allowed_tools and
# `claude -p` as --allowedTools (stage_flags), so the two runners have the same permissions. The first lines mirror
# `permissions.allow` in .claude/settings.json (a test keeps them equal). The rest is what the skill and the helpers need: Agent hands work to the four helpers, Skill runs
# the skill, and Read(/**) reads the day: every file in this folder, and no file outside it (a bare "Read", "Grep" or
# "Glob" would allow any path on the machine). Edit(/runs/**) covers Write as well, so the agent makes its own files
# under runs/. The guard hook still decides each call: it allows the engine commands and the agent's three kinds of
# file, and nothing else.
ALLOWED_TOOLS = (
    "Bash(python -m premarket *)", "Bash(python3 -m premarket *)",
    "Bash(python -m unittest discover -s tests*)", "Bash(python3 -m unittest discover -s tests*)",
    "Edit(/runs/**)",
    "Agent", "Skill", "Read(/**)")

LIMIT_UPPER = {"max_turns": 1000, "max_minutes": 1440, "max_budget_usd": 1000}
# A plain alias (opus, sonnet, haiku) or a model id (claude-opus-4-5, claude-sonnet-4-5-20250929), and a context size
# like opus[1m]. No space, no slash, nothing that starts with a dash: a model name never becomes another option.
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}(\[[0-9a-z]{1,8}\])?")
def dollars(amount):
    """An amount of money as the code writes it for a person: $0.42. The one place the format is made."""
    return "$%.2f" % amount


# Why a run ended badly, by the subtype of Claude Code's result. %(name)s is filled from the settings.
REASONS = {
    "error_max_turns": "It used all %(max_turns)d turns it is allowed and was cut off. If the morning needs more, "
                       "raise run.max_turns in " + CARD + ".",
    "error_max_budget_usd": "It reached its spending limit of $%(max_budget_usd).2f and was cut off. If the morning needs "
                            "more, raise run.max_budget_usd in " + CARD + ".",
}
OUT_OF_TIME = ("It ran out of time: it is allowed %(max_minutes)d minutes and was stopped. If the morning needs more, raise "
               "run.max_minutes in " + CARD + ".")


class RunConfigError(Exception):
    """The settings cannot be used. The message says what, in a plain sentence."""


def read_json_file(root, name):
    """The parsed file, or None when it is not there. Raises RunConfigError when it is there and cannot be read."""
    path = Path(root) / name
    if not path.is_file():
        return None
    try:
        return parse_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        raise RunConfigError("%s cannot be read (%s). Look for a missing comma, quote or bracket." % (name, problem))


def block_of(root):
    """(the settings written down, the place they are written): the card's "run" block, else nothing."""
    card = read_json_file(root, CARD)
    if isinstance(card, dict) and "run" in card:
        return card["run"], CARD + " (run)"
    return {}, CARD


def read_run_config(root):
    """{"model", "max_turns", "max_minutes", "max_budget_usd"}: what the card says over the defaults. Raises RunConfigError."""
    raw, place = block_of(root)
    if not isinstance(raw, dict):
        raise RunConfigError("%s must hold one block of settings." % place)
    unknown = sorted(key for key in raw if key not in DEFAULTS and not key.startswith("_"))
    if unknown:
        raise RunConfigError("%s has a setting the runner does not know: %s. The settings are: %s." % (
            place, ", ".join(unknown), ", ".join(DEFAULTS)))
    settings = dict(DEFAULTS, **{key: value for key, value in raw.items() if key in DEFAULTS})
    if not isinstance(settings["model"], str) or not MODEL.fullmatch(settings["model"]):
        raise RunConfigError("%s: model must be a plain model name like opus, or a model id like claude-opus-4-5." % place)
    for key, upper in LIMIT_UPPER.items():
        number = settings[key]
        if isinstance(number, bool) or not isinstance(number, (int, float)) or not 0 < number <= upper:
            raise RunConfigError("%s: %s must be a number above 0 and up to %d." % (place, key, upper))
    for key in ("max_turns", "max_minutes"):
        if not isinstance(settings[key], int):
            raise RunConfigError("%s: %s must be a whole number." % (place, key))
    return settings


def options_for_claude(settings):
    """The words `claude -p` is given so that a run uses the card's model and stops at its limits. The words that keep it to this
    repo are stage_flags()."""
    return ["--model", settings["model"], "--max-turns", str(settings["max_turns"]),
            "--max-budget-usd", "%g" % settings["max_budget_usd"]]


def project_only_flags():
    """The words that keep Claude Code to this repo's own setup, whatever machine it is on, as a new list. A run of the agent and
    the app's terminal both start with them. The person's sign-in is not a setting, so it stays as it is.

      --setting-sources project   only this folder's settings, helpers and skills: not the person's own (the SDK runner takes
                                  setting_sources=["project"]): nothing depends on what is in ~/.claude
      --strict-mcp-config         no connector the project did not name"""
    return ["--setting-sources", "project", "--strict-mcp-config"]


def stage_flags():
    """The words that keep a run of `claude -p` to this repo, whatever machine it is on, as a new list. Never `--bare`.

      project_only_flags()        this repo's own setup and no other
      --permission-mode dontAsk   a call no rule allows is refused: the repo says so, and a closed input does not have to
      --allowedTools ...          what a run may use (ALLOWED_TOOLS), the same list the SDK runner passes as allowed_tools"""
    return project_only_flags() + ["--permission-mode", "dontAsk", "--allowedTools"] + list(ALLOWED_TOOLS)


def stage_environment():
    """The variables every run of the agent is started with: a new dict for each caller."""
    return dict(STAGE_ENVIRONMENT)


def denied_agents():
    """The deny rules for helpers and workflows, as a new list."""
    return list(DENIED)


def seconds_allowed(settings):
    """How long a run may take, in seconds."""
    return settings["max_minutes"] * 60


def reason_for(subtype, settings):
    """The sentence for why a run ended at a limit, or None when the result says something else."""
    return REASONS[subtype] % settings if subtype in REASONS else None
