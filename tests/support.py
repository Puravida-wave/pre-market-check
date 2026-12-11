"""Helpers shared by the tests. Tests never modify inputs/: they copy a scenario to a temp folder."""
from __future__ import annotations

import atexit
import contextlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
# The agent may run this suite itself, inside a job the scheduler started. The marks that job gives its processes (its time of
# day, that nobody watches, and the work that holds its day) are not for these tests: each test that wants one sets it.
for _mark in ("PREMARKET_AT", "PREMARKET_HEADLESS", "PREMARKET_DAY_WORK"):
    os.environ.pop(_mark, None)
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from premarket.cli.cli import main  # noqa: E402
from premarket.skills import skills  # noqa: E402
from premarket.pipeline.runner import build_evidence  # noqa: E402
from premarket.core.states import MUST_EXPLAIN_STATES, worst  # noqa: E402

SCENARIOS = ["best_case", "worst_case", "worst_case_t2", "held_out"]
# The small day most tests run on is a fixture, not a day the product ships: best_case with the client's own borrow example in it
# (J.P. Morgan approved 61,200,000 of 76,500,000, UBS has not answered) and one unacknowledged borrow alert. It lives in
# tests/fixtures/lab_day, and every test sees it beside the shipped days: INPUTS below is a copy of inputs/ with it added, and the
# copies of the whole repo (copy_repo) get it in their inputs/ too.
FIXTURES = REPO_ROOT / "tests" / "fixtures"


def _inputs_with_the_fixture_day():
    folder = Path(tempfile.mkdtemp(prefix="premarket_inputs_"))
    atexit.register(shutil.rmtree, str(folder), True)
    shutil.copytree(REPO_ROOT / "inputs", folder / "inputs")
    if not (folder / "inputs" / "lab_day").exists():      # a copy of the repo that copy_repo made has it already
        shutil.copytree(FIXTURES / "lab_day", folder / "inputs" / "lab_day")
    return folder / "inputs"


INPUTS = _inputs_with_the_fixture_day()

_cache = {}
# The settings the acceptance tables and the answer keys are scored with. The desk's own limit (config/thresholds.json) ships
# unset and a person changes it, so a test that wants a limit says which: it never reads the live one.
ACCEPTANCE_SETTINGS = {"borrow.min_approval_ratio": 0.9}
_configs = {}


def config_with(settings):
    """A thresholds file for a temporary copy of config/ with these settings put in, kept for the rest of the process."""
    key = json.dumps(settings, sort_keys=True)
    if key not in _configs:
        from premarket.days.score import key_config
        path, scratch = key_config(settings, str(REPO_ROOT / "config" / "thresholds.json"))
        atexit.register(shutil.rmtree, str(scratch), True)
        _configs[key] = path
    return _configs[key]


_limits = {}


def config_with_limits(settings):
    """A thresholds file for a temporary copy of config/ with any of the limits put in ({"close_price.tolerance_bps": 1}): the
    values the rules read, not only the two a person sets with `premarket set`. Kept for the rest of the process."""
    key = json.dumps(settings, sort_keys=True)
    if key not in _limits:
        scratch = Path(tempfile.mkdtemp(prefix="premarket_limits_"))
        atexit.register(shutil.rmtree, str(scratch), True)
        shutil.copytree(str(REPO_ROOT / "config"), str(scratch / "config"))
        path = scratch / "config" / "thresholds.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        for name, value in settings.items():
            section, field = name.split(".", 1)
            document.setdefault(section, {})[field] = value
        path.write_text(json.dumps(document, indent=2), encoding="utf-8")
        _limits[key] = str(path)
    return _limits[key]


def evidence_for(scenario):
    """Evidence for a scenario in the real data folder, with the acceptance settings (run once, then reused)."""
    if scenario not in _cache:
        _cache[scenario] = build_evidence(scenario, INPUTS, config_with(ACCEPTANCE_SETTINGS))
    return _cache[scenario]


