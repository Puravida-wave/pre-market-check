"""The launcher as a program: a signal ends both servers and what they started, a server that ends ends the launcher with one line, and a
launcher whose parent is gone ends too. The program is `desk_dev.cli.serve` over stand-ins, started the way a person starts the launcher,
as a program of its own, with Ctrl+C left ignored as `./pm` leaves it."""
from __future__ import annotations

import signal
import subprocess
import sys
from pathlib import Path

import pytest
from dev_support import DRIVER, EXITS, WITH_GRANDCHILD, all_gone, driver_services, new_marker, present, script
from launch_support import Programs, ended, environment, finished, line_of, spawned

PARENT = ("import os, subprocess, sys\n"
          "child = subprocess.Popen([sys.executable, '-c', sys.argv[1]], stdout=subprocess.PIPE, text=True)\n"
          "seen = set()\n"
          "while seen != {'[api] up', '[web] up'}:\n"
          "    seen |= {child.stdout.readline().strip()} & {'[api] up', '[web] up'}\n"
          "print('both are up', flush=True)\n"
          "os._exit(0)\n")


def driven(tmp_path: Path, services: str) -> subprocess.Popen[str]:
    """The program that serves the stand-ins, as `./pm dev` leaves it: Ctrl+C ignored."""
    env = {**environment(tmp_path / "temp"), "DRIVER_SERVICES": services, "DRIVER_IGNORE_SIGINT": "1"}
    return spawned([sys.executable, "-c", DRIVER], tmp_path, env)


def read_until_up(process: subprocess.Popen[str]) -> list[str]:
    """The lines the program printed until both servers said they are up."""
    seen: list[str] = []
    while not {"[api] up", "[web] up"} <= set(seen):
        seen.append(line_of(process))
    return seen


@pytest.mark.parametrize("how", [signal.SIGINT, signal.SIGTERM, signal.SIGHUP], ids=["SIGINT", "SIGTERM", "SIGHUP"])
def test_each_stop_signal_ends_both_servers_and_what_each_started(how: int, programs: Programs, tmp_path: Path) -> None:
    marker = new_marker()
    services = driver_services(("api", "the backend", script(WITH_GRANDCHILD, marker)),
                               ("web", "the page server", script(WITH_GRANDCHILD, marker)))
    process = programs.held(driven(tmp_path, services))
    assert read_until_up(process)[0] == "driver banner"
    assert present(marker, 4)
    process.send_signal(how)
    assert ended(process) == 0
    assert all_gone(marker)
    out, _ = process.communicate()
    assert f"Stopped ({signal.Signals(how).name}). The backend and the page server are down." in out


def test_a_server_that_ends_ends_the_launcher_with_one_line_and_a_code_that_is_not_zero(programs: Programs, tmp_path: Path) -> None:
    marker = new_marker()
    services = driver_services(("api", "the backend", script(WITH_GRANDCHILD, marker)),
                               ("web", "the page server", script(EXITS, marker, after=str(tmp_path), code=3)))
    code, _, err = finished(programs.held(driven(tmp_path, services)))
    assert code == 1
    assert err.strip().splitlines() == ["The page server stopped on its own (exit code 3), so the backend was stopped too."]
    assert all_gone(marker)


def test_a_launcher_whose_parent_is_gone_ends_both_servers(programs: Programs, tmp_path: Path) -> None:
    marker = new_marker()
    services = driver_services(("api", "the backend", script(WITH_GRANDCHILD, marker)),
                               ("web", "the page server", script(WITH_GRANDCHILD, marker)))
    env = {**environment(tmp_path / "temp"), "DRIVER_SERVICES": services}
    parent = programs.held(spawned([sys.executable, "-c", PARENT, DRIVER], tmp_path, env))
    assert line_of(parent) == "both are up"
    assert ended(parent) == 0
    assert all_gone(marker)
