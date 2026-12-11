"""Findings written under other settings: what the engine kept, how to judge the day again under it, and what moved, in words.

The engine's evidence sheet carries a fingerprint of the settings its rules read (premarket/pipeline/runner.py settings_fingerprint) and, next
to it, the settings themselves (`settings`: {"borrow.min_approval_ratio": 0.85, ...}). Each time the evidence is written, the settings
behind its fingerprint are kept in runs/<day>/evidence/settings/<fingerprint>.json. The agent copies a fingerprint into findings.json
(`settings_fingerprint`), but that is only its claim: the guard hook lets the agent write nothing under runs/<day>/evidence/ or history/,
so what is kept is the engine's. The cite check believes a claim only when the engine kept the settings it names, those settings give the
same fingerprint back, and they were the settings the engine was judging the day under when findings.json was last written (`in_force`).
The engine records each time it begins to judge the day under a set of settings: the kept file the first time, and a small file under
back/ each time it comes back to them from others. Findings written after the settings moved, with an older fingerprint on them, are held
to today's day, so a failure cannot be called out of date. The saved run is believed on its own bytes (`is_the_saved_run`): code copies
it in, whenever it is loaded, and the settings it ships with are kept apart, under saved/, because the engine never judged the day under
them. The check then judges the day again under the settings (`earlier` in premarket/review/verify.py), and a finding is out of date only where
the engine's own state or owner for one of its items differs between that day and today's.

The settings themselves are the limits in config/thresholds.json (the rules read nothing else that moves a state). Who the people are and the
job card are not in them, so saving who you are never makes findings out of date. Nothing here decides a state: it keeps, rebuilds and names.
"""
from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

from premarket.core.atomic import parse_json, read_json, write_text

FOLDER = ("evidence", "settings")
BACK = "back"       # under FOLDER: one small file each time the engine came back to settings it had kept before
SAVED = "saved"     # under FOLDER: the settings a saved run ships with, kept when it is loaded

# The limits, as a trader names them. A key that is not here is named from its own words (words_for), never shown as a key.
WORDS = {
    "borrow.min_approval_ratio": "the borrow limit",
    "close_price.tolerance_bps": "the close price tolerance",
    "close_price.missing_sentinels": "the list of close prices that mean missing",
    "positions.break_tolerance_shares": "the position break tolerance",
    "alerts.red_levels": "the list of alert levels that count as red",
    "tyburn.max_age_seconds": "the oldest a Tyburn reading may be",
    "connectivity.expected_lead_minutes": "how early connections are expected",
    "connectivity.degraded_below": "the share of connections below which a feed is degraded",
    "alpha_strength.max_abs_change": "the biggest allowed change in alpha strength",
    "alpha_status.ok_statuses": "the list of alpha statuses that are fine",
    "alpha_status.unreadable_statuses": "the list of alpha statuses that cannot be read",
    "alpha_status.full_strength": "the full alpha strength",
    "forecast.env": "the forecast environment",
}


def words_for(name):
    """A setting named the way the desk names it: 'borrow.min_approval_ratio' is 'the borrow limit'. No key is ever shown."""
    if name in WORDS:
        return WORDS[name]
    section, _, field = name.partition(".")
    if section == "ric_suffix_to_exchange" and field:
        return "the exchange for the %s suffix" % field
    return "the " + " ".join(part for part in (section + " " + field).replace("_", " ").replace(".", " ").split())


def settings_values(config):
    """{"section.key": value} for every setting the rules read: the same values the fingerprint covers, and not the notes about them."""
    found = {}
    for section, body in (config or {}).items():
        if section.startswith("_"):
            continue
        if isinstance(body, dict):
            found.update(("%s.%s" % (section, key), value) for key, value in body.items() if not key.startswith("_"))
        else:
            found[section] = body
    return found


def keep_settings(evidence, folder):
    """Keep the settings behind this evidence's fingerprint, and when the engine began to judge the day under them: the first time,
    runs/<day>/evidence/settings/<fingerprint>.json is written; each later time it comes back to them from other settings, a small
    file under back/. Returns the path of the settings, or None."""
    fingerprint, values = evidence.get("settings_fingerprint"), evidence.get("settings")
    if not isinstance(fingerprint, str) or not isinstance(values, dict):
        return None
    base = Path(folder).joinpath(*FOLDER)
    path = base / ("%s.json" % fingerprint)
    if not path.is_file():
        write_values(path, fingerprint, values)
    elif in_force(folder) != fingerprint:
        back = base / BACK
        back.mkdir(parents=True, exist_ok=True)
        write_text(back / ("%04d-%s.json" % (len(list(back.glob("*.json"))) + 1, fingerprint)),
                   json.dumps({"settings_fingerprint": fingerprint}) + "\n")
    return path


