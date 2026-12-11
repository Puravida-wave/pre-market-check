"""Steps 1 to 6 of the workflow: phase 1, where code finds what is wrong and no AI runs. workflow.json names all 16 steps.

Each function below is one step. It does its work on the Run and returns
{n, key, name, summary}, and `python3 -m premarket run` prints one line per step, as soon as that step is done.
Steps 7 to 16 (the agent and its helpers, the drafts, the number check, the judges, the approval, hold or trade, the recheck and what
is remembered) are not here.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

from premarket.core.atomic import parse_json
from premarket.checks import CHECKS
from premarket.core.context import CONFIG_LABEL, PHASES, Context
from premarket.pipeline.correlate import build_ids, find_threads, join_keys, missing_mappings
from premarket.pipeline.runner import (
    DEFAULT_CONFIG,
    REPO_ROOT,
    load_config,
    load_dependencies,
    load_dictionary,
    load_routing,
    run_check,
    settings_fingerprint,
    totals_of,
    write_evidence,
)
from premarket.pipeline.slices import write_slices
from premarket.pipeline.staleness import settings_values
from premarket.core.states import KNOWN_EXPLANATION, MUST_EXPLAIN_STATES, RULES_VERSION
from premarket.core.textutil import plural
from premarket.core.timeutil import iso_z

WORKFLOW_PATH = REPO_ROOT / "workflow.json"
STATE_ORDER = ["completed", "discrepancy", "missing_evidence", "known_explanation", "not_yet_due",
               "not_applicable", "technical_failure"]
PHASE_WORDS = {"auto": "auto-phase", "pre-open": "pre-open", "post-open": "post-open"}


def load_workflow():
    return parse_json(WORKFLOW_PATH.read_text(encoding="utf-8"))


def step_name(n):
    return next(step["name"] for step in load_workflow()["steps"] if step["n"] == n)


class Run:
    """Everything the steps share. Built empty; each step fills in its part."""

    def __init__(self, scenario, inputs_dir="inputs", config_path=None, phase="auto", out_dir="runs", at=None):
        if phase not in PHASES:
            raise ValueError("phase must be one of %s, not %r" % (", ".join(PHASES), phase))
        self.scenario = scenario
        self.inputs_dir = inputs_dir
        self.config_path = config_path
        self.phase = phase
        self.out_dir = out_dir
        self.at = at  # 'HH:MM' from --at: judge every market at this time of day (else the run context decides)
        self.started_at = datetime.now(timezone.utc)
        self.run_id = "%s-%s" % (scenario, self.started_at.strftime("%Y%m%dT%H%M%SZ"))
        self.results = []  # the step summaries so far
        self.inputs = []  # [{file, rows, sha256}] (step 3)
        self.ctx = None  # the Context (step 1 builds it, step 2 adds the markets)
        self.config_label = CONFIG_LABEL
        self.checks = None  # the check dicts (step 4)
        self.evidence = None  # the evidence sheet (step 5, threads added in step 6)
        self.written = []  # files written by execute()

    @property
    def folder(self):
        return Path(self.out_dir) / self.scenario


def result(n, key, summary):
    return {"n": n, "key": key, "name": step_name(n), "summary": summary}


def count_text(counts, order=STATE_ORDER):
    return ", ".join("%d %s" % (counts[state], state.replace("_", " ")) for state in order if counts.get(state))


# ---- the six steps ---------------------------------------------------------
def trigger(run):
    """Step 1, Start. Say what kind of run this is and which trading date it is for. The scheduler starts it before each open, or a named person does."""
    is_default = run.config_path is None or Path(run.config_path).resolve() == DEFAULT_CONFIG.resolve()
    run.config_label = CONFIG_LABEL if is_default else str(run.config_path)
    run.ctx = Context(run.scenario, Path(run.inputs_dir) / run.scenario, load_config(run.config_path),
                      run.config_label, run.phase, load_routing(run.config_path), run.at)
    date = run.ctx.trading_date or "unknown"
    text = "%s run for %s, trading date %s" % (PHASE_WORDS[run.phase], run.scenario, date)
    if run.ctx.clock_utc:
        text += ", every market judged at %s UTC" % run.ctx.clock_utc
    return result(1, "trigger", text)


def context(run):
    """Step 2, Market clocks. Which markets trade today, and what phase each one is in, on its own calendar."""
    markets = list(run.ctx.load_markets().values())
    if run.ctx.market_error:
        return result(2, "context", "no market table: %s" % run.ctx.market_error)
    phases = {}
    for market in markets:
        phases[market.phase] = phases.get(market.phase, 0) + 1
    words = [("pre_open", "pre-open"), ("in_session", "in session"), ("post_close", "post-close"),
             ("holiday", "shut today"), ("unknown", "phase unknown")]
    parts = ["%d %s" % (phases[key], word) for key, word in words if phases.get(key)]
    text = "%s: %s" % (plural(len(markets), "market"), ", ".join(parts))
    not_due = sum(1 for market in markets if market.connectivity_due is False)
    if not_due:
        text += "; %d not due for connections yet" % not_due
    return result(2, "context", text)


def load(run):
    """Step 3, Read the data. Read every input file and keep a receipt, not a copy: the file, its row count and its sha256. Identifiers stay text;
    an empty cell is missing, never zero."""
    folder = Path(run.inputs_dir) / run.scenario
    wanted = {name for module in CHECKS for name in module.FILES}
    wanted |= {"trading_hours.csv", "premarket_sample_sources.csv"}
    present = sorted(path.name for path in folder.glob("*.csv"))
    unreadable = 0
    for name in present:
        try:
            rows = len(run.ctx.table(name))
        except Exception:  # noqa: BLE001 - the check that needs this file will report the error itself
            rows = None
            unreadable += 1
        digest = hashlib.sha256((folder / name).read_bytes()).hexdigest()[:12]
        run.inputs.append({"file": name, "rows": rows, "sha256": digest})
    missing = sorted(wanted - set(present))
    text = "%s, %s, identifiers kept as text" % (plural(len(present), "file"), plural(sum(i["rows"] or 0 for i in run.inputs), "row"))
    if missing:
        text += "; %d missing (%s)" % (len(missing), ", ".join(missing))
    if unreadable:
        text += "; %d unreadable" % unreadable
    return result(3, "load", text)


def checks(run):
    """Step 4, Run the checks. Count, compare and sum, in plain code, one file each. No model is called."""
    run.checks = [run_check(module, run.ctx) for module in CHECKS]
    stopped = sum(1 for check in run.checks if check["error"])
    text = "%s ran in code" % plural(len(run.checks), "check")
    if stopped:
        text += "; %d stopped on an error" % stopped
    return result(4, "checks", text)


def classify(run):
    """Step 5, Give each item an outcome. Every item ends in one of the seven states. Build the evidence sheet."""
    totals = totals_of(run.checks)
    run.evidence = {
        "scenario": run.scenario,
        "trading_date": run.ctx.trading_date,
        "generated_at": iso_z(datetime.now(timezone.utc)),
        "config_file": run.config_label,
        "markets": [market.to_dict() for market in run.ctx.markets.values()],
        "checks": run.checks,
        "totals": totals,
        "threads": [],  # step 6 fills this in
        "missing_mappings": [],  # step 6 fills this in
        "rules_version": RULES_VERSION,
        "settings_fingerprint": settings_fingerprint(run.ctx.config),
        "settings": settings_values(run.ctx.config),     # what the fingerprint stands for, kept so a later check can name what moved
        "warnings": run.ctx.warnings,
        "market_error": run.ctx.market_error,
        "phase": run.phase,
        "clock_utc": run.ctx.clock_utc,
    }
    return result(5, "classify", "%s: %s" % (plural(totals["items"], "item"), count_text(totals["item_states"])))


def findings(run):
    """Step 6, Set each status. Flags with file and line, and the candidate threads between them. Each market's status is then set by code from the
    desk's blocking list (premarket/review/board.py), never by the AI."""
    items = [item for check in run.checks for item in check["items"]]
    flags = [item for item in items if item["state"] in MUST_EXPLAIN_STATES or item["state"] == KNOWN_EXPLANATION]
    cited = sum(1 for item in flags if item["evidence"])
    ids = build_ids(load_dictionary(run.config_path), run.ctx)
    for item in items:   # the IDs each item is about, so a reader can see what a join was made on
        found = join_keys(item, ids)
        item["ids"] = {kind: sorted(values) for kind, values in found.items() if values}
    threads = find_threads(run.evidence, load_dependencies(run.config_path), ids)
    run.evidence["threads"] = threads
    run.evidence["missing_mappings"] = missing_mappings(run.evidence, ids)
    run.evidence["totals"]["threads"] = len(threads)
    flag_text = "%s with file and line" % plural(len(flags), "flag") if cited == len(flags) else (
        "%s, %d with file and line" % (plural(len(flags), "flag"), cited))
    return result(6, "findings", "%s, %s -> %s" % (
        flag_text, plural(len(threads), "candidate thread"), (run.folder / "evidence.md").as_posix()))


