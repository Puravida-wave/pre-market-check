"""The processes of the App's own requests in GET /processes (desk/services/tools.py `tracked`, desk/sources/registry.py): the checks, the
score, the path check, the saved run and the reset, each listed from the moment it begins, after its line is on the desk log, to its answer
(done) or its refusal (failed, with the refusal's own sentence), and each answer carries its id as `process`. The checks' steps 1 to 6
tick while POST /checks still runs: `premarket run` prints each step's line the moment the step is done (premarket/pipeline/steps.py
`run_steps`
`done`), and the App hears each line as it is printed (premarket/practice/child.py `cli` `heard`).

The checks, the score and the path check are the engine's own commands, run for real in the copy. The rest of the list is
tests/test_processes_list.py."""
from __future__ import annotations

import threading
from typing import Any
from unittest import mock

import httpx
import pytest
from deciding_support import ANALYST
from desk_support import PRACTICE, done, refused
from premarket.practice import child
from premarket.practice.common import ApiError
from processes_support import Desk

PROCESSES, CHECKS, SCORE, PATH = "/api/processes", "/api/checks", "/api/tests/score", "/api/tests/path"
SAVED, RESET = "/api/sandbox/saved-run", "/api/sandbox/reset"
NAMES = ["Start", "Market clocks", "Read the data", "Run the checks", "Give each item an outcome", "Set each status"]   # workflow.json


@pytest.fixture
def desk(sandbox: Desk) -> Desk:
    """The App in the sandbox alone (conftest.py `sandbox`), not in both modes: the engine's commands run for real in its copy."""
    return sandbox


def one(desk: Desk, number: str) -> dict[str, Any]:
    return desk.read(f"{PROCESSES}/{number}")


def steps_of(shown: dict[str, Any]) -> list[tuple[int, str, str, str | None]]:
    return [(step["n"], step["name"], step["state"], step["summary"]) for step in shown["steps"]]


def failing(_app: object, *_arguments: object, **_named: object) -> tuple[int, str, str]:
    """child.cli for an engine that could not finish, as it says so."""
    return 2, "", "Scenario folder not found"


# ---- the checks ----------------------------------------------------------------------------------------------------------------------
def test_the_steps_tick_while_the_checks_run_and_two_reads_meanwhile_see_them(desk: Desk) -> None:
    reached, go_on, answers = threading.Event(), threading.Event(), []
    real = desk.app.registry.step_done

    def step_done(number: str, n: int, summary: str, line: int | None = None) -> None:
        """The registry's own, holding the request once step 3 is done until the test has read the list."""
        real(number, n, summary, line)
        if n == 3 and not reached.is_set():
            reached.set()
            go_on.wait(60)

    with mock.patch.object(desk.app.registry, "step_done", step_done):
        checks = threading.Thread(target=lambda: answers.append(desk.ask(CHECKS)), daemon=True)
        checks.start()
        assert reached.wait(60), "the checks never got to step 3"
        meanwhile = desk.read(PROCESSES)["processes"][0], one(desk, desk.read(PROCESSES)["processes"][0]["id"])
        go_on.set()
        checks.join(60)
    answer = done(answers[0])
    for shown in meanwhile:
        assert (shown["id"], shown["kind"], shown["state"], shown["ended_at"]) == (answer["process"], "checks", "running", None)
        assert shown["sentence"] == "Step 4 of 6 is running: Run the checks."
        assert [(n, name, state) for n, name, state, _ in steps_of(shown)] == [
            (n, name, "done" if n <= 3 else "running" if n == 4 else "waiting") for n, name in enumerate(NAMES, start=1)]
        assert [summary for *_, summary in steps_of(shown)] == [line["summary"] for line in answer["lines"][:3]] + [None] * 3
    ended = one(desk, answer["process"])
    assert (ended["state"], ended["sentence"]) == ("done", "The checks ran, steps 1 to 6.")
    assert steps_of(ended) == [(line["n"], name, "done", line["summary"]) for line, name in zip(answer["lines"], NAMES, strict=True)]


def test_the_checks_output_is_the_engines_own_and_the_list_gives_its_last_20_lines(desk: Desk) -> None:
    answer = done(desk.ask(CHECKS))
    shown = one(desk, answer["process"])
    printed = shown["output"].splitlines()
    assert [line for line in printed if line[:2] in {f"{n} " for n in range(1, 7)}][:6] == [
        f"{line['n']:d} {line['key']:<10}{line['summary']}" for line in answer["lines"]]
    assert "Pre-market checks: practice" in shown["output"]
    assert (shown["output_tail"], shown["truncated"]) == (printed[-20:], False)        # the detail: all of it, under 64 KB
    [listed] = desk.read(PROCESSES)["processes"]
    assert (listed["output_tail"], listed["truncated"]) == (printed[-20:], True)       # the list: more than its last 20 lines
    assert (listed["title"], listed["day"], listed["by"]) == ("Run the checks", PRACTICE, ANALYST)


