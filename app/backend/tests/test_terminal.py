"""GET /terminal and POST /terminal (desk/api/terminal.py): one line at a time, judged before it runs by the guard hook's own decision, run
as a list of words with no shell in the App's root, or a question to Claude that the App starts itself with read-only tools. The join
(tests/join/) holds what the capture records of each; each refuses as the contract lists.

The App's runner is the stand-in (tests/processes_support.py): the stand-in guard allows the lines a test names and refuses every other
one, and the stand-in Claude answers a question with a cost and calls no model. One test asks the copy's own guard hook, which runs no
model either."""
from __future__ import annotations

import importlib.util
import json
import re
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest
from deciding_support import ANALYST, STRANGER
from desk_support import PRACTICE, done, not_a_day, refused
from premarket.cli.cli import build_parser
from premarket.launch.commands import NO_CLAUDE
from processes_support import Desk, desk_of
from server_support import wait_for
from stand_in import QUESTION_FILE, STAND_IN, StandIn, a_line
from support import REPO_ROOT

from desk.settings import Settings
from desk.sources import terminal as terminal_source
from desk.views.terminal import ALLOWED

TERMINAL = "/api/terminal"
ENGINE = "python3 -m premarket"
STEPS = "python3 -m premarket steps"
SAY = a_line("say")          # the stand-in prints what it is told to, and ends with the code it is told
HANG = a_line("hang")        # the stand-in waits until it is stopped
KEYS = ["allowed", "claude", "history", "problems"]
RAN = ["exit", "line", "ok", "output", "process", "seconds", "truncated"]      # `process`: its id in GET /processes
ALLOWS = StandIn(guard_allows=(STEPS, f"{SAY} 12 0"))


@pytest.fixture(params=["sandbox", "real"])
def desk(request: pytest.FixtureRequest, settings: Settings, real_settings: Settings) -> Iterator[Desk]:
    """The App in each mode, its stand-in guard allowing `steps` and one line that prints 12 bytes."""
    with desk_of(settings if request.param == "sandbox" else real_settings, ALLOWS) as opened:
        yield opened


def type_line(desk: Desk, line: object, by: str = ANALYST, **more: Any) -> httpx.Response:  # noqa: ANN401 - a body's fields are any JSON
    return desk.post(TERMINAL, {"day": PRACTICE, "line": line, "by": by, **more})


def terminal_lines(desk: Desk) -> list[dict[str, Any]]:
    return [line for line in desk.lines() if line["kind"] in ("command", "terminal")]


def the_guard(root: Path) -> ModuleType:
    """The guard hook of a folder, read from the hook itself: its ALLOWED_SHELL and DAY_COMMANDS are the lines it allows."""
    spec = importlib.util.spec_from_file_location("guard_of_the_copy", root / ".claude" / "hooks" / "guard.py")
    assert spec is not None
    assert spec.loader is not None
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    return guard


def typed_meanwhile(desk: Desk, line: str) -> threading.Thread:
    """Type a line that waits until it is stopped, in a thread of its own, and wait until it is at work."""
    typed = threading.Thread(target=type_line, args=(desk, line), daemon=True)
    typed.start()
    assert wait_for(lambda: desk.app.terminal.at_work(PRACTICE) is not None), "the line never began"
    return typed


def stopped(desk: Desk, typed: threading.Thread) -> None:
    desk.app.processes.stop(("terminal", PRACTICE))
    typed.join(30)
    assert not typed.is_alive()


# ---- the panel ------------------------------------------------------------------------------------------------------------------------
def test_it_lists_the_lines_the_guard_allows_who_may_ask_claude_and_what_was_typed(desk: Desk) -> None:
    shown = desk.read(TERMINAL)
    assert sorted(shown) == KEYS
    guard = the_guard(desk.root)
    lines = [row["line"] for row in shown["allowed"] if not row["line"].startswith("claude ")]
    assert lines
    assert all(row["what"].strip() for row in shown["allowed"])
    assert [line for line in lines if not guard.ALLOWED_SHELL.fullmatch(line.replace("<day>", PRACTICE))] == []
    commands = ("steps", "checks", "usage", "handover", "run", *guard.DAY_COMMANDS, "unittest")
    assert [word for word in commands if not any(f" {word}" in line for line in lines)] == []
    assert sorted(shown["claude"]) == ["available", "max_budget_usd", "model", "sentence"]
    assert re.fullmatch(r"\$\d+\.\d\d", shown["claude"]["max_budget_usd"])       # money is text, as `dollars` writes it
    assert (shown["history"], shown["problems"]) == ([], [])


