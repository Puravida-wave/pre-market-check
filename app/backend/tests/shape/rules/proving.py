"""What proves a rule both ways: a sample that keeps it, one that breaks it and the line where it is found, and the samples the proofs
share."""
from __future__ import annotations

from typing import NamedTuple

from shape.rules.reading import Rule

LAYER_NAMES = ("view", "seam", "action", "http", "schema", "command", "app")
VIEW, SEAM, ACTION, HTTP, SCHEMA, COMMAND, APP = ({"layer": name} for name in LAYER_NAMES)


class Proof(NamedTuple):
    """A sample that keeps the rule and one that breaks it at `line`, each read as a module of `where` (its layer, name or path)."""

    rule: Rule
    kept: str
    broken: str
    line: int
    where: dict[str, str] = {}  # noqa: RUF012 - a NamedTuple's default, never changed: every proof gives its own or none
    broken_where: dict[str, str] | None = None   # when the broken sample is of another layer than the kept one


THE_POLLER, SUPPORT, A_TEST_FILE = (
    {"path": path} for path in ("tests/server_support.py", "tests/support.py", "app/backend/tests/test_sample.py"))
