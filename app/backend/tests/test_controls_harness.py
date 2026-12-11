"""The harness as GET /controls shows it, on a copy of each test's own: each of the seven walls has its line, says what holds it and
holds on a fresh copy; a wall that is down says so in the sentence of the check that found it (a deny rule lost, a connector allowed, a
switch that cannot be read, a model that is not pinned) and the other walls still hold; the agents are the lead, each helper and the
judge, each as its brief in .claude/agents/ says it; and the spend is summed from the runs that recorded a cost, in the words of
`python3 -m premarket usage`, a cost nobody recorded being null, never 0.

Each wall is judged by the engine's own checks (premarket/launch/ready.py and premarket/launch/headless.py), which start no model."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from desk_support import PRACTICE, done, read
from fastapi.testclient import TestClient
from logs_support import RUNS, a_run, written
from premarket.practice import child

from desk.core.context import DeskContext

CONTROLS, AGENTS = f"/api/controls?day={PRACTICE}", f"/api/agents?day={PRACTICE}"
WALLS = ("hook_wired", "hook_refuses", "stop_check", "deny_rules", "switch", "models", "connectors")     # in the order the page shows
HELD_BY = {"hook", "rule", "setting", "code"}
APPROVE, CONNECTORS = "Bash(python3 -m premarket approve *)", "mcp__*"
LEAD, HELPERS, JUDGE = "premarket-run", ("systems-connectivity", "prices-positions", "risk-changes", "forecasts-alphas"), "judge"
AGENT_KEYS = ("name", "does", "model", "tools")


def walls(client: TestClient) -> dict[str, dict[str, Any]]:
    """{part: its line} of the harness as GET /controls gives it now."""
    return {wall["part"]: wall for wall in read(client, CONTROLS)["harness"]}


def down(client: TestClient) -> list[str]:
    return [part for part, wall in walls(client).items() if not wall["ok"]]


def deny_no_longer(root: Path, *rules: str) -> None:
    """The copy's .claude/settings.json with these deny rules taken out, as a person who edits it by hand might."""
    path = root / ".claude" / "settings.json"
    settings = json.loads(path.read_text(encoding="utf-8"))
    settings["permissions"]["deny"] = [rule for rule in settings["permissions"]["deny"] if rule not in rules]
    path.write_text(json.dumps(settings, indent=2), encoding="utf-8")


def brief_of(root: Path, name: str) -> dict[str, str]:
    """The front matter of a helper's or the judge's brief in .claude/agents/, line by line: {key: value}."""
    head = (root / ".claude" / "agents" / f"{name}.md").read_text(encoding="utf-8").split("---")[1]
    return dict(line.split(": ", 1) for line in head.strip().splitlines() if ": " in line)


# ---- the walls -----------------------------------------------------------------------------------------------------------------------
def test_every_wall_has_a_line_that_says_what_holds_it_and_on_a_fresh_copy_every_one_holds(client: TestClient) -> None:
    harness = read(client, CONTROLS)["harness"]
    assert [wall["part"] for wall in harness] == list(WALLS)
    for wall in harness:
        assert wall["held_by"], wall["part"]
        assert set(wall["held_by"]) <= HELD_BY, wall["part"]
        assert wall["holds"].endswith("."), wall["part"]
        assert wall["sentence"].endswith("."), wall["part"]
        assert wall["ok"] is True, (wall["part"], wall["sentence"])


def test_a_copy_that_lost_a_deny_rule_names_it_and_says_what_to_put_back(client: TestClient, context: DeskContext) -> None:
    deny_no_longer(context.root, APPROVE)
    rules = walls(client)["deny_rules"]
    assert rules["ok"] is False
    assert APPROVE in rules["sentence"]
    assert "Put the deny rules back" in rules["sentence"]
    assert down(client) == ["deny_rules"]


