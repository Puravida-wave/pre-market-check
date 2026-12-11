"""The 07:55 board: where each market stands, set by code from the desk's blocking list (config/blocking.json).

A market's status is decided here and nowhere else:
  closed                 the market is shut today, or already closed for the day
  not_due_yet            it is before the open and its connections are not yet due
  not_ready              it is open or due, and at least one open item of a blocking check is about it
  ready_with_exceptions  it is open or due, nothing blocks it, and the items of the exception checks are listed

The board shows the findings of code as soon as step 6 is done. What the agents wrote about an item is attached when
there is a finding for it and the number check stands behind that finding as it is now (premarket/review/gate.py checked_notes): the check
passed, or it is out of date and this finding is not one it found out of date. The agent's words are not read by anything else, so an
unchecked note is not shown, and the blocker says so (`note_checked`) and why (`note_held`). A check that failed holds every note. An item with no
finding says it was not looked into yet. If the agents are down or late, the board is the same without their notes: `agent` says why. A person's hold or trade decision is recorded in runs/<day>/board_decisions.json
with the real UTC time and the story time.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from premarket.core import atomic, story
from premarket.core.recording import Recording
from premarket.core.states import MUST_EXPLAIN_STATES, NOT_YET_DUE
from premarket.core.timeutil import iso_z

BLOCKING = "blocking.json"
DECISIONS = "board_decisions.json"
UNREADABLE_DECISIONS = "runs/<day>/%s is there and cannot be read as a list of decisions, so nothing was recorded. What is on file was left as it is."
AGENT_STATUS = "agent_status.json"
AGENT_STATES = ("ran", "off", "unavailable", "over_budget", "not_started")
AGENT_WORDS = {
    "ran": "The agents ran. Their notes are attached to each item they looked into.",
    "off": "The agent stage is switched off, so these are the findings of code alone.",
    "unavailable": "The agents could not run, so these are the findings of code alone.",
    "over_budget": "The agents stopped at their time or cost limit, so some items were not looked into.",
    "not_started": "The agents have not started, so these are the findings of code alone.",
}
DECISION_WORDS = ("hold", "trade")


class BoardError(ValueError):
    """The board cannot be made. The message says why, in plain words."""


def read_blocking(config_folder):
    """The desk's blocking list from config/blocking.json. Raises BoardError when it cannot be used."""
    document = atomic.read_json(Path(config_folder) / BLOCKING)
    markets = document.get("markets") if isinstance(document, dict) else None
    blocks, exceptions = (document.get("blocks"), document.get("exceptions")) if isinstance(document, dict) else (None, None)
    if not isinstance(markets, list) or not isinstance(blocks, dict) or not isinstance(exceptions, dict):
        raise BoardError("config/%s is missing, or it has no markets, blocks and exceptions, so the board cannot be made." % BLOCKING)
    clean = [{"mic": entry["mic"], "name": str(entry.get("name") or entry["mic"]),
              "also": [mic for mic in entry.get("also") or [] if isinstance(mic, str)]}
             for entry in markets if isinstance(entry, dict) and isinstance(entry.get("mic"), str)]
    return {"markets": clean, "blocks": dict(blocks), "exceptions": dict(exceptions)}


def agent_status(folder):
    """{state, reason}, with `at` (when the record was written, UTC) when the record says it and saved: true when the notes are the
    saved run's, from runs/<day>/agent_status.json. A missing file is not_started, and a file that cannot be used is unavailable."""
    path = Path(folder) / AGENT_STATUS
    if not path.is_file():
        return {"state": "not_started", "reason": AGENT_WORDS["not_started"]}
    document = atomic.read_json(path)
    state = document.get("state") if isinstance(document, dict) else None
    if state not in AGENT_STATES:
        return {"state": "unavailable", "reason": "runs/%s/%s does not say a state the board knows, so the agents are taken as unavailable."
                % (Path(folder).name, AGENT_STATUS)}
    reason = document.get("reason")
    said = {"state": state, "reason": reason.strip() if isinstance(reason, str) and reason.strip() else AGENT_WORDS[state]}
    if isinstance(document.get("at"), str) and document["at"].strip():
        said["at"] = document["at"].strip()      # the time of the last start, so the app can say when it did not go through
    return dict(said, saved=True) if document.get("saved") is True else said     # the notes of the saved run, not the person's own agents


