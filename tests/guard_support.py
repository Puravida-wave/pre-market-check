"""The guard hook, asked one call at a time, and the rules of the settings read the way Claude Code reads them. Every test of the guard asks
through `decide`, and so do the tests of the other things the guard holds. This module holds no test."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import support

HOOK_PLACE = Path(".claude", "hooks", "guard.py")       # where a project keeps its guard
HOOK = support.REPO_ROOT / HOOK_PLACE


def decide(tool, project=None, headless=False, helper=False, **tool_input):
    """The hook's exit code and what it said. headless=True is a run that nobody watches (PREMARKET_HEADLESS=1).
    helper=True is a call made by one of the lead's helpers: the event then carries an agent id, as Claude Code sends it.
    project is the folder the call is made in, the repo when None. The guard asked is the project's own .claude/hooks/guard.py when it
    has one (a copy of the repo is guarded by its own copy), and the repo's otherwise."""
    own = Path(project) / HOOK_PLACE if project else HOOK
    hook = own if own.is_file() else HOOK
    project = str(project or support.REPO_ROOT)
    # PREMARKET_ACTIVITY=off: these tests judge calls against the live repo and must not write into its runs/.
    env = dict(os.environ, CLAUDE_PROJECT_DIR=project, PYTHONDONTWRITEBYTECODE="1", PREMARKET_ACTIVITY="off")
    env.pop("PREMARKET_HEADLESS", None)    # a suite the agent runs itself is headless: each test says which it means
    if headless:
        env["PREMARKET_HEADLESS"] = "1"
    event = {"tool_name": tool, "tool_input": tool_input}
    if helper:
        event.update(agent_id="a1b2c3", agent_type="prices-positions")
    done = subprocess.run([sys.executable, str(hook)], input=json.dumps(event),
                          cwd=project, env=env, capture_output=True, text=True, timeout=60)
    return done.returncode, done.stderr


def bash_rule_matches(rule, command):
    """A Bash rule of .claude/settings.json: a * stands in for any text, and a trailing ' *' also matches the bare command."""
    pattern = rule[len("Bash("):-1]
    if pattern.endswith(" *") and command == pattern[:-2]:
        return True
    return re.fullmatch(".*".join(re.escape(part) for part in pattern.split("*")), command) is not None


def path_rule_matches(rule, relative):
    """A path rule, Edit(...) or Read(...): a leading / anchors it at the project, ** crosses folders and * stays inside one."""
    pattern = re.escape(rule[rule.index("(") + 1:-1].lstrip("/")).replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
    return re.fullmatch(pattern, relative) is not None


def edit_rule_matches(rule, relative):
    """An Edit rule that matches the path."""
    return rule.startswith("Edit(") and path_rule_matches(rule, relative)
