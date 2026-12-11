"""GET /agents: the team of the agent stage (the Chief, the four helpers and the judge, as GET /controls lists them) and what each did in
the day's latest run of the agents or recheck, counted from the guard's log; with the checks that go to each helper's stream, how the judge
marks, and the hooks the settings wire around them. A count that cannot be told is null with a sentence in `problems`, never 0, and the
state that rests on it is null too."""
from __future__ import annotations

from collections.abc import Sequence
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from premarket.agent.run import HELPERS

from desk.sources.agents import JUDGE, LEAD
from desk.sources.logs import runs_shown
from desk.views.agents_calls import what_was_done
from desk.views.agents_run import Run, Working, latest_run
from desk.views.agents_words import NOTHING_RAN, Fleet, sentence_of
from desk.views.pieces import Problems, runs_left_out
from desk.views.timeline import sessions_of

if TYPE_CHECKING:
    from desk.sources import Source

NOT_RUN = "not run"
WAITING = "waiting"
WORKING = "working"
DONE = "done"
STOPPED = "stopped"
NOT_USED = "not used"
MARKED = "marked the drafts of %s"      # what the judge's row says it did last
# The walls of GET /controls (desk/views/controls.py WALLS) that each hook file holds, by its name: the guard hook is asked before the calls
# (and refuses a test call to the web), and the stop check is what stops a run that has findings nobody checked. quality.py holds no wall.
WALLS_OF_HOOK = MappingProxyType({"guard.py": ("hook_wired", "hook_refuses"), "stop.py": ("stop_check",)})


def role_of(name: str) -> str:
    """The lead, the judge, or a helper."""
    return "lead" if name == LEAD else "judge" if name == JUDGE else "helper"


def state_of(run: Run | None, calls: int | None) -> str | None:
    """Where an agent of the run stands: not run when the day has no run; while the run works, working for an agent with a call and waiting
    for one with none; after it ends, stopped for an agent with calls in a run that was stopped, done for one with calls in any other, and
    not used for one with none. None when its calls cannot be told."""
    if run is None:
        return NOT_RUN
    if calls is None:
        return None
    if run.working:
        return WORKING if calls else WAITING
    if not calls:
        return NOT_USED
    return STOPPED if run.outcome == "stopped" else DONE


def judge_mark(source: Source, day: str, problems: Problems) -> tuple[str | None, str | None]:
    """(the judge's state, the time it marked the day's drafts). done with the time `judged_at` of judge.json says, or not run when the day
    has no judge.json. Both are None, with a sentence in `problems`, when judge.json cannot be read or is not a judge's result: as GET
    /evals says of it."""
    document = problems.take("judge", lambda: source.run.judge_result(day))
    if problems.sentence_of("judge") is not None:
        return None, None
    if document is None:
        return NOT_RUN, None
    return DONE, document["judged_at"]


def fleet_of(did: dict[str, dict[str, Any]]) -> Fleet:
    """What the run's sentence counts: whether the Chief made a call, how many helpers did, and the calls and refusals of all."""
    helpers = [did[name] for name in HELPERS]
    calls = did[LEAD]["calls"] + sum(each["calls"] for each in helpers)
    refused = did[LEAD]["refused"] + sum(each["refused"] for each in helpers)
    return Fleet(did[LEAD]["calls"] > 0, sum(1 for each in helpers if each["calls"]), len(HELPERS), calls, refused)


def agent_row(entry: dict[str, str], skills: Sequence[str], checks: list[dict[str, str]], did: dict[str, Any] | None,
              state: str | None) -> dict[str, Any]:
    """The row of the Chief or a helper: what its brief says, the stream and checks of a helper (the Chief has none), and what the guard's
    log says of it in the run (None where it cannot be told). Only a helper has `handed`."""
    name = entry["name"]
    handed = did["handed"] if did is not None and name != LEAD else None
    return {"name": name, "role": role_of(name), "does": entry["does"], "model": entry["model"], "tools": entry["tools"],
            "stream": name if name in HELPERS else None, "checks": checks, "skills": list(skills), "judging": None, "state": state,
            "handed": handed, "calls": did["calls"] if did else None, "refused": did["refused"] if did else None,
            "last": did["last"] if did else None}


def judge_row(entry: dict[str, str], day: str, state: str | None, marked_at: str | None, judging: dict[str, Any] | None) -> dict[str, Any]:
    """The judge's row: never counted, since nothing starts it but a person's `./pm judge`. Its last is the time judge.json says it
    marked; `judging` is how it marks, None when that cannot be read."""
    last = {"at": marked_at, "text": MARKED % day, "blocked": False} if marked_at is not None else None
    return {"name": entry["name"], "role": "judge", "does": entry["does"], "model": entry["model"], "tools": entry["tools"],
            "stream": None, "checks": [], "skills": [], "judging": judging, "state": state, "handed": None, "calls": None, "refused": None,
            "last": last}


def rows_of(source: Source, day: str, run: Run | None, did: dict[str, dict[str, Any]] | None, problems: Problems) -> list[dict[str, Any]]:
    """One row for each of the six, in the order of GET /controls."""
    skills, (marked, marked_at) = source.agents.skills(), judge_mark(source, day, problems)
    checks, judging = source.agents.checks(), problems.take("judging", source.agents.judging)
    rows = []
    for entry in source.agents.all():
        name = entry["name"]
        if name == JUDGE:
            rows.append(judge_row(entry, day, marked, marked_at, judging))
        else:
            mine = did[name] if did is not None else None
            state = state_of(run, mine["calls"] if mine is not None else None)
            rows.append(agent_row(entry, skills[name], checks.get(name, []), mine, state))
    return rows


def hook_rows(source: Source, problems: Problems) -> list[dict[str, Any]] | None:
    """The hooks the settings wire, each with the walls of GET /controls it holds (none for a hook no wall names), or None when the settings
    cannot be read, with the sentence in `problems`."""
    wired = problems.take("hooks", source.agents.hooks)
    return None if wired is None else [{**hook, "walls": list(WALLS_OF_HOOK.get(hook["file"], ()))} for hook in wired]


def agents_answer(source: Source, day: str, working: Working | None) -> dict[str, Any]:
    """The answer for a day. `working` is the run or recheck at work on it now, as the App knows it, or None. The log of the runs and the
    agents' briefs make the whole answer: when one cannot be read the seam says UnreadableError and the answer is refused."""
    problems = Problems()
    runs = source.logs.agent_tail()
    records = runs_shown(runs, day)
    if runs.damaged:
        problems.add("run", runs_left_out(runs))
    run = latest_run(records, working)
    did, why = what_was_done(source, day, run, sessions_of(records), problems) if run is not None else (None, "")
    fleet = fleet_of(did) if did is not None else None
    sentence = NOTHING_RAN if run is None else sentence_of(run.mode, run.working, run.outcome, fleet, why)
    return {"day": day, "sentence": sentence, "running": working is not None, "run": run.shown() if run is not None else None,
            "agents": rows_of(source, day, run, did, problems), "hooks": hook_rows(source, problems), "problems": problems.list()}
