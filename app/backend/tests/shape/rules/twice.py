"""One source of truth: no function of desk is a copy of one in the engine (premarket/), nor of another function of desk."""
from __future__ import annotations

import ast
import copy
import functools
from collections.abc import Callable

from shape.rules.files import engine_files, server_files
from shape.rules.proving import Proof
from shape.rules.reading import Found, Module, Rule, docstring_node, functions_of, lines_of, module_of, read_module

COPY_LINES = 6   # a function shorter than this may read like another by chance
BLOCKS = ("body", "orelse", "finalbody")   # the fields of a node that hold a list of statements

Index = dict[tuple[str, str], list[str]]   # (name, normalised body) -> every "path:line" that has it


def positioned(fn: ast.AST) -> list[ast.arg | ast.Name]:
    """The arguments and the stored names of a function, in the order they first appear in the text."""
    found = [n for n in ast.walk(fn) if isinstance(n, ast.arg) or (isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store))]
    return sorted(found, key=lambda n: (n.lineno, n.col_offset))


def without_annotations(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
    """Take away, in place, every annotation of a function: of its parameters and its return, and of its local names (`x: int = 1` is
    `x = 1`, and `x: int` alone is nothing)."""
    fn.returns = None
    for node in ast.walk(fn):
        if isinstance(node, ast.arg):
            node.annotation = None
    blocks = [block for node in ast.walk(fn) for block in (getattr(node, field, None) for field in BLOCKS) if isinstance(block, list)]
    for block in blocks:
        block[:] = [ast.Assign(targets=[s.target], value=s.value, type_comment=None) if isinstance(s, ast.AnnAssign) else s
                    for s in block if not (isinstance(s, ast.AnnAssign) and s.value is None)]


def normalised(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """A function without its docstring and its annotations (of its parameters, its return and its local names), and with its local names
    renamed in order of first use: two copies of one body read alike, however each is annotated."""
    clone = copy.deepcopy(fn)
    doc = docstring_node(clone)
    if doc is not None:
        clone.body.remove(doc)
    without_annotations(clone)
    names: dict[str, str] = {}
    for node in positioned(clone):
        names.setdefault(node.arg if isinstance(node, ast.arg) else node.id, f"local{len(names):d}")
    for node in ast.walk(clone):
        if isinstance(node, ast.arg):
            node.arg = names[node.arg]
        elif isinstance(node, ast.Name) and node.id in names:
            node.id = names[node.id]
    return ast.dump(clone.args) + "".join(ast.dump(statement) for statement in clone.body)


def keyed(module: Module) -> list[tuple[ast.FunctionDef | ast.AsyncFunctionDef, tuple[str, str]]]:
    """The functions of a module long enough to be a copy, each with its name and normalised body."""
    return [(fn, (fn.name, normalised(fn))) for fn in functions_of(module) if lines_of(module, fn) >= COPY_LINES]


def index_of(modules: list[Module]) -> Index:
    """Where each function long enough to be a copy is, by its name and normalised body."""
    index: Index = {}
    for module in modules:
        for fn, key in keyed(module):
            index.setdefault(key, []).append(f"{module.path}:{fn.lineno:d}")
    return index


@functools.cache
def engine_functions() -> Index:
    """The functions of the engine: every module under premarket/ but Practice's built screens."""
    return index_of([read_module(path, path.stem, None) for path in engine_files()])


@functools.cache
def desk_functions() -> Index:
    """The functions of desk."""
    return index_of([read_module(path, path.stem, None) for path in server_files()])


def copies_of(*indexes: Callable[[], Index]) -> Callable[[Module], list[Found]]:
    """A finder of the functions of a module that are also somewhere else in these indexes (the function itself is not its own copy)."""
    def find(module: Module) -> list[Found]:
        found: list[Found] = []
        for fn, key in keyed(module):
            itself = f"{module.path}:{fn.lineno:d}"
            elsewhere = [place for index in indexes for place in index().get(key, []) if place != itself]
            found += [(fn.lineno, f"{fn.name} is the same as {elsewhere[0]}")] if elsewhere else []
        return found
    return find


NOTHING_TWICE = Rule("No function is a copy of one in the engine (premarket/) or of another in desk: use that one (same name, same body, "
                     "local names and annotations aside).", copies_of(engine_functions, desk_functions))

PAD = "def pad(text, width):\n    out = text\n    while len(out) < width:\n        out = out + ' '\n    return out\n    x = 1\n    y = 2\n"
PAD_RENAMED = ('def pad(value, size):\n    """Pads."""\n    done = value\n    while len(done) < size:\n        done = done + " "\n'
               "    return done\n    x = 1\n    y = 2\n")
PAD_LONGER = PAD.replace("out = text\n", "out = text\n    out = out.strip()\n")
PAD_SHORT = "def pad(text, width):\n    return text.ljust(width)\n"
PAD_TYPED = ("def pad(text: Sequence[str], width: int) -> Any:\n    out: Any = text\n    while len(out) < width:\n"
             "        out = out + ' '\n    return out\n    x = 1\n    y = 2\n")
STAND_IN = Rule(NOTHING_TWICE.sentence, copies_of(lambda: index_of([module_of(PAD, path="premarket/text.py")])))
PAD_IN_DESK = Rule(NOTHING_TWICE.sentence, copies_of(lambda: index_of([module_of(PAD, path="app/backend/desk/views/text.py")])))

PROOFS = (
    Proof(STAND_IN, PAD_LONGER, PAD_RENAMED, 1),
    Proof(STAND_IN, PAD_SHORT, PAD, 1),
    Proof(STAND_IN, PAD_SHORT, PAD_TYPED, 1),
    Proof(PAD_IN_DESK, PAD, PAD, 1, {"path": "app/backend/desk/views/text.py"}, {"path": "app/backend/desk/sources/text.py"}),
)
