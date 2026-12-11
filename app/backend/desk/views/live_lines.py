"""The lines of the live log (GET /api/live), source by source, each with the key that puts it in its place among all of them: when it
happened, to the second as the logs keep time; in one second, the desk log's lines the App did not write first, then what the App heard
of its processes and the lines it wrote in the desk log, in the order of its monotonic clock, then the guard's log, in its own order.

A process gives its moments (`moments_of`: its start, each step as it starts and as it is done, its end) and what it printed
(`printed_lines`). Of a run of the agents or a recheck, a line it printed is read back by premarket/agent/stream.py: the agent's own
words and how the run ended are the agent's lines, and its calls to tools are left out, because the guard's line of each call says the
same with the agent's name and whether it was allowed. A line the checks printed for a step is that step's line, given once. Every text is
clipped as the logs' other views clip it; the answer is scrubbed of this machine as every answer is."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from premarket.agent.stream import printed_line
from premarket.core.textutil import clipped, how_long
from premarket.practice.activity import told

from desk.sources.agents import LEAD
from desk.sources.output import Since
from desk.views.processes import sentence_of, title_of
from desk.views.timeline import EARLIEST, desk_ref, guard_ref, moment_of, of_this_day, session_of

if TYPE_CHECKING:
    from desk.core.context import DeskApp
    from desk.sources.files import Stretch
    from desk.sources.registry import Seen

DESK = 0                          # where a source stands among the lines of one second: the desk log's lines the App did not write,
WORK = 1                          # then what the App heard of its processes and wrote in the desk log, by its monotonic clock,
GUARD = 2                         # then the guard's log
AGENT_KINDS = ("agents", "recheck")
SAID = MappingProxyType({"said": "info", "finished": "done", "failed": "failed"})       # the tone of each of the agent's own lines
ENDED = MappingProxyType({"done": ("done in", "done"), "failed": ("failed after", "failed"), "stopped": ("stopped after", "info")})
NAMES_AN_AGENT = ("agent", "agent_type")         # what a line of the guard's log names its agent by; naming none, it is the lead's
STOP = "Stop"                                    # the tool the stop check's lines name
Key = tuple[datetime, int, int, int, int]
Keyed = tuple[Key, dict[str, Any]]


def line(key: Key, at: object, source: str, said: tuple[str | None, str, str], **more: str | None) -> Keyed:
    """One line of the live log with its key: `said` is (who, text, tone), `more` its `id`, `process` and `ref`. Who and the text are
    clipped."""
    who, text, tone = said
    short_who, short_text, _ = clipped(who or "", text, None)
    return key, {"id": more["id"], "at": at if moment_of(at) is not None else None, "process": more.get("process"), "source": source,
                 "who": short_who or None, "text": short_text, "tone": tone, "ref": more.get("ref")}


def work_key(at: str | None, heard: int, one: Seen, place: int) -> Key:
    """The key of a line of a process: its second, then the moment the App heard it, then the process and the line's place in it."""
    return moment_of(at) or EARLIEST, WORK, heard, one.number, place


def moments_of(app: DeskApp, one: Seen) -> list[Keyed]:
    """Each moment of a process, in order: its start, each step as it starts and as it is done (a step starts when the one before it is
    done), and its end. The list only grows while the process runs, so the reader's count of moments given is its place in it."""
    title, opened = title_of(one.opened.kind, one.opened.line), one.opened
    found = [(one.started_at, one.heard, "process", (opened.by, f"{title}: started" + (f" by {opened.by}." if opened.by else "."), "info"))]
    at, heard = one.started_at, one.heard
    for step in one.steps:
        named = f"Step {step.n} of {len(one.steps)}, {step.name}"
        found.append((at, heard, "step", (None, f"{named}: started.", "info")))
        if step.summary is None or step.heard is None:
            break
        at, heard = step.at, step.heard
        found.append((at, heard, "step", (None, f"{named}: {step.summary}", "done")))
    if one.state != "running" and one.ended_at is not None and one.ended_heard is not None:
        words, tone = ENDED[one.state]
        who = one.stop.by if one.stop is not None else None
        found.append((one.ended_at, one.ended_heard, "process", (who, f"{title}: {words} {how_long(one.seconds)}. "
                                                                  f"{sentence_of(app, one)}", tone)))
    return [line(work_key(at, heard, one, place), at, source, said, id=f"{one.id}.m{place}", process=one.id)
            for place, (at, heard, source, said) in enumerate(found, start=1)]


