"""Noticing that a Python file was written: what restarts the backend. A look at the files' times and sizes, every so often, as uvicorn's
own `--reload` looks, so nothing here needs a package."""
from __future__ import annotations

import os
from collections.abc import Sequence
from pathlib import Path

from desk_dev.machine import Layout

IGNORED = frozenset({"__pycache__", "node_modules", "webapp"})      # what Python writes, what npm installs, Practice's screens
Look = dict[Path, tuple[int, int]]


def folders_to_watch(layout: Layout) -> tuple[Path, ...]:
    """The App's server and the engine it imports: a change in either is a change of the backend."""
    return (layout.backend / "desk", layout.engine)


class Reloader:
    """The Python files of some folders, and which of them were added, removed or written since the last look."""

    def __init__(self, folders: Sequence[Path], base: Path | None = None) -> None:
        self._folders = tuple(folders)
        self._base = base
        self._seen = self._look()

    def changed(self) -> list[Path]:
        """The files that are new, gone or written since the last call, in order. A file is reported once."""
        now, before = self._look(), self._seen
        self._seen = now
        return sorted(path for path in now.keys() | before.keys() if now.get(path) != before.get(path))

    def shown(self, path: Path) -> str:
        """A file as it is named in a sentence: from the repo's folder when it is in it."""
        if self._base is not None and path.is_relative_to(self._base):
            return str(path.relative_to(self._base))
        return str(path)

    def _look(self) -> Look:
        found: Look = {}
        for folder in self._folders:
            self._walk(folder, found)
        return found

    def _walk(self, folder: Path, found: Look) -> None:
        try:
            entries = sorted(os.scandir(folder), key=lambda entry: entry.name)
        except OSError:      # a folder that is gone or cannot be read has no file to report: the next look finds it again
            return
        for entry in entries:
            if entry.name.startswith(".") or entry.name in IGNORED:
                continue
            if entry.is_dir(follow_symlinks=False):
                self._walk(Path(entry.path), found)
            elif entry.name.endswith(".py"):
                try:
                    info = entry.stat()
                except OSError:      # removed between the listing and the look
                    continue
                found[Path(entry.path)] = (info.st_mtime_ns, info.st_size)
