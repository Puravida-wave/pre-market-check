"""The moments of the work that goes on in the background: a run of the agents, a recheck and the scheduler, each started and stopped by a
saved person, and a line of the Terminal.

Each morning's App starts tests/stand_in.py in place of the real runner: it leaves on disk what `./pm agent`, `./pm recheck` and
`schedule start` leave, never starts Claude Code and spends nothing. Only the answers of the changes, of GET /scheduler, of the
App's list of processes and of the day's live log while the run of the agents works are kept here. How long a stopped run took is read
off the machine's clock, so what the logs say of it would differ from one capture to the next; the refusals that need nothing running
are the first morning's (capture/morning.py). The Terminal asks the copy's own guard hook, which starts no model, and runs a line it
allows: the engine's `steps`, which prints the same words every time."""
from __future__ import annotations

import json

from deciding_support import run_checks
from premarket.agent import stage as agent_stage
from premarket.schedule import schedule
from server_support import wait_for
from stand_in import StandIn

from capture.desk import ANALYST
from capture.morning import A_PROCESS, AGENTS, AGENTS_STOP, BY, PROCESSES, SCHEDULER_START, SCHEDULER_STOP
from capture.recording import CaptureError, Recording

RECHECK, SCHEDULER, TERMINAL = "/api/recheck", "/api/scheduler", "/api/terminal"
LIVE = f"/api/live?day={BY['day']}"          # the day's live log: read while the run works, so no line says how long a run took
STEPS = "python3 -m premarket steps"      # a line the guard hook allows
# The desk's own schedule, written into the copy's config/ (only the example's is in the repo): checks before the open, then the agents.
SCHEDULE = {"timezone": "UTC", "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri"],
            "jobs": [{"name": "Checks", "at": "06:00", "steps": ["run"]},
                     {"name": "London", "at": "07:00", "steps": ["run", "agent", "cite"]}]}


def began(m: Recording, what: str) -> None:
    """Wait until the day's status says the run began, as `./pm agent` writes it first."""
    if not wait_for(lambda: (agent_stage.read_status(m.case.repo, BY["day"]) or {}).get("reason") == agent_stage.STARTING):
        raise CaptureError(f"The stand-in for {what} never said in the day's status that it began.")


def the_agents_start_and_stop(m: Recording) -> None:
    """The checks ran, then a run of the agents and a recheck, each started by a saved person and stopped as Ctrl+C stops it. The run
    of the agents is then given by its id: stopped, with who stopped it. The day's live log is read while the run works."""
    run_checks(m.case.context)
    started = m.send("agents-started.agents", "POST", AGENTS, BY)
    began(m, "a run of the agents")
    m.get("agents-started.live", LIVE)
    m.send("agents-stopped.agents-stop", "POST", AGENTS_STOP, BY)
    m.get("agents-stopped.process", A_PROCESS % started["process"])
    m.send("recheck-started.recheck", "POST", RECHECK, BY)
    began(m, "a recheck")
    m.send("recheck-stopped.agents-stop", "POST", AGENTS_STOP, BY)


def the_scheduler_starts_and_stops(m: Recording) -> None:
    """The desk's own schedule, the scheduler started for the App's root, shown while it runs, and stopped."""
    (m.case.repo / "config" / "schedule.json").write_text(json.dumps(SCHEDULE), encoding="utf-8")
    m.get("scheduler-ready.scheduler", SCHEDULER)
    m.send("scheduler-started.scheduler-start", "POST", SCHEDULER_START, {"by": ANALYST})
    own = m.case.context.processes.at_work(("scheduler", None))
    lock = schedule.Lock(m.case.repo / "runs" / "schedule.lock")
    if own is None or not wait_for(lambda: (lock.running() or {}).get("pid") == own.pid):
        raise CaptureError("The stand-in for the scheduler never took runs/schedule.lock.")
    m.get("scheduler-started.scheduler", SCHEDULER)
    m.get("scheduler-started.processes", PROCESSES)
    m.send("scheduler-stopped.scheduler-stop", "POST", SCHEDULER_STOP, {"by": ANALYST})
    m.get("scheduler-stopped.processes", PROCESSES)


def a_line_in_the_terminal(m: Recording) -> None:
    """The Terminal's panel before anything was typed, and a line the copy's own guard hook allows, run: the App is started again with
    a runner that asks that hook."""
    m.case.start(StandIn(real_guard=True))
    m.get("terminal-ready.terminal", TERMINAL)
    m.send("line-ran.terminal-line", "POST", TERMINAL, {**BY, "line": STEPS})


# One App of its own: the work in the background changes what the morning and the logs say, and the first morning is told without it.
IN_THE_BACKGROUND = (the_agents_start_and_stop, the_scheduler_starts_and_stops, a_line_in_the_terminal)