def test_checks_that_do_not_finish_failed_with_the_refusals_own_sentence(desk: Desk) -> None:
    with mock.patch.object(child, "cli", failing):
        message = refused(desk.ask(CHECKS), 409, "run_failed")
    [shown] = desk.read(PROCESSES)["processes"]
    assert (shown["kind"], shown["state"], shown["sentence"]) == ("checks", "failed", message)
    assert [state for _, _, state, _ in steps_of(shown)] == ["failed"] + ["waiting"] * 5


def test_checks_refused_before_they_begin_are_no_process(desk: Desk) -> None:
    refused(desk.ask(CHECKS, at="25:99"), 400, "bad_at")
    refused(desk.ask(CHECKS, by="Nobody Saved"), 403, "person_not_saved")
    assert desk.read(PROCESSES)["processes"] == []


# ---- the other tools ------------------------------------------------------------------------------------------------------------------
def test_a_score_is_listed_done_with_the_scorecard_as_its_output(desk: Desk) -> None:
    done(desk.ask(CHECKS))
    answer = done(desk.ask(SCORE))
    shown = one(desk, answer["process"])
    assert (shown["kind"], shown["title"], shown["day"], shown["by"], shown["steps"]) == ("score", "Score the run", PRACTICE, ANALYST, None)
    assert (shown["state"], shown["sentence"]) == ("done", "The run was scored against its answer key.")
    assert shown["output"].splitlines() == answer["report"].splitlines()


def test_a_path_check_that_cannot_run_is_listed_failed_with_the_refusal(desk: Desk) -> None:
    done(desk.ask(CHECKS))
    message = refused(desk.ask(PATH), 409, "path_failed")
    shown = desk.read(PROCESSES)["processes"][0]
    assert (shown["kind"], shown["title"], shown["state"], shown["sentence"]) == ("path", "Check the path", "failed", message)


def test_a_saved_run_takes_no_name_and_one_that_is_not_there_is_listed_failed(desk: Desk) -> None:
    message = refused(desk.post(SAVED, {"day": PRACTICE}), 404, "no_saved_run")
    [shown] = desk.read(PROCESSES)["processes"]
    assert (shown["kind"], shown["title"], shown["by"], shown["state"], shown["sentence"]) == (
        "saved_run", "Load the saved run", None, "failed", message)


def test_a_reset_is_listed_with_no_day_and_its_answer_names_it(desk: Desk) -> None:
    answer = done(desk.post(RESET, {"by": ANALYST}))
    assert list(answer) == ["ok", "made_at", "process"]
    shown = one(desk, answer["process"])
    assert (shown["kind"], shown["day"], shown["by"], shown["state"]) == ("reset", None, ANALYST, "done")


def test_the_line_is_on_the_desk_log_before_the_process_begins(desk: Desk) -> None:
    seen, real = [], desk.app.registry.hold

    def opened(*arguments: Any, **named: Any) -> str:  # noqa: ANN401 - the registry's own arguments, passed on
        seen.append([line["text"] for line in desk.lines()])
        return real(*arguments, **named)

    with mock.patch.object(desk.app.registry, "hold", opened):
        done(desk.ask(CHECKS))
    assert seen == [["ran the checks, steps 1 to 6, for practice"]]


# ---- the engine's lines as they come (premarket/practice/child.py) ---------------------------------------------------------------------
def test_each_line_the_engine_prints_is_heard_as_it_comes_and_the_answer_is_unchanged(desk: Desk) -> None:
    heard: list[str] = []
    code, printed, complained = child.cli(desk.app, "steps", heard=heard.append)
    assert (code, complained) == (0, "")
    assert heard == printed.splitlines()
    assert child.cli(desk.app, "steps") == (code, printed, complained)


def test_an_engine_that_runs_past_its_time_is_stopped_while_it_is_heard(desk: Desk) -> None:
    with mock.patch.object(child, "ENGINE_TIMEOUT", 0.001), pytest.raises(ApiError) as stopped:
        child.cli(desk.app, "run", PRACTICE, heard=lambda _line: None)
    assert stopped.value.code == "engine_timeout"


def test_an_answer_of_a_tool_is_json_with_its_process_last(desk: Desk) -> None:
    answer: httpx.Response = desk.ask(CHECKS)
    assert list(done(answer)) == ["ok", "run_id", "lines", "process"]
