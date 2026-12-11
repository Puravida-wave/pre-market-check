"""Run vitest for a gate of scripts/check_dashboard.py, and fail the gate when a test did not really run.

    cd app/frontend && NODE_ENV=test python3 ../../scripts/gate_runner.py vitest ARGUMENT...
    cd practice-web && NODE_ENV=test python3 ../scripts/gate_runner.py vitest src/shared/rules

It runs `node_modules/.bin/vitest run ARGUMENT...` in the folder it is started in, with a JSON report. A green count says that tests passed. It
does not say that every test ran. So the report is read by the judge of app/frontend (`node scripts/judge.run.mjs --report`, run in app/frontend,
whichever web folder vitest ran in), and the gate fails when a test was skipped or marked todo, when a place declares a test and has no result,
and when nothing ran. A failure is named as the rules name it: `path:line  the sentence  (what was found)`. pytest needs no runner: tests/ran.py
of app/backend judges it in-process. Standard library only, Python 3.9 or later. docs/dashboard/harness.md says the rest.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import List, Optional, Sequence, TextIO

NO_REPORT = "vitest wrote no report, so what ran cannot be told."
NO_JUDGE = "could not read the report: node or the judge of app/frontend (src/rules/ran.ts) did not answer."
USAGE = "usage: python3 scripts/gate_runner.py vitest ARGUMENT...\n"
VITEST = "node_modules/.bin/vitest"
NODE = "node"
JUDGE = Path(__file__).resolve().parents[1] / "app" / "frontend"   # the folder the judge runs in
LOADER = "scripts/judge.run.mjs"


def problems_of_report(report: str) -> Optional[List[str]]:
    """The failure lines of a vitest JSON report, as the judge of app/frontend says them. None when the judge could not be asked."""
    try:
        asked = subprocess.run([NODE, LOADER, "--report"], cwd=str(JUDGE), input=report, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               universal_newlines=True, errors="replace")
    except OSError:
        return None
    return list(json.loads(asked.stdout)) if asked.returncode == 0 else None


def run_vitest(arguments: Sequence[str], stream: TextIO) -> int:
    """Run vitest with these arguments, here, and read its JSON report: 0 when it passed and every test that is declared ran as itself, else 1."""
    with tempfile.TemporaryDirectory(prefix="gate-runner-") as folder:
        report = Path(folder) / "report.json"
        command = [VITEST, "run", *arguments, "--reporter=default", "--reporter=json", "--outputFile.json=%s" % report, "--includeTaskLocation"]
        ran = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, errors="replace")
        stream.write(ran.stdout)
        if not report.is_file():
            stream.write("%s  %s  (exit code %d)\n" % (VITEST, NO_REPORT, ran.returncode))
            return 1
        problems = problems_of_report(report.read_text(encoding="utf-8"))
    if problems is None:
        stream.write("%s  %s\n" % (LOADER, NO_JUDGE))
        return 1
    for line in problems:
        stream.write("%s\n" % line)
    return 0 if ran.returncode == 0 and not problems else 1


def main(argv: Optional[Sequence[str]] = None, stream: Optional[TextIO] = None) -> int:
    """Run vitest with the arguments after the word `vitest`. 2 when the first word is not `vitest`, or nothing is given to run."""
    arguments = list(sys.argv[1:] if argv is None else argv)
    if len(arguments) < 2 or arguments[0] != "vitest":
        sys.stderr.write(USAGE)
        return 2
    return run_vitest(arguments[1:], stream or sys.stdout)


if __name__ == "__main__":
    sys.exit(main())
