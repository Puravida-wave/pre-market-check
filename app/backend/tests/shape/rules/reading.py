"""Reading Python for the rules: a file as a module with its tree, and the small finders every rule is made of."""
from __future__ import annotations

import ast
import functools
import io
import re
import tokenize
import tomllib
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from shape.rules.tables import layer_of

BACKEND = Path(__file__).resolve().parents[3]       # app/backend
REPO_ROOT = BACKEND.parents[1]
PACKAGE = BACKEND / "desk"
TESTS = BACKEND / "tests"
REPO_TESTS = REPO_ROOT / "tests"
ENGINE = REPO_ROOT / "premarket"
PYPROJECT = BACKEND / "pyproject.toml"
APP = "desk"
OLDEST = re.compile(r">=\s*(\d+)\.(\d+)")

Found = tuple[int, str]


@dataclass(frozen=True)
class Module:
    """A file read: its path as a failure shows it, its name in the package, its layer, its text, its tree and its lines of code."""

    path: str
    name: str
    layer: str | None
    source: str
    tree: ast.Module
    code: set[int]

    @property
    def lines(self) -> list[str]:
        """The lines of the text."""
        return self.source.splitlines()


@dataclass(frozen=True)
class Rule:
    """One sentence, and a function that finds every place a module breaks it."""

    sentence: str
    find: Callable[[Module], list[Found]]


IGNORED_TOKENS = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}
DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


@functools.cache
def project() -> dict[str, Any]:
    """The [project] table of app/backend/pyproject.toml."""
    table: dict[str, Any] = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]
    return table


@functools.cache
def oldest_python() -> tuple[int, int]:
    """The oldest Python the App runs on, as pyproject.toml's `requires-python` says it: ">=3.11" gives (3, 11)."""
    said = str(project()["requires-python"])
    found = OLDEST.fullmatch(said.strip())
    if found is None:
        raise ValueError(f"pyproject.toml's requires-python is {said!r}: the rules read only the form '>=X.Y'.")
    return int(found[1]), int(found[2])


def parse(source: str, filename: str = "<unknown>") -> ast.Module:
    """The tree of a text, read as the oldest Python the App runs on reads it: a later syntax is a SyntaxError."""
    return ast.parse(source, filename=filename, feature_version=oldest_python())


def docstring_node(node: ast.AST) -> ast.Expr | None:
    """The docstring of a module, a class or a function, as its statement, or None."""
    body = getattr(node, "body", None)
    first = body[0] if isinstance(body, list) and body else None
    is_text = isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str)
    return first if is_text and isinstance(node, (ast.Module, ast.ClassDef, *DEFINITIONS)) else None


def code_lines(source: str, tree: ast.Module) -> set[int]:
    """The lines that hold code: a token that is not a comment or a break, and not a docstring."""
    lines: set[int] = set()
    for token in tokenize.generate_tokens(io.StringIO(source).readline):
        if token.type not in IGNORED_TOKENS:
            lines.update(range(token.start[0], token.end[0] + 1))
    for node in ast.walk(tree):
        doc = docstring_node(node)
        if doc is not None:
            lines.difference_update(range(doc.lineno, (doc.end_lineno or doc.lineno) + 1))
    return lines


def module_of(source: str, name: str = "sample", layer: str | None = None, path: str = "sample.py") -> Module:
    """A text as a module: `path` is how a failure names it, `name` its dotted name in desk, `layer` its layer."""
    tree = parse(source)
    return Module(path, name, layer, source, tree, code_lines(source, tree))


def read_module(path: Path, name: str, layer: str | None) -> Module:
    """A file as a module, named by its path from the repo's root."""
    return module_of(path.read_text(encoding="utf-8"), name, layer, path.relative_to(REPO_ROOT).as_posix())


def parsed(paths: list[Path], name_of: Callable[[Path], str]) -> list[Module]:
    """The files that parse, as modules. A file that does not parse is the syntax rule's to report."""
    found = []
    for path in paths:
        try:
            found.append(read_module(path, name_of(path), layer_of(name_of(path))))
        except SyntaxError:
            continue
    return found


