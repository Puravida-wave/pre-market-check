"""score: compare the engine, and the agent if it has written findings, with the golden files.

The scorecard is the result. This command always exits 0.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from pathlib import Path

from premarket.core.atomic import parse_json
from premarket.days.reading import SCORED_RUN
from premarket.pipeline.runner import REPO_ROOT, build_evidence, recorded_at, scenario_problem
from premarket.core.settings import holder_of, read_settings_file


def load_json(path):
    return parse_json(Path(path).read_text(encoding="utf-8"))


def repo_path(path, roots):
    """A path as the repo names it, like evals/golden/practice.engine.json. Never an absolute path of this machine.

    A relative path stays as it was given. An absolute one is shown from the first root that holds it. If no root
    does, only the last two parts are shown."""
    path = Path(path)
    if not path.is_absolute():
        return path.as_posix()
    resolved = path.resolve()
    for root in roots:
        try:
            return resolved.relative_to(Path(root).resolve()).as_posix()
        except ValueError:
            continue
    return "/".join(resolved.parts[-2:])


def score_engine(evidence, golden):
    """Compare check states and item states. Returns a dict of counts and mismatches.

    A key may carry `unbuilt`: the answers of the engine with the approval-ratio rule taken out, to be built by hand
    (`lab unbuild 3`). The engine must match one whole set of answers, the finished one or the unbuilt one, and never a mix."""
    scored = compare_states(evidence, golden)
    unbuilt = golden.get("unbuilt")
    if scored["wrong"] and unbuilt:
        alternative = compare_states(evidence, unbuilt)
        if not alternative["wrong"]:
            alternative["unbuilt"] = True
            return alternative
    return scored


def compare_states(evidence, golden):
    checks = {check["check_id"]: check["state"] for check in evidence["checks"]}
    items = {item["item_id"]: item["state"] for check in evidence["checks"] for item in check["items"]}
    wrong = []
    right_checks = 0
    for check_id, expected in golden["check_states"].items():
        if checks.get(check_id) == expected:
            right_checks += 1
        else:
            wrong.append("check %s: expected %s, engine says %s" % (check_id, expected, checks.get(check_id, "absent")))
    right_items = 0
    for item_id, expected in golden["item_states"].items():
        if items.get(item_id) == expected:
            right_items += 1
        else:
            wrong.append("item %s: expected %s, engine says %s" % (item_id, expected, items.get(item_id, "absent")))
    extra = sorted(set(items) - set(golden["item_states"]))
    return {
        "checks_right": right_checks, "checks_total": len(golden["check_states"]),
        "items_right": right_items, "items_total": len(golden["item_states"]),
        "wrong": wrong, "extra_items": extra, "unbuilt": False,
    }


def key_config(settings, config):
    """A temporary copy of the config folder with the settings a key is scored with put in: {"borrow.min_approval_ratio": 0.9}.

    Returns (the thresholds file to use, the folder to remove afterwards). The live config is never touched, so a key is
    scored the same whatever limit the desk has set. With no settings it returns the config as it is, and None."""
    if not settings:
        return config, None
    folder = Path(tempfile.mkdtemp(prefix="premarket_key_"))
    target = folder / "config"
    shutil.copytree(str(Path(config).parent), str(target))
    thresholds = target / Path(config).name
    document = read_settings_file(thresholds)
    for key, value in settings.items():
        holder, field = holder_of(document, key)
        holder[field] = value
    thresholds.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")
    return str(thresholds), folder


def pick_finding(findings, expected):
    """The finding that covers the expected item ids; prefer one with the right state."""
    wanted = set(expected["item_ids_any"])
    candidates = [f for f in findings if wanted & set(f.get("item_ids") or [])]
    for finding in candidates:
        if finding.get("state") == expected.get("state"):
            return finding
    return candidates[0] if candidates else None


def out_of_date_findings(run_folder):
    """({the name of each finding the day's number check found out of date}, the check's words for the setting that moved), or
    (set(), "") when that check is not on record, is not out of date, or looked at other findings than the ones in the folder now."""
    run_folder = Path(run_folder)
    try:
        check = load_json(run_folder / "citation_check.json")
        findings = (run_folder / "findings.json").read_bytes()
    except (OSError, ValueError):
        return set(), ""
    behind = check.get("out_of_date") if isinstance(check, dict) else None
    prints = check.get("fingerprints") if isinstance(check, dict) else None
    if (not isinstance(behind, dict) or check.get("status") != "out_of_date" or check.get("failures") or not isinstance(prints, dict)
            or prints.get("findings") != hashlib.sha256(findings).hexdigest()):
        return set(), ""
    names = {entry["finding_id"] for entry in behind.get("findings") or [] if isinstance(entry, dict) and isinstance(entry.get("finding_id"), str)}
    moved = "; ".join(str(words) for words in behind.get("settings") or [] if str(words).strip())
    return names, moved or "a setting moved"


def score_agent(golden_agent, findings_doc, out_of_date=(), moved=""):
    """Tally the agent's findings against the expected ones.

    The notes never name an expected finding, its item ids, its owner or its verdict: the agent can
    run score, and the expected answers are kept from it. A miss is only "expected finding #3: ...".

    out_of_date: the names of the findings the day's number check found out of date (out_of_date_findings). A line whose finding is
    found, has another state than the key and is one of them is counted as out of date: not right, and not the agents' miss, because
    the finding was written before a setting moved (`moved`, in the check's words). Without it every line is scored as it always was.
    """
    findings = findings_doc.get("findings", [])
    reviewed = findings_doc.get("reviewed", [])
    expected_findings = golden_agent.get("expected_findings", [])
    expected_reviews = golden_agent.get("expected_reviews", [])
    tally = {"covered": 0, "state": 0, "out_of_date": 0, "owner": 0, "owner_total": 0, "blocking": 0, "blocking_total": 0,
             "links": 0, "links_total": 0, "reviews": 0, "resolved": 0}
    notes = []
    for number, expected in enumerate(expected_findings, start=1):
        label = "expected finding #%d" % number
        finding = pick_finding(findings, expected)
        if "owner_contains" in expected:
            tally["owner_total"] += 1
        if "blocking" in expected:
            tally["blocking_total"] += 1
        if "must_link" in expected:
            tally["links_total"] += 1
        if finding is None:
            notes.append("%s: not covered" % label)
            continue
        tally["covered"] += 1
        if finding.get("state") == expected.get("state"):
            tally["state"] += 1
        elif str(finding.get("finding_id") or "finding #%d" % (findings.index(finding) + 1)) in out_of_date:
            tally["out_of_date"] += 1
            notes.append("%s: out of date, not a miss. The finding was written before a setting moved (%s)" % (label, moved or "a setting moved"))
        else:
            notes.append("%s: state differs" % label)
        if "owner_contains" in expected:
            if expected["owner_contains"].lower() in str(finding.get("owner") or "").lower():
                tally["owner"] += 1
            else:
                notes.append("%s: owner differs" % label)
        if "blocking" in expected:
            if finding.get("blocking") == expected["blocking"]:
                tally["blocking"] += 1
            else:
                notes.append("%s: blocking differs" % label)
        if "must_link" in expected:
            if set(expected["must_link"]) <= set(finding.get("item_ids") or []):
                tally["links"] += 1
            else:
                notes.append("%s: not linked in one finding" % label)
    for number, expected in enumerate(expected_reviews, start=1):
        item_id, verdict = expected["item_id"], expected["verdict"]
        # The verdict may carry detail ("matches release REL-2288"), so look for the expected word.
        hit = any(r.get("item_id") == item_id and verdict.lower() in str(r.get("verdict", "")).lower()
                  for r in reviewed)
        if not hit and verdict.lower() == "mismatch":
            hit = any(item_id in (f.get("item_ids") or []) and f.get("state") == "discrepancy" for f in findings)
        if hit:
            tally["reviews"] += 1
        else:
            notes.append("expected review #%d: not found" % number)
    # After a recheck: the items that were open and are completed now. No finding may still cover them.
    resolved = [item_id for item_id in golden_agent.get("expected_resolved", []) if isinstance(item_id, str)]
    for number, item_id in enumerate(resolved, start=1):
        if any(item_id in (f.get("item_ids") or []) for f in findings):
            notes.append("expected resolved #%d: a finding still covers it" % number)
        else:
            tally["resolved"] += 1
    tally["resolved_total"] = len(resolved)
    tally["findings_total"] = len(expected_findings)
    tally["reviews_total"] = len(expected_reviews)
    tally["notes"] = notes
    return tally


REFERENCE = ("evals", "reference")


def reference_key(root, day):
    """The reference answer of a day (evals/reference/<day>.agent.json) as a dict, or None when the day has none. The agent never
    reads these: they are the test of its work, and `lab example` and the evals gate use them without any model."""
    path = Path(root).joinpath(*REFERENCE) / ("%s.agent.json" % day)
    try:
        document = load_json(path)
    except (OSError, ValueError):
        return None
    return document if isinstance(document, dict) else None


def full_marks(tally):
    """The sentences for what is short of full marks in an agent tally, [] when every line of it is full."""
    short = []
    for label, got, total in (("findings covered", tally["covered"], tally["findings_total"]),
                              ("states right", tally["state"], tally["findings_total"]),
                              ("owners right", tally["owner"], tally["owner_total"]),
                              ("blocking right", tally["blocking"], tally["blocking_total"]),
                              ("links right", tally["links"], tally["links_total"]),
                              ("reviews right", tally["reviews"], tally["reviews_total"]),
                              ("resolved right", tally["resolved"], tally["resolved_total"])):
        if got != total:
            short.append("%s %d of %d" % (label, got, total))
    return short


def score_against_reference(root, day, findings_doc):
    """(the tally, what is short of full marks) of a findings document against the day's reference answer, or None when the day has none."""
    key = reference_key(root, day)
    if key is None:
        return None
    tally = score_agent(key, findings_doc)
    return tally, full_marks(tally)


def run_on_record(out_dir, scenario):
    """The id of the run on record (runs/<scenario>/run.json), the run a score is of, or None when there is none to name."""
    try:
        record = load_json(Path(out_dir) / scenario / "run.json")
    except (OSError, ValueError):
        return None
    run_id = record.get("run_id") if isinstance(record, dict) else None
    return run_id if isinstance(run_id, str) and run_id else None


def render_scorecard(scenario, engine, agent, skipped, run_id=None):
    """The scorecard's text. `run_id` is the run it scored, named under the title so a reader can tell later whether the score is of
    the run on record."""
    lines = ["Scorecard: %s" % scenario] + ([SCORED_RUN + run_id] if run_id else []) + [""]
    if engine is None:
        lines.append("Engine: %s" % skipped["engine"])
    else:
        lines.append("Engine check states   %d/%d" % (engine["checks_right"], engine["checks_total"]))
        lines.append("Engine item states    %d/%d" % (engine["items_right"], engine["items_total"]))
        if engine.get("unbuilt"):
            lines.append("  (scored against the key's unbuilt answers: the approval-ratio rule is taken out here)")
        for text in engine["wrong"]:
            lines.append("  - %s" % text)
        if engine["extra_items"]:
            lines.append("  - items not in the golden file: %s" % ", ".join(engine["extra_items"]))
    lines.append("")
    if agent is None:
        lines.append("Agent: %s" % skipped["agent"])
    else:
        lines.append("Findings covered      %d/%d" % (agent["covered"], agent["findings_total"]))
        lines.append("States right          %d/%d" % (agent["state"], agent["findings_total"]))
        if agent["out_of_date"]:
            lines.append("States out of date    %d/%d" % (agent["out_of_date"], agent["findings_total"]))
        lines.append("Owners right          %d/%d" % (agent["owner"], agent["owner_total"]))
        lines.append("Blocking right        %d/%d" % (agent["blocking"], agent["blocking_total"]))
        lines.append("Links right           %d/%d" % (agent["links"], agent["links_total"]))
        lines.append("Reviews right         %d/%d" % (agent["reviews"], agent["reviews_total"]))
        if agent["resolved_total"]:
            lines.append("Resolved right        %d/%d" % (agent["resolved"], agent["resolved_total"]))
        for text in agent["notes"]:
            lines.append("  - %s" % text)
    lines.append("")
    return "\n".join(lines)


def command_score(args):
    scenario = args.scenario
    golden_dir = Path(args.golden_dir)
    engine_golden = golden_dir / ("%s.engine.json" % scenario)
    agent_golden = golden_dir / ("%s.agent.json" % scenario)
    findings_path = Path(args.out) / scenario / "findings.json"
    # The scorecard is written under runs/ and handed on, so it never carries a path of this machine.
    roots = (REPO_ROOT, Path(args.out).resolve().parent)
    skipped = {"engine": "no golden file %s" % repo_path(engine_golden, roots),
               "agent": "not scored (needs %s and %s)" % (repo_path(agent_golden, roots),
                                                          repo_path(findings_path, roots))}
    engine = None
    agent = None
    if engine_golden.is_file():
        problem = scenario_problem(scenario, args.data_dir, args.config)
        if problem:
            for given in (Path(args.data_dir) / scenario, args.config):
                problem = problem.replace(str(given), repo_path(given, roots))
            skipped["engine"] = problem
        else:
            # Rebuilt from inputs/ now, at the time the run was given, with the settings the key is scored with. An old or
            # edited evidence.json is never scored, and nothing is written: the scorecard is the only file.
            golden = load_json(engine_golden)
            config, scratch = key_config(golden.get("settings"), args.config)
            try:
                evidence = build_evidence(scenario, args.data_dir, config, args.phase, recorded_at(args.out, scenario))
            finally:
                if scratch is not None:
                    shutil.rmtree(str(scratch), True)
            engine = score_engine(evidence, golden)
    if agent_golden.is_file() and findings_path.is_file():
        behind, moved = out_of_date_findings(findings_path.parent)
        agent = score_agent(load_json(agent_golden), load_json(findings_path), behind, moved)
    text = render_scorecard(scenario, engine, agent, skipped, run_on_record(args.out, scenario))
    target = Path(args.out) / scenario / "scorecard.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    print(text + "Written: %s" % target)
    return 0
