"""The morning as the engine says it (GET /morning, /pipeline, /board and /days/{day}/file): what the App shows of a day's run is what the
engine's data SDK (`Desk.morning` of premarket/sdk.py) and `./pm export <day> --json` say of the same run, key for key; every item is
there and counted by code; every file the run read is listed as run.json lists it, with the fingerprint of the file itself; a blank stays
missing evidence on every screen; and the steps are the workshop app's own (Practice's GET /runs/<day>, premarket/practice/runs.py) with the
words of workflow.json beside each.

The checks run once for each day, as the App's own tool runs them, on an App of this module's own over a sandbox copy of the shared repo
(the pattern of tests/test_board.py): every test here only reads what those runs left. No run of the agents is on record on these days, so
the morning and the export are equal whole; the cost of a run of the agents is the one place they differ, and
tests/test_morning.py::test_the_cost_of_a_run_of_the_agents_is_the_text_logs_gives_or_null_never_a_number holds it."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any, NamedTuple

import pytest
from deciding_support import run_checks
from desk_support import PORT, PRACTICE, client_of, done
from fastapi.testclient import TestClient
from premarket.core.states import ALL_STATES
from premarket.practice import child, runs
from premarket.practice.app import App as Practice
from premarket.sdk import Desk

from desk.core.context import DeskContext, open_context
from desk.main import create_app
from desk.settings import SANDBOX, Settings

RAN = (PRACTICE, "best_case", "worst_case")       # the days whose checks run here, each at its own time
NOT_RUN = "sample_day"                             # a day whose checks never run here
STEP_WORDS = ("block", "plain", "production", "dies_without")     # what workflow.json says of a step, beside the row the run gives it
BLOCK_KEYS = ("id", "name", "steps", "message")
OF_CODE = 6                                        # steps 1 to 6 are code's: the checks
BORROW, UBS, APPROVED = "borrow_check.csv", "3:UBS", "BorrowUtilisationStats.ApprovedBorrowDollars"


class Shown(NamedTuple):
    """What the App answered of a day, and what the engine says of the same run."""

    morning: dict[str, Any]           # GET /morning
    pipeline: dict[str, Any]          # GET /pipeline
    board: dict[str, Any] | None      # GET /board, None for a day whose checks have not run
    borrow: dict[str, Any]            # GET /days/<day>/file?path=borrow_check.csv
    sdk: dict[str, Any]               # Desk.morning, as plain values
    export: dict[str, Any]            # ./pm export <day> --json
    steps: list[dict[str, Any]]       # the steps of Practice's GET /runs/<day>
    record: dict[str, Any] | None     # run.json, None for a day whose checks have not run


ByDay = dict[str, Shown]


def as_shown(client: TestClient, context: DeskContext, day: str) -> Shown:
    """Every answer of a day and the engine's word on it, taken at one moment."""
    root = context.root
    code, out, err = child.cli(context, "export", day, "--json")
    assert code == 0, err or out
    record = root / "runs" / day / "run.json"
    return Shown(done(client.get(f"/api/morning?day={day}")), done(client.get(f"/api/pipeline?day={day}")),
                 done(client.get(f"/api/board?day={day}")) if day in RAN else None, done(client.get(f"/api/days/{day}/file?path={BORROW}")),
                 json.loads(json.dumps(asdict(Desk(root).morning(day)))), json.loads(out), runs.run_state(Practice(root), day)["steps"],
                 json.loads(record.read_text(encoding="utf-8")) if record.is_file() else None)


@pytest.fixture(scope="module")
def days(repo: Path) -> ByDay:
    """What each day shows once its checks have run, on an App of this module's own: the checks run once a day."""
    settings = Settings(root=repo, mode=SANDBOX, port=PORT)
    opened = open_context(settings)
    try:
        with client_of(create_app(settings, opened)) as client:
            for day in RAN:
                run_checks(opened, day)
            return {day: as_shown(client, opened, day) for day in (*RAN, NOT_RUN)}
    finally:
        opened.stop()


# ---- the morning is the engine's -----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("day", [*RAN, NOT_RUN])
def test_the_morning_is_what_the_data_sdk_and_the_export_say_on_every_day(days: ByDay, day: str) -> None:
    shown = days[day]
    assert shown.morning["morning"] == shown.sdk
    assert shown.morning["morning"] == shown.export
    assert (shown.morning["morning"]["day"], shown.morning["morning"]["has_run"]) == (day, day in RAN)
    assert shown.morning["morning"]["agent_runs"] == []         # so nothing here is the one place the two may differ


