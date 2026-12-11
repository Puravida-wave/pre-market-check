"""A launch's settings: a new token each launch that repr never shows, a mode that is sandbox or real, a port that is one."""
from __future__ import annotations

from pathlib import Path

import pytest

from desk.settings import REAL, SANDBOX, Settings


def test_every_launch_has_a_token_of_its_own_and_repr_never_shows_it(tmp_path: Path) -> None:
    first, second = Settings(root=tmp_path, mode=SANDBOX, port=8811), Settings(root=tmp_path, mode=SANDBOX, port=8811)
    assert first.token != second.token
    assert len(first.token) >= 40
    assert first.token not in repr(first)
    assert first.token not in str(first)


@pytest.mark.parametrize("mode", ["", "Sandbox", "live", "real "])
def test_the_mode_is_sandbox_or_real(tmp_path: Path, mode: str) -> None:
    with pytest.raises(ValueError, match="sandbox or real"):
        Settings(root=tmp_path, mode=mode, port=8811)
    assert Settings(root=tmp_path, mode=REAL, port=8811).mode == REAL


@pytest.mark.parametrize("port", [0, -1, 65536, True, 8811.0, "8811"])
def test_the_port_is_a_whole_number_from_1_to_65535(tmp_path: Path, port: object) -> None:
    with pytest.raises(ValueError, match="port"):
        Settings(root=tmp_path, mode=SANDBOX, port=port)


def test_a_token_is_never_empty(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="token"):
        Settings(root=tmp_path, mode=SANDBOX, port=8811, token="")
