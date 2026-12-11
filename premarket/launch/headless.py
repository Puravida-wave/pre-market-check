"""Starting the agent with nobody at the keyboard: what every runner does first, and what it tells the agent's process.

The app, `./pm agent`, the scheduler and the SDK runner all start Claude Code without a person to read what it does. So each
of them, before it starts the agent:

  - asks the guard hook, the way Claude Code starts it, whether it refuses a call it must refuse, and looks that the stop check is
    wired in too (.claude/hooks/stop.py runs when the agent is about to finish). Claude Code treats a
    hook that cannot start (no `python3` on the PATH) as a hook that said nothing, and the rules in .claude/settings.json
    are the only wall left. The runner does not start the agent without the hook;
  - sets PREMARKET_HEADLESS=1 in the agent's environment, and with it the rest of the stage's environment (premarket/agent/run.py:
    only the four named helpers, no helper of a helper, a cap on helpers at once, no workflows, no forks, no automatic memory).
    The hook then refuses what only a person at the keyboard may change: the borrow check and its test, the skill and the
    helpers' briefs. The engine would run them unread.

Nothing here starts a process: the question goes to the hook through premarket/launch/lab.py. `./pm ready` and the app's set-up
screen (premarket/launch/ready.py) ask the same question.
"""
from __future__ import annotations

import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

from premarket.agent import run as agent_run, stage as agent_stage
from premarket.core import controls
from premarket.days import lock as day_lock
from premarket.launch import lab as lab_module
from premarket.core.atomic import read_json
from premarket.core.timeutil import parse_utc

ASK = "Tell whoever runs the session."
NOT_STARTED = "The agent was not started: "
NO_PYTHON3 = ("`python3` does not answer in this terminal, and Claude Code starts the guard hook with it. Without the hook "
              "the agent would run with only the permission rules. %s" % ASK)
# The two calls the hook is asked about: one it must refuse, one it must allow.
WEB_CALL = {"tool_name": "Bash", "tool_input": {"command": "curl example.com"}}
ENGINE_CALL = {"tool_name": "Bash", "tool_input": {"command": "python3 -m premarket run %s" % lab_module.PRACTICE}}
CONNECTOR_RULE = "mcp__*"     # the deny rule that stops every connector (MCP) tool


def environment(base=None):
    """The environment of an agent nobody watches: the given one (default: this process's), with the stage's variables set
    over it (agent_run.STAGE_ENVIRONMENT), so a person's own shell cannot loosen them."""
    return dict(os.environ if base is None else base, **agent_run.stage_environment())


def settings_of(lab):
    """The settings of the folder as a dictionary, or an empty one when they cannot be read."""
    settings = read_json(lab.path(".claude", "settings.json"))
    return settings if isinstance(settings, dict) else {}


def refusal_problem(lab, executable=None):
    """A sentence for what is wrong with the guard hook when it is asked, or None when it refuses what it must and allows the engine.

    Both directions, started the way Claude Code starts it when `python3` works. Refusing everything is as wrong as
    refusing nothing, and a hook Python cannot open also exits 2. A hook that cannot start at all exits with something
    else: Claude Code then treats it as a hook that said nothing, and blocks nothing."""
    again = "Get a fresh copy of the repository. %s" % ASK
    blocked = lab_module.run_hook(lab, WEB_CALL, executable)
    if blocked is None:
        return ".claude/hooks/guard.py is missing, so nothing the agent does is blocked. %s" % again
    allowed = lab_module.run_hook(lab, ENGINE_CALL, executable)
    if blocked != 2:
        return "The guard hook did not refuse a test call to the web (exit %s). %s" % (blocked, again)
    if allowed != 0:
        return ("The guard hook refused an engine command it must allow, or could not be read (exit %s). %s"
                % (allowed, again))
    return None


def wiring_problem(lab):
    """A sentence for the tools the settings do not run the guard hook before, or None when Bash, Write and Edit all do."""
    settings = settings_of(lab)
    unguarded = [tool for tool in ("Bash", "Write", "Edit") if not lab_module.hook_wired(settings, tool)]
    if unguarded:
        return (".claude/settings.json does not run the guard hook before: %s. Put the PreToolUse hooks back."
                % ", ".join(unguarded))
    return None


def stop_problem(lab):
    """A sentence for a stop check that is not wired in or not there, or None when the settings run .claude/hooks/stop.py."""
    settings = settings_of(lab)
    stop_wired = any("stop.py" in str(hook.get("command") or "") for entry in (settings.get("hooks") or {}).get("Stop") or []
                     if isinstance(entry, dict) for hook in entry.get("hooks") or [] if isinstance(hook, dict))
    if not stop_wired or not lab.path(".claude", "hooks", "stop.py").is_file():
        return (".claude/settings.json does not run .claude/hooks/stop.py when the agent is about to finish, or that file is missing, "
                "so a run could end with findings nobody checked. Put the Stop hook back. %s" % ASK)
    return None


def hook_problem(lab, executable=None):
    """A sentence for what is wrong with the guard hook, or None when it works. The agent's runners ask this too: the hook is asked
    first, then the settings that run it, then the stop check."""
    return refusal_problem(lab, executable) or wiring_problem(lab) or stop_problem(lab)


