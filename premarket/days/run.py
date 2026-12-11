"""A day's run, read from the files of runs/<day>/: its drafts and the parts the steps read, its history, its totals and the 16 steps with
a status each. Both apps read a run through this file. `app` is the data's holder: it has `root`, `inputs` and `runs` (the folders),
`scrub(text)`, `workflow()` and `agent.at_work_on(day)`. Nothing here decides a state, a citation or a score."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from premarket.review import board
from premarket.days import remembered, validation
from premarket.skills.adoption import decision_standing, latest_by_draft
from premarket.review.gate import approval_problems, out_of_date_detail, out_of_date_note
from premarket.days.reading import read_json, read_text
from premarket.core.states import KNOWN_EXPLANATION, MUST_EXPLAIN_STATES
from premarket.core.textutil import plural

FLAGGED = MUST_EXPLAIN_STATES + (KNOWN_EXPLANATION,)
# The statuses the board (premarket/review/board.py) gives a market that is open or due: the markets a person may decide hold or trade for. The other
# two, closed and not_due_yet, have nothing to hold or trade yet. premarket/practice/board.py says the same as `is_decidable`, and
# tests/unit/days/test_step_rows.py holds the two together.
DUE_STATUSES = ("not_ready", "ready_with_exceptions")
NO_NOTES_COMING = ("off", "unavailable", "over_budget")     # the agents' states in which no more of their words will come: a person decides on what code found
JUDGE_UNUSABLE = "judge.json is there and cannot be read as the judge's result."
DECISIONS_UNUSABLE = "board_decisions.json is there and cannot be read as a list of decisions."
BLOCKING_UNUSABLE = "config/blocking.json cannot be used, so the markets to decide cannot be listed."


def gate_of(app, name, draft_name):
    """Why a draft cannot be approved now: [] when it can (premarket/review/gate.py)."""
    return approval_problems(app.runs / name, app.inputs / name, app.root / "config", draft_name, name)


def read_drafts(folder):
    """The drafts of a run with the latest decision on each, and how that decision stands against the text now."""
    drafts_dir = folder / "drafts"
    if not drafts_dir.is_dir():
        return []
    latest = latest_by_draft(read_json(folder / "approvals.json"))
    found = []
    for path in sorted(drafts_dir.glob("*.md")):
        if not path.is_file() or path.is_symlink():
            continue
        try:
            data = path.read_bytes()
        except OSError:
            continue
        record = latest.get(path.stem)
        decision = None
        if record:
            decision = {"decision": record.get("decision"), "by": str(record.get("by") or ""),
                        "at": str(record.get("at") or ""), "note": str(record.get("note") or ""),
                        "standing": decision_standing(drafts_dir, record.get("draft"), record.get("sha256"))}
            if record.get("story_at"):
                decision["story_at"] = str(record["story_at"])   # the time of the story; `at` keeps the real UTC time
            if isinstance(record.get("role"), str) and record["role"]:
                decision["role"] = record["role"]                # the role the person had saved when they decided
            if isinstance(record.get("out_of_date"), dict):
                decision["out_of_date"] = record["out_of_date"]  # decided while the number check said other findings were out of date
        marks = read_json(drafts_dir / ("%s.marks.json" % path.stem))     # the judge's marks, when a person asked for them: advisory
        found.append({"name": path.name, "owner": path.stem, "text": data.decode("utf-8", "replace"),
                      "sha256": hashlib.sha256(data).hexdigest(), "decision": decision, "marks": marks if isinstance(marks, dict) else None})
    return found


def run_clock(record):
    """The time of day a run judged every market at, as its record says it, or None."""
    return (record.get("clock_utc") or record.get("at")) if isinstance(record, dict) else None


def read_history(folder):
    """The earlier runs of a day, newest first. `at` is the time of day the run judged every market at, when its record says."""
    found = []
    base = folder / "history"
    if base.is_dir():
        for path in base.iterdir():
            record = read_json(path / "run.json")
            if isinstance(record, dict):
                found.append({"run_id": str(record.get("run_id") or path.name),
                              "started_at": str(record.get("started_at") or ""), "phase": str(record.get("phase") or ""),
                              "at": run_clock(record)})
    found.sort(key=lambda entry: (entry["started_at"], entry["run_id"]), reverse=True)
    return found[:50]


def out_of_date_summary(citation):
    """The sentence for a number check that found the findings out of date: 'The findings are out of date: they were written under other
    settings (...), so 2 items no longer match the checks. Run the agent again.'"""
    sentence = str((citation.get("out_of_date") or {}).get("sentence") or "").strip()
    if sentence.startswith("The findings were written"):
        return "The findings are out of date: they were written" + sentence[len("The findings were written"):]
    return "The findings are out of date: " + (sentence or "they were written under other settings. Run the agent again.")


