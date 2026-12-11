"""The days under inputs/ and the one thing the data says of each that is not in a run: whether an answer key is there."""
from __future__ import annotations

from typing import Any

from premarket.core import story
from premarket.days.files import DayFileRefused, read_day_file
from premarket.days.names import NAME, day_info, days_in
from premarket.days.sample_days import ABOUT, is_sample

from desk.sources.files import is_a_file, look_into
from desk.sources.run import RunFiles
from desk.sources.shape import DataApp
from desk.sources.unreadable import RefusedError, unreadable_on_disk_error

KEY_KINDS = ("agent", "engine")      # the answer keys a day may have: evals/golden/<day>.<kind>.json


@unreadable_on_disk_error
class DayFiles:
    """The days of the data and the files of each."""

    def __init__(self, app: DataApp, run: RunFiles) -> None:
        self._app = app
        self._run = run

    def named(self, name: object) -> str:
        """The name of a day that exists. Refused as `bad_name` when it is not a day's name, and as `day_not_found` when there is no such
        day."""
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise RefusedError("bad_name", "A day name has only letters, digits and underscores.")
        if name not in self.names():
            raise RefusedError("day_not_found", f"There is no day called {name}.")
        return name

    def names(self) -> list[str]:
        """The days under inputs/, sorted."""
        return days_in(self._app.inputs)

    def rows(self) -> list[dict[str, Any]]:
        """One row for every day: its name, what it is about, its trading date, whether a run is on record and whether the day
        ships with the repo."""
        found = []
        for name in self.names():
            look_into(self._app.inputs / name)         # the engine shows a day's folder it cannot list as a day with no date
            info = day_info(self._app.inputs, name)
            found.append({"name": name, "about": ABOUT.get(name), "trading_date": info["trading_date"],
                          "has_run": self._run.has_run(name), "sample": is_sample(name)})
        return found

    def story_moment(self, name: str, day: str | None) -> str | None:
        """The practice story's time of one thing a person records, for a sample day only: a day the desk made itself has no story."""
        return story.moment(self._app.root / "config", name) if day is not None and is_sample(day) else None

    def file(self, day: str, path: object) -> dict[str, Any]:
        """One input file of a day as the workshop shows it: a table with line numbers, or lines of text. Refused with the word the workshop
        app uses (`bad_path`, `file_not_found`, `file_too_big`, `not_text`, or one of a day's)."""
        folder = self._app.inputs / self.named(day)
        look_into(folder)                              # the engine shows a folder it cannot list as a day with no files
        try:
            return read_day_file(folder, path)
        except DayFileRefused as refusal:
            raise RefusedError(refusal.code, str(refusal)) from refusal

    def has_answer_key(self, day: str) -> bool:
        """True when a key is there for the day. Only whether the file is there: a key is never opened."""
        golden = self._app.root / "evals" / "golden"
        return any(is_a_file(golden / (f"{day}.{kind}.json")) for kind in KEY_KINDS)
