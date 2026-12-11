"""What a day leaves for later, as step 16 (remember) reads it: the labelled cases in feedback/<day>/ and the open issues in memory/<day>.json.

Reading only. A person's decision becomes a case, and an open issue a person approved goes to memory, by that person's hand: nothing here
writes. The agents read memory for their own day and never write it, and they never read feedback/ at all. A file that says "example": true is
one the workshop ships to show its shape. It is not a record of a morning, so it is not counted.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, NoReturn

from premarket.core.atomic import parse_json

FEEDBACK = "feedback"
MEMORY = "memory"
NOTES = "notes"                  # a folder of notes under feedback/: what people said, not a case
MAX_BYTES = 256 * 1024           # a file larger than this is not opened to see whether it is an example: it is counted


class Unreadable(ValueError):
    """What is kept for a day cannot be read. The message says which file or folder, in a sentence a person can act on."""


def is_example(path: Path) -> bool:
    """True when the file is JSON, is not larger than MAX_BYTES and says "example": true. A file that cannot be read, or is not JSON, is
    not an example: it is what a person left."""
    try:
        with open(str(path), "rb") as handle:
            data = handle.read(MAX_BYTES + 1)
        document = parse_json(data.decode("utf-8")) if len(data) <= MAX_BYTES else None
    except (OSError, ValueError):     # not text, not JSON, or gone since the listing: a case, not an example
        return False
    return isinstance(document, dict) and document.get("example") is True


def cannot_list(problem: OSError) -> NoReturn:
    """A folder that cannot be listed stops the walk: its files are not "none"."""
    raise Unreadable("feedback/ cannot be listed, so its cases are not counted.") from problem


def cases_of(root: Path, day: str) -> int:
    """How many labelled cases feedback/<day>/ holds: its files at any depth, but not a note (a file in a folder called notes), not a
    shipped example and not a link, which is never followed. 0 when there is no such folder. Raises Unreadable when the folder is there and
    cannot be listed. `day` is a day name, as the app checks them: never a path."""
    base = Path(root) / FEEDBACK / day
    if base.is_symlink() or not base.is_dir():
        return 0
    count = 0
    for here, folders, files in os.walk(str(base), followlinks=False, onerror=cannot_list):
        folders[:] = [name for name in folders if name != NOTES and not os.path.islink(os.path.join(here, name))]
        count += sum(1 for name in files if not os.path.islink(os.path.join(here, name)) and not is_example(Path(here, name)))
    return count


def open_issues_of(root: Path, day: str) -> List[Dict[str, Any]]:
    """The open issues a person approved for a day, as memory/<day>.json has them. [] when there is no file, or when the file is the
    workshop's example. Raises Unreadable when the file is there and is not JSON that holds a list of open issues. `day` is a day name."""
    path = Path(root) / MEMORY / ("%s.json" % day)
    if not path.is_file():
        return []
    try:
        document = parse_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        raise Unreadable("memory/%s.json is there and cannot be read, so its open issues are not shown." % day) from problem
    issues = document.get("open_issues") if isinstance(document, dict) else None
    if not isinstance(issues, list) or not all(isinstance(issue, dict) for issue in issues):
        raise Unreadable("memory/%s.json has no list of open issues, so they are not shown." % day)
    return [] if document.get("example") is True else issues
