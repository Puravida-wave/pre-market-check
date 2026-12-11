"""Helpers for the app's tests. Every test starts the real server on a free port, against a temp copy of the repo
in the workshop's start state, and talks to it over HTTP. Nothing here touches the live repo or its runs/ folder."""
from __future__ import annotations

import contextlib
import http.client
import json
import os
import shutil
import stat
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import support  # noqa: E402
from premarket.practice import create_server  # noqa: E402


def wait_for(check, timeout=10.0, pause=0.05):
    """The first truthy answer of check(), polled until the timeout. None when it never came."""
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        found = check()
        if found:
            return found
        time.sleep(pause)
    return check() or None


class Answer:
    def __init__(self, status, headers, raw):
        self.status, self.headers, self.raw = status, headers, raw

    @property
    def json(self):
        return json.loads(self.raw.decode("utf-8"))

    @property
    def text(self):
        return self.raw.decode("utf-8")

    @property
    def error(self):
        return self.json["error"]


# What a server test needs of the repo: the engine, the config, the days, the workshop folder, the hook and the card. It does not
# need the guides (docs/), the tests themselves or the sources of the screens, and leaving them out halves the copy. It never takes
# history/: that is the firm's own record, so a test copy starts its own.
ANYWHERE = {"runs", "__pycache__", ".git", ".DS_Store", "node_modules", "webapp"}
AT_THE_TOP = {"docs", "tests", "scripts", "history"}      # only the repo's own: workshop/ keeps the test its finished chapter ships


def left_out(folder, names):
    """The names shutil.copytree skips in one folder of the repo."""
    skip = ANYWHERE | (AT_THE_TOP if Path(folder) == support.REPO_ROOT else set())
    return [name for name in names if name in skip]


def copy_of_the_repo(target):
    """Like support.copy_repo: a copy in the workshop's start state that never has runs/. Lighter, because a server test never
    reads docs/, tests/ or practice-web/ of its copy."""
    import contextlib
    import io
    from premarket.launch import lab
    shutil.copytree(support.REPO_ROOT, str(target), ignore=left_out)
    with contextlib.redirect_stdout(io.StringIO()):
        lab.command_workshop(Path(target), True)
    shutil.copytree(str(support.FIXTURES / "lab_day"), str(Path(target) / "inputs" / "lab_day"))      # the small day of the tests
    return Path(target)


class Stream:
    """A page listening to /api/events. .events is what it has heard, in order: (name, data, id). .ended_by is None while the stream is
    open and when the server ended it cleanly, and else the error that ended it: a malformed event is a json.JSONDecodeError."""

    def __init__(self, case, headers=None, path="/api/events"):
        self.connection = http.client.HTTPConnection("127.0.0.1", case.port, timeout=30)
        self.connection.putrequest("GET", path, skip_host=True, skip_accept_encoding=True)
        self.connection.putheader("Host", "127.0.0.1:%d" % case.port)
        for key, value in (headers or {}).items():
            self.connection.putheader(key, value)
        self.connection.endheaders()
        self.response = self.connection.getresponse()
        self.events, self.comments, self.closed, self.ended_by = [], [], threading.Event(), None
        self.thread = threading.Thread(target=self._read, daemon=True)
        self.thread.start()
        case.addCleanup(self.close)

    def _read(self):
        name = data = event_id = None
        try:
            while True:
                line = self.response.readline()
                if not line:
                    break
                line = line.decode("utf-8").rstrip("\n")
                if line.startswith(":"):
                    self.comments.append(line)
                elif line.startswith("event: "):
                    name = line[7:]
                elif line.startswith("data: "):
                    data = json.loads(line[6:])
                elif line.startswith("id: "):
                    event_id = line[4:]
                elif line == "" and name is not None:
                    self.events.append((name, data, event_id))
                    name = data = event_id = None
        except (OSError, ValueError, http.client.HTTPException) as problem:
            self.ended_by = problem
        self.closed.set()

    def of(self, name):
        return [data for kind, data, _ in list(self.events) if kind == name]

    def close(self):
        with contextlib.suppress(OSError):
            self.connection.close()


# The names the tests decide drafts under. Each is registered as an AOMC analyst in the copy of the repo, as Step 0 would.
DECIDERS = ("Ana Silva", "Ana", "Ana Ruiz", "Ben Okoye", "Ben", "Nameer Khan")


