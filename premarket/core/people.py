"""Who is at the desk, and what each role may decide: config/desk.json (the rules) and config/people.json (who has said who they are).

A person says who they are once, in Step 0 of the app: a name, a role and whether they code. A role is saved by the person it is about
(`by` must be `name`): the app has no sign-in, so what stops a role is the role the person saved, and nobody saves one for somebody else. Saving it:
  - records the person in config/people.json, with the real UTC time and the story time;
  - puts their name and role on the job card (agent.json: who built it, and its owner while that is empty);
  - makes sure config/routing.json holds the owners the desk's procedure gives each kind of escalation (config/desk.json).
It never sets the borrow limit.

The app asks `check_may` before it records a decision: approving or rejecting a draft needs a role that may approve drafts, and
holding or trading a market needs a role that may decide hold or trade. A refusal is one plain sentence.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from premarket.core import atomic, story
from premarket.core.names import folded
from premarket.core.recording import Recording
from premarket.core.settings import SettingError, person as checked_name
from premarket.core.timeutil import iso_z

DESK = "desk.json"
PEOPLE = "people.json"
APPROVE_DRAFTS = "approve_drafts"
DECIDE_HOLD_OR_TRADE = "decide_hold_or_trade"
WHAT = {APPROVE_DRAFTS: "approve or reject a draft", DECIDE_HOLD_OR_TRADE: "decide hold or trade"}


class DeskError(ValueError):
    """The desk's file cannot be used, or what a person said is not allowed. The message says why, in plain words."""


class PeopleUnreadable(DeskError):
    """config/people.json is there and cannot be read as the people of the desk. The request was not wrong: the file is."""


class OnlyYourOwnRole(DeskError):
    """Somebody tried to save a role for somebody else. A role is saved by the person it is about."""


def read_rules(config_folder):
    """({role id: {label, may}}, {route: owner}) from config/desk.json. Raises DeskError when it cannot be used."""
    document = atomic.read_json(Path(config_folder) / DESK)
    roles = document.get("roles") if isinstance(document, dict) else None
    routes = document.get("sop_routes") if isinstance(document, dict) else None
    if not isinstance(roles, dict) or not roles or not isinstance(routes, dict):
        raise DeskError("config/%s is missing or has no roles. Nothing was changed." % DESK)
    clean = {}
    for role_id, role in roles.items():
        may = role.get("may") if isinstance(role, dict) else None
        label = role.get("label") if isinstance(role, dict) else None
        if not isinstance(label, str) or not isinstance(may, list):
            raise DeskError("config/%s: the role %s needs a label and a list of what it may decide." % (DESK, role_id))
        clean[role_id] = {"label": label, "may": [item for item in may if isinstance(item, str)]}
    return clean, {key: owner for key, owner in routes.items() if isinstance(owner, str)}


def read_people(config_folder):
    """[{name, role, codes, set_at, story_at}] from config/people.json, oldest first. No file is nobody. A file that is there and is not
    {"people": [...]} of people raises DeskError: it is never read as nobody, or the next person to save would write over everyone."""
    path = Path(config_folder) / PEOPLE
    if not path.is_file():
        return []
    document = atomic.read_json(path)
    people = document.get("people") if isinstance(document, dict) else None
    if not isinstance(people, list) or not all(isinstance(entry, dict) and isinstance(entry.get("name"), str) for entry in people):
        raise PeopleUnreadable("config/%s is there and cannot be read as the people of the desk, so nothing was changed. What is on "
                               "file was left as it is." % PEOPLE)
    return people


def person_named(config_folder, name):
    """The person who said who they are under this name (case and spaces folded), or None."""
    wanted = folded(name)
    return next((entry for entry in read_people(config_folder) if folded(entry["name"]) == wanted), None)


