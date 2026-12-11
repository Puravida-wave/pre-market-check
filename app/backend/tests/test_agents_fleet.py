"""GET /agents (desk/views/agents.py), the parts the fleet diagram of the Agents screen draws: each helper's stream and the checks that go
to it, the judge's votes for each draft and the questions it answers, and the hooks the settings wire around every agent.

Each is read from the file that holds it, never from a sentence: the checks from the engine's own registry (the evidence sheet is the
proof: its checks say which stream each went to), the judge from config/judge.json and evals/rubric.json as premarket/judge/judge.py reads
them,
and the hooks from .claude/settings.json. What cannot be read is null with a sentence in `problems`, never an empty list. The join
(tests/join/) holds what the recordings say of them; tests/test_processes_fleet.py holds the rest of the answer."""
from __future__ import annotations

import json
from typing import Any

import pytest
from desk_support import PRACTICE
from processes_support import Desk
from pydantic import TypeAdapter, ValidationError

from desk.schemas.processes import AgentHook, TeamAgent
from desk.views.agents import WALLS_OF_HOOK
from desk.views.controls import WALLS

PATH = f"/api/agents?day={PRACTICE}"
SYSTEMS, PRICES, RISK, FORECASTS = "systems-connectivity", "prices-positions", "risk-changes", "forecasts-alphas"
HELPERS = (SYSTEMS, PRICES, RISK, FORECASTS)
CHECKS_OF_THE_PRACTICE_DAY = {
    SYSTEMS: ["0", "4", "5", "7", "10", "11"],
    PRICES: ["1", "2", "2b", "3"],
    RISK: ["6", "6b", "8"],
    FORECASTS: ["9", "12", "13", "14", "16"],
}
SHIPPED_HOOKS = [
    {"event": "PreToolUse", "matcher": "*", "file": "guard.py", "timeout": None, "walls": ["hook_wired", "hook_refuses"]},
    {"event": "PostToolUse", "matcher": "Edit|Write|MultiEdit|NotebookEdit", "file": "quality.py", "timeout": 30, "walls": []},
    {"event": "Stop", "matcher": None, "file": "stop.py", "timeout": None, "walls": ["stop_check"]},
    {"event": "Stop", "matcher": None, "file": "quality.py", "timeout": 120, "walls": []},
    {"event": "SubagentStop", "matcher": None, "file": "quality.py", "timeout": 120, "walls": []},
]


def agents(desk: Desk) -> dict[str, dict[str, Any]]:
    return {row["name"]: row for row in desk.read(PATH)["agents"]}


def settings_with(desk: Desk, hooks: object) -> None:
    """The copy's .claude/settings.json with these hooks in place of its own, the rest as it was."""
    path = desk.root / ".claude" / "settings.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "hooks": hooks}), encoding="utf-8")


# ---- the checks of each helper's stream ------------------------------------------------------------------------------------------------
def test_each_helper_has_its_stream_and_the_checks_that_go_to_it_with_their_names(sandbox: Desk) -> None:
    found = agents(sandbox)
    assert {name: [check["id"] for check in found[name]["checks"]] for name in HELPERS} == CHECKS_OF_THE_PRACTICE_DAY
    assert [found[name]["stream"] for name in HELPERS] == list(HELPERS)
    assert found[SYSTEMS]["checks"][0] == {"id": "0", "name": "Trading hours and applicability"}


def test_the_checks_are_those_the_evidence_sheet_sent_to_each_stream(sandbox: Desk) -> None:
    """The checks ran, and the engine wrote each check with the stream it went to; what the answer lists is that, in the sheet's order."""
    sandbox.run_checks()
    sheet = json.loads((sandbox.root / "runs" / PRACTICE / "evidence.json").read_text(encoding="utf-8"))["checks"]
    found = agents(sandbox)
    for name in HELPERS:
        wanted = [{"id": check["check_id"], "name": check["name"]} for check in sheet if check["stream"] == name]
        assert found[name]["checks"] == wanted, name


def test_the_lead_and_the_judge_have_no_stream_and_no_checks_and_a_helper_is_no_judge(sandbox: Desk) -> None:
    found = agents(sandbox)
    for name in ("premarket-run", "judge"):
        assert (found[name]["stream"], found[name]["checks"]) == (None, []), name
    assert [found[name]["judging"] for name in (*HELPERS, "premarket-run")] == [None] * 5


# ---- the judge: its votes and its questions --------------------------------------------------------------------------------------------
def test_the_judge_has_the_votes_of_its_settings_and_the_questions_of_its_rubric_in_their_order(sandbox: Desk) -> None:
    runs = json.loads((sandbox.root / "config" / "judge.json").read_text(encoding="utf-8"))["runs"]
    rubric = json.loads((sandbox.root / "evals" / "rubric.json").read_text(encoding="utf-8"))["criteria"]
    judging = agents(sandbox)["judge"]["judging"]
    assert judging == {"votes": runs, "questions": [{"id": one["id"], "question": one["question"]} for one in rubric]}
    assert (judging["votes"], len(judging["questions"])) == (3, 8)


def test_a_change_of_the_votes_in_the_settings_is_what_the_judge_says_next_time(sandbox: Desk) -> None:
    path = sandbox.root / "config" / "judge.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "runs": 5}), encoding="utf-8")
    assert agents(sandbox)["judge"]["judging"]["votes"] == 5