def changes_summary(text):
    """The one line that says what a recheck changed, from changes.md."""
    return changes_counts(text) or "changes.md is written."


def citation_outcome(citation):
    """(status, sentence) of the number check, as step 11 shows it: done, out_of_date or failed."""
    counts = citation.get("counts") or {}
    if citation.get("ok"):
        return "done", "%s of %s citations hold." % (counts.get("citations_resolved", 0), counts.get("citations_checked", 0))
    if citation.get("status") == "out_of_date" and not citation.get("failures"):
        return "out_of_date", out_of_date_summary(citation)   # not a failure: the rows and numbers hold, and a setting moved after the agents wrote
    return "failed", "The citation check failed with %s. Fix the findings and check again." % plural(
        len(citation.get("failures") or []), "problem")


def open_items(evidence):
    return [item for check in evidence["checks"] for item in check["items"] if item.get("state") in MUST_EXPLAIN_STATES]


def changes_counts(text):
    """'2 resolved, 1 new, 0 changed state' from the headings of changes.md, or None."""
    found = dict((key, int(number)) for key, number in re.findall(
        r"^## (Resolved|New|Changed state)[^\n]*?: (\d+)\s*$", text or "", re.MULTILINE))
    if len(found) < 3:
        return None
    return "%d resolved, %d new, %d changed state." % (found["Resolved"], found["New"], found["Changed state"])


@dataclass(frozen=True)
class Reads:
    """What the rows of the steps are made from: one day's files, each read once. `more` is what the validations and the last steps read
    besides these (premarket/days/validation.py): see `validated_by`."""

    app: Any
    name: str
    run: Optional[Dict[str, Any]]
    evidence: Optional[Dict[str, Any]]
    findings_there: bool
    citation: Optional[Dict[str, Any]]
    drafts: List[Dict[str, Any]]
    pack: Optional[str]
    changes: Optional[str]
    more: Dict[str, Any]

    def problem(self, key: str) -> Optional[str]:
        """The sentence that says a record this step stands on is there and cannot be read, or None."""
        return (self.more.get("problems") or {}).get(key)


Standing = Tuple[str, str]     # a step's status (idle, done, waiting, failed, out_of_date) and its sentence, which is "" when there is none


def ran_in_code(reads: Reads, n: int) -> Standing:
    """Steps 1 to 6: done once the run recorded the step, or the evidence sheet is there. The sentence is the one the run recorded."""
    recorded = {step.get("n"): step for step in (reads.run or {}).get("steps") or [] if isinstance(step, dict)}
    return ("done" if reads.evidence is not None or n in recorded else "idle"), str((recorded.get(n) or {}).get("summary") or "")


def chief(reads: Reads) -> Standing:
    """Step 7, Lead agent: done once the agent wrote findings.json."""
    if reads.findings_there:
        return "done", "The agent wrote findings.json."
    return "idle", ("The evidence sheet is ready. Start the agent to look into it." if reads.evidence is not None else "Run the checks first.")


def investigate(reads: Reads) -> Standing:
    """Step 8, Helpers investigate."""
    if not reads.findings_there:
        return "idle", ""
    if reads.evidence is None:
        return "done", ""
    streams = {check["stream"] for check in reads.evidence["checks"] if any(item.get("state") in MUST_EXPLAIN_STATES for item in check["items"])}
    return "done", "%s went to %s." % (plural(len(open_items(reads.evidence)), "open item"), plural(len(streams), "investigator"))


def correlate(reads: Reads) -> Standing:
    """Step 9, Link the findings."""
    if not reads.findings_there:
        return "idle", ""
    doc = read_json(reads.app.runs / reads.name / "findings.json")
    count = len(doc.get("findings") or []) if isinstance(doc, dict) and isinstance(doc.get("findings"), list) else 0
    return "done", "%s, from %s." % (plural(count, "finding"), plural(len((reads.evidence or {}).get("threads") or []), "candidate thread"))


def drafts_written(reads: Reads) -> Standing:
    """Step 10, Draft the message: done once there is a draft. A pack with no draft says nothing needed escalating, and the step stays idle."""
    if reads.drafts:
        return "done", "%d draft%s, one per owner. Send is disabled." % (len(reads.drafts), "" if len(reads.drafts) == 1 else "s")
    return "idle", "No drafts. Nothing needed escalating." if reads.pack else ""


def number_check(reads: Reads) -> Standing:
    """Step 11, Number check: done, out_of_date or failed, as the check left it."""
    return citation_outcome(reads.citation) if reads.citation is not None else ("idle", "")


