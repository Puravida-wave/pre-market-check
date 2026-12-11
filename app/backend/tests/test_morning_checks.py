"""What a check that ran says, on a copy of each test's own (GET /morning, /evals, /pipeline and /days/{day}/file): a step that ran on a
file with no rows is done and says its check did not pass; a number the findings cannot point at fails the number check by name; findings
written under other settings are out of date, never called wrong; with no number check on record a draft says why approving is closed
before anyone presses, and a press is one blocked line; a run judged at another time lists its files as of that time; and on the record,
as in the sandbox, a file of a day opens only by a path the day's own listing gave.

The checks and the number check are the engine's own commands, run in the copy as the App's own tool runs them; the findings that pass
every rule are the repo's test helpers' (tests/deciding_support.py)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import quote

from deciding_support import (
    ANALYST,
    DRAFT,
    change,
    draft_digest,
    lines_after,
    run_checks,
    save_the_desk,
    what_changed,
    write_draft,
    write_findings,
)
from desk_support import LIMIT, PRACTICE, desk_log, files_of, read, refused
from fastapi.testclient import TestClient
from premarket.days import run as day_run
from premarket.practice import child

from desk.core.context import DeskContext

MORNING, EVALS, PIPELINE = f"/api/morning?day={PRACTICE}", f"/api/evals?day={PRACTICE}", f"/api/pipeline?day={PRACTICE}"
A_FILE = f"/api/days/{PRACTICE}/file?path="
NUMBER_CHECK = 11                       # the step of the number check
NOT_IN_ANY_SOURCE = "987654"            # a number no file of the practice morning holds
NO_CHECK = f"There is no cite check on record. Run `python3 -m premarket cite {PRACTICE}` first."
NOT_GIVEN = ("../agent.json", "../../agent.json", "context/../../agent.json", "/etc/passwd", "./borrow_check.csv", "borrow_check.csv/",
             "BORROW_CHECK.CSV", "context/", "..\\agent.json", "%2e%2e/agent.json", "inputs/practice/borrow_check.csv", "nothing.csv")


def findings_file(context: DeskContext) -> Any:  # noqa: ANN401 - the agents' findings as JSON
    return json.loads((context.root / "runs" / PRACTICE / "findings.json").read_text(encoding="utf-8"))


def write_findings_as(context: DeskContext, findings: object) -> None:
    (context.root / "runs" / PRACTICE / "findings.json").write_text(json.dumps(findings), encoding="utf-8")


def number_checks(client: TestClient) -> list[dict[str, Any]]:
    """The number check as the morning and the evals give it: the two answers that show it."""
    return [read(client, MORNING)["number_check"], read(client, EVALS)["number_check"]]


def step(client: TestClient, number: int) -> dict[str, Any]:
    found: dict[str, Any] = next(row for row in read(client, PIPELINE)["steps"] if row["n"] == number)
    return found


# ---- a check that ran is not a check that passed -------------------------------------------------------------------------------------
def test_a_step_that_ran_on_a_file_with_no_rows_is_done_and_says_its_check_did_not_pass(client: TestClient, context: DeskContext) -> None:
    alerts = context.root / "inputs" / PRACTICE / "alerts_check.csv"
    alerts.write_text(alerts.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    run_checks(context)
    columns = step(client, 3)
    assert columns["status"] == "done"
    assert (columns["validation"]["ok"], columns["validation"]["detail"]) == (False, "alerts_check.csv has no rows.")
    assert [row["rows"] for row in read(client, PIPELINE)["files"] if row["file"] == "alerts_check.csv"] == [0]


def test_a_number_the_findings_cannot_point_at_fails_the_number_check_and_is_named(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    write_findings(context.root)
    findings = findings_file(context)
    findings["findings"][0]["title"] += f" {NOT_IN_ANY_SOURCE}"
    write_findings_as(context, findings)
    child.cli(context, "cite", PRACTICE)
    written = json.loads((context.root / "runs" / PRACTICE / "citation_check.json").read_text(encoding="utf-8"))
    for check in number_checks(client):
        assert (check["status"], check["sentence"]) == ("fail", day_run.citation_outcome(written)[1])      # in the engine's words
        assert check["sentence"].startswith("The citation check failed with 1 problem")
        assert check["failures"] == written["failures"]
        assert [failure["rule"] for failure in check["failures"]] == [6]
        assert NOT_IN_ANY_SOURCE in check["failures"][0]["message"]
    assert step(client, NUMBER_CHECK)["status"] == "failed"
    assert read(client, PIPELINE)["where"] == f"Step {NUMBER_CHECK:d} of 16 failed."


def test_findings_written_under_other_settings_are_out_of_date_and_never_called_wrong(client: TestClient, context: DeskContext) -> None:
    save_the_desk(context.root)
    run_checks(context)
    write_findings(context.root)
    evidence = json.loads((context.root / "runs" / PRACTICE / "evidence.json").read_text(encoding="utf-8"))
    write_findings_as(context, dict(findings_file(context), settings_fingerprint=evidence["settings_fingerprint"]))  # as the agents write
    child.cli(context, "cite", PRACTICE)
    assert [check["status"] for check in number_checks(client)] == ["pass", "pass"]
    assert change(client, context, "PUT", "/api/settings", {"key": LIMIT, "value": 0.85, "by": ANALYST}).status_code == 200
    child.cli(context, "cite", PRACTICE)
    for check in number_checks(client):
        assert (check["status"], check["failures"]) == ("out_of_date", [])
        assert check["sentence"].startswith("The findings are out of date")
        assert "the borrow limit was not set and is now 0.85" in check["sentence"]
        assert "fail" not in check["sentence"].lower()
    cite = step(client, NUMBER_CHECK)
    assert (cite["status"], cite["validation"]["ok"]) == ("out_of_date", True)


# ---- approving waits for the number check --------------------------------------------------------------------------------------------
def test_with_no_number_check_on_record_a_draft_says_why_approving_is_closed_and_a_press_is_one_blocked_line(client: TestClient,
                                                                                                            context: DeskContext) -> None:
    save_the_desk(context.root)
    run_checks(context)
    write_findings(context.root)
    write_draft(context.root)
    assert [(draft["name"], draft["blocked"]) for draft in read(client, MORNING)["decide"]["drafts"]] == [(DRAFT, [NO_CHECK])]
    before, lines = files_of(context.root), len(desk_log(context.root))
    body = {"day": PRACTICE, "draft": DRAFT, "decision": "approved", "by": ANALYST, "sha256": draft_digest(context)}
    assert NO_CHECK in refused(change(client, context, "POST", "/api/drafts/decision", body), 409, "approval_blocked")
    refusals = lines_after(context.root, lines)
    assert [(line["actor"], line["kind"], line["blocked"], line["day"]) for line in refusals] == [(ANALYST, "blocked", True, PRACTICE)]
    assert NO_CHECK in refusals[0]["text"]
    assert what_changed(context.root, before) == []


# ---- every check says what it read ---------------------------------------------------------------------------------------------------
def test_a_run_judged_at_another_time_of_day_lists_every_file_as_of_that_time(client: TestClient, context: DeskContext) -> None:
    run_checks(context, PRACTICE, "14:15")
    files = read(client, PIPELINE)["files"]
    assert len(files) == 22
    assert {row["as_of"] for row in files} == {"14:15"}
    assert read(client, MORNING)["run"]["at"] == "14:15"


def test_on_the_record_too_a_file_of_a_day_opens_only_by_a_path_the_days_own_listing_gave(real_client: TestClient, own_repo: Path) -> None:
    for path in NOT_GIVEN:
        refused(real_client.get(A_FILE + quote(path, safe="")), 404, "file_not_found")
    for name in ("x.html", "x.svg"):           # a page or a picture is never a file of the day, though it lies in the day's folder
        (own_repo / "inputs" / PRACTICE / "context" / name).write_text("<p>x</p>\n", encoding="utf-8")
        refused(real_client.get(A_FILE + quote(f"context/{name}", safe="")), 404, "file_not_found")
    table = read(real_client, A_FILE + "borrow_check.csv")
    assert (table["path"], table["kind"]) == ("borrow_check.csv", "csv")
    assert read(real_client, A_FILE + quote("context/handover.md", safe=""))["kind"] == "text"


# ---- the steps' words ----------------------------------------------------------------------------------------------------------------
def test_a_word_of_workflow_json_changed_shows_on_the_next_read_and_the_page_has_none_of_its_own(client: TestClient,
                                                                                                context: DeskContext) -> None:
    path = context.root / "workflow.json"
    flow = json.loads(path.read_text(encoding="utf-8"))
    cite = next(row for row in flow["steps"] if row["n"] == NUMBER_CHECK)
    assert step(client, NUMBER_CHECK)["dies_without"] == cite["dies_without"]
    cite.update(dies_without="One invented citation, and the desk stops reading the drafts.", production="A second reviewer.")
    path.write_text(json.dumps(flow, indent=2), encoding="utf-8")
    shown = step(client, NUMBER_CHECK)
    assert (shown["dies_without"], shown["production"]) == (cite["dies_without"], cite["production"])
