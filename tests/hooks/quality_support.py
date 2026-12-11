"""What the tests of the quality hook (test_quality_hook.py, test_quality.py) share: a temporary project with the hook, a copy of the App's own
rules (app/backend/tests/shape/rules) and stand-ins for node and for scripts/check_dashboard.py, which write down that they ran, and the hook
asked the way Claude Code asks it. The App's rules need Python 3.11, as app/backend does: THE_APPS_PYTHON leaves the tests that ask them out below
it, the one place this suite switches a test off by version (the engine's CI lists what it skipped on Python 3.9)."""
from __future__ import annotations

import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any, List, NamedTuple
from unittest import mock

import support

REPO = support.REPO_ROOT
HOOKS = REPO / ".claude" / "hooks"
SHAPE = Path("app", "backend", "tests", "shape", "rules")
SERVER = "app/backend/desk/views/morning.py"
SCREEN = "app/frontend/src/lib/gap.ts"
TEST_FILE = "app/backend/tests/test_morning.py"
CLEAN = '"""A view."""\nfrom __future__ import annotations\n'
BARE = CLEAN + "\ntry:\n    x()\nexcept:\n    raise\n"
NO_ASSERT = CLEAN + "\n\nclass T:\n    def test_a(self):\n        run()\n"
NODE = '#!/bin/sh\necho "$@" >> %(marks)s/node.log\ncat > %(marks)s/node.in\n%(body)s\n'
NODE_ANSWERS = "cat %(marks)s/node.out\nexit $(cat %(marks)s/node.code)"
CHECK = ('import sys\nfrom pathlib import Path\nmarks = Path(%r)\nwith open(str(marks / "check.log"), "a") as log:\n'
         '    log.write(" ".join(sys.argv[1:]) + "\\n")\nprint((marks / "check.out").read_text())\nsys.exit(int((marks / "check.code").read_text()))\n')
RULES_THAT_NOTE_THEIR_LOADING = 'open(%r, "a").write("loaded\\n")\n\n\ndef judge_source(relative, text):\n    return []\n'
TABLE = "\nGate                               Result\n----------------------------------------------------\n%s\n\n0 of 1 gates passed.\n"
RED_LINES = ("[ 3/13] The server's shape\n    python3 -m pytest tests/shape   failed (8.0 s)\n      FAIL: test_a_function_is_at_most_40_lines\n"
             + TABLE % "The server's shape                 failed")
THE_APPS_PYTHON = unittest.skipIf(sys.version_info < (3, 11), "the App's rules need Python 3.11, as app/backend does")


class Said(NamedTuple):
    """What the hook did: its exit code, and what it said on stderr and stdout."""
    code: int
    err: str
    out: str


def apps_rules() -> SimpleNamespace:
    """The App's own rules, imported from this repo: the sentences and the lists the hook's answers are compared with."""
    folder = str(REPO / "app" / "backend" / "tests")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    return SimpleNamespace(**{name: importlib.import_module("shape.rules." + name)
                              for name in ("exceptions", "files", "honest_tests", "judge", "reading", "safety", "size", "layers")})


