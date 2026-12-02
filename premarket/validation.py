"""Validation on every step: what a step checked about itself, and whether it passed.

Each pipeline step that has something to check carries `validation: {check, ok, detail}` in the run state. `check` says
what was checked, in the words of the desk's list ("Every flag cites its file and line"), `ok` says whether it held, and
`detail` says what was seen, with the ids of anything that did not hold. A step with nothing to read yet has none, and a step
that does not exist (the judge, for one) is never invented.

Code only: each function reads plain values the run already wrote and returns (ok, detail). Nothing here writes a file.
"""
from __future__ import annotations

import csv
from pathlib import Path

from premarket import skills
from premarket.states import ALL_STATES, KNOWN_EXPLANATION, MUST_EXPLAIN_STATES
from premarket.textutil import and_list

REPO_ROOT = Path(__file__).resolve().parents[1]
CHANGES_HEADINGS = ("## Resolved", "## New", "## Changed state", "## Unchanged open items")
LIMITS = ("max_turns", "max_minutes", "max_budget_usd")


def input_headers(folder):
    """{file name: [column names]} for the CSV files of one day's inputs, read from their first line."""
    headers = {}
    for path in sorted(Path(folder).glob("*.csv")):
        try:
            with path.open(newline="", encoding="utf-8-sig") as handle:
                headers[path.name] = [cell.strip() for cell in next(csv.reader(handle), [])]
        except OSError:
            continue
    return headers


def items_of(evidence):
    return [item for check in (evidence or {}).get("checks") or [] for item in check.get("items") or []]


def columns_text(names, one, many):
    """'column a is missing', 'columns a and b are missing', or '' for none."""
    if not names:
        return ""
    return ("column %s %s" % (names[0], one)) if len(names) == 1 else ("columns %s %s" % (and_list(names), many))


def some(ids, limit=4):
    """'a, b, c and 2 more' for a list of ids."""
    shown = ", ".join(ids[:limit])
    return shown + (" and %d more" % (len(ids) - limit) if len(ids) > limit else "")


def trigger(run, **_):
    ok = bool(run and run.get("run_id") and run.get("started_at") and run.get("finished_at"))
    if not ok:
        return False, "There is no complete run record, so a late or missing run could not be told from this one."
    return True, "Run %s is saved: it started %s and finished %s." % (run["run_id"], run["started_at"], run["finished_at"])


def context(evidence, **_):
    markets = (evidence or {}).get("markets") or []
    unknown = [market.get("mic") or "(no name)" for market in markets if market.get("phase") in (None, "", "unknown")]
    if not markets:
        return False, "There is no market table: %s" % ((evidence or {}).get("market_error") or "no market has a session today.")
    if unknown:
        return False, "%s has no phase, so its checks cannot say whether they are due." % some(unknown)
    return True, "%d markets, each with a phase: %s." % (
        len(markets), ", ".join("%s %s" % (market.get("mic"), market.get("phase")) for market in markets))


def load(run, dictionary, headers, **_):
    inputs = (run or {}).get("inputs") or []
    files = (dictionary or {}).get("files") or {}
    problems = []
    for entry in inputs:
        name = entry.get("file")
        if entry.get("rows") is None:
            problems.append("%s could not be read" % name)
            continue
        if entry.get("rows") == 0:
            problems.append("%s has no rows" % name)
        columns = (files.get(name) or {}).get("columns")
        if columns is None:
            problems.append("%s is not in the data dictionary" % name)
        elif name in headers and headers[name] != list(columns):
            extra = sorted(set(headers[name]) - set(columns))
            missing = sorted(set(columns) - set(headers[name]))
            problems.append("%s: %s" % (name, "; ".join(
                part for part in (columns_text(extra, "is not in the dictionary", "are not in the dictionary"),
                                  columns_text(missing, "is missing", "are missing"),
                                  "the columns are in another order" if not extra and not missing else "") if part)))
    if problems:
        return False, "%s." % "; ".join(problems[:5]) + (" And %d more." % (len(problems) - 5) if len(problems) > 5 else "")
    return True, "%d files, %d rows: every file has the columns the dictionary lists, and at least one row. Freshness is not checked." % (
        len(inputs), sum(entry.get("rows") or 0 for entry in inputs))


