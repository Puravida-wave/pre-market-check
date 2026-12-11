"""One source of truth, on the server's side: what the App and the engine both need is in the engine (premarket/), once, and no function
of desk is written twice. The rule is tests/shape/rules/twice.py; it reads every module of the engine and of desk, so it is this gate's and
not a rule for one file alone."""
from __future__ import annotations

import ast
import textwrap
from pathlib import Path

from shape.rules.files import server_files
from shape.rules.holding import assert_holds
from shape.rules.reading import DEFINITIONS, REPO_ROOT, module_of, package_name, parse, parsed
from shape.rules.twice import NOTHING_TWICE, desk_functions, engine_functions


def copy_of(where: str) -> tuple[str, str]:
    """The name and the text, as it is written, of the function at "path:line"."""
    path, line = where.rsplit(":", 1)
    text = (REPO_ROOT / path).read_text(encoding="utf-8")
    nodes = [node for node in ast.walk(parse(text)) if isinstance(node, DEFINITIONS) and node.lineno == int(line)]
    assert len(nodes) == 1, f"{path} holds no function at line {line}"
    return nodes[0].name, textwrap.dedent("\n".join(text.splitlines()[nodes[0].lineno - 1:nodes[0].end_lineno]))


def reannotated(text: str) -> str:
    """The function, its docstring and body kept, with the annotation of every parameter and of its return written as `object`."""
    fn = parse(text).body[0]
    assert isinstance(fn, DEFINITIONS), "the text is not one function"
    for parameter in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs, fn.args.vararg, fn.args.kwarg):
        if parameter is not None:
            parameter.annotation = ast.Name("object")
    fn.returns = ast.Name("object")
    return ast.unparse(fn)


def is_annotated(where: str) -> bool:
    """Whether the function at "path:line" gives a parameter a type that is not `object`."""
    fn = parse(copy_of(where)[1]).body[0]
    if not isinstance(fn, DEFINITIONS):
        return False
    given = [p.annotation for p in (*fn.args.posonlyargs, *fn.args.args, *fn.args.kwonlyargs) if p.annotation is not None]
    return any(ast.unparse(annotation) != "object" for annotation in given)


def test_no_function_of_desk_is_a_copy_of_the_engines_or_of_another_in_desk() -> None:
    assert_holds(NOTHING_TWICE, parsed(server_files(), package_name))


def test_a_function_copied_from_the_engine_into_desk_is_found() -> None:
    known = engine_functions()
    assert len(known) > 100, "the engine's functions were not read, so the rule would hold for nothing"
    first = min(place for places in known.values() for place in places)
    name, copy = copy_of(first)
    found = NOTHING_TWICE.find(module_of(copy, path="app/backend/desk/views/copy.py"))
    assert [(line, said.split(" is the same as ")[0]) for line, said in found] == [(1, name)]
    assert found[0][1].endswith(f" is the same as {first}")


def test_a_function_copied_from_the_engine_with_other_annotations_is_found() -> None:
    first = next(place for place in sorted(p for places in engine_functions().values() for p in places) if is_annotated(place))
    name, written = copy_of(first)
    copy = reannotated(written)
    assert copy.splitlines()[0] != written.splitlines()[0], "the copy was not given other annotations"
    found = NOTHING_TWICE.find(module_of(copy, path="app/backend/desk/views/copy.py"))
    assert [(line, said) for line, said in found] == [(1, f"{name} is the same as {first}")]


def test_a_function_of_desk_written_again_in_another_module_of_desk_is_found() -> None:
    known = desk_functions()
    assert len(known) > 100, "desk's functions were not read, so the rule would hold for nothing"
    first = min(place for places in known.values() for place in places)
    name, copy = copy_of(first)
    elsewhere = Path(first.rsplit(":", 1)[0]).with_name("written_again.py").as_posix()
    found = NOTHING_TWICE.find(module_of(copy, path=elsewhere))
    assert [(line, said) for line, said in found] == [(1, f"{name} is the same as {first}")]

