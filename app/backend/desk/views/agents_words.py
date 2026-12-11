"""The words of GET /agents: the one sentence that says who is working or who worked and how many calls the guard saw and refused, and
what it says when that cannot be told. The server writes it, and the page shows it whole."""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType

from premarket.core.textutil import plural

NOTHING_RAN = "Nothing has run the agents for this day yet."
NOUN = MappingProxyType({"run": "The run", "recheck": "The recheck"})
HOW_IT_ENDED = MappingProxyType({"done": "is done", "stopped": "was stopped", "failed": "failed", None: "has ended"})
GUARD_LOG_UNREADABLE = "the guard's log cannot be read"
NO_START = "the run's start is not on record"


@dataclass(frozen=True)
class Fleet:
    """What the guard's log says of a run: whether the Chief made a call, how many of the `of` helpers did, and how many calls the agents
    made in all and how many of them the guard refused."""

    lead: bool
    helpers: int
    of: int
    calls: int
    refused: int


def who_phrase(fleet: Fleet) -> str:
    """Who made the calls, as a phrase with no capital: "the Chief", "the Chief and 3 of the 4 helpers", "all 4 helpers". Empty when nobody
    did."""
    if not fleet.helpers:
        return "the Chief" if fleet.lead else ""
    helpers = f"all {fleet.of:d} helpers" if fleet.helpers == fleet.of else f"{fleet.helpers:d} of the {fleet.of:d} helpers"
    return f"the Chief and {helpers}" if fleet.lead else helpers


def refused_phrase(refused: int) -> str:
    """"none refused by the guard" or "2 refused by the guard"."""
    return "%s refused by the guard" % (refused or "none")


def sentence_of(mode: str, working: bool, outcome: str | None, fleet: Fleet | None, why: str) -> str:
    """The sentence of a run of the agents (`mode` "run") or a recheck: while it `working`, who is working and the calls so far; when it
    ended (`outcome` done, stopped, failed, or None when the record does not say), how it ended, who worked and how many calls. `fleet` is
    None when the calls cannot be told, and `why` says so, in words that follow "but"."""
    noun = NOUN[mode]
    start = f"{noun} has started" if working else f"{noun} {HOW_IT_ENDED[outcome]}"
    if fleet is None:
        return "{}, but {}, so who {} is not known.".format(start, why, "is working" if working else "worked")
    if not fleet.calls:
        return "{}: no agent {} a call{}.".format(start, "has made" if working else "made", " yet" if working else "")
    who, calls, refused = who_phrase(fleet), plural(fleet.calls, "call"), refused_phrase(fleet.refused)
    if working:
        verb = "is" if fleet.helpers + fleet.lead == 1 else "are"
        return f"{who[0].upper() + who[1:]} {verb} working: {calls} so far, {refused}."
    return f"{start}: {who} worked, {calls}, {refused}."
