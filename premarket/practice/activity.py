"""What is going on, in plain words: the event bus, the activity feed and the sentences.

Four sources feed the one list. `hook` is a tool call the guard hook judged. `agent` is what the Claude Code run
started from the app said and did. `engine` is a command the app ran in this process. `person` is a decision a
person took here. Every event gets a number, in the order the server saw it. An event of the agents' run carries
`run: true`, whichever of the two sources it came from; an event of a person's own Claude Code never does.

The hook judges a call before it happens. In a run nobody watches, a write it lets through is done at once, and the feed
says "wrote" or "edited". In a person's own session Claude Code may still ask the person, who may say no, so there the
feed says only what is known: "asked to write" or "asked to edit", with `asked: true`. A write under a folder the
project's settings allow without a question is done at once in either kind of session."""
from __future__ import annotations

import os
import queue
import re
import threading
from collections import deque

from premarket.agent.stream import DELEGATE_TOOLS, SHELL_TOOLS
from premarket.core.atomic import parse_json, read_json
from premarket.practice.common import clip
from premarket.core.textutil import clipped
from premarket.core.timeutil import now_z

EDIT_VERBS = {"Write": ("wrote", "writing"), "Edit": ("edited", "editing"), "MultiEdit": ("edited", "editing"),
              "NotebookEdit": ("edited", "editing")}
ASKED_VERBS = {"Write": "asked to write", "Edit": "asked to edit", "MultiEdit": "asked to edit", "NotebookEdit": "asked to edit"}
ALLOWED_FOLDER = re.compile(r"Edit\(/([^*?\[\]()]+)/\*\*\)")      # an allow rule for everything under one folder: Edit(/runs/**)
KEEP = 2000   # events kept in memory for a page that opens late
RESET = "reset"   # the kind of the one line of the hook's log that is not a tool call: a person put the workshop back to its start


# ---- the sentences -----------------------------------------------------------------------------------------
STOP_ACTOR = "stop check"      # the Stop hook's lines are not a tool the agent used: the check that holds a run or lets it end


def describe_stop(summary, reason, blocked):
    """(kind, text, detail) for a line of the Stop hook: 'held the run: <why>' when it held the run, 'let the run end' when it did not."""
    if blocked:
        why = (reason or "").strip()
        if why.startswith("Not finished."):
            why = why[len("Not finished."):].strip()
        first = why.split(". ")[0].rstrip(".") + "." if why else ""
        return "blocked", "held the run: %s" % (first if first != "." else clip(summary, 120)), reason or None
    said = (summary or "").strip()
    if said.startswith("let the run end"):
        return "finish", clip(said, 200), (reason or None)         # it let go with things unfinished: a person must read them
    return "finish", "let the run end", said or None


