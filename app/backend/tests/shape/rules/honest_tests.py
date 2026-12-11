"""The rules that keep the App's tests honest: none switched off, no sleep but the one poller, every test asserts what can fail, every test
runs.

The App's tests are pytest's: a check is an `assert`, `pytest.raises`, `pytest.fail`, a call named assert..., or a call of a helper that
makes a check itself, in the same module or in another file of the tests (desk_support.done asserts the answer worked)."""
from __future__ import annotations

import ast
import functools
from collections.abc import Iterator
from pathlib import Path

from shape.rules.files import files_of_the_tests, module_key
from shape.rules.proving import A_TEST_FILE, SUPPORT, THE_POLLER, Proof
from shape.rules.reading import (
    DEFINITIONS,
    Found,
    Module,
    Rule,
    blocks_of,
    calls_of,
    dotted,
    functions_of,
    import_aliases,
    is_test,
    last_name,
    own_nodes,
    parse,
)

UNITTEST_SKIPS = ("skip", "skipIf", "skipUnless", "skipTest", "SkipTest", "expectedFailure")
PYTEST_SKIPS = ("skip", "skipif", "xfail", "importorskip")   # pytest.skip, pytest.mark.skip(if), pytest.mark.xfail, pytest.xfail, ...
CHOOSERS = ("load_tests", "pytest_ignore_collect")            # a function that chooses which tests run
CHOOSING_NAMES = ("collect_ignore", "collect_ignore_glob")    # a conftest's list of the files pytest leaves out
LIFECYCLE = ("setUp", "tearDown", "setUpClass", "tearDownClass", "setUpModule", "tearDownModule", "setup_module", "teardown_module",
             "setup_function", "teardown_function", "setup_method", "teardown_method", "setup_class", "teardown_class")
# A decorator that gives a function to the web framework, which calls it when asked: `@router.post(path)`, `@app.exception_handler(X)`.
REGISTRARS = ("get", "post", "put", "patch", "delete", "head", "options", "api_route", "route", "websocket", "exception_handler",
              "middleware")
SAME_ARGUMENTS = ("assertEqual", "assertIs", "assertCountEqual", "assertSequenceEqual", "assertListEqual", "assertDictEqual",
                  "assertTupleEqual")
CHECKING_CALLS = ("pytest.raises", "pytest.warns", "pytest.fail")
# What a unit test does not start: the web app is built and tested by the gates of scripts/check_dashboard.py, which CI runs.
WEB_TOOLS = ("node", "npm", "npx", "vite", "vitest", "tsc")
# Where a sleep may live: the workshop's poller, which the App's tests wait with.
THE_FILE_THAT_WAITS, THE_WAITER = "tests/server_support.py", "wait_for"


def is_check(node: ast.AST, aliases: dict[str, str], helpers: frozenset[str]) -> bool:
    """`assert`, a call named assert... or ...fail, pytest.raises or pytest.warns, or a call of a helper that makes a check itself."""
    if isinstance(node, ast.Assert):
        return True
    if not isinstance(node, ast.Call):
        return False
    written = dotted(node.func)
    head, _, rest = written.partition(".")
    reached = (f"{aliases[head]}.{rest}" if rest else aliases[head]) if head in aliases else written
    last = written.split(".")[-1]
    return last.startswith("assert") or last.endswith("fail") or reached in CHECKING_CALLS or reached in helpers


def is_self_compared(test: ast.expr) -> bool:
    """`x == x` or `x is x`: a comparison of one value with itself."""
    return (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], (ast.Eq, ast.Is))
            and ast.dump(test.left) == ast.dump(test.comparators[0]))


