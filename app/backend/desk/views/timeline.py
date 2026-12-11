"""The `timeline` of GET /logs: one list of what happened on a day, oldest first, built from the parts of the logs answer and the day's runs
of the checks and jobs of the scheduler, so the page sorts and joins nothing.

Each row says where it comes from (`source`), whether code, the agents or a person did it (`kind`), the button of the Logs tab it answers to
(`group`), what it was and how it ended, and the step it belongs to. `detail` is what the panel beside the list shows: a part nobody
recorded is null, and the panel says it is not recorded. Nothing is made up: no receipt is on file for anything, and which finding used a
row is not recorded either. A call of the guard's log is of this day when it names the day (premarket/practice/activity.py `told`), or,
naming
none, when it was made in a session of a run of the agents on this day: a call of another day, or of the work of building the repo, is not
in it. A part that cannot be read is not in it, and its sentence is in `problems`. A row read from a line of the guard's log or the desk log
names that line (`ref`, from where it begins in the log), the key GET /live gives the same line, so a line there opens its row here."""
from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from datetime import MINYEAR, UTC, datetime
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from premarket.agent.stream import READ_TOOLS
from premarket.core.textutil import clipped
from premarket.core.timeutil import parse_utc
from premarket.practice.activity import told

from desk.sources.files import Tail
from desk.views.pieces import Problems, left_out, state_words

if TYPE_CHECKING:
    from desk.sources import Source

ENDED = MappingProxyType({"done": "ok", "stopped": "stopped", "failed": "failed", "missed": "missed"})      # a run's outcome, as a result
AGENTS_STEP = MappingProxyType({"run": "chief", "recheck": "recheck"})     # the step of workflow.json a run of the agents is, by its mode
CHECKS_STEP = "checks"                                    # the step of workflow.json that judges every item
STARTS = "starts"                                         # what a desk line names when a person started work of the timeline with it
EARLIEST = datetime(MINYEAR, 1, 1, tzinfo=UTC)            # where a row with no time stands: before every other
# Where a row stands among the rows of its second (see in_order): a person's line that began the work, the work, then the lines after it.
BEFORE = 0
WORK = 1
AFTER = 2


def detail(action: str, target: object, guard: object = None, read: object = None) -> dict[str, object]:
    """What the panel shows of a row. Nothing on file records a receipt, or which finding used a row: both are null."""
    return {"action": action, "target": target, "guard": guard, "receipt": None, "used_in": None, "read": read}


def row(at: object, source: str, who: object, text: str, **more: object) -> dict[str, Any]:
    """A row of the timeline; `more` gives its kind, group, blocked, result, step, reference, detail and ref, each null when not given."""
    return {"n": None, "at": at, "source": source, "who": who, "text": text, "kind": more.get("kind"), "group": more.get("group"),
             "blocked": more.get("blocked") is True, "result": more.get("result"), "step": more.get("step"),
             "reference": more.get("reference"), "detail": more.get("detail"), "ref": more.get("ref")}


def guard_ref(offset: int) -> str:
    """The key of the line of the guard's log that begins at byte `offset` of it: the `ref` of its row here and of its line in GET /live."""
    return f"g{offset}"


def desk_ref(offset: int) -> str:
    """The key of the line of the desk log that begins at byte `offset` of it, as `guard_ref` is of the guard's log."""
    return f"d{offset}"


def step_of(steps: Sequence[dict[str, Any]], key: str) -> dict[str, Any] | None:
    """{"n", "name"} of the step of workflow.json with this key, or None when it has none."""
    return next(({"n": step["n"], "name": step["name"]} for step in steps if step.get("key") == key), None)


def cited_rows(item: dict[str, Any]) -> list[Any] | dict[str, Any] | None:
    """The row or rows an item cites, as its evidence records them, each with its file, its line and its fields as they arrived: a list
    stays a list and nothing is reshaped. None when the item cites none."""
    evidence = item.get("evidence")
    return evidence if isinstance(evidence, (list, dict)) and evidence else None


