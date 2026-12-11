"""The parts of GET /controls, on a copy of each test's own: the answer has exactly its parts and on a fresh copy none is null; the alert
levels, the owners, the locked actions and the job card are the engine's views (premarket/core/controls.py) of the files as they are now; a
job card changed shows on the next read; a limit set through PUT /settings writes the file exactly as `python3 -m premarket set` writes
it on a second copy, and its line on the desk log is stamped with the moment it was set; the schedule says when it is only the example;
a job card that is not JSON is a null part whose sentence names agent.json; and the handover says whether it is written and when."""
from __future__ import annotations

import json
import os
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import support
from deciding_support import ANALYST, change, lines_after
from desk_support import LIMIT, PRACTICE, UTC_STAMP, desk_log, done, read
from fastapi.testclient import TestClient
from premarket.core.controls import LOCKED, alert_levels_of, job_card_of, owners_of
from premarket.core.timeutil import iso_z, now_z

from desk.core.context import DeskContext
from desk.settings import Settings

CONTROLS, LOGS = f"/api/controls?day={PRACTICE}", f"/api/logs?day={PRACTICE}"
PARTS = sorted(("agent_stage", "agents", "alert_levels", "blocking", "handover", "harness", "has_answer_key", "job_card", "limits",
                "locked_actions", "owners", "people", "problems", "roles", "run_limits", "schedule", "schedule_problem", "spend"))
SHOWN_OF_THE_CARD = ("owner", "deputy", "ready_by", "if_late")
WHY = "the room's number"
HANDOVER = "runs/handover.md"
WRITTEN_AT = datetime(2026, 11, 4, 7, 45, tzinfo=UTC)


def json_file(path: Path) -> Any:  # noqa: ANN401 - a file of the copy as JSON
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def set_the_limit(client: TestClient, context: DeskContext) -> dict[str, Any]:
    """The borrow limit set to 0.85 by Ana Ruiz, with her reason, as the page sends it: the setting as the answer gives it."""
    shown: dict[str, Any] = done(change(client, context, "PUT", "/api/settings", {"key": LIMIT, "value": 0.85, "by": ANALYST, "why": WHY}))
    return shown


def without_its_time(text: str) -> str:
    return UTC_STAMP.sub("<the time it was set>", text)


# ---- the parts -----------------------------------------------------------------------------------------------------------------------
def test_the_answer_has_exactly_its_parts_and_on_a_fresh_copy_none_is_null_and_nothing_is_wrong(client: TestClient) -> None:
    shown = read(client, CONTROLS)
    assert sorted(shown) == PARTS
    assert [part for part in PARTS if shown[part] is None] == ["schedule_problem"]
    assert shown["problems"] == []


def test_the_alert_levels_the_owners_the_locked_actions_and_the_card_are_the_engines_views_of_the_files_as_they_are_now(
        client: TestClient, context: DeskContext) -> None:
    config, card_file = context.root / "config", context.root / "agent.json"
    thresholds, routing, card = json_file(config / "thresholds.json"), json_file(config / "routing.json"), json_file(card_file)
    thresholds["alerts"]["red_levels"] = ["Critical", "Warning"]
    routing["routes"]["default"]["owner"] = "Senior Execution"
    card.update(owner="Ana Ruiz", deputy_owner="Ola Trader", job=dict(card.get("job") or {}, ready_by="07:30", if_late="Checks by hand."))
    for path, value in ((config / "thresholds.json", thresholds), (config / "routing.json", routing), (card_file, card)):
        write_json(path, value)
    shown = read(client, CONTROLS)
    assert shown["alert_levels"] == alert_levels_of(config) == ["Critical", "Warning"]
    assert shown["owners"] == owners_of(config)
    assert {"route": "default", "owner": "Senior Execution"} in shown["owners"]
    assert shown["locked_actions"] == [dict(entry) for entry in LOCKED]
    engines = job_card_of(json_file(card_file))
    assert shown["job_card"] == {key: engines[key] for key in SHOWN_OF_THE_CARD}
    assert shown["job_card"] == {"owner": "Ana Ruiz", "deputy": "Ola Trader", "ready_by": "07:30", "if_late": "Checks by hand."}


