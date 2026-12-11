"""The two ports of the development servers: where they come from, which are refused, and that a taken port is refused and never moved."""
from __future__ import annotations

import re
import socket

import pytest

from desk_dev.machine import Layout, Machine
from desk_dev.ports import API_DEFAULT, API_VAR, WEB_DEFAULT, WEB_VAR, Ports, read_ports, taken_ports


def declared(config: str, name: str) -> int:
    """The number the page's config gives a constant: `const DEV_PORT = '5180'`."""
    found = re.search(rf"const {name} = '(\d+)'", config)
    assert found, f"app/frontend/vite.config.ts no longer declares {name}"
    return int(found.group(1))


def test_the_ports_are_the_defaults_when_nothing_is_set() -> None:
    assert read_ports({}) == (Ports(8810, 5180), [])


def test_the_ports_come_from_the_variables_the_page_reads() -> None:
    assert read_ports({"DESK_API_PORT": "9001", "DESK_DEV_PORT": "9002"}) == (Ports(9001, 9002), [])


def test_the_defaults_and_the_names_are_the_ones_of_the_pages_own_dev_server() -> None:
    config = (Layout.here().frontend / "vite.config.ts").read_text(encoding="utf-8")
    assert declared(config, "DEV_PORT") == WEB_DEFAULT
    assert declared(config, "API_PORT") == API_DEFAULT
    assert f"env.{WEB_VAR}" in config
    assert f"env.{API_VAR}" in config


@pytest.mark.parametrize("variable", [API_VAR, WEB_VAR])
@pytest.mark.parametrize("port", [8800, 8765])
def test_the_port_of_a_running_app_is_never_used(variable: str, port: int) -> None:
    ports, problems = read_ports({variable: str(port)})
    assert ports is None
    assert len(problems) == 1
    assert problems[0].startswith(f"{variable} is {port}, the port of ")
    assert "This command never uses it" in problems[0]


@pytest.mark.parametrize("text", ["abc", "", "0", "65536", "-1", "8810.5", " 8810", "٨٨١٠"])
def test_a_variable_that_is_not_a_port_is_refused_in_a_sentence(text: str) -> None:
    ports, problems = read_ports({API_VAR: text})
    assert ports is None
    assert problems == [f"{API_VAR} must be a whole number from 1 to 65535, and it is {text!r}."]


def test_one_port_for_both_is_refused() -> None:
    ports, problems = read_ports({API_VAR: "9001", WEB_VAR: "9001"})
    assert ports is None
    assert problems == ["DESK_API_PORT and DESK_DEV_PORT are both 9001. The backend and the page need two different ports."]


def test_every_wrong_port_is_said_at_once() -> None:
    ports, problems = read_ports({API_VAR: "abc", WEB_VAR: "8800"})
    assert ports is None
    assert len(problems) == 2


def test_a_port_that_is_taken_is_refused_and_never_moved() -> None:
    found = taken_ports(Ports(9001, 9002), lambda port: port != 9002)
    assert found == ["Port 9002 (DESK_DEV_PORT, for the page) is already in use. Close what uses it, or choose another port: "
                     "DESK_DEV_PORT=9003 ./pm dev."]
    assert taken_ports(Ports(9001, 9002), lambda _port: True) == []


def test_the_real_probe_sees_a_port_something_listens_on() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        taken = listener.getsockname()[1]
        found = taken_ports(Ports(taken, taken + 1 if taken < 65535 else taken - 1), Machine().is_free)
    assert found
    assert f"Port {taken} (DESK_API_PORT, for the backend) is already in use." in found[0]