class HttpCase(unittest.TestCase):
    """What every test of a server on 127.0.0.1 shares: calling it over HTTP, and the files of the copy of the repo it works on.
    `default_day` is the day the helpers work on when a test names none. A subclass sets `self.app`, `self.base`, `self.port`
    and `self.repo`."""

    default_day = "lab_day"

    def register(self, *names, role="aomc_analyst", codes=True):
        """Say who these people are, in the copy of the repo, as Step 0 does: only a role that may approve drafts approves them."""
        path = self.repo / "config" / "people.json"
        people = json.loads(path.read_text(encoding="utf-8"))["people"] if path.is_file() else []
        people += [{"name": name, "role": role, "codes": codes, "set_at": "2026-11-04T07:45:00Z"} for name in names]
        path.write_text(json.dumps({"people": people}), encoding="utf-8")

    # ---- calling the server -----------------------------------------------------------------------------
    def api(self, method, path, body=None, token=True, headers=None, content_type="application/json", raw=None):
        """Call the server as the screens do. Returns an Answer. token=False leaves the token out."""
        send = {}
        if method not in ("GET", "HEAD"):
            if content_type:
                send["Content-Type"] = content_type
            if token:
                send["X-App-Token"] = self.app.token if token is True else token
        send.update(headers or {})
        data = raw if raw is not None else (json.dumps(body).encode("utf-8") if body is not None else None)
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=send)
        try:
            with urllib.request.urlopen(request, timeout=30) as reply:
                return Answer(reply.status, dict(reply.headers), reply.read())
        except urllib.error.HTTPError as problem:
            return Answer(problem.code, dict(problem.headers), problem.read())

    def get(self, path, **kw):
        return self.api("GET", path, **kw)

    def post(self, path, body=None, **kw):
        return self.api("POST", path, {} if body is None else body, **kw)

    def put(self, path, body, **kw):
        return self.api("PUT", path, body, **kw)

    def delete(self, path, **kw):
        return self.api("DELETE", path, **kw)

    def raw_request(self, method, path, headers=None, body=None, host="default"):
        """A request with full control of the headers, for the Host check. host=None sends no Host header."""
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            connection.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            if host == "default":
                connection.putheader("Host", "127.0.0.1:%d" % self.port)
            elif host is not None:
                connection.putheader("Host", host)
            for key, value in (headers or {}).items():
                connection.putheader(key, value)
            if body is not None:
                connection.putheader("Content-Length", str(len(body)))
            connection.endheaders(body)
            reply = connection.getresponse()
            return Answer(reply.status, dict(reply.getheaders()), reply.read())
        finally:
            connection.close()

    # ---- the repo copy ----------------------------------------------------------------------------------
    def evidence(self, day=None):
        day = day or self.default_day
        return json.loads((self.repo / "runs" / day / "evidence.json").read_text(encoding="utf-8"))

    def items(self, day=None):
        return support.items_of(self.evidence(day or self.default_day))

    def write_findings(self, day=None):
        """A findings.json that passes every cite rule, built from the evidence sheet of the day."""
        day = day or self.default_day
        document = support.clean_findings(self.evidence(day))
        (self.repo / "runs" / day).mkdir(parents=True, exist_ok=True)
        (self.repo / "runs" / day / "findings.json").write_text(json.dumps(document), encoding="utf-8")
        return document

    def write_draft(self, name="Broker.md", text="# To Broker\n\nOne line.\n", day=None):
        day = day or self.default_day
        folder = self.repo / "runs" / day / "drafts"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8")
        return folder / name

    def passed_cite_check(self, day=None, explained=()):
        """What a passing cite check leaves for the files as they are now, so a draft can be approved."""
        return support.passed_cite_check(self.repo / "runs", day or self.default_day, self.repo / "inputs", self.repo / "config", explained)

    def copy_day(self, name="second_day", source=None):
        """A second day in the copy of the repo: a copy of a day under another name."""
        shutil.copytree(str(self.repo / "inputs" / (source or self.default_day)), str(self.repo / "inputs" / name))
        return {"name": name}

    def all_text_under(self, folder):
        """{relative path: text} of every readable file under a folder."""
        found = {}
        for path in sorted(Path(folder).rglob("*")):
            if path.is_file():
                try:
                    found[path.relative_to(folder).as_posix()] = path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
        return found

    def machine_paths(self):
        """Every way this machine's copy of the repo can be written down."""
        return {str(self.repo), str(self.repo.resolve()), str(self.tmp), str(self.tmp.resolve())}

    def assertNoMachinePaths(self, text, what="the text"):
        for form in self.machine_paths():
            self.assertNotIn(form, text, "%s holds a path of this machine" % what)




