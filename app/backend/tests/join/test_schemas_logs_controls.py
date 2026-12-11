"""The area `logs_controls` (desk/schemas/logs.py and controls.py) where the recordings do not reach: the export's two kinds of line, the
words a row of the timeline never has, and the controls when no part of them can be read."""
from __future__ import annotations

from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError
from schemas_support import sent

from desk.schemas.controls import Controls, Usage
from desk.schemas.logs import DeskEvent, ExportLine, TimelineRow

HEAD = {"day": "practice", "run": None, "written_at": "2026-11-04T07:50:00Z", "mode": "sandbox"}
ROW = {"n": 1, "at": None, "source": "desk", "who": None, "text": "", "kind": "code", "group": None, "blocked": False, "result": "ok",
       "step": None, "reference": None, "detail": {"action": None, "target": "practice", "guard": None, "receipt": None, "used_in": None,
                                                   "read": [{"file": "alerts_check.csv", "line": 2, "fields": {"severity": "Critical"}}]},
       "ref": "d0"}


@pytest.mark.parametrize("line", [HEAD, ROW])
def test_a_line_of_the_export_is_its_head_or_a_row(line: dict[str, Any]) -> None:
    assert sent(ExportLine, line) == line


def test_a_line_of_the_export_with_a_key_of_neither_is_refused() -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(ExportLine).validate_python(dict(HEAD, n=1))


@pytest.mark.parametrize("change", [{"source": "guard"}, {"kind": "agent"}, {"group": "blocked"}, {"blocked": None}])
def test_a_word_a_row_of_the_timeline_never_has_is_refused(change: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(TimelineRow).validate_python(dict(ROW, **change))


def test_a_line_of_the_desk_log_is_shown_as_the_file_holds_it() -> None:
    line = {"ts": None, "actor": None, "kind": None, "text": None, "detail": None, "blocked": False, "day": None}
    assert sent(DeskEvent, line) == line


def test_controls_of_which_no_part_can_be_read_are_nulls_with_their_sentences() -> None:
    parts = ("limits", "alert_levels", "blocking", "owners", "roles", "people", "locked_actions", "agent_stage", "run_limits", "schedule",
             "schedule_problem", "job_card", "harness", "agents", "spend", "handover")
    controls = dict(dict.fromkeys(parts), has_answer_key=False, problems=[{"part": "limits", "sentence": "config/ cannot be read."}])
    assert sent(Controls, controls) == controls


@pytest.mark.parametrize("state", ["never used", "run but not used", "dormant", "alive"])
def test_every_usage_verdict_is_a_state(state: str) -> None:
    assert sent(Usage, {"state": state, "sentence": "Said."})["state"] == state
