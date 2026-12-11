"""The version of a day's run folder: a short text that changes when any file under runs/<day>/ does. Both apps use it, so a page knows
when to read again."""
from __future__ import annotations

import hashlib
import os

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
