"""GET /processes and GET /processes/{id} (desk/api/processes.py, desk/views/processes.py, desk/sources/registry.py): every process the App
started since it started, the newest first, at most 50 and never without one that runs, each with who started it, when, the seconds it ran
(the server counts them), where it stands or how it ended in one sentence, and the end of what it printed. Both are reads: no token, no
change, nothing written. The checks' steps, and the tools of the App's own requests, are tests/test_processes_checks.py.

The App's runner is the stand-in (tests/processes_support.py): its guard allows the lines a test names, its lines print what they are told
and end with the code they are told, and its run of the agents never starts Claude Code."""
from __future__ import annotations

import re
import threading
from collections.abc import Iterator
from typing import Any

import pytest
from deciding_support import ANALYST
from desk_support import PRACTICE, done, refused
from processes_support import Desk, desk_of
from server_support import wait_for
from stand_in import StandIn, a_line

from desk.settings import Settings

PROCESSES, TERMINAL, AGENTS, STOP, RESET = "/api/processes", "/api/terminal", "/api/agents", "/api/agents/stop", "/api/sandbox/reset"
OTHER_DAY = "best_case"
SAY, HANG, ENV = a_line("say"), a_line("hang"), a_line("env")
TWELVE, FAILS, TOO_MUCH = f"{SAY} 12 0", f"{SAY} 5 3", f"{SAY} 70000 0"
ALLOWS = StandIn(guard_allows=(TWELVE, FAILS, TOO_MUCH, HANG, ENV))
KEYS = ["id", "kind", "title", "day", "by", "started_at", "ended_at", "seconds", "state", "sentence", "steps", "output_tail", "truncated"]
UTC = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
KEEP = 50


@pytest.fixture
def desk(settings: Settings) -> Iterator[Desk]:
    """The App in sandbox mode, its stand-in guard allowing the lines these tests type."""
    with desk_of(settings, ALLOWS) as opened:
        yield opened


def typed(desk: Desk, line: str, day: str = PRACTICE) -> dict[str, Any]:
    """A line Ana Ruiz types in the Terminal for the day, answered once it ended."""
    answer: dict[str, Any] = done(desk.post(TERMINAL, {"day": day, "line": line, "by": ANALYST}))
    return answer


def listed(desk: Desk, query: str = "") -> list[dict[str, Any]]:
    """The processes GET /processes lists, as they come."""
    shown = desk.read(PROCESSES + query)
    assert shown["problems"] == []
    found: list[dict[str, Any]] = shown["processes"]
    return found


def one(desk: Desk, number: str) -> dict[str, Any]:
    return desk.read(f"{PROCESSES}/{number}")


def agents_started(desk: Desk) -> str:
    """The checks run on the practice morning, then a run of the agents Ana Ruiz starts, once its status says it began: its id."""
    desk.run_checks()
    number: str = done(desk.ask(AGENTS))["process"]
    desk.began()
    return number


# ---- what a process says -------------------------------------------------------------------------------------------------------------
def test_before_anything_started_there_is_nothing_to_list(desk: Desk) -> None:
    assert desk.read(PROCESSES) == {"processes": [], "problems": []}


def test_a_line_of_the_terminal_is_listed_with_who_when_and_how_it_ended(desk: Desk) -> None:
    answer = typed(desk, TWELVE)
    [shown] = listed(desk)
    assert list(shown) == KEYS
    assert (shown["id"], shown["kind"], shown["title"], shown["day"], shown["by"]) == (
        answer["process"], "terminal", f"Terminal: {answer['line']}", PRACTICE, ANALYST)
    assert UTC.fullmatch(shown["started_at"])
    assert UTC.fullmatch(shown["ended_at"])
    assert shown["started_at"] <= shown["ended_at"]
    assert isinstance(shown["seconds"], int)
    assert shown["seconds"] >= 0
    assert (shown["state"], shown["sentence"], shown["steps"]) == ("done", "It ended with exit code 0.", None)
    assert (shown["output_tail"], shown["truncated"]) == (["x" * 12], False)
    detail = one(desk, answer["process"])
    assert list(detail) == [*KEYS, "output"]
    assert detail == dict(shown, output="x" * 12)


def test_a_line_that_ends_with_another_exit_code_failed_and_says_the_code(desk: Desk) -> None:
    number = typed(desk, FAILS)["process"]
    assert [(shown["id"], shown["state"], shown["sentence"]) for shown in listed(desk)] == [
        (number, "failed", "It failed: it ended with exit code 3.")]


def test_the_list_gives_the_last_lines_and_the_detail_the_last_64_kb_each_saying_when_there_was_more(desk: Desk) -> None:
    number = typed(desk, TOO_MUCH)["process"]
    [shown] = listed(desk)
    assert (shown["output_tail"], shown["truncated"]) == (["x" * 64 * 1024], True)
    detail = one(desk, number)
    assert (detail["output"], detail["truncated"]) == ("x" * 64 * 1024, True)


