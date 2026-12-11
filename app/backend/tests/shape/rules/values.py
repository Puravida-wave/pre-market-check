"""What a value at a module's own level may be, for the rule that a module holds no state (hygiene.NO_MUTABLE_MODULE_STATE). The question
for each value is whether it can change once the module is imported, not whether it is written as a literal: a constant, a value worked
out at import from constants, a tuple of references, a type, or a value a framework or the App builds once and nothing changes."""
from __future__ import annotations

import ast
import dataclasses
import itertools
import re
from collections.abc import Iterator
from dataclasses import dataclass

from shape.rules.reading import APP, DEFINITIONS, Module, blocks_of, dotted

TYPING_NAMES = ("Any", "Callable", "Dict", "FrozenSet", "Iterable", "List", "Mapping", "Optional", "Sequence", "Set", "Tuple",
                "Type", "Union")
CAPITALS = re.compile(r"^[A-Z][A-Z0-9_]*$")
CAPWORDS = re.compile(r"^[A-Z][a-z]\w*$")     # how a class is named: CsvFile, not CSV_FILE and not first
# The generic types a type alias is written with in the oldest Python the App runs on, and the builtin types a union is made of.
TYPE_FORMS = (*TYPING_NAMES, "Literal", "Annotated", "list", "dict", "tuple", "set", "frozenset", "type", "Iterator", "Generator",
              "Awaitable", "ClassVar", "Final", "Required", "NotRequired")
TYPE_VARIABLES = ("TypeVar", "ParamSpec", "TypeVarTuple")
BUILTIN_TYPES = ("int", "float", "str", "bytes", "bool", "object", "complex")
# The frozen dataclasses of the App whose values a module may hold at its level, alone or in a tuple. tests/shape/test_server.py holds that
# each is @dataclass(frozen=True), so this list cannot hide a type that changes.
FROZEN_TYPES = ("desk.schemas.endpoints.Endpoint", "desk.schemas.endpoints.Field")
# The builders of the App whose answer a module may hold at its level, called on types and constants. tests/shape/test_server.py holds
# that each is annotated to return a tuple of str and does return one, so this list cannot hide a builder that answers a value that changes.
BUILDERS = ("desk.sources.held.keys_of",)
TYPE_ADAPTER = "pydantic.TypeAdapter"
CONFIG_DICT = "pydantic.ConfigDict"
WITH_CONFIG = "pydantic.with_config"
TYPED_DICT = ("typing.TypedDict", "typing_extensions.TypedDict")
ROUTER = ("fastapi.APIRouter", "fastapi.routing.APIRouter")
# The one router of each module of desk/api is `router`; the one of desk/api/__init__.py, which holds them all, is `api`.
ROUTER_NAME, ROUTERS_NAME, AREA, AREAS_MODULE = "router", "api", "api.", "api.__init__"
# Types whose values never change, called with constants: a time, a date, a span of time, a zone and a decimal.
VALUE_TYPES = ("datetime.datetime", "datetime.date", "datetime.timedelta", "datetime.timezone", "decimal.Decimal")
# What a value may be worked out with at import: the builtins and the str and bytes methods (written ".join") whose answer cannot
# change, and the two whose answer is a list, which is held only as it is read at once: by one of the first, or at one place.
GIVES_A_VALUE = ("len", "str", "int", "frozenset", "tuple", ".join", ".encode", ".format", ".lower")
GIVES_A_LIST = ("sorted", ".split")


@dataclass(frozen=True)
class Reading:
    """What a value is read with: the module it is in, what each imported name of it stands for, and the names a generator around the
    value binds."""

    module: Module
    aliases: dict[str, str]
    bound: frozenset[str] = frozenset()


def is_path(node: ast.AST) -> bool:
    """A path made of Path(...) and constants, such as `Path(__file__).resolve().parents[1] / "dist"`: a path is a value, and does not
    change."""
    if isinstance(node, ast.BinOp):
        return isinstance(node.op, ast.Div) and is_path(node.left) and (is_path(node.right) or is_constant(node.right))
    if isinstance(node, ast.Attribute):
        return node.attr == "parent" and is_path(node.value)
    if isinstance(node, ast.Subscript):
        return isinstance(node.value, ast.Attribute) and node.value.attr == "parents" and is_path(node.value.value) \
            and is_constant(node.slice)
    if not isinstance(node, ast.Call):
        return False
    if dotted(node.func) in ("Path", "pathlib.Path"):
        return all(is_constant(a) or (isinstance(a, ast.Name) and a.id == "__file__") for a in node.args)
    return isinstance(node.func, ast.Attribute) and node.func.attr == "resolve" and not node.args and is_path(node.func.value)


