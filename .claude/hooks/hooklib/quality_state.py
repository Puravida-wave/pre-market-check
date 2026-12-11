"""The quality check's note: the files this session edited, the state of them at the last check and the count of holds, kept in one small file
in the system's temporary folder, named by the project and the session. Nothing is written in the repo. A damaged note is started again."""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Sequence

from .quality_base import ROOT, note

KEPT_FILES = 200


def state_path(call: Dict[str, Any]) -> Path:
    """Where this session's note is kept: in the temporary folder, by project and session."""
    session = call.get("session_id") if isinstance(call.get("session_id"), str) else "unknown"
    digest = hashlib.sha1(("%s|%s" % (ROOT, session)).encode("utf-8")).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / ("premarket-quality-%s.json" % digest)


def fresh_state() -> Dict[str, Any]:
    """A note of a session that has edited nothing."""
    return {"touched": [], "checked": "", "red": {"seen": "", "tail": ""}, "holds": 0}


def is_state(found: Any) -> bool:
    """True when the value is a note this hook wrote: its fields, each of the kind it keeps."""
    if not isinstance(found, dict) or set(found) != set(fresh_state()):
        return False
    red = found["red"]
    return (isinstance(found["touched"], list) and all(isinstance(name, str) for name in found["touched"]) and isinstance(found["checked"], str)
            and isinstance(found["holds"], int) and isinstance(red, dict) and set(red) == {"seen", "tail"})


def load_state(call: Dict[str, Any]) -> Dict[str, Any]:
    """This session's note. A note that is not there, or is damaged, is started again: the hook never locks a session on it."""
    try:
        with open(str(state_path(call)), encoding="utf-8") as handle:
            found = json.load(handle)
    except (OSError, ValueError):
        return fresh_state()
    return found if is_state(found) else fresh_state()


def save_state(call: Dict[str, Any], state: Dict[str, Any]) -> None:
    """Keep the note, by writing a file beside it and moving it into place. Raises OSError."""
    path = state_path(call)
    scratch = path.with_suffix(".%d.tmp" % os.getpid())
    scratch.write_text(json.dumps(state), encoding="utf-8")
    os.replace(str(scratch), str(path))


def note_touched(call: Dict[str, Any], relative: str) -> None:
    """Remember that this session edited a dashboard code file, for the check before stopping."""
    state = load_state(call)
    if relative not in state["touched"]:
        state["touched"] = (state["touched"] + [relative])[-KEPT_FILES:]
        keep(call, state)


def fingerprint(names: Sequence[str]) -> str:
    """One value for the state of these files: it changes when one is written."""
    stamps = ["%s:%d:%d" % (name, info.st_mtime_ns, info.st_size) for name, info in ((name, (ROOT / name).stat()) for name in sorted(names))]
    return hashlib.sha1("|".join(stamps).encode("utf-8")).hexdigest()


def keep(call: Dict[str, Any], state: Dict[str, Any]) -> bool:
    """Keep the note. When that cannot be done, say so and answer False: a hold that cannot be counted is not made."""
    try:
        save_state(call, state)
    except OSError as problem:
        note("The quality check could not keep its note (%s), so it cannot count its holds and does not hold." % problem)
        return False
    return True
