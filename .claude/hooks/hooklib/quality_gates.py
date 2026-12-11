"""The quick gates of scripts/check_dashboard.py that the quality check runs before a stop: `shape` for a Python file, `types` for a .ts or .tsx
file, run once for one state of the files, and not at all on a busy machine."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from typing import Dict, Optional, Sequence

from .quality_base import CannotRun, ROOT

CHECK_FILE = "scripts/check_dashboard.py"
GATES = (("shape", (".py",)), ("types", (".ts", ".tsx")))
GATE_SECONDS = 100
TAIL_LINES = 25
BUSY_PER_CORE = 2.0


def busy() -> bool:
    """True when the machine's load is above what its cores carry: the gates are then left to the whole run."""
    try:
        limit = float(os.environ.get("QUALITY_MAX_LOAD_PER_CORE") or BUSY_PER_CORE)
        return os.getloadavg()[0] > limit * (os.cpu_count() or 1)
    except (OSError, ValueError):
        return False


def table_of(output: str) -> Dict[str, str]:
    """The table that scripts/check_dashboard.py ends with: {gate name: its result}. Empty when the output has none."""
    table: Dict[str, str] = {}
    after_rule = False
    for line in output.splitlines():
        if after_rule and not line.strip():
            break
        pair = re.split(r"\s{2,}", line.strip()) if after_rule else []
        if len(pair) == 2:
            table[pair[0]] = pair[1]
        after_rule = after_rule or line.startswith("-----")
    return table


def run_gates(gates: Sequence[str]) -> Optional[str]:
    """Run the gates of scripts/check_dashboard.py: None when they pass, or the last lines of what they said when one is red."""
    check = ROOT / CHECK_FILE
    if not check.is_file():
        raise CannotRun("%s is not here" % CHECK_FILE)
    command = [sys.executable, str(check), "--only", ",".join(gates), "--lines", str(TAIL_LINES)]
    try:
        done = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True, timeout=GATE_SECONDS,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
    except subprocess.TimeoutExpired:
        raise CannotRun("the gates %s took more than %d seconds" % (", ".join(gates), GATE_SECONDS))
    if done.returncode not in (0, 1):
        raise CannotRun("%s ended with %d: %s" % (CHECK_FILE, done.returncode, (done.stdout.strip().splitlines() or [""])[-1][:200]))
    table = table_of(done.stdout)
    if done.returncode == 0:
        return None
    if "failed" not in table.values():
        left = ", ".join("%s: %s" % (name, result) for name, result in table.items() if result != "passed")
        raise CannotRun("the gates did not run to the end (%s)" % (left or "no table of results"))
    return "\n".join(done.stdout.rstrip().splitlines()[-TAIL_LINES:])
