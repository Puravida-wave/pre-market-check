"""The app: everything the requests share. One App serves one repo folder."""
from __future__ import annotations

import os
import secrets
import threading
from pathlib import Path

from premarket.core import story
from premarket.days.version import run_version
from premarket.days.reading import read_json
from premarket.practice.activity import ActivityStore, Bus
from premarket.practice.agent import AgentRunner
from premarket.practice.common import ApiError, Scrubber
from premarket.practice.readiness import Readiness
from premarket.practice.terminal import Terminal
from premarket.practice.watch import Watcher

WEBAPP_DIST = ("practice-web", "dist")
REPO_ROOT = Path(__file__).resolve().parents[2]   # the folder this code runs from


def read_workflow(root):
    """workflow.json of a repo folder as a dict that has its steps, or the refusal that says it is missing or not valid."""
    document = read_json(Path(root) / "workflow.json")
    if not isinstance(document, dict) or not isinstance(document.get("steps"), list):
        raise ApiError(503, "workflow_missing", "workflow.json is missing or is not valid in this folder.")
    return document


def hosts_of(port):
    """The two Host headers a request to this server may carry: 127.0.0.1 and localhost, each with the port."""
    return ("127.0.0.1:%d" % port, "localhost:%d" % port)


def origins_of(port):
    """The two Origin headers a page of this server may carry."""
    return tuple("http://" + host for host in hosts_of(port))


class DayLocks:
    """One lock for each day. Two requests never run the engine, or change the files, of the same day at once."""

    def __init__(self):
        self._locks = {}
        self._guard = threading.Lock()

    def of(self, name):
        """The lock of one day, made the first time it is asked for."""
        with self._guard:
            if name not in self._locks:
                self._locks[name] = threading.RLock()
            return self._locks[name]


class App:
    real_record = False     # the workshop tells a story: a hold or trade keeps the story's time as `at`

    def __init__(self, root, claude=None, interval=0.5):
        """root is the repo folder: inputs/, runs/, agent.json and the engine's own code all live in it."""
        given = os.path.abspath(str(root))   # the way the caller wrote the folder: /var/x, where the real one is /private/var/x
        self.root = Path(root).resolve()
        self.inputs = self.root / "inputs"
        self.runs = self.root / "runs"
        self.dist = self.root.joinpath(*WEBAPP_DIST)
        self.token = secrets.token_urlsafe(32)
        self.port = None
        self.places = None      # the places that run in this process, when this app runs beside another (premarket/practice/places.py)
        self.closing = threading.Event()
        self.scrub = Scrubber(self.root, given, REPO_ROOT)
        self.bus = Bus()
        self.store = ActivityStore(self)
        self.agent = AgentRunner(self, claude or os.environ.get("PREMARKET_CLAUDE") or "claude")
        self.terminal = Terminal(self)
        self.readiness = Readiness(self)
        self.handover_lock = threading.RLock()     # one request writes the handover note at a time
        self.write_lock = threading.RLock()
        self._day_locks = DayLocks()
        self.watcher = Watcher(self, interval)

    # ---- locks ----------------------------------------------------------------------------------------
    def day_lock(self, name):
        """One lock per day. Two requests never run the engine, or change the files, of the same day at once."""
        return self._day_locks.of(name)

    def run_version(self, name):
        """The version of a day's run: its files, and the agent's state when it has been working on the day. A day the
        agent has not worked on has the plain version of its files."""
        return run_version(self.runs, name, self.agent.version_part(name))

    # ---- small answers --------------------------------------------------------------------------------
    def story_moment(self, name, day=None):
        """The story's time of one thing a person records ("draft_decision"), or None. The workshop app tells it on every day."""
        return story.moment(self.root / "config", name)

    def known_days(self):
        from premarket.practice.days import day_names
        return set(day_names(self))

    def workflow(self):
        return read_workflow(self.root)

    # ---- life cycle -----------------------------------------------------------------------------------
    def bind(self, port):
        self.port = port

    def start(self):
        self.watcher.look()      # the first look: the baseline for changes, and the end of an old activity log
        self.watcher.start()

    def stop(self):
        self.closing.set()
        self.watcher.stop()
        self.agent.shutdown()
        self.terminal.stop()      # the shell and what it started go with the app

    @property
    def hosts(self):
        return hosts_of(self.port)

    @property
    def origins(self):
        return origins_of(self.port)