@pytest.mark.parametrize(("file", "text"), [("config/judge.json", "not json {"), ("evals/rubric.json", '{"version": "1", "criteria": []}')])
def test_judge_settings_or_a_rubric_that_cannot_be_used_are_null_with_a_sentence(sandbox: Desk, file: str, text: str) -> None:
    (sandbox.root / file).write_text(text, encoding="utf-8")
    answer = sandbox.read(PATH)
    assert {row["name"]: row["judging"] for row in answer["agents"]}["judge"] is None
    assert [problem["part"] for problem in answer["problems"]] == ["judging"]
    assert file.rsplit("/", maxsplit=1)[-1] in answer["problems"][0]["sentence"]
    assert len(answer["agents"]) == 6


# ---- the hooks the settings wire -------------------------------------------------------------------------------------------------------
def test_the_hooks_are_those_the_settings_wire_each_with_its_event_its_matcher_its_file_and_its_walls(sandbox: Desk) -> None:
    answer = sandbox.read(PATH)
    assert answer["hooks"] == SHIPPED_HOOKS
    assert answer["problems"] == []


def test_every_wall_a_hook_names_is_a_wall_of_the_controls_and_every_wall_a_hook_holds_is_named_by_one() -> None:
    parts = {part for part, _, _ in WALLS}
    held_by_a_hook = {part for part, _, held_by in WALLS if "hook" in held_by}
    named = {part for walls in WALLS_OF_HOOK.values() for part in walls}
    assert named <= parts
    assert held_by_a_hook <= named


def test_a_command_that_names_no_hook_file_has_no_file_and_a_timeout_that_is_not_a_number_has_none(sandbox: Desk) -> None:
    settings_with(sandbox, {"Stop": [{"hooks": [{"type": "command", "command": "echo done", "timeout": "soon"},
                                                 {"type": "command", "command": "python3 .claude/hooks/stop.py", "timeout": 7}]}]})
    assert sandbox.read(PATH)["hooks"] == [
        {"event": "Stop", "matcher": None, "file": None, "timeout": None, "walls": []},
        {"event": "Stop", "matcher": None, "file": "stop.py", "timeout": 7, "walls": ["stop_check"]}]


def test_settings_with_no_hooks_say_so_with_an_empty_list_and_settings_that_cannot_be_read_say_null_with_a_sentence(sandbox: Desk) -> None:
    settings_with(sandbox, {})
    assert sandbox.read(PATH)["hooks"] == []
    (sandbox.root / ".claude" / "settings.json").write_text("not json {", encoding="utf-8")
    answer = sandbox.read(PATH)
    assert answer["hooks"] is None
    assert [problem["part"] for problem in answer["problems"]] == ["hooks"]
    assert "settings.json" in answer["problems"][0]["sentence"]
    assert len(answer["agents"]) == 6


@pytest.mark.parametrize("hooks", [7, {"Stop": "stop.py"}, {"Stop": [3]}, {"Stop": [{"hooks": "stop.py"}]}, {"Stop": [{"hooks": [4]}]}])
def test_hooks_that_are_not_the_shape_the_settings_have_are_null_with_a_sentence(sandbox: Desk, hooks: object) -> None:
    settings_with(sandbox, hooks)
    answer = sandbox.read(PATH)
    assert answer["hooks"] is None
    assert [problem["part"] for problem in answer["problems"]] == ["hooks"]


def test_the_settings_that_are_gone_are_null_with_a_sentence_never_an_empty_list(sandbox: Desk) -> None:
    (sandbox.root / ".claude" / "settings.json").unlink()
    answer = sandbox.read(PATH)
    assert answer["hooks"] is None
    assert [problem["part"] for problem in answer["problems"]] == ["hooks"]


# ---- the models hold the shapes the contract names ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("change", [{"checks": ["0"]}, {"checks": [{"id": 0, "name": "Trading hours"}]}, {"stream": ["risk-changes"]},
                                    {"judging": {"votes": "3", "questions": []}},
                                    {"judging": {"votes": 3, "questions": ["Is it sourced?"]}}])
def test_a_row_with_a_check_a_vote_or_a_question_that_the_contract_does_not_name_is_refused(change: dict[str, Any]) -> None:
    row = {"name": "judge", "does": "marks", "model": "m", "tools": "none", "role": "judge", "stream": None, "checks": [], "skills": [],
           "judging": None, "state": None, "handed": None, "calls": None, "refused": None, "last": None}
    with pytest.raises(ValidationError):
        TypeAdapter(TeamAgent).validate_python(dict(row, **change))


@pytest.mark.parametrize("change", [{"timeout": "30"}, {"walls": "stop_check"}, {"event": None}, {"file": ["guard.py"]}])
def test_a_hook_with_a_timeout_a_wall_or_an_event_that_is_not_what_the_contract_names_is_refused(change: dict[str, Any]) -> None:
    hook = {"event": "Stop", "matcher": None, "file": "stop.py", "timeout": None, "walls": ["stop_check"]}
    with pytest.raises(ValidationError):
        TypeAdapter(AgentHook).validate_python(dict(hook, **change))
