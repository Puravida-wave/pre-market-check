"""Each rule is proved both ways: on a small sample that keeps it, and on one that breaks it, found at its line. A rule that has stopped
finding anything fails here. The samples are beside each rule, in tests/shape/rules."""
from __future__ import annotations

import ast

import pytest
from shape.rules import exceptions, honest_tests, hygiene, layers, safety, size, twice
from shape.rules.exceptions import NO_BARE_EXCEPT, offences
from shape.rules.holding import assert_found_at, assert_kept
from shape.rules.judge import ENGINE_RULES, SERVER_RULES, TEST_FILE_RULES
from shape.rules.proving import Proof
from shape.rules.reading import module_of, parse
from shape.rules.tables import layer_of

FAMILIES = {"size": size, "exceptions": exceptions, "layers": layers, "hygiene": hygiene, "twice": twice, "safety": safety,
            "honest_tests": honest_tests}
PROOFS = tuple((f"{name}-{number:d}", proof) for name, family in FAMILIES.items() for number, proof in enumerate(family.PROOFS))
JUDGED = (*SERVER_RULES, *TEST_FILE_RULES, *ENGINE_RULES)


def test_every_rule_has_a_proof() -> None:
    proved = {proof.rule.sentence for _, proof in PROOFS}
    unproved = [rule.sentence for rule in JUDGED if rule.sentence not in proved]
    assert unproved == [], "these rules have no kept and broken sample"


def test_every_rule_with_a_proof_is_one_that_judges_a_file() -> None:
    judged = {rule.sentence for rule in JUDGED}
    unjudged = [proof.rule.sentence for _, proof in PROOFS if proof.rule.sentence not in judged]
    assert unjudged == [], "these rules are proved but no file is judged by them, so no gate holds them"


@pytest.mark.parametrize("proof", [proof for _, proof in PROOFS], ids=[name for name, _ in PROOFS])
def test_a_sample_that_keeps_the_rule_has_no_offender(proof: Proof) -> None:
    assert_kept(proof.rule, proof.kept, **proof.where)


@pytest.mark.parametrize("proof", [proof for _, proof in PROOFS], ids=[name for name, _ in PROOFS])
def test_a_sample_that_breaks_the_rule_is_found_at_its_line(proof: Proof) -> None:
    assert_found_at(proof.rule, proof.broken, proof.line, **(proof.where if proof.broken_where is None else proof.broken_where))


def test_a_seam_import_of_a_server_is_named_by_the_module_it_reaches_once_a_line() -> None:
    source = "\n".join((
        "from premarket.practice.days import day_names", "from premarket.practice import days, runs",
        "from premarket.core import atomic; from premarket import practice as server",
        "import premarket.practice.watch as w", "x = __import__('premarket.practice.stamp')", "y = __import__(name)",
        "z = __import__('json')",
        "v = __import__(name='premarket.practice.runs')", "from desk.core import wall, context", "from ..views.morning import answer",
    ))
    found = layers.THE_SEAM_IMPORTS_NOTHING_OF_THE_SERVER.find(module_of(source, "sources.days", "seam"))
    assert found == [
        (1, "imports premarket.practice.days"), (2, "imports premarket.practice"), (3, "imports premarket.practice"),
        (4, "imports premarket.practice.watch"), (5, "imports premarket.practice.stamp"), (6, "imports by a name this rule cannot read"),
        (8, "imports premarket.practice.runs"), (9, "imports desk.core"), (10, "imports desk.views.morning"),
    ]


def test_a_syntax_of_a_later_python_is_refused_and_the_oldest_ones_is_read() -> None:
    for source in ("type X = int\n", "def first[T](items: list[T]) -> T:\n    return items[0]\n", "x = f\"{'a' + \"b\"}\"\n"):
        with pytest.raises(SyntaxError):
            parse(source)
    for source in ("match x:\n    case 1:\n        pass\n", "try:\n    pass\nexcept* OSError:\n    pass\n", "x = (y := 1)\n"):
        assert isinstance(parse(source), ast.Module), source


def test_a_failure_says_the_path_the_line_the_sentence_and_what_was_found() -> None:
    found = offences(NO_BARE_EXCEPT, [module_of("try:\n    x()\nexcept:\n    raise\n", path="app/backend/desk/main.py")])
    assert found == [f"app/backend/desk/main.py:3  {NO_BARE_EXCEPT.sentence}  (except:)"]


def test_the_layer_of_a_module_is_found_by_its_folder_or_by_its_name() -> None:
    names = ("sources", "sources.config", "views.morning", "services.notes", "api.board", "core.wall", "schemas.common", "main",
             "__main__", "settings", "openapi", "__init__", "unheard_of", "sourcesx.days")
    assert [layer_of(name) for name in names] == ["seam", "seam", "view", "action", "http", "http", "schema", "command", "command",
                                                  "app", "app", "app", None, None]