def denied_in(settings, wanted):
    """The deny rules of `wanted` that the settings do not hold, in the order given."""
    permissions = settings.get("permissions")
    held = (permissions.get("deny") if isinstance(permissions, dict) else None) or []
    return [rule for rule in wanted if rule not in held]


def unreadable_settings(lab, what):
    """A sentence when .claude/settings.json is not there or cannot be read, so `what` cannot be checked, or None when it can be read."""
    if isinstance(read_json(lab.path(".claude", "settings.json")), dict):
        return None
    return (".claude/settings.json is missing or cannot be read, so %s cannot be checked. Put the file back. %s" % (what, ASK))


def deny_problem(lab):
    """A sentence for the deny rules the settings lost (the locked actions' and the helpers' and workflows' of agent_run.DENIED), or None
    when every one is there."""
    unreadable = unreadable_settings(lab, "the deny rules")
    if unreadable:
        return unreadable
    missing = denied_in(settings_of(lab), controls.locked_deny_rules() + list(agent_run.denied_agents()))
    if missing:
        return (".claude/settings.json no longer denies: %s. Put the deny rules back, so the rules stop it before the hook is asked."
                % ", ".join(missing))
    return None


def connector_problem(lab):
    """A sentence for a settings file that no longer denies every connector (`mcp__*`), or None when it does and a run is started with
    --strict-mcp-config."""
    if "--strict-mcp-config" not in agent_run.project_only_flags():
        return "A run is no longer started with --strict-mcp-config, so a connector the project did not name could be used."
    unreadable = unreadable_settings(lab, "the rule against connectors")
    if unreadable:
        return unreadable
    if denied_in(settings_of(lab), [CONNECTOR_RULE]):
        return ".claude/settings.json no longer denies %s, so a connector could be used. Put the deny rule back." % CONNECTOR_RULE
    return None


def asked_of_hook(root, question, which=shutil.which):
    """The sentence `question(lab, python3)` gives for the guard hook in this folder, or None when it holds.

    The hook is started with the `python3` on the PATH, because that is what .claude/settings.json runs. No `python3`, and a hook that
    cannot be asked at all, are sentences too."""
    python3 = which("python3")
    if python3 is None:
        return NO_PYTHON3
    try:
        return question(lab_module.Lab(root), python3)
    except Exception as failure:   # noqa: BLE001 - a hook that cannot be asked is a hook that cannot be trusted
        return "The guard hook could not be started (%s). %s" % (type(failure).__name__, ASK)


def guard_trouble(root, which=shutil.which):
    """A plain sentence for what is wrong with the guard hook in this folder, or None when it holds."""
    return asked_of_hook(root, hook_problem, which)


def run_minutes(root):
    """The minutes a run of the agents is allowed (config/agent_run.json), or the default when that file cannot be read."""
    try:
        return agent_run.read_run_config(root)["max_minutes"]
    except agent_run.RunConfigError:
        return agent_run.DEFAULTS["max_minutes"]


def days_at_work(root, days, runs=None, now=None, steps=True):
    """The days among `days`, in their order, that a run of the agents is at work on, whoever started it (the app, `./pm agent`, the
    schedule). A run says in its day's status that it has begun, and writes its outcome there when it ends. A run that died leaves that
    status behind, so the status counts only while it is younger than the minutes a run is allowed and, once it is older than a run can
    stay silent, only while the hook's log shows a call in that time. When the log says nothing it cannot be told, and the run is taken to
    be at work.

    A day whose lock is held (premarket/days/lock.py: the checks, the cite check, a recheck or a job of the scheduler at work on it, in
    any program) is at work too. steps=False leaves those out: the agents' own reading, for a caller that names what is at work."""
    minutes = run_minutes(root)
    quiet = lab_module.seconds_since_the_agent_acted(root)
    now = now or datetime.now(timezone.utc)
    folder = Path(runs) if runs is not None else Path(root) / "runs"
    found = []
    for day in days:
        if steps and day_lock.holder(folder, day) is not None:
            found.append(day)
            continue
        status = agent_stage.read_status(root, day, runs=runs)
        if status is None or (status["state"], status["reason"]) != (agent_stage.NOT_STARTED, agent_stage.STARTING):
            continue
        try:
            age = (now - parse_utc(status["at"])).total_seconds()
        except ValueError:
            continue
        silent = age > lab_module.AGENT_QUIET_SECONDS and quiet is not None and quiet > lab_module.AGENT_QUIET_SECONDS
        if -300 < age <= (minutes + 1) * 60 and not silent:
            found.append(day)
    return found


def guard_problem(root, which=shutil.which):
    """The reason the agent was not started, or None when it may start: the agent stage is switched off (config/flags.json), or the
    guard hook does not hold. Every runner asks this before it starts anything, the app's own included, so the switch holds in each.

    The command line and the SDK runner say a switch that is off in their own words before they get here (and exit 0: a person
    turned it off on purpose); the app refuses with this sentence."""
    off = agent_stage.switched_off(root)
    if off is not None:
        return NOT_STARTED + off
    trouble = guard_trouble(root, which)
    return NOT_STARTED + trouble if trouble else None
