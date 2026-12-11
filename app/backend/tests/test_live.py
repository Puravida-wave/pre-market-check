"""GET /api/live (desk/api/live.py, desk/views/live.py): one running log of the day, oldest first, from every source at once: what each
process the App started prints, the checks' steps as each starts and is done, the agents' own words and how their run ended, the guard's
calls and the stop check, the desk log, and when each process started and how it ended. Beside it, what still runs. A line of the
guard's log or the desk log names the row of GET /logs it is (`ref`). A read: no token, nothing written. The cursor, what was missed and
the refusals are tests/test_live_cursor.py.

The App's runner is the stand-in (tests/stand_in.py): its run of the agents prints the stream a test gives it as `./pm agent` prints it,
through the engine's own lines, and never starts Claude Code."""
from __future__ import annotations

import os
import re
from collections.abc import Iterator
from typing import Any

import pytest
from deciding_support import ANALYST
from desk_support import PRACTICE, done
from live_support import called, live, stopped, told
from processes_support import Desk, desk_of
from server_support import wait_for
from stand_in import FINISHES, StandIn, a_line

from desk.settings import Settings
from desk.sources.registry import Opened

AGENTS, TERMINAL, CHECKS = "/api/agents", "/api/terminal", "/api/checks"
TWELVE = f"{a_line('say')} 12 0"
READ = "inputs/practice/borrow_check.csv"
STREAM = ({"type": "assistant", "message": {"content": [{"type": "text", "text": "I read the borrow check."},
                                                        {"type": "tool_use", "name": "Read", "input": {"file_path": READ}}]}},
          {"type": "result", "subtype": "success", "is_error": False, "duration_ms": 1500, "num_turns": 3, "total_cost_usd": 0.0123})
KEYS = ["day", "cursor", "running", "lines", "missed", "problems"]
LINE_KEYS = ["id", "at", "process", "source", "who", "text", "tone", "ref"]
RUNNING_KEYS = ["process", "kind", "title", "by", "started_at", "seconds", "step", "sentence", "can_stop"]
UTC = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")
ENDED = re.compile(r"Run of the agents: done in \d+ s\. It ended with exit code 0\.")


@pytest.fixture
def desk(settings: Settings) -> Iterator[Desk]:
    """The App in sandbox mode, its stand-in guard allowing one line, its stand-in run of the agents printing STREAM."""
    with desk_of(settings, StandIn(guard_allows=(TWELVE,), stream=STREAM)) as opened:
        yield opened


def agents_started(desk: Desk) -> str:
    """The checks run, then the agents Ana Ruiz starts, once the run said in the day's status that it began: its id."""
    desk.run_checks()
    number: str = done(desk.ask(AGENTS))["process"]
    desk.began()
    return number


def finished(desk: Desk) -> None:
    """End the stand-in run as a run that finished, and wait until the App holds it as done."""
    started = desk.app.processes.at_work(("agents", PRACTICE))
    assert started is not None
    os.kill(started.pid, FINISHES)
    assert wait_for(lambda: desk.app.processes.at_work(("agents", PRACTICE)) is None)


def the_calls_of_a_run(desk: Desk) -> None:
    """What the guard and the stop check write while the run works, in session s1, and a call of another day in another session."""
    called(desk.root, "Read", {"file_path": READ}, "s1")
    called(desk.root, "Agent", {"subagent_type": "prices-positions", "description": "the prices"}, "s1")
    called(desk.root, "Bash", {"command": "curl example.com"}, "s1", agent_type="prices-positions", blocked=True,
           reason="Blocked by the guard hook: no web.")
    called(desk.root, "Read", {"file_path": "inputs/best_case/borrow_check.csv"}, "s2")
    stopped(desk.root, "s1")


def test_before_anything_ran_the_day_has_no_line_and_nothing_runs(desk: Desk) -> None:
    answer = live(desk)
    assert list(answer) == KEYS
    assert (answer["day"], answer["running"], answer["lines"], answer["missed"], answer["problems"]) == (PRACTICE, [], [], 0, [])
    assert isinstance(answer["cursor"], str)


