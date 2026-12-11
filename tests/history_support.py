"""A made-up repo for the tests of the history: small records in the shapes the app writes, in a temp folder. Nothing here is the client's
data, and nothing here touches the live repo. This module holds no test."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone

import support
from premarket.ledger import history

RUN = "practice-20261104T074500Z"
LATER_RUN = "practice-20261104T140000Z"
NOW = datetime(2026, 11, 4, 8, 0, 0, tzinfo=timezone.utc)
LATER = datetime(2026, 11, 4, 9, 0, 0, tzinfo=timezone.utc)
CELL = "UBS_CELL_FROM_THE_CLIENTS_FILE"      # a value of a source row: the history must never hold it

RUN_RECORD = {
    "run_id": RUN, "scenario": "practice", "phase": "auto", "at": "07:45", "until": 6,
    "started_at": "2026-11-04T07:45:00Z", "finished_at": "2026-11-04T07:45:03Z",
    "steps": [{"n": 1, "key": "trigger", "name": "Trigger", "summary": "auto-phase run for practice"}],
    "inputs": [{"file": "alerts_check.csv", "rows": 5, "sha256": "ae8b1c183cf6"},
               {"file": "borrow_check.csv", "rows": 3, "sha256": "0f0e0d0c0b0a"}],
    "totals": {"checks": 1, "items": 2}, "clock_utc": "07:45", "rules_version": "1", "settings_fingerprint": "93a2dbf144ba",
}


def item(item_id, state, observed):
    """One item of an evidence sheet, as the engine writes it, with a cell of the client's file in its evidence."""
    return {"item_id": item_id, "check_id": "3", "state": state, "scope": {"type": "broker", "value": "UBS", "region": None},
            "observed": observed, "expected": "approved borrow of at least 0.85 of requested",
            "expected_source": "config/thresholds.json borrow.min_approval_ratio", "owner": "Broker", "route_hint": "borrow_broker_side",
            "evidence": [{"file": "borrow_check.csv", "line": 3, "fields": {"Broker": CELL, "Requested": "76500000"}}],
            "rule": {"name": "no_answer", "inputs": {"missing": ["approved is blank"]}}, "settings_fingerprint": "93a2dbf144ba"}


EVIDENCE = {"scenario": "practice", "trading_date": "2026-11-04", "checks": [
    {"check_id": "3", "name": "Borrow", "items": [item("3:UBS", "missing_evidence", "approved is blank"),
                                                 item("3:J.P. Morgan", "discrepancy", "approved 61200000 of requested 76500000")]}]}
APPROVAL = {"draft": "Broker.md", "sha256": "a" * 64, "decision": "approved", "by": "Ana Silva", "role": "aomc_analyst",
            "at": "2026-11-04T07:56:00Z", "note": "read it"}
CONFIRMATION = {"item_id": "3:UBS", "finding_id": "F-10", "engine_state": "missing_evidence", "digest": "b" * 64, "decision": "confirmed",
                "by": "Ana Silva", "role": "aomc_analyst", "at": "2026-11-04T07:57:00Z", "note": ""}
HOLD = {"market": "XLON", "decision": "hold", "by": "Ben Okoro", "role": "execution_trader", "at": "07:55",
        "recorded_at": "2026-11-04T07:58:00Z"}
SKILL_VERSION = {"skill": "borrow-followup", "version": "7c2e9a1f" * 8, "previous": None, "because_of": "UBS blank read as zero",
                 "tests": {"passed": True, "summary": "12 passed"}, "accepted_by": "Ana Silva", "role": "engineer",
                 "at": "2026-11-04T09:00:00Z"}
