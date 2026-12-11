"""What Claude Code's `--output-format stream-json` says, read in one place: the names of its tools, and how a run ended.

The command line (premarket/launch/commands.py) and the app (premarket/practice/agent.py) both turn that stream into plain lines. The command
line marks each of its lines with what it is (SAID, CALLED, FINISHED, FAILED), so what reads what it printed, as the desk App's live log
does, tells them apart by the same marks (`printed_line`).
"""
from __future__ import annotations

SHELL_TOOLS = ("Bash", "PowerShell", "Monitor")
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
READ_TOOLS = ("Read", "Grep", "Glob")
DELEGATE_TOOLS = ("Agent", "Task")        # the delegation tool was called Task before it was called Agent

# How the command line prints the stream (premarket/launch/commands.py): the agent's words, a call to a tool indented under them, and how it ended.
SAID = "Agent: "
CALLED = "  "
FINISHED = "The agent finished"
FAILED = "The agent stopped with an error"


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


def turns_of(message):
    """The turns a `result` message says the run took (`num_turns`), or None when it says no whole number of them."""
    turns = message.get("num_turns")
    return turns if isinstance(turns, int) and not isinstance(turns, bool) and turns >= 0 else None


def printed_line(line):
    """What one line the command line printed of the stream is, read back by its mark: ("call", the call) for a call to a tool,
    ("said", the words) for the agent's own words, ("finished", the line) or ("failed", the line) for how the run ended; None for any
    other line (a plain line of Claude Code or of its error stream, or a line of the command itself)."""
    if line.startswith(CALLED) and line.strip():
        return "call", line.strip()
    if line.startswith(SAID):
        return "said", line[len(SAID):]
    for kind, mark in (("finished", FINISHED), ("failed", FAILED)):
        if line == mark + "." or line.startswith(mark + " ("):
            return kind, line
    return None
