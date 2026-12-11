"""The fixtures of the attacks (the gate `attacks`): the App under attack over a copy of the repo of the test's own, in each mode, so each
rule is run in the sandbox and on the record. Each attack is refused, and writes nothing: no record, no line of the desk log beyond what
the contract says, no file outside the copy."""
from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from attacking_support import Attacked, desk_under_attack

from desk.settings import REAL, SANDBOX


@pytest.fixture(params=[SANDBOX, REAL])
def desk(request: pytest.FixtureRequest, own_repo: Path, tmp_path: Path) -> Iterator[Attacked]:
    """The App under attack in the sandbox, then on the record."""
    with desk_under_attack(own_repo, request.param, tmp_path) as attacked:
        yield attacked


@pytest.fixture
def sandbox_desk(own_repo: Path, tmp_path: Path) -> Iterator[Attacked]:
    """The App under attack in the sandbox: what it writes goes to its own copy, and the repo it was started from is never written."""
    with desk_under_attack(own_repo, SANDBOX, tmp_path) as attacked:
        yield attacked


@pytest.fixture
def real_desk(own_repo: Path, tmp_path: Path) -> Iterator[Attacked]:
    """The App under attack on the record: what a person decides goes on the repo's own files."""
    with desk_under_attack(own_repo, REAL, tmp_path) as attacked:
        yield attacked