def describe_call(tool, summary, path=None, pattern=None, subagent=None, description=None, blocked=False, reason=None):
    """(kind, text, detail) for one tool call. The text begins with a verb: the actor is shown next to it.

    summary is what the hook logged: the command for a shell, the path for a file tool. reason is the hook's, for the Stop hook's lines."""
    tool = tool or ""
    summary = summary or ""
    if tool == "Stop":
        return describe_stop(summary, reason, blocked)
    delegate = tool in DELEGATE_TOOLS
    shell = tool in SHELL_TOOLS or tool.lower().endswith("shell")
    if delegate:
        who = subagent or "a specialist"
        kind, done, refused = "delegate", "handed work to %s" % who, "handing work to %s" % who
        detail = description
    elif shell:
        kind, done, refused = "command", "ran %s" % clip(summary, 200), "running %s" % clip(summary, 200)
        detail = summary if len(summary) > 200 else None
    elif tool == "Read":
        kind, done, refused = "read", "read %s" % (path or summary or "a file"), "reading %s" % (path or summary or "a file")
        detail = None
    elif tool == "Grep":
        where = " in %s" % path if path else ""
        what = clip(pattern or summary, 80)
        kind, done, refused = "search", "searched for \"%s\"%s" % (what, where), "searching%s" % (where or " the project")
        detail = None
    elif tool == "Glob":
        where = " in %s" % path if path else ""
        what = clip(pattern or summary, 80)
        kind, done, refused = "search", "looked for files named %s%s" % (what, where), "searching%s" % (where or " the project")
        detail = None
    elif tool in EDIT_VERBS:
        verb, gerund = EDIT_VERBS[tool]
        target = path or summary or "a file"
        kind, done, refused = "write", "%s %s" % (verb, target), "%s %s" % (gerund, target)
        detail = None
    elif tool == "Skill":
        name = re.sub(r"^skill\s+", "", summary)
        kind, done, refused = "command", "started the skill %s" % clip(name, 120), "starting the skill %s" % clip(name, 120)
        detail = None
    elif tool.startswith("mcp__"):
        kind, done, refused = "command", "used the connector %s" % tool[5:].replace("__", " ").replace("_", " "), "using a connector"
        detail = None
    elif tool == "TodoWrite":
        kind, done, refused = "say", "updated its to-do list", "updating its to-do list"   # a note to itself, not a command
        detail = None
    else:
        label = tool or "a call the hook could not read"
        kind, done, refused = "command", "used the %s tool" % label if tool else label, "using the %s tool" % label
        detail = clip(summary, 300) if summary and summary != tool else None
    if blocked:
        return "blocked", "was blocked from " + refused, detail
    return kind, done, detail


def reset_record(by, removed, replaced, at):
    """The line a reset leaves as the first of the new log: who did it, when, what was removed and what was put back as shipped."""
    return {"ts": at, "kind": RESET, "by": by, "removed": list(removed), "replaced": list(replaced)}


def describe_reset(record):
    """(text, detail) for the line of a reset."""
    listed = lambda key: [str(item) for item in record.get(key) or []] if isinstance(record.get(key), list) else []
    removed, replaced = listed("removed"), listed("replaced")
    detail = " ".join(part for part in ("Removed: %s." % ", ".join(removed) if removed else "Nothing was there to remove.",
                                        "Put back as shipped: %s." % ", ".join(replaced) if replaced else "") if part)
    return "put the workshop back to its start state: the runs, the decisions and the record of blocks before it are gone", detail


def folders_written_without_a_question(root):
    """The folders the project's own settings let Claude Code write in without asking anyone: `Edit(/runs/**)` gives `runs/`."""
    settings = read_json(os.path.join(str(root), ".claude", "settings.json"))
    allowed = (settings.get("permissions") or {}).get("allow") if isinstance(settings, dict) else None
    found = [ALLOWED_FOLDER.fullmatch(rule) for rule in allowed if isinstance(rule, str)] if isinstance(allowed, list) else []
    return [rule.group(1).strip("/") + "/" for rule in found if rule is not None]


STAMP = re.compile(r"\d{4}-\d\d-\d\dT[\d:.]+Z")


def told(record, known):
    """One line of the hook's log as the words the feed uses: {source, actor, kind, text, detail, blocked, day, ts, tool, path, summary},
    or None when the line is not an object. `day` is the day the call was about, when it says. `ts` is the line's own time, or None."""
    if not isinstance(record, dict):
        return None
    stamp = record.get("ts") if isinstance(record.get("ts"), str) and STAMP.fullmatch(record["ts"]) else None
    if record.get("kind") == RESET and isinstance(record.get("by"), str) and record["by"].strip():
        text, detail = describe_reset(record)
        return {"source": "person", "actor": record["by"].strip(), "kind": "command", "text": text, "detail": detail, "blocked": False,
                "day": None, "ts": stamp, "tool": "", "path": None, "summary": ""}
    text_of = lambda key: record.get(key) if isinstance(record.get(key), str) else None
    tool, summary, blocked = text_of("tool") or "", text_of("summary") or "", record.get("blocked") is True
    kind, text, detail = describe_call(tool, summary, text_of("path"), text_of("pattern"), text_of("subagent_type"),
                                       text_of("description"), blocked, text_of("reason"))
    if blocked and text_of("reason"):
        detail = text_of("reason")
    about = " ".join(part for part in (summary, text_of("path"), text_of("description")) if part)
    return {"source": "hook", "actor": STOP_ACTOR if tool == "Stop" else text_of("agent") or text_of("agent_type") or "agent",
            "kind": kind, "text": text, "detail": detail, "blocked": blocked, "day": scenario_in(about, known), "ts": stamp,
            "tool": tool, "path": text_of("path"), "summary": summary}