class ServerCase(HttpCase):
    """A server on 127.0.0.1, a free port, and its own copy of the repo. self.api(...) calls it."""

    claude = None        # the executable the agent runner starts. None: one that does not exist.
    interval = 0.1       # how often the watcher looks, so tests do not wait long

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="premarket_app_"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.repo = copy_of_the_repo(self.tmp / "repo")
        self.register(*DECIDERS)
        self.start_server()

    def start_server(self, claude=None):
        self.running = create_server(self.repo, 0, claude=claude or self.claude or str(self.tmp / "no-such-claude"),
                                     interval=self.interval).start()
        self.addCleanup(self.running.stop)
        self.app = self.running.app
        self.app.agent.signed_in = lambda program: True   # a stand-in claude is never asked who is signed in
        self.app.agent.claude_version = lambda program: (2, 1, 300)   # nor which version it is
        self.port = self.app.port
        self.base = self.running.url

    def settle(self, day="lab_day"):
        """Wait until the watcher has seen the day as it is, and has told every page about it."""
        watcher = self.app.watcher
        wait_for(lambda: watcher._seen is not None and watcher._seen.get(day, "") == self.app.run_version(day)
                 and day not in watcher._waiting, timeout=10, pause=0.02)

    def run_day(self, day="lab_day", until=6, phase="auto"):
        answer = self.post("/api/runs/%s/engine" % day, {"until": until, "phase": phase})
        self.assertEqual(answer.status, 200, answer.text)
        return answer.json


def fake_claude(folder, lines, code=0, pause=0.0, hold=False, error_text=""):
    """A stand-in for `claude` in `folder`: prints the lines, records how it was called, exits with `code`.

    A line may be a dict {"line": "...", "hook": {...}}: the fake then also writes that record to runs/.activity.jsonl
    right after the line, as the guard hook does for a tool call (hook_first=True: right before it).
    hold=True keeps it running until the file `release` appears in the folder, or until it is stopped."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "plan.json").write_text(json.dumps({"lines": lines, "code": code, "pause": pause, "hold": hold,
                                                  "error": error_text}), encoding="utf-8")
    (folder / "claude.py").write_text('''import json, os, sys, time
here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "seen.json"), "w") as seen:
    json.dump({"argv": sys.argv[1:], "cwd": os.getcwd(), "pid": os.getpid(), "headless": os.environ.get("PREMARKET_HEADLESS"),
               "environment": {name: value for name, value in os.environ.items() if name.startswith(("CLAUDE_", "PREMARKET_"))}}, seen)
plan = json.load(open(os.path.join(here, "plan.json")))


def hook_line(record):
    """What the guard hook does for a tool call: one line in runs/.activity.jsonl of the folder it runs in."""
    os.makedirs("runs", exist_ok=True)
    with open(os.path.join("runs", ".activity.jsonl"), "a") as log:
        log.write(json.dumps(record) + "\\n")


for entry in plan["lines"]:
    line, hook, first = (entry["line"], entry.get("hook"), entry.get("hook_first")) if isinstance(entry, dict) else (entry, None, False)
    if hook and first:
        hook_line(hook)
    sys.stdout.write(line + "\\n")
    sys.stdout.flush()
    if hook and not first:
        hook_line(hook)
    time.sleep(plan["pause"])
if plan["error"]:
    sys.stderr.write(plan["error"] + "\\n")
    sys.stderr.flush()
while plan["hold"] and not os.path.exists(os.path.join(here, "release")):
    time.sleep(0.05)
sys.exit(plan["code"])
''', encoding="utf-8")
    program = folder / "claude"
    program.write_text('#!/bin/sh\nexec "%s" "%s" "$@"\n' % (sys.executable, folder / "claude.py"), encoding="utf-8")
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    return program


def seen_by(program):
    """How the fake claude was called: {"argv": [...], "cwd": "..."}."""
    return json.loads((Path(program).parent / "seen.json").read_text(encoding="utf-8"))


def use_stderr_quietly(case):
    """The handler prints a traceback to the terminal for a bug. A test that makes one on purpose keeps it quiet."""
    import io
    from contextlib import redirect_stderr
    sink = io.StringIO()
    manager = redirect_stderr(sink)
    manager.__enter__()
    case.addCleanup(manager.__exit__, None, None, None)
    return sink


def is_posix():
    return os.name == "posix"
