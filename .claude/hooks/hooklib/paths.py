"""A path as the hooks compare it: resolved, relative to the project, with its letter case and letter forms folded."""
import os
import unicodedata


def fold(path):
    """Some file systems ignore case and letter forms, so compare the folded path."""
    return unicodedata.normalize("NFKC", path).casefold()


def inside(project, path):
    """The folded path relative to the project ('.' for the project itself), or None when it points outside it.

    Both sides are folded before they are compared: a file system that ignores case (macOS, Windows) reads a different
    spelling of a folder as the same folder, so the hook must too. A path that starts with ~ is the home folder, as the tools read it."""
    path = os.path.expanduser(path)
    target = os.path.realpath(path if os.path.isabs(path) else os.path.join(project, path))
    root, target = fold(project), fold(target)
    if os.path.commonpath([target, root]) != root:
        return None
    return os.path.relpath(target, root).replace(os.sep, "/")


def project_of(call):
    """The project folder: CLAUDE_PROJECT_DIR, else the event's cwd, else the folder the hook was started in. Resolved."""
    return os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or call.get("cwd") or os.getcwd())
