"""What the desk owns and reads every morning: its limits, when the system runs by itself, and what waits for a person.

The limits and the times are files in config/ that a person sets under their own name (premarket/core/settings.py and
premarket/schedule/schedule.py hold the rules, the same ones the command line keeps). The queue is what `./pm review`
computes for the practice day. Nothing here decides a draft or runs the engine."""
from __future__ import annotations

from datetime import datetime, timezone

from premarket.core import atomic, people
from premarket.schedule import schedule
from premarket.core.controls import controls_view
from premarket.days.reading import drafts_to_decide, explanations_to_confirm, look, read_json
from premarket.practice.common import ApiError, as_refused, need_object, need_person, record_change
from premarket.practice.days import PRACTICE
from premarket.core.settings import BadName, SettingError, prepare_setting, read_settings, source_note
from premarket.core.timeutil import now_z


# ---- who is at the desk, and what each role may decide -------------------------------------------------------
def get_desk(app):
    try:
        return people.desk_view(app.root / "config", strict=False)
    except people.DeskError as problem:
        raise ApiError(409, "desk_unreadable", str(problem))


def put_desk(app, body, prepare=people.prepare_person):
    """A person says who they are: name, role, and whether they code. `prepare` checks it and answers (the entry, the desk's roles, a
    function that writes it): by default it also puts them on the job card and makes sure the routing table holds the desk's procedure
    owners (the borrow limit stays as it is); the dashboard saves the person in config/people.json alone."""
    body = need_object(body)
    by = need_person(body)
    try:
        with app.write_lock:
            entry, roles, change = prepare(app.root, body.get("name"), body.get("role"), body.get("codes"), by)
            with change:
                record_change(app, change, by, "decision", "saved who they are: %s, %s" % (body["name"].strip(), roles[body["role"]]["label"]))
            return people.desk_view(app.root / "config")
    except people.OnlyYourOwnRole as problem:
        app.store.add("person", by, "blocked", as_refused(str(problem)), blocked=True)
        raise ApiError(403, "only_your_own_role", str(problem))
    except people.PeopleUnreadable as problem:
        raise ApiError(409, "desk_unreadable", str(problem))     # the request was not wrong: the file is
    except people.DeskError as problem:
        raise ApiError(400, "bad_desk", str(problem))


def saved_person(app, name):
    """The person who said who they are under this name, or None. Refuses (409) when the desk's people file cannot be read: nobody is
    taken for unsaved because of a file that is damaged."""
    try:
        return people.person_named(app.root / "config", name)
    except people.DeskError as problem:
        raise ApiError(409, "desk_unreadable", str(problem))


def need_may(app, name, action, scenario=None):
    """Refuse (403, one plain sentence, and a line in the activity log) when this person's role may not take the action."""
    try:
        refusal = people.check_may(app.root / "config", name, action)
    except people.DeskError as problem:
        raise ApiError(409, "desk_unreadable", str(problem))
    if refusal:
        app.store.add("person", str(name or "someone")[:80], "blocked", as_refused(refusal), blocked=True, scenario=scenario)
        raise ApiError(403, "role_not_allowed", refusal)


def get_controls(app):
    return controls_view(app.root)


# ---- the limits ----------------------------------------------------------------------------------------------
def get_settings(app):
    try:
        return {"settings": read_settings(app.root / "config")}
    except SettingError as problem:
        raise ApiError(409, "settings_unreadable", str(problem))


def setting_said(setting):
    """What the log says of a limit that was set, in the workshop's words: its label in lower case and its value."""
    return "set %s to %s" % (setting["label"].lower(), "nothing" if setting["value"] is None else setting["value"])


def put_settings(app, body, says=setting_said):
    """A person sets one limit under their own name. The same code as `premarket set`. `says` is given the limit as it is now (the
    answer) and gives the words of its line on the log: the dashboard has its own."""
    body = need_object(body)
    key, by = body.get("key"), body.get("by")
    if not isinstance(key, str):
        raise ApiError(400, "bad_setting", "Say which setting to change.")
    try:
        with app.write_lock:
            with prepare_setting(app.root / "config", key, body.get("value"), by, body.get("why") or "") as change:
                setting = change.record
                record_change(app, change, setting["set_by"], "decision", says(setting))
    except BadName as problem:
        raise ApiError(400, "bad_name_text", str(problem))
    except SettingError as problem:
        raise ApiError(400, "bad_setting", str(problem))
    return setting


# ---- when it runs --------------------------------------------------------------------------------------------
def load_schedule(app):
    """The schedule in force: config/schedule.json, or the example when a person has not set one."""
    try:
        return schedule.load_config(app.root)
    except schedule.ConfigError as problem:
        raise ApiError(409, "schedule_unusable", app.scrub(" ".join(problem.problems)))


def get_schedule(app):
    return schedule.schedule_view(load_schedule(app), schedule.read_log(app.root / schedule.LOG, schedule.LAST_RUNS))


def put_schedule(app, body):
    """A person sets when the system runs by itself. The jobs are checked by the rules the command line keeps."""
    body = need_object(body)
    by = need_person(body)
    document = schedule_document(app)
    document["jobs"] = body.get("jobs")
    document["_source"] = source_note(by, now_z(), "")
    try:
        schedule.parse_config(document, schedule.CONFIG)
    except schedule.ConfigError as problem:
        raise ApiError(400, "bad_schedule", app.scrub(" ".join(problem.problems)))
    with app.write_lock:
        atomic.write_json(app.root / schedule.CONFIG, document)
    app.store.add("person", by, "decision", "set when the system runs by itself: %s" % ", ".join(
        "%s at %s" % (job["name"], job["at"]) for job in document["jobs"]))
    return get_schedule(app)


def schedule_document(app):
    """The settings the new jobs are written into: the current file, else the example, as plain JSON."""
    for name in (schedule.CONFIG, schedule.EXAMPLE):
        document = read_json(app.root / name)
        if isinstance(document, dict):
            return document
    raise ApiError(409, "schedule_unusable", "Neither %s nor %s is there." % (schedule.CONFIG, schedule.EXAMPLE))


# ---- what waits for a person ---------------------------------------------------------------------------------
def today(app):
    """The practice day's queue: drafts to decide, explanations to confirm, and the next run."""
    found = look(app.root, PRACTICE)
    drafts, to_confirm = drafts_to_decide(found), explanations_to_confirm(found)
    try:
        coming = schedule.next_to_run(schedule.load_config(app.root), datetime.now(timezone.utc))
    except schedule.ConfigError:
        coming = []
    return {"day": PRACTICE, "waiting": len(drafts) + len(to_confirm), "drafts": drafts, "to_confirm": to_confirm,
            "next_run": coming[0] if coming else None, "notes": found["notes"]}