def ratio_rule_built():
    """True when check 3 calls a broker that approved less than the desk's minimum a discrepancy: the approval-ratio rule of
    chapter 3 is in place. Asked of the engine, not of its source, so it holds however the rule was written.

    The rule ships in the start state, and `lab unbuild 3` takes it out for whoever builds it by hand: the suite passes with it
    and without it. The few tests whose numbers depend on the rule use this and the two helpers below. J.P. Morgan approved 0.8
    of its request on the sample day and on both worst days."""
    return items_of(evidence_for("sample_day"))["3:J.P. Morgan"]["state"] == "discrepancy"


def ratio_gap():
    """How many items the finished engine calls a discrepancy that this engine calls completed, on the sample day
    and the two worst days: 0 with the rule in place, otherwise 1 (J.P. Morgan)."""
    return 0 if ratio_rule_built() else 1


def as_the_rule_stands(check_states, item_states):
    """(check states, item states) of a finished engine, changed for a repo where the rule is taken out. Give it
    every item of the day, so that check 3 can take the worst of them."""
    if ratio_rule_built():
        return dict(check_states), dict(item_states)
    items = {item_id: ("completed" if item_id == "3:J.P. Morgan" and state == "discrepancy" else state)
             for item_id, state in item_states.items()}
    checks = dict(check_states)
    if "3" in checks:
        checks["3"] = worst([state for item_id, state in items.items() if item_id.startswith("3:")])
    return checks, items


def items_of(evidence):
    return {item["item_id"]: item for check in evidence["checks"] for item in check["items"]}


def check_states_of(evidence):
    return {check["check_id"]: check["state"] for check in evidence["checks"]}


def run_cli(*argv):
    """Run `python -m premarket ...` in this process. Returns (exit code, stdout)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(argv))
        except SystemExit as stop:
            code = stop.code
    return code, out.getvalue() + err.getvalue()


HOOKS = REPO_ROOT / ".claude" / "hooks"
GUARD_MODULES = ("rules", "payload", "paths", "refusal", "activity", "guard_tools", "guard_shell", "guard_writes", "guard_reads", "pretooluse")


def load_guard():
    """The guard hook as one namespace, loaded from its files without starting it: the names of guard.py and of every module of hooklib the
    guard is made of (its rules, its decisions, its log). The hook was one file once, and its callers ask it by those names."""
    spec = importlib.util.spec_from_file_location("guard_hook_loaded", str(HOOKS / "guard.py"))
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    names = {key: value for key, value in vars(entry).items() if not key.startswith("__")}
    for name in GUARD_MODULES:       # what the hook holds wins over the four copies in its entry
        names.update({key: value for key, value in vars(hooklib(name)).items() if not key.startswith("__")})
    return types.SimpleNamespace(**names)


def hooklib(name):
    """One module of .claude/hooks/hooklib, imported from this repo: `hooklib("activity")` is hooklib.activity."""
    if str(HOOKS) not in sys.path:
        sys.path.insert(0, str(HOOKS))
    return importlib.import_module("hooklib." + name)


def guard_source():
    """The text of the guard hook: its entry, guard.py, and every module of hooklib, joined. What the guard says is in all of them."""
    paths = [HOOKS / "guard.py"] + sorted((HOOKS / "hooklib").glob("*.py"))
    return "\n".join(path.read_text(encoding="utf-8") for path in paths)


def capture(call, *args, **kwargs):
    """(what the call returned, standard output, standard error)"""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        result = call(*args, **kwargs)
    return result, out.getvalue(), err.getvalue()


class TempCase(unittest.TestCase):
    """A test case with a temp folder that holds copies of scenarios and the out folder."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="premarket_test_"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.inputs = self.tmp / "inputs"
        self.runs = self.tmp / "runs"

    def copy_scenario(self, scenario, as_name=None):
        target = self.inputs / (as_name or scenario)
        shutil.copytree(INPUTS / scenario, target)
        return target

    def cli(self, *argv):
        """Run a command on the temp copies of scenarios in self.inputs, writing to self.runs."""
        return run_cli(*argv, *self.settings(argv), "--inputs-dir", str(self.inputs), "--runs-dir", str(self.runs))

    def real(self, *argv):
        """Run a command on the real inputs/ (read only), writing to self.runs."""
        return run_cli(*argv, *self.settings(argv), "--inputs-dir", str(INPUTS), "--runs-dir", str(self.runs))

    @staticmethod
    def settings(argv):
        """The settings a command that judges the day runs with, unless the test gave its own: the acceptance ones, never the
        desk's live limit. A decision (approve, confirm) is checked against the repo's own config, so it is left alone."""
        judges = argv and argv[0] in ("run", "cite", "recheck", "score")
        return ["--config", config_with(ACCEPTANCE_SETTINGS)] if judges and "--config" not in argv else []


