"""The rules the quality check says to the agent: which code judges a Python file (the App's own rules of the shape of its server and its tests, in
app/backend/tests/shape/rules), which code judges a file of the screens (node, through Vite, in app/frontend), and what they find in one file.
Nothing is copied: the code of the App's tests is loaded and asked."""
from __future__ import annotations

import importlib
import json
import shutil
import subprocess
import sys
from typing import Any, List

from .quality_base import CannotRun, ROOT

RULES_FOLDER = "app/backend/tests"        # the package `shape` is in it: it is first found here, never merged with another
RULES_FILE = "app/backend/tests/shape/rules/judge.py"
RULES_MODULE = "shape.rules.judge"
HELPERS_MODULE = "shape.rules.files"
SCRIPTS = "app/frontend/src/"
FRONTEND = "app/frontend"
LOADER = "app/frontend/scripts/judge.run.mjs"
EDIT_SECONDS = 10


def rules_module(name: str = RULES_MODULE) -> Any:
    """A module of the App's rules (the judge, or the one that finds the helpers of the tests), imported from app/backend/tests. Raises CannotRun if
    it is not here, or cannot be loaded: the App's rules need Python 3.11, as app/backend does."""
    if not (ROOT / RULES_FILE).is_file():
        raise CannotRun("%s is not here" % RULES_FILE)
    if str(ROOT / RULES_FOLDER) not in sys.path:
        sys.path.insert(0, str(ROOT / RULES_FOLDER))
    try:
        return importlib.import_module(name)
    except ImportError as problem:
        raise CannotRun("the App's rules could not be loaded: %s" % problem)


def a_helper_or_unreadable(relative: str) -> bool:
    """True when the module is a helper of the App's tests. A test that does not parse cannot be read for its imports: the judge then says so, so it is judged."""
    try:
        return bool(rules_module(HELPERS_MODULE).is_a_repo_helper(relative))
    except SyntaxError:
        return True


def judge_python(relative: str) -> List[str]:
    """What a Python file breaks, by the App's judge (app/backend/tests/shape/rules/judge.py)."""
    return list(rules_module().judge_source(relative, (ROOT / relative).read_text(encoding="utf-8")))


def judge_script(relative: str) -> List[str]:
    """What a file under app/frontend/src breaks, whatever its ending, by src/rules/judge.ts, loaded by Vite and run by node: no test runner."""
    node = shutil.which("node")
    if node is None or not (ROOT / LOADER).is_file() or not (ROOT / FRONTEND / "node_modules" / "vite").is_dir():
        raise CannotRun("node, %s or %s/node_modules is not here, so the rules of the screens are left to the check before stopping" % (LOADER, FRONTEND))
    text = (ROOT / relative).read_text(encoding="utf-8")
    try:
        done = subprocess.run([node, str(ROOT / LOADER), relative[len(SCRIPTS):]], input=text, cwd=str(ROOT / FRONTEND),
                              capture_output=True, text=True, timeout=EDIT_SECONDS)
    except subprocess.TimeoutExpired:
        raise CannotRun("the rules of the screens did not answer in %d seconds, so they are left to the check before stopping" % EDIT_SECONDS)
    if done.returncode != 0:
        raise CannotRun("the rules of the screens failed: %s" % (done.stderr.strip().splitlines() or ["no reason given"])[0][:200])
    return [SCRIPTS + line for line in json.loads(done.stdout)]


def judge(relative: str) -> List[str]:
    """Every place the file breaks a rule that judges one file alone, as `path:line  sentence  (what was found)`."""
    if relative.endswith(".py"):
        return judge_python(relative)
    if relative.startswith(SCRIPTS):
        return judge_script(relative)
    return []
