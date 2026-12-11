"""What the launcher asks of the machine it runs on, in one place, so a test gives it another: the repo's folders, the environment, which
programs are on the path, which Python packages are installed, which ports are free, and which system this is."""
from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from premarket.practice import port_is_free


@dataclass(frozen=True)
class Layout:
    """Where the repo's parts are, from the repo's folder."""

    repo: Path

    @classmethod
    def here(cls) -> Layout:
        """The repo this file is in: desk_dev/ is in app/backend/, which is in app/, which is in the repo."""
        return cls(Path(__file__).resolve().parents[3])

    @property
    def backend(self) -> Path:
        """The App's server (the folder `python3 -m desk` is run from, or has on its path)."""
        return self.repo / "app" / "backend"

    @property
    def frontend(self) -> Path:
        """The page: its sources, its packages and its build."""
        return self.repo / "app" / "frontend"

    @property
    def engine(self) -> Path:
        """The engine, which the App imports for its own logic."""
        return self.repo / "premarket"

    @property
    def vite(self) -> Path:
        """What `npm run dev` runs, once the page's packages are installed."""
        return self.frontend / "node_modules" / ".bin" / "vite"


@dataclass(frozen=True)
class Machine:
    """The machine: every field is what the launcher really asks, and a test gives another."""

    layout: Layout = field(default_factory=Layout.here)
    environ: Mapping[str, str] = field(default_factory=lambda: dict(os.environ))
    which: Callable[[str], str | None] = shutil.which
    find: Callable[[str], object | None] = importlib.util.find_spec
    is_free: Callable[[int], bool] = port_is_free
    os_name: str = os.name
    python: str = sys.executable or "python3"