def passed_cite_check(runs, scenario, inputs, config_folder=None, explained=()):
    """Write the citation_check.json a passing cite check would leave for the files as they are now, so a test can
    approve a draft. explained: entries the agent explained away, for a person to confirm."""
    import json
    from premarket.review.gate import fingerprints, read_agent_files
    folder = Path(runs) / scenario
    folder.mkdir(parents=True, exist_ok=True)
    result = {"scenario": scenario, "ok": True, "failures": [], "explained_by_agent": list(explained),
              "routed_by_agent": [],
              "fingerprints": fingerprints(*read_agent_files(folder), Path(inputs) / scenario, config_folder or REPO_ROOT / "config")}
    (folder / "citation_check.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def copy_repo(target):
    """A copy of this repo in `target` for tests that change the repo itself. It never includes runs/.

    The copy always starts in the workshop's start state (what `lab workshop --yes` makes), whatever state the live repo is in:
    a person may be halfway through a chapter when they run the tests, and their own files must not make these tests fail."""
    import contextlib
    from premarket.launch import lab
    shutil.copytree(REPO_ROOT, target, ignore=shutil.ignore_patterns("runs", "__pycache__", ".git", ".DS_Store", "node_modules"))
    with contextlib.redirect_stdout(io.StringIO()):
        lab.command_workshop(Path(target), True)
    shutil.copytree(FIXTURES / "lab_day", Path(target) / "inputs" / "lab_day")
    return Path(target)


def copy_switch(root):
    """config/flags.json of the repo (the agent stage is on) in `root`: without the file the agent stage stays off."""
    target = Path(root) / "config" / "flags.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(str(REPO_ROOT / "config" / "flags.json"), str(target))
    return Path(root)


def copy_guard(root):
    """The guard hook, the stop check, the code they are made of (hooklib), the settings that run them, the helpers' files (the hook reads which helpers may start from them)
    and the switch for the agent stage (without it the stage stays off), in `root`: what a runner asks before it starts the agent there."""
    names = [".claude/hooks/guard.py", ".claude/hooks/stop.py", ".claude/settings.json", "config/flags.json"]
    names += sorted(path.relative_to(REPO_ROOT).as_posix() for path in (REPO_ROOT / ".claude" / "agents").glob("*.md"))
    for name in names:
        target = Path(root) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(REPO_ROOT / name), str(target))
    copy_hooklib(root)
    return Path(root)


def copy_hooklib(root):
    """The code the guard and the stop check are made of (.claude/hooks/hooklib), in `root`: a copy of either hook there runs only with it."""
    for path in sorted((HOOKS / "hooklib").glob("*.py")):
        target = Path(root) / ".claude" / "hooks" / "hooklib" / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(path), str(target))


# The words every `claude -p` of the agent is given to keep it to this repo (premarket/agent/run.py), as `./pm` shows them, and as
# the words of the command. tests/unit/agent/test_agent_run.py holds each of them.
STAGE = ('--setting-sources project --strict-mcp-config --permission-mode dontAsk --allowedTools "Bash(python -m premarket *)" '
         '"Bash(python3 -m premarket *)" "Bash(python -m unittest discover -s tests*)" "Bash(python3 -m unittest discover -s tests*)" '
         '"Edit(/runs/**)" Agent Skill "Read(/**)"')
