"""GET /pipeline: the run as a pipeline: the steps of workflow.json in their blocks, each with where it stands for the day."""
from __future__ import annotations

from types import MappingProxyType
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from desk.sources import Source

BLOCK_KEYS = ("id", "name", "steps", "message")
STEP_WORDS = ("block", "plain", "production", "dies_without")      # what workflow.json says of a step, beside the row the run gives it
STANDING = MappingProxyType({"failed": "Step %d of %d failed.", "active": "Step %d of %d is being worked on now.",
                             "waiting": "Step %d of %d waits for a person.", "out_of_date": "Step %d of %d is out of date."})
NOTHING_RAN = "Nothing has run for this day yet."


def step_rows(steps: list[dict[str, Any]], flow: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The workshop app's row for each step, with the step's words from workflow.json added: its block, what it does in plain words,
    what it needs before it runs for real, and what dies without it."""
    words = {step["n"]: step for step in flow}
    return [dict(row, **{key: words[row["n"]][key] for key in STEP_WORDS}) for row in steps]


def where_sentence(steps: list[dict[str, Any]]) -> str:
    """One sentence that says where the run stands, from the steps: the first step that failed, is at work, waits for a person or is out
    of date. When there is none, and the run has begun and is not finished, the first step that is not done, by its number and its name:
    a later step that is done does not hide an earlier one that is not. The page composes none."""
    total = len(steps)
    for step in steps:
        words = STANDING.get(step["status"])
        if words is not None:
            return words % (step["n"], total)
    if not any(step["status"] == "done" for step in steps):
        return NOTHING_RAN
    waiting = next((step for step in steps if step["status"] != "done"), None)
    if waiting is None:
        return f"All {total:d} steps are done."
    return f"Step {waiting['n']:d} of {total:d}, {waiting['name']}, has not run."


def pipeline_answer(source: Source, day: str) -> dict[str, Any]:
    """The pipeline of a day: its blocks and steps, where the run stands, what the run found in numbers, the files it read and the
    earlier runs of the day."""
    found = source.run.pipeline_parts(day)
    flow = found["workflow"]
    return {"day": day, "one_line": flow["one_line"], "blocks": [{key: block[key] for key in BLOCK_KEYS} for block in flow["blocks"]],
            "steps": step_rows(found["steps"], flow["steps"]), "where": where_sentence(found["steps"]), "totals": found["totals"],
            "files": found["files"], "history": found["history"]}