def test_a_run_of_the_agents_at_work_says_its_words_and_its_calls_through_the_guard(desk: Desk) -> None:
    number = agents_started(desk)
    assert wait_for(lambda: told(live(desk), "agent"))
    the_calls_of_a_run(desk)
    answer = live(desk)
    assert all(list(line) == LINE_KEYS for line in answer["lines"])
    assert all(UTC.fullmatch(line["at"]) for line in answer["lines"])
    assert told(answer, "desk") == [("desk", ANALYST, f"started the agents for {PRACTICE}", "info")]
    assert told(answer, "agent") == [("agent", None, "I read the borrow check.", "info")]
    assert told(answer, "guard", "hook") == [
        ("guard", "premarket-run", f"read {READ}", "info"),
        ("guard", "premarket-run", "handed work to prices-positions", "info"),
        ("guard", "prices-positions", "was blocked from running curl example.com. Blocked by the guard hook: no web.", "blocked"),
        ("hook", "stop check", "let the run end", "info")]
    assert [line for line in answer["lines"] if line["source"] in ("guard", "hook", "desk") and line["process"] is not None] == []
    assert told(answer, "output") == []          # the run's own line of its call is left out: the guard's line has it
    assert next(line["text"] for line in answer["lines"] if line["process"] == number) == f"Run of the agents: started by {ANALYST}."


def test_a_run_of_the_agents_that_finished_says_how_it_ended_then_ends(desk: Desk) -> None:
    number = agents_started(desk)
    finished(desk)
    ran = [line for line in live(desk)["lines"] if line["process"] == number]
    assert [(line["source"], line["who"], line["tone"]) for line in ran] == [
        ("process", ANALYST, "info"), ("agent", None, "info"), ("agent", None, "done"), ("process", None, "done")]
    assert ran[2]["text"] == "The agent finished (2 s, 3 turns, cost $0.01)."
    assert ENDED.fullmatch(ran[-1]["text"])


def test_a_line_of_the_guard_or_the_desk_names_the_row_of_the_days_log_it_is_and_no_other_line_does(desk: Desk) -> None:
    agents_started(desk)
    the_calls_of_a_run(desk)
    desk.app.log.add("person", ANALYST, "role", "chose a role")           # about no day: the day's log has no row of it
    lines = live(desk)["lines"]
    rows = {row["ref"]: row for row in desk.read(f"/api/logs?day={PRACTICE}")["timeline"] if row["ref"] is not None}
    joined = [(line, rows[line["ref"]]) for line in lines if line["ref"] in rows]
    assert [(line["source"], line["text"]) for line, _ in joined] == [("desk", f"started the agents for {PRACTICE}"),
                                                                       ("guard", f"read {READ}")]
    assert all((line["at"], line["text"]) == (row["at"], row["text"]) for line, row in joined)
    assert {line["source"] for line in lines if line["ref"] is not None} == {"guard", "hook", "desk"}
    assert all(line["ref"] == line["id"] for line in lines if line["ref"] is not None)
    assert next(line for line in lines if line["text"] == "chose a role")["ref"] is None


def test_every_line_has_its_own_id_and_the_same_one_on_every_read(desk: Desk) -> None:
    agents_started(desk)
    the_calls_of_a_run(desk)
    finished(desk)
    first, again = live(desk), live(desk)
    ids = [line["id"] for line in first["lines"]]
    assert len(ids) == len(set(ids))
    assert ids == [line["id"] for line in again["lines"]]


def test_a_line_of_the_terminal_shows_what_it_printed_between_its_start_and_its_end(desk: Desk) -> None:
    answer = done(desk.post(TERMINAL, {"day": PRACTICE, "line": TWELVE, "by": ANALYST}))      # its line as the answers say it
    ran = [(line["source"], line["text"], line["tone"]) for line in live(desk)["lines"] if line["process"] == answer["process"]]
    assert ran[:2] == [("process", f"Terminal: {answer['line']}: started by {ANALYST}.", "info"), ("output", "x" * 12, "info")]
    assert re.fullmatch(r"Terminal: .*: done in \d+ s\. It ended with exit code 0\.", ran[2][1])
    assert (len(ran), ran[2][0], ran[2][2]) == (3, "process", "done")


def test_the_checks_say_each_step_as_it_starts_and_as_it_is_done_and_its_printed_line_once(desk: Desk) -> None:
    number = done(desk.ask(CHECKS))["process"]
    shown = done(desk.client.get(f"/api/processes/{number}"))
    ran = [line for line in live(desk)["lines"] if line["process"] == number]
    steps = [(line["text"], line["tone"]) for line in ran if line["source"] == "step"]
    expected = []
    for step in shown["steps"]:
        expected += [(f"Step {step['n']} of 6, {step['name']}: started.", "info"), (f"Step {step['n']} of 6, {step['name']}: "
                                                                                     f"{step['summary']}", "done")]
    assert steps == expected
    printed = [line["text"] for line in ran if line["source"] == "output"]
    assert not [text for text in printed if any(text.endswith(step["summary"]) for step in shown["steps"])]
    assert (ran[0]["source"], ran[0]["tone"]) == ("process", "info")
    assert (ran[-1]["source"], ran[-1]["tone"]) == ("process", "done")


