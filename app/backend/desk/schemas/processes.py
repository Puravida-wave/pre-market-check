"""The processes the App starts (docs/dashboard/contract.md): the agents (GET /agents, desk/views/agents.py; POST /agents,
/agents/stop and /recheck, desk/services/agents.py), the scheduler (GET /scheduler, views/scheduler.py, and its start and stop, which answer
the same, the start with the process to follow), the Terminal (GET /terminal, views/terminal.py; POST /terminal, desk/services/terminal.py
`end_line`), and the list of every process the App started (GET /processes and /processes/{id}, views/processes.py). A count or a state
that cannot be told is null, never 0."""
from __future__ import annotations

from typing import Literal, NotRequired

from pydantic import with_config
from typing_extensions import TypedDict

from desk.schemas.bodies import DayActionBody, PersonBody, TerminalBody
from desk.schemas.common import STRICT, Number, Problem
from desk.schemas.endpoints import DAY, Endpoint
from desk.schemas.judged import JudgeCriterion
from desk.schemas.schedule import ScheduledRun, ScheduleJob, ScheduleRunOnRecord
from desk.schemas.stage import AgentBrief, RunLimits

AgentState = Literal["not run", "waiting", "working", "done", "stopped", "not used"]
ProcessKind = Literal["checks", "recheck", "agents", "scheduler", "terminal", "score", "path", "saved_run", "reset"]
ProcessState = Literal["running", "done", "failed", "stopped"]
StepState = Literal["done", "running", "waiting", "failed"]


# ---- GET /agents, POST /agents, /agents/stop, /recheck -----------------------------------------------------------------------------------
@with_config(STRICT)
class AgentLast(TypedDict):
    """The last thing an agent did in the run, from the guard's log (the judge's: when it marked the drafts)."""

    at: str | None
    text: str
    blocked: bool


@with_config(STRICT)
class AgentCheck(TypedDict):
    """A check of the engine that goes to a helper's stream: its id as the evidence sheet writes it ("2b") and its name."""

    id: str
    name: str


@with_config(STRICT)
class Judging(TypedDict):
    """How the judge marks a draft: `votes` independent calls grade each draft and the majority stands (`runs` of config/judge.json), and
    each answers the `questions` of the rubric (evals/rubric.json), yes or no, in the rubric's order."""

    votes: int
    questions: list[JudgeCriterion]


@with_config(STRICT)
class TeamAgent(AgentBrief):
    """The lead, a helper or the judge: its brief, its skills, and what it did in the day's latest run. Only a helper has `handed`, a
    `stream` and the `checks` that go to it (the lead and the judge have none: `stream` is null and `checks` empty); only the judge has
    `judging`, null when its settings or its rubric cannot be read. The judge is never counted, since nothing starts it but a person."""

    role: Literal["lead", "helper", "judge"]
    stream: str | None
    checks: list[AgentCheck]
    skills: list[str]
    judging: Judging | None
    state: AgentState | None
    handed: int | None
    calls: int | None
    refused: int | None
    last: AgentLast | None


@with_config(STRICT)
class AgentHook(TypedDict):
    """A hook the settings wire (.claude/settings.json): the `event` it runs on (PreToolUse, PostToolUse, Stop, SubagentStop), the `matcher`
    of its entry (null when it has none), the `file` of .claude/hooks/ its command runs (null when the command names none), its `timeout`
    in seconds (null when it has none) and the `walls` of GET /controls it holds, by their `part` (none when no wall names it)."""

    event: str
    matcher: str | None
    file: str | None
    timeout: int | None
    walls: list[str]


@with_config(STRICT)
class AgentsRun(TypedDict):
    """The day's latest run of the agents or recheck. One at work has only its mode and the time it began."""

    mode: Literal["run", "recheck"]
    started_at: str | None
    finished_at: str | None
    outcome: Literal["done", "stopped", "failed"] | None


@with_config(STRICT)
class Agents(TypedDict):
    """The team of the agent stage and what each did in the day's latest run, with one sentence for the run, and the hooks the settings wire
    around them (null when the settings cannot be read)."""

    day: str
    sentence: str
    running: bool
    run: AgentsRun | None
    agents: list[TeamAgent]
    hooks: list[AgentHook] | None
    problems: list[Problem]


@with_config(STRICT)
class AgentsStarted(TypedDict):
    """POST /agents: when the run began, the job card's model and limits it runs under, and the run's id in GET /processes."""

    ok: Literal[True]
    started_at: str
    limits: RunLimits
    process: str


@with_config(STRICT)
class RecheckStarted(TypedDict):
    """POST /recheck: when the recheck began, and its id in GET /processes. It runs in the background."""

    ok: Literal[True]
    started_at: str
    process: str


@with_config(STRICT)
class Stopped(TypedDict):
    """POST /agents/stop: the run is gone."""

    ok: Literal[True]