def write_values(path, fingerprint, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text(path, json.dumps({"settings_fingerprint": fingerprint, "settings": values}, indent=2, ensure_ascii=False) + "\n")


def in_force(folder, when=None):
    """The fingerprint of the settings the engine was judging the day under just before `when` (nanoseconds, as the file system times
    a file), or now. None when that cannot be told: the engine had not judged the day yet, or it began under two sets at one instant,
    or at that very instant. The times are those of the files the engine wrote, which the agents cannot write."""
    base = Path(folder).joinpath(*FOLDER)
    try:
        began = [(path.stat().st_mtime_ns, path.stem) for path in base.glob("*.json")]
        began += [(path.stat().st_mtime_ns, path.stem.partition("-")[2]) for path in (base / BACK).glob("*.json")]
    except OSError:
        return None
    if when is not None:
        if any(at == when for at, _ in began):
            return None
        began = [(at, fingerprint) for at, fingerprint in began if at < when]
    newest = {fingerprint for at, fingerprint in began if at == max(began)[0]} if began else set()
    return newest.pop() if len(newest) == 1 else None


def read_settings(folder, fingerprint):
    """The settings kept for a fingerprint, the engine's or a saved run's, or None when none were kept (an old run, or a fingerprint
    from elsewhere)."""
    if not isinstance(fingerprint, str) or not fingerprint.isalnum():
        return None
    base = Path(folder).joinpath(*FOLDER)
    for path in (base / ("%s.json" % fingerprint), base / SAVED / ("%s.json" % fingerprint)):
        document = read_json(path)
        if isinstance(document, dict) and isinstance(document.get("settings"), dict):
            return document["settings"]
    return None


EXAMPLE_SETTINGS = "settings.json"      # beside a saved run: docs/example-runs/<day>/settings.json


def example_settings(example_folder):
    """The settings a saved run was written under ({"section.key": value}), from the file beside it, or None when it ships none."""
    document = read_json(Path(example_folder) / EXAMPLE_SETTINGS)
    values = document.get("settings") if isinstance(document, dict) else None
    return values if isinstance(values, dict) else None


def keep_example_settings(example_folder, run_folder):
    """Record the settings a saved run was written under, for the day it is loaded into: docs/example-runs/<day>/settings.json becomes
    runs/<day>/evidence/settings/saved/<fingerprint>.json. The engine did not judge the day under them, so they are kept apart from the
    ones it did. The fingerprint is worked out from the file, never copied from a constant. Returns it, or None when the example ships
    no settings."""
    values = example_settings(example_folder)
    if values is None:
        return None
    fingerprint = fingerprint_of(values)
    path = Path(run_folder).joinpath(*FOLDER) / SAVED / ("%s.json" % fingerprint)
    if not path.is_file():
        write_values(path, fingerprint, values)
    return fingerprint


def is_the_saved_run(example_folder, findings, fingerprint):
    """True when `findings` (bytes) is the saved run's own findings.json, byte for byte, and the fingerprint is the one its shipped
    settings give. The agents can read and write nothing under docs/example-runs/, so findings that are these bytes were written under
    those settings whenever they were copied in."""
    try:
        shipped = (Path(example_folder) / "findings.json").read_bytes()
    except OSError:
        return False
    values = example_settings(example_folder)
    return values is not None and shipped == findings and fingerprint_of(values) == fingerprint


def fingerprint_of(values):
    """The fingerprint of a set of settings ({"section.key": value}), the way the engine makes it."""
    from premarket.pipeline.runner import settings_fingerprint
    return settings_fingerprint(nested(values))


def nested(values):
    """{"section.key": value} as the nested document the engine reads: {"section": {"key": value}}."""
    document = {}
    for name, value in values.items():
        section, dot, field = name.partition(".")
        if dot:
            document.setdefault(section, {})[field] = value
        else:
            document[section] = value
    return document


def config_under(values, config_path):
    """(a thresholds file, the folder to remove afterwards): a temporary copy of the config folder whose limits are exactly `values`.

    The notes (keys that start with an underscore) stay as they are; every limit is put to the value kept, and a limit the kept settings
    do not have is left out."""
    scratch = Path(tempfile.mkdtemp(prefix="premarket_earlier_"))
    try:
        target = scratch / "config"
        shutil.copytree(str(Path(config_path).parent), str(target))
        thresholds = target / Path(config_path).name
        document = parse_json(thresholds.read_text(encoding="utf-8"))
        wanted = nested(values)
        for section in [name for name in document if not name.startswith("_")]:
            if section not in wanted:
                del document[section]
            elif isinstance(document[section], dict) and isinstance(wanted[section], dict):
                notes = {key: value for key, value in document[section].items() if key.startswith("_")}
                document[section] = dict(wanted[section], **notes)
            else:
                document[section] = wanted[section]
        for section, body in wanted.items():
            document.setdefault(section, body)
        thresholds.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
        return str(thresholds), scratch
    except Exception:
        shutil.rmtree(str(scratch), True)
        raise


class Earlier:
    """The day as the engine judged it under the settings the findings were written under, and what moved since, in words."""

    def __init__(self, evidence, moved):
        self.evidence = evidence
        self.items = {item["item_id"]: item for check in evidence["checks"] for item in check["items"]}
        self.moved = list(moved)


def shown(value):
    """A setting as a person reads it: `not set` for none, a list as its words, a number as written."""
    if value is None:
        return "not set"
    if isinstance(value, (list, tuple)):
        return ", ".join(str(item) for item in value) or "empty"
    return str(value).lower() if isinstance(value, bool) else str(value)


def changes(before, now):
    """One sentence for each setting that differs between two sets of settings: 'the borrow limit was not set and is now 0.85'.

    before is None when the old settings are not on record: then there is nothing to say, and the caller says so."""
    if not isinstance(before, dict) or not isinstance(now, dict):
        return []
    found = []
    for name in sorted(set(before) | set(now)):
        if before.get(name) != now.get(name):
            was, is_now = shown(before.get(name)), shown(now.get(name))
            found.append("%s was %s and %s" % (words_for(name), was, "is not set now" if is_now == "not set" else "is now " + is_now))
    return found