STAGE_WORDS = ["--setting-sources", "project", "--strict-mcp-config", "--permission-mode", "dontAsk", "--allowedTools",
               "Bash(python -m premarket *)", "Bash(python3 -m premarket *)", "Bash(python -m unittest discover -s tests*)",
               "Bash(python3 -m unittest discover -s tests*)", "Edit(/runs/**)", "Agent", "Skill", "Read(/**)"]


def with_stage(shown):
    """A command of the agent as `./pm` shows it, with the stage's words put in where the real command has them."""
    return shown.replace(" --verbose --model ", " --verbose %s --model " % STAGE)


def line_of(folder, filename, text):
    """The editor line number of the first line of a file that contains text."""
    lines = (Path(folder) / filename).read_text(encoding="utf-8").split("\n")
    return next(number for number, line in enumerate(lines, start=1) if text in line)


def edit_cell(folder, filename, line_number, column, value):
    """Set one cell of a CSV (by editor line number and column name). For temp copies only."""
    import csv
    path = Path(folder) / filename
    lines = path.read_text(encoding="utf-8").split("\n")
    header = next(csv.reader([lines[0]]))
    cells = next(csv.reader([lines[line_number - 1]]))
    cells[header.index(column)] = value
    out = io.StringIO()
    csv.writer(out, lineterminator="").writerow(cells)
    lines[line_number - 1] = out.getvalue()
    path.write_text("\n".join(lines), encoding="utf-8")


def append_line(folder, filename, text):
    path = Path(folder) / filename
    content = path.read_text(encoding="utf-8")
    path.write_text(content + ("" if content.endswith("\n") else "\n") + text + "\n", encoding="utf-8")


def citation_from_ref(ref):
    """A valid citation built from an evidence reference: the first non-empty cell."""
    for field, value in ref["fields"].items():
        if value.strip():
            return {"file": ref["file"], "line": ref["line"], "field": field, "value": value}
    raise ValueError("no non-empty cell in %r" % ref)


LIBRARY = skills.load_library(REPO_ROOT)     # the skills' schemas: every finding is held to the format of its skill


def complete_finding(finding):
    """A finding a test wrote by hand with only the parts it is about, with the rest filled in so that it fits its skill's form."""
    check = skills.first_check(finding) or "5"
    return dict({"skill": skills.skill_for_check(LIBRARY, check), "check": check, "observed": finding.get("title", "observed"),
                 "expected": "as the engine expects", "blocking": False, "facts": [finding.get("title", "a fact")], "hypotheses": [],
                 "next_action": "Look into it.", "resolution_evidence": "A later capture that shows it in order."}, **finding)


def clean_findings(evidence):
    """A findings.json that passes every cite rule, built from the evidence sheet."""
    findings, reviewed = [], []
    for item in items_of(evidence).values():
        citations = [citation_from_ref(ref) for ref in item["evidence"]]
        if item["state"] in MUST_EXPLAIN_STATES:
            findings.append({
                "finding_id": "F-%s" % item["item_id"], "skill": skills.skill_for_check(LIBRARY, item["check_id"]),
                "title": item["observed"], "check": item["check_id"], "observed": item["observed"], "expected": item["expected"],
                "state": item["state"], "blocking": bool(item.get("blocking")), "item_ids": [item["item_id"]],
                "citations": citations[:2], "facts": [item["observed"]], "hypotheses": [], "next_action": "Look into it.",
                "owner": item["owner"], "recheck": "after the next capture", "explanation": "",
                "resolution_evidence": "A later capture that shows it in order.",
            })
        elif item["needs_agent_review"]:
            reviewed.append({"item_id": item["item_id"], "verdict": "match", "citations": citations[:1]})
    return {"scenario": evidence["scenario"], "findings": findings, "reviewed": reviewed}
