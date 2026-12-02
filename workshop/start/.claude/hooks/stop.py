#!/usr/bin/env python3
"""Stop hook: the run cannot end while its findings are unfinished.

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
log's limit by a little (guard.ACTIVITY_ROOM), so that the count of holds works when the log is full. The `stop_hook_active` field of the
event is the second guard: when it is set and the log cannot be read, or has no room left for the hook's lines, the run is let go at once.

Standard library only. Set PREMARKET_ACTIVITY=off and the log is not written; the hook then has no record of what the session
wrote, so it holds nothing. Try it by hand:
  echo '{"session_id":"s","stop_hook_active":false}' | python3 .claude/hooks/stop.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guard  # noqa: E402 - the hook next to this one: the same log, written the same way

STATES = ("completed", "discrepancy", "known_explanation", "not_yet_due", "not_applicable", "missing_evidence",
          "technical_failure")
MAX_HOLDS = 3
LOG_TAIL_BYTES = 8 * 1024 * 1024   # the log can be 20 MB: a session's own lines are at its end
LOG_FULL = ("The activity log (runs/.activity.jsonl) is full, so this check can no longer see what the run wrote. Run `python3 -m premarket "
            "cite <day>` for every day you wrote, say plainly that the log is full, and stop: a person must save the log and clear it.")
CITE = re.compile(r"\bpremarket (?:cite|verify) (\w+)\b")
TOOL = "Stop"


def read_log(project):
    """The log's lines as dicts, in order, from its end when it is big. [] when there is none or it cannot be read."""
    path = os.path.join(project, guard.ACTIVITY_LOG[0], guard.ACTIVITY_LOG[1])
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(0, size - LOG_TAIL_BYTES))
            data = handle.read()
    except OSError:
        return []
    lines = data.decode("utf-8", "replace").splitlines()
    if size > LOG_TAIL_BYTES and lines:
        lines = lines[1:]   # the first line is cut in the middle
    found = []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            found.append(record)
    return found


def log_size(project):
    """The log's size in bytes, 0 when there is none."""
    try:
        return os.stat(os.path.join(project, guard.ACTIVITY_LOG[0], guard.ACTIVITY_LOG[1])).st_size
    except OSError:
        return 0


def this_session(entries, session):
    return [entry for entry in entries if session and (entry.get("session") == session or entry.get("session_id") == session)]


def written(entry):
    """The day and the file of a write the guard let through to the agent's own outputs, or None. It goes by the path the guard resolved
    (inside the project, relative, folded), never by the way the agent spelled it: RUNS/practice/Findings.json is the same file."""
    if entry.get("tool") not in guard.WRITE_TOOLS or entry.get("blocked") or not isinstance(entry.get("resolved"), str):
        return None
    found = guard.AGENT_OUTPUTS.fullmatch(entry["resolved"])
    return (found.group(1), found.group(2)) if found else None


def days_written(entries):
    """The days this session wrote findings, a pack or drafts for, in the order it first did."""
    days = []
    for entry in entries:
        hit = written(entry)
        if hit and hit[0] not in days:
            days.append(hit[0])
    return days


def read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def has_source(finding):
    citations = finding.get("citations")
    if not isinstance(citations, list) or not citations:
        return False
    for citation in citations:
        line = citation.get("line") if isinstance(citation, dict) else None
        if not (isinstance(citation, dict) and isinstance(citation.get("file"), str) and citation["file"].strip()
                and (isinstance(line, int) and not isinstance(line, bool) and line >= 1 or isinstance(line, str) and line.strip().isdigit())):
            return False
    return True


def finding_problems(document, day):
    """What is unfinished in findings.json: each as one plain sentence."""
    where = "runs/%s/findings.json" % day
    if document is None:
        return ["%s is missing or cannot be read. Write the findings, then run the number check." % where]
    findings = document.get("findings") if isinstance(document, dict) else None
    if not isinstance(findings, list):
        return ["%s has no list of findings." % where]
    found = []
    for number, finding in enumerate(findings, start=1):
        name = (finding.get("finding_id") if isinstance(finding, dict) else None) or "finding #%d" % number
        if not isinstance(finding, dict):
            found.append("%s in %s is not an object, so it has no outcome and no source." % (name, where))
            continue
        if finding.get("state") not in STATES:
            found.append("%s has no outcome: its state must be one of the seven states. Give it one." % name)
        if not has_source(finding):
            found.append("%s has no source: give it at least one citation with a file and a line." % name)
    return found


