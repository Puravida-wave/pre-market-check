"""Run every check that holds the desk App's code to its rules: the gates of docs/dashboard/contract.md ("The harness"), in its order.

    python3 scripts/check_dashboard.py                    run every gate
    python3 scripts/check_dashboard.py --list             name the gates and their commands, and run nothing
    python3 scripts/check_dashboard.py --only types,rules run only these gates (the keys --list shows)

The App is app/backend (FastAPI, its tests run by pytest) and app/frontend (React, its tests run by vitest); the shared rules and Practice's
type check are in practice-web. Every gate reports: a failing gate does not stop the next one, and a failing rule prints the file, the line
and its own sentence. A step that cannot run (a tool, a folder, a script or a Python package is not there) says what is missing and does not
pass, unless --allow-missing is given. The script installs nothing, uses no network and starts nothing on the apps' ports. CI runs the same
checks. The exit code is 0 when every gate passed and 1 when one did not. Standard library only, Python 3.9 or later.
docs/dashboard/harness.md says the rest.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import posixpath
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Callable, Dict, List, NamedTuple, Optional, Sequence, Set, TextIO, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND = "app/backend"
FRONTEND = "app/frontend"
BUNDLE = FRONTEND + "/dist"
RECORDED = "app/contract"
PRACTICE_WEB = "practice-web"     # the shared rules and Practice's type check, nothing else
TEMP = "{temp}"  # in a command or a need: the folder of this run, which every step that writes writes into
RUNNER = "scripts/gate_runner.py"     # what runs vitest for a gate, and fails it when a test did not run
JUDGE = FRONTEND + "/scripts/judge.run.mjs"   # what reads vitest's report for the runner
THE_TESTS_NEED = ("pytest", "fastapi", "httpx")   # what app/backend's tests import before any test runs: app/backend[dev] installs them
INSTALL_THE_APP = 'pip install -e "app/backend[dev]"'
PASSED = "passed"
FAILED = "failed"
TIMED_OUT = "timed out"
CANNOT = "could not run"
# The folders no agent reads (CLAUDE.md): the lint step leaves them out, so that no tool of this script reads them either.
NEVER_LINTED = ("evals/golden", "evals/reference", "feedback", "docs/example-runs", "workshop/finished")
# What a step asks a Python for: the packages it cannot import, by name. Asked of the `python3` the steps run, never of this script's own.
FIND = "import importlib.util, sys; print(' '.join(name for name in sys.argv[1:] if importlib.util.find_spec(name) is None))"


class Need(NamedTuple):
    """What a step needs before it can run. kind: "tool" (a program on PATH), "path" (a file or glob under the repo), "script" (an npm script
    of the step's folder), "module" (a package the step's python3 can import)."""
    kind: str
    what: str


@dataclass(frozen=True)
class Step:
    """One command, run from `folder` (under the repo) with these extra environment variables."""
    label: str
    command: Tuple[str, ...]
    folder: str = "."
    needs: Tuple[Need, ...] = ()
    env: Tuple[Tuple[str, str], ...] = ()


@dataclass(frozen=True)
class Gate:
    """One row of the table of docs/dashboard/contract.md: the key `--only` takes, the name the guide gives it, and the steps that hold it."""
    key: str
    name: str
    steps: Tuple[Step, ...]


class Result(NamedTuple):
    """How a step went: its status (passed, failed, timed out, could not run), the seconds it took, and what it said."""
    status: str
    seconds: float
    output: str


@dataclass(frozen=True)
class Run:
    """What the gates of one run share: the repo, the folder of the run, the limits, how a step is run, and where to write."""
    repo: Path
    temp: str
    timeout: int
    lines: int
    runner: Callable[..., Result]
    out: TextIO


# The folders of app/backend/tests that belong to a gate of their own. Every other test of app/backend/tests is "The server's tests", so a test
# file written anywhere else is in a gate the day it is written, and tests/gates (this script's own tests) is among them.
OWNED_FOLDERS = MappingProxyType({
    "attacks": "tests/attacks",
    "shape": "tests/shape",
    "join": "tests/join",
    "page": "tests/page",
    "guard": "tests/guard",
    "source": "tests/source",
    "principles": "tests/principles",
})


def pytest_step(key: str, label: str, *arguments: str, needs: Tuple[Need, ...] = ()) -> Step:
    """pytest in app/backend, judged by tests/ran.py (`--every-test-runs`: a test skipped, expected to fail or never collected fails the
    step), with a temp folder of the gate's own under this run's folder: two runs never share one, so one never deletes the other's copies."""
    command = ("python3", "-m", "pytest", "-q", "--every-test-runs", "--basetemp=%s/pytest-%s" % (TEMP, key)) + arguments
    modules = tuple(Need("module", name) for name in THE_TESTS_NEED)
    return Step(label, command, folder=BACKEND, needs=needs + (Need("tool", "python3"),) + modules)