def test_every_command_of_the_engine_the_guard_allows_is_a_line_of_the_panel() -> None:
    """The panel's lines are the App's own list (desk/views/terminal.py ALLOWED): the hook holds only a pattern, with no words for a
    person, and the App never runs the hook's code to read it. So this holds the two in step from the hook and the engine alone: every
    command of the engine's parser (premarket/cli/cli.py) that the repo's own guard hook allows, alone, with a day or with two, is a line
    of the panel. A command the hook comes to allow fails here until the panel lists it; the test above holds the other way."""
    guard = the_guard(REPO_ROOT)
    commands = re.search(r"\{([\w,-]+)\}", build_parser().format_usage())
    assert commands is not None
    allowed = [command for command in commands.group(1).split(",")
               if any(guard.ALLOWED_SHELL.fullmatch(" ".join((ENGINE, command, *days))) for days in ((), (PRACTICE,), (PRACTICE,) * 2))]
    assert allowed
    listed = {line.split()[len(ENGINE.split())] for line, _ in ALLOWED if line.startswith(f"{ENGINE} ")}
    assert [command for command in allowed if command not in listed] == []


def test_each_line_of_the_engine_says_what_the_engines_own_help_says(monkeypatch: pytest.MonkeyPatch) -> None:
    """The words of each engine line on the panel are the engine's own help of that command (premarket/cli/cli.py, as `python3 -m premarket
    --help` lists it), word for word: the panel never words a command its own way. So `recheck <day>` says what the engine's recheck
    does, the checks run again in code with what changed (premarket/pipeline/diffing.py); it starts no agent. The shortcut `./pm recheck` is
    another command, the one that starts the agent (premarket/launch/commands.py)."""
    monkeypatch.setenv("COLUMNS", "1000")          # argparse wraps its help to the terminal's width: here each help stays on one line
    helped = build_parser().format_help()
    engine_lines = [(line, what) for line, what in ALLOWED if line.startswith(f"{ENGINE} ")]
    assert engine_lines
    command = len(ENGINE.split())
    assert [line for line, what in engine_lines
            if not re.search(rf"^ +{re.escape(line.split()[command])} +{re.escape(what)}$", helped, re.MULTILINE)] == []


# ---- a line ---------------------------------------------------------------------------------------------------------------------------
def test_an_allowed_line_runs_as_words_its_line_first_and_it_is_in_the_history(desk: Desk) -> None:
    answer = done(type_line(desk, f"{SAY} 12 0"))
    assert sorted(answer) == RAN
    assert (answer["ok"], answer["exit"], answer["truncated"], len(answer["output"])) == (True, 0, False, 12)
    said, ended = terminal_lines(desk)
    shown = desk.app.scrub(f"{SAY} 12 0")
    assert (said["kind"], said["actor"], said["day"]) == ("command", ANALYST, PRACTICE)
    assert shown in said["text"]
    assert (ended["kind"], ended["blocked"], ended["exit"]) == ("terminal", False, 0)
    history = desk.read(TERMINAL)["history"]
    assert [(row["by"], row["line"], row["allowed"], row["exit"]) for row in history] == [(ANALYST, shown, True, 0)]
    assert sorted(history[0]) == ["allowed", "at", "by", "exit", "line", "seconds", "sentence"]


def test_a_line_the_guard_refuses_runs_nothing_and_says_the_guards_own_sentence(desk: Desk) -> None:
    before = desk.tree()
    for line in ("python3 -m premarket approve Broker.md --by Ana", f"{STEPS} | cat", f"{STEPS}; touch hacked", f"{STEPS} && ls"):
        assert "only the engine commands may run" in refused(type_line(desk, line), 403, "refused_by_guard"), line
    assert not (desk.root / "hacked").exists()
    assert [line["blocked"] for line in terminal_lines(desk) if line["kind"] == "terminal"] == [True] * 4
    assert [row["allowed"] for row in desk.read(TERMINAL)["history"]] == [False] * 4
    desk.only_the_desk_log_changed(before)


@pytest.mark.parametrize("line", ["", "   ", "x" * 501, 5, None])
def test_an_empty_line_or_one_over_500_characters_is_a_bad_line(desk: Desk, line: object) -> None:
    assert refused(type_line(desk, line), 400, "bad_line").startswith("Type one line of at most 500 characters")
    assert terminal_lines(desk) == []


