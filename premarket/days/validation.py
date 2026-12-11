"""Validation on every step: what a step checked about itself, and whether it passed.

Each pipeline step that has something to check carries `validation: {check, ok, detail}` in the run state. `check` says
what was checked, in the words of the desk's list ("Every flag cites its file and line"), `ok` says whether it held, and
`detail` says what was seen, with the ids of anything that did not hold. A step with nothing to read yet has none, and a step
that does not exist (a 17th, for one) is never invented.

Code only: each function reads plain values the run already wrote and returns (ok, detail). Nothing here writes a file.
"""
from __future__ import annotations

from pathlib import Path

from premarket.review import board
from premarket.core import csvio
from premarket.skills import skills
from premarket.core.states import ALL_STATES, KNOWN_EXPLANATION, MUST_EXPLAIN_STATES
from premarket.core.textutil import and_list, plural

REPO_ROOT = Path(__file__).resolve().parents[2]
CHANGES_HEADINGS = ("## Resolved", "## New", "## Changed state", "## Unchanged open items")
LIMITS = ("max_turns", "max_minutes", "max_budget_usd")


def input_headers(folder):
    """{file name: [column names]} for the CSV files of one day's inputs, read from their header record (premarket/core/csvio.py). A file that
    cannot be read has none: step 3 says which could not be read."""
    headers = {}
    for path in sorted(Path(folder).glob("*.csv")):
        try:
            first = next(csvio.records(path.read_bytes()), None)
        except (OSError, csvio.BadCell):
            continue
        headers[path.name] = csvio.column_names(first.cells) if first else []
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
    return True, "%s, each with a phase: %s." % (
        plural(len(markets), "market"), ", ".join("%s %s" % (market.get("mic"), market.get("phase")) for market in markets))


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
    return True, "%s, %s: every file has the columns the dictionary lists, and at least one row. Freshness is not checked." % (
        plural(len(inputs), "file"), plural(sum(entry.get("rows") or 0 for entry in inputs), "row"))


def checks(evidence, **_):
    items = items_of(evidence)
    bare = [item["item_id"] for item in items if not item.get("evidence")]
    if not items:
        return False, "No check produced an item."
    if bare:
        return False, "%s cite no row they read." % some(bare)
    return True, "%s from %s, and each cites the rows it read." % (plural(len(items), "item"), plural(len((evidence or {}).get("checks") or []), "check"))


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
            "the totals count %s and the sheet has %d" % (plural(counted, "item"), len(items)) if counted != len(items) else "") if text]
        return False, "; ".join(parts) + "."
    return True, "%s, each in exactly one state, and each says which rule decided it." % plural(len(items), "item")


def findings(evidence, **_):
    flags = [item for item in items_of(evidence) if item.get("state") in MUST_EXPLAIN_STATES or item.get("state") == KNOWN_EXPLANATION]
    bare = [item["item_id"] for item in flags if not any(ref.get("file") and isinstance(ref.get("line"), int) for ref in item.get("evidence") or [])]
    if bare:
        return False, "%s cite no file and line." % some(bare)
    return True, "%s, each with a file and a line." % plural(len(flags), "flag")