def checks(evidence, **_):
    items = items_of(evidence)
    bare = [item["item_id"] for item in items if not item.get("evidence")]
    if not items:
        return False, "No check produced an item."
    if bare:
        return False, "%s cite no row they read." % some(bare)
    return True, "%d items from %d checks, and each cites the rows it read." % (len(items), len((evidence or {}).get("checks") or []))


def classify(evidence, **_):
    items = items_of(evidence)
    ids = [item["item_id"] for item in items]
    odd = [item["item_id"] for item in items if item.get("state") not in ALL_STATES or not (item.get("rule") or {}).get("name")]
    twice = sorted({item_id for item_id in ids if ids.count(item_id) > 1})
    empty = [check["check_id"] for check in (evidence or {}).get("checks") or [] if not check.get("items")]
    counted = sum((evidence or {}).get("totals", {}).get("item_states", {}).values()) if evidence else 0
    if odd or twice or empty or counted != len(items):
        parts = [text for text in (
            "%s has no state or no rule" % some(odd) if odd else "", "%s appears twice" % some(twice) if twice else "",
            "check %s has no item" % some(empty) if empty else "",
            "the totals count %d items and the sheet has %d" % (counted, len(items)) if counted != len(items) else "") if text]
        return False, "; ".join(parts) + "."
    return True, "%d items, each in exactly one state, and each says which rule decided it." % len(items)


def findings(evidence, **_):
    flags = [item for item in items_of(evidence) if item.get("state") in MUST_EXPLAIN_STATES or item.get("state") == KNOWN_EXPLANATION]
    bare = [item["item_id"] for item in flags if not any(ref.get("file") and isinstance(ref.get("line"), int) for ref in item.get("evidence") or [])]
    if bare:
        return False, "%s cite no file and line." % some(bare)
    return True, "%d flags, each with a file and a line." % len(flags)


def chief(card, **values):
    """The job card caps the run, and the Chief has its skills: each of the library's skills with a schema.json (premarket/skills.py).

    values may hold `library`, the skills' schemas; without it the repo's own are read."""
    limits = (card or {}).get("run") if isinstance((card or {}).get("run"), dict) else {}
    missing = [key for key in LIMITS if not isinstance(limits.get(key), (int, float)) or isinstance(limits.get(key), bool) or limits.get(key) <= 0]
    if missing:
        return False, "The job card has no usable %s, so the run's time and cost are not capped by it." % some(missing)
    capped = "The run stops at %d turns, %d minutes and $%g (agent.json)" % (limits["max_turns"], limits["max_minutes"], limits["max_budget_usd"])
    library = values.get("library") or skills.load_library(REPO_ROOT)
    if library is None or not library.skills:
        return False, "%s, but the skill library is missing: the Chief has no schema to hold a finding to (.claude/skills/*/schema.json)." % capped
    return True, "%s, and the Chief has its %d skills, each with the form of its answer." % (capped, len(library.skills) + 1)


def cited(citation):
    return isinstance(citation, dict) and bool(citation.get("file")) and isinstance(citation.get("line"), int)


def investigate(findings_doc, **_):
    found = (findings_doc or {}).get("findings") or []
    bare = [str(f.get("finding_id") or "?") for f in found if not f.get("citations") or not all(cited(c) for c in f["citations"])]
    if not found:
        return False, "The agents wrote no finding."
    if bare:
        return False, "%s: a citation is missing its file or its line." % some(bare)
    return True, "%d findings, and every citation names a file and a line." % len(found)


