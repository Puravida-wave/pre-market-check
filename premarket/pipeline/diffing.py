"""Step 15, recheck: what changed since the last run, item by item.

recheck <scenario>            brings the run up to date and reports what changed since the run before.
recheck <scenario_a> <b>      compares two scenarios (for example worst_case and worst_case_t2).
Either way the newer side is rebuilt from inputs/ now, never read from an old evidence.json.
--at HH:MM judges every market at that time of day: `recheck practice --at 14:15` shows what changed since 07:45.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

from premarket.core.atomic import parse_json
from premarket.pipeline.runner import fresh_evidence, scenario_problem
from premarket.core.states import COMPLETED, UNRESOLVED_STATES
from premarket.pipeline.steps import execute

ABSENT = "absent"


def index_items(evidence):
    return {item["item_id"]: item for check in evidence["checks"] for item in check["items"]}


def compare(evidence_a, evidence_b):
    """Return the four groups. Each entry is (item_id, state in a, state in b)."""
    a = index_items(evidence_a)
    b = index_items(evidence_b)
    resolved, new, changed, unchanged_open = [], [], [], []
    for item_id in list(b) + [i for i in a if i not in b]:
        before = a[item_id]["state"] if item_id in a else ABSENT
        after = b[item_id]["state"] if item_id in b else ABSENT
        if before == after:
            if after in UNRESOLVED_STATES:
                unchanged_open.append((item_id, before, after))
        elif before in UNRESOLVED_STATES and after == COMPLETED:
            resolved.append((item_id, before, after))
        elif before in (COMPLETED, ABSENT) and after in UNRESOLVED_STATES:
            new.append((item_id, before, after))
        else:
            changed.append((item_id, before, after))
    return {"resolved": resolved, "new": new, "changed": changed, "unchanged_open": unchanged_open}


def render(name_a, name_b, evidence_a, evidence_b, groups):
    items_b = index_items(evidence_b)

    def line(entry):
        item_id, before, after = entry
        item = items_b.get(item_id)
        text = "- `%s`: %s -> %s" % (item_id, before, after)
        if item is not None:
            text += ". Now: %s" % item["observed"]
            if item["needs_agent_review"]:
                text += " (flagged for agent review: completed is not necessarily fixed)"
        return text

    lines = ["# Changes since %s" % name_a, "",
             "Compared %s (trading date %s) with %s (trading date %s)." % (
                 name_a, evidence_a["trading_date"], name_b, evidence_b["trading_date"]),
             "Open means discrepancy, missing_evidence, technical_failure or not_yet_due.", ""]
    for title, key in (("Resolved (open -> completed)", "resolved"),
                       ("New (completed or absent -> open)", "new"),
                       ("Changed state", "changed")):
        lines.append("## %s: %d" % (title, len(groups[key])))
        lines.append("")
        lines.extend(line(entry) for entry in groups[key])
        if groups[key]:
            lines.append("")
    still_open = groups["unchanged_open"]
    lines.append("## Unchanged open items: %d" % len(still_open))
    lines.append("")
    if still_open:
        lines.append(", ".join("`%s` (%s)" % (item_id, state) for item_id, state, _ in still_open))
        lines.append("")
    return "\n".join(lines)


def command_recheck(args):
    if args.scenario_b is None:
        return recheck_since_last_run(args)
    return compare_two_scenarios(args)


def compare_two_scenarios(args):
    for name in (args.scenario_a, args.scenario_b):
        problem = scenario_problem(name, args.data_dir, args.config)
        if problem:
            print(problem, file=sys.stderr)
            return 2
    # Both sides are rebuilt from inputs/ now, never read from an old evidence.json.
    evidence_a = fresh_evidence(args.scenario_a, args.data_dir, args.out, args.config, args.phase, args.at)
    evidence_b = fresh_evidence(args.scenario_b, args.data_dir, args.out, args.config, args.phase, args.at)
    groups = compare(evidence_a, evidence_b)
    text = render(args.scenario_a, args.scenario_b, evidence_a, evidence_b, groups)
    target = Path(args.out) / args.scenario_b / ("changes_since_%s.md" % args.scenario_a)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(text)
    print("Written: %s" % target)
    return 0


def input_hashes(folder):
    return {path.name: hashlib.sha256(path.read_bytes()).hexdigest()[:12] for path in sorted(folder.glob("*.csv"))}


def recorded_run(run_json):
    """({file: sha256}, phase, at) of the run on record, or (None, None, None) when there is none."""
    try:
        record = parse_json(run_json.read_text(encoding="utf-8"))
        return {i["file"]: i["sha256"] for i in record["inputs"]}, record.get("phase"), record.get("at")
    except (OSError, ValueError, KeyError):
        return None, None, None


def history_evidence(folder):
    """(run id, evidence) of the most recent archived run that has an evidence sheet, or (None, None)."""
    history = folder / "history"
    for path in sorted((p for p in history.iterdir() if p.is_dir()), reverse=True) if history.is_dir() else []:
        try:
            return path.name, parse_json((path / "evidence.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
    return None, None


def recheck_since_last_run(args):
    scenario = args.scenario_a
    problem = scenario_problem(scenario, args.data_dir, args.config)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    folder = Path(args.out) / scenario
    recorded, recorded_phase, recorded_at = recorded_run(folder / "run.json")
    if (recorded is None or recorded != input_hashes(Path(args.data_dir) / scenario)
            or (recorded_phase, recorded_at) != (args.phase, args.at)):
        # New evidence has arrived since the run on record, or it was made for another phase or time of day:
        # run again. The old run goes to history first.
        run = execute(scenario, args.data_dir, args.out, args.config, args.phase, at=args.at)
        current, run_id = run.evidence, run.run_id
    else:
        current = fresh_evidence(scenario, args.data_dir, args.out, args.config, args.phase, args.at)
        run_id = parse_json((folder / "run.json").read_text(encoding="utf-8"))["run_id"]
    earlier_id, earlier = history_evidence(folder)
    target = folder / "changes.md"
    if earlier is None:
        text = ("# Changes since the run before\n\nThere is no earlier run to compare with. "
                "%s is the first run on record for %s.\n" % (run_id, scenario))
    else:
        text = render(earlier_id, run_id, earlier, current, compare(earlier, current))
    target.write_text(text, encoding="utf-8")
    print(text)
    print("Written: %s" % target)
    return 0
