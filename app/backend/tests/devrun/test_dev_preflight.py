"""What the launcher checks before it starts anything: Windows, the ports, the App's packages, Node.js, npm and the page's packages. Each
thing that is missing is one sentence that names the command that puts it right, and then nothing is started."""
from __future__ import annotations

import ast
import os
import re
import socket
import tomllib
from pathlib import Path

import pytest
from dev_support import Served, machine_of

from desk.main import parser
from desk_dev.cli import main
from desk_dev.machine import Layout, Machine
from desk_dev.preflight import INSTALL_PAGE, PACKAGES

NOTHING = "Nothing was started:"


def refused(capsys: pytest.CaptureFixture[str], served: Served, code: int) -> str:
    """What the launcher said on stderr, after it ended with 2 and started nothing."""
    assert code == 2
    assert served.calls == []
    return capsys.readouterr().err


def test_with_everything_there_it_starts_the_two_servers_and_ends_as_they_do(tmp_path: Path) -> None:
    served = Served(code=7)
    assert main([], machine_of(tmp_path), served) == 7
    ((services, _, reloader),) = served.calls
    assert [service.name for service in services] == ["api", "web"]
    assert reloader is not None


def test_the_backend_is_the_apps_own_command_on_its_port_in_sandbox_mode(tmp_path: Path) -> None:
    machine, served = machine_of(tmp_path), Served()
    main([], machine, served)
    api = served.calls[0][0][0]
    assert api.argv == ("/usr/bin/python3", "-m", "desk", "--root", str(machine.layout.repo), "--port", "8810", "--no-open")
    assert api.cwd == machine.layout.repo
    assert api.reloads
    assert api.env["PYTHONPATH"].split(os.pathsep) == [str(machine.layout.backend), str(machine.layout.repo)]
    assert api.env["PYTHONUNBUFFERED"] == "1"


def test_a_python_path_a_person_set_is_kept_after_the_two_the_app_needs(tmp_path: Path) -> None:
    machine, served = machine_of(tmp_path, environ={"PYTHONPATH": "/mine"}), Served()
    main([], machine, served)
    assert served.calls[0][0][0].env["PYTHONPATH"].split(os.pathsep)[-1] == "/mine"


def test_real_and_the_day_go_through_to_the_backend(tmp_path: Path) -> None:
    served = Served()
    main(["--real", "--day", "worst_case"], machine_of(tmp_path), served)
    assert served.calls[0][0][0].argv[-4:] == ("--no-open", "--real", "--day", "worst_case")


def test_the_page_server_is_npm_run_dev_in_the_page_with_both_ports_and_no_node_env(tmp_path: Path) -> None:
    machine, served = machine_of(tmp_path, environ={"NODE_ENV": "production", "KEPT": "yes"}), Served()
    main([], machine, served)
    web = served.calls[0][0][1]
    assert web.argv == ("/usr/bin/npm", "run", "dev")
    assert web.cwd == machine.layout.frontend
    assert not web.reloads
    assert "NODE_ENV" not in web.env
    assert (web.env["DESK_API_PORT"], web.env["DESK_DEV_PORT"], web.env["KEPT"]) == ("8810", "5180", "yes")


def test_the_ports_a_person_sets_reach_both_servers(tmp_path: Path) -> None:
    served = Served()
    main([], machine_of(tmp_path, environ={"DESK_API_PORT": "9001", "DESK_DEV_PORT": "9002"}), served)
    api, web = served.calls[0][0]
    assert api.argv[api.argv.index("--port") + 1] == "9001"
    assert (web.env["DESK_API_PORT"], web.env["DESK_DEV_PORT"]) == ("9001", "9002")


def test_the_backends_words_are_ones_the_app_reads(tmp_path: Path) -> None:
    served = Served()
    main(["--real", "--day", "worst_case"], machine_of(tmp_path), served)
    argv = served.calls[0][0][0].argv
    read = parser().parse_args(list(argv[3:]))
    assert (read.port, read.no_open, read.real, read.day, read.root) == (8810, True, True, "worst_case", argv[4])


def test_it_prints_the_address_to_open_and_the_mode(tmp_path: Path) -> None:
    served = Served()
    main([], machine_of(tmp_path), served)
    text = "\n".join(served.calls[0][1])
    assert "http://127.0.0.1:5180" in text
    assert "http://127.0.0.1:8810" in text
    assert "Sandbox" in text
    assert "REAL" not in text
    assert "Ctrl+C" in text
    served = Served()
    main(["--real"], machine_of(tmp_path / "again"), served)
    assert "REAL" in "\n".join(served.calls[0][1])


