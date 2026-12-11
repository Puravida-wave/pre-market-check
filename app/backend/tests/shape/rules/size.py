"""The size rules: how long a function, a test and a module may be, how many values a function takes, and how deep it nests."""
from __future__ import annotations

import ast
from collections.abc import Callable

from shape.rules.proving import A_TEST_FILE, SUPPORT, THE_POLLER, Proof
from shape.rules.reading import DEFINITIONS, Found, Module, Rule, blocks_of, functions_of, is_test, lines_of

FUNCTION_LINES, TEST_LINES, PARAMETERS, NESTING, MODULE_LINES, TEST_MODULE_LINES = 40, 60, 5, 3, 300, 400

SELF_NAMES = ("self", "cls")

THE_WORKSHOPS_HELPERS = ("tests/support.py", "tests/server_support.py")


def parameter_count(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    """How many values a function takes: every argument, *args and **kwargs, less self or cls."""
    arguments = fn.args
    names = arguments.posonlyargs + arguments.args + arguments.kwonlyargs
    own = len(names) + (1 if arguments.vararg else 0) + (1 if arguments.kwarg else 0)
    return own - (1 if names and names[0].arg in SELF_NAMES else 0)


def nesting_of(statements: list[ast.stmt], depth: int = 0) -> int:
    """How deep if, for, while, with and try nest in these statements. A function inside one starts again, and an elif is not a deeper
    if."""
    deepest = depth
    for node in statements:
        if isinstance(node, (*DEFINITIONS, ast.ClassDef)):
            continue
        here = depth + 1 if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)) else depth
        deepest = max(deepest, here)
        for block in blocks_of(node):
            is_elif = isinstance(node, ast.If) and block is node.orelse and len(block) == 1 and isinstance(block[0], ast.If)
            deepest = max(deepest, nesting_of(block, depth if is_elif else here))
    return deepest


def too_long(limit: int, applies: Callable[[ast.AST], bool]) -> Callable[[Module], list[Found]]:
    """A finder of the functions `applies` picks that have more than `limit` lines of code."""
    def find(module: Module) -> list[Found]:
        sized = [(fn, lines_of(module, fn)) for fn in functions_of(module) if applies(fn)]
        return [(fn.lineno, f"{fn.name} has {size:d} lines of code") for fn, size in sized if size > limit]
    return find


def outside_the_workshops_helpers(find: Callable[[Module], list[Found]]) -> Callable[[Module], list[Found]]:
    """`find`, for every file but the workshop's own helpers: a size limit does not hold for what shipped before this build."""
    def judged(module: Module) -> list[Found]:
        return [] if module.path in THE_WORKSHOPS_HELPERS else find(module)
    return judged


def too_many_parameters(module: Module) -> list[Found]:
    return [(fn.lineno, f"{fn.name} takes {parameter_count(fn):d} values") for fn in functions_of(module)
            if parameter_count(fn) > PARAMETERS]


def too_deep(module: Module) -> list[Found]:
    return [(fn.lineno, f"{fn.name} nests {nesting_of(fn.body):d} deep") for fn in functions_of(module) if nesting_of(fn.body) > NESTING]


def too_big(limit: int) -> Callable[[Module], list[Found]]:
    """A finder of a module of more than `limit` lines of code."""
    def find(module: Module) -> list[Found]:
        return [(1, f"{len(module.code):d} lines of code")] if len(module.code) > limit else []
    return find


FUNCTION_LENGTH = Rule(f"A function or method is at most {FUNCTION_LINES} lines of code (a docstring, a blank line and a comment are not "
                       "code).", too_long(FUNCTION_LINES, lambda _fn: True))
PARAMETER_COUNT = Rule(f"A function takes at most {PARAMETERS} values (self and cls are not counted).", too_many_parameters)
NESTING_DEPTH = Rule(f"A function nests if, for, while, with and try at most {NESTING} deep.", too_deep)
NOT_THE_WORKSHOPS_HELPERS = (" It does not hold for tests/support.py and tests/server_support.py: they are the workshop's own helpers, as "
                             "they shipped before this build, and Practice's tests call them with the signatures they have.")
TEST_LENGTH = Rule(f"A test is at most {TEST_LINES} lines of code." + NOT_THE_WORKSHOPS_HELPERS,
                   outside_the_workshops_helpers(too_long(TEST_LINES, is_test)))
HELPER_LENGTH = Rule(f"A function that is not a test is at most {FUNCTION_LINES} lines of code." + NOT_THE_WORKSHOPS_HELPERS,
                     outside_the_workshops_helpers(too_long(FUNCTION_LINES, lambda fn: not is_test(fn))))