def cannot_fail(check: ast.AST) -> bool:
    """A check that holds whatever the code does: `assert True`, `assert (x, "said")`, `assert x == x`, `assertTrue(1)`, `assertFalse(None)`
    and `assertEqual(x, x)`."""
    if isinstance(check, ast.Assert):
        test = check.test
        return (isinstance(test, ast.Constant) and bool(test.value)) or (isinstance(test, ast.Tuple) and bool(test.elts)) \
            or is_self_compared(test)
    if not isinstance(check, ast.Call):
        return False
    name, given = dotted(check.func).split(".")[-1], check.args[:2]
    if name in ("assertTrue", "assertFalse") and given:
        return isinstance(given[0], ast.Constant) and bool(given[0].value) == (name == "assertTrue")
    return name in SAME_ARGUMENTS and len(given) == 2 and ast.dump(given[0]) == ast.dump(given[1])


def live_blocks(node: ast.AST) -> Iterator[list[ast.stmt]]:
    """The blocks of a statement that can run: `if False` has no body, and `while False` and a loop over an empty list have none."""
    test, source = getattr(node, "test", None), getattr(node, "iter", None)
    never_loops = (isinstance(node, ast.While) and isinstance(test, ast.Constant) and not test.value) or \
        (isinstance(node, (ast.For, ast.AsyncFor)) and isinstance(source, (ast.List, ast.Tuple, ast.Set)) and not source.elts)
    if isinstance(node, ast.If) and isinstance(test, ast.Constant):
        yield node.body if test.value else node.orelse
    elif never_loops:
        yield node.orelse
    else:
        yield from blocks_of(node)


def live_statements(statements: list[ast.stmt]) -> Iterator[ast.stmt]:
    """The statements that can run: not what follows a return or a raise, and not a block that never runs."""
    for node in statements:
        yield node
        if isinstance(node, (ast.Return, ast.Raise)):
            return
        for block in live_blocks(node):
            yield from live_statements(block)


def checks_in(fn: ast.FunctionDef | ast.AsyncFunctionDef, aliases: dict[str, str], helpers: frozenset[str]) -> list[ast.AST]:
    """Every check of a function that can run, in the order of the text."""
    found: list[ast.AST] = []
    for statement in live_statements(fn.body):
        own = [child for child in ast.iter_child_nodes(statement) if not isinstance(child, (ast.stmt, ast.excepthandler))]
        found += [node for node in [statement] + [inner for child in own for inner in ast.walk(child)] if is_check(node, aliases, helpers)]
    return sorted(found, key=lambda node: node.lineno)


def checking(fn: ast.FunctionDef | ast.AsyncFunctionDef, aliases: dict[str, str], helpers: frozenset[str]) -> bool:
    """Whether a function makes a check that can fail."""
    return any(not cannot_fail(check) for check in checks_in(fn, aliases, helpers))


def callables_of(tree: ast.Module) -> Iterator[tuple[str, ast.FunctionDef | ast.AsyncFunctionDef]]:
    """A module's functions by the name a call in the module reaches them with: `done` for a function, `self.check` for a method."""
    for node in tree.body:
        if isinstance(node, DEFINITIONS):
            yield node.name, node
        elif isinstance(node, ast.ClassDef):
            yield from ((f"self.{fn.name}", fn) for fn in node.body if isinstance(fn, DEFINITIONS))


def own_checking(tree: ast.Module, known: frozenset[str]) -> frozenset[str]:
    """The names, as this module calls them, of its own functions and methods that make a check, given the checking helpers of the
    files it imports: found again until nothing more is found, so a helper that calls a checking helper is one too."""
    aliases, functions = import_aliases(tree), list(callables_of(tree))
    own: frozenset[str] = frozenset()
    while True:
        found = {name for name, fn in functions if name not in own and checking(fn, aliases, known | own)}
        if not found:
            return own
        own |= found


@functools.cache
def every_checking_helper(files: tuple[Path, ...]) -> frozenset[str]:
    """The functions of these files that make a check, by the names a test imports them with (`desk_support.done`), found again until
    no file gives one more."""
    trees = [(module_key(path), parse(path.read_text(encoding="utf-8"), str(path))) for path in files]
    helpers: frozenset[str] = frozenset()
    while True:
        grown = helpers | {f"{key}.{name}" for key, tree in trees for name in own_checking(tree, helpers) if "." not in name}
        if grown == helpers:
            return helpers
        helpers = grown