def test_no_process_is_given_the_token_so_none_prints_it(desk: Desk) -> None:
    number = typed(desk, ENV)["process"]
    printed = one(desk, number)["output"]
    assert "PYTHONDONTWRITEBYTECODE=1" in printed          # the line printed its whole environment: the engine's own
    assert desk.app.token not in printed
    assert desk.app.token not in desk.client.get(PROCESSES).text


# ---- how a process ends --------------------------------------------------------------------------------------------------------------
def test_a_run_of_the_agents_runs_until_a_person_stops_it_and_then_says_who(desk: Desk) -> None:
    number = agents_started(desk)
    [shown] = listed(desk)
    assert (shown["id"], shown["kind"], shown["title"], shown["by"]) == (number, "agents", "Run of the agents", ANALYST)
    assert (shown["state"], shown["ended_at"], shown["sentence"]) == ("running", None, "The agents are working on practice.")
    done(desk.ask(STOP))
    shown = one(desk, number)
    assert (shown["state"], shown["sentence"]) == ("stopped", "Ana Ruiz stopped it.")
    assert UTC.fullmatch(shown["ended_at"])


def test_a_line_stopped_at_its_time_limit_says_so(settings: Settings) -> None:
    with desk_of(settings, ALLOWS, line_seconds=0.5) as desk:
        number = typed(desk, HANG)["process"]
        shown = one(desk, number)
    assert (shown["state"], shown["sentence"]) == ("stopped", f"It was stopped at its time limit of {0.5 / 60:g} minutes.")


def test_what_the_app_stops_as_it_stops_says_so(desk: Desk) -> None:
    number = agents_started(desk)
    desk.app.processes.stop_all()
    assert (one(desk, number)["state"], one(desk, number)["sentence"]) == ("stopped", "It was stopped when the App stopped.")


def test_while_a_line_runs_two_reads_at_once_see_it_running(desk: Desk) -> None:
    line = threading.Thread(target=typed, args=(desk, HANG), daemon=True)
    line.start()
    assert wait_for(lambda: desk.app.terminal.at_work(PRACTICE) is not None), "the line never began"
    seen: list[tuple[str, str]] = []

    def read() -> None:
        shown = desk.read(PROCESSES)["processes"][0]
        seen.append((shown["state"], one(desk, shown["id"])["state"]))

    readers = [threading.Thread(target=read, daemon=True) for _ in range(2)]
    for reader in readers:
        reader.start()
    for reader in readers:
        reader.join(30)
    desk.app.processes.stop(("terminal", PRACTICE))
    line.join(30)
    assert seen == [("running", "running")] * 2
    assert not line.is_alive()
    assert listed(desk)[0]["state"] == "stopped"


# ---- the list ------------------------------------------------------------------------------------------------------------------------
def test_the_newest_50_are_kept_and_one_that_runs_never_falls_off(desk: Desk) -> None:
    running = agents_started(desk)
    lines = [typed(desk, TWELVE, OTHER_DAY)["process"] for _ in range(KEEP + 1)]
    kept = [shown["id"] for shown in listed(desk, f"?day={OTHER_DAY}")], [shown["id"] for shown in listed(desk, f"?day={PRACTICE}")]
    assert kept == ([*reversed(lines[2:])], [running])
    assert len(kept[0]) + len(kept[1]) == KEEP
    for gone in lines[:2]:
        assert "50" in refused(desk.client.get(f"{PROCESSES}/{gone}"), 404, "not_found")
    done(desk.ask(STOP))


def test_an_id_the_app_does_not_know_is_not_found(desk: Desk) -> None:
    typed(desk, TWELVE)
    for unknown in ("p0", "p2", "nothing"):
        refused(desk.client.get(f"{PROCESSES}/{unknown}"), 404, "not_found")


def test_a_day_lists_its_own_processes_and_those_of_no_day_and_the_list_outlives_the_copy(desk: Desk) -> None:
    practice, other = typed(desk, TWELVE)["process"], typed(desk, TWELVE, OTHER_DAY)["process"]
    reset = done(desk.post(RESET, {"by": ANALYST}))["process"]
    assert desk.app.opening_day == PRACTICE
    assert [shown["id"] for shown in listed(desk)] == [reset, practice]
    assert [shown["id"] for shown in listed(desk, f"?day={OTHER_DAY}")] == [reset, other]
    assert [shown["id"] for shown in listed(desk, f"?day={PRACTICE}")] == [reset, practice]
    assert (listed(desk)[0]["day"], listed(desk)[0]["title"], listed(desk)[0]["sentence"]) == (
        None, "Make the sandbox again", "The sandbox was made again from the repo.")
    refused(desk.client.get(f"{PROCESSES}?day=no_such_day"), 404, "day_not_found")


def test_reading_the_processes_needs_no_token_and_changes_nothing(desk: Desk) -> None:
    number = typed(desk, TWELVE)["process"]
    before, lines = desk.tree(), len(desk.lines())
    for path in (PROCESSES, f"{PROCESSES}?day={PRACTICE}", f"{PROCESSES}/{number}"):
        assert desk.client.get(path).status_code == 200
    assert (desk.tree(), len(desk.lines())) == (before, lines)