TEST_PARAMETER_COUNT = Rule(PARAMETER_COUNT.sentence + NOT_THE_WORKSHOPS_HELPERS, outside_the_workshops_helpers(too_many_parameters))
TEST_NESTING_DEPTH = Rule(NESTING_DEPTH.sentence + NOT_THE_WORKSHOPS_HELPERS, outside_the_workshops_helpers(too_deep))
TEST_MODULE_LENGTH = Rule(f"A test module, and a helper module of the tests, is at most {TEST_MODULE_LINES} lines of code (a docstring, a "
                          "blank line and a comment are not code): split it by what it holds." + NOT_THE_WORKSHOPS_HELPERS,
                          outside_the_workshops_helpers(too_big(TEST_MODULE_LINES)))
MODULE_LENGTH = Rule(f"A module is at most {MODULE_LINES} lines of code.", too_big(MODULE_LINES))


def function_of(lines: int, name: str = "work") -> str:
    """A function of exactly this many lines of code."""
    return f"def {name}():\n" + "    x = 1\n" * (lines - 1)


def a_test_of(lines: int) -> str:
    """A test of exactly this many lines of code."""
    return function_of(lines, "test_a")


THREE_DEEP = "def f(a, b):\n    if a:\n        for b in a:\n            while b:\n                pass\n"
FOUR_DEEP = THREE_DEEP + "                with b:\n                    pass\n"
ELIF_CHAIN = "def f(a):\n    if a:\n        pass\n    elif a:\n        pass\n    elif a:\n        pass\n    else:\n        pass\n"
TRY_FOUR_DEEP = ("def f(a):\n    try:\n        if a:\n            for b in a:\n                while b:\n                    pass\n"
                 "    except OSError:\n        pass\n")
NOT_CODE = 'def f():\n    """Doc\n' + "    more\n" * 50 + '    """\n' + "    # a comment\n" * 50 + "\n" * 20 + "    x = 1\n"
API = "def api(self, method, path, body=None, token=True, headers=None, content_type='a', raw=None):\n    pass\n"


PROOFS = (
    Proof(FUNCTION_LENGTH, function_of(40), function_of(41), 1),
    Proof(FUNCTION_LENGTH, NOT_CODE, "class A:\n    def go(self):\n" + "        x = 1\n" * 41, 2),
    Proof(PARAMETER_COUNT, "def f(self, a, b, c, d, e):\n    pass\n", "def f(a, b, c, d, e, g):\n    pass\n", 1),
    Proof(PARAMETER_COUNT, "def f(a, *args, **kwargs):\n    pass\n", "def f(a, b, c, d, *e, **g):\n    pass\n", 1),
    Proof(NESTING_DEPTH, THREE_DEEP, FOUR_DEEP, 1),
    Proof(NESTING_DEPTH, ELIF_CHAIN, TRY_FOUR_DEEP, 1),
    Proof(MODULE_LENGTH, "x = 1\n" * 300, "x = 1\n" * 301, 1),
    Proof(TEST_LENGTH, a_test_of(60), a_test_of(61), 1),
    Proof(HELPER_LENGTH, a_test_of(60), function_of(41, "helper"), 1),
    Proof(TEST_PARAMETER_COUNT, API, API, 1, THE_POLLER, A_TEST_FILE),
    Proof(TEST_PARAMETER_COUNT, API, API, 1, SUPPORT, A_TEST_FILE),
    Proof(TEST_NESTING_DEPTH, FOUR_DEEP, FOUR_DEEP, 1, THE_POLLER, A_TEST_FILE),
    Proof(TEST_NESTING_DEPTH, THREE_DEEP, FOUR_DEEP, 1),
    Proof(TEST_LENGTH, a_test_of(61), a_test_of(61), 1, SUPPORT, A_TEST_FILE),
    Proof(HELPER_LENGTH, function_of(41, "helper"), function_of(41, "helper"), 1, THE_POLLER, A_TEST_FILE),
    Proof(TEST_MODULE_LENGTH, "x = 1\n" * 400, "x = 1\n" * 401, 1),
    Proof(TEST_MODULE_LENGTH, "x = 1\n" * 401, "x = 1\n" * 401, 1, THE_POLLER, A_TEST_FILE),
    Proof(TEST_MODULE_LENGTH, "x = 1\n" * 401, "x = 1\n" * 401, 1, SUPPORT, A_TEST_FILE),
)
