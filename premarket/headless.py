"""Starting the agent with nobody at the keyboard: what every runner does first, and what it tells the agent's process.

The app, `./pm agent`, the scheduler and the SDK runner all start Claude Code without a person to read what it does. So each
of them, before it starts the agent:

  - asks the guard hook, the way Claude Code starts it, whether it refuses a call it must refuse, and looks that the stop check is
    wired in too (.claude/hooks/stop.py runs when the agent is about to finish). Claude Code treats a
    hook that cannot start (no `python3` on the PATH) as a hook that said nothing, and the rules in .claude/settings.json
    are the only wall left. The runner does not start the agent without the hook;
  - sets PREMARKET_HEADLESS=1 in the agent's environment, and with it the rest of the stage's environment (premarket/agent_run.py:
    only the four named helpers, no helper of a helper, a cap on helpers at once, no workflows, no forks, no automatic memory).
    The hook then refuses what only a person at the keyboard may change: the borrow check and its test, the skill and the
    helpers' briefs. The engine would run them unread.

Nothing here starts a process: the question goes to the hook through premarket/lab.py. `./pm ready` and the app's set-up
screen (premarket/ready.py) ask the same question.
"""
from __future__ import annotations

import os
import shutil

from premarket import agent_run, agent_stage
from premarket import lab as lab_module
from premarket.atomic import read_json

ASK = "Tell whoever runs the session."
NOT_STARTED = "The agent was not started: "
NO_PYTHON3 = ("`python3` does not answer in this terminal, and Claude Code starts the guard hook with it. Without the hook "
              "the agent would run with only the permission rules. %s" % ASK)
# The two calls the hook is asked about: one it must refuse, one it must allow.
WEB_CALL = {"tool_name": "Bash", "tool_input": {"command": "curl example.com"}}
ENGINE_CALL = {"tool_name": "Bash", "tool_input": {"command": "python3 -m premarket run %s" % lab_module.PRACTICE}}


def environment(base=None):
    """The environment of an agent nobody watches: the given one (default: this process's), with the stage's variables set
    over it (agent_run.STAGE_ENVIRONMENT), so a person's own shell cannot loosen them."""
    return dict(os.environ if base is None else base, **agent_run.stage_environment())


def hook_problem(lab, executable=None):
    """A sentence for what is wrong with the guard hook, or None when it works. The agent's runners ask this too.

    Both directions, started the way Claude Code starts it when `python3` works. Refusing everything is as wrong as
    refusing nothing, and a hook Python cannot open also exits 2. A hook that cannot start at all exits with something
    else: Claude Code then treats it as a hook that said nothing, and blocks nothing."""
    again = "Get a fresh copy of the repository. %s" % ASK
    settings = read_json(lab.path(".claude", "settings.json")) or {}
    unguarded = [tool for tool in ("Bash", "Write", "Edit") if not lab_module.hook_wired(settings, tool)]
    stop_wired = any("stop.py" in str(hook.get("command") or "") for entry in (settings.get("hooks") or {}).get("Stop") or []
                     if isinstance(entry, dict) for hook in entry.get("hooks") or [] if isinstance(hook, dict))
    blocked = lab_module.run_hook(lab, WEB_CALL, executable)
    if blocked is None:
        return ".claude/hooks/guard.py is missing, so nothing the agent does is blocked. %s" % again
    allowed = lab_module.run_hook(lab, ENGINE_CALL, executable)
    if blocked != 2:
        return "The guard hook did not refuse a test call to the web (exit %s). %s" % (blocked, again)
    if allowed != 0:
        return ("The guard hook refused an engine command it must allow, or could not be read (exit %s). %s"
                % (allowed, again))
    if unguarded:
        return (".claude/settings.json does not run the guard hook before: %s. Put the PreToolUse hooks back."
                % ", ".join(unguarded))
    if not stop_wired or not lab.path(".claude", "hooks", "stop.py").is_file():
        return (".claude/settings.json does not run .claude/hooks/stop.py when the agent is about to finish, or that file is missing, "
                "so a run could end with findings nobody checked. Put the Stop hook back. %s" % ASK)
    return None


def guard_trouble(root, which=shutil.which):
    """A plain sentence for what is wrong with the guard hook in this folder, or None when it holds.

    The hook is started with the `python3` on the PATH, because that is what .claude/settings.json runs."""
    python3 = which("python3")
    if python3 is None:
        return NO_PYTHON3
    try:
        return hook_problem(lab_module.Lab(root), python3)
    except Exception as failure:   # noqa: BLE001 - a hook that cannot be asked is a hook that cannot be trusted
        return "The guard hook could not be started (%s). %s" % (type(failure).__name__, ASK)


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
