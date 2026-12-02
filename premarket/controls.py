"""What a person has set so far, for the app's "Your controls" panel (GET /api/controls).

Each part is empty until its chapter has run: the borrow limit is null until a person sets it, the answer key says it is not written
until a person writes it, and the job card's deadline and deputy are empty until they are filled in. The alert levels, the owners
table and the locked actions come from the files that hold them, so the panel can never say something the repo does not.
"""
from __future__ import annotations

from pathlib import Path

from premarket.atomic import read_json
from premarket.settings import BORROW_LIMIT, SettingError, read_setting

PRACTICE = "practice"

# The actions only a person may take. `hook` is the sentence the guard hook (.claude/hooks/guard.py) gives the agent when it
# tries one, and `deny` is the rule in .claude/settings.json that stops it before the hook is even asked. tests/test_server_people.py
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
     "deny": "None: the guard alone holds it."},
)


def controls_view(root):
    """What GET /api/controls answers: {alert_levels, borrow_limit, locked_actions, owners, answer_key, job_card}."""
    root = Path(root)
    config = root / "config"
    thresholds = read_json(config / "thresholds.json")
    levels = ((thresholds or {}).get("alerts") or {}).get("red_levels") if isinstance(thresholds, dict) else None
    try:
        limit = read_setting(config, BORROW_LIMIT)
    except SettingError:
        limit = None
    borrow = None
    if limit is not None and limit["value"] is not None:
        borrow = {"value": limit["value"], "set_by": limit["set_by"], "set_at": limit.get("story_at") or limit["set_at"],
                  "recorded_at": limit["set_at"]}
    routes = (read_json(config / "routing.json") or {}).get("routes")
    key = read_json(root / "evals" / "golden" / ("%s.agent.json" % PRACTICE))
    written = (key or {}).get("_written") if isinstance(key, dict) else None
    card = read_json(root / "agent.json")
    card = card if isinstance(card, dict) else {}
    job = card.get("job") if isinstance(card.get("job"), dict) else {}
    return {
        "alert_levels": [level for level in levels or [] if isinstance(level, str)],
        "borrow_limit": borrow,
        "locked_actions": [dict(entry) for entry in LOCKED],
        "owners": [{"route": route, "owner": entry["owner"]} for route, entry in routes.items()
                   if isinstance(entry, dict) and isinstance(entry.get("owner"), str)] if isinstance(routes, dict) else [],
        "answer_key": {"written": isinstance(key, dict), "by": str(written.get("by") or "") if isinstance(written, dict) else ""},
        "job_card": {"ready_by": str(job.get("ready_by") or ""), "owner": str(card.get("owner") or ""),
                     "deputy": str(card.get("deputy_owner") or "")},
    }
