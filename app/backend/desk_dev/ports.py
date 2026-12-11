"""The two ports of the development servers: where they are told, what they default to, and which are never used.

The defaults and the names of the variables are the page's own (app/frontend/vite.config.ts: DESK_DEV_PORT, DESK_API_PORT), which
tests/devrun/test_dev_ports.py holds equal. 8800 and 8765 are where `./pm start` puts the App and Practice: they are a person's running
programs, so this command never uses them, and a port that is taken is refused, never moved."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

API_VAR, WEB_VAR = "DESK_API_PORT", "DESK_DEV_PORT"
API_DEFAULT, WEB_DEFAULT = 8810, 5180
HIGHEST = 65535
NOT_FOR_DEV = {8800: "the App that `./pm start` and `./pm dashboard` run", 8765: "Practice, which `./pm start` and `./pm app` run"}
WHAT = {API_VAR: "the backend", WEB_VAR: "the page"}


@dataclass(frozen=True)
class Ports:
    """The port of the backend and the port of the page."""

    api: int
    web: int


def one_port(environ: Mapping[str, str], variable: str, default: int) -> tuple[int | None, str | None]:
    """(the port, None), or (None, the sentence that says why this variable is not a port this command may use)."""
    text = environ.get(variable)
    if text is None:
        return default, None
    if not text.isascii() or not text.isdigit() or not 1 <= int(text) <= HIGHEST:
        return None, f"{variable} must be a whole number from 1 to {HIGHEST}, and it is {text!r}."
    port = int(text)
    if port in NOT_FOR_DEV:
        return None, (f"{variable} is {port}, the port of {NOT_FOR_DEV[port]}. This command never uses it: choose another, "
                      f"for example {variable}={default}.")
    return port, None


def read_ports(environ: Mapping[str, str]) -> tuple[Ports | None, list[str]]:
    """(the ports, []) from DESK_API_PORT and DESK_DEV_PORT or their defaults, or (None, one sentence for each that is wrong)."""
    api, said_api = one_port(environ, API_VAR, API_DEFAULT)
    web, said_web = one_port(environ, WEB_VAR, WEB_DEFAULT)
    problems = [sentence for sentence in (said_api, said_web) if sentence]
    if api is not None and api == web:
        problems.append(f"{API_VAR} and {WEB_VAR} are both {api}. The backend and the page need two different ports.")
    if problems or api is None or web is None:
        return None, problems
    return Ports(api, web), []


def taken_ports(ports: Ports, is_free: Callable[[int], bool]) -> list[str]:
    """One sentence for each port that something already listens on. Nothing is moved: the person chooses another."""
    found = []
    for variable, port in ((API_VAR, ports.api), (WEB_VAR, ports.web)):
        if not is_free(port):
            found.append(f"Port {port} ({variable}, for {WHAT[variable]}) is already in use. Close what uses it, or choose another "
                         f"port: {variable}={port + 1} ./pm dev.")
    return found