def test_a_copy_that_allows_a_connector_says_so_and_what_to_put_back(client: TestClient, context: DeskContext) -> None:
    deny_no_longer(context.root, CONNECTORS)
    connectors = walls(client)["connectors"]
    assert connectors["ok"] is False
    assert connectors["sentence"] == (f".claude/settings.json no longer denies {CONNECTORS}, so a connector could be used. "
                                      "Put the deny rule back.")
    assert down(client) == ["connectors"]


def test_a_switch_that_cannot_be_read_and_a_model_that_is_not_pinned_say_so(client: TestClient, context: DeskContext) -> None:
    (context.root / "config" / "flags.json").write_text("not json {", encoding="utf-8")
    card = json.loads((context.root / "agent.json").read_text(encoding="utf-8"))
    card["run"]["model"] = "opus"
    (context.root / "agent.json").write_text(json.dumps(card, indent=2), encoding="utf-8")
    shown = read(client, CONTROLS)
    harness = {wall["part"]: wall for wall in shown["harness"]}
    assert [part for part, wall in harness.items() if not wall["ok"]] == ["switch", "models"]
    assert "config/flags.json cannot be read" in harness["switch"]["sentence"]
    assert shown["agent_stage"] == {"enabled": False, "reason": harness["switch"]["sentence"]}
    assert "`opus`, a short name" in harness["models"]["sentence"]
    assert shown["run_limits"]["model"] == "opus"


# ---- the agents ----------------------------------------------------------------------------------------------------------------------
def test_the_agents_are_the_lead_each_helper_and_the_judge_with_the_briefs_own_tools_and_model(client: TestClient,
                                                                                               context: DeskContext) -> None:
    agents = read(client, CONTROLS)["agents"]
    assert [agent["name"] for agent in agents] == [LEAD, *HELPERS, JUDGE]
    assert agents == [{key: agent[key] for key in AGENT_KEYS} for agent in read(client, AGENTS)["agents"]]
    assert all(agent["does"].strip() for agent in agents)
    for agent in agents[1:-1]:
        brief = brief_of(context.root, agent["name"])
        assert (agent["tools"], agent["model"]) == (brief["tools"], brief["model"]), agent["name"]
        assert agent["model"].startswith("claude-"), agent["name"]
    judge = agents[-1]
    assert (judge["does"], judge["tools"]) == ("marks drafts in the evals only", "none")
    assert judge["model"] == brief_of(context.root, JUDGE)["model"]


# ---- what the runs have cost ---------------------------------------------------------------------------------------------------------
def test_nothing_was_spent_when_no_run_is_on_record_and_no_cost_is_a_zero(client: TestClient, context: DeskContext) -> None:
    spend = read(client, CONTROLS)["spend"]
    assert (spend["runs"], spend["last"], spend["total_usd"]) == (0, None, None)
    assert spend["usage"] == {"state": "never used", "sentence": "Never used: built, but no run on record."}
    code, out, err = child.cli(context, "usage")
    assert code == 0, err or out
    assert "never used: built, but no run on record" in out


def test_the_cost_is_summed_from_the_runs_that_recorded_one_and_the_sentence_counts_the_rest_once(client: TestClient,
                                                                                                  context: DeskContext) -> None:
    written(context.root, RUNS, a_run(started_at="2026-11-04T07:00:00Z", cost_usd=1.25),
            a_run(started_at="2026-11-04T08:00:00Z", cost_usd=None),
            a_run(started_at="2026-11-04T09:00:00Z", finished_at="2026-11-04T09:06:00Z", duration_s=360.0, turns=20, cost_usd=0.5))
    spend = done(client.get(CONTROLS))["spend"]
    assert (spend["runs"], spend["total_usd"]) == (3, "$1.75")
    assert spend["last"] == {"at": "2026-11-04T09:00:00Z", "cost_usd": "$0.50", "turns": 20, "minutes": 6.0, "outcome": "done"}
    assert spend["usage"]["sentence"].count("has no cost on record") == 1
    assert spend["usage"]["sentence"].endswith(" 1 run has no cost on record, so the total leaves it out.")
    code, out, err = child.cli(context, "usage")
    assert code == 0, err or out
    assert spend["usage"]["state"] + ":" in out
