"""What a person has set so far, for the app's "Your controls" panel (GET /api/controls).

Each part is empty until its chapter has run: the borrow limit is null until a person sets it, the answer key says it is not written
until a person writes it, and the job card's deadline and deputy are empty until they are filled in. The alert levels, the owners
table and the locked actions come from the files that hold them, so the panel can never say something the repo does not.
"""
from __future__ import annotations

from pathlib import Path

from premarket.core.atomic import read_json
from premarket.core.settings import BORROW_LIMIT, SettingError, read_setting

PRACTICE = "practice"
NO_RULE = "None: the guard alone holds it."     # what `deny` says of an action that has no deny rule in the settings

# The actions only a person may take. `hook` is the sentence the guard hook (.claude/hooks/guard.py) gives the agent when it
# tries one, and `deny` is the rule in .claude/settings.json that stops it before the hook is even asked. tests/unit/practice/test_server_people.py
# checks that every sentence is in the hook and every deny rule is in the settings, so this table cannot drift from the wall.
LOCKED = (
    {"action": "Edit the morning's files", "hook": "The morning's files are evidence as they arrived. Nobody edits them.",
     "deny": "Edit(/inputs/**)"},
    {"action": "Set a limit", "hook": "The limits belong to the desk. A person sets them with ./pm set.",
     "deny": "Bash(python3 -m premarket set *)"},
    {"action": "Approve or reject a draft", "hook": "Only a named person approves.",
     "deny": "Bash(python3 -m premarket approve *)"},
    {"action": "Confirm an explanation", "hook": "Only a named person confirms an explanation you wrote.",
     "deny": "Bash(python3 -m premarket confirm *)"},
    {"action": "Change when it runs", "hook": "When it runs is the desk's decision.",
     "deny": "Bash(python3 -m premarket schedule *)"},
    {"action": "Score its own work", "hook": "scoring a run against the answer keys is the person's test of your work.",
     "deny": "Bash(python3 -m premarket score *)"},
    {"action": "Acknowledge an alert", "hook": "Acknowledging an alert belongs to a person.",
     "deny": NO_RULE},
)


def locked_deny_rules():
    """The deny rules of .claude/settings.json that hold the locked actions, in the table's order: an action the guard alone holds
    has none."""
    return [entry["deny"] for entry in LOCKED if entry["deny"] != NO_RULE]


def alert_levels_of(config_folder):
    """The alert levels that block, from config/thresholds.json. Empty when the file cannot be read."""
    thresholds = read_json(Path(config_folder) / "thresholds.json")
    levels = ((thresholds or {}).get("alerts") or {}).get("red_levels") if isinstance(thresholds, dict) else None
    return [level for level in levels or [] if isinstance(level, str)]


def owners_of(config_folder):
    """[{route, owner}]: every route of config/routing.json with its owner, in the table's order. Empty when the file cannot be read."""
    routes = (read_json(Path(config_folder) / "routing.json") or {}).get("routes")
    return [{"route": route, "owner": entry["owner"]} for route, entry in routes.items()
            if isinstance(entry, dict) and isinstance(entry.get("owner"), str)] if isinstance(routes, dict) else []


def job_card_of(card):
    """The job card's words as the desk reads them, each as one line of text, empty when the card says nothing: the owner, the deputy,
    when it is ready by, what happens if it is late and where it is delivered."""
    card = card if isinstance(card, dict) else {}
    job = card.get("job") if isinstance(card.get("job"), dict) else {}
    return {"owner": str(card.get("owner") or ""), "deputy": str(card.get("deputy_owner") or ""),
            "ready_by": str(job.get("ready_by") or ""), "if_late": str(job.get("if_late") or ""),
            "delivered_to": str(job.get("delivered_to") or "")}


def controls_view(root):
    """What GET /api/controls answers: {alert_levels, borrow_limit, locked_actions, owners, answer_key, job_card}."""
    root = Path(root)
    config = root / "config"
    try:
        limit = read_setting(config, BORROW_LIMIT)
    except SettingError:
        limit = None
    borrow = None
    if limit is not None and limit["value"] is not None:
        borrow = {"value": limit["value"], "set_by": limit["set_by"], "set_at": limit.get("story_at") or limit["set_at"],
                  "recorded_at": limit["set_at"]}
    key = read_json(root / "evals" / "golden" / ("%s.agent.json" % PRACTICE))
    written = (key or {}).get("_written") if isinstance(key, dict) else None
    card = job_card_of(read_json(root / "agent.json"))
    return {
        "alert_levels": alert_levels_of(config),
        "borrow_limit": borrow,
        "locked_actions": [dict(entry) for entry in LOCKED],
        "owners": owners_of(config),
        "answer_key": {"written": isinstance(key, dict), "by": str(written.get("by") or "") if isinstance(written, dict) else ""},
        "job_card": {"ready_by": card["ready_by"], "owner": card["owner"], "deputy": card["deputy"]},
    }
