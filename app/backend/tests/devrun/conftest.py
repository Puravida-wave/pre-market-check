"""The fixture the tests of the launcher (desk_dev) share: its sessions, stopped when the test ends."""
from __future__ import annotations

from collections.abc import Iterator

import pytest
from dev_support import Sessions, sessions_of_a_test


@pytest.fixture
def sessions() -> Iterator[Sessions]:
    """The launcher's sessions of one test. Each one still running when the test ends is stopped, so no stand-in outlives its test."""
    yield from sessions_of_a_test()
