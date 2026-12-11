"""Under the hood: the real files behind a chapter, shown read only, for an explicit list of them and nothing else.

`GET /api/source?path=<path in the repo>` answers `{"path", "lines", "is_example"}` for one of the files below. Anything else
is a 404, so the answer keys (evals/golden/), the finished chapters (workshop/finished/), the unseen day and the rest of the repo are never served here.
The check is the guard hook's: the path is resolved (links and `..` followed), both sides are folded (a file system that ignores
case reads another spelling as the same file), and only then is it compared with the list. The file that is read is the one on the
list, found by walking the repo folder by folder without following a link."""
from __future__ import annotations

import os
import re
import unicodedata

from premarket.practice.common import ApiError, NAME

# Paths in the repo, written as they are on disk. A pattern is a path whose one changing part is named.
FILES = ("premarket/checks/check_05_alerts.py", "premarket/checks/check_03_borrow.py", "premarket/core/csvio.py",
         "config/thresholds.json", "config/routing.json", "config/schedule.json", "agent.json",
         ".claude/skills/premarket-run/SKILL.md", ".claude/hooks/guard.py", ".claude/settings.json")
PATTERNS = (re.compile(r"\.claude/agents/[^/]+\.md"), re.compile(r"runs/%s/run\.json" % NAME.pattern))
SCHEDULE, EXAMPLE = "config/schedule.json", "config/schedule.example.json"
MAX_BYTES = 1024 * 1024
NOT_SHOWN = "The app does not show this file."


def fold(text):
    """Compare names folded, as the guard hook does."""
    return unicodedata.normalize("NFKC", text).casefold()


def resolved(root, text):
    """The folded path of the request relative to the repo folder, links and `..` followed. None when it leaves the folder."""
    target = os.path.realpath(text if os.path.isabs(text) else os.path.join(str(root), text))
    top, target = fold(str(root)), fold(target)
    if os.path.commonpath([target, top]) != top:
        return None
    return os.path.relpath(target, top).replace(os.sep, "/")


def listed(relative):
    """True when this folded relative path is one of the files above, in any spelling of its letters."""
    return any(fold(name) == relative for name in FILES) or any(pattern.fullmatch(relative) for pattern in PATTERNS)


def on_disk(root, relative):
    """The path of the file as it is spelled on disk, found one folder at a time, or None. A link anywhere on the way is not followed."""
    here = str(root)
    for part in relative.split("/"):
        try:
            entries = [entry for entry in os.scandir(here) if fold(entry.name) == part]
        except OSError:
            return None
        if len(entries) != 1 or entries[0].is_symlink():
            return None
        here = entries[0].path
    return here if os.path.isfile(here) else None


def read_lines(path):
    try:
        if os.path.getsize(path) > MAX_BYTES:
            raise ApiError(409, "file_too_big", "This file is too big to show here.")
        with open(path, "rb") as stream:
            return stream.read().decode("utf-8-sig").splitlines()
    except UnicodeDecodeError:
        raise ApiError(409, "not_text", "This file is not plain text, so it cannot be shown here.")
    except OSError:
        raise ApiError(404, "file_not_found", "This file is not there.")


def read_source(app, path):
    """{"path", "lines", "is_example"} for a file on the list. `path` is the file as the repo spells it, whatever letters were asked for.

    config/schedule.json is shown from config/schedule.example.json while a person has not set a schedule, and says so."""
    if not isinstance(path, str) or not path.strip() or "\x00" in path:
        raise ApiError(404, "source_not_shown", NOT_SHOWN)
    relative = resolved(app.root, path.strip())
    if relative is None or not listed(relative):
        raise ApiError(404, "source_not_shown", NOT_SHOWN)
    found = on_disk(app.root, relative)
    example = found is None and relative == SCHEDULE
    if example:
        found = on_disk(app.root, EXAMPLE)
    if found is None:
        raise ApiError(404, "file_not_found", "This file is not there yet.")
    shown = os.path.relpath(found, str(app.root)).replace(os.sep, "/")
    return {"path": EXAMPLE if example else shown, "lines": read_lines(found), "is_example": example}
