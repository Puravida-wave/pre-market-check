"""What one launch of the App is: the repo folder it serves, sandbox or real, the port it is on, this launch's token, the day it opens
on, and the folder of the built screens. And where a launch may listen: 127.0.0.1 alone, on 8800 or one of the twenty ports after it."""
from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from pathlib import Path

SANDBOX = "sandbox"       # the App works on a throwaway copy of the repo's data (the default)
REAL = "real"             # the App shows the desk's own record, and writes what a person decides to it
MODES = (SANDBOX, REAL)
DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"     # app/frontend/dist: the code's own screens, never the copy's
HOST = "127.0.0.1"        # the one address the App listens on, prints and opens
DEFAULT_PORT = 8800
FALLBACK_COUNT = 20       # how many ports after the default the App tries when it was not told a port: 8801 to 8820
HIGHEST_PORT = 65535


@dataclass(frozen=True)
class Settings:
    """One launch. `token` is new for every launch and never shown by repr; `day` is the day the App opens on (None: config/dashboard.json,
    else practice); `dist` is where the built screens are."""

    root: Path
    mode: str
    port: int
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    day: str | None = None
    dist: Path = DIST

    def __post_init__(self) -> None:
        if self.mode not in MODES:
            raise ValueError(f"The mode must be {SANDBOX} or {REAL}.")
        if isinstance(self.port, bool) or not isinstance(self.port, int) or not 1 <= self.port <= HIGHEST_PORT:
            raise ValueError(f"The port must be a whole number from 1 to {HIGHEST_PORT}.")
        if not isinstance(self.token, str) or not self.token:
            raise ValueError("The token must be a text that is not empty.")