DESK_LINES = [
    {"ts": "2026-11-04T07:56:00Z", "source": "person", "actor": "Ana Silva", "kind": "decision", "text": "approved Broker.md",
     "detail": None, "blocked": False, "day": "practice"},
    {"ts": "2026-11-04T07:56:30Z", "source": "wall", "actor": "the wall", "kind": "blocked", "text": "refused 1 request at the wall (host)",
     "detail": None, "blocked": True, "day": None},
]
STEP_LINES = [
    {"ts": "2026-11-04T07:50:00Z", "session": "s1", "tool": "Read", "summary": "runs/practice/evidence.json", "blocked": False,
     "reason": None, "agent": None},
    {"ts": "2026-11-04T07:50:05Z", "session": "s1", "tool": "Bash", "summary": "python3 -m premarket approve practice Broker.md",
     "blocked": True, "reason": "Only a named person approves.", "agent": None},
]
AGENT_RUN = {"day": "practice", "mode": "run", "runtime": "cli", "started_at": "2026-11-04T07:48:00Z", "finished_at": "2026-11-04T07:55:00Z",
             "outcome": "done", "subtype": "success", "duration_s": 420.0, "turns": 31, "cost_usd": 3.2, "refused": 1, "note": "",
             "session_id": "s1", "claude_code_version": "2.1.333", "sdk_version": None, "models": ["claude-opus-5-5"],
             "model_usage": {"claude-opus-5-5": {}}, "limits": {"max_turns": 60, "max_minutes": 30, "max_budget_usd": 5},
             "settings_fingerprint": "c" * 64}
ISSUE = {"issue_id": "OI-1", "item_ids": ["3:UBS"], "text": "UBS has not answered the borrow request; recheck before 08:00.",
         "source": {"file": "borrow_check.csv", "line": 3}, "opened_on": "2026-11-04", "recheck_before": "08:00",
         "approved_by": "Example only", "approved_at": "2026-11-04T07:30:00Z"}
NOTE_SENTENCE = "Ping the Zurich line before the open, as agreed on the call."
NOTE_ONLY = (NOTE_SENTENCE, "Nora Notetaker", "9:ONLY_IN_THE_NOTE")      # values that no record but the note holds: none may be in the history
NOTE = {"id": 1, "about": {"kind": "item", "id": NOTE_ONLY[2]}, "text": NOTE_SENTENCE, "by": NOTE_ONLY[1],
        "role": "aomc_analyst", "at": "2026-11-04T07:59:00Z"}
THRESHOLDS = {"borrow": {"min_approval_ratio": 0.85, "_source": "Set by Ana Silva at 2026-11-04T07:46:10Z. Why: the room's number.",
                         "_story_at": "07:46"}}
ROUTING = {"routes": {"borrow_broker_side": {"recheck_minutes": 10, "_source": "Set by Ben Okoro at 2026-11-04T07:47:00Z."},
                      "feed_down": {"recheck_minutes": 5, "_source": "Approved by the desk."}}}
DRAFTS = {"Broker.md": "# Escalation draft: Broker\n**To:** Broker\n", "Platform_Support.md": "# Escalation draft: Platform Support\n"}
TABLES = ("read_receipts", "runs", "flags", "drafts", "decisions", "agent_runs", "agent_steps", "desk_log", "open_issues",
          "feedback_cases", "skill_versions", "limit_changes")
ROWS_OF_THE_MORNING = {"read_receipts": 2, "runs": 1, "flags": 2, "drafts": 2, "decisions": 3, "agent_runs": 1, "agent_steps": 2,
                       "desk_log": 2, "open_issues": 1, "feedback_cases": 1, "skill_versions": 1, "limit_changes": 2}


def sha_of(text):
    """The sha256 of a text as UTF-8, in hex: what a person gets by hashing it themselves."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def receipt_of(data):
    """The receipt the engine keeps of an input file (premarket/pipeline/steps.py, `load`): the first 12 characters of the sha256 of its bytes."""
    return hashlib.sha256(data).hexdigest()[:12]


def rows_in(folder):
    """Every row of the history in a folder, oldest first, read through the same interface the program uses."""
    with history.open_store(folder, create=False, read_only=True) as store:
        return list(store.rows())


def kept_id(item_id):
    """An item's id as the history keeps it: its check, a colon and the sha256 of the whole id. Worked out here from the rule, not by the
    program's own function, so a test that uses it checks the program."""
    return "%s:%s" % (item_id.split(":")[0], sha_of(item_id))