def checks_rows(source: Source, day: str, steps: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each run of the checks on file, and each item the current one judged with the row it read as it arrived."""
    runs = source.run.checks_runs(day)
    rows = [row(run["started_at"], "checks", "engine", f"ran the checks for {day}, every market judged at {run['at'] or 'its own clock'}",
                kind="code", group="checks", result="ok", reference=run["run_id"], detail=detail("run", day)) for run in runs]
    evidence = source.run.evidence(day)
    at = runs[-1]["started_at"] if runs else None
    for check in (evidence or {}).get("checks") or []:
        for item in check["items"]:
            scope = item.get("scope") if isinstance(item.get("scope"), str) else item["item_id"]
            rows.append(row(at, "checks", "engine", "{}: {}".format(check["name"], scope), kind="code", group="checks",
                            result=state_words(item["state"]), step=step_of(steps, CHECKS_STEP), reference=item["item_id"],
                            detail=detail("judged", scope, read=cited_rows(item))))
    return rows


def agents_rows(runs: Iterable[dict[str, Any]], steps: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each run of the agents on the day, when it started, and how it ended."""
    shown = []
    for run in runs:
        mode = run.get("mode") if run.get("mode") in AGENTS_STEP else "run"
        words = "the recheck of %s" if mode == "recheck" else "the agents' run of %s"
        note = run.get("note")
        shown.append(row(run.get("started_at"), "agents", "agents", (words % run.get("day")) + (f": {note}" if note else ""), kind="ai",
                         group="ai", result=ENDED.get(run.get("outcome")), step=step_of(steps, AGENTS_STEP[mode]),
                         reference=run.get("session_id"), detail=detail(mode, run.get("day"))))
    return shown


def scheduler_rows(tail: Tail, day: str, problems: Problems) -> list[dict[str, Any]]:
    """Each job of the scheduler that ran, or was missed, on the day. The lines of its log that cannot be read are left out, and
    `problems` says how many."""
    if tail.damaged:
        problems.add("scheduler", left_out(tail.damaged, tail.name, "the scheduler's log", "run"))
    shown = []
    for _, record in tail.lines:
        if record.get("day") != day or not isinstance(record.get("job"), str):
            continue
        steps = [str(step.get("step")) for step in record.get("steps") or [] if isinstance(step, dict)]
        text = "the job {} ran {}".format(record["job"], ", ".join(steps)) if steps else "the job {}".format(record["job"])
        shown.append(row(record.get("started_at"), "scheduler", "scheduler", text, kind="code", result=ENDED.get(record.get("outcome")),
                         reference=record["job"], detail=detail(record.get("trigger"), day)))
    return shown


def session_of(record: dict[str, Any]) -> str | None:
    """The session a line of the guard's log was made in, or None when it names none."""
    session = record.get("session") or record.get("session_id")
    return session if isinstance(session, str) else None


def sessions_of(runs: Sequence[dict[str, Any]]) -> list[str]:
    """The sessions of runs of the agents, as the log of the runs names them, in its order. A run that names none has none."""
    return [run["session_id"] for run in runs if isinstance(run.get("session_id"), str)]


def of_this_day(said: dict[str, Any] | None, record: dict[str, Any], day: str, sessions: Sequence[str]) -> bool:
    """A call is of this day when it names the day, or names none and was made in a session of a run of the agents on the day."""
    if said is None:
        return False
    if said["day"] is not None:
        return said["day"] == day
    session = session_of(record)
    return session is not None and session in sessions


def of_day(tail: Tail, day: str, known: Sequence[str], sessions: Sequence[str]) -> list[tuple[int, dict[str, Any], dict[str, Any]]]:
    """Each line of the guard's log that is of this day, as (where it begins in the log, the line, what `told` says of it), in the order
    of the log."""
    found = []
    for offset, record in tail.lines:
        said = told(record, known)
        if said is not None and of_this_day(said, record, day, sessions):
            found.append((offset, record, said))
    return found


def calls_rows(tail: Tail, day: str, known: Sequence[str], sessions: Sequence[str]) -> list[dict[str, Any]]:
    """Each call of the guard's log of this day, in the workshop app's words, with what the guard said of it and the key of its line."""
    shown = []
    for offset, _, said in of_day(tail, day, known, sessions):
        person = said["source"] == "person"
        who, text, guard = clipped(said["actor"], said["text"], said["detail"] if said["blocked"] else "allowed")
        shown.append(row(said["ts"], "calls", who, text, kind="person" if person else "ai",
                         group="people" if person else ("reads" if said["tool"] in READ_TOOLS else "ai"), blocked=said["blocked"],
                         result="blocked" if said["blocked"] else "allowed", reference=said["tool"] or None,
                         detail=detail(said["tool"] or said["kind"], said["path"] or said["summary"] or None, guard=guard),
                         ref=guard_ref(offset)))
    return shown


def desk_lines(tail: Tail, day: str) -> list[tuple[int, dict[str, Any]]]:
    """The lines of the desk log about this day, as (where it begins in the log, the line), in the order they were written."""
    return [(offset, line) for offset, line in tail.lines if line.get("day") == day]


def desk_rows(lines: Sequence[tuple[int, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Each line of the desk log about the day: what a person did here, or the engine's line of a tool they started, with its key."""
    shown = []
    for offset, line in lines:
        person, blocked = line.get("source") == "person", line.get("blocked") is True
        shown.append(row(line.get("ts"), "desk", line.get("actor"), str(line.get("text") or ""), kind="person" if person else "code",
                         group="people" if person else None, blocked=blocked, result="blocked" if blocked else "ok",
                         detail=detail(line.get("kind"), line.get("day")), ref=desk_ref(offset)))
    return shown


def moment_of(text: object) -> datetime | None:
    """A time as the logs write it, or None when it is not one: nothing, a number, a text that is no time, or a time that no date can
    hold. The one reading of a time that a log line may hold anything for."""
    try:
        return parse_utc(text) if isinstance(text, str) else None
    except (ValueError, OverflowError):
        return None


def moment(shown: dict[str, Any]) -> datetime:
    """When a row happened (its `at`), to put rows in order. A row whose time is not recorded, or is not a time, stands before every
    other: first in the order of time, last newest first."""
    return moment_of(shown["at"]) or EARLIEST


def desk_places(lines: Sequence[tuple[int, dict[str, Any]]], desk: Sequence[dict[str, Any]]) -> list[tuple[datetime, int, int, int]]:
    """Where each row of the desk (`desk`, made from `lines`) stands among the rows of its second: BEFORE the work of that second up to the
    last line in it that started work of the timeline (the checks, the agents, a line of the Terminal: such a line is written before the
    work begins), AFTER it from then on; and its place in the log, which is the order the lines were written in. A second with no such
    line has all its lines AFTER its work: a line that starts no work is the end of what a person did, and work that no line of the desk
    started (a terminal, the scheduler) did not wait for them."""
    last_start: dict[datetime, int] = {}
    for at, ((_, line), shown) in enumerate(zip(lines, desk, strict=False)):
        if line.get(STARTS):
            last_start[moment(shown)] = at
    return [(moment(shown), BEFORE if at <= last_start.get(moment(shown), -1) else AFTER, 0, at) for at, shown in enumerate(desk)]


def in_order(lines: Sequence[tuple[int, dict[str, Any]]], work: Sequence[list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Every row, oldest first, numbered from 1. The logs keep the time to the second, so in one second the order is the one the files can
    vouch for: the desk's lines as they were written, and the rows of the work (the checks, a job of the scheduler, a run of the agents,
    its calls, in that order, each part in its own order) after the last line of the second that started work and before the lines
    written after it, since work begins once its line is written. `lines` are the desk's lines of the day with where each begins in the
    log (`desk_lines`), from which its rows are made."""
    desk = desk_rows(lines)
    keyed = [(place, shown) for place, shown in zip(desk_places(lines, desk), desk, strict=False)]
    keyed += [((moment(shown), WORK, part, at), shown) for part, rows in enumerate(work, start=1) for at, shown in enumerate(rows)]
    rows = [shown for _, shown in sorted(keyed, key=lambda pair: pair[0])]
    return [dict(shown, n=number) for number, shown in enumerate(rows, start=1)]


def timeline(source: Source, day: str, logs: dict[str, Any], problems: Problems) -> list[dict[str, Any]]:
    """The timeline of a day. `logs` holds what the logs answer read already: the guard's and the desk's tails, and the day's runs of the
    agents, each None when it could not be read (its sentence is said already), and then not in the timeline."""
    steps = problems.take("step", lambda: source.run.workflow()["steps"]) or []      # without them every row's `step` is null
    runs = logs["agent_runs"] or []
    sessions = sessions_of(runs)
    asked: list[Callable[[], list[dict[str, Any]]]] = [lambda: scheduler_rows(source.logs.schedule_tail(), day, problems),
                                                       lambda: checks_rows(source, day, steps)]
    read = [problems.take(part, ask) or [] for part, ask in zip(("scheduler", "checks"), asked, strict=False)]
    calls = calls_rows(logs["guard"], day, logs["known"], sessions) if logs["guard"] is not None else []
    return in_order(desk_lines(logs["desk"], day) if logs["desk"] is not None else [], [*read, agents_rows(runs, steps), calls])
