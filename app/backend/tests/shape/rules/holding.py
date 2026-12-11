"""The checks of the tests that hold a rule: over real modules, where a failure names every offender by file, line and sentence, and over
a sample, where the rule must find the line that breaks it or find nothing."""
from __future__ import annotations

from shape.rules.exceptions import offences
from shape.rules.reading import Module, Rule, module_of


def assert_holds(rule: Rule, modules: list[Module]) -> None:
    """The rule finds nothing in these modules; the failure lists every offender, one a line."""
    found = offences(rule, modules)
    assert not found, f"{len(found):d} offender{'' if len(found) == 1 else 's'}:\n" + "\n".join(found)


def assert_found_at(rule: Rule, source: str, line: int, **where: str) -> None:
    """The rule finds the sample broken, first at this line."""
    found = rule.find(module_of(source, **where))
    assert found, f"the rule found nothing in the broken sample:\n{source}"
    assert found[0][0] == line, found


def assert_kept(rule: Rule, source: str, **where: str) -> None:
    """The rule finds nothing in the sample."""
    assert rule.find(module_of(source, **where)) == [], source
