"""What one run of the agent was, and how it ended: the record of what ran, and the status the board reads.

Both ways of starting the agent (Claude Code on the command line, and the Agent SDK) feed a Recorder with what Claude Code
itself says, and it writes two things when the run ends:

  runs/agent.log.jsonl            one line for the run, kept for every run (premarket/sdk.py and `./pm export` read it)
  runs/<day>/agent_status.json    how the agent stage went, in one plain sentence (premarket/agent/stage.py)

A line of the log keeps what ran, so a number on the board can be traced to the program and the settings behind it:

  day, mode (run or recheck), runtime (cli or sdk), started_at, finished_at, outcome (done, stopped or failed), note
  session_id             the session Claude Code gave the run
  claude_code_version    the Claude Code that ran it (its own start message says; `claude --version` when it does not)
  sdk_version            the Agent SDK package, for runtime sdk; null for the command line
  models, model_usage    the models that really served the run, from Claude Code's result (modelUsage, model_usage)
  subtype, duration_s, turns, cost_usd, refused    how it ended, how long, how many turns, the estimated cost, the calls refused
  limits                 max_turns, max_minutes and max_budget_usd the run was held to
  settings_fingerprint   a hash of the settings, hooks, skills, helpers and rules the run started with, and the environment
  skills                 the version of each skill, by name ({"borrow-followup": "<sha256>", ...}), from premarket/skills/skills.py: the
                         version `skill accept` records in runs/skill_versions.jsonl, so a run links to the skill versions it used

Nothing here changes how a run goes. It only reads what Claude Code printed, and it never raises: a record that cannot be
written is a line on stderr, not a reason to fail a run that did its work.
"""
from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from premarket.agent import run as agent_run, stage as agent_stage
from premarket.skills import skills
from premarket.core.atomic import parse_json
from premarket.core.textutil import clip
from premarket.core.timeutil import iso_z

LOG = "runs/agent.log.jsonl"
# The files that decide how a run goes. Their bytes are part of the fingerprint, in this order.
FINGERPRINT_FILES = ("CLAUDE.md", ".claude/settings.json", "config/flags.json")
FINGERPRINT_FOLDERS = (".claude/hooks", ".claude/agents", ".claude/skills", "memory")
OUTCOMES = {0: "done", 130: "stopped"}      # by exit code: anything else is "failed"
LIMITS = {"error_max_turns": "used all %(max_turns)d turns it is allowed",
          "error_max_budget_usd": "reached its spending limit of $%(max_budget_usd).2f"}
OUT_OF_TIME = "ran out of time: it is allowed %(max_minutes)d minutes"


def first_sentence(text, limit=240):
    """The first sentence of a longer text, on one line and cut at limit."""
    flat = " ".join(str(text).split())
    end = flat.find(". ")
    return clip(flat[:end + 1] if end != -1 else flat, limit)


