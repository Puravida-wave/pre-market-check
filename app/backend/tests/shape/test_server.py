"""The shape of the App's server, held by reading its Python with `ast`: nothing here runs the code it checks. Each test holds one rule
over every module of app/backend/desk; the rules, and what proves each both ways, are in tests/shape/rules (judge.py says which rules
hold which file). The engine is held to one rule of its own: it never imports the App. And no file a person writes in app/ holds a
character a reader cannot see. Every type the state rule takes as frozen is a frozen dataclass, and every builder it takes is
annotated to return a tuple of text and does, so neither of its lists hides a value that changes."""
from __future__ import annotations

import dataclasses
import importlib
import typing
from collections.abc import Callable
from typing import TypedDict

import pytest
from shape.rules.files import app_source_files, engine_files, server_files
from shape.rules.holding import assert_holds
from shape.rules.hygiene import unseen_characters
from shape.rules.judge import ENGINE_RULES, SERVER_RULES_ALONE, name_of, syntax_offences
from shape.rules.reading import REPO_ROOT, Module, Rule, package_name, parsed, read_module
from shape.rules.values import BUILDERS, FROZEN_TYPES


class SampleRow(TypedDict):
    """A model of two keys, for a builder that reads a model."""

    day: str
    count: int


# What each builder the state rule takes is called on here, and what it must answer.
BUILT_FROM = {"desk.sources.held.keys_of": ((SampleRow,), ("day", "count"))}


def builder(name: str) -> Callable[..., object]:
    """The function a dotted name on the state rule's list of builders names."""
    module, _, function = name.rpartition(".")
    found: Callable[..., object] = getattr(importlib.import_module(module), function)
    return found


@pytest.fixture(scope="module")
def desk() -> list[Module]:
    return parsed(server_files(), package_name)


def test_the_server_parses_as_the_oldest_python_the_app_runs_on() -> None:
    problems = syntax_offences(server_files())
    assert problems == [], "\n".join(problems)


@pytest.mark.parametrize("rule", SERVER_RULES_ALONE, ids=[name_of(rule) for rule in SERVER_RULES_ALONE])
def test_every_module_of_desk_keeps_the_rule(rule: Rule, desk: list[Module]) -> None:
    assert len(desk) > 50, "desk was not read, so the rule would hold for nothing"
    assert_holds(rule, desk)


@pytest.mark.parametrize("rule", ENGINE_RULES, ids=[name_of(rule) for rule in ENGINE_RULES])
def test_every_module_of_the_engine_keeps_the_rule(rule: Rule) -> None:
    engine = [read_module(path, path.stem, None) for path in engine_files()]
    assert len(engine) > 50, "the engine was not read, so the rule would hold for nothing"
    assert_holds(rule, engine)


@pytest.mark.parametrize("name", FROZEN_TYPES)
def test_every_type_the_state_rule_takes_as_frozen_is_a_frozen_dataclass(name: str) -> None:
    module, _, type_name = name.rpartition(".")
    found = getattr(importlib.import_module(module), type_name)
    assert isinstance(found, type), f"{name} is not a class"
    assert dataclasses.is_dataclass(found), f"{name} is not a dataclass"
    assert found.__dataclass_params__.frozen, f"{name} is a dataclass that is not frozen"


def test_every_builder_the_state_rule_takes_is_called_here() -> None:
    assert sorted(BUILT_FROM) == sorted(BUILDERS), "a builder on the state rule's list has no sample here, or a sample has no builder"


@pytest.mark.parametrize("name", BUILDERS)
def test_every_builder_the_state_rule_takes_is_annotated_to_return_a_tuple_of_text(name: str) -> None:
    answer = typing.get_type_hints(builder(name))["return"]
    parts = typing.get_args(answer)
    assert typing.get_origin(answer) is tuple, f"{name} is annotated to return {answer}, not a tuple"
    assert str in parts, f"{name} is annotated to return {answer}, not a tuple of str"
    assert all(part is str or part is Ellipsis for part in parts), f"{name} is annotated to return {answer}, not a tuple of str"


@pytest.mark.parametrize("name", BUILDERS)
def test_every_builder_the_state_rule_takes_returns_a_tuple_of_text(name: str) -> None:
    arguments, expected = BUILT_FROM[name]
    answer = builder(name)(*arguments)
    assert type(answer) is tuple, f"{name} answered {type(answer).__name__}, not a tuple"
    assert all(type(item) is str for item in answer), f"{name} answered {answer!r}, not a tuple of str"
    assert answer == expected


def test_no_file_a_person_writes_in_the_app_holds_a_character_a_reader_cannot_see() -> None:
    files = app_source_files()
    assert len(files) > 500, "app/ was not read, so the rule would hold for nothing"
    found = []
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as problem:
            found.append(f"{path.relative_to(REPO_ROOT).as_posix()}  is not UTF-8 text  ({problem.reason})")
            continue
        found += [f"{path.relative_to(REPO_ROOT).as_posix()}:{line:d}  {what}" for line, what in unseen_characters(text)]
    assert found == [], "\n".join(found)