def columns_of(connection):
    """[(name of the table or view, name of the column)] for each column of each table and view of a database."""
    names = [name for (name,) in connection.execute("SELECT name FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY name")]
    return [(name, column[1]) for name in names for column in connection.execute('PRAGMA table_info("%s")' % name)]


def found_in(folder, needle):
    """Where a text is in the history's folder, in any case: each column of each table and view of the database (as "table.column"), the
    database file's own bytes, and every file under the folder (the sealed ones). [] when it is nowhere."""
    needle = needle.lower()
    connection = sqlite3.connect("%s?mode=ro" % (folder / history.DATABASE).resolve().as_uri(), uri=True)
    try:
        query = 'SELECT COUNT(*) FROM "%s" WHERE instr(lower(CAST("%s" AS TEXT)), ?) > 0'
        found = ["%s.%s" % (name, column) for name, column in columns_of(connection)
                 if connection.execute(query % (name, column), (needle,)).fetchone()[0]]
    finally:
        connection.close()
    files = sorted(entry for entry in folder.rglob("*") if entry.is_file())
    return found + [path.relative_to(folder).as_posix() for path in files if needle.encode("utf-8") in path.read_bytes().lower()]


class MadeUpRepo(support.TempCase):
    """A temp folder that is a repo's root, with helpers to write records into it and to look at the history it makes."""

    def setUp(self):
        super().setUp()
        self.root = self.tmp / "repo"
        self.root.mkdir()

    def put_inputs(self, files, day="practice"):
        """Write input files of a day under inputs/<day>/ and answer their read receipts, as run.json's `inputs` holds them."""
        receipts = []
        for name, text in files.items():
            data = text.encode("utf-8")
            path = self.root / "inputs" / day / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            receipts.append({"file": name, "rows": max(0, len(text.splitlines()) - 1), "sha256": receipt_of(data)})
        return receipts

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def write_json(self, relative, document):
        return self.write(relative, json.dumps(document, indent=2) + "\n")

    def write_lines(self, relative, documents):
        return self.write(relative, "".join(json.dumps(document) + "\n" for document in documents))

    def add_line(self, relative, document):
        with open(str(self.root / relative), "a", encoding="utf-8") as stream:
            stream.write(json.dumps(document) + "\n")

    def make_the_morning(self):
        """Every kind of record the history takes in, once, in the shapes the app writes them."""
        day = "runs/practice/"
        self.write_json(day + "run.json", RUN_RECORD)
        self.write_json(day + "evidence.json", EVIDENCE)
        for name, text in DRAFTS.items():
            self.write(day + "drafts/" + name, text)
        self.write_json(day + "approvals.json", [APPROVAL])
        self.write_json(day + "confirmations.json", [CONFIRMATION])
        self.write_json(day + "board_decisions.json", [HOLD])
        self.write_lines("runs/desk.log.jsonl", DESK_LINES)
        self.write_lines("runs/agent.log.jsonl", [AGENT_RUN])
        self.write_lines("runs/.activity.jsonl", STEP_LINES)
        self.write_lines("runs/skill_versions.jsonl", [SKILL_VERSION])
        self.write_json("memory/practice.json", {"day": "practice", "example": True, "open_issues": [ISSUE]})
        self.write_json("feedback/notes/practice.json", [NOTE])
        self.write_json("config/thresholds.json", THRESHOLDS)
        self.write_json("config/routing.json", ROUTING)

    def sync(self, now=NOW):
        return history.sync(self.root, now=now)

    def folder(self):
        return history.history_folder(self.root)

    def rows(self):
        """Every row of the history, oldest first, read through the same interface the program uses."""
        return rows_in(self.folder())

    def rows_of(self, table):
        return [row for row in self.rows() if row.table_name == table]

    def bodies_of(self, table):
        return [json.loads(row.body) for row in self.rows_of(table)]

    def sql(self, statement, *values):
        """Run one statement on the database file itself, the way someone with the file in their hands would. Returns the rows it gives."""
        connection = sqlite3.connect(str(self.folder() / history.DATABASE), isolation_level=None)
        try:
            return connection.execute(statement, values).fetchall()
        finally:
            connection.close()
