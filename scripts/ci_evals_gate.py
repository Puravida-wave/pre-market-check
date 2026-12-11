"""The evals gate: does the engine still give the answers the answer keys expect? No AI call, no network.

    python3 scripts/ci_evals_gate.py                          practice, then every other day that has an engine answer key
    python3 scripts/ci_evals_gate.py practice held_out        only the days you name
    python3 scripts/ci_evals_gate.py --runs-dir /tmp/gate     where the results go (default: a new temp folder)

For each day it runs the engine (`python3 -m premarket run <day>`, steps 1 to 6) and then scores it
(`python3 -m premarket score <day>`). Both are code only: they read inputs/ and evals/golden/ and write a folder of
results. `score` always exits 0 (its scorecard is the result), so this script reads the scorecard and fails when:

  - the engine does not run;
  - the day has an engine answer key (evals/golden/<day>.engine.json) and the scorecard does not say every check
    state and every item state is right, or lists a wrong one, or an item the key does not know;
  - the scorecard is missing the engine lines.

When the practice morning is among the days, the gate also scores its saved run, docs/example-runs/practice, against the day's
reference answer (evals/reference/practice.agent.json) with premarket/days/score.py: the saved run must keep scoring in full. That is the
agent's side of the answer, checked with no model: the findings are a file, and the reference answer is a file.

Each key says the settings it is scored with (the borrow limit, for one), and `score` puts them in a temporary copy of
config/, so the gate never depends on the limit the desk has set. A key may also carry the answers of the engine with the
approval-ratio rule taken out, to be built by hand (`lab unbuild 3`): the engine must match one whole set of answers, the
finished one or the unbuilt one, and the gate says which. A day with no engine key is run and checked for an evidence file,
and the gate says so. It does not pass or fail on a score it cannot make.

It never scores the agent: that needs findings, which only a person's session makes. `judge` calls a model and is not here.
Standard library only, Python 3.9 or later. The exit code is 0 when every day passes, 1 when one fails.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from premarket.days import score  # noqa: E402
PRACTICE = "practice"          # the workshop's morning: it goes first
GOLDEN = REPO_ROOT / "evals" / "golden"
CHECK_LINE = re.compile(r"^Engine check states\s+(\d+)/(\d+)\s*$", re.MULTILINE)
ITEM_LINE = re.compile(r"^Engine item states\s+(\d+)/(\d+)\s*$", re.MULTILINE)


def default_days():
    """The practice morning, then every day with an engine answer key (held_out among them), by name."""
    keyed = sorted(path.name[:-len(".engine.json")] for path in GOLDEN.glob("*.engine.json"))
    return [PRACTICE] + [day for day in keyed if day != PRACTICE]


def clean_environment():
    """The marks a scheduled job gives its processes (a time of day, nobody watching) are not for a gate."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    for mark in ("PREMARKET_AT", "PREMARKET_HEADLESS"):
        env.pop(mark, None)
    return env


def engine(*args):
    """Run one engine command in the repo. Returns (exit code, output)."""
    done = subprocess.run([sys.executable, "-m", "premarket"] + list(args), cwd=str(REPO_ROOT), env=clean_environment(),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, timeout=300)
    return done.returncode, done.stdout


def engine_section(scorecard):
    """The lines of the scorecard that belong to the engine: from its first line to the blank line that ends them."""
    lines = scorecard.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("Engine")), None)
    if start is None:
        return []
    section = []
    for line in lines[start:]:
        if not line.strip():
            break
        section.append(line)
    return section


def judge_scorecard(scorecard):
    """(ok, one line) for the engine part of a scorecard whose day has an engine key."""
    checks, items = CHECK_LINE.search(scorecard), ITEM_LINE.search(scorecard)
    if not checks or not items:
        return False, "the scorecard has no engine lines: %s" % " | ".join(engine_section(scorecard) or ["(none)"])
    right_checks, total_checks = int(checks.group(1)), int(checks.group(2))
    right_items, total_items = int(items.group(1)), int(items.group(2))
    detail = "check states %d/%d, item states %d/%d" % (right_checks, total_checks, right_items, total_items)
    if "unbuilt answers" in scorecard:
        detail += " (scored against the unbuilt answers: the approval-ratio rule is taken out here)"
    problems = [line.strip() for line in engine_section(scorecard) if line.startswith("  - ")]
    if right_checks != total_checks or right_items != total_items or problems or total_checks == 0 or total_items == 0:
        return False, "%s%s" % (detail, "".join("\n      " + problem for problem in problems))
    return True, detail


def gate_day(day, runs_dir):
    """Returns (ok, one line, output of the failing command or '')."""
    code, text = engine("run", day, "--runs-dir", str(runs_dir))
    if code != 0:
        return False, "the engine did not run (exit %d)" % code, text
    if not (runs_dir / day / "evidence.json").is_file():
        return False, "the engine ran but wrote no evidence.json", text
    code, scorecard = engine("score", day, "--runs-dir", str(runs_dir))
    if code != 0:
        return False, "score did not run (exit %d)" % code, scorecard
    if not (GOLDEN / ("%s.engine.json" % day)).is_file():
        return True, "engine ran, no engine answer key for this day (not scored)", ""
    ok, line = judge_scorecard(scorecard)
    return ok, line, "" if ok else scorecard


def gate_example_run(root=REPO_ROOT):
    """(ok, one line): the saved run of the practice morning scores in full against the day's reference answer. No model."""
    path = Path(root) / "docs" / "example-runs" / PRACTICE / "findings.json"
    try:
        findings = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        return False, "the saved run's findings cannot be read (%s)" % (getattr(problem, "strerror", None) or type(problem).__name__)
    scored = score.score_against_reference(root, PRACTICE, findings)
    if scored is None:
        return False, "there is no reference answer for the practice morning (evals/reference/%s.agent.json)" % PRACTICE
    tally, short = scored
    if short:
        return False, "the saved run does not score in full against the reference answer: %s" % ", ".join(short)
    return True, "the saved run scores in full against the reference answer: %d findings with the right outcome and owner" % tally["findings_total"]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the engine on some days and score it against the engine answer keys.")
    parser.add_argument("days", nargs="*", help="day names under inputs/ (default: %s)" % " ".join(default_days()))
    parser.add_argument("--runs-dir", default=None, help="folder for the results (default: a new temp folder)")
    args = parser.parse_args(argv)
    days = args.days or default_days()
    runs_dir = Path(args.runs_dir) if args.runs_dir else Path(tempfile.mkdtemp(prefix="premarket_gate_"))
    runs_dir.mkdir(parents=True, exist_ok=True)

    rows, failed = [], False
    for day in days:
        ok, line, output = gate_day(day, runs_dir.resolve())
        failed = failed or not ok
        rows.append((day, ok, line))
        print("%-4s %-14s %s" % ("ok" if ok else "FAIL", day, line))
        if output:
            print("\n".join("      " + text for text in output.rstrip().splitlines()[-40:]))
    if PRACTICE in days:
        ok, line = gate_example_run()
        failed = failed or not ok
        rows.append(("example run", ok, line))
        print("%-4s %-14s %s" % ("ok" if ok else "FAIL", "example run", line))
    print()
    print("Scorecards and evidence: %s" % runs_dir)

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as handle:
            handle.write("### Evals gate\n\n| Day | Result | Detail |\n|---|---|---|\n")
            for day, ok, line in rows:
                handle.write("| %s | %s | %s |\n" % (day, "pass" if ok else "FAIL", line.replace("\n", " ").replace("|", "/")))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
