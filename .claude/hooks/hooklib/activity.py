"""The activity log: one JSON line for each call the guard judges, and one for each stop the stop check decides, in runs/.activity.jsonl.
The app shows it so that a person can watch the agent work, and the stop check reads it to learn what a session wrote.

Everything that writes it is built so that it can fail in any way and the decision above it still stands: a log never changes what a hook
decides and never fails a call. The log stops growing at ACTIVITY_MAX_BYTES (20 MB): it is a view, not a record. The stop check's own lines
may pass that limit by ACTIVITY_ROOM, so that it can still count its holds. Set PREMARKET_ACTIVITY=off to switch it off.
"""
import json
import os
import re
import stat
import time

from .payload import carries_a_command
from .paths import inside, project_of
from .rules import DELEGATE_TOOLS, PATH_ARGUMENTS, READ_TOOLS, WRITE_TOOLS

ACTIVITY_LOG = ("runs", ".activity.jsonl")
ACTIVITY_MAX_BYTES = 20 * 1024 * 1024   # a log this big stops growing: it is a view, not a record
ACTIVITY_ROOM = 256 * 1024              # the Stop hook's own lines may pass the limit by this much, so it can still count its holds
ACTIVITY_OFF = ("off", "0", "false", "no")


def clip(value, limit=300):
    text = " ".join(str(value).split())
    return text if len(text) <= limit else text[:limit - 1] + "\u2026"


def hide_machine(text, project):
    """No path of this machine in the log: the project folder goes, and the home folder becomes ~."""
    text = str(text)
    roots = {project, os.path.realpath(project), os.environ.get("CLAUDE_PROJECT_DIR") or project}
    for root in sorted((r for r in roots if r and r != os.sep), key=len, reverse=True):
        text = re.sub(re.escape(root) + r"[/\\]", "", text)
        text = re.sub(re.escape(root) + r"(?![\w.\-])", ".", text)
    home = os.path.expanduser("~")
    if home and home not in (os.sep, "~"):
        text = text.replace(home, "~")
    return text


def shown_path(project, path):
    """A path as the agent asked for it, but from the project folder when it is inside it."""
    path = str(path)
    if os.path.isabs(path):
        target = os.path.realpath(path)
        if os.path.commonpath([target, project]) == project:
            return os.path.relpath(target, project).replace(os.sep, "/")
    return hide_machine(path, project)


def activity_text(tool, args, project):
    """(summary, extra fields) for one call. The summary is what a person reads first."""
    extra = {}
    if tool in DELEGATE_TOOLS:
        target, description = args.get("subagent_type"), args.get("description")
        if isinstance(target, str) and target:
            extra["subagent_type"] = clip(target, 80)
        if isinstance(description, str) and description:
            extra["description"] = clip(description, 200)
        summary = "handed work to %s" % (extra.get("subagent_type") or "a helper")
    elif carries_a_command(tool, args):
        summary = hide_machine(clip(args.get("command") or ""), project)
    elif tool in WRITE_TOOLS + READ_TOOLS:
        path = args.get(PATH_ARGUMENTS.get(tool, "file_path")) or args.get("file_path") or args.get("notebook_path") or args.get("path") or ""
        if path:
            extra["path"] = clip(shown_path(project, path))
        if tool in WRITE_TOOLS and isinstance(path, str) and path:
            extra["resolved"] = clip(inside(project, path) or "", 300)    # where the write lands: the Stop hook goes by this, not by the spelling
        if isinstance(args.get("pattern"), str):
            extra["pattern"] = hide_machine(clip(args["pattern"], 200), project)
        summary = extra.get("path") or extra.get("pattern") or tool
    elif tool == "Skill":
        summary = clip("skill %s %s" % (args.get("skill") or "", args.get("args") or ""))
    else:
        summary = tool or "a call the hook could not read"
    return summary, extra


def activity_record(call, project, blocked, reason):
    tool = call.get("tool_name") if isinstance(call.get("tool_name"), str) else ""
    args = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    summary, extra = activity_text(tool, args, project)
    named = {key: clip(call[key], 80) for key in ("agent_id", "agent_type", "subagent_type")
             if isinstance(call.get(key), str) and call.get(key)}
    if named.get("subagent_type"):
        extra.setdefault("subagent_type", named["subagent_type"])
    session = call.get("session_id") if isinstance(call.get("session_id"), str) else None
    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "session": session, "session_id": session,
        "tool": tool or None,
        "summary": summary,
        "blocked": bool(blocked),
        "reason": hide_machine(clip(reason, 500), project) if reason else None,
        "agent": named.get("agent_type") or named.get("subagent_type"),
    }
    if named.get("agent_id"):
        record["agent_id"] = named["agent_id"]
    if named.get("agent_type"):
        record["agent_type"] = named["agent_type"]
    if isinstance(call.get("tool_use_id"), str):
        record["call_id"] = clip(call["tool_use_id"], 80)
    record.update({key: value for key, value in extra.items() if value})
    return record


def append_activity(project, record, limit=ACTIVITY_MAX_BYTES):
    """Add one record (a dict) as one line of runs/.activity.jsonl, unless the log is `limit` bytes long. It raises on any trouble:
    callers decide what that means."""
    line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
    folder = os.path.join(project, ACTIVITY_LOG[0])
    os.makedirs(folder, exist_ok=True)
    # No symlink, and never wait on a pipe: a log that is not a plain file is not written.
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    handle = os.open(os.path.join(folder, ACTIVITY_LOG[1]), flags, 0o644)
    try:
        info = os.fstat(handle)
        if stat.S_ISREG(info.st_mode) and info.st_size < limit:
            os.write(handle, line.encode("utf-8"))
    finally:
        os.close(handle)


def is_off():
    """True when PREMARKET_ACTIVITY says the log is switched off."""
    return os.environ.get("PREMARKET_ACTIVITY", "").strip().lower() in ACTIVITY_OFF


def note_activity(call, blocked, reason):
    """Append one line to runs/.activity.jsonl. Whatever goes wrong here, the caller never hears of it."""
    try:
        if is_off():
            return
        call = call if isinstance(call, dict) else {}
        project = project_of(call)
        append_activity(project, activity_record(call, project, blocked, reason))
    except Exception:   # noqa: BLE001 - a log must never change what the hook decides
        pass
