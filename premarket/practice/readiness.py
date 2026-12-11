"""Step 0, Set up: is this laptop and this folder ready for the session? The checks `./pm ready` makes, the quick ones.

`GET /api/ready` answers `{"checks": [{"key", "ok", "level", "text"}], "summary": "READY | ..."}` from premarket/launch/ready.py, the
same functions the command line uses. The slow checks (the engine run, the app's port) are not made here. The answer is kept
for 20 seconds, because the screen asks again and again; `?fresh=1` asks the folder again."""
from __future__ import annotations

import os
import shutil
import threading
import time

from premarket.launch import headless, ready, signin

KEPT_FOR = 20.0
FRESH = ("1", "true", "yes")


class Readiness:
    """The checks of the set-up screen, kept for a few seconds. The collaborators are attributes, so a test can describe a laptop."""

    def __init__(self, app, ttl=KEPT_FOR):
        self.app = app
        self.ttl = ttl
        self.guard = headless.guard_trouble          # guard(root): what is wrong with the guard hook, or None
        self.which = shutil.which                    # which(name): where a program is, or None
        self.claude_version = signin.claude_version  # claude_version(program): (major, minor, patch) of Claude Code, or None
        self._lock = threading.Lock()
        self._kept = None                            # (answer, taken at)

    def get(self, fresh=False):
        with self._lock:
            if not fresh and self._kept and time.monotonic() - self._kept[1] < self.ttl:
                return self._kept[0]
            answer = self._build()
            self._kept = (answer, time.monotonic())
            return answer

    def _build(self):
        # The program the app would start for the agent, which is the one to ask about: PREMARKET_CLAUDE or `claude`.
        environ = dict(os.environ, PREMARKET_CLAUDE=self.app.agent.executable)
        results = ready.run_quick(self.app.root, self.guard, self.which, environ, self.app.agent.signed_in, self.claude_version)
        return {"checks": [{"key": key, "ok": level != ready.FIX, "level": level.lower(), "text": text}
                           for key, _, level, text, _ in results],
                "summary": ready.last_line([(name, level, text, fact) for _, name, level, text, fact in results])}


def get_ready(app, query):
    return app.readiness.get(query.get("fresh") in FRESH)