def owned_step(key: str, *needs: Need) -> Step:
    """The tests of the folder a gate owns."""
    folder = OWNED_FOLDERS[key]
    return pytest_step(key, "pytest " + folder, folder, needs=(Need("path", "%s/%s" % (BACKEND, folder)),) + needs)


def server_step() -> Step:
    """Every test of app/backend/tests that no other gate owns."""
    ignored = tuple("--ignore=" + folder for folder in OWNED_FOLDERS.values())
    return pytest_step("server", "every other test of app/backend/tests", "tests", *ignored, needs=(Need("path", BACKEND + "/tests"),))


def vitest_step(web: str, label: str, *arguments: str) -> Step:
    """vitest from the web folder's own node_modules (never fetched), in the mode the tests need, run by the runner that fails a test that did
    not run. Every filter it names must hold a file."""
    named = [word for at, word in enumerate(arguments) if not word.startswith("-") and (at == 0 or arguments[at - 1] != "--exclude")]
    needs = tuple(Need("path", "%s/%s*" % (web, word)) for word in named) + (
        Need("path", web + "/node_modules/.bin/vitest"), Need("path", RUNNER), Need("path", JUDGE),
        Need("path", FRONTEND + "/node_modules/.bin/vite"), Need("tool", "node"))
    command = ("python3", posixpath.relpath(RUNNER, web), "vitest") + arguments
    return Step(label, command, folder=web, needs=needs, env=(("NODE_ENV", "test"),))


def typecheck_step(web: str, script: str) -> Step:
    """An npm script of a web folder that runs tsc: the script must be in its package.json, and tsc in its node_modules."""
    needs = (Need("tool", "npm"), Need("path", web + "/node_modules/.bin/tsc"), Need("script", script))
    return Step("npm run %s in %s" % (script, web), ("npm", "run", "--silent", script), folder=web, needs=needs)


def bundle_steps() -> Tuple[Step, ...]:
    """Build the page into this run's folder and compare it with the committed one: the committed bundle must be what the source builds."""
    built = TEMP + "/dist"
    committed = Need("path", BUNDLE + "/index.html")
    return (
        Step("build the page into a temporary folder", ("node_modules/.bin/vite", "build", "--outDir", built, "--emptyOutDir"), folder=FRONTEND,
             env=(("NODE_ENV", "production"),), needs=(Need("path", FRONTEND + "/node_modules/.bin/vite"), committed)),
        Step("the committed bundle is the one the source builds", ("python3", "scripts/check_dashboard.py", "--same-files", BUNDLE, built),
             needs=(committed, Need("path", built + "/index.html"))),
    )


def build_gates() -> List[Gate]:
    """The gates of docs/dashboard/contract.md, with the names it gives them and in its order."""
    lint = ("ruff", "check") + tuple(arg for folder in NEVER_LINTED for arg in ("--extend-exclude", folder)) + (".",)
    recorded = Need("path", RECORDED + "/real/*.json")
    return [
        Gate("server", "The server's tests", (server_step(),)),
        Gate("attacks", "The attacks", (owned_step("attacks"),)),
        Gate("shape", "The server's shape", (owned_step("shape"),)),
        Gate("types", "The types", (typecheck_step(PRACTICE_WEB, "typecheck"), typecheck_step(FRONTEND, "typecheck"))),
        Gate("screens", "The screens' tests", (vitest_step(FRONTEND, "every screen test", "src", "--exclude", "**/rules/**", "--exclude", "**/contract/**"),)),
        Gate("rules", "The screens' shape", (vitest_step(FRONTEND, "the shape rules", "src/rules", "--exclude", "**/simple*", "--exclude", "**/bar.test.*",
                                                         "--exclude", "**/boundaries.test.*"),)),
        Gate("simple", "What the page leaves out", (vitest_step(FRONTEND, "the counted limits", "src/rules/simple", "src/rules/bar"),)),
        Gate("join", "The join", (owned_step("join", recorded), vitest_step(FRONTEND, "the recorded answers", "src/contract"))),
        Gate("page", "The built page", (owned_step("page"),) + bundle_steps()),
        Gate("guard", "The agent's wall", (owned_step("guard"),)),
        Gate("source", "One source of truth", (vitest_step(PRACTICE_WEB, "the shared parts", "src/shared/rules"),
                                               vitest_step(FRONTEND, "the App's boundaries", "src/rules/boundaries"), owned_step("source"))),
        Gate("principles", "The principles", (owned_step("principles"),)),
        Gate("lint", "Lint", (Step("ruff check", lint, needs=(Need("tool", "ruff"),)),)),
    ]


