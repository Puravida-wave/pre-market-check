"""Read and write files without surprises. A write leaves the old text or the new text, never half of it. A read gives None for a
file that is missing, unreadable or not JSON, so a reader decides what that means."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def parse_json(text, **options):
    """The one way the engine, Practice and the App parse JSON: what json.loads gives (`options` are its own, such as parse_constant), and a
    ValueError for any text that is not JSON. A text nested a thousand levels deep, which the agent may write into findings.json, makes json
    raise RecursionError, which is not a ValueError; here it is "not JSON" too, so a reader that says no to a file that is not JSON says no
    to this one."""
    try:
        return json.loads(text, **options)
    except RecursionError as problem:
        raise ValueError("nested too deep to be read") from problem


def read_json(path):
    """The parsed JSON, or None when the file is missing, unreadable or not JSON."""
    try:
        return parse_json(Path(path).read_text(encoding="utf-8"))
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


def write_new(path, text):
    """Write a text file that must not be there yet, whole or not at all, and leave it read-only. A file already there is never replaced
    or touched: FileExistsError. The text goes to a temporary file beside it first and is linked into place, so a crash leaves no half
    file under the name."""
    path = Path(path)
    handle, temporary = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o444)
        os.link(temporary, str(path))      # fails when the name is taken, where a rename would replace it
    finally:
        try:
            os.unlink(temporary)
        except OSError:
            pass
