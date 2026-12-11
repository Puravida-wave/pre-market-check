"""The layers of premarket/: which package may import which, held by reading every import of every module.

The table below is the one place that says it (each package's __init__.py points here). A new import between two packages that the table does not allow
fails this test and names the file and the line. Add the edge to the table only when the layering really changes, and say why in the comment beside it.
In words:
  * core imports nothing else of premarket, and every other package may import core;
  * a check (checks/) imports core, and nothing else;
  * cli/ is the top: it may import any package, and nothing imports it but __main__.py;
  * what a file imports at its top runs downwards: the packages' top-level imports form no cycle, so any package can be imported on its own;
  * one import goes up, and only inside a function (UP_IN_A_FUNCTION), so that it costs nothing until it is asked for.
Every edge of the table is used by some module: a table that allowed more than the code does would stop saying anything.
"""
from __future__ import annotations

import ast
import unittest

import support

ENGINE = support.REPO_ROOT / "premarket"

# package -> the packages it may import (at the top of a file or inside a function). Bottom to top.
MAY_IMPORT = {
    "core": set(),
    "checks": {"core"},
    "skills": {"core"},
    "agent": {"core", "skills"},
    "pipeline": {"core", "checks", "agent"},
    "review": {"core", "skills", "agent", "pipeline"},
    "days": {"core", "skills", "pipeline", "review"},
    "launch": {"core", "skills", "agent", "pipeline", "review", "days"},
    "judge": {"core", "agent", "review", "launch"},
    "ledger": {"core", "agent", "launch"},
    "schedule": {"core", "days", "launch", "ledger"},
    "practice": {"core", "skills", "agent", "review", "days", "launch", "schedule"},
    "cli": {"core", "checks", "skills", "pipeline", "review", "days", "launch", "judge", "ledger", "schedule", "practice", "sdk"},
}
# The modules that lie in no package: the package itself (the version), its entry point and its public API (premarket.sdk.Desk).
TOP_LEVEL = {"__init__": set(), "__main__": {"launch", "cli"}, "sdk": {"core", "agent", "days", "launch", "review", "schedule"}}
# `./pm ready` asks Practice's own module which port is free: the one import that goes up, inside a function.
UP_IN_A_FUNCTION = {("launch/ready.py", "practice")}
# These packages say more than their words in __init__.py: the registry of the checks, and Practice's server and its functions.
INIT_WITH_CODE = {"checks", "practice"}


def modules():
    """{path from premarket/: (its package, its parsed source)} for every module, the package being its first folder or its own name."""
    found = {}
    for path in sorted(ENGINE.rglob("*.py")):
        relative = path.relative_to(ENGINE)
        found[relative.as_posix()] = (relative.parts[0] if len(relative.parts) > 1 else relative.stem, ast.parse(path.read_text(encoding="utf-8")))
    return found


def imports_of(tree):
    """[(line, the package or module of premarket it reaches, whether it is inside a function)] for each import of premarket in a tree."""
    found = []

    def visit(node, inside):
        for child in ast.iter_child_nodes(node):
            lazy = inside or isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
            if isinstance(child, ast.ImportFrom) and not child.level and (child.module or "").split(".")[0] == "premarket":
                parts = child.module.split(".")
                found.extend((child.lineno, alias.name if len(parts) == 1 else parts[1], inside) for alias in child.names)
            elif isinstance(child, ast.Import):
                found.extend((child.lineno, alias.name.split(".")[1], inside) for alias in child.names if alias.name.startswith("premarket."))
            visit(child, lazy)
    visit(tree, False)
    return [(line, target, lazy) for line, target, lazy in found if target != "__version__"]


class TheLayers(unittest.TestCase):
    def test_every_module_lies_in_a_package_of_the_table_or_is_one_of_the_three_at_the_top(self):
        known = set(MAY_IMPORT) | set(TOP_LEVEL)
        self.assertEqual(sorted({package for package, _ in modules().values()} - known), [])
        self.assertEqual(sorted(known - {package for package, _ in modules().values()}), [], "a package of the table that is not there")

    def test_no_module_imports_a_package_the_table_does_not_let_it(self):
        offenders = []
        for relative, (package, tree) in modules().items():
            allowed = MAY_IMPORT.get(package, TOP_LEVEL.get(package, set())) | {package}
            for line, target, lazy in imports_of(tree):
                if target not in allowed and not (lazy and (relative, target) in UP_IN_A_FUNCTION):
                    offenders.append("premarket/%s:%d imports %s" % (relative, line, target))
        self.assertEqual(offenders, [])

    def test_the_import_that_goes_up_is_inside_a_function_and_is_there(self):
        for relative, target in UP_IN_A_FUNCTION:
            reached = [lazy for _, name, lazy in imports_of(modules()[relative][1]) if name == target]
            self.assertTrue(reached and all(reached), "%s must reach %s only inside a function" % (relative, target))

    def test_what_a_file_imports_at_its_top_forms_no_cycle_between_packages(self):
        graph = {package: set() for package in set(MAY_IMPORT) | set(TOP_LEVEL)}
        for _, (package, tree) in modules().items():
            graph[package] |= {target for _, target, lazy in imports_of(tree) if not lazy and target != package and target in graph}
        for start in graph:
            seen, stack = set(), list(graph[start])
            while stack:
                package = stack.pop()
                self.assertNotEqual(package, start, "%s imports itself again through the packages it imports at the top of a file" % start)
                if package not in seen:
                    seen.add(package)
                    stack.extend(graph[package])

    def test_every_edge_of_the_table_is_used_so_the_table_never_allows_more_than_the_code_does(self):
        used = {(package, target) for _, (package, tree) in modules().items() for _, target, _ in imports_of(tree)}
        unused = [(package, target) for package, targets in MAY_IMPORT.items() for target in sorted(targets) if (package, target) not in used]
        self.assertEqual(unused, [])
        unused_top = [(name, target) for name, targets in TOP_LEVEL.items() for target in sorted(targets) if (name, target) not in used]
        self.assertEqual(unused_top, [])

    def test_a_package_says_what_it_is_in_its_init_and_re_exports_nothing(self):
        for package in sorted(set(MAY_IMPORT) - INIT_WITH_CODE):
            body = ast.parse((ENGINE / package / "__init__.py").read_text(encoding="utf-8")).body
            self.assertEqual([type(node).__name__ for node in body], ["Expr", "ImportFrom"], package)
            self.assertEqual(body[1].module, "__future__", package)

    def test_the_package_docstring_points_here(self):
        for package in sorted(set(MAY_IMPORT) - INIT_WITH_CODE):
            words = (ENGINE / package / "__init__.py").read_text(encoding="utf-8")
            self.assertIn("tests/unit/test_layers.py", words, package)


if __name__ == "__main__":
    unittest.main()