STEP_FUNCTIONS = [trigger, context, load, checks, classify, findings]


def run_steps(run, until=6, done=None):
    """Run steps 1 to `until` in order. Returns the step results. `done`, when given, is called with each step's result as soon as that
    step is done, so a caller can say it before the next one begins."""
    if not 1 <= until <= len(STEP_FUNCTIONS):
        raise ValueError("--until must be from 1 to %d" % len(STEP_FUNCTIONS))
    for step in STEP_FUNCTIONS[:until]:
        run.results.append(step(run))
        if done is not None:
            done(run.results[-1])
    return run.results


def step_line(step):
    """'1 trigger   pre-open run for worst_case, trading date 2026-11-04'"""
    return "%d %-10s%s" % (step["n"], step["key"], step["summary"])


# ---- the run record ---------------------------------------------------------
def archive_previous(folder):
    """Move the previous run.json and evidence.json into history/<old run id>/. Earlier runs are never overwritten."""
    run_json, evidence_json = folder / "run.json", folder / "evidence.json"
    if not run_json.is_file() and not evidence_json.is_file():
        return None
    old_id = None
    if run_json.is_file():
        try:
            old_id = parse_json(run_json.read_text(encoding="utf-8")).get("run_id")
        except ValueError:
            old_id = None
    if not old_id:
        stamp = datetime.fromtimestamp((run_json if run_json.is_file() else evidence_json).stat().st_mtime,
                                       timezone.utc)
        old_id = "%s-%s" % (folder.name, stamp.strftime("%Y%m%dT%H%M%SZ"))
    target = folder / "history" / old_id
    number = 2
    while target.exists():  # two runs in the same second
        target = folder / "history" / ("%s-%d" % (old_id, number))
        number += 1
    target.mkdir(parents=True)
    for path in (run_json, evidence_json):
        if path.is_file():
            shutil.move(str(path), str(target / path.name))
    return target