def without_a_check_that_can_fail(module: Module) -> list[Found]:
    aliases = import_aliases(module.tree)
    known = every_checking_helper(tuple(files_of_the_tests()))
    helpers = known | own_checking(module.tree, known)
    found: list[Found] = []
    for fn in (f for f in functions_of(module) if is_test(f)):
        live = [check for check in checks_in(fn, aliases, helpers) if not cannot_fail(check)]
        if not live:
            found.append((fn.lineno, f"{fn.name} asserts nothing that can fail"))
        elif any(isinstance(node, ast.Return) and node.lineno < live[0].lineno for node in own_nodes(fn)):
            found.append((fn.lineno, f"{fn.name} returns before its first assertion"))
    return found


def sleeps(module: Module) -> list[Found]:
    """A `time.sleep` anywhere but in the `wait_for` of tests/server_support.py itself (not in a function inside it)."""
    waiters = [fn for fn in module.tree.body if isinstance(fn, DEFINITIONS) and fn.name == THE_WAITER] \
        if module.path == THE_FILE_THAT_WAITS else []
    allowed = {id(node) for fn in waiters for node in own_nodes(fn)}
    return [(call.lineno, f"calls {name}") for call, name in calls_of(module) if name == "time.sleep" and id(call) not in allowed]


def command_head(call: ast.Call, constants: dict[str, str]) -> str:
    """The first word of the command a subprocess call is given, written out or held in a constant of the module; empty when unread."""
    command = call.args[0] if call.args else None
    words = command.elts if isinstance(command, (ast.List, ast.Tuple)) else [command]
    head = words[0] if words else None
    if isinstance(head, ast.Constant) and isinstance(head.value, str):
        return head.value
    return constants.get(head.id, "") if isinstance(head, ast.Name) else ""


def starts_a_web_tool(module: Module) -> list[Found]:
    """In a test module (not in a runner, whose work it is), a call of `subprocess` whose command begins with node, npm, npx, vite, vitest
    or tsc, written out or held in a constant of the module."""
    if not module.name.startswith("test_"):
        return []
    constants = {target.id: node.value.value for node in module.tree.body if isinstance(node, ast.Assign)
                 and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
                 for target in node.targets if isinstance(target, ast.Name)}
    heads = [(call.lineno, command_head(call, constants)) for call, name in calls_of(module) if name.startswith("subprocess.")]
    return [(line, f"starts {text}") for line, text in heads if text and Path(text).name in WEB_TOOLS]


def is_a_skip(node: ast.AST, aliases: dict[str, str]) -> bool:
    """What switches a test off: `.skipTest(...)`, unittest's skip, skipIf, skipUnless, SkipTest or expectedFailure, or pytest's skip,
    skipif, xfail or importorskip (a mark or a call), by whatever name it was imported. A name that is only called `skip` is none."""
    if isinstance(node, ast.Attribute) and node.attr == "skipTest":
        return True
    head, _, rest = dotted(node).partition(".")
    reached = (f"{aliases[head]}.{rest}" if rest else aliases[head]) if head in aliases else ""
    first, last = reached.split(".")[0], reached.split(".")[-1]
    return (first == "unittest" and last in UNITTEST_SKIPS) or (first == "pytest" and last in PYTEST_SKIPS)


def skips(module: Module) -> list[Found]:
    aliases = import_aliases(module.tree)
    named = [n for n in ast.walk(module.tree) if isinstance(n, (ast.Attribute, ast.Name)) and is_a_skip(n, aliases)]
    found = [(n.lineno, f"uses {dotted(n) or last_name(n)}") for n in named]
    found += [(fn.lineno, f"defines {fn.name}") for fn in functions_of(module) if fn.name in CHOOSERS]
    found += [(n.lineno, f"sets {n.id}") for n in ast.walk(module.tree)
              if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id in CHOOSING_NAMES]
    return sorted(found)


