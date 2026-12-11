"""Which files the rules judge: every module of desk, every Python file under app/backend/tests, and the helpers of the repo's tests/ that
the App's tests import. Found, never listed.

A list of files that somebody has to extend is how a helper escaped the rules before: a new helper joined a test and nothing judged it. So
every file under app/backend/tests is judged, in any folder, and a module straight in the repo's tests/ is judged when a file of the App's
tests imports it, or such a helper does in turn. The workshop's own two (size.py says which) are judged too, but the search stops at them:
what they import is the workshop's, as it shipped before this build."""
from __future__ import annotations

import ast
import functools
from pathlib import Path

from shape.rules.reading import BACKEND, ENGINE, PACKAGE, REPO_TESTS, TESTS, parse
from shape.rules.size import THE_WORKSHOPS_HELPERS

WORKSHOPS_OWN = frozenset(Path(path).stem for path in THE_WORKSHOPS_HELPERS)
NOT_THE_ENGINES = ("__pycache__",)   # what Python writes for itself is not the engine's Python
APP_FOLDER = BACKEND.parent
# What is in app/ but is not written by a person: the installed packages, the build, the recorded answers of the engine (the capture
# writes them, as the engine answered) and what Python writes for itself.
NOT_WRITTEN = ("node_modules", "dist", "__pycache__", ".pytest_cache")
RECORDINGS = APP_FOLDER / "contract" / "real"


def server_files(package: Path = PACKAGE) -> list[Path]:
    """Every module of desk."""
    if not package.is_dir():
        raise AssertionError(f"{package} does not exist: the App's server is not there, so its shape cannot be held.")
    return sorted(package.rglob("*.py"))


def engine_files(engine: Path = ENGINE) -> list[Path]:
    """Every module of the engine: premarket/."""
    return sorted(path for path in engine.rglob("*.py") if not set(path.relative_to(engine).parts) & set(NOT_THE_ENGINES))


def app_source_files(app: Path = APP_FOLDER) -> list[Path]:
    """Every file of app/ that a person writes: not what is installed, built, recorded or written by Python."""
    recordings = app / RECORDINGS.relative_to(APP_FOLDER)
    return sorted(path for path in app.rglob("*") if path.is_file() and not set(path.relative_to(app).parts) & set(NOT_WRITTEN)
                  and not path.is_relative_to(recordings))


def app_test_files(folder: Path = TESTS) -> list[Path]:
    """Every Python file under the App's tests, in every folder."""
    return sorted(path for path in folder.rglob("*.py") if "__pycache__" not in path.parts)


def top_names(path: Path) -> set[str]:
    """The first part of every module a file imports by an absolute name, an import inside a function too."""
    names: set[str] = set()
    for node in ast.walk(parse(path.read_text(encoding="utf-8"), str(path))):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.split(".")[0])
    return names


@functools.cache
def repo_helpers(folder: Path = TESTS, repo_tests: Path = REPO_TESTS) -> tuple[str, ...]:
    """The names of the modules straight in the repo's tests/ that a file of the App's tests imports, or such a helper does in turn,
    sorted. A name the App's tests have themselves (a module or a folder straight in `folder`) is the App's: it comes first on the path."""
    own = {path.stem for path in folder.glob("*.py")} | {path.name for path in folder.iterdir() if path.is_dir()}
    theirs = {path.stem for path in repo_tests.glob("*.py")} - own
    helpers: set[str] = set()
    pending = list(app_test_files(folder))
    while pending:
        for name in top_names(pending.pop()) & theirs - helpers:
            helpers.add(name)
            if name not in WORKSHOPS_OWN:
                pending.append(repo_tests / f"{name}.py")
    return tuple(sorted(helpers))


def files_of_the_tests(folder: Path = TESTS, repo_tests: Path = REPO_TESTS) -> list[Path]:
    """What the rules for tests judge: every file of the App's tests, and the helpers of the repo's tests/ they import."""
    return app_test_files(folder) + [repo_tests / f"{name}.py" for name in repo_helpers(folder, repo_tests)]


def module_key(path: Path, folder: Path = TESTS) -> str:
    """How a test imports this file: `join.conftest` for app/backend/tests/join/conftest.py, `support` for a helper of the repo's
    tests/."""
    inside = path.is_relative_to(folder)
    return ".".join(path.relative_to(folder).with_suffix("").parts) if inside else path.stem


def is_a_repo_helper(relative: str, folder: Path = TESTS, repo_tests: Path = REPO_TESTS) -> bool:
    """A module straight in the repo's tests/ (`relative` is its path from the repo's root) that the App's tests import, or a helper of
    theirs does in turn."""
    path = Path(relative)
    return path.suffix == ".py" and path.parent == Path(repo_tests.name) and path.stem in repo_helpers(folder, repo_tests)
