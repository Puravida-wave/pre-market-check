"""The code samples of the repo, as plain values.

A sample is a real file of the repo that a test runs, so that what a person copies is what was tested. They are the files of examples/
(less examples/loop, which the agent may not read) and the `*.sample.tsx` files of the shared parts of the screens. Nothing here is pasted
into a guide or a page: a screen shows a sample by asking for the file.

`list_samples` is the only list there is. `read_sample` reads a path only when the listing gives it, so a person cannot ask for a file by
a path of their own making. A link is never entered, named or read. The module knows nothing of HTTP: what it cannot do it says with its
own error, `SampleError`, and whoever serves the samples turns that into an answer."""
from __future__ import annotations

import itertools
import os
import stat
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

ENGINE = "examples"
SHARED = "practice-web/src/shared"
SOURCES = ((ENGINE, "engine", ""), (SHARED, "shared", ".sample.tsx"))   # a folder of the repo, the group its samples are in, how their names end
LEFT_OUT = frozenset(("examples/loop",))      # what the agent may not read is never a sample, whatever the letters of its name
PASSED_OVER = ("__pycache__",)               # what a machine leaves beside a sample; a name that begins with a dot is passed over too
MAX_SAMPLES = 500        # the most a listing names: it says when there are more
MAX_BYTES = 256 * 1024   # a sample larger than this is listed with its size and is not read
NOT_LISTED, NOT_TEXT, UNREADABLE = "not_listed", "not_text", "unreadable"


class SampleError(Exception):
    """A sample cannot be listed or read. `reason` is NOT_LISTED, NOT_TEXT or UNREADABLE. The message is the sentence a person reads: it
    says which sample or which folder of the repo, and never a folder of this machine."""

    def __init__(self, reason: str, sentence: str) -> None:
        super().__init__(sentence)
        self.reason = reason


def folder_of(root: Path, base: str) -> Optional[Path]:
    """root/base when it is a folder and no part of the way to it is a link, else None. A folder that is not there holds no samples."""
    here = Path(root)
    for part in base.split("/"):
        here = here / part
        try:
            found = os.lstat(str(here))
        except FileNotFoundError:
            return None
        except OSError as problem:
            raise SampleError(UNREADABLE, "The folder %s could not be read, so its samples are not listed." % base) from problem
        if not stat.S_ISDIR(found.st_mode):
            return None
    return here


def is_passed_over(name: str, relative: str) -> bool:
    """True for a name no sample has: hidden, left by a machine, or part of what the agent may not read."""
    return name.startswith(".") or name in PASSED_OVER or relative.casefold() in LEFT_OUT


def files_under(top: Path, relative: str) -> Iterator[Tuple[str, os.DirEntry]]:
    """(path from the repo folder, entry) of every regular file under a folder, folder by folder in name order. A link is neither
    entered nor named: with `follow_symlinks=False` it is neither a folder nor a file."""
    try:
        with os.scandir(str(top)) as entries:
            found = sorted(entries, key=lambda entry: entry.name)
    except OSError as problem:
        raise SampleError(UNREADABLE, "The folder %s could not be read, so its samples are not listed." % relative) from problem
    for entry in found:
        here = "%s/%s" % (relative, entry.name)
        if is_passed_over(entry.name, here):
            continue
        if entry.is_dir(follow_symlinks=False):
            yield from files_under(Path(entry.path), here)
        elif entry.is_file(follow_symlinks=False):
            yield here, entry


def sample_files(root: Path) -> Iterator[Dict[str, Any]]:
    """The row of every sample of the repo: its path, its group and its size, the examples first and each group in name order."""
    for base, group, ending in SOURCES:
        top = folder_of(root, base)
        for relative, entry in (files_under(top, base) if top is not None else ()):
            if relative.endswith(ending):
                yield {"path": relative, "group": group, "bytes": size_of(entry, relative)}


def size_of(entry: os.DirEntry, relative: str) -> int:
    """How many bytes a file has, as the folder lists it."""
    try:
        return entry.stat(follow_symlinks=False).st_size
    except OSError as problem:
        raise SampleError(UNREADABLE, "The sample %s could not be read: it was moved or is not readable." % relative) from problem


def list_samples(root: Any) -> Dict[str, Any]:
    """{"samples": [{"path", "group", "bytes"}], "truncated"}: the samples of the repo folder `root`, `truncated` when there are more
    than a listing names. A folder that cannot be read raises SampleError and is never an empty list."""
    rows: List[Dict[str, Any]] = list(itertools.islice(sample_files(Path(root)), MAX_SAMPLES + 1))
    return {"samples": rows[:MAX_SAMPLES], "truncated": len(rows) > MAX_SAMPLES}


def text_of(root: Path, row: Dict[str, Any]) -> Optional[str]:
    """The text of a listed sample, or None when it is larger than MAX_BYTES. The file is opened without following a link. Raises
    SampleError when it cannot be read and when it is not text."""
    if row["bytes"] > MAX_BYTES:
        return None
    try:
        descriptor = os.open(str(Path(root) / row["path"]), os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(descriptor, "rb") as handle:
            data = handle.read(MAX_BYTES + 1)
    except OSError as problem:
        raise SampleError(UNREADABLE, "The sample %s could not be read: it was moved or is not readable." % row["path"]) from problem
    if len(data) > MAX_BYTES:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as problem:
        raise SampleError(NOT_TEXT, "The sample %s is not text, so it cannot be shown here." % row["path"]) from problem


def read_sample(root: Any, path: Any) -> Dict[str, Any]:
    """{"path", "group", "bytes", "text", "too_big"}: one sample, by a path the listing gave. `text` is None when the sample is larger
    than MAX_BYTES, and `too_big` says so. Raises SampleError for any other path, however it is spelled, and for a sample that cannot
    be read or is not text."""
    listed = [row for row in list_samples(root)["samples"] if row["path"] == path] if isinstance(path, str) else []
    if not listed:
        raise SampleError(NOT_LISTED, "This is not one of the code samples.")
    text = text_of(Path(root), listed[0])
    return dict(listed[0], text=text, too_big=text is None)
