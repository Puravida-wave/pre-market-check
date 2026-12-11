"""The sandbox: a throwaway copy of the repo's data in a temp folder of its own, made when the dashboard starts and removed when it stops.

The copy holds what the engine needs and nothing heavy. No link is followed, and the files that must not travel (a .env, the repo's own
history, the built screens, other tools' folders) are never copied, and the copy's history settings always name a folder inside the copy
(`keep_history_inside`). The copy can be made again: the new one is built in a fresh folder beside the old one and put in its place by a
rename, so a failed reset leaves the old copy as it was."""
from __future__ import annotations

import errno
import json
import os
import shutil
import stat
import tempfile
import threading
from pathlib import Path

from premarket.core.atomic import parse_json
from premarket.core.timeutil import now_z
from premarket.ledger.history import CONFIG_FILE, DEFAULT_FOLDER, HistoryError, history_folder

from desk.sources.copy_guard import BusyError, CopyGuard
from desk.sources.history import inside

PREFIX = "premarket_dashboard_"
NEXT_PREFIX = "next-"              # a new copy while it is made: one folder of its own for each reset, beside the copy
COPY = "repo"                      # the folder of the copy inside the sandbox's own folder
PREVIOUS = "repo.previous"         # the old copy for the moment between the swap and its removal
RESET_WAIT = 20.0                  # seconds a reset waits for the requests that are still reading the copy, before it is refused
TOP_LEVEL = ("premarket", "inputs", "config", "runs", "evals", "feedback", "memory", ".claude", "agent.json", "workflow.json")
FROM_DOCS = "docs/example-runs"    # the one folder of docs/ the copy holds: the saved runs
LEFT_OUT_NAMES = frozenset({".git", "node_modules", "__pycache__", ".DS_Store", ".env"})
LEFT_OUT_PATHS = frozenset({".claude/worktrees", ".claude/settings.local.json"})
LEFT_OUT_PREFIX = ".env."          # .env.local and the like
NOT_RESET = " Nothing was reset."
# The sentence added to the `_about` of the copy's config/history.json when the repo's names a folder outside the copy.
ITS_OWN_HISTORY = ("In the sandbox's copy the history is the copy's own folder, history: the repo's settings name a folder outside the "
                   "copy, and what is done in the copy never goes into the firm's history.")


class ResetRefusedError(Exception):
    """A reset that did not happen. `code` is the error's own word and the message is the sentence a person reads."""

    def __init__(self, code: str, sentence: str) -> None:
        super().__init__(sentence)
        self.code = code


class SandboxError(Exception):
    """The copy cannot be made: the message is one sentence that names the file that stopped it, and says no copy was made."""


def is_left_out(relative: str, name: str) -> bool:
    """True for a file or folder that is never copied: by its name anywhere, or by its place in the repo."""
    return name in LEFT_OUT_NAMES or name.startswith(LEFT_OUT_PREFIX) or relative in LEFT_OUT_PATHS


def cannot_copy(named: str, problem: OSError) -> SandboxError:
    """The refusal for a file or folder of the repo (`named`, its place in it) that the copy could not take: what the disk said, and that no
    copy was made. It names the place in the repo, never the place on this machine."""
    return SandboxError("{} cannot be copied ({}), so no copy was made.".format(named, (problem.strerror or "the disk said no").lower()))


