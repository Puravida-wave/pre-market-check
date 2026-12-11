"""Read the morning without the app: markets, items, findings, drafts, what waits for a person, the score and the schedule.

    from premarket.sdk import Desk
    desk = Desk()                              # this repo's folder, or Desk("/path/to/the/repo")
    desk.waiting("practice")                   # the drafts to decide and the explanations to confirm
    desk.items("practice", "discrepancy")      # the items the checks call a discrepancy
    desk.morning("practice")                   # all of it in one value

    python3 -m premarket export practice          the same, in plain lines
    python3 -m premarket export practice --json   the same, as one JSON document for other tools (./pm export)

It reads runs/<day>/ and config/. It only reads. Nothing here writes a file, runs a check, starts the agent, or changes
a decision: approving, confirming and rejecting stay with a named person, in the app or with ./pm. A day with no run
gives empty lists, never an error. Every value is a frozen dataclass, so a tool can keep it and compare it.

The words are the ones the app uses. A fact is what the agent cites to a file and line. A guess is what it believes
(findings.json calls it a hypothesis). A draft is waiting, changed (its text is not what was decided on), approved or
rejected. The logic is the app's own (premarket/days/reading.py, which the app uses too): this file
only gives it typed values.

The guard hook does not let the agent run it, because the score is a person's test of the agent's work.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from premarket.agent import record as agent_record
from premarket.schedule import schedule
from premarket.agent.run import dollars
from premarket.launch.commands import ROOT
from premarket.days.reading import (
    DAY_NAME,
    check_rows,
    drafts_to_decide,
    explanations_to_confirm,
    look,
    market_rows,
    read_evidence,
    read_json,
    read_text,
    score_lines,
    waiting_text,
)
from premarket.core.states import ALL_STATES
from premarket.core.textutil import PM, complain, how_long, plural
from premarket.core.timeutil import minutes_text
from premarket.review.verify import REFERENCE


# ---- what it gives back --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Source:
    """A line of one of the day's files, like borrow_check.csv line 4."""
    file: str
    line: int


@dataclass(frozen=True)
class Market:
    mic: str
    region: str
    phase: str
    minutes_to_open: Optional[float]
    open_utc: Optional[str]
    close_utc: Optional[str]
    captured_at_utc: Optional[str]
    connectivity_due: Optional[bool]
    is_valid_day: Optional[bool]


@dataclass(frozen=True)
class Item:
    """One thing one check judged, with the state the code gave it."""
    item_id: str
    check_id: str
    check: str
    stream: str
    state: str
    observed: str
    expected: str
    owner: str
    route_hint: Optional[str]
    blocking: Optional[bool]
    needs_agent_review: bool
    sources: tuple


@dataclass(frozen=True)
class Statement:
    """A sentence of a finding and the file lines it points at. No lines means the agent cited none."""
    text: str
    sources: tuple


@dataclass(frozen=True)
class Finding:
    finding_id: str
    title: str
    state: str
    owner: str
    blocking: Optional[bool]
    scope: str
    observed: str
    expected: str
    facts: tuple
    guesses: tuple
    explanation: str
    next_action: str
    recheck: str
    item_ids: tuple


@dataclass(frozen=True)
class Draft:
    name: str
    owner: str
    state: str
    by: str
    at: str
    gate_closed_because: tuple
    text: str


@dataclass(frozen=True)
class Explanation:
    """A problem the agent explained away. A person confirms it before any draft is approved."""
    item_id: str
    engine_state: str
    finding_id: Optional[str]
    explanation: str
    state: str


@dataclass(frozen=True)
class Waiting:
    """What needs a person: the names of the drafts to decide and the ids of the explanations to confirm."""
    drafts: tuple
    explanations: tuple


@dataclass(frozen=True)
class ScoreLine:
    label: str
    got: int
    of: int


@dataclass(frozen=True)
class Scorecard:
    lines: tuple
    text: str


@dataclass(frozen=True)
class NextRun:
    job: str
    at: str
    local: str


@dataclass(frozen=True)
class AgentRun:
    """One run of the agent, by Claude Code on the command line or through the Agent SDK. The cost is Claude Code's estimate.
    models are the ones that served it, and settings_fingerprint says which settings, hooks, skills and helpers it started with."""
    mode: str
    started_at: str
    finished_at: str
    outcome: str
    duration_s: Optional[float]
    turns: Optional[int]
    cost_usd: Optional[float]
    note: str
    runtime: str = ""
    models: tuple = ()
    claude_code_version: Optional[str] = None
    session_id: Optional[str] = None
    settings_fingerprint: Optional[str] = None


@dataclass(frozen=True)
class Morning:
    day: str
    has_run: bool
    run_id: Optional[str]
    phase: Optional[str]
    trading_date: Optional[str]
    markets: tuple
    items: tuple
    item_counts: dict
    findings: tuple
    drafts: tuple
    explanations: tuple
    waiting: Waiting
    scorecard: Optional[Scorecard]
    next_runs: tuple
    agent_runs: tuple
    notes: tuple