def read_decisions(folder):
    """The hold and trade decisions on record, oldest first: [{market, decision, by, role, at, recorded_at}]. No file is no decisions.
    A file that is there and is not a list of decisions raises BoardError: it is never read as empty, or the next decision would
    write over what is on file."""
    path = Path(folder) / DECISIONS
    if not path.is_file():
        return []
    try:
        document = atomic.parse_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as problem:
        raise BoardError(UNREADABLE_DECISIONS % DECISIONS) from problem
    if not isinstance(document, list) or not all(isinstance(entry, dict) for entry in document):
        raise BoardError(UNREADABLE_DECISIONS % DECISIONS)
    return document


def lenient_decisions(folder):
    """The decisions on record as a screen shows them: a file that cannot be read shows none. Never use it to write: see read_decisions."""
    try:
        return read_decisions(folder)
    except BoardError:
        return []


def prepare_decision(folder, config_folder, market, decision, by, role, now=None, times=None):
    """The change that adds one decision to runs/<day>/board_decisions.json, used as `with prepare_decision(...) as change`: when the
    `with` has begun the file has been read (BoardError when it cannot be) and `change.record` is the decision; `change.write()` writes
    it. `at` is the story time and `recorded_at` the real UTC time, unless `times` says otherwise: a function that takes the real UTC
    time and answers the time fields of the record (`at`, and `story_at` when there is one)."""
    path = Path(folder) / DECISIONS

    def check():
        records = read_decisions(folder)
        real = iso_z(now or datetime.now(timezone.utc))
        stamp = times(real) if times is not None else {"at": story.moment(config_folder, "board_decision") or ""}
        record = {"market": market, "decision": decision, "by": by, "role": role, **stamp, "recorded_at": real}
        records.append(record)
        return record, lambda: atomic.write_json(path, records)

    return Recording(Path(folder).parent, path, check)


def record_decision(folder, config_folder, market, decision, by, role, now=None):
    """Add one decision to runs/<day>/board_decisions.json and return it. See prepare_decision."""
    with prepare_decision(folder, config_folder, market, decision, by, role, now) as change:
        change.write()
    return change.record


def market_status(market):
    """closed, not_due_yet or 'open' for a market row of the evidence sheet. Whether an open market is ready is decided by its items."""
    if market is None or not market.get("is_valid_day", True) or market.get("phase") in ("holiday", "post_close"):
        return "closed"
    if market.get("phase") == "pre_open" and market.get("connectivity_due") is False:
        return "not_due_yet"
    return "open"


UNCHECKED = "The number check has not passed on the findings as they are now, so the agents' note is not shown."
OUT_OF_DATE = "This note is out of date: it was written before a setting moved (%s). Run the agent again."


def agent_note(item_id, findings, held):
    """(the agents' note on an item, True when a finding covers it, True when the number check stands behind that finding).

    `held` is what gate.checked_notes gave: None when the check stands behind no note, else the names of the findings it found out
    of date. The note is None unless its own finding is checked: an out-of-date finding keeps its note held, the others show theirs."""
    for position, finding in enumerate((findings or {}).get("findings") or [], start=1):
        if isinstance(finding, dict) and item_id in (finding.get("item_ids") or []):
            checked = held is not None and str(finding.get("finding_id") or "finding #%d" % position) not in held
            note = " ".join(part for part in (str(finding.get("title") or "").strip(), str(finding.get("next_action") or "").strip()) if part)
            return (note or None) if checked else None, True, checked
    for entry in (findings or {}).get("reviewed") or []:
        if isinstance(entry, dict) and entry.get("item_id") == item_id:
            checked = held is not None and "reviewed %s" % item_id not in held
            return (str(entry.get("verdict") or "") or None) if checked else None, True, checked
    return None, False, held is not None