def unique_run_id(folder, run_id):
    """Run ids have a one second resolution. A second run in the same second gets '-2', '-3', ..."""
    history = folder / "history"
    taken = {path.name for path in history.iterdir()} if history.is_dir() else set()
    candidate, number = run_id, 2
    while candidate in taken:
        candidate = "%s-%d" % (run_id, number)
        number += 1
    return candidate


def execute(scenario, inputs_dir="inputs", out_dir="runs", config_path=None, phase="auto", until=6, at=None, done=None):
    """Run steps 1 to `until`, keep the record. Returns the Run. `done` is run_steps' own: called with each step's result as it is done.

    The previous run.json and evidence.json go to history first. run.json is always written.
    evidence.json and evidence.md are written once step 5 is done."""
    run = Run(scenario, inputs_dir, config_path, phase, out_dir, at)
    archive_previous(run.folder)
    run.run_id = unique_run_id(run.folder, run.run_id)
    run_steps(run, until, done)
    run.folder.mkdir(parents=True, exist_ok=True)
    if until >= 5:
        run.written.extend(write_evidence(run.evidence, out_dir))
        run.written.extend(write_slices(run.evidence, out_dir))     # each helper's own part of it, before the agent starts
    record = {
        "run_id": run.run_id, "scenario": scenario, "phase": phase, "at": at, "until": until,
        "started_at": iso_z(run.started_at), "finished_at": iso_z(datetime.now(timezone.utc)),
        "steps": run.results, "inputs": run.inputs,
        "totals": run.evidence["totals"] if run.evidence else None,
        "clock_utc": run.ctx.clock_utc if run.ctx else None,  # the time of day every market was judged at, however it was given
        "rules_version": RULES_VERSION, "settings_fingerprint": settings_fingerprint(run.ctx.config) if run.ctx else None,
    }
    (run.folder / "run.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (Path(out_dir) / "last.json").write_text(
        json.dumps({"scenario": scenario, "run_id": run.run_id}, indent=2) + "\n", encoding="utf-8")
    run.written.append(run.folder / "run.json")
    return run


# ---- the steps command ------------------------------------------------------
def steps_table():
    """The 16 steps from workflow.json as printable lines."""
    flow = load_workflow()
    blocks = {block["id"]: block["name"] for block in flow["blocks"]}
    rows = [("n", "block", "step", "who", "command")]
    rows += [(str(s["n"]), blocks[s["block"]], s["name"], s["who"], s["command"]) for s in flow["steps"]]
    widths = [max(len(row[col]) for row in rows) for col in range(4)]
    lines = []
    for row in rows:
        lines.append("  ".join(row[col].ljust(widths[col]) for col in range(4)) + "  " + row[4])
    return lines