def chief(card, **values):
    """The job card caps the run, and the Chief has its skills: each of the library's skills with a schema.json (premarket/skills/skills.py).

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
    return True, "%s, and every citation names a file and a line." % plural(len(found), "finding")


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
    return True, "%s, each member with its own sources; %s %s a row for each item." % (
        plural(len(threads), "thread"), plural(len(joined), "joined finding"), "cites" if len(joined) == 1 else "cite")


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
    return False, "%d of %d citations held and %s %s." % (
        resolved, checked, plural(stray, "number"), "is not in its source" if stray == 1 else "are not in their source")


def drafts(drafts_list, routing, **_):
    owners = {route.get("owner") for route in ((routing or {}).get("routes") or {}).values() if isinstance(route, dict)}
    strange = [draft["owner"] for draft in drafts_list if draft.get("owner") not in owners]
    if strange:
        return False, "%s is not an owner in config/routing.json." % some(strange)
    return True, "%s, and each owner is in the routing table." % plural(len(drafts_list), "draft")


def mark_gap(name, mark, criteria):
    """Why the marks of one draft are not complete, as a clause, or None when they are."""
    if mark.get("status") != "graded":
        return None if mark.get("errors") else "%s has no marks and no reason" % name
    left = [question for question in criteria if question not in {result.get("id") for result in mark.get("results") or []}]
    return "%s has no mark for %s" % (name, and_list(left)) if left else None


def judge(judge_doc, drafts_list=None, **_):
    """The judge's marks are complete, and, when the drafts are given, they are of the drafts as they are now. A mark that says a draft
    failed is a result, not a fault of the step."""
    criteria = [question.get("id") for question in judge_doc.get("criteria") or [] if isinstance(question, dict)]
    marks = {mark.get("name"): mark for mark in judge_doc.get("drafts") or [] if isinstance(mark, dict)}
    parts = [gap for gap in (mark_gap(name, mark, criteria) for name, mark in marks.items()) if gap]
    if drafts_list is not None:
        now = {draft.get("name"): draft.get("sha256") for draft in drafts_list}
        parts += ["%s was changed after the judge marked it" % name for name, mark in marks.items() if name in now and now[name] != mark.get("sha256")]
        parts += ["%s is no longer a draft, so its marks are of nothing" % name for name in marks if name not in now]
        parts += ["%s has not been marked" % name for name in now if name not in marks]
    if parts:
        return False, "; ".join(parts) + "."
    return True, "%s, and each has its marks or the reason it has none, on the text as it is now." % plural(len(marks), "draft")


def approval(approvals, **_):
    records = [r for r in approvals or [] if isinstance(r, dict)]
    bare = [str(r.get("draft") or "?") for r in records if not (r.get("by") and r.get("at") and r.get("sha256") and r.get("decision"))]
    if bare:
        return False, "%s: a decision is missing its name, its time or the text it was made on." % some(bare)
    return True, "%s, each with a name, a time and the fingerprint of the exact text." % plural(len(records), "decision")


def hold_or_trade(decisions, **_):
    records = [r for r in decisions or [] if isinstance(r, dict)]
    bare = [str(r.get("market") or "?") for r in records
            if not (r.get("market") and r.get("decision") in board.DECISION_WORDS and r.get("by") and (r.get("at") or r.get("recorded_at")))]
    if bare:
        return False, "%s: a decision is missing its market, its word, its name or its time." % some(bare)
    return True, "%s, each with a market, hold or trade, a name and a time." % plural(len(records), "decision")


def recheck(changes, **_):
    missing = [heading for heading in CHANGES_HEADINGS if heading not in (changes or "")]
    if missing:
        return False, "changes.md has no %s section." % some([heading.lstrip("# ") for heading in missing])
    return True, "changes.md lists what was resolved, what is new, what changed state and what is still open."


def remember(issues, **_):
    records = [r for r in issues or [] if isinstance(r, dict)]
    bare = [str(r.get("issue_id") or "?") for r in records if not (r.get("text") and r.get("approved_by") and r.get("approved_at"))]
    if bare:
        return False, "%s: an open issue is missing its text, its approver or the time it was approved." % some(bare)
    return True, "%s, each with its text and the name and time of the person who approved it." % plural(len(records), "open issue")


# step number (workflow.json's) -> (what it checks, function, what it needs to have something to read)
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
    10: ("The owner comes from the table", drafts, ("drafts_list",)),
    11: ("Every number matches its source", cite, ("citation",)),
    12: ("Every draft has its marks, on the text as it is now", judge, ("judge_doc",)),
    13: ("Name, time and exact text are recorded for every decision", approval, ("approvals",)),
    14: ("Every decision names the market, hold or trade, a person and a time", hold_or_trade, ("decisions",)),
    15: ("Only changes go forward on a recheck", recheck, ("changes",)),
    16: ("Every open issue names who approved it, and when", remember, ("issues",)),
}


def validate(n, **values):
    """{check, ok, detail} for step n, or None when it has nothing to read yet, or is not a step that has a check."""
    entry = STEPS.get(n)
    if entry is None or any(not values.get(name) for name in entry[2]):
        return None
    ok, detail = entry[1](**values)
    return {"check": entry[0], "ok": bool(ok), "detail": detail}