def is_fixture(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """A function pytest calls by its name as a fixture: decorated with pytest.fixture, called or not."""
    return any(last_name(decorator.func if isinstance(decorator, ast.Call) else decorator) == "fixture" for decorator in fn.decorator_list)


def is_registered(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """A function a decorator gives to the web framework, which calls it when it is asked: a route or a handler."""
    return any(isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute) and decorator.func.attr in REGISTRARS
               for decorator in fn.decorator_list)


def runs_by_itself(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    """A test, a fixture, a hook of pytest or of the framework, a route, or a dunder: what runs without being named in the module."""
    return is_test(fn) or is_fixture(fn) or is_registered(fn) or fn.name in LIFECYCLE or fn.name.startswith(("pytest_", "__"))


def function_nothing_calls(module: Module) -> list[Found]:
    """A method of a class that holds tests, or a function of a test module, that does not run by itself and that no name in the module
    refers to."""
    named = {n.attr for n in ast.walk(module.tree) if isinstance(n, ast.Attribute)} | \
        {n.id for n in ast.walk(module.tree) if isinstance(n, ast.Name)}
    classes = [n for n in ast.walk(module.tree) if isinstance(n, ast.ClassDef)]
    groups = [[n for n in cls.body if isinstance(n, DEFINITIONS)] for cls in classes]
    if module.name.startswith("test_"):
        groups.append([n for n in module.tree.body if isinstance(n, DEFINITIONS)])
    held = [fn for group in groups if any(is_test(fn) for fn in group) for fn in group]
    return sorted((fn.lineno, f"{fn.name} is called by no test") for fn in held if not runs_by_itself(fn) and fn.name not in named)


NO_SLEEP = Rule("A time.sleep lives only inside wait_for of tests/server_support.py, the poller every test waits with: anywhere else, in "
                "a test or a helper, wait for what you expect by calling it.", sleeps)
NO_SKIP = Rule("No test switched off: no pytest.skip, skipif, xfail or importorskip (as a mark or a call), no unittest.skip, skipIf, "
               "skipUnless, skipTest, SkipTest or expectedFailure, and no load_tests, pytest_ignore_collect or collect_ignore to choose "
               "the tests.", skips)
EVERY_TEST_ASSERTS = Rule("Every test makes a check that can fail (an assert, pytest.raises, or a helper that asserts): not of a constant, "
                          "not of a value against itself, not in a block that never runs, not after a return.",
                          without_a_check_that_can_fail)
NO_WEB_TOOL_IN_A_TEST = Rule("No test starts node, npm, npx, vite, vitest or tsc: the web app is built and tested by the gates of "
                             "scripts/check_dashboard.py, once.", starts_a_web_tool)
EVERY_TEST_RUNS = Rule("A function of a test module, or a method of a test class, that is not a test, a fixture, a hook or a route is "
                       "called by a test: one nothing calls never runs, and a test renamed to hide it is one.", function_nothing_calls)

# Where a thing may live, proved both ways: the same sample is kept in the one place and broken in every other.
LEFT_OUT = ("def left_out(folder, names):\n    skip = ANYWHERE | (AT_THE_TOP if Path(folder) == support.REPO_ROOT else set())\n"
            "    return [name for name in names if name in skip]\n")
WAIT_FOR = ("import time\n\n\ndef wait_for(check, timeout=10.0, pause=0.05):\n    \"\"\"The first truthy answer of check().\"\"\"\n"
            "    end = time.monotonic() + timeout\n    while time.monotonic() < end:\n        found = check()\n        if found:\n"
            "            return found\n        time.sleep(pause)\n    return check() or None\n")
MARKED = "import pytest\n\n\n@pytest.mark.{}\ndef test_a():\n    assert run()\n"
CALLED = "import pytest\n\n\ndef test_a():\n    pytest.{}\n"
DONE = "def done(answer):\n    {}\n    return answer.json()\n\n\ndef test_a(client):\n    done(client.get('/x'))\n"
A_TEST_MODULE = {"name": "test_sample"}
NODE = "import subprocess\nsubprocess.run(['node', 'x.js'])\n"
ROUTED = "probe = make()\n\n\n@probe.%s('/probe')\ndef post_probe():\n    return 1\n\n\ndef test_a():\n    assert run()\n"

SKIP_PROOFS = (
    Proof(NO_SKIP, "class T:\n    def test_a(self):\n        skipped = []\n        self.assertEqual(skipped, [])\n",
          "import unittest\n\n\n@unittest.skip('x')\ndef test_a():\n    pass\n", 4),
    Proof(NO_SKIP, "def test_a(self):\n    self.assertTrue(1)\n", "def test_a(self):\n    self.skipTest('x')\n", 2),
    Proof(NO_SKIP, "def test_a(self):\n    self.assertTrue(1)\n",
          "import unittest\n\n\n@unittest.expectedFailure\ndef test_a(self):\n    self.assertTrue(False)\n", 4),
    Proof(NO_SKIP, "def test_a(self):\n    self.assertTrue(1)\n",
          "import unittest\n\n\ndef load_tests(loader, tests, pattern):\n    return unittest.TestSuite()\n", 4),
    Proof(NO_SKIP, LEFT_OUT, "from unittest import skip\n\n\n@skip('later')\ndef test_a():\n    pass\n", 4),
    Proof(NO_SKIP, "def f(options):\n    return options.skip, options.skipIf\n",
          "import unittest as ut\n\n\n@ut.skipIf(True, 'x')\ndef test_a():\n    pass\n", 4),
    Proof(NO_SKIP, "def f(skipIf, SkipTest):\n    return skipIf, SkipTest\n", "from unittest import SkipTest\nraise SkipTest('x')\n", 2),
    Proof(NO_SKIP, "import unittest\nraise unittest.TestCase\n", "import unittest\nraise unittest.case.SkipTest('x')\n", 2),
    Proof(NO_SKIP, MARKED.format("parametrize('n', [1])"), MARKED.format("skip(reason='later')"), 4),
    Proof(NO_SKIP, MARKED.format("parametrize('n', [1])"), MARKED.format("skipif(False, reason='never')"), 4),
    Proof(NO_SKIP, MARKED.format("parametrize('n', [1])"), MARKED.format("xfail"), 4),
    Proof(NO_SKIP, CALLED.format("fail('x')"), CALLED.format("skip('no network')"), 5),
    Proof(NO_SKIP, CALLED.format("fail('x')"), CALLED.format("xfail('known')"), 5),
    Proof(NO_SKIP, "import pytest\nyaml = pytest.approx(1)\n", "import pytest\nyaml = pytest.importorskip('yaml')\n", 2),
    Proof(NO_SKIP, "from pytest import mark\n\n\n@mark.parametrize('n', [1])\ndef test_a(n):\n    assert n\n",
          "from pytest import mark\n\n\n@mark.xfail\ndef test_a():\n    assert run()\n", 4),
    Proof(NO_SKIP, "import pytest as pt\nx = pt.raises\n",
          "import pytest as pt\n\n\n@pt.mark.skipif(True, reason='x')\ndef test_a():\n    pass\n", 4),
    Proof(NO_SKIP, "import pytest\nraise pytest.fail.Exception('x')\n", "import pytest\nraise pytest.skip.Exception('x')\n", 2),
    Proof(NO_SKIP, "def f(report):\n    return report.skipped, report.skip\n", "collect_ignore = ['test_a.py']\n", 1),
    Proof(NO_SKIP, "def pytest_configure(config):\n    return config\n",
          "def pytest_ignore_collect(collection_path, config):\n    return True\n", 1),
    Proof(NO_SKIP, "def test_a(self):\n    self.assertTrue(1)\n", "def test_a(self):\n    self.skipTest('x')\n", 2, THE_POLLER),
)

ASSERT_PROOFS = (
    Proof(EVERY_TEST_ASSERTS, "class T:\n    def test_a(self):\n        self.assert_holds(1)\n    def helper(self):\n        run()\n",
          "class T:\n    def test_a(self):\n        run()\n", 2),
    Proof(EVERY_TEST_ASSERTS, "def test_a(self):\n    with self.assertRaises(X):\n        run()\n",
          "def test_a(self):\n    value = run()\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a(self):\n    for row in rows():\n        self.assertEqual(row, 1)\n",
          "def test_a(self):\n    for row in []:\n        self.assertEqual(row, 1)\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a(self):\n    if flag():\n        self.fail('x')\n",
          "def test_a(self):\n    if False:\n        self.fail('x')\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a(self):\n    self.assertTrue(run())\n",
          "def test_a(self):\n    run()\n    self.assertTrue(True)\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a(self):\n    self.assertEqual(run(), 1)\n",
          "def test_a(self):\n    self.assertEqual(run(), run())\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a(self):\n    self.assertFalse(run())\n", "def test_a(self):\n    self.assertFalse(None)\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a(self):\n    run()\n    self.assertTrue(run())\n    return\n",
          "def test_a(self):\n    return\n    self.assertTrue(run())\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a(self):\n    self.assertTrue(run())\n    if x:\n        return\n    self.assertTrue(y)\n",
          "def test_a(self):\n    if node_is_missing():\n        return\n    self.assertTrue(run())\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a():\n    assert run() == 1\n", "def test_a():\n    assert run() == run()\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a():\n    assert run(), 'it ran'\n", "def test_a():\n    assert (run(), 'it ran')\n", 1),
    Proof(EVERY_TEST_ASSERTS, "def test_a():\n    assert run() is not None\n", "def test_a():\n    assert 'it ran'\n", 1),
    Proof(EVERY_TEST_ASSERTS, "import pytest\n\n\ndef test_a():\n    with pytest.raises(ValueError):\n        run()\n",
          "import pytest\n\n\ndef test_a():\n    with pytest.MonkeyPatch.context():\n        run()\n", 4),
    Proof(EVERY_TEST_ASSERTS, "import pytest\n\n\ndef test_a():\n    if run():\n        pytest.fail('x')\n",
          "import pytest\n\n\ndef test_a():\n    if False:\n        pytest.fail('x')\n", 4),
    Proof(EVERY_TEST_ASSERTS, DONE.format("assert answer.status_code == 200"), DONE.format("answer.raise_for_status()"), 6),
    Proof(EVERY_TEST_ASSERTS, DONE.format("assert answer.status_code == 200"), DONE.format("assert True"), 6),
    Proof(EVERY_TEST_ASSERTS, "from desk_support import read\n\n\ndef test_a(client):\n    read(client, '/x')\n",
          "from desk_support import PRACTICE\n\n\ndef test_a(client):\n    client.get(PRACTICE)\n", 4),
    Proof(EVERY_TEST_ASSERTS, "import desk_support\n\n\ndef test_a(client):\n    desk_support.done(client.get('/x'))\n",
          "import desk_support\n\n\ndef test_a(client):\n    desk_support.PRACTICE.strip()\n", 4),
    Proof(EVERY_TEST_ASSERTS, "class T:\n    def test_a(self):\n        self.assertTrue(run())\n",
          "class T:\n    def test_a(self):\n        run()\n", 2, SUPPORT),
)

PLACE_PROOFS = (
    Proof(NO_SLEEP, "import time\nx = time.time()\n", "import time\ntime.sleep(1)\n", 2),
    Proof(NO_SLEEP, "from time import monotonic\nmonotonic()\n", "from time import sleep\nsleep(1)\n", 2),
    Proof(NO_SLEEP, WAIT_FOR, WAIT_FOR + "\n\ndef settle():\n    time.sleep(1)\n", 16, THE_POLLER),
    Proof(NO_SLEEP, WAIT_FOR, WAIT_FOR, 11, THE_POLLER, SUPPORT),
    Proof(NO_SLEEP, WAIT_FOR, WAIT_FOR, 11, THE_POLLER, A_TEST_FILE),
    Proof(NO_SLEEP, WAIT_FOR, "import time\n\n\ndef wait_for(check):\n    def later():\n        time.sleep(1)\n    return later\n", 6,
          THE_POLLER),
    Proof(NO_SLEEP, WAIT_FOR, "import time\n\n\nclass Waiter:\n    def wait_for(self):\n        time.sleep(1)\n", 6, THE_POLLER),
    Proof(EVERY_TEST_RUNS, "class T:\n    def test_a(self):\n        self.helper()\n    def helper(self):\n        run()\n",
          "class T:\n    def test_a(self):\n        self.assertTrue(run())\n    def check_b(self):\n        self.assertTrue(run())\n", 4),
    Proof(EVERY_TEST_RUNS, "class Helpers:\n    def not_a_test(self):\n        run()\n",
          "class T:\n    def test_a(self):\n        run()\n    def unused(self):\n        run()\n", 4),
    Proof(EVERY_TEST_RUNS, "import pytest\n\n\n@pytest.fixture\ndef client():\n    return 1\n\n\ndef test_a(client):\n    assert client\n",
          "def check_a():\n    assert run()\n\n\ndef test_b():\n    assert run()\n", 1, A_TEST_MODULE),
    Proof(EVERY_TEST_RUNS, "def helper():\n    return 1\n\n\ndef test_a():\n    assert helper()\n",
          "def helper():\n    return 1\n\n\ndef test_a():\n    assert run()\n", 1, A_TEST_MODULE),
    Proof(EVERY_TEST_RUNS, "def check_a():\n    assert run()\n\n\ndef test_b():\n    assert run()\n",
          "def check_a():\n    assert run()\n\n\ndef test_b():\n    assert run()\n", 1, {"name": "desk_support"}, A_TEST_MODULE),
    Proof(EVERY_TEST_RUNS, "def pytest_configure(config):\n    return config\n\n\ndef test_a():\n    assert run()\n",
          "def configure(config):\n    return config\n\n\ndef test_a():\n    assert run()\n", 1, A_TEST_MODULE),
    Proof(EVERY_TEST_RUNS, ROUTED % "post", ROUTED % "mark", 5, A_TEST_MODULE),
    Proof(NO_WEB_TOOL_IN_A_TEST, "import subprocess\nsubprocess.run(['git', 'status'])\n", NODE, 2, A_TEST_MODULE),
    Proof(NO_WEB_TOOL_IN_A_TEST, "import subprocess\nsubprocess.run(['python3', 'x.py'])\n",
          "import subprocess\nsubprocess.run(('node_modules/.bin/vite', 'build'))\n", 2, A_TEST_MODULE),
    Proof(NO_WEB_TOOL_IN_A_TEST, NODE, NODE, 2, {"name": "scripts_support"}, A_TEST_MODULE),
    Proof(NO_WEB_TOOL_IN_A_TEST, "import subprocess\nsubprocess.run(['python3', 'x.py'])\n",
          "import subprocess\nNPM = 'npm'\nsubprocess.check_call([NPM, 'run', 'build'])\n", 3, A_TEST_MODULE),
    Proof(NO_WEB_TOOL_IN_A_TEST, "x = ['node', 'vite']\n",
          "import subprocess\nsubprocess.Popen('npx tsc'.split()[0:1] + [], stdout=1)\nsubprocess.run('vite')\n", 3, A_TEST_MODULE),
)

PROOFS = (*SKIP_PROOFS, *ASSERT_PROOFS, *PLACE_PROOFS)