def is_type_part(node: ast.AST) -> bool:
    """What a union of types is made of: None, a builtin type, a class (a CapWords name), a generic type, or another union."""
    if isinstance(node, ast.Constant):
        return node.value is None
    if isinstance(node, ast.Name):
        return node.id in BUILTIN_TYPES or CAPWORDS.match(node.id) is not None
    return is_type_alias(node)


def is_type_alias(node: ast.AST | None) -> bool:
    """A name for a type, which holds no state: `Handler = Callable[[Any, int], dict[str, Any]]`, `Verdict = Literal["pass", "fail"]`,
    `Page = Annotated[str | None, Query()]`, `Number = int | float` or `Line = TypeAliasType("Line", Head | Row)`."""
    if isinstance(node, ast.Subscript):
        return dotted(node.value).split(".")[-1] in TYPE_FORMS
    if isinstance(node, ast.BinOp):
        return isinstance(node.op, ast.BitOr) and is_type_part(node.left) and is_type_part(node.right)
    first = node.args[0] if isinstance(node, ast.Call) and node.args else None
    return (isinstance(node, ast.Call) and dotted(node.func).split(".")[-1] == "TypeAliasType" and isinstance(first, ast.Constant)
            and isinstance(first.value, str))


def is_type_variable(node: ast.AST | None) -> bool:
    """`T = TypeVar("T")`, or a ParamSpec or TypeVarTuple made the same way: a name for a type that stands for any, which holds no
    state."""
    first = node.args[0] if isinstance(node, ast.Call) and node.args else None
    return (isinstance(node, ast.Call) and first is not None and dotted(node.func).split(".")[-1] in TYPE_VARIABLES
            and isinstance(first, ast.Constant) and isinstance(first.value, str))


def is_constant_call(node: ast.Call) -> bool:
    """re.compile(...), frozenset((...)) or MappingProxyType({...}) of constants."""
    name, args = dotted(node.func), node.args
    if name == "re.compile":
        return all(is_constant(a) or dotted(a).startswith("re.") or isinstance(a, ast.BinOp) for a in args)
    if name == "frozenset":
        return len(args) == 1 and isinstance(args[0], (ast.Tuple, ast.List, ast.Set)) and all(is_constant(e) for e in args[0].elts)
    if name.split(".")[-1] == "MappingProxyType":
        return (len(args) == 1 and isinstance(args[0], ast.Dict)
                and all(k is not None and is_constant(k) and is_constant(v) for k, v in zip(args[0].keys, args[0].values, strict=True)))
    return False


def is_constant(node: ast.AST | None) -> bool:
    """A number, string, bytes or None (or a sum or product of them, or another CAPITALS constant), or a tuple, frozenset, re.compile(...),
    MappingProxyType(...) of constants, or a path."""
    if isinstance(node, ast.Constant) or (isinstance(node, ast.Name) and CAPITALS.match(node.id)) or (node is not None and is_path(node)):
        return True
    if isinstance(node, ast.BinOp):
        return is_constant(node.left) and is_constant(node.right)
    if isinstance(node, ast.UnaryOp):
        return isinstance(node.op, (ast.USub, ast.UAdd)) and is_constant(node.operand)
    if isinstance(node, ast.Tuple):
        return all(is_constant(item) for item in node.elts)
    return isinstance(node, ast.Call) and is_constant_call(node)


def qualified(node: ast.AST, reading: Reading) -> str:
    """The full name a call is made by: an imported name followed to where it comes from, any other as a name of the module's own."""
    name = dotted(node)
    head, _, rest = name.partition(".")
    if head in reading.aliases:
        return f"{reading.aliases[head]}.{rest}" if rest else reading.aliases[head]
    return f"{APP}.{reading.module.name}.{name}"


def is_literal(node: ast.AST) -> bool:
    """A number, string, bytes, bool or None, a CAPITALS name, or a tuple of them: nothing that is called."""
    if isinstance(node, ast.Tuple):
        return all(is_literal(item) for item in node.elts)
    return isinstance(node, ast.Constant) or (isinstance(node, ast.Name) and CAPITALS.match(node.id) is not None)


def given(node: ast.Call) -> list[ast.expr] | None:
    """What a call is given, its arguments and the values of its keywords; None when it unpacks a value into them (*x or **x), which this
    cannot read."""
    if any(isinstance(a, ast.Starred) for a in node.args) or any(keyword.arg is None for keyword in node.keywords):
        return None
    return [*node.args, *(keyword.value for keyword in node.keywords)]


def is_named_constant(node: ast.AST, reading: Reading) -> bool:
    """A CAPITALS name, of this module or another (`LIMIT`, `wall.CSP`), a member such as `HTTPStatus.NOT_FOUND`, or a name a generator
    around the value binds."""
    if isinstance(node, ast.Name):
        return CAPITALS.match(node.id) is not None or node.id in reading.bound
    return isinstance(node, ast.Attribute) and bool(dotted(node)) and CAPITALS.match(node.attr) is not None


