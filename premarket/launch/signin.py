"""Is Claude Code signed in? `claude auth status` says so without a model call.

`ready` asks it before the session, and the app asks it before it starts the agent, so a laptop where Claude Code is
signed out says so in one plain sentence instead of failing a moment into a run with "Not logged in".

It only asks. It never signs anyone in, and it never reads or prints a key: of the settings that let a run work
without signing in (an API key, or the Bedrock or Vertex switch of a cloud account) it knows only the names that are set.
"""
from __future__ import annotations

import os
import re
import subprocess

from premarket.core.atomic import parse_json

SECONDS = 8      # `claude auth status` reads the local login: a laptop that waits longer has something else wrong
CREDENTIALS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX")


def claude_signed_in(program, run=subprocess.run):
    """True when `claude auth status` says loggedIn is true, False when it says false, None when it cannot be told:
    no answer in time, a Claude Code without that command, or an answer that is not the JSON it prints."""
    try:
        done = run([program, "auth", "status"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=SECONDS)
    except (OSError, subprocess.SubprocessError):      # a timeout is a SubprocessError
        return None
    try:
        answer = parse_json(done.stdout)
    except ValueError:
        return None
    flag = answer.get("loggedIn") if isinstance(answer, dict) else None
    return flag if isinstance(flag, bool) else None


def claude_version(program, run=subprocess.run):
    """(major, minor, patch) of the Claude Code at `program`, from `claude --version` ("2.1.98 (Claude Code)"), or None when
    it cannot be told: no answer in time, or an answer that is not a version."""
    try:
        done = run([program, "--version"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=SECONDS)
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.match(r"\s*(\d+)\.(\d+)\.(\d+)", done.stdout or "")
    return tuple(int(number) for number in found.groups()) if found else None


def credentials_in(environ=None):
    """The names of the settings that let the agent run without signing in. Their values are never looked at."""
    environ = os.environ if environ is None else environ
    return tuple(name for name in CREDENTIALS if environ.get(name))


def not_signed_in(names=()):
    """The sentence for a Claude Code that is signed out. names: what credentials_in found."""
    if names:
        return ("Claude Code is not signed in, but this terminal has %s set (values are not shown), so "
                "`./pm agent --sdk` can run the agent with it. To use Claude Code itself, type `claude`, then /login."
                % ", ".join(names))
    return ("Claude Code is not signed in, so the agent cannot run. Type `claude` in this terminal, then /login, and "
            "try again. (That asks the first `claude` on the PATH. If you have two, `which -a claude` lists them.) To "
            "start the agent from Python through the Agent SDK instead, set ANTHROPIC_API_KEY, or the settings of your "
            "Bedrock or Vertex account, and use `./pm agent --sdk`.")


def refusal(program, signed_in=claude_signed_in, environ=None):
    """The sentence for why the agent cannot start because Claude Code is signed out, or None: no key or cloud account is set to run
    without signing in, and `signed_in(program)` says no. Nothing is refused on a guess: a sign-in that cannot be told is not a refusal."""
    if not credentials_in(environ) and signed_in(program) is False:
        return not_signed_in()
    return None