def scenario_in(text, known):
    """The day a text is about, or None. Looks for runs/<day>/, inputs/<day>/ and the engine commands."""
    if not text:
        return None
    for pattern in (r"\bruns/(\w+)/", r"\binputs/(\w+)/", r"\bpremarket (?:run|cite|score|recheck) (\w+)",
                    r"\bpremarket recheck \w+ (\w+)", r"\bskill premarket-run (?:recheck )?(\w+)",
                    r"\bpremarket-run (?:recheck )?(\w+)"):
        for found in re.findall(pattern, text):
            if found in known:
                return found
    return None


# ---- the bus: one stream for every open page ----------------------------------------------------------------
class Subscriber:
    def __init__(self):
        self.messages = queue.Queue(maxsize=500)
        self.closed = False


class Bus:
    def __init__(self):
        self._lock = threading.Lock()
        self._subscribers = set()

    def subscribe(self):
        subscriber = Subscriber()
        with self._lock:
            self._subscribers.add(subscriber)
        return subscriber

    def unsubscribe(self, subscriber):
        subscriber.closed = True
        with self._lock:
            self._subscribers.discard(subscriber)

    def publish(self, name, data, event_id=None):
        """Send one named event to every open page. A page that cannot keep up is dropped, never waited for."""
        with self._lock:
            subscribers = list(self._subscribers)
        for subscriber in subscribers:
            try:
                subscriber.messages.put_nowait((name, data, event_id))
            except queue.Full:
                self.unsubscribe(subscriber)

    def count(self):
        with self._lock:
            return len(self._subscribers)


