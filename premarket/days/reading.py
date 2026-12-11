"""Reading a day's run as plain values: the one place the app and the SDK take the files of runs/<day>/ apart.

The app (premarket/practice/) shows these values and premarket/sdk.py gives them to other tools, so both ask here and neither
imports the other. Everything here only reads: a file that is missing, unreadable or not what it should be gives None or an
empty list, never an error, and nothing is written.
"""
from __future__ import annotations

import re
from pathlib import Path

from premarket.skills.adoption import decision_standing, latest_by_draft
from premarket.review.approve import read_approvals
from premarket.core.atomic import read_json
from premarket.review.gate import approval_problems, explained
from premarket.core.textutil import plural

DAY_NAME = re.compile(r"[A-Za-z0-9_]+")      # a day is a folder name under inputs/ and runs/: never a path
SCORE_LINE = re.compile(r"^([A-Za-z][^\n]*?)\s+(\d+)\s*/\s*(\d+)\s*$")
SCORED_RUN = "Run scored: "      # the line under a scorecard's title that names the run it scored (premarket/days/score.py)


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def pinned_clock(folder):
    """The time of day (HH:MM) a day's context/run_context.json judges every market at, or None when it pins none."""
    context = read_json(Path(folder) / "context" / "run_context.json")
    clock = context.get("clock_utc") if isinstance(context, dict) else None
    return clock if isinstance(clock, str) else None


def read_evidence(folder):
    """The evidence sheet of a run, or None when there is none or it is not one."""
    evidence = read_json(Path(folder) / "evidence.json")
    return evidence if isinstance(evidence, dict) and isinstance(evidence.get("checks"), list) else None


def market_rows(evidence):
    return [{"exchange": m.get("mic"), "mic": m.get("mic"), "region": m.get("region"),
             "phase": m.get("phase"), "minutes_to_open": m.get("minutes_to_open"),
             "open_utc": m.get("open_utc"), "close_utc": m.get("close_utc"),
             "captured_at_utc": m.get("captured_at_utc"), "connectivity_due": m.get("connectivity_due"),
             "is_valid_day": m.get("is_valid_day")} for m in evidence.get("markets") or []]


def count_states(items):
    counts = {}
    for item in items:
        counts[item["state"]] = counts.get(item["state"], 0) + 1
    return counts


def check_rows(evidence):
    return [{
        "check_id": check["check_id"], "name": check["name"], "stream": check["stream"], "state": check["state"],
        "summary": check.get("summary"), "files": check.get("files"),
        "counts": {s: n for s, n in sorted(count_states(check["items"]).items())},
        "items": [{key: item.get(key) for key in (
            "item_id", "state", "rule", "observed", "expected", "owner", "route_hint", "needs_agent_review", "evidence",
            "scope", "notes", "blocking", "incident", "ids", "expected_source", "recheck_minutes")} for item in check["items"]],
    } for check in evidence["checks"]]


def score_lines(text):
    """[{label, got, of}] for the lines of a scorecard that carry a score like 3/4. Other lines are skipped."""
    found = []
    for line in (text or "").splitlines():
        if not line or line[0] in " \t-":
            continue
        match = SCORE_LINE.match(line.strip())
        if match:
            found.append({"label": match.group(1).strip(), "got": int(match.group(2)), "of": int(match.group(3))})
    return found


def scored_run(text):
    """The run a scorecard says it scored (its `Run scored:` line), or None when it names none: one written before scorecards named
    their run, or written with no run on record."""
    for line in (text or "").splitlines():
        if line.startswith(SCORED_RUN) and line[len(SCORED_RUN):].strip():
            return line[len(SCORED_RUN):].strip()
    return None


def drafts_to_decide(info):
    """The drafts a person has still to decide, from what `look` found."""
    return [draft for draft in info["drafts"] if draft["state"] in ("waiting", "changed")]


def explanations_to_confirm(info):
    """The explanations of the agent that a person has still to confirm or refuse, from what look() found."""
    return [entry for entry in info["explained"] if entry["state"] == "waiting"]


# ---- what waits for a person ---------------------------------------------------------------------------------
def look(root, day):
    """Read what waits for a person on one day. Reads only: it never writes a file.

    {"day", "has_day", "drafts": [{name, state, by, at, problems}], "explained": [{item_id, engine_state, finding_id,
     explanation, state}], "notes": []}. A draft's state is waiting, changed (its text is not what was decided on),
    approved or rejected. An explanation's state is waiting, confirmed or refused."""
    root = Path(root)
    folder = root / "runs" / day
    found = {"day": day, "has_day": folder.is_dir(), "drafts": [], "explained": [], "notes": []}
    records = []
    try:
        records = read_approvals(folder / "approvals.json")
    except (OSError, ValueError):
        found["notes"].append("The decisions on record for %s cannot be read, so every draft is shown as waiting." % day)
    latest = latest_by_draft(records)
    drafts_dir = folder / "drafts"
    paths = sorted(p for p in drafts_dir.glob("*.md") if p.is_file() and not p.is_symlink()) if drafts_dir.is_dir() else []
    for path in paths:
        record = latest.get(path.stem)
        state, by, at = "waiting", "", ""
        if record:
            if decision_standing(drafts_dir, record.get("draft"), record.get("sha256")) == "current":
                state = "rejected" if record.get("decision") == "rejected" else "approved"
                by, at = str(record.get("by") or ""), str(record.get("at") or "")
            else:
                state = "changed"
        problems = []
        if state in ("waiting", "changed"):
            try:
                problems = approval_problems(folder, root / "inputs" / day, root / "config", path.name, day)
            except OSError as problem:
                problems = ["A file could not be read (%s)." % (problem.strerror or problem)]
        found["drafts"].append({"name": path.name, "state": state, "by": by, "at": at, "problems": problems})
    for entry in explained(folder):
        word = entry.get("confirmation")
        state = "waiting"
        if word and word.get("current"):
            state = "refused" if word.get("decision") == "refused" else "confirmed"
        found["explained"].append({"item_id": entry.get("item_id"), "engine_state": entry.get("engine_state"),
                                   "finding_id": entry.get("finding_id"), "explanation": entry.get("explanation") or "",
                                   "state": state})
    return found


def counts(info):
    """{"drafts": how many wait for a decision, "to_confirm": how many explanations wait for a person}."""
    return {"drafts": len(drafts_to_decide(info)), "to_confirm": len(explanations_to_confirm(info))}


def waiting_counts(root, day):
    return counts(look(root, day))


def waiting_text(number):
    """'2 drafts to decide and 1 explanation to confirm', or 'nothing'."""
    parts = []
    if number["drafts"]:
        parts.append("%s to decide" % plural(number["drafts"], "draft"))
    if number["to_confirm"]:
        parts.append("%s to confirm" % plural(number["to_confirm"], "explanation"))
    return " and ".join(parts) if parts else "nothing"
