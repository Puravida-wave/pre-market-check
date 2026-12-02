"""The desk's own settings: the limits a person sets, under their own name.

    python3 -m premarket set borrow.min_approval_ratio 0.85 --by "Ana Silva" --why "the room's number"
    python3 -m premarket set borrow.min_approval_ratio none --by "Ana Silva"      (unset it)
    python3 -m premarket set recheck.borrow_broker_side 10 --by "Ana Silva"

Two kinds of setting can be set here:
  borrow.min_approval_ratio  the lowest share of a borrow request a broker may approve, above 0 and up to 1.
                             config/thresholds.json, borrow. It starts unset (null): no limit, no rule.
  recheck.<route>            minutes before the system looks at that route again, a whole number from 1 to 120.
                             config/routing.json, routes.<route>.recheck_minutes.

Every write puts who set it, when (UTC) and why next to the value, in the `_source` line the file already keeps
for it: "Set by Ana Silva at 2026-11-04T07:46:10Z. Why: the room's number." The agent never runs this command: the
guard hook blocks it, because the limits belong to the desk.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from premarket import atomic, story
from premarket.approve import PLACEHOLDER_NAMES
from premarket.timeutil import iso_z

BORROW_LIMIT = "borrow.min_approval_ratio"
RECHECK = "recheck."
THRESHOLDS = "thresholds.json"
ROUTING = "routing.json"
MINUTES = (1, 120)
NAME_LIMIT = 80
WHY_LIMIT = 300
STORY_AT = "_story_at"   # beside _source in the settings file: the story time the value was set at
SOURCE_NOTE = re.compile(r"Set by (?P<by>.+?) at (?P<at>\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ)\.(?: Why: (?P<why>.*))?")


class SettingError(ValueError):
    """The setting cannot be changed. The message says why, in plain words."""


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    unit: str = ""


# The settings the app lists, in the order it shows them. Any recheck.<route> can still be set.
LISTED = (
    Setting(BORROW_LIMIT, "Lowest share of a borrow request you accept"),
    Setting(RECHECK + "borrow_broker_side", "Check a broker again after", "minutes"),
)


def read_settings_file(path):
    """The settings file as a dict. Raises SettingError when it is missing, is not JSON or is not one block of settings."""
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        raise SettingError("%s cannot be read (%s). Nothing was changed." % (path.name, problem))
    if not isinstance(document, dict):
        raise SettingError("%s must hold one block of settings. Nothing was changed." % path.name)
    return document


def holder_of(document, key):
    """(the dict that holds the value, the field name) for a setting key. Raises SettingError for a key it does not know."""
    if key == BORROW_LIMIT:
        return document.setdefault("borrow", {}), "min_approval_ratio"
    if key.startswith(RECHECK):
        route = key[len(RECHECK):]
        routes = document.get("routes") or {}
        if not isinstance(routes.get(route), dict):
            raise SettingError("There is no route called %r in config/%s. The routes are: %s." % (
                route, ROUTING, ", ".join(sorted(routes)) or "none"))
        return routes[route], "recheck_minutes"
    raise SettingError("I do not know the setting %r. The settings are %s and recheck.<route>, like %s." % (
        key, BORROW_LIMIT, LISTED[1].key))


def file_of(key):
    return THRESHOLDS if key == BORROW_LIMIT else ROUTING


def setting_of(key):
    """The label and unit of a setting. A route the app does not list gets a label made from its name."""
    listed = next((setting for setting in LISTED if setting.key == key), None)
    if listed is not None:
        return listed
    return Setting(key, "Check %s again after" % key[len(RECHECK):].replace("_", " "), "minutes")


def as_number(value):
    """A JSON number or the text of one, as a float. None when it is neither."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if number == number and abs(number) != float("inf") else None


def parse_value(key, value):
    """The value to store: a number above 0 and up to 1 (or None to unset) for the borrow limit, whole minutes otherwise."""
    if key == BORROW_LIMIT:
        if value is None or (isinstance(value, str) and value.strip().lower() == "none"):
            return None
        number = as_number(value)
        if number is None or not 0 < number <= 1:
            raise SettingError("The lowest share of a borrow request you accept must be a number above 0 and up to 1, "
                               "like 0.85. Use none to leave it unset. Nothing was changed.")
        return number
    number = as_number(value)
    if number is None or number != int(number) or not MINUTES[0] <= number <= MINUTES[1]:
        raise SettingError("Minutes must be a whole number from %d to %d. Nothing was changed." % MINUTES)
    return int(number)


def clean_text(text, what, limit, required=False):
    text = " ".join(str(text or "").split())
    if required and not text:
        raise SettingError("Say %s. Nothing was changed." % what)
    if len(text) > limit:
        raise SettingError("%s is too long: %d characters at most. Nothing was changed." % (what.capitalize(), limit))
    return text


def person(by, who="who sets it, with your own name"):
    """The name of the person making a change, or SettingError: it is theirs, in one short line, and not a placeholder."""
    name = clean_text(by, who, NAME_LIMIT, required=True)
    if name.lower() in PLACEHOLDER_NAMES:
        raise SettingError("Put your own name, not %s. Nothing was changed." % name)
    return name


def source_note(by, at, why):
    return "Set by %s at %s." % (by, at) + (" Why: %s" % why if why else "")


def read_setting(config_folder, key):
    """One setting as the app shows it: key, label, value, unit, who set it, when, why, and the file."""
    folder = Path(config_folder)
    document = read_settings_file(folder / file_of(key))
    holder, field = holder_of(document, key)
    found = SOURCE_NOTE.fullmatch(str(holder.get("_source") or ""))
    setting = setting_of(key)
    shown = {"key": key, "label": setting.label, "value": holder.get(field)}
    if setting.unit:
        shown["unit"] = setting.unit
    shown.update(set_by=found["by"] if found else "", set_at=found["at"] if found else "",
                 why=(found["why"] or "") if found else "", file="config/" + file_of(key))
    if found and holder.get(STORY_AT):
        shown["story_at"] = holder[STORY_AT]    # the time of the story, such as 07:46; set_at keeps the real UTC time
    return shown


def read_settings(config_folder):
    return [read_setting(config_folder, setting.key) for setting in LISTED]


def change_setting(config_folder, key, value, by, why="", now=None):
    """Set one setting under a person's name and return it as read_setting shows it. Raises SettingError, changing nothing."""
    path = Path(config_folder) / file_of(key)
    document = read_settings_file(path)
    holder, field = holder_of(document, key)
    new_value = parse_value(key, value)
    name, reason = person(by), clean_text(why, "the reason", WHY_LIMIT)
    holder[field] = new_value
    holder["_source"] = source_note(name, iso_z(now or datetime.now(timezone.utc)), reason)
    at = story.moment(config_folder, "setting:" + key)
    if at:
        holder[STORY_AT] = at
    else:
        holder.pop(STORY_AT, None)
    atomic.write_json(path, document)
    return read_setting(config_folder, key)


def command_set(args):
    try:
        setting = change_setting(Path(args.config).resolve().parent, args.key, args.value, args.by, args.why)
    except SettingError as problem:
        print(problem, file=sys.stderr)
        return 2
    value = "not set" if setting["value"] is None else " ".join(str(part) for part in (setting["value"], setting.get("unit")) if part)
    print("%s is now %s, set by %s at %s. Written to %s." % (
        setting["label"], value, setting["set_by"], setting["set_at"], setting["file"]))
    return 0
