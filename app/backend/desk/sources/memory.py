"""The memory of a day: memory/<day>.json, the open issues a named person approved. The agents read it and never write it, and neither does
the dashboard."""
from __future__ import annotations

from typing import Any

from pydantic import TypeAdapter

from desk.schemas.decisions import Memory, MemoryIssue
from desk.sources.files import read_object
from desk.sources.held import keys_of, shaped, whole
from desk.sources.shape import DataApp
from desk.sources.unreadable import UnreadableError, unreadable_on_disk_error

ISSUE_KEYS = keys_of(MemoryIssue)
MEMORY = TypeAdapter(Memory)


@unreadable_on_disk_error
class MemoryFiles:
    """The approved open issues of each day."""

    def __init__(self, app: DataApp) -> None:
        self._folder = app.root / "memory"

    def of(self, day: str) -> dict[str, Any] | None:
        """{"example", "issues"} for a day, or None when the day has no memory file. A file that cannot be read, or is not what the answer
        says of it (`Memory`), is UnreadableError."""
        document = read_object(self._folder / (f"{day}.json"))
        if document is None:
            return None
        issues = document.get("open_issues")
        if not isinstance(issues, list) or not all(isinstance(issue, dict) for issue in issues):
            raise UnreadableError(f"{day}.json has no list of open issues, so the memory is not shown.")
        shown = {"example": document.get("example", False), "issues": [shaped(ISSUE_KEYS, issue) for issue in issues]}
        return whole(MEMORY, shown, f"{day}.json", "the memory of the day")