def settings_fingerprint(root, settings=None):
    """A sha256 of everything that shapes a run: the rules file, the settings, the switch, every hook, helper and skill file
    (examples included) and the approved memory, the run limits and model of the job card, and the environment and deny rules the runners add. Same folder, same hash."""
    root = Path(root)
    parts = {}
    for name in FINGERPRINT_FILES:
        path = root / name
        if path.is_file():
            parts[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    for folder in FINGERPRINT_FOLDERS:
        base = root / folder
        for path in sorted(base.rglob("*")) if base.is_dir() else []:
            if path.is_file():
                parts[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    document = {"files": parts, "run": settings or agent_run.read_run_config(root),
                "environment": agent_run.stage_environment(), "denied": agent_run.denied_agents()}
    return hashlib.sha256(json.dumps(document, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def sdk_version():
    """The version of the claude-agent-sdk package that is installed, or None when it is not (or says nothing)."""
    try:
        from importlib import metadata
        return metadata.version("claude-agent-sdk")
    except Exception:   # noqa: BLE001 - a version is a note on the record: any trouble finding it leaves it out
        return None


def models_of(usage):
    """The names of the models in Claude Code's per-model usage (modelUsage or model_usage), sorted. [] when it gave none."""
    return sorted(str(name) for name in usage) if isinstance(usage, dict) else []


def number_or_none(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


class Recorder:
    """Takes in what Claude Code says while a run goes, then writes the record and the status when it ends.

    root: the repo folder. day: the day the agent works on. mode: "run" or "recheck". runtime: "cli" or "sdk". settings: the
    job card's run settings. runs: the runs folder when it is not root/runs."""

    def __init__(self, root, day, mode, runtime, settings, runs=None, now=None):
        self.root = Path(root)
        self.day, self.mode, self.runtime, self.settings = day, mode, runtime, dict(settings)
        self.runs = Path(runs) if runs is not None else self.root / "runs"
        self.started = (now or datetime.now(timezone.utc))
        self.session_id = None
        self.claude_code_version = None
        self.sdk_version = sdk_version() if runtime == "sdk" else None
        self.subtype = None
        self.failed = False
        self.cost = None
        self.turns = None
        self.seconds = None
        self.model_usage = None
        self.refused = 0
        self.said = None
        self.written = False

    # ---- while it goes ---------------------------------------------------------------------------------
    def begin(self):
        """The stage was asked for and has not finished: the board must not show an earlier run as this one's answer."""
        self._status(agent_stage.NOT_STARTED, agent_stage.STARTING)

    def feed(self, message):
        """One message of `--output-format stream-json`, as a dict. A message of a shape it does not know is ignored."""
        if not isinstance(message, dict):
            return
        if isinstance(message.get("session_id"), str):
            self.session_id = message["session_id"]
        if message.get("type") == "system" and message.get("subtype") == "init":
            self.init(message)
        elif message.get("type") == "result":
            self.result(message)

    def init(self, data):
        """The start message (a dict): its claude_code_version, and the session id when it has one."""
        if isinstance(data, dict):
            if isinstance(data.get("claude_code_version"), str):
                self.claude_code_version = data["claude_code_version"]
            if isinstance(data.get("session_id"), str):
                self.session_id = data["session_id"]

    def result(self, message):
        """The result message (a dict): how it ended, what it cost, and which models served it."""
        self.subtype = message.get("subtype") if isinstance(message.get("subtype"), str) else self.subtype
        self.failed = message.get("is_error") is True or self.subtype not in (None, "success")
        self.cost = number_or_none(message.get("total_cost_usd"))
        self.turns = number_or_none(message.get("num_turns"))
        milliseconds = number_or_none(message.get("duration_ms"))
        self.seconds = milliseconds / 1000.0 if milliseconds is not None else None
        usage = message.get("modelUsage", message.get("model_usage"))
        self.model_usage = usage if isinstance(usage, dict) else None
        denials = message.get("permission_denials")
        self.refused = len(denials) if isinstance(denials, list) else 0
        if isinstance(message.get("session_id"), str):
            self.session_id = message["session_id"]

    def sdk_result(self, result):
        """The Agent SDK's ResultMessage, as an object with the same names."""
        self.result({name: getattr(result, name, None) for name in (
            "subtype", "is_error", "total_cost_usd", "num_turns", "duration_ms", "model_usage", "permission_denials", "session_id")})

    def took(self, seconds):
        """The wall clock, for a run that ended without a result of its own."""
        if self.seconds is None:
            self.seconds = seconds

    # ---- when it ends ----------------------------------------------------------------------------------
    def status_for(self, code, reason, out_of_time=False):
        """(state, a sentence) for how the run ended. code is the runner's exit code: 0 done, 1 failed, 2 never started,
        127 Claude Code or the SDK is missing, 130 stopped by a person."""
        if code == 0:
            return agent_stage.RAN, agent_stage.FINISHED
        if code == 2:
            return agent_stage.NOT_STARTED, first_sentence(reason or "The agent could not start.")
        if code == 130:
            return agent_stage.UNAVAILABLE, "A person stopped the agent before it finished, so nothing has been looked into yet."
        if code == 1 and (out_of_time or self.subtype in LIMITS):
            cause = (OUT_OF_TIME if out_of_time else LIMITS[self.subtype]) % self.settings
            return agent_stage.OVER_BUDGET, "The agent %s and was cut off, so the findings of the checks may not all be looked into." % cause
        return agent_stage.UNAVAILABLE, first_sentence(reason or "Claude Code could not do the work, so nothing has been looked into yet.")

    def finish_stream(self, exit_code, stopped=False, out_of_time=False):
        """finish, for a runner that reads Claude Code's stream itself (the command line, the app): how the run ended is told by its
        exit code, by whether a person stopped it or the time ran out, and by the result it printed. Returns the line, or None."""
        if stopped:
            return self.finish(130, "stopped by a person")
        if out_of_time:
            return self.finish(1, agent_run.OUT_OF_TIME % self.settings, out_of_time=True)
        if exit_code == 0 and self.subtype == "success" and not self.failed:
            return self.finish(0)
        reason = agent_run.reason_for(self.subtype, self.settings) or (
            "Claude Code stopped with an error (exit code %s)." % exit_code if exit_code else "Claude Code stopped with an error.")
        return self.finish(1, reason)

    def finish(self, code, reason=None, out_of_time=False, now=None):
        """Write the status and the line of the log. Returns the line. Safe to call twice: only the first call writes."""
        if self.written:
            return None
        self.written = True
        ended = now or datetime.now(timezone.utc)
        state, sentence = self.status_for(code, reason, out_of_time)
        self._status(state, sentence, ended)
        record = {
            "day": self.day, "mode": self.mode, "runtime": self.runtime, "started_at": iso_z(self.started),
            "finished_at": iso_z(ended), "outcome": OUTCOMES.get(code, "failed"), "subtype": self.subtype,
            "duration_s": round(self.seconds if self.seconds is not None else (ended - self.started).total_seconds(), 1),
            "turns": self.turns, "cost_usd": None if self.cost is None else round(self.cost, 4), "refused": self.refused,
            "note": reason or "", "session_id": self.session_id, "claude_code_version": self.claude_code_version,
            "sdk_version": self.sdk_version, "models": models_of(self.model_usage), "model_usage": self.model_usage,
            "limits": {key: self.settings[key] for key in ("max_turns", "max_minutes", "max_budget_usd")},
            "settings_fingerprint": self._fingerprint(), "skills": self._skills()}
        try:
            write_record(self.root, record, self.runs)
        except OSError as problem:
            print("The record of this run could not be written: %s." % (problem.strerror or problem), file=sys.stderr)
        return record

    def _fingerprint(self):
        try:
            return settings_fingerprint(self.root, self.settings)
        except (OSError, agent_run.RunConfigError):
            return None

    def _skills(self):
        try:
            return skills.versions_of(self.root)
        except OSError:
            return None

    def _status(self, state, sentence, now=None):
        try:
            agent_stage.write_status(self.root, self.day, state, sentence, now, self.runs)
        except OSError as problem:
            print("The agent's status could not be written: %s." % (problem.strerror or problem), file=sys.stderr)


# ---- the log -------------------------------------------------------------------------------------------------
def write_record(root, record, runs=None):
    """Add one line to runs/agent.log.jsonl, the way the scheduler adds one to its own log."""
    path = (Path(runs) / "agent.log.jsonl") if runs is not None else Path(root) / LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(str(path), "a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


def read_records(root, day=None, runs=None):
    """The runs on record, oldest first, for one day or for all. A line that is not a run is skipped. `runs` is the runs folder when
    it is not the repo's own."""
    try:
        text = ((Path(runs) / "agent.log.jsonl") if runs is not None else Path(root) / LOG).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    return records_in(text, day)


def records_in(text, day=None):
    """The runs a text of the log holds, oldest first, for one day or for all. A line that is not a run is skipped."""
    found = []
    for line in text.splitlines():
        try:
            record = parse_json(line)
        except ValueError:
            continue
        if isinstance(record, dict) and isinstance(record.get("day"), str) and day in (None, record["day"]):
            found.append(record)
    return found
