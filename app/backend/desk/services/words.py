"""The words the desk log has for a change the dashboard makes itself: one place, so a line reads the same whichever screen it came from.

A line is read after the name of the person who did it, so it starts with what they did. A market is said by the name the board gives it,
a limit by its label in lower case, because the label sits inside a sentence, and a number with its unit when it has one. The lines of
the changes that the workshop's own code makes (a decision, who someone is) are that code's words. A command a person starts (the checks,
the agents, the schedule, a line of the Terminal) is said here, before it begins, and a line of the Terminal again when it has ended."""
from __future__ import annotations

from types import MappingProxyType
from typing import Any

SCORED = "scored the run of %s against its answer key"
PATH_CHECKED = "checked the path of the agents for %s"
RUN_STARTED = MappingProxyType({"run": "started the agents for %s", "recheck": "started the recheck of %s"})
SCHEDULER_STARTED = "started the scheduler"
SCHEDULER_STOPPED = "stopped the scheduler"
RUN_STOPPED = MappingProxyType({"run": "stopped the agents' run of %s", "recheck": "stopped the recheck of %s"})
TYPED = "typed in the Terminal: %s"
LINE_ENDED = "ran %s in the Terminal: it ended with exit code %s after %s seconds"
LINE_STOPPED = "ran %s in the Terminal: it was stopped at its time limit of %g minutes (exit code %s)"
LINE_REFUSED = "was refused in the Terminal: %s"


def limit_set(setting: dict[str, Any]) -> str:
    """A limit that was set: its label in lower case, as the workshop app writes it, because the label sits inside a sentence, and its value
    with its unit ("20 minutes", "1 minute"). A limit put back to unset is nothing, never 0."""
    value = setting["value"]
    return "set {} to {}".format(setting["label"].lower(), "nothing" if value is None else with_unit(value, setting.get("unit")))


def with_unit(value: object, unit: str | None) -> str:
    """A number as a sentence says it: "20 minutes", and "1 minute" for one. A value with no unit is the number alone."""
    if not unit:
        return str(value)
    return "{} {}".format(value, unit[:-1] if value == 1 and unit.endswith("s") else unit)


def note_left(kind: str, subject: str) -> str:
    """A note on a market, said by the name the board gives it, or on an item or a draft, said by its id as the screens show it."""
    return "left a note on %s" % (subject if kind == "market" else f"{kind} {subject}")


def checks_run(day: str, at: str | None) -> str:
    """The checks a person ran, steps 1 to 6, at the day's own clock or with every market judged at a time of day."""
    return "ran the checks, steps 1 to 6, for {}{}".format(day, f", every market judged at {at}" if at else "")
