"""What the seam needs of the App's context: the one type every part of the seam is given, so no part is handed a bare object."""
from __future__ import annotations

from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Protocol


class DataApp(Protocol):
    """The parts of the App's context the seam uses.

    mode is "sandbox" or "real". root, inputs and runs are the folders of the data (the copy's, in a sandbox). sandbox is the copy, or
    None in real mode. guard lets requests read the copy and one replace it. store is the desk log. day_lock(name) is the lock of one
    day, and workflow() is workflow.json of the data."""

    mode: str
    root: Path
    inputs: Path
    runs: Path
    sandbox: Any | None
    guard: Any
    store: Any

    def day_lock(self, name: str) -> AbstractContextManager[Any]:
        """The lock of one day: two requests never change the files of the same day at once."""

    def workflow(self) -> dict[str, Any]:
        """workflow.json of the data's folder."""
