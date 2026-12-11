"""The market clocks of a day: the report of premarket/core/clocks.py, the same code as `python3 -m premarket clocks <day>`, over the day's
inputs (the copy's, in a sandbox) and the data's config/. It compares each session in trading_hours.csv with the market's own clock and
lists every time written with no zone; it says what it could not read in its own `problems`, and only reads."""
from __future__ import annotations

from typing import Any

from premarket.core import clocks

from desk.sources.shape import DataApp
from desk.sources.unreadable import guarded

CONFIG = "config"


class ClockFiles:
    """The clocks report of a day."""

    def __init__(self, app: DataApp) -> None:
        self._app = app

    @guarded
    def report(self, day: str) -> dict[str, Any]:
        """{"markets", "unzoned", "unzoned_total", "problems"} as premarket/core/clocks.py gives them for the day."""
        return clocks.report(self._app.inputs / day, self._app.root / CONFIG)