def test_what_runs_is_beside_the_lines_with_its_step_and_whether_a_person_can_stop_it(desk: Desk) -> None:
    number = agents_started(desk)
    checks = desk.app.registry.hold(Opened("checks", PRACTICE, ANALYST, steps=("Read the sources", "Judge every item")))
    desk.app.registry.step_done(checks, 1, "22 files read")
    running = live(desk)["running"]
    assert [list(each) for each in running] == [RUNNING_KEYS, RUNNING_KEYS]
    assert [(each["process"], each["kind"], each["title"], each["by"], each["step"], each["sentence"], each["can_stop"])
            for each in running] == [
        (checks, "checks", "Run the checks", ANALYST, {"number": 2, "of": 2, "name": "Judge every item"},
         "Step 2 of 2 is running: Judge every item.", False),
        (number, "agents", "Run of the agents", ANALYST, None, f"The agents are working on {PRACTICE}.", True)]
    assert all(UTC.fullmatch(each["started_at"]) and isinstance(each["seconds"], int) for each in running)
    desk.app.registry.answered(checks)
    assert [each["process"] for each in live(desk)["running"]] == [number]


def test_a_process_of_another_day_is_not_in_the_days_log_and_the_scheduler_of_no_day_is(desk: Desk) -> None:
    other = desk.app.registry.hold(Opened("terminal", "best_case", ANALYST, "a line"))
    desk.app.registry.printed(other, "of another day")
    none = desk.app.registry.hold(Opened("scheduler", None, ANALYST))
    answer = live(desk)
    assert {line["process"] for line in answer["lines"]} == {none}
    assert [each["process"] for each in answer["running"]] == [none]


def test_what_the_app_wrote_in_the_desk_log_and_heard_of_a_process_keep_their_order_in_one_second(desk: Desk) -> None:
    held = desk.app.registry.hold(Opened("score", PRACTICE, ANALYST))
    desk.app.log.add("person", ANALYST, "note", "wrote while it ran", scenario=PRACTICE)
    desk.app.registry.answered(held)
    desk.app.log.add("person", ANALYST, "note", "wrote once it ended", scenario=PRACTICE)
    lines = live(desk)["lines"]
    assert [(line["source"], line["process"]) for line in lines] == [("process", held), ("desk", None), ("process", held), ("desk", None)]
    assert [line["text"] for line in lines if line["source"] == "desk"] == ["wrote while it ran", "wrote once it ended"]


def test_a_blank_line_a_process_printed_is_no_line_of_the_log_and_the_lines_after_it_keep_their_ids(desk: Desk) -> None:
    held = desk.app.registry.hold(Opened("terminal", PRACTICE, ANALYST, "a line"))
    for text in ("first", "", "   ", "second"):
        desk.app.registry.printed(held, text)
    printed = [(line["id"], line["text"]) for line in live(desk)["lines"] if line["source"] == "output"]
    assert printed == [(f"{held}.o1", "first"), (f"{held}.o2", "second")]


def answered(lines: list[dict[str, Any]], process: str) -> list[str]:
    """The texts of the lines of one process."""
    return [line["text"] for line in lines if line["process"] == process]


def test_a_failed_and_a_stopped_process_say_how_they_ended_and_who_stopped_it(desk: Desk) -> None:
    failed = desk.app.registry.hold(Opened("score", PRACTICE, ANALYST))
    desk.app.registry.refused(failed, "There is no answer key for practice.")
    number = agents_started(desk)
    done(desk.ask("/api/agents/stop"))
    lines = live(desk)["lines"]
    assert re.fullmatch(r"Score the run: failed after \d+ s\. There is no answer key for practice\.", answered(lines, failed)[-1])
    end = [line for line in lines if line["process"] == number][-1]
    assert (end["source"], end["who"], end["tone"]) == ("process", ANALYST, "info")
    assert re.fullmatch(rf"Run of the agents: stopped after \d+ s\. {ANALYST} stopped it\.", end["text"])
