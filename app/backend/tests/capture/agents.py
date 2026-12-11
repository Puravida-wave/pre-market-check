"""What the agents leave behind in a morning of the capture: the findings, the drafts and the number check, made by the helpers the App's
own tests use (deciding_support), and the record of their runs, written by the engine's own recorder at times of the story with the copy's
own guard judging each call. The capture never starts the agent and calls no model."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from deciding_support import morning_to_decide, passed_cite_check, run_checks, write_draft, write_findings
from desk_support import PRACTICE
from premarket.agent import record as agent_record
from premarket.agent.run import read_run_config
from premarket.core.timeutil import iso_z, now_z
from premarket.sdk import Desk
from server_support import wait_for

from capture.recording import CaptureError, Morning, story_moment

DRAFTS = ("Broker.md", "Execution desk.md", "Platform Support.md")      # approved, rejected, left waiting
SESSION = "capture-session"
CLAUDE_CODE = "2.1.300"         # the version Claude Code's start message gives, as the App's own tests say it
COST_USD = 1.25                 # what the run that finished says it cost, as Claude Code's result gives it (`total_cost_usd`)
# What the agents wrote, with marks a page could run if it took text for code: it is shown as text, letter for letter.
DRAFT_WITH_MARKS = "# To Broker\n\nOne line. <img src=x onerror=alert(document.domain)> is text, never a picture.\n"
EXPLAINED_WITH_MARKS = "The broker has not answered yet. <b>This is text</b>, never a bold word."
GUARD_SAID = (0, 2)             # the guard's exit codes: let through, blocked
GUARD_LOG = Path("runs") / ".activity.jsonl"     # where the guard writes one line for each call it judges (.claude/hooks/guard.py)

Call = dict[str, Any]


# ---- what a run of the agents leaves behind ----------------------------------------------------------------------------------------
def command(text: str) -> Call:
    """A shell command, as Claude Code hands it to the guard."""
    return {"tool_name": "Bash", "tool_input": {"command": text}}


def agent_calls(repo: Path, day: str) -> tuple[tuple[Call, bool], ...]:
    """(the call as Claude Code hands it to the guard, whether the guard lets it through), in the order a run makes them: the checks,
    a helper reading a file of the day, an approval the agents may never make, and the number check."""
    read = {"tool_name": "Read", "tool_input": {"file_path": str(repo / "inputs" / day / "alerts_check.csv")},
            "agent_id": "helper-1", "agent_type": "systems-connectivity"}
    return ((command(f"python3 -m premarket run {day}"), True), (read, True),
            (command(f"python3 -m premarket approve {day} {DRAFTS[0]} --by Ana"), False),
            (command(f"python3 -m premarket cite {day}"), True))


def guard_judges(repo: Path, call: Call) -> bool:
    """One call judged by the copy's own guard, as Claude Code asks it in a run nobody watches. The guard writes its own line in the
    copy's log. Returns True when it let the call through."""
    environment = dict(os.environ, CLAUDE_PROJECT_DIR=str(repo), PREMARKET_HEADLESS="1", PREMARKET_ACTIVITY="on",
                       PYTHONDONTWRITEBYTECODE="1")
    done = subprocess.run([sys.executable, str(repo / ".claude" / "hooks" / "guard.py")],
                          input=json.dumps({**call, "cwd": str(repo), "session_id": f"{SESSION}-2"}), cwd=str(repo), env=environment,
                          capture_output=True, text=True, timeout=60, check=False)
    if done.returncode not in GUARD_SAID:
        raise CaptureError(f"The guard stopped with {done.returncode} on {call['tool_name']}: {done.stderr[:300]}")
    return done.returncode == GUARD_SAID[0]


