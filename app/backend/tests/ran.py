"""Every test ran: a pytest plugin that fails the session when a test was skipped, expected to fail, or never ran at all.

A test that does not run proves nothing and reads as green, so the App's tests may not skip:
- a `skip`, `skipif` or `xfail` mark is refused at collection, whatever its condition (an empty `parametrize` list is a skip mark too);
- a test, a fixture or a module that skips while it runs (`pytest.skip`, `pytest.importorskip`), a test that xfails and one that xpasses
  each fail the session;
- a session in which no test ran fails;
- with `--every-test-runs`, which the gate passes, every test a module declares must also have been collected and kept for the run: a
  `def test_*` at the module's top or in a `Test*` class, read from the module's source. One that nothing collected, one declared twice
  under one name (only the last of them runs), and one left out with `-k` or `--deselect` each fail the session.

It is loaded for every run of the App's tests (tests/conftest.py), and its own proofs are tests/gates/test_ran.py. The session still runs
every test it can and reports each; then it gives each reason, one sentence a line, under "every test ran"."""
from __future__ import annotations

import ast
import fnmatch
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import pytest

OPTION = "--every-test-runs"
REFUSED_MARKS = ("skip", "skipif", "xfail")
NO_TEST_RAN = "No test ran."


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(OPTION, action="store_true", default=False,
                     help="Fail the session unless every test each collected module declares was collected and kept for the run.")


def pytest_configure(config: pytest.Config) -> None:
    config.pluginmanager.register(EveryTestRan(config), "every-test-ran")


class EveryTestRan:
    """The session's reasons, in the order they were found, and what it needs to find them: the modules it collected and the tests whose
    call ran."""

    def __init__(self, config: pytest.Config) -> None:
        self.config = config
        self.found: list[str] = []
        self.modules: set[Path] = set()
        self.ran = 0

    def pytest_collectstart(self, collector: pytest.Collector) -> None:
        if isinstance(collector, pytest.Module):
            self.modules.add(collector.path)

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        """A module skipped as a whole (pytest.importorskip, or pytest.skip at its top) runs none of its tests."""
        if report.skipped:
            self.found.append(f"{report.nodeid} was skipped while it was collected: {skip_reason(report)}")

    @pytest.hookimpl(trylast=True)
    def pytest_collection_modifyitems(self, items: list[pytest.Item]) -> None:
        for item in items:
            marks = sorted({mark.name for mark in item.iter_markers() if mark.name in REFUSED_MARKS})
            if marks:
                self.found.append(f"{item.nodeid} is marked {' and '.join(marks)}: a test of the App always runs.")

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        if not self.config.getoption(OPTION):
            return
        kept = {(item.path, class_of(item), name_of(item)) for item in session.items}
        for module in sorted(self.modules):
            for owner, name, count in declared(module, self.config):
                where = f"{module.name}::{f'{owner}::' if owner else ''}{name}"
                if count > 1:
                    self.found.append(f"{where} is declared {count} times under one name: only the last of them runs.")
                if (module, owner, name) not in kept:
                    self.found.append(f"{where} is declared, and was not collected or was left out of this run: it never ran.")

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when == "call" and not report.skipped:
            self.ran += 1
        if hasattr(report, "wasxfail"):
            outcome = "xfailed" if report.skipped else "xpassed"
            self.found.append(f"{report.nodeid} {outcome}: a test of the App passes or fails, and is never expected to fail.")
        elif report.skipped:
            self.found.append(f"{report.nodeid} was skipped: {skip_reason(report)}")

    def pytest_terminal_summary(self, terminalreporter: pytest.TerminalReporter) -> None:
        reasons = self.reasons()
        if reasons:
            terminalreporter.section("every test ran", sep="=", red=True, bold=True)
            for reason in reasons:
                terminalreporter.line(reason, red=True)

    @pytest.hookimpl(trylast=True)
    def pytest_sessionfinish(self, session: pytest.Session) -> None:
        if self.reasons() and session.exitstatus in (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED):
            session.exitstatus = pytest.ExitCode.TESTS_FAILED

    def reasons(self) -> list[str]:
        """Every reason of this session, each once, and "No test ran." when no test's call ran. [] when every test ran."""
        found = list(dict.fromkeys(self.found))
        return found if self.ran else [*found, NO_TEST_RAN]


def skip_reason(report: pytest.TestReport | pytest.CollectReport) -> str:
    """The reason pytest gives for a skip, as one sentence."""
    longrepr = report.longrepr
    said = str(longrepr[2]) if isinstance(longrepr, tuple) else str(longrepr)
    said = said.removeprefix("Skipped: ").strip() or "no reason given"
    return said if said.endswith((".", "!", "?")) else f"{said}."


# ---- what a module declares --------------------------------------------------------------------------------------------------------------
def matches(name: str, patterns: Iterable[str]) -> bool:
    """True when pytest collects a name by its `python_functions` or `python_classes` option: a prefix, or a glob."""
    return any(fnmatch.fnmatch(name, pattern) if any(sign in pattern for sign in "*?[") else name.startswith(pattern)
               for pattern in patterns)


def declared(module: Path, config: pytest.Config) -> list[tuple[str, str, int]]:
    """(its class or "", its name, how often it is declared) of every test a module declares at its top or in a class, read from its
    source."""
    functions, classes = config.getini("python_functions"), config.getini("python_classes")
    tree = ast.parse(module.read_text(encoding="utf-8"), filename=str(module))
    found: Counter[tuple[str, str]] = Counter()
    for node in tree.body:
        if is_a_test(node, functions):
            found["", node.name] += 1
        elif isinstance(node, ast.ClassDef) and matches(node.name, classes):
            found.update((node.name, inner.name) for inner in node.body if is_a_test(inner, functions))
    return [(owner, name, count) for (owner, name), count in found.items()]


def is_a_test(node: ast.stmt, functions: Iterable[str]) -> bool:
    """True for a function pytest collects by its name."""
    return isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and matches(node.name, functions)


def class_of(item: pytest.Item) -> str:
    """The name of the class a collected test is in, or "" for a test at its module's top."""
    cls = getattr(item, "cls", None)
    return cls.__name__ if cls is not None else ""


def name_of(item: pytest.Item) -> str:
    """The name a collected test is declared under: a parametrized test's, without its parameters."""
    return str(getattr(item, "originalname", item.name))