def test_only_a_saved_person_types_and_never_without_the_token(desk: Desk) -> None:
    refused(type_line(desk, STEPS, by=STRANGER), 403, "person_not_saved")
    refused(desk.post(TERMINAL, {"day": PRACTICE, "line": STEPS}), 400, "name_needed")
    refused(desk.client.post(TERMINAL, json={"day": PRACTICE, "line": STEPS, "by": ANALYST}), 403, "bad_token")
    assert terminal_lines(desk) == []


@pytest.mark.parametrize(("day", "status", "code"), not_a_day())
def test_a_day_that_is_not_one_runs_nothing(desk: Desk, day: str, status: int, code: str) -> None:
    refused(type_line(desk, STEPS, day=day), status, code)
    assert terminal_lines(desk) == []


def test_a_line_the_guard_let_through_is_never_given_to_a_shell(settings: Settings) -> None:
    with desk_of(settings, StandIn(guard_allows=(f"{STEPS}; touch hacked",))) as desk:      # a guard that let a second command through
        answer = done(type_line(desk, f"{STEPS}; touch hacked"))
        assert answer["exit"] != 0                         # `steps;` is no command of the engine, and nothing ran `touch`
        assert not (desk.root / "hacked").exists()


def test_a_line_that_cannot_be_split_into_words_runs_nothing(settings: Settings) -> None:
    with desk_of(settings, StandIn(guard_allows=(f'{STEPS} "open',))) as desk:
        assert refused(type_line(desk, f'{STEPS} "open'), 400, "bad_line").startswith("The line could not be split into words")
        assert terminal_lines(desk)[-1]["blocked"] is True


def test_the_output_keeps_its_last_64_kb_and_says_it_was_cut(settings: Settings) -> None:
    with desk_of(settings, StandIn(guard_allows=(f"{SAY} 70000 3",))) as desk:
        answer = done(type_line(desk, f"{SAY} 70000 3"))
        assert (answer["exit"], answer["truncated"], len(answer["output"].encode("utf-8"))) == (3, True, 64 * 1024)


def test_a_line_over_its_time_limit_is_stopped_and_the_log_says_so(settings: Settings) -> None:
    with desk_of(settings, StandIn(guard_allows=(HANG,)), line_seconds=1.0) as desk:
        answer = done(type_line(desk, HANG))
        assert answer["exit"] != 0
        assert answer["seconds"] < 30
        assert "time limit" in terminal_lines(desk)[-1]["text"]


def test_a_command_that_cannot_be_started_is_503_and_the_log_says_so(settings: Settings) -> None:
    missing = "no-such-program-of-this-machine --help"
    with desk_of(settings, StandIn(guard_allows=(missing,))) as desk:
        message = refused(type_line(desk, missing), 503, "engine_not_started")
        assert message.startswith("The command could not be started on this machine")
        assert [(line["kind"], line["blocked"]) for line in terminal_lines(desk)] == [("command", False), ("terminal", True)]


# ---- one at a time --------------------------------------------------------------------------------------------------------------------
def test_one_line_at_a_time_and_none_while_the_agents_work_on_the_day(settings: Settings) -> None:
    with desk_of(settings, StandIn(guard_allows=(HANG, STEPS))) as desk:
        desk.run_checks()
        done(desk.ask("/api/agents"))
        refused(type_line(desk, STEPS), 409, "run_in_progress")
        done(desk.ask("/api/agents/stop"))
        typed = typed_meanwhile(desk, HANG)
        try:
            message = refused(type_line(desk, STEPS), 409, "run_in_progress")
            assert "A line typed in the Terminal is at work on practice" in message
            for path in ("/api/agents", "/api/recheck"):
                assert "A line typed in the Terminal is at work on practice" in refused(desk.ask(path), 409, "run_in_progress"), path
            assert desk.app.processes.at_work(("agents", PRACTICE)) is None
        finally:
            stopped(desk, typed)


def test_while_a_line_runs_no_lock_is_held_so_the_app_still_answers(settings: Settings) -> None:
    with desk_of(settings, StandIn(guard_allows=(HANG,))) as desk:
        typed = typed_meanwhile(desk, HANG)
        try:
            assert desk.read(TERMINAL)["history"] == []
            refused(desk.ask("/api/agents/stop"), 409, "nothing_running")     # a change: it takes the write lock, so none is held
        finally:
            stopped(desk, typed)
        assert "ended with exit code" in terminal_lines(desk)[-1]["text"]


