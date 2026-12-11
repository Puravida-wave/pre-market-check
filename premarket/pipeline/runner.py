"""Run the checks (step 4) and write the evidence sheet.

A check that throws never stops the run. The error text is kept and the check
gets the state technical_failure. A missing input file is missing_evidence.
The six steps that call this live in premarket/pipeline/steps.py.
"""
from __future__ import annotations

import hashlib
import json
import os
import traceback
from pathlib import Path

from premarket.core.atomic import parse_json
from premarket.core.csvio import MissingInput
from premarket.core.items import make_item, scope
from premarket.pipeline.staleness import keep_settings
from premarket.core.states import ALL_STATES, RULES_VERSION, Facts, needs_attention, worst

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = REPO_ROOT / "config" / "thresholds.json"
RUN_MODEL = "engine run model"


def load_config(path=None):
    with open(path or DEFAULT_CONFIG, encoding="utf-8") as handle:
        return parse_json(handle.read())


def sidecar_path(name, config_path=None):
    """routing.json and dependencies.json live next to thresholds.json (or in config/ of this repo)."""
    beside = Path(config_path).parent / name if config_path else None
    return beside if beside is not None and beside.is_file() else DEFAULT_CONFIG.parent / name


def load_routing(config_path=None):
    """config/routing.json: who gets an escalation, by route hint (step 10)."""
    with open(sidecar_path("routing.json", config_path), encoding="utf-8") as handle:
        return parse_json(handle.read())


def load_dictionary(config_path=None):
    """config/dictionary.json: what every column of the sample files is, and which IDs link them (step 6, premarket/pipeline/correlate.py)."""
    with open(sidecar_path("dictionary.json", config_path), encoding="utf-8") as handle:
        return parse_json(handle.read())


def load_dependencies(config_path=None):
    """config/dependencies.json: which checks depend on which (step 9)."""
    with open(sidecar_path("dependencies.json", config_path), encoding="utf-8") as handle:
        return parse_json(handle.read())


def build_evidence(scenario, inputs_dir="inputs", config_path=None, phase="auto", at=None):
    """Run steps 1 to 6 in memory and return the evidence dict. Nothing is written."""
    from premarket.pipeline.steps import Run, run_steps

    run = Run(scenario, inputs_dir, config_path, phase, at=at)
    run_steps(run, 6)
    return run.evidence