def package_name(path: Path) -> str:
    """The dotted name of a module of desk in its package: desk/views/morning.py is `views.morning`."""
    return ".".join(path.relative_to(PACKAGE).with_suffix("").parts)


def dotted(node: ast.AST) -> str:
    """The name an expression is written as: `os.path.join`. Empty when it is not a plain name."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute) and dotted(node.value):
        return f"{dotted(node.value)}.{node.attr}"
    return ""


def import_aliases(tree: ast.Module) -> dict[str, str]:
    """What each imported name stands for: `import os as o` gives o -> os, `from os import replace` gives replace -> os.replace."""
    aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            aliases.update({(a.asname or a.name).split(".")[0]: a.name if a.asname else a.name.split(".")[0] for a in node.names})
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            aliases.update({a.asname or a.name: f"{node.module}.{a.name}" for a in node.names})
    return aliases


def calls_of(module: Module) -> Iterator[tuple[ast.Call, str]]:
    """Every call, with the name it is made by once the imports are followed."""
    aliases = import_aliases(module.tree)
    for node in ast.walk(module.tree):
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            head, _, rest = name.partition(".")
            yield node, (f"{aliases[head]}.{rest}" if rest else aliases[head]) if head in aliases else name


def type_only_lines(tree: ast.Module) -> set[int]:
    """The lines inside `if TYPE_CHECKING:` (or `if typing.TYPE_CHECKING:`): what is imported there names a type and runs nothing."""
    lines: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and dotted(node.test).split(".")[-1] == "TYPE_CHECKING":
            for statement in node.body:
                lines.update(range(statement.lineno, (statement.end_lineno or statement.lineno) + 1))
    return lines


def imported_names(module: Module) -> list[tuple[int, str]]:
    """Every module an import can reach, as an absolute dotted name: `from . import x` in a module of views/ gives desk.views.x."""
    package = [APP, *module.name.split(".")[:-1]]
    found: list[tuple[int, str]] = []
    for node in ast.walk(module.tree):
        if isinstance(node, ast.Import):
            found.extend((node.lineno, alias.name) for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - (node.level - 1)] if node.level else []
            start = ".".join(base + ([node.module] if node.module else []))
            found.append((node.lineno, start))
            found.extend((node.lineno, f"{start}.{alias.name}") for alias in node.names)
    return found


def run_time_imports(module: Module) -> list[tuple[int, str]]:
    """The imports of a module that run: every one of imported_names but those under `if TYPE_CHECKING:`."""
    types_only = type_only_lines(module.tree)
    return [(line, name) for line, name in imported_names(module) if line not in types_only]


def functions_of(module: Module) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    """Every function and method of a module, at any depth."""
    return [node for node in ast.walk(module.tree) if isinstance(node, DEFINITIONS)]


def lines_of(module: Module, node: ast.AST) -> int:
    """How many lines of code a node spans."""
    end = getattr(node, "end_lineno", None) or node.lineno
    return len(module.code & set(range(node.lineno, end + 1)))


def blocks_of(node: ast.AST) -> Iterator[list[ast.stmt]]:
    """The blocks of statements a statement holds: its body, its else, its finally and each of its handlers."""
    for field in ("body", "orelse", "finalbody"):
        block = getattr(node, field, None)
        if isinstance(block, list):
            yield block
    for handler in getattr(node, "handlers", []):
        yield handler.body


def own_nodes(fn: ast.AST) -> Iterator[ast.AST]:
    """The nodes of a function that are its own: not those of a function inside it."""
    stack = list(ast.iter_child_nodes(fn))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, DEFINITIONS):
            stack.extend(ast.iter_child_nodes(node))


def is_test(fn: ast.AST) -> bool:
    """A function whose name says it is a test."""
    return getattr(fn, "name", "").startswith("test")


def last_name(node: ast.AST) -> str:
    """The last part of a name: `skip` in `unittest.skip`."""
    return node.attr if isinstance(node, ast.Attribute) else getattr(node, "id", "")
