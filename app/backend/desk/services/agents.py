"""A run of the agents or a recheck that a saved person starts for a day, and the stop of one this App started.

The run is the one `./pm agent <day>` or `./pm recheck <day>` starts (desk/sources/processes.py): the job card's model and
limits, the stage's switch, the guard hook and the stop check are the runner's own. Every check comes first, then the person's line on the
desk log, then the start. The answer comes at once, and the run goes on: the day's status and the agents' log say how it went."""
from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from premarket.core.timeutil import parse_utc
from premarket.practice.common import ApiError

from desk.services.tools import need_free, need_run
from desk.services.who import need_saved
from desk.services.words import RUN_STARTED, RUN_STOPPED
from desk.sources.processes import CannotStartError
from desk.views.agents_run import Working

if TYPE_CHECKING:
    from desk.core.context import DeskApp

ASKED = MappingProxyType({"run": "start the agents", "recheck": "run the recheck"})
NOTHING_HERE = "No run of the agents that this App started works on %s, so there is nothing to stop here. Nothing was changed."
NOT_HERE = ("The run of the agents at work on %s was not started by this App (it was started in a terminal or by the schedule), so it is "
            "stopped where it was started: Ctrl+C in its terminal. Nothing was changed.")
# The day's newest run of the agents or recheck this App started, which ended before the stop was asked: (the day, its end, HH:MM UTC).
ENDED_HERE = MappingProxyType({
    "agents": "The run of the agents on %s had already ended at %s UTC; there was nothing to stop. Nothing was changed.",
    "recheck": "The recheck of %s had already ended at %s UTC; there was nothing to stop. Nothing was changed.",
})


def working_on(app: DeskApp, day: str) -> Working | None:
    """The run of the agents or recheck at work on the day and when it began, or None. A run this App started began when it started it; one
    another program began, when the day's status says it did. None too when that time cannot be had: a run that cannot be dated is not
    shown."""
    mode = app.agent.at_work_on(day)
    if mode is None:
        return None
    own = app.processes.at_work(("agents", day))
    began = own.started_at if own is not None else app.source.work.agents_began(day)
    return Working(mode, began) if began is not None else None


def need_agents_may_start(app: DeskApp, day: str, kind: str) -> None:
    """Refuse what stops a run before it starts: 409 `no_run` before the checks ran, `agent_off` with the switch's own sentence,
    `run_in_progress` while something works on the day, and `agent_unavailable` with the runner's own sentence."""
    need_run(app, day, ASKED[kind])
    stage = app.source.config.agent_stage()
    if not stage["enabled"]:
        raise ApiError(409, "agent_off", stage["reason"])
    need_free(app, day, ASKED[kind])
    problem = app.processes.unavailable()
    if problem:
        raise ApiError(409, "agent_unavailable", problem)


def start_run(app: DeskApp, day: str, body: dict[str, Any], kind: str) -> dict[str, Any]:
    """A saved person starts a run of the agents ("run") or a recheck ("recheck") for a day. The answer of a run carries the job card's
    limits it is held to, and each carries the run's id in the App's list of processes."""
    who = need_saved(app, body)
    need_agents_may_start(app, day, kind)
    limits = app.source.config.run_limits_shown() if kind == "run" else None
    app.store.say(who["name"], "command", RUN_STARTED[kind] % day, scenario=day, starts="agents")
    try:
        started = app.processes.start(("agents", day), kind, who["name"])
    except CannotStartError as problem:
        app.store.add("person", who["name"], "blocked", str(problem), blocked=True, scenario=day)
        raise ApiError(503, "engine_not_started", str(problem)) from problem
    answer = {"ok": True, "started_at": started.started_at}
    return dict(answer, limits=limits, process=started.process) if limits is not None else dict(answer, process=started.process)


def nothing_to_stop(app: DeskApp, day: str) -> str:
    """Why a stop finds nothing of this App's at work on the day: a run another program began, the day's newest run of the agents or
    recheck this App started and when it ended (a run that ended a moment before the press), or none at all."""
    if app.agent.at_work_on(day):
        return NOT_HERE % day
    ended = next((one for one in app.registry.all() if one.opened.kind in ENDED_HERE and one.opened.day == day), None)
    if ended is None or ended.ended_at is None:
        return NOTHING_HERE % day
    return ENDED_HERE[ended.opened.kind] % (day, parse_utc(ended.ended_at).strftime("%H:%M"))


def stop_run(app: DeskApp, day: str, body: dict[str, Any]) -> dict[str, Any]:
    """A saved person stops the run of the agents, or the recheck, this App started for a day, as Ctrl+C stops it, and waits until it is
    gone: the day's status then says what the runner writes for a stopped run."""
    who = need_saved(app, body)
    started = app.processes.at_work(("agents", day))
    if started is None:
        raise ApiError(409, "nothing_running", nothing_to_stop(app, day))
    app.store.say(who["name"], "command", RUN_STOPPED[started.kind] % day, scenario=day)
    app.processes.stop(("agents", day), who["name"])
    return {"ok": True}