class Project(unittest.TestCase):
    """A project folder with the hook, a copy of the App's rules and stand-ins; a folder for the marks they leave; a folder for the hook's note."""

    def setUp(self):
        base = Path(tempfile.mkdtemp(prefix="premarket_quality_")).resolve()
        self.addCleanup(shutil.rmtree, str(base), True)
        self.root, self.marks, self.state, self.bin, self.empty = (base / name for name in ("project", "marks", "state", "bin", "empty"))
        for folder in (self.root, self.marks, self.state, self.bin, self.empty):
            folder.mkdir()
        shutil.copytree(str(HOOKS), str(self.root / ".claude" / "hooks"), ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(str(REPO / SHAPE), str(self.root / SHAPE), ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(str(REPO / "app/backend/pyproject.toml"), str(self.put("app/backend/pyproject.toml")))
        self.put("app/frontend/scripts/judge.run.mjs", "")
        (self.root / "app/frontend/node_modules/vite").mkdir(parents=True)
        self.put("scripts/check_dashboard.py", CHECK % str(self.marks))
        self.node("[]")
        self.verdict(0)
        self.clock = 1_700_000_000.0

    # ---- the project, and the stand-ins -------------------------------------------------------------------
    def put(self, relative: str, text: str = "") -> Path:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def change(self, relative: str) -> None:
        """The file is written again, so that its state is another."""
        path = self.root / relative
        self.clock += 10
        path.write_text(path.read_text(encoding="utf-8") + "# again\n", encoding="utf-8")
        os.utime(str(path), (self.clock, self.clock))

    def node(self, answer: str, code: int = 0, body: str = NODE_ANSWERS) -> None:
        (self.marks / "node.out").write_text(answer, encoding="utf-8")
        (self.marks / "node.code").write_text(str(code), encoding="utf-8")
        script = self.bin / "node"
        script.write_text(NODE % {"marks": self.marks, "body": body % {"marks": self.marks}}, encoding="utf-8")
        script.chmod(0o755)

    def verdict(self, code: int, said: str = "") -> None:
        (self.marks / "check.code").write_text(str(code), encoding="utf-8")
        (self.marks / "check.out").write_text(said, encoding="utf-8")

    def ran(self, name: str) -> List[str]:
        path = self.marks / name
        return path.read_text(encoding="utf-8").splitlines() if path.is_file() else []

    def files(self) -> List[str]:
        return sorted(str(path.relative_to(self.root)) for path in self.root.rglob("*"))

    # ---- the hook, as Claude Code starts it ---------------------------------------------------------------
    def run_hook(self, call: Any, path: str = "", **env: str) -> Said:
        settings = dict(os.environ, TMPDIR=str(self.state), PATH=path or "%s%s%s" % (self.bin, os.pathsep, os.environ["PATH"]),
                        PYTHONDONTWRITEBYTECODE="1", QUALITY_MAX_LOAD_PER_CORE="1000000")
        done = subprocess.run([sys.executable, str(self.root / ".claude/hooks/quality.py")], input=call if isinstance(call, str) else json.dumps(call),
                              capture_output=True, text=True, env=dict(settings, **env), cwd=str(self.root), timeout=60)
        return Said(done.returncode, done.stderr, done.stdout)

    def edit(self, relative: str, tool: str = "Edit", session: str = "s1", **env: str) -> Said:
        field = "notebook_path" if tool == "NotebookEdit" else "file_path"
        return self.run_hook({"hook_event_name": "PostToolUse", "tool_name": tool, "session_id": session,
                              "tool_input": {field: str(self.root / relative)}}, **env)

    def stop(self, event: str = "Stop", session: str = "s1", active: bool = False, **env: str) -> Said:
        return self.run_hook({"hook_event_name": event, "session_id": session, "stop_hook_active": active}, **env)

    def hook_modules(self) -> SimpleNamespace:
        """The modules of the project's own hooklib, imported in this process, for the tests of what a subprocess would take too long to show."""
        hooks = str(self.root / ".claude" / "hooks")
        names = ("quality_base", "quality_decision", "quality_gates", "quality_rules", "quality_state")
        for patch in (mock.patch.object(sys, "path", [hooks] + sys.path), mock.patch.dict(sys.modules), mock.patch("tempfile.gettempdir", return_value=str(self.state)),
                      mock.patch.dict(os.environ, PATH="%s%s%s" % (self.bin, os.pathsep, os.environ["PATH"]))):
            patch.start()
            self.addCleanup(patch.stop)
        for loaded in [name for name in sys.modules if name == "hooklib" or name.startswith("hooklib.")]:
            del sys.modules[loaded]
        return SimpleNamespace(**{name[len("quality_"):]: importlib.import_module("hooklib." + name) for name in names})
