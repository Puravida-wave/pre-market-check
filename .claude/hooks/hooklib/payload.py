"""The event Claude Code sends to a hook, and who is calling. The event is one JSON object on stdin; these functions read the fields every
hook needs, and read them the same way for each hook."""
import json
import os

from .rules import HEADLESS, OFF, READ_TOOLS, SHELL_TOOLS, WRITE_TOOLS


def read(stream):
    """The event on this stream, as Claude Code sent it. Raises ValueError for text that is not JSON. What it is (an object or not) is for the caller."""
    return json.load(stream)


def tool_name(call):
    """The name of the tool the call is for, or "" when the event gives none or not a string."""
    tool = call.get("tool_name", "")
    return tool if isinstance(tool, str) else ""


def tool_input(call):
    """The arguments of the call: the event's tool_input, or {} when it gives none."""
    return call.get("tool_input") or {}


def session_id(call, default=None):
    """The session the event belongs to, or `default` when it gives none or not a string."""
    session = call.get("session_id")
    return session if isinstance(session, str) else default


def event_name(call):
    """The event's name: the one Claude Code sends, or what the fields of the call say."""
    named = call.get("hook_event_name")
    return named if isinstance(named, str) else ("PostToolUse" if "tool_name" in call else "Stop")


def is_helper(call):
    """True for a call made by one of the lead's helpers: Claude Code puts an agent id in the event of a helper's call, and in no other."""
    agent_id = call.get("agent_id")
    return isinstance(agent_id, str) and bool(agent_id.strip())


def unattended():
    """True when the agent was started with nobody at the keyboard: by the app, ./pm, the scheduler or the SDK runner."""
    return os.environ.get(HEADLESS, "").strip().lower() not in OFF


def carries_a_command(tool, args):
    """True for a shell: one of the shell tools, or any tool that is not a reading or a writing tool and carries a `command`. Any tool that
    carries a command is treated as a shell, whatever it is called."""
    return tool in SHELL_TOOLS or (tool not in WRITE_TOOLS + READ_TOOLS and "command" in args)