def judge_counts(judge: Any) -> Optional[Dict[str, int]]:
    """{drafts, graded, passed_all, failed, errors, split} of a judge's result, as whole numbers, or None when `judge` is not one."""
    summary = judge.get("summary") if isinstance(judge, dict) else None
    keys = ("drafts", "graded", "passed_all", "failed", "errors", "split")
    if not isinstance(summary, dict) or not all(isinstance(summary.get(key), int) and not isinstance(summary.get(key), bool) for key in keys):
        return None
    return {key: summary[key] for key in keys}


def judges(reads: Reads) -> Standing:
    """Step 12, Judges: done only when the judge ran, and judge.json is the record of it. A mark is advice: no status here follows a mark."""
    if reads.problem("judge"):
        return "failed", reads.problem("judge")
    counts = judge_counts(reads.more.get("judge_doc"))
    if counts is None:
        return "idle", ""
    return "done", "%d of %s passed every question. %d failed, %d split, %d could not be graded. The marks are advice." % (
        counts["passed_all"], plural(counts["drafts"], "draft"), counts["failed"], counts["split"], counts["errors"])


def approval(reads: Reads) -> Standing:
    """Step 13, Approve the words: waiting until every draft has a decision that still covers its text."""
    if not reads.drafts:
        return "idle", ""
    decided = sum(1 for draft in reads.drafts if draft["decision"] and draft["decision"]["standing"] == "current")
    return ("done" if decided == len(reads.drafts) else "waiting"), "%d of %d drafts decided by a person. 0 sent." % (decided, len(reads.drafts))


def agents_are_through(reads: Reads) -> bool:
    """True when what the agents will write is written, or will not come: their findings are there, or they are off, unavailable or out of
    budget. The board is then as complete as it will be, and a person may decide on it."""
    return reads.findings_there or reads.more.get("agent_state") in NO_NOTES_COMING


def hold_or_trade(reads: Reads) -> Standing:
    """Step 14, Hold or trade: done once a person has decided every due market, and waiting once a person's turn has come. A market that is
    not due does not count, and a market decided twice counts once."""
    problem = reads.problem("decisions") or reads.problem("board")
    if problem:
        return "failed", problem
    due = reads.more.get("due")
    if not due:
        return "idle", ""
    decided = len({record.get("market") for record in reads.more.get("decisions") or [] if isinstance(record, dict)} & set(due))
    sentence = "%d of %s decided by a person." % (decided, plural(len(due), "due market"))
    if decided == len(due):
        return "done", sentence
    return ("waiting" if decided or agents_are_through(reads) else "idle"), sentence


def recheck(reads: Reads) -> Standing:
    """Step 15, Recheck: done once changes.md is written."""
    return ("done", changes_summary(reads.changes)) if reads.changes is not None else ("idle", "")


def remember(reads: Reads) -> Standing:
    """Step 16, Remember: done once the day has a case kept or an open issue a person approved in memory. The workshop's own examples are
    neither (premarket/days/remembered.py)."""
    if reads.problem("kept"):
        return "failed", reads.problem("kept")
    cases, issues = reads.more.get("cases") or 0, reads.more.get("issues") or []
    verb, pronoun = ("is", "it") if len(issues) == 1 else ("are", "them")
    sentences = ([] if not cases else ["%s kept, which the AI never reads." % plural(cases, "labelled case")]) + (
        [] if not issues else ["%s a person approved %s in memory for tomorrow. The AI reads %s and never writes %s." % (
            plural(len(issues), "open issue"), verb, pronoun, pronoun)])
    return ("done", " ".join(sentences)) if sentences else ("idle", "")


def nothing_yet(reads: Reads) -> Standing:
    return "idle", ""


# step number (workflow.json's) -> how the step stands. Steps 1 to 6 are `ran_in_code`.
STANDING_OF: Dict[int, Callable[[Reads], Standing]] = {
    7: chief, 8: investigate, 9: correlate, 10: drafts_written, 11: number_check, 12: judges, 13: approval, 14: hold_or_trade, 15: recheck,
    16: remember,
}


def step_row(reads: Reads, step: Dict[str, Any]) -> Dict[str, Any]:
    """The row of one step of workflow.json: its status and sentence, and its validation when there is something to check."""
    n = step["n"]
    status, summary = ran_in_code(reads, n) if n <= 6 else STANDING_OF.get(n, nothing_yet)(reads)
    row = {"n": n, "key": step["key"], "name": step["name"], "who": step["who"], "status": status, "summary": summary}
    checked = validation.validate(n, run=reads.run, evidence=reads.evidence, citation=reads.citation, changes=reads.changes,
                                  drafts_list=reads.drafts, **reads.more)
    if checked is not None:
        row["validation"] = checked
    return row