# ---- GET /scheduler, POST /scheduler/start, /scheduler/stop ------------------------------------------------------------------------------
@with_config(STRICT)
class SchedulerJob(ScheduleJob):
    """A job, saying whether it starts the agents and, when it does, the cost a run may use (the job card's limit, as text; null when the
    job card cannot be read, and `problem` says why)."""

    starts_agents: bool
    max_budget_usd: str | None


@with_config(STRICT)
class Scheduler(TypedDict):
    """Whether a scheduler runs for the App's root and whether this App started it, then the schedule's parts. A schedule that cannot be
    read makes them all null, with one sentence in `problem`: never a schedule with no jobs."""

    running: bool
    ours: bool
    started_at: str | None
    started_by: str | None
    jobs: list[SchedulerJob] | None
    next: list[ScheduledRun] | None
    last: list[ScheduleRunOnRecord] | None
    is_example: bool | None
    timezone: str | None
    problem: str | None


@with_config(STRICT)
class SchedulerStarted(Scheduler):
    """POST /scheduler/start: the scheduler as GET /scheduler gives it, and its id in GET /processes."""

    process: str


# ---- GET /terminal, POST /terminal -------------------------------------------------------------------------------------------------------
@with_config(STRICT)
class AllowedLine(TypedDict):
    """A line the guard hook allows, as a person types it, with a few words for it."""

    line: str
    what: str


@with_config(STRICT)
class TypedLine(TypedDict):
    """A line typed in the Terminal, from the desk log: who typed it, whether it was allowed, and how it ended."""

    at: str | None
    by: str | None
    line: str | None
    allowed: bool
    sentence: str | None
    exit: int | None
    seconds: Number | None


@with_config(STRICT)
class ClaudeQuestions(TypedDict):
    """Whether a question to Claude can be asked now (the sentence says why not), and the model and cost limit it runs under."""

    available: bool
    sentence: str | None
    model: str
    max_budget_usd: str | None


@with_config(STRICT)
class Terminal(TypedDict):
    """What the Terminal's panel says before a person types. A part that cannot be read is null with its sentence in `problems`."""

    allowed: list[AllowedLine]
    history: list[TypedLine] | None
    claude: ClaudeQuestions | None
    problems: list[Problem]


@with_config(STRICT)
class LineRan(TypedDict):
    """POST /terminal: how the line ended: its exit code (null when it outlived the kill), its seconds, the end of what it printed and
    whether there was more. A question to Claude has `cost_usd`, Claude Code's estimate as text, null when it recorded none."""

    ok: Literal[True]
    line: str
    exit: int | None
    seconds: Number
    output: str
    truncated: bool
    cost_usd: NotRequired[str | None]
    process: str


# ---- GET /processes, GET /processes/{id} -------------------------------------------------------------------------------------------------
@with_config(STRICT)
class ProcessStep(TypedDict):
    """A step of a process (the checks' steps 1 to 6): its number, its name in workflow.json, where it stands, and the engine's line for
    it once it is done (null until then)."""

    n: int
    name: str
    state: StepState
    summary: str | None


@with_config(STRICT)
class Process(TypedDict):
    """A process the App started: what it is and for which day (null: of no day), who started it (null for the saved run, which takes no
    name), when it began and ended (null while it runs), the seconds it has run or ran in all (the server counts them), how it stands or
    ended in one sentence, its steps (null for a kind that has none), and the last lines it printed, `truncated` when it printed more."""

    id: str
    kind: ProcessKind
    title: str
    day: str | None
    by: str | None
    started_at: str
    ended_at: str | None
    seconds: int
    state: ProcessState
    sentence: str
    steps: list[ProcessStep] | None
    output_tail: list[str]
    truncated: bool


@with_config(STRICT)
class ProcessDetail(Process):
    """GET /processes/{id}: the process, and the end of what it printed (its last 64 KB; `truncated` true when it printed more)."""

    output: str


@with_config(STRICT)
class Processes(TypedDict):
    """GET /processes: the processes the App started since it started, the newest first, at most 50 (one that runs is always there)."""

    processes: list[Process]
    problems: list[Problem]


ENDPOINTS = (
    Endpoint("GET", "/api/agents", Agents, query=(DAY,)),
    Endpoint("POST", "/api/agents", AgentsStarted, body=DayActionBody),
    Endpoint("POST", "/api/agents/stop", Stopped, body=DayActionBody),
    Endpoint("POST", "/api/recheck", RecheckStarted, body=DayActionBody),
    Endpoint("GET", "/api/scheduler", Scheduler),
    Endpoint("POST", "/api/scheduler/start", SchedulerStarted, body=PersonBody),
    Endpoint("POST", "/api/scheduler/stop", Scheduler, body=PersonBody),
    Endpoint("GET", "/api/terminal", Terminal),
    Endpoint("POST", "/api/terminal", LineRan, body=TerminalBody),
    Endpoint("GET", "/api/processes", Processes, query=(DAY,)),
    Endpoint("GET", "/api/processes/{id}", ProcessDetail),
)