def desk_view(config_folder, strict=True):
    """What GET /api/desk answers: {people: [{name, role, codes, set_at, story_at}], roles: {id: {label, may}}}. A people file that cannot
    be read raises PeopleUnreadable, unless `strict` is False: the workshop app's own GET shows nobody then, as it always did. A change
    never reads the file that way."""
    roles, _ = read_rules(config_folder)
    try:
        saved = read_people(config_folder)
    except PeopleUnreadable:
        if strict:
            raise
        saved = []
    return {"people": [{"name": p["name"], "role": str(p.get("role") or ""), "codes": p.get("codes") is True,
                        "set_at": str(p.get("set_at") or ""), **({"story_at": p["story_at"]} if p.get("story_at") else {})}
                       for p in saved],
            "roles": roles}


def check_may(config_folder, name, action):
    """None when the person may take this action, else the one sentence that refuses it. `action` is APPROVE_DRAFTS or DECIDE_HOLD_OR_TRADE."""
    roles, _ = read_rules(config_folder)
    who = person_named(config_folder, name)
    allowed = [role["label"] for role in roles.values() if action in role["may"]]
    if who is None:
        return ("%s has not said who they are, so nothing was recorded. Step 0 saves your name and your role, and only %s may %s." % (
            " ".join(str(name or "").split()) or "Nobody", " or ".join(allowed) or "no role", WHAT[action]))
    role = roles.get(who.get("role"))
    if role is not None and action in role["may"]:
        return None
    return "Only %s may %s, and %s is saved as %s. Nothing was recorded." % (
        " or ".join(allowed) or "no role", WHAT[action], who["name"], role["label"] if role else "no role")


def ensure_routes(config_folder):
    """Make config/routing.json hold the desk's procedure owners (config/desk.json sop_routes). Returns the routes it changed."""
    _, wanted = read_rules(config_folder)
    path = Path(config_folder) / "routing.json"
    document = atomic.read_json(path)
    if not isinstance(document, dict) or not isinstance(document.get("routes"), dict):
        raise DeskError("config/routing.json is missing or has no routes. Nothing was changed.")
    routes = document["routes"]
    changed = []
    for key, owner in wanted.items():
        entry = routes.get(key)
        if not isinstance(entry, dict):
            fallback = routes.get("default") if isinstance(routes.get("default"), dict) else {}
            routes[key] = {"owner": owner, "recheck_minutes": fallback.get("recheck_minutes", 15)}
            changed.append(key)
        elif entry.get("owner") != owner:
            entry["owner"] = owner
            changed.append(key)
    if changed:
        atomic.write_json(path, document)
    return changed


CARD_FIELDS = ("built_by", "owner")      # what saving a person (Step 0) writes on the job card, and nothing else of it


def as_step_0_leaves_it(root, card, shipped):
    """True when a job card differs from the one the workshop ships only by what Step 0 writes: `built_by` names a saved person
    and their role, and `owner` is as shipped or a saved person's name. Any other field that differs, and a `built_by` or an
    `owner` that is nobody's saved name, is somebody's own change."""
    if not isinstance(card, dict) or not isinstance(shipped, dict):
        return False
    if {key: value for key, value in card.items() if key not in CARD_FIELDS} != \
            {key: value for key, value in shipped.items() if key not in CARD_FIELDS}:
        return False
    config = Path(root) / "config"
    try:
        roles, _ = read_rules(config)
    except DeskError:
        return False
    saved = read_people(config)
    built = {"%s, %s" % (entry["name"], roles[entry["role"]]["label"]) for entry in saved if entry.get("role") in roles}
    names = {entry["name"] for entry in saved}
    return (card.get("built_by") == shipped.get("built_by") or card.get("built_by") in built) and \
        (card.get("owner") == shipped.get("owner") or card.get("owner") in names)