def step_rows(app, name, run, evidence, findings_there, citation, drafts, pack, changes, validated=None):
    """The 16 steps with a status, a sentence and, when there is something to check, a validation each, from the files only.

    `validated` is what the validations and the last steps read besides the run and the evidence (premarket/days/validation.py, `validated_by`)."""
    reads = Reads(app, name, run, evidence, findings_there, citation, drafts, pack, changes, validated or {})
    rows = [step_row(reads, step) for step in app.workflow()["steps"]]
    mode = app.agent.at_work_on(name)
    if mode is not None:
        target = next((row for row in rows if (row["key"] == "recheck" if mode == "recheck" else row["status"] != "done")), None)
        if target is not None:
            target["status"] = "active"
    return rows


def read_parts(app, name, folder):
    """The files of a run that the steps and the run screen read besides the run and the evidence, each read once: findings, the number
    check, the pack, the changes, the scorecard, the judge, the path check and the drafts with what gates each of them."""
    drafts = read_drafts(folder)
    for draft in drafts:
        draft["blocked"] = [app.scrub(text) for text in gate_of(app, name, draft["name"])]
        note = out_of_date_note(app.runs / name, app.inputs / name, app.root / "config", draft["name"])
        draft["out_of_date_note"] = app.scrub(note) if note else None    # beside a draft that can be decided while others are out of date
        draft["out_of_date_detail"] = [app.scrub(text) for text in out_of_date_detail(app.runs / name, app.root / "config", draft["name"])]
    citation = read_json(folder / "citation_check.json")
    return {"findings": read_json(folder / "findings.json"), "findings_there": (folder / "findings.json").is_file(),
            "citation": citation if isinstance(citation, dict) else None, "pack": read_text(folder / "readiness_pack.md"),
            "changes": read_text(folder / "changes.md"), "card": read_text(folder / "scorecard.md"),
            "judge": read_json(folder / "judge.json"), "path": read_json(folder / "path.json"), "drafts": drafts}


def due_markets(app, evidence):
    """The mics of the markets of the board that a person may decide hold or trade for now: the ones it lists as open or due. Raises
    board.BoardError when config/blocking.json cannot be used."""
    markets = board.build_board(app.root / "config", evidence, None, [], {}, "")["markets"]
    return [market["mic"] for market in markets if market["status"] in DUE_STATUSES]


def records_of(app, name, evidence, judge):
    """What steps 12, 14 and 16 stand on besides the run, each read once: the judge's result, the hold or trade decisions, the markets
    due for one, the cases kept and the open issues approved, and the agents' state. A record that is there and cannot be read is not left
    out as if it were empty: `problems` says which, in a sentence, and its step says failed."""
    folder = app.runs / name
    found: Dict[str, Any] = {"judge_doc": judge if judge_counts(judge) else None, "agent_state": board.agent_status(folder)["state"]}
    problems: Dict[str, str] = {}
    if (folder / "judge.json").is_file() and found["judge_doc"] is None:
        problems["judge"] = JUDGE_UNUSABLE
    try:
        found["decisions"] = board.read_decisions(folder)
    except board.BoardError:
        problems["decisions"] = DECISIONS_UNUSABLE
    if evidence is not None:
        try:
            found["due"] = due_markets(app, evidence)
        except board.BoardError:
            problems["board"] = BLOCKING_UNUSABLE
    try:
        found["cases"], found["issues"] = remembered.cases_of(app.root, name), remembered.open_issues_of(app.root, name)
    except remembered.Unreadable as problem:
        problems["kept"] = str(problem)
    return dict(found, problems=problems)


def validated_by(app, name, evidence, parts):
    """Everything the validations and the last steps read besides the run and the evidence, from the files, each read once."""
    findings = parts["findings"]
    return dict({"dictionary": read_json(app.root / "config" / "dictionary.json"), "headers": validation.input_headers(app.inputs / name),
                 "card": read_json(app.root / "agent.json"), "findings_doc": findings if isinstance(findings, dict) else None,
                 "routing": read_json(app.root / "config" / "routing.json"), "approvals": read_json(app.runs / name / "approvals.json")},
                **records_of(app, name, evidence, parts["judge"]))


def steps_of(app, name, run, evidence, parts):
    """The 16 step rows of a day, from the run, the evidence and the parts that read_parts read."""
    return step_rows(app, name, run, evidence, parts["findings_there"], parts["citation"], parts["drafts"], parts["pack"], parts["changes"],
                     validated=validated_by(app, name, evidence, parts))


def run_totals(app, name, evidence):
    """What a run found, in numbers: items, item states, flags, checks, what needs a look and how many files the day has."""
    totals = evidence.get("totals") or {}
    flagged = sum(1 for check in evidence["checks"] for item in check["items"] if item.get("state") in FLAGGED)
    return {"items": totals.get("items"), "item_states": totals.get("item_states") or {}, "flags": flagged, "checks": totals.get("checks"),
            "needs_attention": totals.get("needs_attention"), "needs_agent_review": totals.get("needs_agent_review"),
            "files": sum(1 for p in (app.inputs / name).glob("*.csv") if p.is_file())}
