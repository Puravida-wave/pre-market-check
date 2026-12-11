"""The stop check: the run cannot end while its findings are unfinished.

Claude Code runs this when the agent is about to stop, and passes the event as JSON on stdin. Exit code 2 refuses the stop and
shows the reason to the agent, which then goes on working. Exit code 0 lets the run end. This is the wall behind step "number
check": code, not the agent's memory, makes sure the last word is a checked one.

What it looks at: the day or days this session wrote findings, a pack or a draft for (the guard hook's log of this session,
runs/.activity.jsonl, says which, by the path the guard resolved: not by how the agent spelled it). When the session wrote nothing for
any day, there is nothing to hold and the run ends. When the log is full (the guard stops adding lines at 20 MB) it cannot know what the
session wrote, so it holds the run, with the same loop guard below, and says so.
For each day it refuses to let the run end when:
  - findings.json is missing, cannot be read, or holds no list of findings;
  - a finding has no outcome: its state is not one of the seven states;
  - a finding has no source: no citation with a file and a line;
  - the last write to findings.json, to the pack or to a draft is later than the last number check
    (`python3 -m premarket cite <day>`), as the log says and as the files say: the check's own file, runs/<day>/
    citation_check.json, must also be newer than all of them.
A failed number check is not a reason to hold the run: the agent is told to report what still fails, and a person reads it.

Logged like the guard: one line per stop to runs/.activity.jsonl, tool "Stop", blocked when it held the run, with the reason.

Loop guard. A hook that holds a run for ever is worse than none. The run is held at most MAX_HOLDS times in one session, then
let go with one line in the log that says it was let go with things unfinished, for a person to read. Its own lines may pass the
log's limit by a little (activity.ACTIVITY_ROOM), so that the count of holds works when the log is full. The `stop_hook_active` field of the
event is the second guard: when it is set and the log cannot be read, or has no room left for the hook's lines, the run is let go at once.

Set PREMARKET_ACTIVITY=off and the log is not written; the hook then has no record of what the session
wrote, so it holds nothing. Try it by hand:
  echo '{"session_id":"s","stop_hook_active":false}' | python3 .claude/hooks/stop.py"""
import os
import sys

from .activity import ACTIVITY_MAX_BYTES, ACTIVITY_ROOM, activity_record, append_activity, clip, hide_machine, is_off
from .paths import project_of
from .payload import read, session_id
from .stop_findings import finding_problems, read_json
from .stop_numbercheck import check_problems
from .stop_session import TOOL, days_written, holds_so_far, log_size, read_log, this_session

MAX_HOLDS = 3
LOG_FULL = ("The activity log (runs/.activity.jsonl) is full, so this check can no longer see what the run wrote. Run `python3 -m premarket "
            "cite <day>` for every day you wrote, say plainly that the log is full, and stop: a person must save the log and clear it.")


def record_stop(call, project, blocked, summary, reason=None):
    """One line in the guard's log. Never raises, never changes the decision."""
    try:
        if is_off():
            return
        record = activity_record({"tool_name": TOOL, "session_id": call.get("session_id"), "cwd": call.get("cwd")},
                                 project, blocked, reason)
        record["summary"] = hide_machine(clip(summary), project)
        append_activity(project, record, limit=ACTIVITY_MAX_BYTES + ACTIVITY_ROOM)
    except Exception:   # noqa: BLE001 - a log must never change what the hook decides
        pass


def decide(call):
    """(the sentences that hold the run, the summary for the log, whether the loop guard let it go). [] holds nothing."""
    project = project_of(call)
    session = session_id(call)
    size = log_size(project)
    full = size >= ACTIVITY_MAX_BYTES
    entries = this_session(read_log(project), session)
    days = days_written(entries)
    if not days and not full:
        return [], "nothing written for any day, so nothing to hold", False
    found = [LOG_FULL] if full else []
    for day in days:
        document = read_json(os.path.join(project, "runs", day, "findings.json"))
        found += finding_problems(document, day)
        found += check_problems(project, day, entries)
    if not found:
        return [], "findings checked for %s: every finding has an outcome and a source, and the number check is the last word" % (
            ", ".join(days)), False
    no_room = size >= ACTIVITY_MAX_BYTES + ACTIVITY_ROOM          # even the hook's own lines are no longer written
    if holds_so_far(entries) >= MAX_HOLDS or (call.get("stop_hook_active") is True and (not entries or no_room)):
        return [], "let the run end with %d things unfinished after %d holds: a person must read them" % (len(found), MAX_HOLDS), True
    return found, "held the run: %d unfinished" % len(found), False


def main(stream):
    try:
        call = read(stream)
        if not isinstance(call, dict):
            raise ValueError("not an object")
        problems, summary, let_go = decide(call)
    except Exception as error:   # noqa: BLE001 - a check that cannot run must not wave the run through
        call, problems, let_go = {}, ["the stop check could not run (%s), so the run is held. Say so, and stop." % type(error).__name__], False
        summary = "held the run: the stop check could not run"
    project = project_of(call)
    if problems:
        reason = "Not finished. " + " ".join(problems)
        record_stop(call, project, True, summary, reason)
        print(reason, file=sys.stderr)
        sys.exit(2)
    record_stop(call, project, False, summary, summary if let_go else None)
