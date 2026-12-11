"""What the App starts for a person, and stops: a run of the agents or a recheck for a day, and the scheduler; what the agents did in
the day's latest run; and every process the App started since it started. GET /agents, POST /agents, /agents/stop and /recheck; GET
/scheduler, POST /scheduler/start and /scheduler/stop; GET /processes and /processes/{id}.

A GET is a read (the copy held; a file that cannot be read is 409 `unreadable`); a change is `changing` (the write lock and the day's one
writer, every check first, then the person's line on the desk log, then the start; one blocked line for a refusal). Each change takes its
body as `body: ChangeBody`: the wall's checks of a change, then the services judge the JSON.

What starts a process is desk/sources/processes.py: a list of words with no shell, the job card's limits and the agent stage's switch, as
`./pm agent` runs them. Every process the App started stops when the App stops (desk/main.py: the server's shutdown and the lifespan)."""
from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter

from desk.api.params import A_CHANGE, A_DAY, A_DAYS_CHANGE, Day, refusals
from desk.core.asked import body_of, day_named, day_of
from desk.core.changes import changing, reading
from desk.core.checks import ChangeBody
from desk.core.context import Context
from desk.core.refusals import no_such_process
from desk.schemas.processes import (
    Agents,
    AgentsStarted,
    ProcessDetail,
    Processes,
    RecheckStarted,
    Scheduler,
    SchedulerStarted,
    Stopped,
)
from desk.services import agents, scheduler
from desk.views.agents import agents_answer
from desk.views.processes import process_answer, processes_answer
from desk.views.scheduler import scheduler_answer

router = APIRouter(prefix="/api", tags=["processes"])


@router.get("/agents", responses=refusals(*A_DAY))
def get_agents(ctx: Context, day: Day = None) -> Agents:
    """Read only. The team of the agent stage (the Chief, the four helpers and the judge) and what each did in the day's latest run of the
    agents or recheck, counted from the guard's log, with one sentence that says who is working or who worked. A count that cannot be told
    is null, with the reason in `problems`, never 0. 409 `unreadable` when a brief or the log of the runs cannot be read."""
    with reading(ctx):
        named = day_named(ctx, day)
        return agents_answer(ctx.source, named, agents.working_on(ctx, named))


@router.post("/agents", responses=refusals(*A_DAYS_CHANGE))
def post_agents(ctx: Context, body: ChangeBody) -> AgentsStarted:
    """`{"day"?, "by"}`: a saved person starts the agents for the day, steps 7 to 11, by the same runner as `./pm agent`, held to the job
    card's limits, which the answer gives. It answers at once; the run goes on. 403 `person_not_saved`; 409 `no_run` before the checks
    ran, `agent_off` with the switch's own sentence, `run_in_progress` while anything works on the day, `agent_unavailable` with the
    runner's own sentence; 503 `engine_not_started` when the command could not be started."""
    with changing(ctx, body) as desk:
        fields = body_of(body)
        return agents.start_run(desk, day_of(desk, fields), fields, "run")


@router.post("/agents/stop", responses=refusals(*A_DAYS_CHANGE))
def post_agents_stop(ctx: Context, body: ChangeBody) -> Stopped:
    """`{"day"?, "by"}`: a saved person stops the run of the agents, or the recheck, this App started for the day, as Ctrl+C stops it, and
    is answered once it is gone. 409 `nothing_running`, saying where a run started elsewhere is stopped."""
    with changing(ctx, body) as desk:
        fields = body_of(body)
        return agents.stop_run(desk, day_of(desk, fields), fields)


@router.post("/recheck", responses=refusals(*A_DAYS_CHANGE))
def post_recheck(ctx: Context, body: ChangeBody) -> RecheckStarted:
    """`{"day"?, "by"}`: a saved person starts the recheck for the day, step 15, by the same runner as `./pm recheck`. It answers at once,
    with the refusals of POST /agents."""
    with changing(ctx, body) as desk:
        fields = body_of(body)
        return agents.start_run(desk, day_of(desk, fields), fields, "recheck")


@router.get("/scheduler", responses=refusals(HTTPStatus.CONFLICT))
def get_scheduler(ctx: Context) -> Scheduler:
    """Whether a scheduler runs for the App's root (runs/schedule.lock, or the process this App started) and whether it is this App's,
    then the jobs, the next runs and the last ten on record. A job that starts the agents says so, with the cost a run may use. A schedule
    that cannot be read is null, with one sentence in `problem`."""
    with reading(ctx):
        return scheduler_answer(ctx)


@router.post("/scheduler/start", responses=refusals(*A_CHANGE))
def post_scheduler_start(ctx: Context, body: ChangeBody) -> SchedulerStarted:
    """`{"by"}`: a saved person starts `python3 -m premarket schedule start` for the App's root, and is answered as GET /scheduler once it
    holds its lock, with the scheduler's id in GET /processes. 403 `person_not_saved`; 409 `scheduler_running` when one runs already,
    from here or from a terminal, and `no_schedule` when the desk has no schedule of its own; 503 `engine_not_started` when the command
    could not be started."""
    with changing(ctx, body) as desk:
        return scheduler.start_scheduler(desk, body_of(body))


@router.post("/scheduler/stop", responses=refusals(*A_CHANGE))
def post_scheduler_stop(ctx: Context, body: ChangeBody) -> Scheduler:
    """`{"by"}`: a saved person stops the scheduler this App started, as Ctrl+C stops it, and is answered as GET /scheduler once it is gone.
    409 `not_ours` for one started elsewhere, with where it runs; 409 `nothing_running`."""
    with changing(ctx, body) as desk:
        return scheduler.stop_scheduler(desk, body_of(body))


@router.get("/processes", responses=refusals(*A_DAY))
def get_processes(ctx: Context, day: Day = None) -> Processes:
    """Read only: no token, no change, nothing written. The processes the App started since it started about the day and about no day
    (the scheduler, the reset of the copy), the newest first, at most 50 (one that runs is never let go): the checks, the recheck, the
    agents, the scheduler, the Terminal's lines, the score, the path check, the saved run and the reset. Each says who started it, when,
    the seconds it has run, where it stands or how it ended in one sentence, the checks' steps as each is done, and its last lines of
    output."""
    with reading(ctx):
        return processes_answer(ctx, day_named(ctx, day))


@router.get("/processes/{id}", responses=refusals(HTTPStatus.NOT_FOUND))
def get_process(ctx: Context, id: str) -> ProcessDetail:
    """Read only. One process as GET /processes gives it, with the end of what it printed (its last 64 KB in whole lines, at most 4,096
    lines, `truncated` when it printed more). 404 `not_found` for an id the App does not know: it never started one by it, or has let it
    go."""
    found = process_answer(ctx, id)
    if found is None:
        raise no_such_process()
    return found
