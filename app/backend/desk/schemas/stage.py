"""The shapes of the agent stage that more than one area shows: an agent's brief (GET /controls, desk/schemas/controls.py, and GET /agents,
desk/schemas/processes.py), and what one run of the agents may use (the job card's limits in GET /controls and POST /agents, and the limits
a run kept on record in GET /logs, desk/schemas/logs.py)."""
from __future__ import annotations

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.common import STRICT, Number


@with_config(STRICT)
class AgentBrief(TypedDict):
    """The lead or a helper or the judge, as its brief in .claude/ says it: `tools` is the brief's `tools:` line as one text ("Read, Grep,
    Glob", or "none")."""

    name: str
    does: str
    model: str
    tools: str


@with_config(STRICT)
class AgentRunLimits(TypedDict):
    """The limits of one run: its turns, its minutes and its cost. The cost limit is a text written as money ("$10.00"), null when no number
    is on record."""

    max_turns: int
    max_minutes: Number
    max_budget_usd: str | None


@with_config(STRICT)
class RunLimits(AgentRunLimits):
    """What one run of the agents may use, from the job card: the model, and the limits of a run."""

    model: str
