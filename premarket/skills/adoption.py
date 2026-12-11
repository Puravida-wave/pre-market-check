"""Adoption: does anyone use this agent, and what does it need to leave the workshop?

Agents built in a workshop usually die there: built, never used, never handed on. Two commands:

    usage      is the agent alive? Counted only from what the runs left in runs/
    handover   the note for the people who would put it into production: what Engineering must add to each step of the
               pipeline, built only from this repo

Everything here is read from files. A missing key on the card counts as empty.
"""
from __future__ import annotations

import bisect
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from premarket.core.atomic import read_json

NOT_FILLED_IN = "(not filled in yet)"
DEFAULT_DORMANT_DAYS = 5
SCORE_LINES = ("Engine", "Findings", "States", "Owners", "Blocking", "Links", "Reviews")


# ---- reading ---------------------------------------------------------------------------------------
def read_card(root):
    """(card, note). The card is a dict even when agent.json is missing or broken: every key is then empty."""
    path = Path(root) / "agent.json"
    if not path.is_file():
        return {}, "agent.json not found: the card is empty."
    card = read_json(path)
    if not isinstance(card, dict):
        return {}, "agent.json is not valid JSON: the card is empty."
    return card, None


def text_of(value):
    """A card value as one line of text, or '' when it is empty."""
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return ", ".join(text_of(item) for item in value if text_of(item))
    return str(value).strip()


def job_of(card):
    return card.get("job") if isinstance(card.get("job"), dict) else {}


def parse_time(text):
    """An ISO time like 2026-11-04T07:30:00Z as an aware UTC datetime, or None. Every day count uses UTC days."""
    try:
        moment = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment.replace(tzinfo=timezone.utc) if moment.tzinfo is None else moment.astimezone(timezone.utc)