def missing(step: Step, repo: Path, temp: str) -> Optional[str]:
    """What a step needs and does not find, in a sentence, or None when it can run."""
    for need in step.needs:
        what = need.what.replace(TEMP, temp)
        if need.kind == "tool" and shutil.which(what) is None:
            return "%s is not installed (this script installs nothing)" % what
        if need.kind == "path" and not glob.glob(str(repo / what)):
            web = what.split("/node_modules/")[0] if "/node_modules/" in what else ""
            return "%s is not there%s" % (what, " (run npm ci in %s; this script installs nothing)" % web if web else "")
        if need.kind == "script" and what not in package_scripts(repo, step.folder):
            return "%s/package.json has no script %s" % (step.folder, what)
    absent = modules_missing(step, repo)
    return "python3 cannot import %s (%s; this script installs nothing)" % (", ".join(absent), INSTALL_THE_APP) if absent else None


def package_scripts(repo: Path, web: str) -> Dict[str, str]:
    """The scripts of a web folder's package.json, or none when the file is not there."""
    path = repo / web / "package.json"
    return json.loads(path.read_text(encoding="utf-8")).get("scripts", {}) if path.is_file() else {}


def modules_missing(step: Step, repo: Path) -> List[str]:
    """The packages a step needs that the `python3` it runs cannot import, asked in the step's own folder. All of them when it cannot be asked."""
    names = [need.what for need in step.needs if need.kind == "module"]
    if not names:
        return []
    try:
        asked = subprocess.run(("python3", "-c", FIND) + tuple(names), cwd=str(repo / step.folder), env=environment(step), stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, universal_newlines=True, errors="replace", timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return names
    return asked.stdout.split() if asked.returncode == 0 else names


def environment(step: Step) -> Dict[str, str]:
    """The environment of a step: this one, without colour, with no bytecode written, and the step's own variables."""
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_COLOR="1")
    env.pop("FORCE_COLOR", None)   # any value of it, even 0, makes some tools colour what they write
    env.update(step.env)
    return env


