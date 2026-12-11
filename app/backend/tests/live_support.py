"""What the tests of GET /api/live share (tests/test_live.py, tests/test_live_cursor.py): the read of it, its lines told as plain tuples,
and the lines the guard hook and the stop check write in the guard's log, written by the hooks' own code (.claude/hooks/guard.py,
stop.py and the hooklib they are made of), as Claude Code's calls make them write."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import support
from desk_support import PRACTICE
from processes_support import Desk

LIVE = "/api/live"
STOP_HOOK = support.REPO_ROOT / ".claude" / "hooks" / "stop.py"


def live(desk: Desk, after: str | None = None, day: str = PRACTICE) -> dict[str, Any]:
    """GET /api/live for the day, after a cursor when one is given: it must answer 200."""
    return desk.read(LIVE + f"?day={day}" + (f"&after={after}" if after is not None else ""))


def told(answer: dict[str, Any], *sources: str) -> list[tuple[str, str | None, str, str]]:
    """(source, who, text, tone) of each line of an answer, in its order: of the sources named, or of every source."""
    lines = [line for line in answer["lines"] if not sources or line["source"] in sources]
    return [(line["source"], line["who"], line["text"], line["tone"]) for line in lines]


def stop_check() -> ModuleType:
    """The stop check's own code (.claude/hooks/hooklib/stop_decision.py), without starting it: loading its entry, stop.py, puts the
    hooks' folder on the path and loads that code, as Claude Code's run of the hook does."""
    spec = importlib.util.spec_from_file_location("stop_hook_loaded", str(STOP_HOOK))
    assert spec is not None
    assert spec.loader is not None
    spec.loader.exec_module(importlib.util.module_from_spec(spec))
    return importlib.import_module("hooklib.stop_decision")


def called(root: Path, tool: str, given: dict[str, Any], session: str, **more: Any) -> None:  # noqa: ANN401 - a call's fields
    """The guard's line for one call it let through, as the hook writes it (`more` adds `agent_type` or a refusal: `blocked`, `reason`)."""
    guard = support.load_guard()
    call = {"tool_name": tool, "tool_input": given, "session_id": session, "cwd": str(root)}
    call.update({key: value for key, value in more.items() if key == "agent_type"})
    record = guard.activity_record(call, str(root), more.get("blocked", False), more.get("reason"))
    guard.append_activity(str(root), record)


def stopped(root: Path, session: str, held: str | None = None) -> None:
    """The stop check's line: it let the run end, or held it for `held`."""
    stop_check().record_stop({"session_id": session, "cwd": str(root)}, str(root), held is not None,
                            "let the run end" if held is None else "held the run", held)
