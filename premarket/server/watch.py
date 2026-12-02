"""The watcher: one background thread that looks twice a second at what changed on disk.

It does two things. It tells every open page when something under runs/<day>/ changed, and it picks up the new
lines the guard hook wrote to runs/.activity.jsonl. It polls the clock and the file sizes, nothing else, so it needs
no third-party watcher and works the same on every system."""
from __future__ import annotations

import hashlib
import os
import sys
import threading

from premarket.server.activity import LogTail
from premarket.server.common import NAME

MAX_FILES = 5000   # a run folder this big is not a run folder: stop counting
EMPTY = hashlib.sha1(repr([]).encode()).hexdigest()[:12]   # the version of a day that has no run folder


def run_version(runs_dir, name, extra=None):
    """A short text that changes whenever any file under runs/<name>/ is added, removed, changed or resized.

    extra is whatever else the picture of the day depends on, such as whether the agent is working on it."""
    base = os.path.join(str(runs_dir), name)
    entries = []
    for folder, subfolders, files in os.walk(base):
        subfolders.sort()
        for filename in sorted(files):
            if filename.startswith(".tmp-"):
                continue   # a file being written: its final name is what counts
            try:
                info = os.stat(os.path.join(folder, filename))
            except OSError:
                continue   # gone between the listing and the look
            entries.append((os.path.relpath(os.path.join(folder, filename), base), info.st_mtime_ns, info.st_size))
            if len(entries) >= MAX_FILES:
                break
        if len(entries) >= MAX_FILES:
            break
    shown = repr(entries) if extra is None else repr((entries, extra))
    return hashlib.sha1(shown.encode()).hexdigest()[:12]


class Watcher(threading.Thread):
    PATIENCE = 6   # a folder that never goes quiet is announced after this many looks anyway

    def __init__(self, app, interval=0.5):
        super().__init__(name="premarket-watcher", daemon=True)
        self.app = app
        self.interval = interval
        self._halt = threading.Event()
        self._seen = None        # {day: version} at the last look. None until the first look.
        self._waiting = {}       # {day: (quiet looks in a row, looks in all)} for a day that changed and is settling
        self._tail = LogTail(os.path.join(str(app.runs), ".activity.jsonl"))
        self._log_lock = threading.Lock()   # the watcher and the agent runner both read the log
        self._noted = {}         # {day: version} a page was given between two looks
        self._noted_lock = threading.Lock()
        self._warned = False

    def stop(self):
        self._halt.set()

    def note(self, name, version):
        """A page was just given this version of a day. If the day is no longer at it by the next look, even
        if the look never saw it, the page is told."""
        with self._noted_lock:
            self._noted[name] = version

    def run(self):
        while not self._halt.is_set():
            self.look()
            self._halt.wait(self.interval)

    def look(self):
        """One look at everything. A problem in one part never stops the other part, or the next look."""
        for part in (self.look_at_runs, self.look_at_log, self.app.agent.release):
            try:
                part()
            except Exception as problem:   # noqa: BLE001 - the watcher must outlive any one bad look
                if not self._warned:
                    self._warned = True
                    print("The file watcher hit a problem and keeps going: %s" % type(problem).__name__,
                          file=sys.stderr)

    def days_with_runs(self):
        try:
            return sorted(entry.name for entry in os.scandir(str(self.app.runs))
                          if entry.is_dir(follow_symlinks=False) and NAME.fullmatch(entry.name))
        except OSError:
            return []

    def look_at_runs(self):
        names = set(self.days_with_runs()) | set(self._seen or ())
        working = self.app.agent.version_part(None)   # the day the agent has been working on: its steps change when it starts and ends
        if working is not None:
            names.add(working[0])
        now = {name: self.app.run_version(name) for name in sorted(names)}
        if self._seen is None:
            self._seen = now   # the first look is the baseline: nothing has "changed" yet
            return
        with self._noted_lock:
            noted, self._noted = self._noted, {}
        for name in sorted(set(now) | set(self._seen) | set(self._waiting) | set(noted)):
            version = now.get(name, EMPTY)
            moved = version != self._seen.get(name, EMPTY) or version != noted.get(name, version)
            if moved or name in self._waiting:
                quiet, looks = self._waiting.get(name, (0, 0))
                quiet = 0 if moved else quiet + 1
                looks += 1
                # Announce once the folder has been quiet for one look, so one engine run is one announcement.
                # A folder that never goes quiet is announced after PATIENCE looks anyway. A change that went
                # back to what it was is announced too: a page may have read the folder in between.
                if quiet >= 1 or looks >= self.PATIENCE:
                    self._waiting.pop(name, None)
                    self.app.bus.publish("change", {"scenario": name, "version": version})
                else:
                    self._waiting[name] = (quiet, looks)
        self._seen = now

    def start_the_feed_again(self):
        """Empty the feed and read the hook's log from its start when it is there again. Returns the number the next event gets.
        It waits for a look at the log that is under way, so no line of the old log is put back after the feed is emptied."""
        with self._log_lock:
            self._tail.forget()
            return self.app.store.clear()

    def look_at_log(self):
        """Take in the lines the hook has written since the last look. Safe to call from any thread."""
        with self._log_lock:
            for record in self._tail.read():
                self.app.store.from_hook(record)