# ---- reading it ----------------------------------------------------------------------------------------------
def text_of(value):
    return value if isinstance(value, str) else ""


def sources_in(text):
    """The file lines a sentence points at, like (borrow_check.csv:4) or `context/handover.md:20`, each once."""
    return tuple(Source(name, int(number)) for name, number in dict.fromkeys(REFERENCE.findall(text)))


def statements(entries):
    return tuple(Statement(text, sources_in(text)) for text in map(text_of, entries if isinstance(entries, list) else []))


def markets_of(evidence):
    return [Market(*(row[field.name] for field in fields(Market))) for row in market_rows(evidence)] if evidence else []


def items_of(evidence):
    return [item_of(check, row) for check in (check_rows(evidence) if evidence else []) for row in check["items"]]


def item_of(check, row):
    evidence = [ref for ref in row.get("evidence") or [] if isinstance(ref, dict) and isinstance(ref.get("line"), int)]
    return Item(row["item_id"], check["check_id"], check["name"], check["stream"], row["state"], text_of(row.get("observed")),
                text_of(row.get("expected")), text_of(row.get("owner")), row.get("route_hint"), row.get("blocking"),
                bool(row.get("needs_agent_review")), tuple(Source(ref.get("file", ""), ref["line"]) for ref in evidence))


def finding_of(entry):
    return Finding(text_of(entry.get("finding_id")), text_of(entry.get("title")), text_of(entry.get("state")),
                   text_of(entry.get("owner")), entry.get("blocking"), text_of(entry.get("scope")),
                   text_of(entry.get("observed")), text_of(entry.get("expected")), statements(entry.get("facts")),
                   statements(entry.get("hypotheses")), text_of(entry.get("explanation")), text_of(entry.get("next_action")),
                   text_of(entry.get("recheck")), tuple(map(text_of, entry.get("item_ids") or [])))


def drafts_of(folder, info):
    """The drafts with their decision state, from what `./pm review` looks at, and the text each one has now."""
    found = []
    for draft in info["drafts"]:
        text = read_text(folder / "drafts" / draft["name"])
        found.append(Draft(draft["name"], Path(draft["name"]).stem, draft["state"], draft["by"], draft["at"],
                           tuple(draft["problems"]), text or ""))
    return found


def explanations_of(info):
    return [Explanation(entry["item_id"], entry["engine_state"], entry["finding_id"], entry["explanation"], entry["state"])
            for entry in info["explained"]]


def waiting_of(info):
    return Waiting(tuple(draft["name"] for draft in drafts_to_decide(info)),
                   tuple(entry["item_id"] for entry in explanations_to_confirm(info)))


def agent_run_of(record):
    return AgentRun(text_of(record.get("mode")), text_of(record.get("started_at")), text_of(record.get("finished_at")),
                    text_of(record.get("outcome")), record.get("duration_s"), record.get("turns"), record.get("cost_usd"),
                    text_of(record.get("note")), text_of(record.get("runtime")),
                    tuple(map(text_of, record["models"])) if isinstance(record.get("models"), list) else (),
                    record.get("claude_code_version"), record.get("session_id"), record.get("settings_fingerprint"))