def test_a_job_card_changed_shows_in_the_limits_of_a_run_on_the_next_read(client: TestClient, context: DeskContext) -> None:
    first = read(client, CONTROLS)["run_limits"]
    card = json_file(context.root / "agent.json")
    card["run"].update(max_turns=60, max_minutes=20, max_budget_usd=3)
    write_json(context.root / "agent.json", card)
    shown = read(client, CONTROLS)
    assert shown["run_limits"] == {"model": first["model"], "max_turns": 60, "max_minutes": 20, "max_budget_usd": "$3.00"}
    assert shown["run_limits"] != first
    assert shown["spend"]["budget_per_run_usd"] == "$3.00"


def test_a_job_card_that_is_not_json_is_null_with_a_sentence_that_names_agent_json_and_never_a_traceback(client: TestClient,
                                                                                                         context: DeskContext) -> None:
    (context.root / "agent.json").write_text("not json {", encoding="utf-8")
    answer = client.get(CONTROLS)
    shown = done(answer)
    assert (shown["job_card"], shown["run_limits"]) == (None, None)
    sentences = {problem["part"]: problem["sentence"] for problem in shown["problems"]}
    assert "agent.json" in sentences["job_card"]
    assert "agent.json" in sentences["run_limits"]
    assert "Traceback" not in answer.text
    assert [part for part in ("limits", "owners", "harness") if shown[part] is None] == []      # what the card does not hold is shown


# ---- a limit -------------------------------------------------------------------------------------------------------------------------
def test_a_limit_set_writes_the_settings_file_exactly_as_premarket_set_does_on_a_second_copy(client: TestClient, context: DeskContext,
                                                                                            settings: Settings, tmp_path: Path) -> None:
    second = tmp_path / "second" / "config"
    shutil.copytree(settings.root / "config", second)
    shown = set_the_limit(client, context)
    code, said = support.run_cli("set", LIMIT, "0.85", "--by", ANALYST, "--why", WHY, "--config", str(second / "thresholds.json"))
    assert code == 0, said
    by_the_app = (context.root / "config" / "thresholds.json").read_text(encoding="utf-8")
    assert without_its_time(by_the_app) == without_its_time((second / "thresholds.json").read_text(encoding="utf-8"))
    assert f"Set by {ANALYST} at {shown['set_at']}. Why: {WHY}" in json.dumps(json.loads(by_the_app))
    assert by_the_app != (settings.root / "config" / "thresholds.json").read_text(encoding="utf-8")


def test_a_limit_set_is_one_line_on_the_desk_log_stamped_with_the_moment_it_was_set(client: TestClient, context: DeskContext) -> None:
    lines, before = len(desk_log(context.root)), now_z()
    shown = set_the_limit(client, context)
    after = now_z()
    added = lines_after(context.root, lines)
    assert [(line["actor"], line["kind"], line["blocked"]) for line in added] == [(ANALYST, "decision", False)]
    assert re.fullmatch(UTC_STAMP, added[0]["ts"]), added[0]["ts"]
    assert before <= added[0]["ts"] <= shown["set_at"] <= after


# ---- the schedule and the handover ---------------------------------------------------------------------------------------------------
def test_the_schedule_says_when_it_is_only_the_example_and_when_it_is_the_one_in_force(client: TestClient, context: DeskContext) -> None:
    assert [read(client, CONTROLS)["schedule"]["is_example"], read(client, LOGS)["schedule"]["is_example"]] == [True, True]
    shutil.copyfile(context.root / "config" / "schedule.example.json", context.root / "config" / "schedule.json")
    shown = read(client, CONTROLS)
    assert (shown["schedule"]["is_example"], shown["schedule_problem"]) == (False, None)
    assert read(client, LOGS)["schedule"]["is_example"] is False
    assert [job["name"] for job in shown["schedule"]["jobs"]] == [job["name"] for job in read(client, LOGS)["schedule"]["jobs"]]


def test_the_handover_is_written_or_it_is_not_and_when_it_is_its_time_is_the_files_own_in_utc(client: TestClient,
                                                                                              context: DeskContext) -> None:
    assert read(client, CONTROLS)["handover"] == {"written": False, "at": None, "path": HANDOVER}
    path = context.root / HANDOVER
    path.parent.mkdir(exist_ok=True)
    path.write_text("# Handover\n", encoding="utf-8")
    os.utime(path, (WRITTEN_AT.timestamp(), WRITTEN_AT.timestamp()))
    assert read(client, CONTROLS)["handover"] == {"written": True, "at": iso_z(WRITTEN_AT), "path": HANDOVER}
