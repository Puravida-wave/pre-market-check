"""What a session did, as the guard's log (runs/.activity.jsonl) says: which days it wrote findings, a pack or drafts for, when it ran the
number check, and how many times the stop check has held it. The log is read from its end when it is big. Paths are the ones the guard
resolved (inside the project, relative, folded), never the way the agent spelled them."""
import json
import os
import re

from .activity import ACTIVITY_LOG
from .rules import AGENT_OUTPUTS, SHELL_TOOLS, WRITE_TOOLS

LOG_TAIL_BYTES = 8 * 1024 * 1024   # the log can be 20 MB: a session's own lines are at its end
CITE = re.compile(r"\bpremarket (?:cite|verify) (\w+)\b")
TOOL = "Stop"


def read_log(project):
    """The log's lines as dicts, in order, from its end when it is big. [] when there is none or it cannot be read."""
    path = os.path.join(project, ACTIVITY_LOG[0], ACTIVITY_LOG[1])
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
        return os.stat(os.path.join(project, ACTIVITY_LOG[0], ACTIVITY_LOG[1])).st_size
    except OSError:
        return 0


def this_session(entries, session):
    return [entry for entry in entries if session and (entry.get("session") == session or entry.get("session_id") == session)]


def written(entry):
    """The day and the file of a write the guard let through to the agent's own outputs, or None. It goes by the path the guard resolved
    (inside the project, relative, folded), never by the way the agent spelled it: RUNS/practice/Findings.json is the same file."""
    if entry.get("tool") not in WRITE_TOOLS or entry.get("blocked") or not isinstance(entry.get("resolved"), str):
        return None
    found = AGENT_OUTPUTS.fullmatch(entry["resolved"])
    return (found.group(1), found.group(2)) if found else None


def days_written(entries):
    """The days this session wrote findings, a pack or drafts for, in the order it first did."""
    days = []
    for entry in entries:
        hit = written(entry)
        if hit and hit[0] not in days:
            days.append(hit[0])
    return days


def cited_day(entry):
    """The day a let-through shell call ran the number check for, or None."""
    found = CITE.search(entry.get("summary") or "") if entry.get("tool") in SHELL_TOOLS and not entry.get("blocked") else None
    return found.group(1) if found else None


def holds_so_far(entries):
    return sum(1 for entry in entries if entry.get("tool") == TOOL and entry.get("blocked"))