def called_as(node: ast.Call, reading: Reading) -> str:
    """The builtin or the text method a call makes, as GIVES_A_VALUE names it (`len`, `.join`), its text itself worked out; "" for any
    other call, or a builtin's name the module imports from elsewhere."""
    if isinstance(node.func, ast.Name):
        return node.func.id if node.func.id not in reading.aliases else ""
    return f".{node.func.attr}" if isinstance(node.func, ast.Attribute) and is_worked_out(node.func.value, reading) else ""


def is_call_of(node: ast.AST, kinds: tuple[str, ...], reading: Reading) -> bool:
    """A call of one of these builtins or text methods, each argument worked out or read at once."""
    if not isinstance(node, ast.Call) or called_as(node, reading) not in kinds:
        return False
    arguments = given(node)
    return arguments is not None and all(is_worked_out(a, reading) or is_read_at_once(a, reading) for a in arguments)


def is_generated(node: ast.AST, reading: Reading) -> bool:
    """A generator over values worked out (or read at once), with no condition: `(name.encode("ascii") for name, _ in RULES)`."""
    if not isinstance(node, ast.GeneratorExp):
        return False
    inner = reading
    for part in node.generators:
        if part.is_async or part.ifs or not (is_worked_out(part.iter, inner) or is_read_at_once(part.iter, inner)):
            return False
        inner = dataclasses.replace(inner, bound=inner.bound | {n.id for n in ast.walk(part.target) if isinstance(n, ast.Name)})
    return is_worked_out(node.elt, inner)


def is_read_at_once(node: ast.AST, reading: Reading) -> bool:
    """A generator, or a list sorted() or .split() gives: what is held only where it is read at once, by a builtin or a method that gives
    a value, by an unpacking into a tuple, or at one place."""
    return is_generated(node, reading) or is_call_of(node, GIVES_A_LIST, reading)


def is_part_of(node: ast.Subscript, reading: Reading) -> bool:
    """One item of a value worked out, or of a list read at once (`LOCK.split("/")[-1]`); or a slice of a value worked out, a text or a
    tuple, never of a list."""
    if isinstance(node.slice, ast.Slice):
        bounds = [b for b in (node.slice.lower, node.slice.upper, node.slice.step) if b is not None]
        return is_worked_out(node.value, reading) and all(is_worked_out(b, reading) for b in bounds)
    return (is_worked_out(node.value, reading) or is_call_of(node.value, GIVES_A_LIST, reading)) and is_worked_out(node.slice, reading)


def is_worked_out(node: ast.AST | None, reading: Reading) -> bool:
    """A value worked out at import that cannot change: a constant or a named one, what a builtin or a text method on GIVES_A_VALUE gives
    of such values, a value type (VALUE_TYPES) called with them, or a sum, a tuple, an unpacking or a part of them."""
    if node is None:
        return False
    if is_constant(node) or is_named_constant(node, reading):
        return True
    if isinstance(node, ast.BinOp):
        return is_worked_out(node.left, reading) and is_worked_out(node.right, reading)
    if isinstance(node, ast.UnaryOp):
        return is_worked_out(node.operand, reading)
    if isinstance(node, ast.Tuple):
        return all(is_unpacked(item, reading) or is_worked_out(item, reading) for item in node.elts)
    if isinstance(node, ast.Subscript):
        return is_part_of(node, reading)
    if isinstance(node, ast.Call) and qualified(node.func, reading) in VALUE_TYPES:
        arguments = given(node)
        return arguments is not None and all(is_worked_out(a, reading) for a in arguments)
    return is_call_of(node, GIVES_A_VALUE, reading)


def is_unpacked(node: ast.AST, reading: Reading) -> bool:
    """`*ENDPOINTS`, `*morning.ENDPOINTS` or `*(... for ... in RULES)`: a value worked out, or one read at once, unpacked into a tuple."""
    return isinstance(node, ast.Starred) and (is_worked_out(node.value, reading) or is_read_at_once(node.value, reading))


def is_reference(node: ast.AST) -> bool:
    """A name or an attribute as it is written, such as `session.router` or `get_board`: it builds nothing, and what it names is judged
    where it is made."""
    return bool(dotted(node))


def is_held_tuple(node: ast.AST | None, reading: Reading) -> bool:
    """A tuple each item of which is a reference, a value worked out, a frozen value of the App, another such tuple, or the unpacking of
    one; never a list, a dict, a set or another call."""
    if not isinstance(node, ast.Tuple) or not node.elts:
        return False
    return all(is_reference(item) or is_unpacked(item, reading) or is_worked_out(item, reading) or is_frozen_value(item, reading)
               or is_held_tuple(item, reading) for item in node.elts)


