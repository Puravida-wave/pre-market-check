"""The app: everything the requests share. One App serves one repo folder."""
from __future__ import annotations

import os
import secrets
import threading
from pathlib import Path

from premarket.reading import read_json
from premarket.server.activity import ActivityStore, Bus
from premarket.server.agent import AgentRunner
from premarket.server.common import ApiError, Scrubber
from premarket.server.readiness import Readiness
from premarket.server.terminal import Terminal
from premarket.server.watch import Watcher, run_version

WEBAPP_DIST = ("premarket", "webapp", "dist")
REPO_ROOT = Path(__file__).resolve().parents[2]   # the folder this code runs from


class App:
    def __init__(self, root, claude=None, interval=0.5):
        """root is the repo folder: inputs/, runs/, agent.json and the engine's own code all live in it."""
        given = os.path.abspath(str(root))   # the way the caller wrote the folder: /var/x, where the real one is /private/var/x
        self.root = Path(root).resolve()
        self.inputs = self.root / "inputs"
        self.runs = self.root / "runs"
        self.dist = self.root.joinpath(*WEBAPP_DIST)
        self.token = secrets.token_urlsafe(32)
        self.port = None
        self.closing = threading.Event()
        self.scrub = Scrubber(self.root, given, REPO_ROOT)
        self.bus = Bus()
        self.store = ActivityStore(self)
        self.agent = AgentRunner(self, claude or os.environ.get("PREMARKET_CLAUDE") or "claude")
        self.terminal = Terminal(self)
        self.readiness = Readiness(self)
        self.handover_lock = threading.RLock()     # one request writes the handover note at a time
        self.write_lock = threading.RLock()
        self._day_locks = {}
        self._guard = threading.Lock()
        self.watcher = Watcher(self, interval)

    # ---- locks ----------------------------------------------------------------------------------------
    def day_lock(self, name):
        """One lock per day. Two requests never run the engine, or change the files, of the same day at once."""
        with self._guard:
            if name not in self._day_locks:
                self._day_locks[name] = threading.RLock()
            return self._day_locks[name]

    def run_version(self, name):
        """The version of a day's run: its files, and the agent's state when it has been working on the day. A day the
        agent has not worked on has the plain version of its files."""
        return run_version(self.runs, name, self.agent.version_part(name))

    # ---- small answers --------------------------------------------------------------------------------
    def known_days(self):
        from premarket.server.days import day_names
        return set(day_names(self))

    def workflow(self):
        document = read_json(self.root / "workflow.json")
        if not isinstance(document, dict) or not isinstance(document.get("steps"), list):
            raise ApiError(503, "workflow_missing", "workflow.json is missing or is not valid in this folder.")
        return document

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
        return ("127.0.0.1:%d" % self.port, "localhost:%d" % self.port)

    @property
    def origins(self):
        return tuple("http://" + host for host in self.hosts)
