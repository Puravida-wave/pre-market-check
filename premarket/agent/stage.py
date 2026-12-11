"""The switch for the agent stage, and the one file that says how the stage went: runs/<day>/agent_status.json.

The morning has two halves. Code runs every check and writes the findings of the checks. Then the agent looks into what the
checks flagged. The agent half can be off, or fail, and the first half never depends on it: the checks' findings go out
either way, marked "not looked into yet" by whatever shows them.

The switch is config/flags.json:

    {"agent_enabled": true}

A person sets it to false to turn the agent stage off, and back to true to turn it on. The agent cannot change it: config/ is
the desk's, in the deny rules and in the guard hook. The switch fails closed: the stage runs only when the file is there, can be read, and
says `"agent_enabled": true`, spelled exactly so. A file that is missing, cannot be read, lacks the key (a misspelt key is a missing key) or
holds anything but true or false keeps the stage off, and the sentence says what to write: a switch nobody can read must not be taken as
"on". `lab workshop` installs the file, and `./pm ready` says whether the stage is on.

The status file has exactly this shape, and the app's board reads exactly this:

    {"state": "ran" | "off" | "unavailable" | "over_budget" | "not_started", "reason": "<one plain sentence>", "at": "<UTC>"}

and, only when the notes are the saved run's (premarket/review/saved.py), one more key: "saved": true. The app labels those notes a saved run,
not the person's own agents. A status without the key is the person's own.

    ran           the agent finished and wrote its findings
    off           a person switched the agent stage off, so it did not start
    unavailable   Claude Code could not do the work: not installed, signed out, an error, or stopped by a person
    over_budget   it reached its turns, its spending limit or its time, and was cut off
    not_started   it was asked for and has not finished: it is starting, or it could not start (the reason says which)
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from premarket.core.atomic import read_json, write_text
from premarket.core.timeutil import iso_z

FLAGS = "config/flags.json"
SWITCH = "agent_enabled"
STATUS_FILE = "agent_status.json"
RAN, OFF, UNAVAILABLE, OVER_BUDGET, NOT_STARTED = "ran", "off", "unavailable", "over_budget", "not_started"
STATES = (RAN, OFF, UNAVAILABLE, OVER_BUDGET, NOT_STARTED)

WRITE = 'A person turns it on by writing {"%s": true} in it, spelled exactly so.' % SWITCH
SWITCHED_OFF = ("The agent stage is switched off in %s, so nothing has been looked into yet. The findings of the checks are "
                "still there." % FLAGS)
MISSING = ("%s is missing, so the agent stage stays off until a person puts it back. %s The findings of the checks are still there."
           % (FLAGS, WRITE))
UNREADABLE = ("%s cannot be read, so the agent stage stays off until a person fixes it. %s The findings of the checks are still "
              "there." % (FLAGS, WRITE))
NO_KEY = ("%s has no %s setting, so the agent stage stays off until a person adds it. %s The findings of the checks are still there."
          % (FLAGS, SWITCH, WRITE))
NOT_TRUE_OR_FALSE = ("%s must say true or false for %s, so the agent stage stays off until a person fixes it. %s The findings of "
                     "the checks are still there." % (FLAGS, SWITCH, WRITE))
STARTING = "The agent is starting, so nothing has been looked into yet."
FINISHED = "The agent finished and wrote its findings."


def switched_off(root):
    """The sentence for why the agent stage must not start, or None when it may: the file is there, can be read and says `agent_enabled`
    is true. Anything else keeps the stage off, and the sentence says what is wrong and what to write."""
    path = Path(root) / FLAGS
    if not path.exists():
        return MISSING
    flags = read_json(path)
    if not isinstance(flags, dict):
        return UNREADABLE
    if SWITCH not in flags:
        return NO_KEY
    value = flags[SWITCH]
    if value is True:
        return None
    return SWITCHED_OFF if value is False else NOT_TRUE_OR_FALSE


def stay_off(root, day, runs=None):
    """The sentence for why the agent stage must not start (see switched_off), or None. When it must not, the day's status says
    `off`, so whatever shows the day says the checks' findings are not looked into yet. Every runner asks this before it starts."""
    reason = switched_off(root)
    if reason is not None:
        write_status(root, day, OFF, reason, runs=runs)
    return reason


def status_path(root, day, runs=None):
    """runs/<day>/agent_status.json: in the runs folder given, else in root's own runs/."""
    return Path(runs if runs is not None else Path(root) / "runs") / day / STATUS_FILE


def write_status(root, day, state, reason, now=None, runs=None, saved=False):
    """Write runs/<day>/agent_status.json. Returns the document. Raises ValueError for a state that is not one of STATES.
    saved=True adds `"saved": true`: the notes came from the saved run."""
    if state not in STATES:
        raise ValueError("%r is not an agent state. The states are %s." % (state, ", ".join(STATES)))
    document = {"state": state, "reason": str(reason).strip(), "at": iso_z(now or datetime.now(timezone.utc))}
    if saved:
        document["saved"] = True
    path = status_path(root, day, runs)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text(path, json.dumps(document, indent=2, ensure_ascii=False) + "\n")
    return document


def read_status(root, day, runs=None):
    """The status as written, or None when there is none or it is not the shape above."""
    document = read_json(status_path(root, day, runs))
    ok = (isinstance(document, dict) and document.get("state") in STATES and isinstance(document.get("reason"), str)
          and isinstance(document.get("at"), str))
    return dict({key: document[key] for key in ("state", "reason", "at")}, **({"saved": True} if document.get("saved") is True else {})) if ok else None
