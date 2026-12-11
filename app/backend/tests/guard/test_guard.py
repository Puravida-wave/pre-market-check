"""The agent's wall (gate 10): the desk App is a person's tool, and the agent can never start it, in any spelling. The App's spellings
are held beside the engine's own (`python3 -m premarket dashboard|start`, `./pm`), which start it too.

Two walls, as for every command only a person runs. The guard hook (.claude/hooks/guard.py) refuses the command and says so, also in a run
nobody watches and to a helper. And every copy of the settings denies it by name: Claude Code treats a hook that cannot start as a hook
that said nothing, and the deny rule is the wall then. The settings allow `python3 -m premarket *` as a whole, so `dashboard` and `start`
(which start the App as a process of its own, decision D2) must be denied by name, in both spellings of python and through ./pm.

A command of several parts joined by `&&` is denied when one of its parts is, as Claude Code reads it. The hook and the settings are the
owner's to edit: until both name the App's spellings, the App's cases here fail, and that is this gate holding."""
from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest
import support
from guard_support import bash_rule_matches, decide

from desk.main import create_app

COPIES = (".claude/settings.json", "workshop/start/.claude/settings.json")
BLOCKED = 2                     # the hook's exit code for a call it refuses
SAID = "Blocked by the guard hook"

# Every way the desk App is started: the module, the console script (app/backend's pyproject.toml), and the module with the folder it lives
# in named first, each bare and with the options a person gives it; and uvicorn on the App's factory.
THE_APP = ("python3 -m desk", "python -m desk", "desk", "PYTHONPATH=app/backend python3 -m desk", "cd app/backend && python3 -m desk")
OPTIONS = ("", " --real", " --day practice --port 8811 --no-open")
UVICORN = ("uvicorn desk.main:create_app --factory", "uvicorn desk.main:create_app --factory --port 8811",
           "python3 -m uvicorn desk.main:create_app --factory", "python -m uvicorn desk.main:create_app --factory --port 8811")
WAYS_TO_START_THE_APP = (*(f"{way}{options}" for way in THE_APP for options in OPTIONS), *UVICORN)
# The engine's verbs that start the App as a process of its own (D2), through the engine and through ./pm.
THE_ENGINES_VERBS = ("dashboard", "dashboard --real", "dashboard --day practice --port 8801 --no-open", "start", "start --real",
                     "start --no-open")
WAYS_TO_START_IT_THROUGH_THE_ENGINE = tuple(f"{engine}{words}" for engine in ("python3 -m premarket ", "python -m premarket ", "./pm ")
                                            for words in THE_ENGINES_VERBS)


def bash_rules(name: str, kind: str) -> list[str]:
    permissions = json.loads((support.REPO_ROOT / name).read_text(encoding="utf-8"))["permissions"]
    return [rule for rule in permissions[kind] if rule.startswith("Bash(")]


def denied(rules: list[str], typed: str) -> bool:
    """True when a deny rule matches the command, or one of the parts it joins with `&&`."""
    return any(bash_rule_matches(rule, part) for rule in rules for part in (typed, *(one.strip() for one in typed.split("&&"))))


# ---- the hook --------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("typed", WAYS_TO_START_THE_APP + WAYS_TO_START_IT_THROUGH_THE_ENGINE)
def test_the_guard_hook_refuses_every_way_of_starting_the_app(typed: str) -> None:
    code, message = decide("Bash", command=typed)
    assert code == BLOCKED, typed
    assert SAID in message, message


@pytest.mark.parametrize("how", [{"headless": True}, {"helper": True}], ids=["nobody-watches", "a-helper"])
@pytest.mark.parametrize("typed", ["python3 -m desk --real", "python3 -m premarket dashboard --real"])
def test_the_guard_hook_refuses_it_in_a_run_that_nobody_watches_and_to_a_helper(typed: str, how: dict[str, bool]) -> None:
    assert decide("Bash", command=typed, **how)[0] == BLOCKED


# ---- the settings ----------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", COPIES)
def test_every_copy_of_the_settings_denies_every_way_of_starting_the_app(name: str) -> None:
    deny = bash_rules(name, "deny")
    let_through = [typed for typed in WAYS_TO_START_THE_APP if not denied(deny, typed)]
    assert let_through == [], f"{name} lets through:\n" + "\n".join(let_through)


@pytest.mark.parametrize("name", COPIES)
def test_every_copy_of_the_settings_denies_the_engines_verbs_by_name_in_both_spellings_of_python_and_through_pm(name: str) -> None:
    deny = bash_rules(name, "deny")
    let_through = [typed for typed in WAYS_TO_START_IT_THROUGH_THE_ENGINE if not denied(deny, typed)]
    assert let_through == [], f"{name} lets through:\n" + "\n".join(let_through)


def test_the_deny_rule_is_needed_because_the_settings_allow_the_engine_as_a_whole() -> None:
    # If this stops being true the deny rule is only a second lock. While it is true, the deny rule is the only one.
    allow = bash_rules(COPIES[0], "allow")
    assert any(bash_rule_matches(rule, "python3 -m premarket dashboard") for rule in allow)


def test_a_command_is_denied_when_one_of_the_parts_it_joins_is() -> None:
    assert denied(["Bash(python3 -m desk *)"], "cd app/backend && python3 -m desk --real")
    assert denied(["Bash(python3 -m desk *)"], "python3 -m desk")
    assert not denied(["Bash(python3 -m desk *)"], "cd app/backend && python3 -m deskmate")


# ---- what it denies is there -------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("command", ["dashboard", "start"])
def test_the_engines_verbs_it_denies_are_commands_that_exist(command: str) -> None:
    assert support.run_cli(command, "--help")[0] == 0, command


def test_the_app_it_denies_is_a_command_that_exists() -> None:
    env = {**os.environ, "PYTHONPATH": str(support.REPO_ROOT / "app" / "backend"), "PYTHONDONTWRITEBYTECODE": "1"}
    ran = subprocess.run([sys.executable, "-m", "desk", "--help"], cwd=support.REPO_ROOT, env=env, capture_output=True, text=True,
                         timeout=60, check=False)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.startswith("usage: desk "), ran.stdout


def test_the_apps_factory_it_denies_is_there() -> None:
    assert callable(create_app)