def is_frozen_value(node: ast.AST, reading: Reading) -> bool:
    """A call of a frozen dataclass of the App (FROZEN_TYPES), each of its arguments a constant, a type or a CAPITALS name."""
    if not isinstance(node, ast.Call) or qualified(node.func, reading) not in FROZEN_TYPES:
        return False
    arguments = given(node)
    return arguments is not None and all(is_constant(a) or is_type_part(a) for a in arguments)


def is_built_once(node: ast.AST | None, reading: Reading) -> bool:
    """A value a framework or the App builds once and nothing changes: pydantic's TypeAdapter of a type (a compiled validator), a ConfigDict
    of constant keywords (read when a model is made), a frozen dataclass of the App, or a builder of the App (BUILDERS) called on types
    and constants."""
    if not isinstance(node, ast.Call):
        return False
    called, arguments = qualified(node.func, reading), given(node)
    if called == TYPE_ADAPTER:
        return len(node.args) == 1 and not node.keywords and is_type_part(node.args[0])
    if called == CONFIG_DICT:
        return not node.args and arguments is not None and all(is_literal(value) for value in arguments)
    if called in BUILDERS:
        return arguments is not None and all(is_type_part(a) or is_constant(a) for a in arguments)
    return is_frozen_value(node, reading)


def is_router(name: str, node: ast.AST | None, reading: Reading) -> bool:
    """FastAPI's APIRouter, given constants or lists of them, held by the name a router has where it is: `router` in a module of desk/api,
    `api` in desk/api/__init__.py, and nowhere else."""
    module = reading.module.name
    named = ROUTERS_NAME if module == AREAS_MODULE else ROUTER_NAME if module.startswith(AREA) else None
    if name != named or not isinstance(node, ast.Call) or qualified(node.func, reading) not in ROUTER:
        return False
    arguments = given(node)
    return arguments is not None and all(
        is_constant(a) or (isinstance(a, (ast.List, ast.Tuple)) and all(is_constant(e) for e in a.elts)) for a in arguments)


def configured(node: ast.AST, reading: Reading) -> ast.AST | None:
    """What pydantic's `with_config(CAPITALS)(...)` is given, or the node itself when it is no such call; None when the config is not a
    CAPITALS name."""
    outer = node.func if isinstance(node, ast.Call) and isinstance(node.func, ast.Call) else None
    if outer is None or qualified(outer.func, reading) != WITH_CONFIG:
        return node
    plain = len(outer.args) == 1 and not outer.keywords and len(node.args) == 1 and not node.keywords
    return node.args[0] if plain and is_named_constant(outer.args[0], reading) else None


def is_typed_dict(name: str, node: ast.AST | None, reading: Reading) -> bool:
    """`Votes = TypedDict("Votes", {"pass": int, "fail": int})`, alone or in with_config(CAPITALS)(...): a class made by a call, the way a
    key that is a Python keyword is written. Its name is its own, its keys are text and each value is a type."""
    made = configured(node, reading) if node is not None else None
    if not isinstance(made, ast.Call) or qualified(made.func, reading) not in TYPED_DICT or len(made.args) != 2 or made.keywords:
        return False
    named, fields = made.args
    if not (CAPWORDS.match(name) and isinstance(named, ast.Constant) and named.value == name and isinstance(fields, ast.Dict)):
        return False
    texts = all(isinstance(key, ast.Constant) and isinstance(key.value, str) for key in fields.keys)
    return texts and all(is_type_part(v) or (isinstance(v, ast.Constant) and isinstance(v.value, str)) for v in fields.values)


def is_docstring_of(after: ast.stmt, before: ast.stmt, reading: Reading) -> bool:
    """`Votes.__doc__ = "..."`, a string as it is written, directly after the TypedDict it names is made by a call: that type's
    docstring."""
    target = after.targets[0] if isinstance(after, ast.Assign) and len(after.targets) == 1 else None
    made = before.targets[0] if isinstance(before, ast.Assign) and len(before.targets) == 1 else None
    if not (isinstance(target, ast.Attribute) and target.attr == "__doc__" and isinstance(made, ast.Name)):
        return False
    text = isinstance(after.value, ast.Constant) and isinstance(after.value.value, str)
    return text and dotted(target.value) == made.id and is_typed_dict(made.id, before.value, reading)


def type_docstrings(statements: list[ast.stmt], reading: Reading) -> Iterator[ast.stmt]:
    """Each statement that is the docstring of a TypedDict made by a call, in these statements and the blocks they hold (not in a def or a
    class)."""
    for before, after in itertools.pairwise(statements):
        if is_docstring_of(after, before, reading):
            yield after
    for node in statements:
        if not isinstance(node, (*DEFINITIONS, ast.ClassDef)):
            for block in blocks_of(node):
                yield from type_docstrings(block, reading)