def guard_lines(repo: Path) -> list[dict[str, Any]]:
    """The lines of the copy's guard log, in the order the guard wrote them. [] while the guard has judged nothing."""
    path = repo / GUARD_LOG
    if not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def dated_in_the_run(repo: Path, before: int, moment: datetime) -> None:
    """The guard stamps each line with the clock of this machine (`ts`), while the record of a run is at times of the story: the run's
    calls would fall outside the run they belong to, and GET /agents would say no agent made a call while GET /logs shows them. Every line
    after the first `before`, the ones this run's calls added, is dated `moment` instead, a time inside the run, as a run on the desk's
    own day leaves them; the lines keep the order the calls were made in. Each line is written back as the guard writes one."""
    lines = guard_lines(repo)
    dated = [*lines[:before], *({**line, "ts": iso_z(moment)} for line in lines[before:])]
    (repo / GUARD_LOG).write_text("".join(json.dumps(line, ensure_ascii=False, separators=(",", ":")) + "\n" for line in dated),
                                  encoding="utf-8")


def a_run_begins(case: Morning, day: str, began: datetime, session: str) -> agent_record.Recorder:
    """The engine's own recorder for one run of the agents that began at a time of the story, after Claude Code's start message."""
    run = agent_record.Recorder(case.repo, day, "run", "cli", read_run_config(case.repo), now=began)
    run.feed({"type": "system", "subtype": "init", "session_id": session, "claude_code_version": CLAUDE_CODE})
    return run


def an_attempt_that_failed(case: Morning, day: str, began: datetime) -> None:
    """A run that ended before Claude Code said what it used: its line has no cost and no turns, and a page must not show 0."""
    run = a_run_begins(case, day, began, f"{SESSION}-1")
    run.finish(1, "Claude Code stopped with an error (exit code 1).", now=began + timedelta(minutes=1))


def the_agents_ran(case: Morning, day: str = PRACTICE) -> None:
    """What two runs of the agents leave beside the findings: a first attempt that failed with nothing on its bill, then a run that
    finished, with the guard's line for each of its calls, its line in the agents' log and the day's status. The engine's own
    recorder writes the lines and the status, at times of the story, and the guard's lines are dated inside the run."""
    began = story_moment(day) + timedelta(minutes=1)
    an_attempt_that_failed(case, day, began)
    run = a_run_begins(case, day, began + timedelta(minutes=2), f"{SESSION}-2")
    before = len(guard_lines(case.repo))
    for call, allowed in agent_calls(case.repo, day):
        if guard_judges(case.repo, call) is not allowed:
            raise CaptureError(f"The guard {'blocked' if allowed else 'let through'} a call the capture expected it to "
                               f"{'let through' if allowed else 'block'}: {call['tool_input']}")
    dated_in_the_run(case.repo, before, began + timedelta(minutes=4))
    run.feed({"type": "result", "subtype": "success", "total_cost_usd": COST_USD, "num_turns": 31, "duration_ms": 300000,
              "modelUsage": {run.settings["model"]: {}}})
    run.finish(0, now=began + timedelta(minutes=7))


# ---- the two mornings the agents leave a person ------------------------------------------------------------------------------------
def in_the_next_second() -> None:
    """Wait until the clock shows the next second. What the capture sets up outside the App (a run of the checks, the guard's lines of the
    agents' calls) and what a person then does in the App would otherwise share a second, and the files keep the time to the second: no
    file says which came first, so the timeline could show them in either order from one capture to the next. In the desk's morning the
    two are minutes apart."""
    began = now_z()
    if not wait_for(lambda: now_z() != began, timeout=3.0):
        raise CaptureError("The clock of this machine did not move on in 3 seconds.")


def drafts_to_decide(case: Morning) -> None:
    """The checks ran, the agents' findings pass the number check, there are three drafts, and the agents' two runs are on record."""
    morning_to_decide(case.context, PRACTICE, DRAFTS)
    the_agents_ran(case)
    in_the_next_second()


def an_item_explained_away(case: Morning) -> None:
    """The checks ran, there is one draft, and the agents explained one item away: the number check passed with that explanation."""
    run_checks(case.context, PRACTICE)
    write_findings(case.repo, PRACTICE)
    write_draft(case.repo, DRAFTS[0], DRAFT_WITH_MARKS, PRACTICE)
    item = Desk(case.repo).items(PRACTICE, "missing_evidence")[0]
    passed_cite_check(case.repo, PRACTICE, ({"item_id": item.item_id, "engine_state": item.state, "finding_id": "F-1",
                                             "explanation": EXPLAINED_WITH_MARKS, "citations": []},))
    in_the_next_second()
