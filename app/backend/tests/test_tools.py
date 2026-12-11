"""The area `tools` (desk/api/tools.py): the engine's tools a person starts. POST /checks, /tests/score and /tests/path in both modes, and
in the sandbox alone POST /sandbox/saved-run and /sandbox/reset, each run with the desk log's line before the command and a second line
when it did not finish, and each refusal the contract lists.

Every App here starts its processes through the stand-in runner (tests/stand_in.py), so a run of the agents at work on a day is a
process that never starts Claude Code. The checks, the score and the path are the engine's own commands, run for real in the copy."""
from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any
from unittest import mock

import httpx
import pytest
from deciding_support import ANALYST, STRANGER
from desk_support import DESK_LOG, PRACTICE, SAVED_RUN, changed_between, desk_log, done, files_of, not_a_day, refused
from fastapi.testclient import TestClient
from premarket.practice import child
from server_support import copy_of_the_repo
from stand_in import StandIn

from desk.api.decisions import post_draft_decision
from desk.core.context import DeskContext, Options, open_context
from desk.settings import Settings

CHECKS, SCORE, PATH = "/api/checks", "/api/tests/score", "/api/tests/path"
SAVED, RESET = "/api/sandbox/saved-run", "/api/sandbox/reset"
RAN = "ran the checks, steps 1 to 6, for practice"
SCORED = "scored the run of practice against its answer key"
PATH_CHECKED = "checked the path of the agents for practice"
UTC = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
NOT_A_NAME = ({}, {"by": ""}, {"by": "Your name"}, {"by": "NAME"})
Cli = Callable[..., tuple[int, str, str]]


def register(root: Path, name: str, role: str = "aomc_analyst") -> None:
    """Save a person in a repo's config/people.json, as Step 0 does."""
    path = root / "config" / "people.json"
    people = json.loads(path.read_text(encoding="utf-8"))["people"] if path.is_file() else []
    people.append({"name": name, "role": role, "codes": True, "set_at": "2026-11-04T07:45:00Z"})
    path.write_text(json.dumps({"people": people}), encoding="utf-8")


