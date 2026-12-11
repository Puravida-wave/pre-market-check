"""The two servers the launcher starts, as the command each one would be typed as: the App's server, and the page's dev server."""
from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from desk_dev.machine import Machine
from desk_dev.ports import API_VAR, WEB_VAR, Ports


@dataclass(frozen=True)
class Service:
    """A server: the name its lines are printed under, what it is called in a sentence, its words (no shell), where it runs, and its
    environment. `reloads` says that it is started again when a Python file changes."""

    name: str
    title: str
    argv: tuple[str, ...]
    cwd: Path
    env: Mapping[str, str]
    reloads: bool = False


def api_service(machine: Machine, ports: Ports, real: bool = False, day: str | None = None) -> Service:
    """`python3 -m desk --port <api> --no-open` for this repo, in sandbox mode unless `real`: the App's server, with the App and the
    engine first on its path, as `./pm dashboard` starts it."""
    layout = machine.layout
    words = [machine.python, "-m", "desk", "--root", str(layout.repo), "--port", str(ports.api), "--no-open"]
    words += ["--real"] if real else []
    words += ["--day", day] if day is not None else []
    kept = [machine.environ["PYTHONPATH"]] if machine.environ.get("PYTHONPATH") else []
    env = {**machine.environ, "PYTHONPATH": os.pathsep.join([str(layout.backend), str(layout.repo), *kept]), "PYTHONUNBUFFERED": "1"}
    return Service("api", "the backend", tuple(words), layout.repo, env, reloads=True)


def web_service(machine: Machine, ports: Ports) -> Service:
    """`npm run dev` in app/frontend: Vite on its port, forwarding /api to the backend's. NODE_ENV is dropped: the shell of this workspace
    says production, and the dev server must run the development build of React."""
    env = {name: value for name, value in machine.environ.items() if name != "NODE_ENV"}
    env.update({API_VAR: str(ports.api), WEB_VAR: str(ports.web)})
    return Service("web", "the page server", (machine.which("npm") or "npm", "run", "dev"), machine.layout.frontend, env)