def person_entry(config_folder, name, role, codes, by, now=None):
    """The entry to save for a person who says who they are, and the desk's roles, as (entry, roles). Raises DeskError, or
    OnlyYourOwnRole when somebody saves a role for somebody else. It checks everything and writes nothing."""
    config = Path(config_folder)
    roles, _ = read_rules(config)
    try:
        name, by = checked_name(name, "your name"), checked_name(by, "who saves this, with your own name")
    except SettingError as problem:
        raise DeskError(str(problem))
    if folded(name) != folded(by):
        raise OnlyYourOwnRole("A role is saved by the person it is about: %s cannot save a role for %s. Nothing was changed." % (by, name))
    if not isinstance(role, str) or role not in roles:
        raise DeskError("The role must be one of: %s. Nothing was changed." % ", ".join(sorted(roles)))
    if not isinstance(codes, bool):
        raise DeskError("Say whether you code: yes or no. Nothing was changed.")
    entry = {"name": name, "role": role, "codes": codes, "set_at": iso_z(now or datetime.now(timezone.utc))}
    at = story.moment(config, "desk")
    if at:
        entry["story_at"] = at
    return entry, roles


def people_with(config_folder, entry):
    """Everyone saved, with this person in place of anyone saved under the same name (letter case and spaces folded). Raises DeskError
    when config/people.json cannot be read: nobody is saved over it."""
    people = [saved for saved in read_people(config_folder) if folded(saved["name"]) != folded(entry["name"])]
    return people + [entry]


def recording_of(config_folder, entry, then=None):
    """The change that saves a person in config/people.json, used as `with ... as change`: when the `with` has begun, people.json has
    been read and `change.record` is the entry. `then` is a function that writes what goes with the person (the job card, the routing
    table): it is called by `change.write()` before the people file is written."""
    config = Path(config_folder)

    def check():
        people = people_with(config, entry)

        def write():
            if then is not None:
                then()
            atomic.write_json(config / PEOPLE, {"people": people})

        return entry, write

    return Recording(config.parent / "runs", config / PEOPLE, check)


def write_person(config_folder, entry):
    """Put one person in config/people.json in place of anyone saved under the same name. Raises DeskError, changing nothing, when the
    file cannot be read."""
    with recording_of(config_folder, entry) as change:
        change.write()


def prepare_saved_person(root, name, role, codes, by, now=None):
    """(the entry, the desk's roles, the change that saves it) for a person who says who they are in config/people.json alone: use the
    change as `with change:` and call `change.write()`. Everything is checked before anything is written: raises DeskError, or
    OnlyYourOwnRole. The job card and the routing table are left as they are."""
    config = Path(root) / "config"
    entry, roles = person_entry(config, name, role, codes, by, now)
    return entry, roles, recording_of(config, entry)


def save_person(root, name, role, codes, by, now=None):
    """Save who a person is in config/people.json and nothing else, and return the desk as GET shows it. Raises DeskError, changing
    nothing. The job card and the routing table are left as they are: put_person is the one that writes them."""
    _, _, change = prepare_saved_person(root, name, role, codes, by, now)
    with change:
        change.write()
    return desk_view(Path(root) / "config")


def prepare_person(root, name, role, codes, by, now=None):
    """(the entry, the desk's roles, the change that saves it) for a person who says who they are (Step 0): the entry, the job card and
    the routing table. Use the change as `with change:` and call `change.write()`. Everything is checked before anything is written:
    raises DeskError, or OnlyYourOwnRole."""
    root = Path(root)
    config = root / "config"
    entry, roles = person_entry(config, name, role, codes, by, now)
    card = atomic.read_json(root / "agent.json")
    if not isinstance(card, dict):
        raise DeskError("agent.json, the job card, is missing or is not valid JSON. Nothing was changed.")

    def card_and_routes():
        ensure_routes(config)
        card["built_by"] = "%s, %s" % (entry["name"], roles[role]["label"])
        if not str(card.get("owner") or "").strip():
            card["owner"] = entry["name"]
        atomic.write_json(root / "agent.json", card)

    return entry, roles, recording_of(config, entry, card_and_routes)


def put_person(root, name, role, codes, by, now=None):
    """Save who a person is (Step 0) and return the desk as GET shows it. Raises DeskError, changing nothing."""
    _, _, change = prepare_person(root, name, role, codes, by, now)
    with change:
        change.write()
    return desk_view(Path(root) / "config")
