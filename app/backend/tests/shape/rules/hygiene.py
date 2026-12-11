"""The rules every module of the App keeps: its header, its imports, its docstrings, no state at module level, no leftover mark, no global,
no assert, and no character a reader cannot see."""
from __future__ import annotations

import ast
import functools
import io
import re
import sys
import tokenize
import unicodedata
from collections.abc import Iterator

from shape.rules.proving import Proof
from shape.rules.reading import APP, DEFINITIONS, Found, Module, Rule, blocks_of, docstring_node, dotted, import_aliases, project
from shape.rules.values import (
    CAPITALS,
    Reading,
    is_built_once,
    is_constant,
    is_held_tuple,
    is_router,
    is_type_alias,
    is_type_variable,
    is_typed_dict,
    is_worked_out,
    type_docstrings,
)

COMMENT_MARKS = re.compile(r"\b(TODO|FIXME|XXX|HACK)\b")
DISTRIBUTION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*")     # the name a requirement starts with: `fastapi` in "fastapi>=0.136.3,<0.137"
THE_ENGINE = "premarket"
# What a reader cannot see: a format character (Cf: zero-width, bidi controls, the byte order mark, the soft hyphen), a line or paragraph
# separator (Zl, Zp), a space that is not the plain one (Zs: the no-break spaces among them), and a control character but tab and the
# line ends (Cc).
UNSEEN = ("Cf", "Zl", "Zp", "Zs", "Cc")
SEEN = frozenset((" ", "\t", "\n", "\r"))