def copy_file(source: str, target: str, named: str) -> None:
    """Copy one file. A link is never followed. A file that has become a link since the folder was looked at is not copied in silence
    and not skipped: SandboxError names it (`named`, its place in the repo), and the copy of it is not made. So does a file that cannot be
    read or written."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(source, flags)
    except OSError as problem:
        if problem.errno == errno.ELOOP:
            raise SandboxError(f"{named} became a link while the copy was made, so no copy was made.") from problem
        raise cannot_copy(named, problem) from problem
    try:
        with os.fdopen(descriptor, "rb") as origin, open(target, "wb") as copy:
            shutil.copyfileobj(origin, copy)
        shutil.copystat(source, target, follow_symlinks=False)
    except OSError as problem:
        raise cannot_copy(named, problem) from problem


def copy_tree(source: Path, target: Path, relative: str) -> None:
    """Copy a folder file by file. A link is skipped, never followed, and so is whatever is left out. A folder that cannot be listed is
    SandboxError, named by its place in the repo."""
    target.mkdir(parents=True, exist_ok=True)
    try:
        with os.scandir(str(source)) as listed:
            entries = sorted(listed, key=lambda found: found.name)
    except OSError as problem:
        raise cannot_copy(relative, problem) from problem
    for entry in entries:
        here = f"{relative}/{entry.name}" if relative else entry.name
        if entry.is_symlink() or is_left_out(here, entry.name):
            continue
        if entry.is_dir(follow_symlinks=False):
            copy_tree(Path(entry.path), target / entry.name, here)
        elif entry.is_file(follow_symlinks=False):
            copy_file(entry.path, str(target / entry.name), here)


def copy_repo(source: Path, target: Path) -> None:
    """Copy what the engine needs from the repo folder `source` into `target`, its history settings naming a folder inside the copy. What is
    not in the repo is not copied; what is there and cannot be looked at is SandboxError."""
    target.mkdir(parents=True, exist_ok=True)
    for name in (*TOP_LEVEL, FROM_DOCS):
        found = source / name
        try:
            mode = os.lstat(str(found)).st_mode
        except FileNotFoundError:
            continue                   # not every repo has every folder
        except OSError as problem:
            raise cannot_copy(name, problem) from problem
        if stat.S_ISLNK(mode):
            continue
        if stat.S_ISDIR(mode):
            copy_tree(found, target / name, name)
        else:
            copy_file(str(found), str(target / name), name)
    keep_history_inside(target)


def keep_history_inside(copy: Path) -> None:
    """Make the copy's config/history.json name a folder inside the copy, so that what is done in the copy never goes into the firm's
    history: the engine's own commands run in the copy add what they wrote to the history that file names. When the repo's names a folder
    outside the copy (an absolute folder, or one that leaves it by `..` or a link), the copy's names the copy's own, `history`, with the
    repo's `_about` and the reason. One that names a folder inside it (the default) stays as the repo has it, byte for byte, and so does
    one the history cannot use: the history refuses it in the copy as well, and writes nothing."""
    try:
        folder: Path | None = history_folder(copy)
    except HistoryError:
        folder = None       # a file the history cannot use stays as the repo has it: the history refuses it in the copy as well
    if folder is None or inside(folder, copy):
        return
    settings = copy / "config" / CONFIG_FILE
    try:
        about = parse_json(settings.read_text(encoding="utf-8")).get("_about")
        words = f"{about} {ITS_OWN_HISTORY}" if isinstance(about, str) and about.strip() else ITS_OWN_HISTORY
        settings.write_text(json.dumps({"_about": words, "folder": DEFAULT_FOLDER}, indent=2) + "\n", encoding="utf-8")
    except OSError as problem:
        raise cannot_copy(f"config/{CONFIG_FILE}", problem) from problem


def remove_folder(folder: Path) -> None:
    """Remove a folder and all that is in it, when it is there."""
    if folder.exists():
        shutil.rmtree(str(folder))


class Sandbox:
    """A copy of the repo's data that a person may change as they like: the repo itself is never written.

    `folder` is the sandbox's own folder (made for this user alone), `root` the copy in it, `given` the folder as the system wrote
    it before links were resolved, and `made_at` when the copy was made, in UTC. `reset_wait` is how long a reset waits for the
    requests still reading the old copy. `generation` counts how many times the copy has been made again, and `leftover` is the name of
    an old copy that could not be removed after a reset, or None."""

    def __init__(self, source: Path, reset_wait: float = RESET_WAIT) -> None:
        folder = Path(tempfile.mkdtemp(prefix=PREFIX))
        self.source = Path(source)
        self.reset_wait = reset_wait
        self.given = os.path.abspath(str(folder))
        self.folder = folder.resolve()
        self.root = self.folder / COPY
        self.leftover: str | None = None
        self.generation = 0
        self._resetting = threading.Lock()
        done = False
        try:
            copy_repo(self.source, self.root)
            done = True
        finally:
            if not done:
                remove_folder(self.folder)
        self.made_at = now_z()

    def reset(self, guard: CopyGuard) -> str:
        """Make the copy again from the repo and answer when it was made. One reset runs at a time: a second is refused at once.
        A copy that cannot be made, or requests that are still reading the old one, leave the old copy as it was."""
        if not self._resetting.acquire(blocking=False):
            raise ResetRefusedError("day_busy", "The sandbox is already being made again. Try again when that has finished." + NOT_RESET)
        try:
            fresh = self.make_next()
            return self.put_in_place(fresh, guard)
        finally:
            self._resetting.release()

    def make_next(self) -> Path:
        """Make a new copy in a fresh folder beside the current one and answer its folder. A copy that cannot be made is removed,
        and the current copy is not touched."""
        fresh = Path(tempfile.mkdtemp(dir=str(self.folder), prefix=NEXT_PREFIX))
        done = False
        try:
            copy_repo(self.source, fresh)
            done = True
        except SandboxError as problem:
            raise ResetRefusedError("reset_failed",
                                    f"The sandbox could not be made again: {problem} The old copy is kept.{NOT_RESET}") from problem
        except OSError as problem:
            why = problem.strerror or "the repo could not be read"
            raise ResetRefusedError("reset_failed",
                                    f"The sandbox could not be made again ({why}), so the old copy is kept.{NOT_RESET}") from problem
        finally:
            if not done:
                remove_folder(fresh)
        return fresh

    def put_in_place(self, fresh: Path, guard: CopyGuard) -> str:
        """Put the new copy in the place of the current one once nobody reads the copy. The new copy is removed when it cannot take the
        place, and the current one is kept."""
        try:
            with guard.replacing(self.reset_wait):
                self.swap(fresh)
        except BusyError as problem:
            remove_folder(fresh)
            raise ResetRefusedError("day_busy",
                                    f"A check or a decision is still under way. Try again when it has finished.{NOT_RESET}") from problem
        except OSError as problem:
            remove_folder(fresh)
            why = problem.strerror or "the folder could not be changed"
            raise ResetRefusedError("reset_failed",
                                    f"The copy could not be put in place ({why}), so the old copy is kept.{NOT_RESET}") from problem
        return self.made_at

    def swap(self, fresh: Path) -> None:
        """Put the new copy in the place of the current one. A leftover of an earlier swap is removed first, so it cannot block this one.
        When the new copy cannot take the place the current one is put back. The old copy is removed last, and when that fails the
        swap has still happened: it is left for `remove`."""
        old = self.folder / PREVIOUS
        remove_folder(old)
        os.replace(str(self.root), str(old))
        try:
            os.replace(str(fresh), str(self.root))
        except OSError:
            os.replace(str(old), str(self.root))
            raise
        self.made_at = now_z()
        self.generation += 1
        try:
            shutil.rmtree(str(old))
        except OSError:
            self.leftover = old.name     # the swap has happened: the old copy is removed with the sandbox, or by the next swap

    def remove(self) -> None:
        """Remove the whole sandbox: the copy and its folder. Doing it twice is harmless."""
        remove_folder(self.folder)
