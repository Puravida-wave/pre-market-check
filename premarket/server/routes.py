"""The endpoints. Each one is a function of the app and the request, and returns the JSON answer.

The checks every request passes (Host, token, content type, Origin) live in handler.py. What an endpoint does with
the day, the run or the agent lives in days.py, runs.py, keep.py and agent.py. This file only joins the two."""
from __future__ import annotations

import contextlib
import json
import re
import time
from datetime import datetime, timezone

from premarket import agent_run, agent_stage, lab
from premarket.board import DECISIONS
from premarket.server import board, child, days, desk, keep, readiness, runs, source, terminal
from premarket.server.activity import reset_record
from premarket.server.common import ApiError, need_name, need_object, need_person, now_z
from premarket.timeutil import parse_utc


class Request:
    def __init__(self, method, path, params, query, body):
        self.method = method
        self.path = path
        self.params = params   # the parts of the path, as the pattern named them
        self.query = query     # the first value of each query field
        self.body = body       # the parsed JSON body, or None when there was none


def agent_start(app, request):
    body = need_object(request.body if request.body is not None else {})
    scenario, mode = body.get("scenario"), body.get("mode", "run")
    if mode not in ("run", "recheck"):
        raise ApiError(400, "bad_mode", "The mode must be run or recheck.")
    if not isinstance(scenario, str):
        raise ApiError(400, "bad_name", "Say which day the agent should work on.")
    days.need_day(app, scenario)
    return app.agent.start(scenario, mode)


def need_size(body):
    """(cols, rows) from a request body, or a refusal."""
    body = need_object(body if body is not None else {})
    cols, rows = body.get("cols"), body.get("rows")
    for value, (low, high) in ((cols, terminal.COLS), (rows, terminal.ROWS)):
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise ApiError(400, "bad_size", "Give the size as whole numbers: cols %d to %d, rows %d to %d."
                           % (terminal.COLS + terminal.ROWS))
    return cols, rows


def terminal_page(app, after):
    """The terminal's state and the output from number `after` on, and the number to ask for next."""
    try:
        start = int(after) if after not in (None, "") else 0
    except ValueError:
        raise ApiError(400, "bad_after", "after must be a whole number.")
    return app.terminal.page(start)


def terminal_start(app, request):
    terminal.need_available()
    cols, rows = need_size(request.body)
    command = terminal.need_command((request.body or {}).get("command"))   # need_size has seen that the body is an object
    return app.terminal.start(cols, rows, command)


