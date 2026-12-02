"""What Claude Code's `--output-format stream-json` says, read in one place: the names of its tools, and how a run ended.

The command line (premarket/commands.py) and the app (premarket/server/agent.py) both turn that stream into plain lines.
"""
from __future__ import annotations

SHELL_TOOLS = ("Bash", "PowerShell", "Monitor")
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
READ_TOOLS = ("Read", "Grep", "Glob")
DELEGATE_TOOLS = ("Agent", "Task")        # the delegation tool was called Task before it was called Agent


def number_of(value):
    """The value when it is a number (a bool is not one), else None."""
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def result_facts(message):
    """(failed, seconds, cost in dollars) from a `result` message of the stream. seconds and cost are None when it gave none.

    It failed when it says so, or when its subtype is anything but success (error_max_turns, error_during_execution, ...)."""
    failed = message.get("is_error") is True or (isinstance(message.get("subtype"), str) and message["subtype"] != "success")
    milliseconds = number_of(message.get("duration_ms"))
    cost = next((number_of(message.get(key)) for key in ("total_cost_usd", "cost_usd") if number_of(message.get(key)) is not None), None)
    return failed, milliseconds / 1000.0 if milliseconds is not None else None, cost
