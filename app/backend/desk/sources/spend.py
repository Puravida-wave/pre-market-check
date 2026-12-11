"""What the agents have cost: the runs on record (runs/agent.log.jsonl), the budget of one run, and the usage verdict the command
`python3 -m premarket usage` gives. A cost nobody recorded is null: it is never counted as nothing."""
from __future__ import annotations

from typing import Any

from premarket.agent import run as agent_run
from premarket.agent.run import dollars
from premarket.skills.adoption import usage_facts

from desk.sources.files import Tail, amount_text, number_of
from desk.sources.logs import LogFiles, runs_of
from desk.sources.shape import DataApp
from desk.sources.unreadable import UnreadableError, unreadable_on_disk_error


def last_run(record: dict[str, Any]) -> dict[str, Any]:
    """The last run on record as the page says it: when it started, what it cost, the turns, the minutes and how it ended."""
    seconds = number_of(record.get("duration_s"))
    return {"at": record.get("started_at"), "cost_usd": amount_text(record.get("cost_usd")), "turns": number_of(record.get("turns")),
            "minutes": None if seconds is None else round(seconds / 60.0, 1), "outcome": record.get("outcome")}


def usage_of(app: DataApp, unknown: int, damaged: Tail) -> dict[str, str]:
    """The usage verdict, as the command gives it: its state is the words before the colon, and its sentence is the whole verdict with a
    capital and a full stop. Runs with no cost on record are counted after it, and the lines of the agents' log that cannot be read as a
    run, which are in no count and no total (`damaged`, the log whole)."""
    verdict = usage_facts(app.root)["verdict"]
    sentence = f"{verdict[:1].upper()}{verdict[1:]}."
    if unknown:
        one = unknown == 1
        sentence += f" {unknown:d} run{' has' if one else 's have'} no cost on record, so the total leaves {'it' if one else 'them'} out."
    if damaged.damaged:
        one = damaged.damaged == 1
        sentence += (f" {damaged.damaged:d} line{'' if one else 's'} of {damaged.name} could not be read as a run, so "
                     f"{'it is' if one else 'they are'} not counted.")
    return {"state": verdict.split(":")[0], "sentence": sentence}


@unreadable_on_disk_error
class SpendFiles:
    """What the runs of the agents have cost, from the log of their runs and the job card."""

    def __init__(self, app: DataApp, logs: LogFiles) -> None:
        self._app = app
        self._logs = logs

    def spend(self) -> dict[str, Any]:
        """{"budget_per_run_usd", "runs", "last", "total_usd", "usage"}. UnreadableError when the job card or the log cannot be read."""
        try:
            budget = agent_run.read_run_config(self._app.root)["max_budget_usd"]
        except agent_run.RunConfigError as problem:
            raise UnreadableError(str(problem)) from problem
        tail = self._logs.agent_tail()
        records = runs_of(tail)
        costs: list[float | None] = [number_of(record.get("cost_usd")) for record in records]
        known = [cost for cost in costs if cost is not None]
        return {"budget_per_run_usd": dollars(budget), "runs": len(records), "last": last_run(records[-1]) if records else None,
                "total_usd": dollars(sum(known)) if known else None, "usage": usage_of(self._app, len(costs) - len(known), tail)}
