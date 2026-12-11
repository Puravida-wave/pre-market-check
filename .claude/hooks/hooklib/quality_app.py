"""Which files are the App's code, for the quality check: a path of the repo, from the repo's root, that the rules judge or the gates check. They
are app/backend (Python), app/frontend/src, the shared library and Practice's screens (practice-web/src: only the type check before a stop
looks at them), premarket/practice/child.py and the script of the gates. Everything else is let by."""
from __future__ import annotations

import os
import re
from typing import Any, Dict, Optional

from .quality_base import EDIT_TOOLS, ROOT
from .quality_rules import a_helper_or_unreadable

PRACTICE_CHILD = "premarket/practice/child.py"      # starts the App: judged by the engine's one rule, that it never imports the App
PRACTICE_SCREENS = "practice-web/src/"              # the shared library and Practice's screens: no rule after an edit, the type check before a stop
DASHBOARD_CODE = re.compile(                          # the two names above, as a pattern: tests/hooks/test_quality.py holds the two to each other
    r"app/backend/(?!(?:.*/)?(?:\.venv|node_modules|__pycache__)/).+\.py|app/frontend/src/(?!(?:.*/)?node_modules/).+"
    r"|premarket/practice/child\.py|practice-web/src/.+"
    r"|scripts/check_dashboard\.py")
A_MODULE_OF_THE_TESTS = re.compile(r"tests/\w+\.py")   # a helper of the App's tests is found by what the tests import: the rules module says which


def dashboard_path(given: str, cwd: object) -> Optional[str]:
    """The path of a dashboard code file from the repo's root, or None for any other file, or for one outside the repo."""
    base = cwd if isinstance(cwd, str) and cwd else str(ROOT)
    relative = os.path.relpath(os.path.realpath(os.path.join(base, given)), str(ROOT)).replace(os.sep, "/")
    if DASHBOARD_CODE.fullmatch(relative):
        return relative
    return relative if A_MODULE_OF_THE_TESTS.fullmatch(relative) and a_helper_or_unreadable(relative) else None


def edited_file(call: Dict[str, Any]) -> Optional[str]:
    """The dashboard code file an edit tool changed, or None when the call is no edit or the file is not dashboard code."""
    fields = call.get("tool_input")
    if call.get("tool_name") not in EDIT_TOOLS or not isinstance(fields, dict):
        return None
    given = fields.get("file_path") or fields.get("notebook_path")
    return dashboard_path(given, call.get("cwd")) if isinstance(given, str) and given else None
