"""The area `processes` (desk/schemas/processes.py) where the recordings do not reach: a schedule that cannot be read, a line typed that
was a question to Claude, and the words a run or an agent never has."""
from __future__ import annotations

from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError
from schemas_support import sent

from desk.schemas.processes import AgentsRun, LineRan, Scheduler, TeamAgent

RAN = {"ok": True, "line": "python3 -m premarket steps", "exit": 0, "seconds": 0.4, "output": "16 steps", "truncated": False,
       "process": "p1"}
AGENT = {"name": "chief", "does": "Leads the run.", "model": "sonnet", "tools": "Read, Grep, Glob", "role": "lead", "stream": None,
         "checks": [], "skills": [], "judging": None, "state": None, "handed": None, "calls": None, "refused": None, "last": None}


def test_a_schedule_that_cannot_be_read_is_null_with_its_sentence_never_a_schedule_with_no_jobs() -> None:
    scheduler = {"running": False, "ours": False, "started_at": None, "started_by": None, "jobs": None, "next": None, "last": None,
                 "is_example": None, "timezone": None, "problem": "config/schedule.json cannot be read."}
    assert sent(Scheduler, scheduler) == scheduler


@pytest.mark.parametrize("cost", [{}, {"cost_usd": None}, {"cost_usd": "$0.04"}])
def test_only_a_question_to_claude_says_its_cost(cost: dict[str, Any]) -> None:
    assert sent(LineRan, dict(RAN, **cost)) == dict(RAN, **cost)


def test_a_line_that_outlived_the_kill_has_no_exit_code() -> None:
    assert sent(LineRan, dict(RAN, exit=None, seconds=600))["exit"] is None


@pytest.mark.parametrize("outcome", ["completed", "missed", ""])
def test_a_run_ends_done_stopped_or_failed(outcome: str) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(AgentsRun).validate_python({"mode": "run", "started_at": None, "finished_at": None, "outcome": outcome})


def test_an_agent_whose_calls_cannot_be_told_has_no_state() -> None:
    assert sent(TeamAgent, AGENT) == AGENT


@pytest.mark.parametrize("change", [{"state": "running"}, {"role": "chief"}, {"tools": ["Read", "Grep"]}])
def test_a_word_an_agent_never_has_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(TeamAgent).validate_python(dict(AGENT, **change))