def correlate(evidence, findings_doc, **_):
    threads = (evidence or {}).get("threads") or []
    bare = [thread["thread_id"] for thread in threads
            if not thread.get("edges_used") or not all(thread.get("sources", {}).get(item_id) for item_id in thread.get("item_ids") or [])]
    joined = [f for f in (findings_doc or {}).get("findings") or [] if len(f.get("item_ids") or []) > 1]
    thin = [str(f.get("finding_id") or "?") for f in joined
            if len({(c.get("file"), c.get("line")) for c in f.get("citations") or [] if cited(c)}) < len(f["item_ids"])]
    if bare or thin:
        return False, "; ".join(text for text in (
            "thread %s names no edge or no source for a member" % some(bare) if bare else "",
            "finding %s joins items but cites fewer rows than items" % some(thin) if thin else "") if text) + "."
    return True, "%d threads, each member with its own sources; %d joined findings cite a row for each item." % (len(threads), len(joined))


def cite(citation, **_):
    counts = (citation or {}).get("counts") or {}
    checked, resolved = counts.get("citations_checked", 0), counts.get("citations_resolved", 0)
    stray = counts.get("numbers_not_in_sources", 0)
    ok = bool(citation and citation.get("ok")) and checked == resolved and not stray
    if ok:
        return True, "%d of %d citations reopened and held; no number is missing from its source." % (resolved, checked)
    if citation and citation.get("status") == "out_of_date" and not citation.get("failures") and checked == resolved and not stray:
        return True, ("%d of %d citations reopened and held; no number is missing from its source. The findings are out of date, not wrong: "
                      "a setting moved after they were written." % (resolved, checked))
    return False, "%d of %d citations held and %d numbers are not in their source." % (resolved, checked, stray)


def drafts(drafts_list, routing, **_):
    owners = {route.get("owner") for route in ((routing or {}).get("routes") or {}).values() if isinstance(route, dict)}
    strange = [draft["owner"] for draft in drafts_list if draft.get("owner") not in owners]
    if strange:
        return False, "%s is not an owner in config/routing.json." % some(strange)
    return True, "%d drafts, and each owner is in the routing table." % len(drafts_list)


def approval(approvals, **_):
    records = [r for r in approvals or [] if isinstance(r, dict)]
    bare = [str(r.get("draft") or "?") for r in records if not (r.get("by") and r.get("at") and r.get("sha256") and r.get("decision"))]
    if bare:
        return False, "%s: a decision is missing its name, its time or the text it was made on." % some(bare)
    return True, "%d decisions, each with a name, a time and the fingerprint of the exact text." % len(records)


def recheck(changes, **_):
    missing = [heading for heading in CHANGES_HEADINGS if heading not in (changes or "")]
    if missing:
        return False, "changes.md has no %s section." % some([heading.lstrip("# ") for heading in missing])
    return True, "changes.md lists what was resolved, what is new, what changed state and what is still open."


# step number -> (what it checks, function, what it needs to have something to read)
STEPS = {
    1: ("The run record is saved", trigger, ("run",)),
    2: ("Every market has a phase", context, ("evidence",)),
    3: ("Columns and row counts match the dictionary", load, ("run",)),
    4: ("Each check shows the rows it read", checks, ("evidence",)),
    5: ("Every item has exactly one state, and none is skipped", classify, ("evidence",)),
    6: ("Every flag cites its file and line", findings, ("evidence",)),
    7: ("The run has a time and cost limit, and the Chief has its skills", chief, ("findings_doc",)),
    8: ("Every fact cites a file and line", investigate, ("findings_doc",)),
    9: ("Each link between findings names its evidence", correlate, ("findings_doc",)),
    10: ("Every number matches its source", cite, ("citation",)),
    11: ("The owner comes from the table", drafts, ("drafts_list",)),
    12: ("Name, time and exact text are recorded for every decision", approval, ("approvals",)),
    13: ("Only changes go forward on a recheck", recheck, ("changes",)),
}


def validate(n, **values):
    """{check, ok, detail} for step n, or None when it has nothing to read yet, or is not a step that has a check."""
    entry = STEPS.get(n)
    if entry is None or any(not values.get(name) for name in entry[2]):
        return None
    ok, detail = entry[1](**values)
    return {"check": entry[0], "ok": bool(ok), "detail": detail}