class Desk:
    """A read-only view of one repo folder: its runs/<day>/ folders and its config/."""

    def __init__(self, root=None):
        self.root = Path(root or ROOT).resolve()

    def folder(self, day):
        """runs/<day>. A day is a name like practice: letters, digits and underscore, never a path."""
        if not isinstance(day, str) or not DAY_NAME.fullmatch(day):
            raise ValueError("A day is a name like practice: letters, digits and underscore. %r is not." % (day,))
        return self.root / "runs" / day

    def markets(self, day):
        return markets_of(read_evidence(self.folder(day)))

    def items(self, day, status=None):
        """Every item of the day, or only those in one state (discrepancy, missing_evidence, completed, ...)."""
        if status is not None and status not in ALL_STATES:
            raise ValueError("%r is not a state. The states are: %s." % (status, ", ".join(ALL_STATES)))
        return [item for item in items_of(read_evidence(self.folder(day))) if status in (None, item.state)]

    def items_by_status(self, day):
        """{state: [Item, ...]} with every state in it, the ones with nothing too."""
        found = {state: [] for state in ALL_STATES}
        for item in self.items(day):
            found[item.state].append(item)
        return found

    def findings(self, day):
        """The agent's findings, each with its facts and its guesses and the file lines they point at."""
        document = read_json(self.folder(day) / "findings.json")
        entries = document.get("findings") if isinstance(document, dict) else None
        return [finding_of(entry) for entry in entries if isinstance(entry, dict)] if isinstance(entries, list) else []

    def _looked_at(self, day):
        """What `./pm review` looks at for this day: the drafts with their decisions, and the explanations."""
        self.folder(day)
        return look(self.root, day)

    def drafts(self, day):
        return drafts_of(self.folder(day), self._looked_at(day))

    def explanations(self, day):
        return explanations_of(self._looked_at(day))

    def waiting(self, day):
        """What needs a person on this day. Nothing here decides it."""
        return waiting_of(self._looked_at(day))

    def scorecard(self, day):
        """The scorecard a person's `score` wrote, or None when the day has not been scored."""
        text = read_text(self.folder(day) / "scorecard.md")
        if text is None:
            return None
        return Scorecard(tuple(ScoreLine(line["label"], line["got"], line["of"]) for line in score_lines(text)), text)

    def next_runs(self, now=None):
        """The next five runs of the schedule, none while it is only the example. Raises schedule.ConfigError, with plain
        sentences, when it cannot be used."""
        config = schedule.load_config(self.root)
        return [NextRun(**row) for row in schedule.next_to_run(config, now or datetime.now(timezone.utc))]

    def agent_runs(self, day):
        """The runs of the agent for this day, oldest first: how each ended, its turns and estimated cost, and what ran it."""
        self.folder(day)
        return [agent_run_of(record) for record in agent_record.read_records(self.root, day)]

    def morning(self, day, now=None):
        """Everything above in one value. A schedule that cannot be used is a note, not an error."""
        folder = self.folder(day)
        info = self._looked_at(day)
        evidence = read_evidence(folder)
        run = read_json(folder / "run.json")
        items = items_of(evidence)
        notes = list(info["notes"])
        try:
            coming = self.next_runs(now)
        except schedule.ConfigError as problem:
            coming = []
            notes.append("The schedule cannot be used, so there are no next runs (%s)." % " ".join(problem.problems))
        return Morning(
            day, folder.is_dir(), run.get("run_id") if isinstance(run, dict) else None, (evidence or {}).get("phase"),
            (evidence or {}).get("trading_date"), tuple(markets_of(evidence)), tuple(items),
            {state: sum(1 for item in items if item.state == state) for state in ALL_STATES
             if any(item.state == state for item in items)},
            tuple(self.findings(day)), tuple(drafts_of(folder, info)), tuple(explanations_of(info)), waiting_of(info),
            self.scorecard(day), tuple(coming), tuple(self.agent_runs(day)), tuple(notes))


# ---- the command: python3 -m premarket export <day> [--json] -------------------------------------------------
def market_line(market):
    when = "%s min to open" % minutes_text(market.minutes_to_open) if market.minutes_to_open is not None else ""
    return "  %-5s %-5s %-10s %s" % (market.mic, market.region, market.phase, when)


def render(morning):
    """The morning in plain lines for a person at a terminal."""
    if not morning.has_run:
        return ["There is no run of %s yet (runs/%s is not there). Start with: %s morning %s" % (
            morning.day, morning.day, PM, morning.day)]
    counts = ", ".join("%d %s" % (number, state) for state, number in morning.item_counts.items())
    waiting = {"drafts": len(morning.waiting.drafts), "to_confirm": len(morning.waiting.explanations)}
    lines = ["The morning of %s. This only reads: it changes nothing." % morning.day,
             "Run %s, phase %s, trading date %s." % (morning.run_id or "(none on record)", morning.phase or "unknown",
                                                    morning.trading_date or "unknown"),
             "", "Markets"]
    lines += [market_line(market) for market in morning.markets] or ["  None yet."]
    lines += ["", "Items: %s (%d in all)." % (counts or "none", len(morning.items)), "", "Findings"]
    lines += ["  %-8s %-17s %-18s %s" % (f.finding_id, f.state, f.owner, f.title) for f in morning.findings] or ["  None yet."]
    lines += ["", "Drafts"]
    lines += ["  %-30s %s%s" % (d.name, d.state, " (gate closed)" if d.gate_closed_because else "")
              for d in morning.drafts] or ["  None yet."]
    lines += ["", "Waiting for a person: %s." % waiting_text(waiting)]
    if morning.scorecard:
        lines += ["", "Score"] + ["  %s %d/%d" % (line.label, line.got, line.of) for line in morning.scorecard.lines]
    if morning.agent_runs:
        last = morning.agent_runs[-1]
        cost = "cost %s (an estimate)" % dollars(last.cost_usd) if last.cost_usd is not None else "cost not known"
        ran_by = ", by %s%s" % (", ".join(last.models), " on Claude Code %s" % last.claude_code_version
                               if last.claude_code_version else "") if last.models else ""
        lines += ["", "The agent, last run%s: %s in %s, %s, %s%s." % (
            " (%s)" % last.runtime if last.runtime else "", last.outcome, how_long(last.duration_s or 0),
            plural(last.turns or 0, "turn"), cost, ran_by)]
    lines += ["", "Next runs"]
    lines += ["  %s  %s" % (run.local, run.job) for run in morning.next_runs] or ["  None."]
    return lines + [""] * bool(morning.notes) + list(morning.notes)


def command_export(args):
    """Print a day's morning. With --json, one JSON document. It reads and prints: it writes nothing."""
    desk = Desk(args.root)
    try:
        morning = desk.morning(args.scenario)
    except ValueError as problem:
        complain(str(problem))
        return 2
    if args.json:
        print(json.dumps(asdict(morning), indent=2, ensure_ascii=False))
    else:
        print("\n".join(render(morning)))
    return 0