# ---- the feed -----------------------------------------------------------------------------------------------
class ActivityStore:
    def __init__(self, app):
        self.app = app
        self._lock = threading.Lock()
        self._events = deque(maxlen=KEEP)
        self._seq = 0

    def add(self, source, actor, kind, text, detail=None, blocked=False, scenario=None, ts=None, **extra):
        """Put one event in the feed and tell every open page. Returns the event."""
        scrub = self.app.scrub
        who, words, more = clipped(actor, text, detail)
        with self._lock:
            self._seq += 1
            event = {"seq": self._seq, "ts": ts or now_z(), "source": source, "actor": scrub(who),
                     "kind": kind, "text": scrub(words), "detail": scrub(more) if more else None,
                     "blocked": bool(blocked), "scenario": scenario}
            for key, value in extra.items():
                if value is not None:
                    event[key] = value
            self._events.append(event)
        self.app.bus.publish("activity", event, event["seq"])
        return event

    def record(self, write, actor, kind, text, **more):
        """Write a record, then put the event that says so in the feed: the workshop app's order. `write` is the record's own write."""
        write()
        return self.add("person", actor, kind, text, **more)

    def clear(self):
        """Drop every event kept, and return the number the next one gets. The numbers go on: they never go back."""
        with self._lock:
            self._events.clear()
            return self._seq + 1

    def since(self, after):
        """(events with seq >= after, the number to ask for next). A number beyond the end means the app was
        restarted since the page last asked, so everything kept is sent again."""
        with self._lock:
            upcoming = self._seq + 1
            if after < 0 or after > upcoming:
                after = 0
            return [event for event in self._events if event["seq"] >= after], upcoming

    def from_hook(self, record):
        """One line of runs/.activity.jsonl as an event. Lines of any other shape are ignored."""
        said = told(record, self.app.known_days())
        if said is None:
            return None
        if said["source"] == "person":
            return self.add("person", said["actor"], said["kind"], said["text"], said["detail"], ts=said["ts"])
        text_of = lambda key: record.get(key) if isinstance(record.get(key), str) else None
        # When the app started the agent, the stream said the same thing a moment ago. The hook line is the
        # record (it has the decision and the reason), so the stream's copy is dropped. Who made the call
        # comes from the hook when it knows, and from the stream when only the stream knows.
        held = self.app.agent.claim(record)
        actor = held.actor if held is not None and said["actor"] == "agent" else said["actor"]
        session = text_of("session") or text_of("session_id")
        run = self.app.agent.is_the_run(session, held)
        text = said["text"]
        asked = said["kind"] == "write" and not run and not self.written_without_a_question(said["path"] or said["summary"])
        if asked:      # the person may still say no: the write is asked for, not done
            text = "%s %s" % (ASKED_VERBS[said["tool"]], said["path"] or said["summary"] or "a file")
        return self.add("hook", actor, said["kind"], text, said["detail"], said["blocked"],
                        said["day"] or (held.scenario if held else None), ts=said["ts"], session=session,
                        call_id=text_of("call_id"), run=True if run else None, asked=True if asked else None)

    def written_without_a_question(self, path):
        """True when a path lies under a folder the project's settings let Claude Code write in without asking a person."""
        path = os.path.normpath(str(path or "")).replace(os.sep, "/")
        root = str(self.app.root).replace(os.sep, "/").rstrip("/") + "/"
        if path.startswith(root):
            path = path[len(root):]
        return not path.startswith("../") and any(path.startswith(folder) for folder in folders_written_without_a_question(self.app.root))


# ---- the hook's log -----------------------------------------------------------------------------------------
class LogTail:
    """Reads new lines from runs/.activity.jsonl. The log can vanish (`lab workshop --yes` clears runs/) or be cut: it copes."""

    FIRST_LOOK = 96 * 1024   # when the app starts it shows the end of an old log, not all of it
    CHUNK = 1024 * 1024

    def __init__(self, path):
        self.path = path
        self._identity = None
        self._offset = 0
        self._partial = b""
        self._first = True

    def forget(self):
        """Take the log as a new file: whatever is there at the next read is read from its start."""
        self._identity = None
        self._offset = 0
        self._partial = b""

    def read(self):
        """The new complete lines, each parsed. A line that is not a JSON object is skipped."""
        try:
            info = os.stat(self.path)
        except OSError:
            self._identity = None
            self._offset = 0
            self._partial = b""
            return []
        identity = (info.st_dev, info.st_ino)
        skip_first = False
        if identity != self._identity or info.st_size < self._offset:
            self._identity = identity
            self._partial = b""
            self._offset = 0
            if self._first and info.st_size > self.FIRST_LOOK:
                self._offset = info.st_size - self.FIRST_LOOK
                skip_first = True
        self._first = False
        if info.st_size <= self._offset:
            return []
        try:
            with open(self.path, "rb") as handle:
                handle.seek(self._offset)
                data = handle.read(self.CHUNK)
        except OSError:
            return []
        self._offset += len(data)
        pieces = (self._partial + data).split(b"\n")
        self._partial = pieces.pop()
        if skip_first and pieces:
            pieces.pop(0)   # we started in the middle of a line
        records = []
        for piece in pieces:
            piece = piece.strip()
            if not piece:
                continue
            try:
                record = parse_json(piece.decode("utf-8", "replace"))
            except ValueError:
                continue
            if isinstance(record, dict):
                records.append(record)
        return records

