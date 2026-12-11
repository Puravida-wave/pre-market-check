"""scripts/gate_runner.py runs vitest for a gate of scripts/check_dashboard.py, and fails the gate when a test did not really run.

No test of the App is unittest, and pytest is judged in-process by tests/ran.py (proved in tests/gates/test_ran.py), so the runner is held
for vitest alone. A green count hides a test that was skipped, marked todo or never reached, so the runner reads vitest's JSON report
through the judge of app/frontend. vitest and the judge are stood in for here: a shell script that writes a report, and a Python script
that answers what the judge says. Nothing here starts node or a page."""
from __future__ import annotations

import re
import stat
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
import support
from scripts_support import script

runner = script("gate_runner")

STAND_IN_VITEST = """#!/bin/sh
echo "ARGUMENTS: $@"
for argument in "$@"; do
  case "$argument" in
    --outputFile.json=*) if [ -z "$NO_REPORT" ]; then printf '%s' '{"numTotalTests": 1}' > "${argument#--outputFile.json=}"; fi;;
  esac
done
exit ${VITEST_EXIT:-0}
"""
A_LINE_OF_THE_JUDGE = "src/lib/a.test.ts:3  A test did not run: none is skipped, todo or disabled, so that every test runs.  (skipped: a)"
ASKED = (r"^ARGUMENTS: run src --exclude \*\*/rules/\*\* --reporter=default --reporter=json --outputFile\.json=\S+/report\.json "
         r"--includeTaskLocation$")


@dataclass(frozen=True)
class StandIns:
    """vitest and the judge, stood in for in a folder of the test's own."""

    folder: Path
    monkeypatch: pytest.MonkeyPatch

    def judge_says(self, lines: list[str], exit_code: int = 0) -> Path:
        """A judge that reads the report and answers these failure lines, exiting with this code."""
        judge = self.folder / "judge.py"
        judge.write_text(f"import json, sys\nsys.stdin.read()\nprint(json.dumps({lines!r}))\nsys.exit({exit_code})\n", encoding="utf-8")
        return judge

    def run(self, judge: Path, environment: dict[str, str], *arguments: str) -> tuple[int, str]:
        """run_vitest with these arguments and the stand-ins in place: its exit code and what it wrote."""
        self.monkeypatch.setattr(runner, "LOADER", str(judge))
        for name, value in environment.items():
            self.monkeypatch.setenv(name, value)
        said = self.folder / "said.txt"
        with said.open("w", encoding="utf-8") as stream:
            code = runner.run_vitest(list(arguments), stream)
        return code, said.read_text(encoding="utf-8")


@pytest.fixture
def stand_ins(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> StandIns:
    """The stand-in vitest in place of node_modules/.bin/vitest, and this Python in place of node."""
    vitest = tmp_path / "vitest"
    vitest.write_text(STAND_IN_VITEST, encoding="utf-8")
    vitest.chmod(vitest.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setattr(runner, "VITEST", str(vitest))
    monkeypatch.setattr(runner, "NODE", sys.executable)
    for name in ("NO_REPORT", "VITEST_EXIT"):
        monkeypatch.delenv(name, raising=False)
    return StandIns(tmp_path, monkeypatch)


def test_a_run_that_passed_with_nothing_the_judge_names_passes(stand_ins: StandIns) -> None:
    code, text = stand_ins.run(stand_ins.judge_says([]), {}, "src", "--exclude", "**/rules/**")
    assert code == 0, text


def test_vitest_is_asked_for_the_report_and_the_line_of_every_test_and_gets_the_arguments_it_was_given(stand_ins: StandIns) -> None:
    _, text = stand_ins.run(stand_ins.judge_says([]), {}, "src", "--exclude", "**/rules/**")
    assert re.match(ASKED, text.splitlines()[0]), text.splitlines()[0]


def test_a_test_that_the_judge_says_did_not_run_fails_the_run_and_is_shown(stand_ins: StandIns) -> None:
    code, text = stand_ins.run(stand_ins.judge_says([A_LINE_OF_THE_JUDGE]), {}, "src")
    assert code == 1
    assert text.splitlines()[-1] == A_LINE_OF_THE_JUDGE


def test_a_run_in_which_a_test_failed_fails_even_when_the_judge_has_nothing_to_say(stand_ins: StandIns) -> None:
    code, text = stand_ins.run(stand_ins.judge_says([]), {"VITEST_EXIT": "1"}, "src")
    assert code == 1, text


def test_a_run_that_wrote_no_report_fails_and_says_so(stand_ins: StandIns) -> None:
    code, text = stand_ins.run(stand_ins.judge_says([]), {"NO_REPORT": "1"}, "src")
    assert code == 1
    assert runner.NO_REPORT in text.splitlines()[-1]


def test_a_judge_that_could_not_answer_fails_the_run_and_says_so(stand_ins: StandIns) -> None:
    code, text = stand_ins.run(stand_ins.judge_says([], exit_code=1), {}, "src")
    assert code == 1
    assert "could not read the report" in text.splitlines()[-1]


def test_the_judge_is_asked_in_app_frontend_whatever_folder_vitest_ran_in(stand_ins: StandIns) -> None:
    judge = stand_ins.folder / "where.py"
    judge.write_text("import json, os, sys\nsys.stdin.read()\nprint(json.dumps([os.getcwd()]))\n", encoding="utf-8")
    code, text = stand_ins.run(judge, {}, "src/shared/rules")
    assert code == 1
    assert Path(text.splitlines()[-1]).resolve() == (support.REPO_ROOT / "app" / "frontend").resolve()


def test_no_argument_to_run_and_a_mode_that_is_not_vitest_are_refused_with_the_usage(capsys: pytest.CaptureFixture[str]) -> None:
    codes = [runner.main(arguments) for arguments in ([], ["vitest"], ["unittest", "x"], ["pytest", "x"])]
    assert codes == [2, 2, 2, 2]
    assert capsys.readouterr().err.splitlines() == ["usage: python3 scripts/gate_runner.py vitest ARGUMENT..."] * 4