def settings_fingerprint(config):
    """A short fingerprint of the settings the rules read: the values in config/thresholds.json, not the notes about who set them.

    The same limits give the same fingerprint, so two runs with one fingerprint were judged by the same settings."""
    values = {section: ({key: value for key, value in body.items() if not key.startswith("_")}
                        if isinstance(body, dict) else body)
              for section, body in config.items() if not section.startswith("_")}
    text = json.dumps(values, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def run_check(module, ctx):
    """Run one check module and return the check dict. Never raises."""
    error = None
    try:
        items = collect_items(module, ctx)
        state, summary = roll_up(items, ctx, module, None)  # inside the try: a bad item fails only this check
    except MissingInput as problem:
        items = [missing_input_item(module, problem.files).to_dict()]
        state, summary = roll_up(items, ctx, module, None)
    except Exception as problem:  # noqa: BLE001 - one broken check must not stop the run
        error = error_text(problem)
        items = [failure_item(module, error).to_dict()]
        state, summary = roll_up(items, ctx, module, error)
    fingerprint = settings_fingerprint(ctx.config)
    for item in items:  # who gets it, and when to look again: a table lookup, never a judgement
        item["owner"], item["recheck_minutes"] = ctx.route_for(item["route_hint"])
        item["rules_version"], item["settings_fingerprint"] = RULES_VERSION, fingerprint
    return check_dict(module, items, state, summary, error)


def collect_items(module, ctx):
    """Run the check and return its items as dicts, with every state checked."""
    missing = [name for name in module.FILES if not ctx.has_file(name)]
    if missing:
        raise MissingInput(missing)
    items = module.run(ctx)
    if items is None:
        raise TypeError("run() returned None instead of a list of items")
    items = [item.to_dict() for item in items]
    if not items and module.FILES and not getattr(module, "EMPTY_OK", False):
        items = [no_rows_item(module).to_dict()]
    make_ids_unique(items)
    return items


def roll_up(items, ctx, module, error):
    """The state of the check (worst item state) and its one-line summary."""
    return worst([item["state"] for item in items]), summarise(items, ctx, module, error)


def check_dict(module, items, state, summary, error):
    return {
        "check_id": module.CHECK_ID,
        "name": module.NAME,
        "sop_step": module.SOP_STEP,
        "stream": module.STREAM,
        "files": list(module.FILES),
        "state": state,
        "summary": summary,
        "items": items,
        "error": error,
    }


def no_rows_item(module):
    """Input files exist but the check found nothing to judge (for example a header-only CSV)."""
    return make_item(
        module.CHECK_ID, "input", Facts(missing=("the input file has no rows",)), scope("engine", ", ".join(module.FILES)),
        "the input file has no rows: " + ", ".join(module.FILES),
        "at least one row to judge (or EMPTY_OK = True in the check module)", RUN_MODEL,
        notes="An empty file is not a clean result. Check the extract, then run again.")


def missing_input_item(module, files):
    return make_item(
        module.CHECK_ID, "input", Facts(missing=("input file not found: " + ", ".join(files),)), scope("engine", ", ".join(files)),
        "input file not found: " + ", ".join(files),
        "all input files present: " + (", ".join(module.FILES) or "none needed"), RUN_MODEL,
        notes="The check could not run. Restore the file and run again.")


def failure_item(module, error):
    return make_item(
        module.CHECK_ID, "error", Facts(failed=error), scope("engine", "check " + module.CHECK_ID),
        error, "the check runs to the end", RUN_MODEL,
        notes="The check stopped on an error. The other checks still ran.")


def error_text(problem):
    """'ValueError: message (check_07_tyburn_health.py line 33)'."""
    where = ""
    for frame in reversed(traceback.extract_tb(problem.__traceback__)):
        if os.sep + "premarket" + os.sep in frame.filename:
            where = " (%s line %d)" % (os.path.basename(frame.filename), frame.lineno)
            break
    return "%s: %s%s" % (type(problem).__name__, problem, where)


def make_ids_unique(items):
    """If a file repeats a key, later items get '#2', '#3'. Ids must be unique for recheck and cite."""
    seen = {}
    for item in items:
        base = item["item_id"]
        seen[base] = seen.get(base, 0) + 1
        if seen[base] > 1:
            item["item_id"] = "%s#%d" % (base, seen[base])


def summarise(items, ctx, module, error):
    attention = sum(1 for item in items if needs_attention(item["state"], item["needs_agent_review"]))
    counts = {}
    for item in items:
        counts[item["state"]] = counts.get(item["state"], 0) + 1
    parts = ["%d of %d items need attention" % (attention, len(items))]
    shown = ["%d %s" % (counts[s], s) for s in ALL_STATES if s in counts and s != "completed"]
    if shown:
        parts[0] += " (" + ", ".join(shown) + ")"
    if error is None and hasattr(module, "summary_note"):
        try:
            note = module.summary_note(ctx)
        except Exception:  # noqa: BLE001 - a summary note is never worth failing the check
            note = ""
        if note:
            parts.append(note)
    return ". ".join(parts) + "."


def totals_of(checks, threads=0):
    check_counts = {state: 0 for state in ALL_STATES}
    item_counts = {state: 0 for state in ALL_STATES}
    attention = 0
    review = 0
    total = 0
    for check in checks:
        check_counts[check["state"]] += 1
        for item in check["items"]:
            total += 1
            item_counts[item["state"]] += 1
            review += 1 if item["needs_agent_review"] else 0
            attention += 1 if needs_attention(item["state"], item["needs_agent_review"]) else 0
    return {
        "checks": len(checks),
        "items": total,
        "check_states": check_counts,
        "item_states": item_counts,
        "needs_attention": attention,
        "needs_agent_review": review,
        "threads": threads,
    }


def write_evidence(evidence, out_dir="runs"):
    """Write evidence.json and evidence.md under <out_dir>/<scenario>/. Returns both paths."""
    from premarket.pipeline.report import render_markdown

    folder = Path(out_dir) / evidence["scenario"]
    folder.mkdir(parents=True, exist_ok=True)
    json_path = folder / "evidence.json"
    md_path = folder / "evidence.md"
    keep_settings(evidence, folder)     # before the sheet is there to read: what is written after reading it is written after this
    json_path.write_text(json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(render_markdown(evidence), encoding="utf-8")
    return json_path, md_path


def scenario_problem(scenario, inputs_dir="inputs", config_path=None):
    """A sentence saying why the scenario cannot be run, or None when it can."""
    folder = Path(inputs_dir) / scenario
    if not folder.is_dir():
        return "Scenario folder not found: %s" % folder
    if config_path is not None and not Path(config_path).is_file():
        return "Thresholds file not found: %s" % config_path
    for name in ("routing.json", "dependencies.json", "dictionary.json"):
        if not sidecar_path(name, config_path).is_file():
            return "Config file not found: config/%s" % name
    return None


def recorded_at(out_dir, scenario):
    """The time of day (HH:MM) the run on record judged every market at, because it was given --at. None when it was not,
    or when there is no run. cite and score judge the markets at that time too, so they never rewrite its evidence."""
    try:
        record = parse_json((Path(out_dir) / scenario / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    at = record.get("at") if isinstance(record, dict) else None
    return at if isinstance(at, str) else None


def fresh_evidence(scenario, inputs_dir="inputs", out_dir="runs", config_path=None, phase="auto", at=None):
    """Run steps 1 to 6 from inputs/ now, rewrite runs/<scenario>/evidence.json and .md, return the evidence.

    cite, recheck and score use this and never read an old evidence.json: the file in runs/ can be
    edited by anyone, and goes stale as soon as an input changes. It does not touch run.json or history."""
    evidence = build_evidence(scenario, inputs_dir, config_path, phase, at)
    write_evidence(evidence, out_dir)
    return evidence
