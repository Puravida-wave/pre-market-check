"""GET /logs: the end of the guard's log in the workshop app's words, each run of the agents, the schedule, what people did here, and the
day's timeline; GET /logs/export: the timeline as a file."""
from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from premarket.core.textutil import clipped
from premarket.core.timeutil import now_z
from premarket.practice.activity import told

from desk.sources.files import Tail
from desk.sources.logs import desk_event, runs_shown
from desk.sources.unreadable import UnreadableError
from desk.views.pieces import Problems, left_out, runs_left_out, schedule_part
from desk.views.timeline import timeline

if TYPE_CHECKING:
    from desk.sources import Source
    from desk.sources.desk_log import DeskLog

LOGS_READ = ("calls", "agent_runs", "desk")     # the parts read from a log of their own: each null, with its sentence, when unreadable


def call_event(offset: int, record: dict[str, Any], known: Sequence[str]) -> dict[str, Any]:
    """One call of the guard's log told in the workshop app's words. `n` is where its line starts in the log. A blocked call's
    detail is the guard's reason."""
    said = told(record, known)
    actor, text, detail = clipped(said["actor"], said["text"], said["detail"])
    return {"n": offset, "ts": said["ts"], "actor": actor, "kind": said["kind"], "text": text, "detail": detail,
            "blocked": said["blocked"], "day": said["day"]}


def calls_view(tail: Tail, known: Sequence[str], problems: Problems) -> dict[str, Any]:
    """The end of the guard's log: the calls, how many were read and how many of them were blocked, and whether there is more. The lines
    that cannot be read are left out, and `problems` says how many."""
    events = [call_event(offset, record, known) for offset, record in tail.lines]
    if tail.damaged:
        problems.add("calls", left_out(tail.damaged, tail.name, "the guard's log"))
    return {"events": events, "read": len(events), "blocked": sum(1 for event in events if event["blocked"]),
            "truncated": tail.truncated, "bytes": tail.size, "limit_bytes": tail.limit_bytes}


def desk_view(tail: Tail, log: DeskLog, problems: Problems) -> dict[str, Any]:
    """What people did in the dashboard, newest last, whether there is more before them, and whether the log is full (the size that was read
    reaches the limit of `log`): when it is, every change is refused until a person moves the file away. The lines that cannot be read are
    left out, and `problems` says how many."""
    events = [desk_event(record) for _, record in tail.lines]
    if tail.damaged:
        problems.add("desk", left_out(tail.damaged, tail.name, "the desk log"))
    return {"events": events, "truncated": tail.truncated, "full": log.is_full(tail.size), "bytes": tail.size,
            "limit_bytes": log.limit_bytes}


def logs_parts(source: Source, day: str, log: DeskLog, problems: Problems) -> dict[str, Any]:
    """The parts of the logs answer but `problems`, which are said in `problems`. A log of LOGS_READ that cannot be read makes its part
    null, with its sentence in `problems`, and leaves its rows out of the timeline: the other parts are still shown."""
    schedule, problem = schedule_part(problems, source.config.schedule)
    runs = problems.take("agent_runs", source.logs.agent_tail)
    read = {"guard": problems.take("calls", source.logs.guard_tail), "desk": problems.take("desk", source.logs.desk_tail),
            "known": source.days.names(), "agent_runs": runs_shown(runs, day) if runs is not None else None}
    parts = {"calls": calls_view(read["guard"], read["known"], problems) if read["guard"] is not None else None,
             "agent_runs": read["agent_runs"], "schedule": schedule, "schedule_problem": problem,
             "desk": desk_view(read["desk"], log, problems) if read["desk"] is not None else None}
    if runs is not None and runs.damaged:
        problems.add("agent_runs", runs_left_out(runs))
    return dict(parts, timeline=timeline(source, day, read, problems))


def logs_answer(source: Source, day: str, log: DeskLog, newest: bool = False) -> dict[str, Any]:
    """The logs for a day: the guard's calls, the runs of the agents, the schedule, what people did in the dashboard, and the timeline of
    the day built from them, oldest first, or newest first when `newest`: the page does not sort. `log` is the desk log, asked only for
    its size limit."""
    problems = Problems()
    parts = logs_parts(source, day, log, problems)
    timeline = parts["timeline"][::-1] if newest else parts["timeline"]
    return dict(parts, timeline=timeline, problems=problems.list())


def export_rows(source: Source, day: str, log: DeskLog, mode: str) -> list[dict[str, Any]]:
    """The day's timeline for an audit, the lines of its file: first the day, the run, the time it was written and the mode, then one row
    a line, oldest first. They are written as every answer is, scrubbed first (desk/api/logs.py). Nothing is written anywhere. A file for
    an audit is whole or not written: a log that cannot be read is UnreadableError with its sentence, never a file without its rows."""
    record = source.run.record(day)
    head = {"day": day, "run": (record or {}).get("run_id"), "written_at": now_z(), "mode": mode}
    problems = Problems()
    parts = logs_parts(source, day, log, problems)
    unread = next((problems.sentence_of(part) for part in LOGS_READ if parts[part] is None), None)
    if unread is not None:
        raise UnreadableError(unread)
    return [head, *parts["timeline"]]
