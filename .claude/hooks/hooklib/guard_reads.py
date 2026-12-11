"""The guard's decision about a read or a search: nothing outside the project in a run nobody watches or for a helper, a search of a run nobody
watches names a folder, and never a place of answers (NO_READ), at any depth of the project. Paths are compared folded."""
import os

from .paths import fold, inside
from .refusal import block
from .rules import COPIES, MARKS_FOLDER, NO_READ, NO_READ_FILES, SEARCH_GLOB, WILDCARDS


def is_secret(relative):
    """A place the agent may not read, or a file inside one, at any depth of the project. relative is folded."""
    padded = "/" + relative + "/"
    return any("/" + secret + "/" in padded for secret in NO_READ) or NO_READ_FILES.search(relative) is not None


def holds_secret(relative, glob=""):
    """A folder with a place the agent may not read inside it, or on the way to one at any depth: `evals` holds evals/golden, and so does
    a folder `evals` somewhere below the project. The project itself is not asked here (names_no_folder asks, for a run nobody watches). A
    copy of the project (a worktree) holds them all. The unseen day's drafts folder holds its marks, unless the glob can only match drafts."""
    if relative in ("", "."):
        return False
    parts = relative.split("/")
    if relative == COPIES or (relative.startswith(COPIES + "/") and len(parts) <= len(COPIES.split("/")) + 1):
        return True
    if relative.endswith(MARKS_FOLDER) and not fold(glob).endswith(".md"):
        return True
    return any(parts[-size:] == secret.split("/")[:size] for secret in NO_READ for size in range(1, len(secret.split("/"))))


def literal_head(glob):
    """The folders a glob names before its first wildcard: 'evals/golden/*.json' gives 'evals/golden'."""
    head = []
    for part in glob.replace("\\", "/").split("/"):
        if WILDCARDS.search(part):
            break
        head.append(part)
    return "/".join(head)


def names_a_secret(glob):
    text = fold(glob).replace("\\", "/")
    return any(secret in text for secret in NO_READ) or "marks.json" in text and "held_out" in text


def search_places(project, tool, args):
    """(the folder a Grep or Glob looks in, and the folder its glob starts at) as project paths, '' when the call gives none. A Grep looks in
    `path` and filters by `glob`; a Glob looks in `path` for `pattern`."""
    base = args.get("path") or ""
    glob = args.get(SEARCH_GLOB[tool])
    glob = glob if isinstance(glob, str) else ""
    return base, os.path.join(base, literal_head(glob)) if glob else base


def outside_project(project, tool, args):
    """The first place a read or a search would reach that is outside the project, as given, or None."""
    if tool == "Read":
        given = args.get("file_path") or args.get("path") or ""
        return given if given and inside(project, given) is None else None
    for place in search_places(project, tool, args):
        if place and inside(project, place) is None:
            return place
    return None


def names_no_folder(project, tool, args):
    """True when a search names no folder, or only the project itself, or a folder that holds a place of answers."""
    _, start = search_places(project, tool, args)
    folder = inside(project, start)
    return folder in (None, ".") or holds_secret(folder, args.get(SEARCH_GLOB[tool]) or "")


def reached_secret(project, tool, args):
    """The first place a read or a search would reach that is not the agent's to read, or None."""
    if tool == "Read":
        relative = inside(project, args.get("file_path") or args.get("path") or "")
        return relative if relative is not None and is_secret(relative) else None
    base = args.get("path") or ""
    glob = args.get(SEARCH_GLOB[tool])
    glob = glob if isinstance(glob, str) else ""
    folder = inside(project, base)
    if folder is not None and (is_secret(folder) or holds_secret(folder, glob)):
        return folder
    if not glob:
        return None
    if names_a_secret(glob):
        return fold(glob)
    head = inside(project, os.path.join(base, literal_head(glob)))
    return head if head is not None and (is_secret(head) or holds_secret(head, glob)) else None


def judge_read(tool, args, project, nobody, helper):
    """Refuse a read or a search that reaches outside the project, names no folder, or reaches a place of answers. Returns when it may go
    on to the permission rules."""
    if nobody or helper:      # a person's own session keeps Claude Code's question about a folder beside the project
        stray = outside_project(project, tool, args)
        if stray:
            block("The agent reads inside this project only, and '%s' is outside it. Ask a person to bring in what you need." % stray)
    if nobody and tool in SEARCH_GLOB and names_no_folder(project, tool, args):
        block("Name the folder to search, like inputs/<day> or runs/<day>: a search of the whole project, or of a folder that holds the "
              "answer keys, is not allowed in a run that nobody watches.")
    secret = reached_secret(project, tool, args)
    if secret:
        block("'%s' holds answers. The answer keys, the finished chapters, the finished example runs, the "
              "facilitator notes and the unseen day's scores are for people." % secret)
