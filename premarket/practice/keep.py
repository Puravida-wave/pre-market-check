"""What the app says about itself and what a person writes in it: the meta page, the handover note and the answer keys."""
from __future__ import annotations

import json

from premarket import __version__
from premarket.core import atomic, story
from premarket.skills.adoption import write_handover
from premarket.days.reading import read_json, read_text
from premarket.practice.common import ApiError, need_object, need_person
from premarket.practice.days import PRACTICE, clock_of, list_days, need_day
from premarket.core.states import ALL_STATES
from premarket.core.timeutil import now_z

# The answer keys that ship with the repo. They are the facilitator's. A person writes their own key for the practice morning.
SHIPPED_KEYS = ("best_case", "held_out", "worst_case")
SHIPPED_MESSAGE = "This answer key ships with the repo. Write your own key for the practice morning."
FINDING_TEXT = ("name", "state", "owner_contains")
FINDING_LISTS = ("item_ids_any", "must_link")


# ---- meta --------------------------------------------------------------------------------------
def meta(app):
    card = read_json(app.root / "agent.json")
    workflow = app.workflow()
    # workflow.json calls a block's number `id`. The contract example calls it `n`. Both are given.
    blocks = [dict(block, n=block.get("id")) for block in workflow.get("blocks") or []]
    return {"app": {"name": "Pre-market agent", "version": __version__, "folder": app.root.name},
            "workflow": dict(workflow, blocks=blocks), "scenarios": list_days(app),
            "claude": {"available": app.agent.found()}, "card": card if isinstance(card, dict) else {},
            "practice_day": PRACTICE, "clock_utc": clock_of(app, PRACTICE), "owners": routing_owners(app),
            "states": list(ALL_STATES)}


def routing_owners(app):
    """The distinct owners in config/routing.json, in the order the table lists them: the names an answer key can use."""
    routes = (read_json(app.root / "config" / "routing.json") or {}).get("routes")
    owners = [route.get("owner") for route in routes.values() if isinstance(route, dict)] if isinstance(routes, dict) else []
    return list(dict.fromkeys(owner for owner in owners if isinstance(owner, str) and owner))


HANDOVER = "runs/handover.md"


def write_handover_note(app):
    """Write the handover note and say so in the feed, as every other engine action does."""
    with app.handover_lock:
        _, text = write_handover(app.root)
    app.store.add("engine", "engine", "command", "wrote the handover note (%s)" % HANDOVER)
    return {"ok": True, "written": True, "text": app.scrub(text), "path": HANDOVER}


def read_handover_note(app):
    """The handover note on record, in the shape write_handover_note answers with, and nothing is written. It is the file that is
    read, whoever wrote it: the app, or `python3 -m premarket handover` in a terminal. When there is none, `written` is false and
    `text` is null."""
    with app.handover_lock:
        text = read_text(app.root / "runs" / "handover.md")
    return {"ok": True, "written": text is not None, "text": app.scrub(text) if text is not None else None, "path": HANDOVER}


def to_pretty(document):
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


# ---- the answer keys ----------------------------------------------------------------------------------------
def golden_path(app, name):
    return app.root / "evals" / "golden" / ("%s.agent.json" % name)


def get_answer_key(app, name):
    need_day(app, name)
    document = read_json(golden_path(app, name))
    if not isinstance(document, dict):
        raise ApiError(404, "no_answer_key", "There is no answer key for this day yet.")
    answer = {"expected_findings": document.get("expected_findings") or [],
              "expected_reviews": document.get("expected_reviews") or []}
    if isinstance(document.get("_written"), dict):   # who wrote it, and when: the real UTC time and the time of the story
        answer["written"] = document["_written"]
    return answer


def need_list_of_text(value, label, limit=100):
    if not isinstance(value, list) or len(value) > 50 or not all(isinstance(item, str) and item.strip() for item in value):
        raise ApiError(400, "bad_answer_key", "%s must be a list of ids." % label)
    return [item.strip()[:limit] for item in value]


def put_answer_key(app, name, body):
    """A person writes what the agent should find. The file is evals/golden/<day>.agent.json."""
    need_day(app, name)
    if name in SHIPPED_KEYS:
        raise ApiError(403, "key_is_shipped", SHIPPED_MESSAGE)
    body = need_object(body)
    by = need_person(body)
    findings, reviews = body.get("expected_findings", []), body.get("expected_reviews", [])
    if not isinstance(findings, list) or not isinstance(reviews, list) or len(findings) > 200 or len(reviews) > 200:
        raise ApiError(400, "bad_answer_key", "The answer key has a list of expected findings and a list of expected reviews.")
    clean_findings = []
    for number, entry in enumerate(findings, start=1):
        where = "Expected finding %d" % number
        if not isinstance(entry, dict):
            raise ApiError(400, "bad_answer_key", "%s must be an object." % where)
        for key in entry:
            if key not in FINDING_TEXT + FINDING_LISTS + ("blocking",):
                raise ApiError(400, "bad_answer_key", "%s has a field the scorer does not know: %s." % (where, str(key)[:40]))
        clean = {}
        for key in FINDING_TEXT:
            if key in entry:
                if not isinstance(entry[key], str):
                    raise ApiError(400, "bad_answer_key", "%s: %s must be text." % (where, key))
                clean[key] = entry[key].strip()[:200]
        if "state" in clean and clean["state"] not in ALL_STATES:
            raise ApiError(400, "bad_answer_key", "%s: the state must be one of %s." % (where, ", ".join(ALL_STATES)))
        for key in FINDING_LISTS:
            if key in entry:
                clean[key] = need_list_of_text(entry[key], "%s: %s" % (where, key))
        if "blocking" in entry:
            if not isinstance(entry["blocking"], bool):
                raise ApiError(400, "bad_answer_key", "%s: blocking must be true or false." % where)
            clean["blocking"] = entry["blocking"]
        if not clean.get("item_ids_any"):
            raise ApiError(400, "bad_answer_key", "%s needs item_ids_any: the ids it is about." % where)
        clean_findings.append(clean)
    clean_reviews = []
    for number, entry in enumerate(reviews, start=1):
        where = "Expected review %d" % number
        if (not isinstance(entry, dict) or set(entry) != {"item_id", "verdict"}
                or not all(isinstance(entry[key], str) and entry[key].strip() for key in entry)):
            raise ApiError(400, "bad_answer_key", "%s needs an item_id and a verdict, both text." % where)
        clean_reviews.append({"item_id": entry["item_id"].strip()[:100], "verdict": entry["verdict"].strip()[:100]})
    path = golden_path(app, name)
    with app.write_lock:
        previous = read_json(path)
        document = {}
        if isinstance(previous, dict) and isinstance(previous.get("_readme"), str):
            document["_readme"] = previous["_readme"]
        document["expected_findings"] = clean_findings
        document["expected_reviews"] = clean_reviews
        document["_written"] = {"by": by, "at": now_z(), "story_at": story.moment(app.root / "config", "answer_key") or ""}
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic.write_text(path, to_pretty(document))
    app.store.add("person", by, "command", "wrote the answer key for %s: %d expected findings" % (name, len(clean_findings)),
                  scenario=name)
    return {"ok": True, "expected_findings": clean_findings, "expected_reviews": clean_reviews}