@pytest.fixture(scope="module")
def repo(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The repo of these tests: the workshop's start state, Ana Ruiz saved, and the saved run of the practice morning where `./pm` keeps
    it. Each App copies it again, so nothing a test does reaches it."""
    copied = copy_of_the_repo(tmp_path_factory.mktemp("tools") / "repo")
    shutil.copytree(SAVED_RUN, copied / "docs" / "example-runs" / PRACTICE)
    register(copied, ANALYST)
    return copied


@pytest.fixture
def context(settings: Settings) -> Iterator[DeskContext]:
    """The App's context over a sandbox copy, starting its processes through the stand-in runner, and giving up a reset soon when a request
    still reads the copy."""
    opened = open_context(settings, Options(runner=StandIn(), reset_wait=0.3))
    yield opened
    opened.stop()


def send(client: TestClient, token: str, path: str, body: dict[str, Any] | None = None) -> httpx.Response:
    """A change as the page sends one: the token and JSON. None sends no body at all."""
    if body is None:
        return client.post(path, content=b"", headers={"X-App-Token": token, "Content-Type": "application/json"})
    return client.post(path, json=body, headers={"X-App-Token": token})


def said(root: Path) -> list[tuple[str, str, bool]]:
    return [(line["actor"], line["text"], line["blocked"]) for line in desk_log(root)]


def run_json(root: Path, day: str = PRACTICE) -> dict[str, Any]:
    record: dict[str, Any] = json.loads((root / "runs" / day / "run.json").read_text(encoding="utf-8"))
    return record


def lines_when_the_engine_started(root: Path, seen: list[list[tuple[str, str]]], real: Cli) -> Cli:
    """child.cli, keeping the desk log's lines as they were each time the engine was started."""

    def watched(app: object, *arguments: object, **named: object) -> tuple[int, str, str]:
        seen.append([(line["actor"], line["text"]) for line in desk_log(root)])
        return real(app, *arguments, **named)

    return watched


@pytest.fixture
def ran(client: TestClient, context: DeskContext) -> DeskContext:
    """The checks have run on the practice morning, through the App."""
    done(send(client, context.token, CHECKS, {"day": PRACTICE, "by": ANALYST}))
    return context


@pytest.fixture
def agents_at_work(ran: DeskContext) -> Iterator[DeskContext]:
    """After the checks, a run of the agents this App started works on the practice morning (the stand-in's), once the day's status says
    it began, as a run of the agents says so; stopped when the test ends."""
    key = ("agents", PRACTICE)
    ran.processes.start(key, "run", ANALYST)
    assert ran.processes.settled(key, lambda: ran.source.work.agents_began(PRACTICE) is not None) is None, "the stand-in ended"
    yield ran
    ran.processes.stop(key)


# ---- the checks ----------------------------------------------------------------------------------------------------------------------
def test_a_saved_person_runs_the_six_steps_in_the_copy_and_the_line_comes_first(client: TestClient, context: DeskContext,
                                                                                settings: Settings) -> None:
    seen: list[list[tuple[str, str]]] = []
    with mock.patch.object(child, "cli", lines_when_the_engine_started(context.root, seen, child.cli)):
        answer = done(send(client, context.token, CHECKS, {"day": PRACTICE, "by": ANALYST}))
    record = run_json(context.root)
    assert (answer["ok"], answer["run_id"]) == (True, record["run_id"])
    assert [(line["n"], line["key"]) for line in answer["lines"]] == [(step["n"], step["key"]) for step in record["steps"]]
    assert [line["n"] for line in answer["lines"]] == [1, 2, 3, 4, 5, 6]
    assert all(line["summary"] for line in answer["lines"])
    assert record["clock_utc"] == "07:45"                         # the practice morning's own clock: no time of day was sent
    assert seen == [[(ANALYST, RAN)]]
    line = desk_log(context.root)[-1]
    assert (line["source"], line["kind"], line["day"], line["blocked"]) == ("person", "command", PRACTICE, False)
    assert not (settings.root / "runs" / PRACTICE).exists()


def test_without_a_day_and_at_a_time_of_day_the_copy_judges_the_opening_day_at_it(client: TestClient, context: DeskContext) -> None:
    answer = done(send(client, context.token, CHECKS, {"by": ANALYST, "at": "14:15"}))
    record = run_json(context.root)
    assert (record["scenario"], record["clock_utc"], record["run_id"]) == (PRACTICE, "14:15", answer["run_id"])
    assert said(context.root) == [(ANALYST, RAN + ", every market judged at 14:15", False)]
    assert client.get("/api/morning?day=practice").json()["run"]["at"] == "14:15"


def test_a_time_that_is_not_hh_mm_is_refused_before_anything_runs(client: TestClient, context: DeskContext) -> None:
    refused(send(client, context.token, CHECKS, {"day": PRACTICE, "by": ANALYST, "at": "25:99"}), 400, "bad_at")
    assert not (context.root / "runs" / PRACTICE).exists()


# ---- who may start a tool ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("path", [CHECKS, SCORE, PATH, RESET])
@pytest.mark.parametrize("body", NOT_A_NAME)
def test_without_a_name_nothing_runs(client: TestClient, context: DeskContext, path: str, body: dict[str, str]) -> None:
    before = files_of(context.root)
    refused(send(client, context.token, path, dict(body, day=PRACTICE) if path != RESET else body), 400, "name_needed")
    assert set(changed_between(before, files_of(context.root))) <= {DESK_LOG}


@pytest.mark.parametrize("path", [CHECKS, SCORE, PATH])
def test_a_name_with_a_character_nobody_can_see_is_refused_as_such(client: TestClient, context: DeskContext, path: str) -> None:
    refused(send(client, context.token, path, {"day": PRACTICE, "by": "Ana\u200bRuiz"}), 400, "bad_name_text")


@pytest.mark.parametrize("path", [CHECKS, SCORE, PATH])
def test_a_person_nobody_saved_starts_nothing_and_the_refusal_is_one_blocked_line(client: TestClient, context: DeskContext,
                                                                                  path: str) -> None:
    before = files_of(context.root)
    assert STRANGER in refused(send(client, context.token, path, {"day": PRACTICE, "by": STRANGER}), 403, "person_not_saved")
    assert changed_between(before, files_of(context.root)) == [DESK_LOG]
    assert [(line["blocked"], line["day"]) for line in desk_log(context.root)] == [(True, PRACTICE)]


# ---- a command that does not finish ---------------------------------------------------------------------------------------------------
def failing(_app: object, *_arguments: object, **_named: object) -> tuple[int, str, str]:
    """child.cli for an engine that could not finish, as it says so."""
    return 2, "", "Scenario folder not found"


def test_checks_that_do_not_finish_leave_a_second_line_that_says_so(client: TestClient, context: DeskContext) -> None:
    with mock.patch.object(child, "cli", failing):
        message = refused(send(client, context.token, CHECKS, {"day": PRACTICE, "by": ANALYST}), 409, "run_failed")
    assert "Scenario folder not found" in message
    assert said(context.root) == [(ANALYST, RAN, False), (ANALYST, message, True)]


@pytest.mark.parametrize(("path", "code", "words"), [(SCORE, "score_failed", SCORED), (PATH, "path_failed", PATH_CHECKED)])
def test_a_score_or_path_check_that_does_not_finish_leaves_a_second_line(client: TestClient, ran: DeskContext, path: str, code: str,
                                                                         words: str) -> None:
    before = len(desk_log(ran.root))
    with mock.patch.object(child, "cli", failing):
        message = refused(send(client, ran.token, path, {"day": PRACTICE, "by": ANALYST}), 409, code)
    assert said(ran.root)[before:] == [(ANALYST, words, False), (ANALYST, message, True)]


# ---- one at a time -------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("path", "body"), [(CHECKS, {"by": ANALYST}), (SCORE, {"by": ANALYST}), (PATH, {"by": ANALYST}), (SAVED, {})])
def test_while_a_run_of_the_agents_works_on_the_day_no_tool_starts(client: TestClient, agents_at_work: DeskContext, path: str,
                                                                   body: dict[str, str]) -> None:
    before = files_of(agents_at_work.root)
    message = refused(send(client, agents_at_work.token, path, dict(body, day=PRACTICE)), 409, "run_in_progress")
    assert "Nothing was run." in message
    assert set(changed_between(before, files_of(agents_at_work.root))) <= {DESK_LOG}


def test_while_anything_this_app_started_works_in_the_copy_it_is_not_made_again(client: TestClient, agents_at_work: DeskContext) -> None:
    before = files_of(agents_at_work.root)
    assert "Nothing was reset." in refused(send(client, agents_at_work.token, RESET, {"by": ANALYST}), 409, "run_in_progress")
    assert set(changed_between(before, files_of(agents_at_work.root))) <= {DESK_LOG}
    assert (agents_at_work.root / "runs" / PRACTICE / "run.json").is_file()


# ---- the score and the path ----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("path", [SCORE, PATH])
def test_before_the_checks_ran_there_is_no_run_to_score_or_to_check(client: TestClient, context: DeskContext, path: str) -> None:
    before = files_of(context.root)
    assert PRACTICE in refused(send(client, context.token, path, {"day": PRACTICE, "by": ANALYST}), 409, "no_run")
    assert changed_between(before, files_of(context.root)) == [DESK_LOG]


def test_the_score_says_what_the_command_line_says_and_its_line_comes_first(client: TestClient, ran: DeskContext) -> None:
    seen: list[list[tuple[str, str]]] = []
    with mock.patch.object(child, "cli", lines_when_the_engine_started(ran.root, seen, child.cli)):
        score = done(send(client, ran.token, SCORE, {"day": PRACTICE, "by": ANALYST}))
    assert [lines[-1] for lines in seen] == [(ANALYST, SCORED)]
    assert sorted(score) == ["lines", "ok", "process", "report"]          # `process`: its id in GET /processes
    assert "Scorecard: practice" in score["report"]
    assert score["lines"]
    assert (ran.root / "runs" / PRACTICE / "scorecard.md").is_file()


def test_a_day_with_no_answer_key_has_nothing_to_score_against(client: TestClient, context: DeskContext) -> None:
    days = context.source.days
    day = next(name for name in days.names() if not days.has_answer_key(name))
    done(send(client, context.token, CHECKS, {"day": day, "by": ANALYST}))
    before = files_of(context.root)
    assert day in refused(send(client, context.token, SCORE, {"day": day, "by": ANALYST}), 409, "no_answer_key")
    assert changed_between(before, files_of(context.root)) == [DESK_LOG]


def test_the_path_check_says_what_the_command_line_says(client: TestClient, context: DeskContext) -> None:
    done(send(client, context.token, SAVED, {"day": PRACTICE}))
    path = done(send(client, context.token, PATH, {"day": PRACTICE, "by": ANALYST}))
    assert sorted(path) == ["ok", "passed", "process", "report", "result"]
    assert path["passed"] is False                               # the saved run's one deliberate miss
    assert isinstance(path["result"]["checks"], list)
    assert [(line["actor"], line["kind"], line["text"]) for line in desk_log(context.root)][-1] == (ANALYST, "command", PATH_CHECKED)


# ---- the saved run -------------------------------------------------------------------------------------------------------------------
def test_the_saved_run_needs_no_body_and_is_loaded_and_checked(client: TestClient, context: DeskContext, settings: Settings) -> None:
    loaded = done(send(client, context.token, SAVED))
    assert (loaded["ok"], loaded["cite_passed"], loaded["path_passed"]) == (True, True, False)
    assert "findings.json" in loaded["loaded"]
    assert (context.root / "runs" / PRACTICE / "findings.json").is_file()
    assert not (settings.root / "runs" / PRACTICE).exists()
    assert [(line["kind"], line["day"]) for line in desk_log(context.root)] == [("command", PRACTICE)]


def test_once_a_person_has_decided_the_saved_run_is_refused(client: TestClient, context: DeskContext) -> None:
    done(send(client, context.token, SAVED, {"day": PRACTICE}))
    draft = client.get("/api/morning?day=practice").json()["decide"]["drafts"][0]
    decision = {"day": PRACTICE, "draft": draft["name"], "decision": "rejected", "by": ANALYST, "note": "Try again.",
                "sha256": draft["sha256"]}
    post_draft_decision(context, decision)          # recorded as POST /api/drafts/decision records it, with no request
    assert "Nothing was loaded." in refused(send(client, context.token, SAVED, {"day": PRACTICE}), 409, "saved_run_refused")


def test_a_day_with_no_saved_run_has_none_to_load(client: TestClient, context: DeskContext) -> None:
    refused(send(client, context.token, SAVED, {"day": "best_case"}), 404, "no_saved_run")


@pytest.mark.parametrize("refusal", not_a_day())
@pytest.mark.parametrize("path", [CHECKS, SCORE, PATH, SAVED])
def test_a_day_that_is_not_one_is_refused(client: TestClient, context: DeskContext, path: str, refusal: tuple[str, int, str]) -> None:
    day, status, code = refusal
    refused(send(client, context.token, path, {"day": day, "by": ANALYST}), status, code)


# ---- the reset -----------------------------------------------------------------------------------------------------------------------
def test_a_reset_makes_the_copy_again_and_what_was_decided_goes_with_the_old_one(client: TestClient, ran: DeskContext,
                                                                                settings: Settings) -> None:
    before = client.get("/api/meta").json()["sandbox"]["made_at"]
    given = files_of(settings.root)
    root = ran.root
    answer = done(send(client, ran.token, RESET, {"by": ANALYST}))
    assert answer["ok"] is True
    assert UTC.match(answer["made_at"])
    assert answer["made_at"] >= before
    assert client.get("/api/meta").json()["sandbox"]["made_at"] == answer["made_at"]
    assert ran.root == root
    assert not (root / "runs" / PRACTICE).exists()
    assert client.get("/api/morning?day=practice").json()["morning"]["has_run"] is False
    assert [(line["actor"], line["kind"]) for line in desk_log(root)] == [(ANALYST, "command")]
    assert "made the sandbox again" in desk_log(root)[0]["text"]
    assert changed_between(given, files_of(settings.root)) == []


def test_a_reset_with_no_body_needs_a_name(client: TestClient, context: DeskContext) -> None:
    refused(send(client, context.token, RESET), 400, "name_needed")


def test_a_reset_that_cannot_get_the_copy_in_time_changes_nothing_and_says_so(client: TestClient, ran: DeskContext) -> None:
    before = files_of(ran.root)
    with ran.guard.reading():                                     # a request that is still reading the copy
        message = refused(send(client, ran.token, RESET, {"by": ANALYST}), 409, "day_busy")
    assert "Nothing was reset" in message
    assert changed_between(before, files_of(ran.root)) == [DESK_LOG]
    done(send(client, ran.token, RESET, {"by": ANALYST}))


# ---- real mode -----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("path", [SAVED, RESET])
@pytest.mark.parametrize("body", [{"day": "nowhere"}, {"at": "99:99"}, {"by": ""}, {}, None])
def test_in_real_mode_a_tool_of_the_sandbox_is_refused_before_anything_else(real_client: TestClient, real_settings: Settings, path: str,
                                                                            body: dict[str, str] | None) -> None:
    before = files_of(real_settings.root)
    assert "Nothing was" in refused(send(real_client, real_settings.token, path, body), 403, "sandbox_only")
    assert changed_between(before, files_of(real_settings.root)) == [DESK_LOG]
    assert [(line["kind"], line["blocked"]) for line in desk_log(real_settings.root)] == [("blocked", True)]


@pytest.mark.parametrize("at", ["14:15", "25:99"])
def test_in_real_mode_a_time_of_day_is_for_the_sandbox_alone(real_client: TestClient, real_settings: Settings, at: str) -> None:
    register(real_settings.root, ANALYST)
    before = files_of(real_settings.root)
    refused(send(real_client, real_settings.token, CHECKS, {"day": PRACTICE, "by": ANALYST, "at": at}), 403, "sandbox_only")
    assert changed_between(before, files_of(real_settings.root)) == [DESK_LOG]
    assert not (real_settings.root / "runs" / PRACTICE).exists()
