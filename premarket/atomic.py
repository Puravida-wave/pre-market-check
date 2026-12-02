"""Read and write files without surprises. A write leaves the old text or the new text, never half of it. A read gives None for a
file that is missing, unreadable or not JSON, so a reader decides what that means."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def read_json(path):
    """The parsed JSON, or None when the file is missing, unreadable or not JSON."""
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def pretty_json(value, level=0):
    """JSON in the shape the config files are kept in: indented by two spaces, a list of plain values on one line,
    and an object that holds no object, when it is an item of a list, on one line."""
    pad, closing = "  " * (level + 1), "  " * level
    if isinstance(value, dict) and value:
        body = ",\n".join("%s%s: %s" % (pad, json.dumps(key, ensure_ascii=False), pretty_json(item, level + 1))
                          for key, item in value.items())
        return "{\n%s\n%s}" % (body, closing)
    if isinstance(value, list) and any(isinstance(item, (dict, list)) for item in value):
        body = ",\n".join(pad + (json.dumps(item, ensure_ascii=False) if is_flat(item) else pretty_json(item, level + 1))
                          for item in value)
        return "[\n%s\n%s]" % (body, closing)
    return json.dumps(value, ensure_ascii=False)


def is_flat(value):
    return isinstance(value, dict) and not any(isinstance(item, dict) for item in value.values())


def write_json(path, document):
    """Write a settings file in the shape pretty_json gives it."""
    write_text(path, pretty_json(document) + "\n")


def write_text(path, text):
    """Write text to path through a temporary file in the same folder, then swap it into place."""
    path = Path(path)
    handle, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, str(path))
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def write_bytes(path, data):
    """The same for bytes. Used when a file has to keep its exact line endings."""
    path = Path(path)
    handle, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o644)
        os.replace(temporary, str(path))
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise
