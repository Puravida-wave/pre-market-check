"""The desk's own files: the limits, what blocks a market, the owners, the roles and people, the switch for the agents, the limits of a
run, the job card and the schedule. Each is read by the code the engine and the workshop app use, and a file that cannot be used is
said in one sentence."""
from __future__ import annotations

import json
from typing import Any

from premarket.agent.run import RunConfigError, read_run_config
from premarket.agent.stage import switched_off
from premarket.core import people
from premarket.core.controls import LOCKED, alert_levels_of, job_card_of, owners_of
from premarket.core.names import name_problem
from premarket.core.settings import SettingError, read_settings
from premarket.review import board
from premarket.schedule import schedule
from premarket.skills.adoption import read_card

from desk.sources.files import amount_text, is_a_file, modified_at, read_object
from desk.sources.logs import scheduler_tail
from desk.sources.shape import DataApp
from desk.sources.unreadable import UnreadableError, unreadable_on_disk_error

THRESHOLDS = "thresholds.json"
ROUTING = "routing.json"
HANDOVER = "runs/handover.md"          # what Engineering takes over from: written by the desk, never by the dashboard


@unreadable_on_disk_error
class ConfigFiles:
    """What the files in config/ and the job card say, one question each. A part that cannot be read raises UnreadableError."""

    def __init__(self, app: DataApp) -> None:
        self._app = app
        self._config = app.root / "config"

    def limits(self) -> list[dict[str, Any]]:
        """The limits the desk owns, each with who set it and when, as `./pm set` keeps them."""
        try:
            return read_settings(self._config)
        except SettingError as problem:
            raise UnreadableError(str(problem)) from problem

    def alert_levels(self) -> list[str]:
        """The alert levels that block, from config/thresholds.json."""
        if read_object(self._config / THRESHOLDS) is None:
            raise UnreadableError(f"config/{THRESHOLDS} is not there, so the alert levels are not shown.")
        return alert_levels_of(self._config)

    def blocking(self) -> dict[str, Any]:
        """What stops a market, as the board reads config/blocking.json."""
        try:
            return board.read_blocking(self._config)
        except board.BoardError as problem:
            raise UnreadableError(str(problem)) from problem

    def market_name(self, mic: str) -> str:
        """The name the board gives a market: the one the desk's list holds for it, or for the line it counts as. A market the list does not
        name is its code, as the board says it. A list that cannot be read is UnreadableError."""
        for entry in self.blocking()["markets"]:
            if mic == entry["mic"] or mic in entry["also"]:
                return entry["name"]
        return mic

    def owners(self) -> list[dict[str, str]]:
        """Who gets what: every route of the routing table with its owner."""
        if not isinstance((read_object(self._config / ROUTING) or {}).get("routes"), dict):
            raise UnreadableError(f"config/{ROUTING} is not there or has no routes, so the owners are not shown.")
        return owners_of(self._config)

    def owner_names(self) -> list[str]:
        """The distinct owners of the routing table, in the order it lists them."""
        return list(dict.fromkeys(row["owner"] for row in self.owners()))

    def desk(self) -> dict[str, Any]:
        """The roles and the people, as the desk shows them."""
        try:
            return people.desk_view(self._config)
        except people.DeskError as problem:
            raise UnreadableError(str(problem)) from problem

    def refused_names(self) -> str | None:
        """The sentence that names the saved people whose name the name rule refuses, or None when there are none. Such a person is on
        the desk's list and cannot decide: nobody is locked out without a word. A people file that cannot be read is UnreadableError."""
        try:
            saved = [entry["name"] for entry in people.read_people(self._config)]
        except people.DeskError as problem:
            raise UnreadableError(str(problem)) from problem
        refused = [json.dumps(name) for name in saved if name_problem(name)]
        if not refused:
            return None
        return ("These people are saved under a name with a character that cannot be seen, or one that is too long, so they cannot decide: "
                "{}. Each says who they are again, under a name the rule allows.".format(", ".join(refused)))

    def locked_actions(self) -> list[dict[str, str]]:
        """What the agents can never do, each with the guard's sentence and the deny rule that hold it."""
        return [dict(entry) for entry in LOCKED]

    def agent_stage(self) -> dict[str, Any]:
        """Whether the agent stage may start, and if not the sentence that says why."""
        reason = switched_off(self._app.root)
        return {"enabled": reason is None, "reason": reason}

    def run_limits(self) -> dict[str, Any]:
        """The limits of a run of the agents: the model, the turns, the minutes and the cost, as the runner reads the job card."""
        try:
            return read_run_config(self._app.root)
        except RunConfigError as problem:
            raise UnreadableError(str(problem)) from problem

    def run_limits_shown(self) -> dict[str, Any]:
        """The limits a run of the agents is held to, as a person reads them: the model, the turns, the minutes, and the cost as text."""
        limits = self.run_limits()
        return {"model": limits["model"], "max_turns": limits["max_turns"], "max_minutes": limits["max_minutes"],
                "max_budget_usd": amount_text(limits["max_budget_usd"])}

    def job_card(self) -> dict[str, str]:
        """The job card's owner, deputy, deadline, what happens if it is late and where it is delivered."""
        card, note = read_card(self._app.root)
        if note:
            raise UnreadableError(note)
        return job_card_of(card)

    def schedule(self, last: int = schedule.LAST_RUNS) -> dict[str, Any]:
        """When the system runs by itself: the jobs, the next runs and the `last` runs on record. Says when it is only the example."""
        try:
            config = schedule.load_config(self._app.root)
        except schedule.ConfigError as problem:
            raise UnreadableError(" ".join(problem.problems)) from problem
        # a log that cannot be read is UnreadableError, never "no runs"
        tail = scheduler_tail(self._app.root)
        shown = schedule.schedule_view(config, schedule.runs_among([record for _, record in tail.lines], last))
        shown.pop("day", None)
        return shown

    def handover(self) -> dict[str, Any]:
        """Whether the handover for Engineering is written, when it was last written, and where it is."""
        path = self._app.runs / "handover.md"
        written = is_a_file(path) and not path.is_symlink()
        return {"written": written, "at": modified_at(path) if written else None, "path": HANDOVER}
