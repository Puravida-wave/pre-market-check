"""What has to be there before anything is started, and the one command that puts each missing thing there. Nothing is started when
something is missing: each missing thing is one sentence that names its command."""
from __future__ import annotations

import os

from desk_dev.machine import Machine

# The App's own packages, by the name they are imported by: one for each [project] dependency of app/backend/pyproject.toml, which
# tests/devrun/test_dev_preflight.py holds equal.
PACKAGES = ("fastapi", "starlette", "uvicorn", "h11", "anyio", "pydantic", "typing_extensions")
INSTALL_PAGE = "cd app/frontend && env -u NODE_ENV npm install"      # the README's own words: the shell sets NODE_ENV=production


def install_app(machine: Machine) -> str:
    """The command that installs the App's packages for this Python, as app/README.md says it."""
    return f'{os.path.basename(machine.python) or "python3"} -m pip install -e "app/backend[dev]"'


def app_problems(machine: Machine) -> list[str]:
    """The App's Python packages that this Python does not have."""
    missing = [name for name in PACKAGES if machine.find(name) is None]
    if not missing:
        return []
    return [f"The App's Python packages are not installed for this Python (missing: {', '.join(missing)}). "
            f"Install them with: {install_app(machine)}"]


def toolchain_problems(machine: Machine) -> list[str]:
    """What the page needs to be built or served: Node.js and npm on the path, and the page's packages installed."""
    found = []
    if machine.which("node") is None:
        found.append("Node.js was not found on this machine (there is no `node` on your PATH), and the page needs it. Install Node.js "
                     "from https://nodejs.org (it brings npm), then try again.")
    elif machine.which("npm") is None:
        found.append("npm was not found on this machine (there is no `npm` on your PATH), and the page needs it. It comes with Node.js: "
                     "install Node.js from https://nodejs.org, then try again.")
    if not machine.layout.vite.exists():
        found.append("The page's packages are not installed (app/frontend/node_modules has no vite). Install them with: "
                     + INSTALL_PAGE)
    return found


def problems(machine: Machine) -> list[str]:
    """Every sentence for what is missing before the development servers can start: the App's packages, Node.js, npm and the page's
    packages."""
    return app_problems(machine) + toolchain_problems(machine)