@pytest.mark.parametrize("day", RAN)
def test_the_counts_by_state_are_the_sdks_and_every_item_is_there(days: ByDay, day: str) -> None:
    shown = days[day]
    items = shown.morning["morning"]["items"]
    ids = [item["item_id"] for item in items]
    assert shown.morning["morning"]["item_counts"] == dict(Counter(item["state"] for item in items)) == shown.sdk["item_counts"]
    assert ids == [item["item_id"] for item in shown.sdk["items"]]
    assert len(set(ids)) == len(ids) > 0
    assert set(shown.morning["morning"]["item_counts"]) <= set(ALL_STATES)
    assert f"{len(items):d} items, each in exactly one state" in shown.pipeline["steps"][4]["validation"]["detail"]


# ---- what the run read ---------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("day", RAN)
def test_the_files_the_run_read_are_run_jsons_inputs_with_the_fingerprint_of_each_file_and_the_runs_clock(days: ByDay, repo: Path,
                                                                                                          day: str) -> None:
    shown = days[day]
    assert shown.record is not None
    inputs, files = shown.record["inputs"], shown.pipeline["files"]
    assert len(files) == len(inputs) == 22
    for row, entry in zip(files, inputs, strict=True):
        assert row == {"file": entry["file"], "rows": entry["rows"], "fingerprint": entry["sha256"], "read_as": "snapshot",
                       "as_of": shown.record["clock_utc"]}
        assert row["fingerprint"] == hashlib.sha256((repo / "inputs" / day / row["file"]).read_bytes()).hexdigest()[:12], row["file"]
    assert shown.record["clock_utc"] == shown.morning["run"]["at"]


def test_ubs_has_not_answered_and_that_is_missing_evidence_everywhere_never_zero(days: ByDay) -> None:
    shown = days[PRACTICE]
    item = next(item for item in shown.morning["morning"]["items"] if item["item_id"] == UBS)
    assert (item["state"], item["sources"]) == ("missing_evidence", [{"file": BORROW, "line": 5}])
    assert "empty" in item["observed"]
    row = next(row for row in shown.borrow["rows"] if row["line"] == 5)
    assert (row["cells"][0], row["cells"][shown.borrow["header"].index(APPROVED)]) == ("UBS", "")
    assert shown.board is not None
    assert [(line["state"], line["item_id"]) for line in shown.board["borrow"] if line["bank"] == "UBS"] == [("missing_evidence", UBS)]
    assert shown.morning["morning"]["item_counts"]["missing_evidence"] >= 1


# ---- the steps -----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("day", [*RAN, NOT_RUN])
def test_the_steps_are_the_workshop_apps_own_with_the_words_of_workflow_json_beside_them(days: ByDay, day: str) -> None:
    shown = days[day]
    assert [{key: value for key, value in step.items() if key not in STEP_WORDS} for step in shown.pipeline["steps"]] == shown.steps
    assert len(shown.steps) == 16


def test_every_step_has_its_block_its_plain_words_and_what_dies_without_it_as_workflow_json_says(days: ByDay, repo: Path) -> None:
    flow = json.loads((repo / "workflow.json").read_text(encoding="utf-8"))
    pipeline = days[PRACTICE].pipeline
    words = {step["n"]: step for step in flow["steps"]}
    assert [step["n"] for step in pipeline["steps"]] == [step["n"] for step in flow["steps"]]
    for step in pipeline["steps"]:
        assert {key: step[key] for key in STEP_WORDS} == {key: words[step["n"]][key] for key in STEP_WORDS}, step["n"]
        assert [key for key in STEP_WORDS[1:] if not step[key].strip()] == [], step["n"]
    assert pipeline["blocks"] == [{key: block[key] for key in BLOCK_KEYS} for block in flow["blocks"]]
    for block in pipeline["blocks"]:
        assert block["steps"] == [step["n"] for step in pipeline["steps"] if step["block"] == block["id"]], block["id"]


@pytest.mark.parametrize("day", RAN)
def test_each_step_of_code_says_the_check_made_on_it_and_whether_it_passed_and_a_step_not_run_says_nothing_passed(days: ByDay,
                                                                                                                 day: str) -> None:
    steps = days[day].pipeline["steps"]
    for step in steps[:OF_CODE]:
        assert step["status"] == "done", step["n"]
        assert sorted(step["validation"]) == ["check", "detail", "ok"], step["n"]
        assert isinstance(step["validation"]["ok"], bool), step["n"]
        assert [key for key in ("check", "detail") if not step["validation"][key].strip()] == [], step["n"]
    assert [step["n"] for step in steps[OF_CODE:] if "validation" in step] == []       # none ran, so none says it passed
    if day == PRACTICE:
        assert [step["n"] for step in steps[:OF_CODE] if not step["validation"]["ok"]] == []