def mtime(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


def cited_day(entry):
    """The day a let-through shell call ran the number check for, or None."""
    found = CITE.search(entry.get("summary") or "") if entry.get("tool") in guard.SHELL_TOOLS and not entry.get("blocked") else None
    return found.group(1) if found else None


def checked_files(folder):
    """The files the number check covers, as paths: findings.json and every draft."""
    drafts = os.path.join(folder, "drafts")
    names = sorted(name for name in os.listdir(drafts) if name.endswith(".md")) if os.path.isdir(drafts) else []
    return [os.path.join(folder, "findings.json")] + [os.path.join(drafts, name) for name in names]


def check_problems(project, day, entries):
    """Why the number check does not cover the last write to the findings or a draft, as sentences. [] when it does.

    Two witnesses must agree. The log: the last `premarket cite <day>` came after the last write. The files: the check's own
    file, citation_check.json, is newer than findings.json and every draft."""
    folder = os.path.join(project, "runs", day)
    command = "python3 -m premarket cite %s" % day
    writes = [(index, os.path.basename(str(entries[index].get("path") or hit[1]).replace("\\", "/")))      # named as the agent spelled it
              for index, hit in ((index, written(entry)) for index, entry in enumerate(entries))
              if hit and hit[0] == day and hit[1] != "readiness_pack.md"]
    cites = [index for index, entry in enumerate(entries) if cited_day(entry) == day]
    if writes and not (cites and cites[-1] > writes[-1][0]):
        return ["The last write (%s) is later than the last number check, or there was none. Run `%s` again, after your last "
                "write." % (writes[-1][1], command)]
    checked = mtime(os.path.join(folder, "citation_check.json"))
    if checked is None:
        return ["There is no number check for %s yet (runs/%s/citation_check.json). Run `%s`." % (day, day, command)]
    newest = max([stamp for stamp in map(mtime, checked_files(folder)) if stamp is not None], default=None)
    if newest is not None and checked <= newest:
        return ["runs/%s/citation_check.json is older than your last write to the findings or a draft. Run `%s` again." % (
            day, command)]
    return []


def holds_so_far(entries):
    return sum(1 for entry in entries if entry.get("tool") == TOOL and entry.get("blocked"))


def record_stop(call, project, blocked, summary, reason=None):
    """One line in the guard's log. Never raises, never changes the decision."""
    try:
        if os.environ.get("PREMARKET_ACTIVITY", "").strip().lower() in guard.ACTIVITY_OFF:
            return
        record = guard.activity_record({"tool_name": TOOL, "session_id": call.get("session_id"), "cwd": call.get("cwd")},
                                       project, blocked, reason)
        record["summary"] = guard.hide_machine(guard.clip(summary), project)
        guard.append_activity(project, record, limit=guard.ACTIVITY_MAX_BYTES + guard.ACTIVITY_ROOM)
    except Exception:   # noqa: BLE001 - a log must never change what the hook decides
        pass


def decide(call):
    """(the sentences that hold the run, the summary for the log, whether the loop guard let it go). [] holds nothing."""
    project = guard.project_of(call)
    session = call.get("session_id") if isinstance(call.get("session_id"), str) else None
    size = log_size(project)
    full = size >= guard.ACTIVITY_MAX_BYTES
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
    no_room = size >= guard.ACTIVITY_MAX_BYTES + guard.ACTIVITY_ROOM          # even the hook's own lines are no longer written
    if holds_so_far(entries) >= MAX_HOLDS or (call.get("stop_hook_active") is True and (not entries or no_room)):
        return [], "let the run end with %d things unfinished after %d holds: a person must read them" % (len(found), MAX_HOLDS), True
    return found, "held the run: %d unfinished" % len(found), False


def main():
    try:
        call = json.load(sys.stdin)
        if not isinstance(call, dict):
            raise ValueError("not an object")
        problems, summary, let_go = decide(call)
    except Exception as error:   # noqa: BLE001 - a check that cannot run must not wave the run through
        call, problems, let_go = {}, ["the stop check could not run (%s), so the run is held. Say so, and stop." % type(error).__name__], False
        summary = "held the run: the stop check could not run"
    project = guard.project_of(call)
    if problems:
        reason = "Not finished. " + " ".join(problems)
        record_stop(call, project, True, summary, reason)
        print(reason, file=sys.stderr)
        sys.exit(2)
    record_stop(call, project, False, summary, summary if let_go else None)


if __name__ == "__main__":
    main()