def run_step(step: Step, repo: Path, temp: str, timeout: int) -> Result:
    """Run one step to its end and say how it went. It never raises: a step that cannot start is "could not run"."""
    absent = missing(step, repo, temp)
    if absent is not None:
        return Result(CANNOT, 0.0, absent)
    command = tuple(part.replace(TEMP, temp) for part in step.command)
    started = time.monotonic()
    try:
        done = subprocess.run(command, cwd=str(repo / step.folder), env=environment(step), stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return Result(TIMED_OUT, time.monotonic() - started, "no answer after %d seconds (--timeout)" % timeout)
    except OSError as error:
        return Result(CANNOT, 0.0, "%s could not be started: %s" % (command[0], error))
    return Result(PASSED if done.returncode == 0 else FAILED, time.monotonic() - started, done.stdout)


def worst(results: Sequence[Result]) -> str:
    """The status of a gate: the worst of its steps."""
    for status in (FAILED, TIMED_OUT, CANNOT):
        if any(result.status == status for result in results):
            return status
    return PASSED


def show_output(result: Result, lines: int, out: TextIO) -> None:
    """What a step that did not pass said, indented, and cut after `lines` lines (0 is all of it)."""
    text = result.output.rstrip().splitlines()
    shown = text if lines == 0 else text[:lines]
    for line in shown:
        out.write("      %s\n" % line)
    if len(text) > len(shown):
        out.write("      ... %d more lines (--lines 0 shows them all)\n" % (len(text) - len(shown)))


def run_gate(gate: Gate, number: str, run: Run) -> str:
    """Run every step of a gate, write how each went, and return the status of the gate."""
    run.out.write("[%s] %s\n" % (number, gate.name))
    results = []
    for step in gate.steps:
        run.out.flush()
        result = run.runner(step, run.repo, run.temp, run.timeout)
        results.append(result)
        run.out.write("    %-60s %s (%.1f s)\n" % (step.label[:60], result.status, result.seconds))
        if result.status != PASSED:
            show_output(result, run.lines, run.out)
    return worst(results)


def summary(rows: List[Tuple[str, str]], allow_missing: bool, out: TextIO) -> int:
    """The table of the run, and its exit code: 1 when a gate did not pass (a step that could not run is excused by --allow-missing)."""
    out.write("\n%-34s %s\n%s\n" % ("Gate", "Result", "-" * 52))
    for name, status in rows:
        out.write("%-34s %s\n" % (name, status))
    passed = sum(1 for _, status in rows if status == PASSED)
    out.write("\n%d of %d gates passed.\n" % (passed, len(rows)))
    excused = {PASSED, CANNOT} if allow_missing else {PASSED}
    return 0 if all(status in excused for _, status in rows) else 1


def differences(committed: Path, built: Path) -> List[str]:
    """How two folders of files differ: a file only in one, or in both with other bytes."""
    def names(folder: Path) -> Set[str]:
        return {str(path.relative_to(folder)) for path in folder.rglob("*") if path.is_file()}

    have, made = names(committed), names(built)
    found = ["only in the committed bundle: %s" % name for name in sorted(have - made)]
    found += ["only in the built bundle: %s" % name for name in sorted(made - have)]
    return found + ["differs: %s" % name for name in sorted(have & made) if (committed / name).read_bytes() != (built / name).read_bytes()]


def same_files(committed: str, built: str, out: TextIO) -> int:
    """The internal step of "The built page": the exit code is 1 when the committed bundle is not the built one."""
    found = differences(REPO_ROOT / committed, Path(built))
    for line in found:
        out.write("%s\n" % line)
    if found:
        out.write("%s is not what the source builds. Run: cd %s && npm run build, then commit %s, new files included.\n" % (committed, FRONTEND, BUNDLE))
    return 1 if found else 0


def parse(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    """The options of the command line."""
    parser = argparse.ArgumentParser(description="Run the gates of docs/dashboard/contract.md (The harness), in its order.")
    parser.add_argument("--list", action="store_true", help="name the gates and their commands, and run nothing")
    parser.add_argument("--only", default="", help="comma-separated gate keys to run (see --list)")
    parser.add_argument("--allow-missing", action="store_true", help="a step that cannot run does not fail the run")
    parser.add_argument("--lines", type=int, default=60, help="lines of a failing step to show (0 for all of it; default 60)")
    parser.add_argument("--timeout", type=int, default=900, help="seconds a step may take (default 900)")
    parser.add_argument("--same-files", nargs=2, metavar=("COMMITTED", "BUILT"), help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def listing(gates: List[Gate], out: TextIO) -> None:
    """Name each gate with the commands of its steps."""
    for number, gate in enumerate(gates, 1):
        out.write("%2d  %-11s %s\n" % (number, gate.key, gate.name))
        for step in gate.steps:
            out.write("      (%s) %s\n" % (step.folder, " ".join(step.command)))


def main(argv: Optional[Sequence[str]] = None, repo: Path = REPO_ROOT, gates: Optional[List[Gate]] = None,
         runner: Callable[..., Result] = run_step, out: Optional[TextIO] = None) -> int:
    """Run the gates (the ones --only names, or all) and return the exit code. The gates, the runner and the output can be stood in for."""
    out = out or sys.stdout
    options = parse(argv)
    if options.same_files:
        return same_files(options.same_files[0], options.same_files[1], out)
    every = build_gates() if gates is None else gates
    chosen = [key for key in options.only.split(",") if key]
    unknown = [key for key in chosen if key not in {gate.key for gate in every}]
    if unknown:
        out.write("No gate is called %s. The gates: %s\n" % (", ".join(unknown), ", ".join(gate.key for gate in every)))
        return 2
    if options.list:
        listing(every, out)
        return 0
    temp = tempfile.mkdtemp(prefix="check-dashboard-")
    try:
        run = Run(repo, temp, options.timeout, options.lines, runner, out)
        numbered = [(gate, "%2d/%d" % (number, len(every))) for number, gate in enumerate(every, 1) if not chosen or gate.key in chosen]
        rows = [(gate.name, run_gate(gate, number, run)) for gate, number in numbered]
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    return summary(rows, options.allow_missing, out)


if __name__ == "__main__":
    sys.exit(main())