def printed_lines(one: Seen, since: Since) -> list[Keyed]:
    """What a process printed after the reader's place, as lines of the live log: the agent's own lines of a run of the agents or a
    recheck read back as the agent's, its calls left out; a step's printed line left out, its step's line says it."""
    of_steps = {step.line for step in one.steps if step.line is not None}
    found = []
    for printed in since.lines:
        read = printed_line(printed.text) if one.opened.kind in AGENT_KINDS else None
        if printed.n in of_steps or (read is not None and read[0] == "call"):
            continue
        source, said = ("output", (None, printed.text, "info")) if read is None else ("agent", (None, read[1], SAID[read[0]]))
        key = work_key(printed.at, printed.heard, one, printed.n)
        found.append(line(key, printed.at, source, said, id=f"{one.id}.o{printed.n}", process=one.id))
    return found


def settled(one: Seen, since: Since) -> Since:
    """What a process printed, less its last line while that line may still be taken as its step's line: the checks keep a step's line,
    then mark its step done with it (desk/services/tools.py `heard_from_the_checks`), one line at a time, so a read between the two
    would give the line as output and, on the next read, as its step. Only the next step not yet done can take it, and only a line that
    begins with that step's number. Held back, it is given on the next read as one or the other."""
    waiting = next((step for step in one.steps if step.summary is None), None)
    last = since.lines[-1] if since.lines else None
    if one.state != "running" or waiting is None or last is None or not last.text.startswith(f"{waiting.n} "):
        return since
    return Since(last.n - 1, since.let_go, since.lines[:-1], since.reading)


def sessions_at_work(stretch: Stretch, day: str, known: Sequence[str]) -> list[str]:
    """The sessions of the calls in the guard's log that name the day: while a run of the agents works on it, the log of the runs does
    not have its session yet, and its calls that name no day (a hand-off, the stop check) are known by these."""
    naming = [record for _, record in stretch.lines if (told(record, known) or {}).get("day") == day]
    return sorted({session for session in map(session_of, naming) if session is not None})


def guard_lines(stretch: Stretch, after: int, day: str, known: Sequence[str], sessions: Sequence[str]) -> list[Keyed]:
    """Each call of the guard's log of the day from byte `after` on, and each line of the stop check, with the agent's name (the lead's
    when the call names none), for a call it refused the guard's reason, and the key of its line, its id and its row's in GET /logs."""
    found = []
    for offset, record in stretch.lines:
        said = told(record, known)
        if offset < after or said is None or not of_this_day(said, record, day, sessions):
            continue
        stop = said["tool"] == STOP
        named = stop or any(isinstance(record.get(key), str) and record[key] for key in NAMES_AN_AGENT)
        refused = said["blocked"] and not stop and said["detail"]
        text = f"{said['text']}. {said['detail']}" if refused else said["text"]
        key, ref = (moment_of(said["ts"]) or EARLIEST, GUARD, offset, 0, 0), guard_ref(offset)
        found.append(line(key, said["ts"], "hook" if stop else "guard", (said["actor"] if named else LEAD, text,
                                                                          "blocked" if said["blocked"] else "info"), id=ref, ref=ref))
    return found


def desk_lines(stretch: Stretch, after: int, day: str, heard: Mapping[int, int]) -> list[Keyed]:
    """Each line of the desk log about the day or about no day from byte `after` on: what a person did here, a refusal as blocked. Its
    id is the key of its line; a line about the day has its row in GET /logs under that key, a line about no day has none. A line the
    App wrote stands among its processes' lines by the moment it wrote it (`heard`, by where the line begins), a line it did not first
    in its second."""
    found = []
    for offset, record in stretch.lines:
        if offset < after or record.get("day") not in (day, None):
            continue
        second, ref = moment_of(record.get("ts")) or EARLIEST, desk_ref(offset)
        key = (second, WORK, heard[offset], 0, 0) if offset in heard else (second, DESK, offset, 0, 0)
        said = (record.get("actor"), str(record.get("text") or ""), "blocked" if record.get("blocked") is True else "info")
        found.append(line(key, record.get("ts"), "desk", said, id=ref, ref=ref if record.get("day") == day else None))
    return found