def terminal_input(app, request):
    terminal.need_available()
    body = need_object(request.body if request.body is not None else {})
    if not isinstance(body.get("data"), str):
        raise ApiError(400, "bad_input", "Send the text to type as data, a string.")
    typed = body["data"].encode("utf-8", "replace")
    if len(typed) > terminal.MAX_INPUT:
        raise ApiError(400, "input_too_big", "Send at most %d KB of text in one call." % (terminal.MAX_INPUT // 1024))
    app.terminal.send(typed)
    return {"ok": True}


def terminal_resize(app, request):
    terminal.need_available()
    cols, rows = need_size(request.body)
    app.terminal.resize(cols, rows)
    return {"ok": True}


def terminal_stop(app, request):
    terminal.need_available()
    return app.terminal.stop()


RESET_WAIT = 20.0     # seconds a reset waits for a check or a decision that is under way, before it is refused
RECORD_FILES = ("approvals.json", "confirmations.json", DECISIONS)     # a day's decisions: drafts, the agent's explanations, hold or trade


def record_on_file(app):
    """The record a reset removes with the runs, as the paths that are there now: the hook's log of calls and blocks, the log of
    the agents' runs, and each day's decisions."""
    found = [name for name in (".activity.jsonl", "agent.log.jsonl") if (app.runs / name).is_file()]
    for day in sorted(day_folders(app)):
        found += ["%s/%s" % (day, name) for name in RECORD_FILES if (app.runs / day / name).is_file()]
    return ["runs/%s" % name for name in found]


def day_folders(app):
    try:
        return [path.name for path in app.runs.iterdir() if path.is_dir() and not path.is_symlink()]
    except OSError:
        return []


def reset_preview(app, request):
    """What a reset would do here, before anyone presses it: the files it puts back as the workshop ships them, what it removes,
    and in `record` the record of blocks and decisions that goes with the runs. It only compares files."""
    removes = [rel for rel in lab.LEFTOVERS if (app.root / rel).exists()]
    if app.runs.is_dir() and any(app.runs.iterdir()):
        removes.append("runs/")
    return {"replaces": lab.workshop_gaps(app.root), "removes": removes, "record": record_on_file(app)}


def run_at_work_elsewhere(app):
    """The day a run works on that this app did not start (`./pm agent`, the schedule), or None. A run says in its day's status
    that it has begun, and writes its outcome there when it ends. A run that died leaves that status behind, so the status counts
    only while it is younger than the minutes a run is allowed and, once it is older than a run can stay silent, only while the
    hook's log shows a call in that time. When the log says nothing it cannot be told, and the run is taken to be at work."""
    try:
        minutes = agent_run.read_run_config(app.root)["max_minutes"]
    except agent_run.RunConfigError:
        minutes = agent_run.DEFAULTS["max_minutes"]
    quiet = lab.seconds_since_the_agent_acted(app.root)
    for day in sorted(day_folders(app)):
        status = agent_stage.read_status(app.root, day, runs=app.runs)
        if status is None or (status["state"], status["reason"]) != (agent_stage.NOT_STARTED, agent_stage.STARTING):
            continue
        try:
            age = (datetime.now(timezone.utc) - parse_utc(status["at"])).total_seconds()
        except ValueError:
            continue
        silent = age > lab.AGENT_QUIET_SECONDS and quiet is not None and quiet > lab.AGENT_QUIET_SECONDS
        if -300 < age <= (minutes + 1) * 60 and not silent:
            return day
    return None


@contextlib.contextmanager
def nothing_under_way(app, wait):
    """Hold every lock a write takes: the settings, the handover note, and each day's own, the days in name order. A check or a
    decision that is under way is waited for, `wait` seconds in all, and after that the caller is refused. The agents' runner is
    not held here: a day's lock is always taken before it."""
    days_to_hold = sorted(app.known_days() | set(day_folders(app)) | {lab.PRACTICE})
    locks = [("the settings", app.write_lock), ("the handover note", app.handover_lock)]
    locks += [("the morning of %s" % day, app.day_lock(day)) for day in days_to_hold]
    until, taken = time.monotonic() + wait, []
    try:
        for what, lock in locks:
            if not lock.acquire(timeout=max(0.001, until - time.monotonic())):
                raise ApiError(409, "day_busy", "A check or a decision is still under way on %s. Try again when it has finished. "
                                                "Nothing was reset." % what)
            taken.append(lock)
        yield
    finally:
        for lock in reversed(taken):
            lock.release()


def reset_workshop(app, request):
    """Put this copy back to the workshop's start state, under a person's own name (body["by"]): what a person set, wrote and
    decided is removed, and every run with it. It is the same reset the facilitator runs between two groups
    (`python3 -m premarket lab workshop --yes`), run as that command in a process of its own, so it replaces a person's own
    changes without asking again: the app asks twice and shows `reset_preview` first.

    Nothing is reset while something works: a check or a decision under way is waited for and then refused, a run of the agents
    is refused whichever day it works on and whoever started it, and no run starts here until the reset is over.

    The reset removes the record of calls, blocks and decisions with the runs, so it leaves the first line of the new one: who
    reset, when, what was removed and what was put back, in the hook's log and so in the feed. What the app itself still held
    of the old state goes too: the terminal's program is stopped and its screen dropped, so the next opening is a new Claude
    Code, and the last run's status is forgotten. Every open page is told with a `reset` event, which carries the number of that
    first line."""
    by = need_person(request.body if request is not None else None)
    with nothing_under_way(app, RESET_WAIT), app.agent.held_still("The workshop is being reset. Start the agents when it is done."):
        elsewhere = run_at_work_elsewhere(app)
        if elsewhere is not None:
            raise ApiError(409, "agent_busy", "The agents are working on %s. Wait for them to finish. Nothing was reset." % elsewhere)
        code, out, err = child.cli(app, "lab", "workshop", "--yes", "--root", app.root)
        if code:
            raise ApiError(500, "reset_failed", "The reset did not finish. %s" % child.complaint(app, out, err))
        changed = [line for line in out.splitlines() if line.startswith(("removed", "copied"))]
        app.terminal.forget()
        app.agent.forget()
        upcoming = app.watcher.start_the_feed_again()
        record = reset_record(by, [line.split(None, 1)[1] for line in changed if line.startswith("removed")],
                              [line.split(None, 1)[1] for line in changed if line.startswith("copied")], now_z())
        app.runs.mkdir(parents=True, exist_ok=True)
        with open(str(app.runs / ".activity.jsonl"), "a", encoding="utf-8") as log:
            log.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
        app.watcher.look_at_log()
    app.bus.publish("reset", {"next": upcoming})
    return {"ok": True, "by": by, "changed": changed}


def make_route(method, pattern, function, status=200, kind="json", scrub=True):
    """scrub=False is for what the person's own shell printed: it is sent as it is (see handler.py)."""
    return {"method": method, "pattern": re.compile(pattern), "function": function, "status": status, "kind": kind,
            "scrub": scrub}


NAME = r"(?P<name>[^/]+)"
ROUTES = [
    make_route("GET", r"/api/session", lambda app, r: {"token": app.token}, kind="session"),
    make_route("GET", r"/api/meta", lambda app, r: keep.meta(app)),
    make_route("GET", r"/api/ready", lambda app, r: readiness.get_ready(app, r.query)),
    make_route("GET", r"/api/source", lambda app, r: source.read_source(app, r.query.get("path"))),
    make_route("GET", r"/api/scenarios/%s/files" % NAME, lambda app, r: days.files_of(app, r.params["name"])),
    make_route("GET", r"/api/scenarios/%s/file" % NAME,
               lambda app, r: days.read_file(app, r.params["name"], r.query.get("path"))),
    make_route("PUT", r"/api/scenarios/%s/cell" % NAME, lambda app, r: days.put_cell(app, r.params["name"], r.body)),
    make_route("POST", r"/api/scenarios/%s/reset" % NAME, lambda app, r: days.reset_practice(app, r.params["name"], r.body)),
    make_route("GET", r"/api/runs/%s" % NAME,
               lambda app, r: runs.run_state(app, r.params["name"], r.query.get("version"), r.query.get("at"))),
    make_route("POST", r"/api/runs/%s/engine" % NAME, lambda app, r: runs.run_engine(app, r.params["name"], r.body)),
    make_route("POST", r"/api/runs/%s/cite" % NAME, lambda app, r: runs.run_cite(app, r.params["name"], r.body)),
    make_route("POST", r"/api/runs/%s/recheck" % NAME, lambda app, r: runs.run_recheck(app, r.params["name"], r.body)),
    make_route("POST", r"/api/runs/%s/score" % NAME, lambda app, r: runs.run_score(app, r.params["name"], r.body)),
    make_route("POST", r"/api/runs/%s/judge" % NAME, lambda app, r: runs.run_judge(app, r.params["name"], r.body)),
    make_route("POST", r"/api/runs/%s/path" % NAME, lambda app, r: runs.run_path(app, r.params["name"], r.body)),
    make_route("POST", r"/api/runs/%s/use-saved" % NAME, lambda app, r: runs.use_saved(app, r.params["name"], r.body)),
    make_route("POST", r"/api/runs/%s/approvals" % NAME, lambda app, r: runs.decide(app, r.params["name"], r.body)),
    make_route("POST", r"/api/runs/%s/confirmations" % NAME, lambda app, r: runs.confirm(app, r.params["name"], r.body)),
    make_route("GET", r"/api/agent", lambda app, r: app.agent.status()),
    make_route("POST", r"/api/agent/start", agent_start, status=202),
    make_route("GET", r"/api/activity", lambda app, r: activity_page(app, r.query.get("after"))),
    make_route("GET", r"/api/events", None, kind="stream"),
    make_route("GET", r"/api/terminal", lambda app, r: terminal_page(app, r.query.get("after")), scrub=False),
    make_route("POST", r"/api/terminal/start", terminal_start),
    make_route("POST", r"/api/terminal/input", terminal_input),
    make_route("POST", r"/api/terminal/resize", terminal_resize),
    make_route("POST", r"/api/terminal/stop", terminal_stop),
    make_route("GET", r"/api/desk", lambda app, r: desk.get_desk(app)),
    make_route("PUT", r"/api/desk", lambda app, r: desk.put_desk(app, r.body)),
    make_route("GET", r"/api/controls", lambda app, r: desk.get_controls(app)),
    make_route("GET", r"/api/board", lambda app, r: board.get_board(app, r.query.get("day"))),
    make_route("POST", r"/api/board/decision", lambda app, r: board.decide_board(app, r.body)),
    make_route("GET", r"/api/handover", lambda app, r: keep.read_handover_note(app)),
    make_route("POST", r"/api/handover", lambda app, r: keep.write_handover_note(app)),
    make_route("GET", r"/api/reset", reset_preview),
    make_route("POST", r"/api/reset", reset_workshop),
    make_route("GET", r"/api/settings", lambda app, r: desk.get_settings(app)),
    make_route("PUT", r"/api/settings", lambda app, r: desk.put_settings(app, r.body)),
    make_route("GET", r"/api/schedule", lambda app, r: desk.get_schedule(app)),
    make_route("PUT", r"/api/schedule", lambda app, r: desk.put_schedule(app, r.body)),
    make_route("GET", r"/api/today", lambda app, r: desk.today(app)),
    make_route("GET", r"/api/answer-key/%s" % NAME, lambda app, r: keep.get_answer_key(app, need_name(r.params["name"]))),
    make_route("PUT", r"/api/answer-key/%s" % NAME,
               lambda app, r: keep.put_answer_key(app, need_name(r.params["name"]), r.body)),
]


def activity_page(app, after):
    """The events from number `after` on, and the number to ask for next. `after` counts from 0."""
    try:
        start = int(after) if after not in (None, "") else 0
    except ValueError:
        raise ApiError(400, "bad_after", "after must be a whole number.")
    events, upcoming = app.store.since(start)
    return {"events": events, "next": upcoming}


def find(method, path):
    """(route, params) for a request, or (None, set of methods the path does answer to)."""
    allowed = set()
    for route in ROUTES:
        found = route["pattern"].fullmatch(path)
        if found is None:
            continue
        if route["method"] == method:
            return route, found.groupdict()
        allowed.add(route["method"])
    return None, allowed
