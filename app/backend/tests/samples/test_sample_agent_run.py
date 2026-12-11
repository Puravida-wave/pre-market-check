"""SAMPLE 6 of 6: an agent run, with the App's stand-in for the agents. Copy this file to test what the App does around a run of the agents.

Nothing here starts Claude Code or spends anything. The App is given a runner (`StandIn`, tests/stand_in.py) in place of `./pm agent`: a
small program that says in the day's status that it began, as the real run does, and then waits until it is stopped. The fixtures are in
tests/conftest.py:
  * `sandbox` is the App over its own copy of the repo, its runner the stand-in, and the desk's people saved (Ana Ruiz may start a run);
  * a `Desk` (tests/processes_support.py) asks the App as the page does: `ask` is a change by Ana Ruiz about the practice day, `began` waits
    until the run says it began, `status` reads the day's agent status as the runner wrote it, `lines` reads the desk log.
The steps: (1) run the day's checks, because the agents read their evidence; (2) start the agents through the call the page makes;
(3) wait until the stand-in says it began; (4) look at what the App says about the run, and stop it as a person does.

Run only this file (from the repo root):
    cd app/backend && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=.:../.. python3 -m pytest -q -p no:cacheprovider \
        tests/samples/test_sample_agent_run.py
"""
from __future__ import annotations

from deciding_support import ANALYST
from desk_support import PRACTICE, done, refused
from premarket.agent import record as agent_record
from premarket.agent import stage as agent_stage
from processes_support import Desk

AGENTS, STOP = "/api/agents", "/api/agents/stop"
STOPPED = "A person stopped the agent before it finished, so nothing has been looked into yet."


def start_the_agents(desk: Desk) -> dict[str, object]:
    """Steps 1 to 3: the checks of the day, the page's start of the agents, and the wait until the stand-in says it began."""
    desk.run_checks()
    answer = done(desk.ask(AGENTS))
    desk.began()
    return answer


def test_a_saved_person_starts_the_agents_and_the_run_is_at_work_and_on_the_desk_log(sandbox: Desk) -> None:
    answer = start_the_agents(sandbox)
    assert sorted(answer) == ["limits", "ok", "process", "started_at"]
    fleet = sandbox.read(f"{AGENTS}?day={PRACTICE}")
    assert (fleet["running"], fleet["run"]["mode"]) == (True, "run")
    assert [(line["actor"], line["text"]) for line in sandbox.lines()] == [(ANALYST, "started the agents for practice")]


def test_a_second_start_while_the_run_is_at_work_is_refused_and_changes_nothing_but_the_desk_log(sandbox: Desk) -> None:
    start_the_agents(sandbox)
    before = sandbox.tree()
    refused(sandbox.ask(AGENTS), 409, "run_in_progress")
    sandbox.only_the_desk_log_changed(before)


def test_stopping_the_run_ends_it_as_ctrl_c_does_and_the_record_says_a_person_stopped_it(sandbox: Desk) -> None:
    start_the_agents(sandbox)
    assert done(sandbox.ask(STOP)) == {"ok": True}
    status = sandbox.status()
    assert status is not None
    assert (status["state"], status["reason"]) == (agent_stage.UNAVAILABLE, STOPPED)
    assert agent_record.read_records(sandbox.root, PRACTICE)[-1]["outcome"] == "stopped"