def as_number(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    try:
        return float(str(value).strip())
    except ValueError:
        return None


# ---- usage --------------------------------------------------------------------------------------------
def run_records(runs):
    """Every run on record: runs/<scenario>/run.json and runs/<scenario>/history/*/run.json. A run is counted once per run id."""
    found, seen = [], set()
    for path in sorted(Path(runs).glob("*/run.json")) + sorted(Path(runs).glob("*/history/*/run.json")):
        record = read_json(path)
        if not isinstance(record, dict):
            continue
        scenario = str(record.get("scenario") or path.parents[0 if path.parent.parent == Path(runs) else 2].name)
        run_id = record.get("run_id") or "%s:%s" % (scenario, path)
        if run_id in seen:
            continue
        seen.add(run_id)
        moment = parse_time(record.get("started_at") or record.get("finished_at") or "")
        found.append({"run_id": run_id, "scenario": scenario, "at": moment})
    return found


def draft_file(drafts_dir, name):
    """The draft file a decision names, or None when it is gone. 'ATI' and 'ATI.md' name the same draft."""
    folder, name = Path(drafts_dir), Path(str(name or "")).name
    if name and (folder / name).is_file():
        return folder / name
    if name and folder.is_dir():
        for path in sorted(folder.iterdir()):
            if path.is_file() and path.stem == Path(name).stem:
                return path
    return None


def decision_standing(drafts_dir, draft_name, stored_sha256):
    """How a recorded decision stands against the draft as it is now.

    "current": the stored sha256 equals the sha256 of the draft file now. Only this counts as decided.
    "changed": the draft file is there but its text is not what the person decided on.
    "gone": the draft file no longer exists.
    The usage count and the run canvas both use this one rule."""
    path = draft_file(drafts_dir, draft_name)
    try:
        now = hashlib.sha256(path.read_bytes()).hexdigest() if path is not None else None
    except OSError:
        now = None
    if now is None:
        return "gone"
    return "current" if str(stored_sha256 or "").strip().lower() == now else "changed"


def latest_by_draft(records):
    """{draft name without extension: the last record on it}. records is the list in one approvals.json."""
    latest = {}
    for record in records if isinstance(records, list) else []:
        if isinstance(record, dict) and record.get("draft"):
            latest[Path(str(record["draft"])).stem] = record
    return latest


def all_decisions(runs):
    """Every decision ever recorded, in file order: [{scenario, draft, file, decision, by, at, sha256, folder}].
    folder is where the draft files are."""
    found = []
    for path in sorted(Path(runs).glob("*/approvals.json")):
        records = read_json(path)
        for record in records if isinstance(records, list) else []:
            if not isinstance(record, dict) or not record.get("draft"):
                continue
            found.append({"scenario": path.parent.name, "draft": Path(str(record["draft"])).stem,
                          "file": str(record["draft"]), "decision": record.get("decision"),
                          "by": str(record.get("by") or "").strip(), "at": parse_time(record.get("at") or ""),
                          "sha256": record.get("sha256"), "folder": path.parent})
    return found


def decisions(runs):
    """The latest decision on each draft of each run, each with its standing now (current, changed or gone)."""
    latest = {}
    for record in all_decisions(runs):
        latest[(str(record["folder"]), record["draft"])] = dict(record)
    for record in latest.values():
        record["standing"] = decision_standing(record["folder"] / "drafts", record["file"], record["sha256"])
    return list(latest.values())


def drafts_written(runs):
    return {(folder.parent.name, path.stem) for folder in Path(runs).glob("*/drafts") if folder.is_dir()
            for path in folder.iterdir() if path.is_file()}


def findings_raised(runs):
    total = 0
    for path in Path(runs).glob("*/findings.json"):
        document = read_json(path)
        findings = document.get("findings") if isinstance(document, dict) else None
        total += len(findings) if isinstance(findings, list) else 0
    return total


def weekdays_since(last, today):
    """Weekdays after `last` up to and including `today`: how many trading days have gone by without a run."""
    count, day = 0, last
    while day < today:
        day += timedelta(days=1)
        if day.weekday() < 5:
            count += 1
    return count


def verdict_line(runs, decided, last_run, last_decision, today, dormant_days, days=None, runs_outside=0):
    """The one verdict line. The order matters: never used, run but not used, dormant, alive.

    runs and decided are what counts. last_decision is the latest decision of any kind on record. With a window
    (days), runs_outside is how many runs there are on record in all, so an empty window is dormant, not never used."""
    if not runs:
        if days is not None and runs_outside:
            return "dormant: no run in the last %d days" % days
        return "never used: built, but no run on record"
    if not decided:
        return "run but not used: no draft has been decided by a person"
    if last_run is not None and weekdays_since(last_run.date(), today) >= dormant_days:
        return "dormant: no run in the last %d trading days" % dormant_days
    if last_decision is not None and weekdays_since(last_decision.date(), today) >= dormant_days:
        return "dormant: no draft decided by a person in the last %d trading days" % dormant_days
    return "alive: last run %s, last decision %s" % (
        last_run.date().isoformat() if last_run else "unknown",
        last_decision.date().isoformat() if last_decision else "unknown")


def days_used(run_times, decision_times):
    """How many days had a run and a decision by a person.

    A decision belongs to the day of the latest run at or before it, so a run at 23:00Z and a decision at 00:10Z
    the next morning are one day. A decision with no earlier run belongs to no day. run_times must be sorted."""
    used = set()
    for moment in decision_times:
        position = bisect.bisect_right(run_times, moment) - 1
        if position >= 0:
            used.add(run_times[position].date())
    return len(used)


def usage_facts(root, today=None, days=None):
    """Everything `usage` reports, as a dictionary. today and days make it testable."""
    root = Path(root)
    runs_dir = root / "runs"
    card, _ = read_card(root)
    today = today or datetime.now(timezone.utc).date()
    records = run_records(runs_dir)
    runs_outside = len(records)
    history = all_decisions(runs_dir)  # every decision ever recorded: history is history
    latest = decisions(runs_dir)  # the latest on each draft, with its standing against the draft now
    written = drafts_written(runs_dir)
    if days is not None:
        since = datetime.combine(today - timedelta(days=days), datetime.min.time(), timezone.utc)
        records = [r for r in records if r["at"] is not None and r["at"] >= since]
        history = [d for d in history if d["at"] is not None and d["at"] >= since]
        latest = [d for d in latest if d["at"] is not None and d["at"] >= since]
    # Only a decision whose sha256 still equals the draft counts as decided. An edited draft is waiting again.
    decided = [d for d in latest if d["standing"] == "current"]
    changed = [d for d in latest if d["standing"] == "changed"]
    times = sorted(r["at"] for r in records if r["at"] is not None)
    history_times = sorted(d["at"] for d in history if d["at"] is not None)
    decided_keys = {(d["scenario"], d["draft"]) for d in decided}   # a draft is waiting or decided
    dormant = as_number(card.get("dormant_after_trading_days"))
    dormant_days = int(dormant) if dormant and dormant > 0 else DEFAULT_DORMANT_DAYS
    minutes = as_number(job_of(card).get("minutes_today"))
    target = as_number(job_of(card).get("target_minutes_after"))
    span_days = ((times[-1].date() - times[0].date()).days + 1) if times else 0
    return {
        "runs": len(records), "first": times[0] if times else None, "last": times[-1] if times else None,
        "days_with_runs": len({t.date() for t in times}), "span_days": span_days,
        # a day counts as used when it has a run and a decision by a person: the job card's own definition
        "days_used": days_used(times, history_times),
        "scenarios": sorted({r["scenario"] for r in records}),
        "findings": findings_raised(runs_dir), "drafts_written": len(written),
        "decided": decided, "approved": sum(1 for d in decided if d["decision"] == "approved"),
        "rejected": sum(1 for d in decided if d["decision"] == "rejected"),
        "by": sorted({d["by"] for d in decided if d["by"]}), "changed": len(changed),
        "waiting": len(written - decided_keys), "minutes_today": minutes, "target_minutes_after": target,
        "dormant_days": dormant_days, "days": days,
        "verdict": verdict_line(records, decided, times[-1] if times else None,
                                history_times[-1] if history_times else None, today, dormant_days,
                                days=days, runs_outside=runs_outside),
    }


def day_text(moment):
    return moment.date().isoformat() if moment else "none"


def target_line(facts):
    """The job card's target, next to the estimate, so the owner can see whether the morning really got shorter."""
    target, minutes = facts.get("target_minutes_after"), facts.get("minutes_today")
    if target is None or minutes is None or minutes <= 0:
        return []
    return ["- Target from the job card: %g minutes a morning for a person, down from %g" % (target, minutes)]


def render_usage(facts):
    runs, minutes = facts["runs"], facts["minutes_today"]
    per_day = "%.1f" % (runs / facts["span_days"]) if facts["span_days"] else "none yet"
    if minutes is None or minutes <= 0:
        handed_back = "unknown (the job card does not say how many minutes the job takes today)"
    elif not facts["days_used"]:
        handed_back = "none yet: no day has both a run and a decision by a person"
    else:
        # Counted per day, never per run: ten reruns in one morning hand back one morning's checks, not ten.
        handed_back = "at most about %g minutes: %d day%s with a run and a decision x %g minutes from the job card " \
                      "(an upper bound, not measured)" % (facts["days_used"] * minutes, facts["days_used"],
                                                          "" if facts["days_used"] == 1 else "s", minutes)
    window = "the last %d days" % facts["days"] if facts["days"] is not None else "all time"
    mismatch = []
    if facts["changed"]:
        mismatch = ["- Approvals that no longer match the draft: %d (the text changed after it was decided)"
                    % facts["changed"]]
    lines = [
        "# Is this agent alive?", "",
        "Counted from what the runs left in runs/ (%s)." % window, "",
        "- Runs recorded: %d (first %s, last %s)" % (runs, day_text(facts["first"]), day_text(facts["last"])),
        "- Runs per day: %s (on %d of %d days)" % (per_day, facts["days_with_runs"], facts["span_days"]),
        "- Scenarios run: %s" % (", ".join(facts["scenarios"]) or "none"),
        "- Findings raised: %d" % facts["findings"],
        "- Drafts written: %d" % facts["drafts_written"],
        "- Drafts decided by a person: %d (%d approved, %d rejected; by %s)" % (
            len(facts["decided"]), facts["approved"], facts["rejected"], ", ".join(facts["by"]) or "nobody"),
        "- Drafts still waiting: %d" % facts["waiting"]] + mismatch + [
        "- Estimated minutes handed back: %s" % handed_back] + target_line(facts) + [
        "", "**Verdict: %s**" % facts["verdict"], ""]
    return "\n".join(lines)


def command_usage(args):
    facts = usage_facts(args.root, days=args.days)
    text = render_usage(facts)
    target = Path(args.root) / "runs" / "usage.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(text)
    print("Written: %s" % target)
    return 0


# ---- handover -----------------------------------------------------------------------------------------
def placeholders(root):
    """[(file, key, value)] for every config value whose _source or _readme says placeholder."""
    rows = []
    for path in sorted((Path(root) / "config").glob("*.json")):
        document = read_json(path)
        if not isinstance(document, dict):
            continue
        name = "config/%s" % path.name
        if "placeholder" in str(document.get("_readme", "")).lower():
            rows.append((name, "_readme (the whole file)", "says placeholder"))
        for section, values in document.items():
            if section.startswith("_") or not isinstance(values, dict):
                continue
            if "placeholder" in str(values.get("_source", "")).lower():
                for key, value in values.items():
                    if not key.startswith("_"):
                        rows.append((name, "%s.%s" % (section, key), json.dumps(value)))
    return rows


# A score is digits over digits on its own, like 18/18. A path such as evals/2026/11 is not a score.
SCORE = re.compile(r"(?<![\w/.-])\d+/\d+(?![\w/.-])")


UNSEEN_DAY = "held_out"     # a day nobody has tuned against: its scores stay unseen, and the agent reads the note this feeds


def scorecards(runs):
    """{scenario: [score lines]} from runs/<scenario>/scorecard.md. Only lines that carry a score like 18/18. The unseen day is left out:
    the handover note goes where the agent may read it, and the guard keeps the agent from that day's scorecard."""
    found = {}
    for path in sorted(Path(runs).glob("*/scorecard.md")):
        if path.parent.name == UNSEEN_DAY:
            continue
        lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()
                 if line.strip().startswith(SCORE_LINES) and SCORE.search(line)]
        found[path.parent.name] = lines
    return found


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(str(cell).replace("|", "/") for cell in row) + " |" for row in rows]
    return out