def module_statements(statements: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements of a module's own level, looking inside if, try, with, for and while but not inside a def or a class."""
    for node in statements:
        yield node
        if not isinstance(node, (*DEFINITIONS, ast.ClassDef)):
            for block in blocks_of(node):
                yield from module_statements(block)


def header(module: Module) -> list[Found]:
    body = module.tree.body
    if not body or docstring_node(module.tree) is None:
        return [(1, "the module has no docstring")]
    after = body[1] if len(body) > 1 else None
    future = isinstance(after, ast.ImportFrom) and after.module == "__future__" and any(a.name == "annotations" for a in after.names)
    said = "the first statement after the docstring is not `from __future__ import annotations`"
    return [] if future else [(after.lineno if after else 1, said)]


def is_public(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> bool:
    """A name that does not start with an underscore."""
    return not node.name.startswith("_")


def missing_docstring(module: Module) -> list[Found]:
    found = [node for node in module.tree.body if isinstance(node, (*DEFINITIONS, ast.ClassDef)) and is_public(node)]
    for node in [n for n in found if isinstance(n, ast.ClassDef)]:
        found.extend(m for m in node.body if isinstance(m, DEFINITIONS) and is_public(m))
    return [(node.lineno, f"{node.name} has no docstring") for node in found if docstring_node(node) is None]


@functools.cache
def dependencies() -> frozenset[str]:
    """The import names of the App's own dependencies, from the [project] dependencies of app/backend/pyproject.toml: `typing-extensions`
    is imported as typing_extensions."""
    named = (DISTRIBUTION.match(str(requirement)) for requirement in project()["dependencies"])
    return frozenset(found.group(0).lower().replace("-", "_").replace(".", "_") for found in named if found)


def may_import() -> frozenset[str]:
    """The first names a module of the App may import: the standard library's, its dependencies', the engine's and its own."""
    return frozenset(sys.stdlib_module_names) | dependencies() | {THE_ENGINE, APP}


def foreign_imports(module: Module) -> list[Found]:
    found: list[Found] = []
    allowed = may_import()
    for node in ast.walk(module.tree):
        if isinstance(node, ast.Import):
            named = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            named = [node.module or ""]
        else:
            continue
        found.extend((node.lineno, f"imports {name}") for name in named if name.split(".")[0] not in allowed)
    return found


def holds_no_state(names: list[str], value: ast.expr | None, reading: Reading) -> bool:
    """A value held under these names that cannot change once the module is imported: a type (an alias, a TypedDict made by a call), or,
    under CAPITALS names, a constant, a value worked out at import, a tuple of references, a TypeVar, a value built once; or __all__."""
    if is_type_alias(value) or (len(names) == 1 and is_typed_dict(names[0], value, reading)):
        return True
    if not all(name == "__all__" or CAPITALS.match(name) for name in names):
        return False
    listed = names == ["__all__"] and isinstance(value, (ast.List, ast.Tuple))
    return (listed or is_constant(value) or is_type_variable(value) or is_worked_out(value, reading) or is_held_tuple(value, reading)
            or is_built_once(value, reading))


def mutable_state(module: Module) -> list[Found]:
    found: list[Found] = []
    reading = Reading(module, import_aliases(module.tree))
    docstrings = {id(node) for node in type_docstrings(module.tree.body, reading)}
    routers = 0
    for node in module_statements(module.tree.body):
        targets = node.targets if isinstance(node, ast.Assign) else \
            [node.target] if isinstance(node, (ast.AnnAssign, ast.AugAssign)) else []
        value = getattr(node, "value", None)
        if not targets or (isinstance(node, ast.AnnAssign) and value is None) or id(node) in docstrings:
            continue
        names = [t.id if isinstance(t, ast.Name) else "" for t in targets]
        shown = f"module-level {', '.join(dotted(t) or '?' for t in targets)}"
        if isinstance(node, ast.AugAssign):
            found.append((node.lineno, shown))
        elif len(names) == 1 and is_router(names[0], value, reading):
            routers += 1
            found.extend([(node.lineno, f"{shown}, a second router in one module")] if routers > 1 else [])
        elif not holds_no_state(names, value, reading):
            found.append((node.lineno, shown))
    return found


def comment_marks(module: Module) -> list[Found]:
    tokens = tokenize.generate_tokens(io.StringIO(module.source).readline)
    return [(t.start[0], t.string.strip()) for t in tokens if t.type == tokenize.COMMENT and COMMENT_MARKS.search(t.string)]


def uses_global(module: Module) -> list[Found]:
    return [(n.lineno, f"global {', '.join(n.names)}") for n in ast.walk(module.tree) if isinstance(n, ast.Global)]


def uses_assert(module: Module) -> list[Found]:
    return [(n.lineno, "assert") for n in ast.walk(module.tree) if isinstance(n, ast.Assert)]


def unseen_characters(text: str) -> list[Found]:
    """Every character of a text that a reader cannot see, at its line, by its code point and its Unicode name."""
    found: list[Found] = []
    for number, line in enumerate(text.split("\n"), start=1):
        for character in line:
            if character not in SEEN and unicodedata.category(character) in UNSEEN:
                found.append((number, f"U+{ord(character):04X} {unicodedata.name(character, 'a character with no name')}"))
    return found


def unseen_in(module: Module) -> list[Found]:
    return unseen_characters(module.source)


FUTURE_ANNOTATIONS = Rule("A module has a docstring, and `from __future__ import annotations` is its first statement after it.", header)
PUBLIC_NAMES_SAY_WHAT_THEY_ANSWER = Rule("Every public function, method and class has a docstring.", missing_docstring)
STANDARD_LIBRARY_ONLY = Rule("Imports are the standard library, the App's own dependencies (the [project] dependencies of "
                             "app/backend/pyproject.toml), premarket and desk only.", foreign_imports)
NO_MUTABLE_MODULE_STATE = Rule("A module-level name holds nothing that can change once the module is imported. It is a CAPITALS constant "
                               "(a number, string, bytes, None, tuple, frozenset, re.compile or MappingProxyType of constants, or a path); "
                               "a CAPITALS value worked out at import from constants and CAPITALS names (HTTPStatus.NOT_FOUND among them) "
                               "by len, str, int, frozenset, tuple, sorted, .join, .encode, .format, .lower or .split, by a generator over "
                               "them inside one of those or unpacked into a tuple, or by datetime, date, timedelta, timezone or Decimal (a "
                               "list sorted() or .split() gives is held only as it is read at once); a CAPITALS tuple of references (names "
                               "or attributes, such as session.router), values worked out or frozen values, with the unpacking of such "
                               "tuples, never holding a list, a dict, a set or another call; a CAPITALS value built once that nothing "
                               "changes (pydantic's TypeAdapter of a type, a ConfigDict of constant keywords, or a frozen dataclass or the "
                               "answer of a builder of the App on the rule's lists, with constant, type or CAPITALS arguments); FastAPI's "
                               "APIRouter of constants, one a module: `router` in a module of desk/api, `api` in desk/api/__init__.py; a "
                               "type alias (Literal[...], Annotated[...], list[...], int | None, TypeAliasType(...)) or a TypedDict made "
                               "by a call (TypedDict(\"Name\", {...}), alone or in with_config(CAPITALS)(...)), with `Name.__doc__ = "
                               "\"...\"` directly after it as its docstring; a TypeVar (or ParamSpec) named in CAPITALS; or __all__.",
                               mutable_state)
NO_LEFTOVER_MARKS = Rule("No TODO, FIXME, XXX or HACK in a comment: do it, or say it in a sentence.", comment_marks)
NO_GLOBAL = Rule("No `global`: pass the value.", uses_global)
NO_ASSERT_IN_THE_SERVER = Rule("No `assert` outside tests: raise the error the person must read.", uses_assert)
NO_UNSEEN_CHARACTER = Rule("No character a reader cannot see is written into a file as it is: no format character (zero-width, a bidi "
                           "control, the byte order mark), no line or paragraph separator, no space but the plain one (no no-break space) "
                           "and no control character but tab and the line ends. Write its escape instead, such as "
                           "\"\\N{ZERO WIDTH SPACE}\".",
                           unseen_in)

STATE = ("LIMIT = 3\nBYTES = 256 * LIMIT\nWORDS = (LIMIT, 'a')\nNAMES = ('a', 'b')\nPATTERN = re.compile('x', re.IGNORECASE)\n"
         "VIEW = MappingProxyType({'a': 1})\nSET = frozenset(('a',))\n__all__ = ['LIMIT']\nSTEP = -1\nNOTHING = None\nCOUNT: int = 3\n"
         "DIST = Path(__file__).resolve().parent / 'dist'\nROOT = pathlib.Path(__file__).resolve().parents[1]\n"
         "Handler = Callable[[Any, int], Dict[str, Any]]\n")
TYPE_ALIASES = ("Verdict = Literal['pass', 'fail']\nNumber = int | float\nHeaders = list[tuple[bytes, bytes]]\n"
                "Page = Annotated[str | None, Query(description='x')]\nLine = TypeAliasType('Line', Head | Row)\nMaybe = Head | None\n")
KEPT_TYPE_VARIABLES = ('from typing import TypeVar\nT = TypeVar("T")\nKEY = TypeVar("KEY", bound=str)\n'
                       'PART = TypeVar("PART", bound=Type[Any])\n')
BUILT_HEAD = ("from pydantic import ConfigDict, TypeAdapter\nfrom desk.schemas.endpoints import DAY, Endpoint\n"
              "from desk.schemas.endpoints import Field as QueryField\n")
BUILT_ONCE = (BUILT_HEAD + "MARKS = TypeAdapter(list[Mark])\nONE_LINE: TypeAdapter[Any] = TypeAdapter(ExportLine)\n"
              "LINES = TypeAdapter(Head | Row)\nSTRICT = ConfigDict(extra='forbid', strict=True)\nPAGE = QueryField('page', 'The page.')\n"
              "ENDPOINTS = (Endpoint('GET', '/api/x', Answer, query=(DAY, PAGE)), Endpoint('PUT', '/api/y', Answer, body=Body))\n"
              "EVERY = (*morning.ENDPOINTS, *ENDPOINTS)\n")
ROUTERS = 'from fastapi import APIRouter\nrouter = APIRouter(prefix="/api", tags=["board"])\n'
AREAS_ROUTER = "from fastapi import APIRouter\napi = APIRouter()\n"
AN_AREA, THE_AREAS = {"name": "api.board"}, {"name": "api.__init__"}
REFERENCES_HEAD = "from http import HTTPStatus\nfrom desk.api import board, session\n"
REFERENCES = (REFERENCES_HEAD + "AREAS = (session.router, board.router)\nORDER = (session.get_start, board.get_board, get_meta)\n"
              "A_DAY = (HTTPStatus.BAD_REQUEST, HTTPStatus.NOT_FOUND)\nA_DAYS_CHANGE = (*A_DAY, HTTPStatus.CONFLICT)\n")
WORKED_OUT = ("CSP = '; '.join((\"default-src 'self'\", \"object-src 'none'\"))\n"
              "RULES = (*((name.lower().encode('ascii'), value.encode('ascii')) for name, value in ANSWER_RULES), (b'server', SERVER))\n"
              "RULE_NAMES = frozenset(name for name, _ in RULES)\nMOST_DIGITS = len(str(MAX_COUNT))\nWIDTH = int(LIMIT) * 2\n"
              "NAMES = tuple(sorted(NAMED))\nLOCK = SCHEDULE_LOCK.split('/')[-1]\nFILES = (*LOGS, LOCK)\nFIRST = NAMES[1:]\n"
              "LINE = '{} at {}'.format(NAME, PORT).encode()\n")
TIMES_HEAD = "import datetime as dt\nfrom datetime import MINYEAR, UTC, datetime, timedelta, timezone\nfrom decimal import Decimal\n"
TIMES = (TIMES_HEAD + "EARLIEST = datetime(MINYEAR, 1, 1, tzinfo=UTC)\nA_DAY = timedelta(days=1)\nPARIS = timezone(timedelta(hours=1))\n"
         "CENT = Decimal('0.01')\nOPEN = dt.date(2026, 11, 4)\n")
TYPED_HEAD = "from pydantic import with_config\nfrom typing_extensions import TypedDict\n"
VOTES = TYPED_HEAD + "Votes = TypedDict('Votes', {'pass': int})\n"
TYPED = (TYPED_HEAD + "Votes = with_config(STRICT)(TypedDict('Votes', {'pass': int, 'fail': int}))\n"
         "Votes.__doc__ = '''How many said pass.'''\n"
         "CallError = TypedDict('CallError', {'class': str, 'message': str | None, 'lines': list[Line], 'next': 'CallError'})\n"
         "CallError.__doc__ = 'Why a call gave no grade.'\n")
BUILT_BY_THE_APP = "from desk.sources.held import keys_of\nDRAFT_KEYS = keys_of(FeedbackDraft)\n"
# The samples of the unseen characters are built from their code points, so that this file holds none of them as it is.
BACKSLASH = chr(0x5C)
ESCAPED = "x = '" + BACKSLASH + "N{ZERO WIDTH SPACE}a" + BACKSLASH + "u00a0b'  # escapes are seen\n"


def with_unseen(code_point: int) -> str:
    """A one-line sample that holds the character of this code point as it is, between two letters."""
    return f"x = 'a{chr(code_point)}b'\n"


PROOFS = (
    Proof(FUTURE_ANNOTATIONS, '"""Doc."""\nfrom __future__ import annotations\nx = 1\n', '"""Doc."""\nimport os\n', 2),
    Proof(FUTURE_ANNOTATIONS, '"""Doc."""\nfrom __future__ import annotations\n', "from __future__ import annotations\n", 1),
    Proof(PUBLIC_NAMES_SAY_WHAT_THEY_ANSWER,
          'def _private():\n    return 1\n\n\nclass A:\n    """Doc."""\n\n    def __init__(self):\n        pass\n',
          "def public():\n    return 1\n", 1),
    Proof(PUBLIC_NAMES_SAY_WHAT_THEY_ANSWER, 'class A:\n    """Doc."""\n\n    def go(self):\n        """Says."""\n',
          'class A:\n    """Doc."""\n\n    def go(self):\n        return 1\n', 4),
    Proof(STANDARD_LIBRARY_ONLY, "import json\nfrom premarket import sdk\nfrom . import x\nfrom desk.sources.days import day_names\n",
          "import json\nimport requests\n", 2),
    Proof(STANDARD_LIBRARY_ONLY, "from fastapi import APIRouter\nimport typing_extensions\nfrom pydantic import BaseModel\n",
          "from yaml import safe_load\n", 1),
    Proof(STANDARD_LIBRARY_ONLY, "from os import path\n", "import httpx\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "ITEMS = []\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, TYPE_ALIASES, "names = first | second\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, TYPE_ALIASES, "Line = TypeAliasType(name, Head)\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, TYPE_ALIASES, "Rows = list(ROWS)\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, TYPE_ALIASES, "Seen = set[str]()\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "LIMIT = 3\ncache = {}\n", 2),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "LIMIT = 3\nCOUNT = len(items)\n", 2),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "if True:\n    names = ('a',)\n", 2),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "WORDS = {'a': 'b'}\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "ROOT = Path(os.getcwd())\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "import os\nHERE = Path(__file__).resolve().parent / os.sep\n", 2),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "first = ITEMS[0]\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "Table = Dict[str, int]\nTable += [1]\n", 2),
    Proof(NO_LEFTOVER_MARKS, "x = 'TODO in a string'  # a fine comment\n", "x = 1  # TODO: later\n", 1),
    Proof(NO_LEFTOVER_MARKS, "# done\n", "# a\n# HACK around it\n", 2),
    Proof(NO_GLOBAL, "def f():\n    return 1\n", "def f():\n    global X\n    X = 1\n", 2),
    Proof(NO_ASSERT_IN_THE_SERVER, "def f(x):\n    if not x:\n        raise ValueError('x')\n", "def f(x):\n    assert x\n", 2),
    Proof(NO_MUTABLE_MODULE_STATE, KEPT_TYPE_VARIABLES, 'from typing import TypeVar\nT = TypeVar("T")\nkey = TypeVar("key")\n', 3),
    Proof(NO_MUTABLE_MODULE_STATE, KEPT_TYPE_VARIABLES, 'from typing import TypeVar\nPart = TypeVar("Part", bound=Type[Any])\n', 2),
    Proof(NO_MUTABLE_MODULE_STATE, STATE, "LOG_FULL, LOG_UNWRITABLE = 'log_full', 'log_unwritable'\n", 1),
    Proof(NO_MUTABLE_MODULE_STATE, KEPT_TYPE_VARIABLES, 'from typing import TypeVar\nT = make("T")\n', 2),
    Proof(NO_MUTABLE_MODULE_STATE, 'from typing import ParamSpec\nASKED = ParamSpec("ASKED")\n',
          'from typing import ParamSpec\nasked = ParamSpec("asked")\n', 2),
    Proof(NO_MUTABLE_MODULE_STATE, KEPT_TYPE_VARIABLES, "from typing import TypeVar\nT = TypeVar(label)\n", 2),
    Proof(NO_MUTABLE_MODULE_STATE, KEPT_TYPE_VARIABLES, 'from typing import TypeVar\nTYPES = [TypeVar("T")]\n', 2),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, BUILT_HEAD + "marks = TypeAdapter(list[Mark])\n", 4),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, BUILT_HEAD + "strict = ConfigDict(extra='forbid')\n", 4),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, BUILT_HEAD + "STRICT = ConfigDict(extra=mode())\n", 4),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, BUILT_HEAD + "STRICT = ConfigDict(**SETTINGS)\n", 4),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, BUILT_HEAD + "MARKS = TypeAdapter(kind())\n", 4),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, "from mine import TypeAdapter\nMARKS = TypeAdapter(Mark)\n", 2),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, "from desk.schemas.rows import Row\nROWS = (Row('GET', '/api/x'),)\n", 2),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, "class Endpoint:\n    pass\n\n\nENDPOINTS = (Endpoint('GET', '/api/x'),)\n", 5),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, BUILT_HEAD + "ENDPOINTS = (Endpoint('GET', path(), Answer),)\n", 4),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, BUILT_HEAD + "ENDPOINTS = (Endpoint('GET', '/api/x', Answer), [1])\n", 4),
    Proof(NO_MUTABLE_MODULE_STATE, BUILT_ONCE, BUILT_HEAD + "endpoints = (Endpoint('GET', '/api/x', Answer),)\n", 4),
    Proof(NO_MUTABLE_MODULE_STATE, ROUTERS, ROUTERS + 'router = APIRouter(prefix="/api")\n', 3, AN_AREA),
    Proof(NO_MUTABLE_MODULE_STATE, ROUTERS, ROUTERS, 2, AN_AREA, {"name": "views.board"}),
    Proof(NO_MUTABLE_MODULE_STATE, AREAS_ROUTER, AREAS_ROUTER, 2, THE_AREAS, AN_AREA),
    Proof(NO_MUTABLE_MODULE_STATE, AREAS_ROUTER, AREAS_ROUTER + "api = APIRouter()\n", 3, THE_AREAS),
    Proof(NO_MUTABLE_MODULE_STATE, ROUTERS, "from fastapi import APIRouter, Depends\nrouter = APIRouter(dependencies=[Depends(check)])\n",
          2, AN_AREA),
    Proof(NO_MUTABLE_MODULE_STATE, ROUTERS, "from mine import APIRouter\nrouter = APIRouter()\n", 2, AN_AREA),
    *(Proof(NO_MUTABLE_MODULE_STATE, REFERENCES, REFERENCES_HEAD + broken, 3)
      for broken in ("AREAS = (session.router, [board.router])\n", "AREAS = (session.router, {'board': board.router})\n",
                     "AREAS = (session.router, {board.router})\n", "AREAS = (session.router, board.make())\n",
                     "areas = (session.router, board.router)\n", "AREAS = (*areas, board.router)\n")),
    *(Proof(NO_MUTABLE_MODULE_STATE, WORKED_OUT, broken, 1)
      for broken in ("NAMES = sorted(NAMED)\n", "PARTS = SCHEDULE_LOCK.split('/')\n", "PARTS = SCHEDULE_LOCK.split('/')[1:]\n",
                     "NAMES = (name for name in NAMED)\n", "NAMES = frozenset(name for name in names)\n",
                     "NAMES = frozenset(name for name in NAMED if name)\n", "NAMES = list(NAMED)\n", "SEEN = set(NAMED)\n",
                     "TABLE = dict(PAIRS)\n", "CSP = sep.join(PARTS)\n", "TOLD = str(*NAMED)\n", "NAMES = tuple(sorted(names))\n")),
    Proof(NO_MUTABLE_MODULE_STATE, WORKED_OUT, "from mine import len\nCOUNT = len(NAMED)\n", 2),
    *(Proof(NO_MUTABLE_MODULE_STATE, TIMES, TIMES_HEAD + broken, 4)
      for broken in ("NOW = datetime.now(UTC)\n", "TODAY = dt.date.today()\n", "EARLIEST = datetime(year, 1, 1)\n",
                     "earliest = datetime(MINYEAR, 1, 1)\n", "EARLIEST = datetime(*PARTS)\n")),
    Proof(NO_MUTABLE_MODULE_STATE, TIMES, "from mine import datetime\nEARLIEST = datetime(MINYEAR, 1, 1)\n", 2),
    *(Proof(NO_MUTABLE_MODULE_STATE, TYPED, TYPED_HEAD + broken, 3)
      for broken in ("Votes = TypedDict('Tally', {'pass': int})\n", "Votes = TypedDict('Votes', {name: int})\n",
                     "Votes = TypedDict('Votes', {'pass': make()})\n", "Votes = with_config(strict)(TypedDict('Votes', {'pass': int}))\n",
                     "votes = TypedDict('votes', {'pass': int})\n", "Votes = TypedDict('Votes', {'pass': int}, total=False)\n")),
    *(Proof(NO_MUTABLE_MODULE_STATE, TYPED, VOTES + broken, 4)
      for broken in ("Votes.__doc__ = said()\n", "Votes.__module__ = 'x'\n", "Other.__doc__ = 'x'\n", "Votes.__doc__ += 'x'\n")),
    Proof(NO_MUTABLE_MODULE_STATE, TYPED, VOTES + "LIMIT = 3\nVotes.__doc__ = 'x'\n", 5),
    Proof(NO_MUTABLE_MODULE_STATE, TYPED, "from mine import TypedDict\nVotes = TypedDict('Votes', {'pass': int})\n", 2),
    *(Proof(NO_MUTABLE_MODULE_STATE, BUILT_BY_THE_APP, broken, 2)
      for broken in ("from desk.sources.held import keys_of\nKEYS = keys_of(draft)\n", "from mine import keys_of\nKEYS = keys_of(Draft)\n",
                     "from desk.sources.held import keys_of\nkeys = keys_of(Draft)\n",
                     "from desk.sources.held import shaped\nKEYS = shaped(Draft)\n")),
    Proof(NO_MUTABLE_MODULE_STATE, "def keys_of(model):\n    return tuple(model.__annotations__)\n\n\nKEYS = keys_of(Row)\n",
          "def keys_of(model):\n    return list(model.__annotations__)\n\n\nKEYS = keys_of(Row)\n", 5, {"name": "sources.held"},
          {"name": "sources.other"}),
    *(Proof(NO_UNSEEN_CHARACTER, ESCAPED, "x = 1\n" + with_unseen(code_point), 2)
      for code_point in (0x200B, 0x200C, 0x200D, 0x2060, 0xFEFF, 0x00AD, 0x202E, 0x2066, 0x200F, 0x00A0, 0x202F, 0x2007, 0x3000, 0x0007)),
    Proof(NO_UNSEEN_CHARACTER, "x = 'tab\\there'\ny = 1\t# a tab before a comment\n", "# a comment" + chr(0x2028) + "goes on\n", 1),
)