# ---- a question to Claude -------------------------------------------------------------------------------------------------------------
def test_a_question_is_started_by_the_app_and_never_run_as_typed(settings: Settings) -> None:
    with desk_of(settings, StandIn(answers="The borrow check reads borrow_check.csv.")) as desk:
        answer = done(type_line(desk, 'claude -p "What does the borrow check read?"'))
        assert sorted(answer) == sorted([*RAN, "cost_usd"])
        assert (answer["output"], answer["cost_usd"]) == ("The borrow check reads borrow_check.csv.", "$0.01")
        asked = json.loads((desk.root / "runs" / QUESTION_FILE).read_text(encoding="utf-8"))
        assert asked["question"] == "What does the borrow check read?"
        assert terminal_lines(desk)[-1]["kind"] == "terminal"


def test_a_question_waits_for_the_stage_switch(desk: Desk) -> None:
    (desk.root / "config" / "flags.json").write_text(json.dumps({"agent_enabled": False}), encoding="utf-8")
    refused(type_line(desk, 'claude -p "Why?"'), 409, "agent_off")
    assert desk.read(TERMINAL)["claude"]["available"] is False
    assert not (desk.root / "runs" / QUESTION_FILE).exists()


def test_a_question_waits_for_claude_code_with_the_runners_own_sentence(settings: Settings) -> None:
    with desk_of(settings, StandIn(unavailable_says=NO_CLAUDE)) as desk:
        assert refused(type_line(desk, 'claude -p "Why?"'), 409, "agent_unavailable") == NO_CLAUDE
        assert desk.read(TERMINAL)["claude"]["sentence"] == NO_CLAUDE
        assert not (desk.root / "runs" / QUESTION_FILE).exists()


def test_a_question_without_the_job_cards_limits_runs_nothing(desk: Desk) -> None:
    card = desk.root / "agent.json"
    card.write_text(json.dumps({**json.loads(card.read_text(encoding="utf-8")), "run": "not a block of settings"}), encoding="utf-8")
    assert "agent.json" in refused(type_line(desk, 'claude -p "Why?"'), 409, "unreadable")
    assert desk.read(TERMINAL)["claude"] is None
    assert not (desk.root / "runs" / QUESTION_FILE).exists()


# ---- the guard hook's own decision ----------------------------------------------------------------------------------------------------
def test_the_real_guard_hook_judges_a_line_and_its_own_log_has_it(settings: Settings) -> None:
    with desk_of(settings, StandIn(real_guard=True)) as desk:
        assert "Only a named person approves" in refused(type_line(desk, "python3 -m premarket approve Broker.md --by Ana"), 403,
                                                         "refused_by_guard")
        calls = [json.loads(line) for line in (desk.root / "runs" / ".activity.jsonl").read_text(encoding="utf-8").splitlines()]
        assert [(call["summary"], call["blocked"]) for call in calls if "approve" in call["summary"]] == [
            ("python3 -m premarket approve Broker.md --by Ana", True)]


def test_the_real_guard_hook_lets_an_engine_command_run(settings: Settings) -> None:
    with desk_of(settings, StandIn(real_guard=True)) as desk:
        answer = done(type_line(desk, STEPS))
        assert (answer["line"], answer["exit"]) == (STEPS, 0)
        assert answer["output"]


class SilentGuard(StandIn):
    """The stand-in, but its guard hook never answers."""

    def guard(self, root: Path) -> list[str]:  # noqa: ARG002 - every runner is asked the same way
        return [sys.executable, str(STAND_IN), "hang"]


def test_a_guard_hook_that_does_not_answer_in_time_refuses_the_line_and_says_how_long_it_waited(settings: Settings,
                                                                                             monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(terminal_source, "GUARD_SECONDS", 0.5)
    with desk_of(settings, SilentGuard()) as desk:
        message = refused(type_line(desk, STEPS), 403, "refused_by_guard")
        assert message.startswith("The guard hook could not judge this line (it did not answer in 0.5 seconds)"), message
        assert message.endswith("Nothing ran."), message
        assert [line["blocked"] for line in terminal_lines(desk) if line["kind"] == "terminal"] == [True]
        assert [row["allowed"] for row in desk.read(TERMINAL)["history"]] == [False]