def test_it_never_starts_on_windows_and_says_what_to_do_by_hand(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    served = Served()
    said = refused(capsys, served, main([], machine_of(tmp_path, os_name="nt"), served))
    assert "does not run on Windows" in said
    assert "python3 -m desk --port 8810 --no-open" in said
    assert "npm run dev" in said


@pytest.mark.parametrize(("given", "words"), [
    ({"find": lambda name: None if name in ("fastapi", "uvicorn") else object()},
     ["missing: fastapi, uvicorn", 'python3 -m pip install -e "app/backend[dev]"']),
    ({"which": lambda name: None if name == "node" else "/x"}, ["Node.js was not found", "https://nodejs.org"]),
    ({"which": lambda name: None if name == "npm" else "/x"}, ["npm was not found", "https://nodejs.org"]),
], ids=["python packages", "node", "npm"])
def test_what_is_missing_is_one_sentence_with_its_command_and_nothing_starts(
        tmp_path: Path, capsys: pytest.CaptureFixture[str], given: dict[str, object], words: list[str]) -> None:
    served = Served()
    said = refused(capsys, served, main([], machine_of(tmp_path, **given), served))
    assert said.startswith(NOTHING)
    assert len(said.strip().splitlines()) == 2
    assert all(word in said for word in words)


def test_the_pages_packages_are_installed_with_the_readmes_own_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    machine = machine_of(tmp_path)
    machine.layout.vite.unlink()
    served = Served()
    said = refused(capsys, served, main([], machine, served))
    assert "app/frontend/node_modules has no vite" in said
    assert "cd app/frontend && env -u NODE_ENV npm install" in said
    assert INSTALL_PAGE == "cd app/frontend && env -u NODE_ENV npm install"


def test_everything_that_is_missing_is_said_at_once(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    machine = machine_of(tmp_path, find=lambda _name: None, which=lambda _name: None, environ={"DESK_API_PORT": "8800"})
    machine.layout.vite.unlink()
    served = Served()
    said = refused(capsys, served, main([], machine, served))
    for word in ("DESK_API_PORT is 8800", "not installed for this Python", "Node.js was not found", "node_modules has no vite"):
        assert word in said


def test_a_port_of_a_running_app_is_refused_before_any_port_is_looked_at(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    def looked_at(port: int) -> bool:
        raise AssertionError(f"port {port} was looked at")
    served = Served()
    machine = machine_of(tmp_path, environ={"DESK_DEV_PORT": "8765"}, is_free=looked_at)
    said = refused(capsys, served, main([], machine, served))
    assert "DESK_DEV_PORT is 8765, the port of Practice" in said


def test_a_port_that_is_taken_is_refused_in_a_sentence_and_never_moved(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    served = Served()
    machine = machine_of(tmp_path, environ={"DESK_API_PORT": "9001"}, is_free=lambda port: port != 9001)
    said = refused(capsys, served, main([], machine, served))
    assert "Port 9001 (DESK_API_PORT, for the backend) is already in use." in said
    assert "DESK_API_PORT=9002 ./pm dev" in said


def test_a_port_something_really_listens_on_is_refused(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    served = Served()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        taken = listener.getsockname()[1]
        machine = machine_of(tmp_path, environ={"DESK_DEV_PORT": str(taken)}, is_free=Machine().is_free)
        said = refused(capsys, served, main([], machine, served))
    assert f"Port {taken} (DESK_DEV_PORT, for the page) is already in use." in said


def test_the_packages_it_looks_for_are_the_apps_own_dependencies() -> None:
    pyproject = tomllib.loads((Layout.here().backend / "pyproject.toml").read_text(encoding="utf-8"))
    names = {re.split(r"[<>=!~\[ ]", dependency)[0].replace("-", "_") for dependency in pyproject["project"]["dependencies"]}
    assert names == set(PACKAGES)


def test_every_file_of_the_launcher_parses_as_python_3_9_because_it_may_run_before_the_app_says_its_python_is_too_old() -> None:
    folder = Layout.here().backend / "desk_dev"
    files = sorted(folder.glob("*.py"))
    assert len(files) > 5
    for path in files:
        source = path.read_text(encoding="utf-8")
        ast.parse(source, feature_version=(3, 9))
        assert "from __future__ import annotations" in source
