"""Helpers the tests of the logs share: a log under runs/ written from objects and texts, one line of each log as its writer writes it, and
the parts of GET /logs a test looks at. The log files are `GUARD` (the hook's), `DESK` (the App's own), `RUNS` (the agents' runs) and
`SCHEDULE` (the scheduler's)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from desk_support import PRACTICE, done
from fastapi.testclient import TestClient

LOGS = f"/api/logs?day={PRACTICE}"
GUARD, DESK, RUNS, SCHEDULE = ".activity.jsonl", "desk.log.jsonl", "agent.log.jsonl", "schedule.log.jsonl"


def written(root: Path, name: str, *records: object) -> None:
    """Lines under runs/: an object as JSON, a text as it is."""
    path = root / "runs" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join((record if isinstance(record, str) else json.dumps(record)) + "\n" for record in records), encoding="utf-8")


def a_call(minute: int, summary: str = "inputs/practice/alerts_check.csv", **extra: object) -> dict[str, Any]:
    """One call of the guard's log, as the hook writes it."""
    return {"ts": f"2026-11-04T07:{minute:02d}:00Z", "tool": "Read", "summary": summary, "path": summary, "blocked": False, "reason": None,
            "agent": None, "session": "s-1", **extra}


def a_run(**change: object) -> dict[str, Any]:
    """One run of the agents, as the runner records it."""
    return {"day": PRACTICE, "mode": "run", "started_at": "2026-11-04T07:00:00Z", "finished_at": "2026-11-04T07:09:00Z", "outcome": "done",
            "duration_s": 540.0, "turns": 31, "cost_usd": 1.25, "note": "", "runtime": "cli", "models": ["claude-opus-5-5"],
            "claude_code_version": "2.1.300", "session_id": "s-1", "settings_fingerprint": "abc123",
            "limits": {"max_turns": 60, "max_minutes": 20, "max_budget_usd": 3.0}, **change}


def a_desk_line(**change: object) -> dict[str, Any]:
    """One line of the desk log, as the App writes it: a person left a note."""
    return {"ts": "2026-11-04T07:01:00Z", "source": "person", "actor": "Ana Ruiz", "kind": "note", "text": "left a note on London",
            "detail": None, "blocked": False, "day": PRACTICE, **change}


def logs(client: TestClient) -> dict[str, Any]:
    """GET /logs of the practice day, which must have answered."""
    shown: dict[str, Any] = done(client.get(LOGS))
    return shown


def sentences(shown: dict[str, Any], part: str) -> list[str]:
    """The sentences an answer says under one part of its `problems`."""
    return [problem["sentence"] for problem in shown["problems"] if problem["part"] == part]