def render_handover(root):
    root = Path(root)
    card, note = read_card(root)
    job = job_of(card)
    workflow = read_json(root / "workflow.json") or {}
    facts = usage_facts(root)

    def value(item):
        return text_of(item) or NOT_FILLED_IN

    lines = ["# Handover: %s" % (text_of(card.get("name")) or "the agent"), "",
             "Built only from what is in the repo. Everything marked TO FILL, or not filled in yet, is a question "
             "for the people taking this on.", ""]
    if note:
        lines += [note, ""]
    lines += ["## The job", "",
              "- Purpose: %s" % value(card.get("purpose")),
              "- Replaces: %s" % value(job.get("replaces")),
              "- Done by today: %s" % value(job.get("done_by_today")),
              "- Minutes a person spends today: %s" % value(job.get("minutes_today")),
              "- Target minutes after go-live: %s" % value(job.get("target_minutes_after")),
              "- Runs when: %s" % value(job.get("runs_when")),
              "- Ready by: %s" % value(job.get("ready_by")),
              "- If it is late: %s" % value(job.get("if_late")),
              "- Read by: %s" % value(job.get("reader")),
              "- Delivered to: %s" % value(job.get("delivered_to")),
              "- Decision it feeds: %s" % value(job.get("decision_it_feeds")), "",
              "## Who", "",
              "- Owner: %s" % value(card.get("owner")),
              "- Deputy owner: %s" % value(card.get("deputy_owner")),
              "- Built by: %s" % value(card.get("built_by")), "",
              "## What Engineering must add, step by step", ""]
    rows = [("%s %s" % (step.get("n"), step.get("name")), step.get("who"), text_of(step.get("production")) or "TO FILL")
            for step in workflow.get("steps", [])]
    lines += table(["Step", "Who", "What Engineering must add"], rows)
    lines += ["", "## Placeholders to replace", ""]
    found = placeholders(root)
    lines += table(["File", "Key", "Value"], found) if found else ["None found."]
    lines += ["", "## Latest scorecards", ""]
    cards = scorecards(root / "runs")
    if cards:
        for scenario, score_lines in cards.items():
            lines.append("**%s**" % scenario)
            lines += ["- %s" % entry for entry in score_lines] or ["- (no scored lines)"]
    else:
        lines.append("No scorecard on record.")
    lines += ["", "## Is it used?", "", "- Verdict: %s" % facts["verdict"],
              "- Runs recorded: %d, drafts decided by a person: %d" % (facts["runs"], len(facts["decided"])), "",
              "## Next actions", ""]
    actions = [a for a in card.get("next_actions") or [] if isinstance(a, dict)]
    lines += table(["What", "Owner", "By"], [(text_of(a.get("what")), text_of(a.get("owner")), text_of(a.get("by_date")))
                                              for a in actions]) if actions else ["None recorded."]
    lines.append("")
    return "\n".join(lines)


def write_handover(root):
    """Write runs/handover.md without printing. Returns (the path, the text)."""
    target = Path(root) / "runs" / "handover.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    text = render_handover(root)
    target.write_text(text, encoding="utf-8")
    return target, text


def command_handover(args):
    target, _ = write_handover(args.root)
    print("Handover note written: %s" % target)
    return 0
