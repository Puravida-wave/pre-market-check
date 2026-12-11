"""`python3 -m desk_dev.build`, which `./pm start` runs when the page is stale: it checks what the build needs, says the command, and runs
it. No test runs the real npm: the run is a stand-in that keeps what it was given."""
from __future__ import annotations

from pathlib import Path

import pytest
from dev_support import Ran, machine_of

from desk_dev.build import NOT_POSSIBLE, main


def test_it_says_the_command_and_runs_npm_run_build_in_the_page_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    machine, ran = machine_of(tmp_path), Ran()
    assert main([], machine, ran) == 0
    assert ran.calls == [(["/usr/bin/npm", "run", "build"], {"cwd": str(machine.layout.frontend), "check": False})]
    assert capsys.readouterr().out == "Running: cd app/frontend && npm run build\n"


@pytest.mark.parametrize("code", [1, 2, 127])
def test_a_build_that_fails_is_a_one_whatever_npm_said_so_that_a_two_only_ever_means_it_could_not_start(
        tmp_path: Path, code: int) -> None:
    assert main([], machine_of(tmp_path), Ran(code=code)) == 1


@pytest.mark.parametrize(("given", "word"), [
    ({"which": lambda name: None if name == "node" else "/x"}, "Node.js was not found"),
    ({"which": lambda name: None if name == "npm" else "/x"}, "npm was not found"),
], ids=["node", "npm"])
def test_a_machine_without_node_or_npm_cannot_build_and_says_what_to_install(
        tmp_path: Path, capsys: pytest.CaptureFixture[str], given: dict[str, object], word: str) -> None:
    ran = Ran()
    assert main([], machine_of(tmp_path, **given), ran) == NOT_POSSIBLE == 2
    assert ran.calls == []
    assert word in capsys.readouterr().err


def test_a_page_whose_packages_are_not_installed_cannot_be_built_and_says_the_install_command(
        tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    machine, ran = machine_of(tmp_path), Ran()
    machine.layout.vite.unlink()
    assert main([], machine, ran) == NOT_POSSIBLE
    assert ran.calls == []
    assert "cd app/frontend && env -u NODE_ENV npm install" in capsys.readouterr().err


def test_ctrl_c_during_the_build_ends_it_as_a_stop(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main([], machine_of(tmp_path), Ran(error=KeyboardInterrupt())) == 130
    assert "Stopped." in capsys.readouterr().err


def test_an_npm_that_cannot_be_started_is_a_build_that_cannot_be_done(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    ran = Ran(error=FileNotFoundError(2, "No such file or directory"))
    assert main([], machine_of(tmp_path), ran) == NOT_POSSIBLE
    assert "npm could not be started: No such file or directory." in capsys.readouterr().err


def test_it_takes_no_words(tmp_path: Path) -> None:
    ran = Ran()
    assert main(["--watch"], machine_of(tmp_path), ran) == 2
    assert ran.calls == []