def next_step(item):
    if item["state"] == NOT_YET_DUE and item.get("notes"):
        return item["notes"].split("Not due yet:", 1)[-1].strip() if "Not due yet:" in item["notes"] else item["notes"]
    minutes = item.get("recheck_minutes")
    return "%s looks into it%s." % (item.get("owner") or "The desk", " and checks again in %s minutes" % minutes if minutes else "")


def blocker_of(item, blocks, findings, held, moved):
    """One line of a market on the board. `note_held` says why a note the agents wrote is not shown, and is None when it is shown or
    there is none."""
    ref = next((ref for ref in item.get("evidence") or [] if ref.get("file")), None)
    note, looked_into, checked = agent_note(item["item_id"], findings, held)
    why = None if checked or not looked_into else UNCHECKED if held is None else OUT_OF_DATE % (moved or "a setting moved")
    return {"item": item["item_id"], "text": item["observed"], "file": ref["file"] if ref else "",
            "line": ref["line"] if ref and isinstance(ref.get("line"), int) else None, "owner": item.get("owner") or "",
            "next_step": next_step(item), "agent_note": note, "note_checked": checked, "note_held": why, "looked_into": looked_into,
            "blocks": blocks}


def listed(item):
    """An item is on the board when it is open, or it is an open incident that is waiting for its market."""
    return item["state"] in MUST_EXPLAIN_STATES or (item["state"] == NOT_YET_DUE and bool(item.get("incident")))


def borrow_items(evidence):
    """The items of the borrow check that the board lists, in its order: the ones that are not completed and not not-applicable."""
    return [item for check in evidence["checks"] if check["check_id"] == "3" for item in check["items"]
            if item["state"] not in ("completed", "not_applicable")]


def borrow_row(item):
    """One borrow item as a row of the board: the bank, its state and what code observed, with the check's note."""
    return {"bank": item["scope"]["value"], "state": item["state"],
            "text": (item["observed"] + (". " + item["notes"] if item.get("notes") else "")).strip()}


def build_board(config_folder, evidence, findings, decisions, agent, at, held=None, moved=""):
    """The board as GET /api/board answers it. `at` is the time it is for. `held` is what gate.checked_notes gave for `findings` as they
    are now: None attaches no note of the agents, a set attaches every note but those of the findings it names, which are out of
    date because of `moved` (the check's words for the setting that moved)."""
    rules = read_blocking(config_folder)
    rows = {market["mic"]: market for market in evidence.get("markets") or []}
    items = [item for check in evidence["checks"] for item in check["items"]]
    entries = list(rules["markets"]) + [{"mic": mic, "name": mic, "also": []} for mic in rows
                                         if mic not in {m["mic"] for m in rules["markets"]} and not any(
                                             mic in m["also"] for m in rules["markets"])]
    markets = []
    for entry in entries:
        mics = {entry["mic"]} | set(entry["also"])
        row = rows.get(entry["mic"])
        state = market_status(row)
        found = []
        if state != "closed":
            for item in items:
                if not listed(item) or not mics & set((item.get("ids") or {}).get("market") or []):
                    continue
                if item["check_id"] in rules["blocks"]:
                    found.append(blocker_of(item, True, findings, held, moved))
                elif item["check_id"] in rules["exceptions"]:
                    found.append(blocker_of(item, False, findings, held, moved))
        found.sort(key=lambda blocker: not blocker["blocks"])   # blockers first, then exceptions
        if state == "open":
            state = "not_ready" if any(blocker["blocks"] and by_item(items, blocker["item"])["state"] in MUST_EXPLAIN_STATES
                                       for blocker in found) else "ready_with_exceptions"
        markets.append({"mic": entry["mic"], "name": entry["name"], "status": state, "blockers": found})
    return {"at": at, "markets": markets, "borrow": [borrow_row(item) for item in borrow_items(evidence)], "agent": agent,
            "decisions": [{"market": d.get("market"), "decision": d.get("decision"), "by": d.get("by"), "at": d.get("at") or "",
                           "recorded_at": d.get("recorded_at") or ""} for d in decisions]}


def by_item(items, item_id):
    return next(item for item in items if item["item_id"] == item_id)
