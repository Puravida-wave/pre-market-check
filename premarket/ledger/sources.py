"""What the history takes in: the records the app keeps as files, read as plain values and cut down to what the history keeps. This module only
reads. It writes nothing and knows no database: premarket/ledger/history.py adds what it finds, in the order it finds it.

The rule: the history keeps who, what, when and where (the file and the line), and the sha256 of what a check used. In real use the inputs hold
every trade of the firm, so the history must never become a second copy of the desk's data: it never keeps a value of the client's files, and
never text that may quote one (a note, a reason, a search pattern, a line of a log, a draft). A field that holds such text is kept as
`<name>_sha256`, the sha256 of what it said, so a person who has the text can prove it is the text, and it is None when the field said
nothing. `reduced` does this for every record that is not chosen field by field: a field it does not name is fingerprinted, never copied, so a
field the app adds tomorrow does not reach the history as a value.

Where each table's records come from, and what is kept of them:

  runs, read_receipts   runs/<day>/run.json, and runs/<day>/history/<run id>/run.json for a run that a later run of the day moved aside.
                        read_receipts: each input file's receipt (its name, its row count and its sha256: a hash of the whole file, not data).
                        runs: the run's id, times, settings and totals; each step by its number, key and name, and what it said as a sha256
                        (a step's words can quote a cell: the error that stopped the market table does)
  flags                 the evidence.json beside each of those: one row for each item, with the item (see below), its check, state, owner, the
                        limit used and where that limit comes from (config, not the client's data), and the file and line it cites with the
                        sha256 of each cited row (premarket/ledger/rows.py). Not what the check observed, and never the cells it cites
  drafts                runs/<day>/drafts/*.md: the draft's name, owner, sha256 and length, never its text. A decision points at a draft by its sha256
  decisions             approvals.json, confirmations.json and board_decisions.json of each day: approvals, confirmations, holds, trades. Who, what,
                        when and the seal the person read. The item a confirmation is about, and the items an approval says were out of date
                        (see below). A person's note only as a sha256
  desk_log, agent_runs, agent_steps
                        runs/desk.log.jsonl, runs/agent.log.jsonl, runs/.activity.jsonl: one row for each line, with who, what kind, when, whether
                        the guard blocked it and the file a step touched. The words of a line (its text, a step's summary and pattern, a reason,
                        a run's note) only as a sha256. The record's key is the sha256 of the whole line, so a line is proved by hashing it.
                        What the agent asked for is its own words: the path of a call is kept only when it names a file or folder the project
                        has, and the helper it named only when it is one of the engine's helpers (see AGENT_ASKED_PATHS), else as a sha256
  skill_versions        runs/skill_versions.jsonl, which `premarket skill accept` writes: one row for each accepted version, read by the reader
                        of that command (premarket/launch/skill_versions.py) and no other, so a line it refuses is said and never half taken
  open_issues           memory/<day>.json, the open issues a person approved: the ids, the items they are about (see below), dates, approver
                        and the file and line they come from. The issue's text only as a sha256
  feedback_cases        feedback/notes/<day>.json, the one kind of file the code writes into feedback/: a receipt of each file (the file, how
                        many notes it holds and its sha256) and nothing a note says. See KEEP_FEEDBACK_TEXT below
  limit_changes         the `Set by <name> at <time>` note that `premarket set` writes beside a limit, in config/thresholds.json and
                        config/routing.json: who, when, which setting and its value. The reason a person gave only as a sha256

An item is "<check>:<the key cell as the file has it>" (premarket/core/items.py), so its id is a value of the client's file: a bank, an alert, a
security. The history never keeps it as it is. It keeps the item's check and the sha256 of its id (`kept_item`), and keeps it so in every
place the item reaches it: the flag's field, key and source, a decision's subject and record, the items an approval says were out of date,
and an open issue's list. The same item is the same text in each, so the history still joins a flag, the decisions about it and the issues
that name it, across runs. A person who has the id proves it is the item by hashing it.

The fingerprint of a cited row is the sha256 of the row's text exactly as the input file has it. It is taken from inputs/<day>/<file> only
when that file is the one the run read: its sha256 starts with the run's receipt. Otherwise the cite says `"sha256": None` and why
(`why_not`: no_receipt, file_missing, file_unreadable, file_changed or no_such_line), and a fingerprint that was taken is never taken back:
a later sync keeps it when the input has since been replaced (see `cited_rows`).

Every row of a table this rule changed (RESHAPED) carries `"shape": 2`. A row without it was written before the rule and may hold values:
it is never rewritten. The first sync after the rule adds each of those records again in the new shape, as a new version that replaces the old
row. The tables that never held a value (read_receipts, feedback_cases, skill_versions) carry no mark.

The rows written before an item was kept as a fingerprint, and before the path and the helper of the agent's calls were, still hold what
they held: the history only takes new rows, and nothing here moves them. Where a record's key is the same as before (a decision, an open
issue, a line of a log) the next sync adds it again without the value, as a new version that replaces the older, as for any record that
changes, and the older row stays. A flag's key was the item's id and is the item's fingerprint now, so the item's flag is a new record and
nothing replaces the older flag; `cited_rows` reads what the older one took of the rows it cites.

Every record has a key that never changes, so reading it twice finds the same record. A record that a run rewrites (a run, a flag, a
draft, an open issue, a limit) is named by its place, and when its text has changed the history adds the new text as a new row that
replaces the old one. A record that is only ever added (a line of a log, a decision) is named by what it says: its sha256, and `#2`,
`#3` for the same text said again. Neither kind is read by position, so a log that is moved away or a folder that is cleared never makes
a new record look like a rewrite of an old one.

A file that cannot be read is never taken for an empty one: it is said in `problems`, and the rest is still read.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Collection, Dict, Iterator, List, Optional, Set, Tuple

from premarket.core import atomic, settings
from premarket.ledger import rows as history_rows
from premarket.launch import skill_versions
from premarket.agent.run import HELPERS
from premarket.core.textutil import plural

TABLES = ("read_receipts", "runs", "flags", "drafts", "decisions", "agent_runs", "agent_steps", "desk_log", "open_issues",
          "feedback_cases", "skill_versions", "limit_changes")

# What of run.json goes into a runs row: the field's name there, and the key it is read from. Everything else is left out on purpose,
# and tests/unit/ledger/test_history.py fails when the engine writes a key that is in neither list, so a new field is chosen for, not lost.
RUN_FIELDS = {"run": "run_id", "phase": "phase", "at": "at", "until": "until", "started_at": "started_at", "finished_at": "finished_at",
              "clock_utc": "clock_utc", "rules_version": "rules_version", "settings_fingerprint": "settings_fingerprint",
              "totals": "totals", "steps": "steps"}
RUN_LEFT_OUT = ("inputs", "scenario")      # the inputs are the read receipts; the scenario is the name of the day's folder
# The same for an item of evidence.json. `evidence` (where it cites) and `rule` (which rule decided the state) are read apart below. `observed`
# is what the check saw in the client's rows, so it is left out: what the history keeps of the rows is the fingerprint of each one it cites.
FLAG_FIELDS = {"item_id": "item_id", "check": "check_id", "state": "state", "owner": "owner",
               "limit_used": "expected", "limit_source": "expected_source", "settings_fingerprint": "settings_fingerprint"}
FLAG_ITEMS = ("item_id",)                      # of these, the field that holds the item's id: kept as `kept_item` says, never as the file has it
ITEM_LEFT_OUT = ("scope", "notes", "blocking", "needs_agent_review", "route_hint", "recheck_minutes", "minutes_to_open", "incident",
                 "rules_version", "ids", "observed")
# The files of decisions in a day's folder: the file, what kind of decision it holds, the field that names what was decided on, and the
# field that holds the seal the person read (a draft's sha256, an explanation's digest). The board's record has no seal: the app checks
# the market's digest before it records a hold or a trade, and does not write it. A confirmation is decided on an item, whose id is kept as
# `kept_item` says.
DECISION_FILES = (("approvals.json", "draft", "draft", "sha256"),
                  ("confirmations.json", "explanation", "item_id", "digest"),
                  ("board_decisions.json", "market", "market", None))
# What the history takes of feedback/, in one place: a receipt only (the file, how many notes it holds and its sha256), never what a note says,
# who wrote it or what it is about. Nothing else in this file opens feedback/, and the other sources (the logs, the decisions, the runs, memory/,
# config/) carry no text taken from it: tests/unit/ledger/test_history_feedback.py checks both.
#
# The wall now exists: the history folder, history/, is walled off from the agent as feedback/ is (NO_READ in .claude/hooks/guard.py, the Read
# denies at the root and at any depth and the Edit deny in .claude/settings.json, their copies under workshop/start/, and
# tests/unit/practice/test_wall_places.py), and `history seal` writes its sealed files inside that folder. A folder config/history.json names instead of
# history/ must be walled the same way before any text goes into it.
# The switch is still off, so the history fails closed: tests/unit/ledger/test_history_feedback.py holds the receipt-only history as shipped. To keep the
# full text of the notes, a person sets KEEP_FEEDBACK_TEXT to True and changes that test with it. The notes then come in as they are written,
# one row for each note. A history written with the switch off keeps its receipts, and the notes added after the switch is turned on follow them.
KEEP_FEEDBACK_TEXT = False
FEEDBACK_NOTES = ("feedback", "notes")      # the only place the history opens in feedback/
LOGS = (("desk.log.jsonl", "desk_log"), ("agent.log.jsonl", "agent_runs"), (".activity.jsonl", "agent_steps"))

# What the history keeps of a record, and nothing more. A field in none of these lists is a value or a sentence that may quote one: `reduced`
# keeps it as `<name>_sha256`. Every name below is an id, a name of a person or a file, a time, a count, a state or a switch that the app itself
# writes; adding a name here is the decision that its field never holds a value of the client's files or words of a person.
SHAPE = 2           # a row of a table this rule changed carries "shape": 2; a row written before the rule has none
RESHAPED = ("runs", "flags", "drafts", "decisions", "agent_runs", "agent_steps", "desk_log", "open_issues", "limit_changes")
SHA_OF = "_sha256"  # the end of the name of a field that is kept as the fingerprint of what it said
STEP_KEEP = ("n", "key", "name")
DECISION_KEEP = ("draft", "sha256", "decision", "by", "role", "at", "story_at", "finding_id", "engine_state", "digest", "market",
                 "recorded_at")                        # not `note`: what a person said beside a decision
DECISION_ITEMS = ("item_id",)                          # what an item's id is kept as: see `reduced`
OUT_OF_DATE = "out_of_date"                            # what an approval says was out of date: {"settings": [...], "items": [...]}
OUT_OF_DATE_KEEP = ("settings",)                       # the settings that moved, in the desk's words (the limits are config, not the client's data)
OUT_OF_DATE_ITEMS = ("items",)
LOG_KEEP = {
    "desk_log": ("ts", "source", "actor", "kind", "blocked", "day", "starts"),
    "agent_runs": ("day", "mode", "runtime", "started_at", "finished_at", "outcome", "subtype", "duration_s", "turns", "cost_usd", "refused",
                   "session_id", "claude_code_version", "sdk_version", "models", "model_usage", "limits", "settings_fingerprint", "skills"),
    "agent_steps": ("ts", "session", "session_id", "tool", "blocked", "agent", "agent_id", "agent_type", "subagent_type", "call_id", "path",
                    "resolved", "kind", "by", "removed", "replaced"),     # not `summary`, `pattern`, `reason` or `description`
}
# What the agent asked for, in the guard's log: a path (`path`, and `resolved`, where a write lands) and the helper it named (`subagent_type`,
# and `agent` and `agent_type`, which the guard fills from it). These are its own words, so each is kept as it is only when what it holds is
# a thing the project has, and as `<name>_sha256` otherwise: a path that names a file or a folder in the project (a path is where, not data),
# a helper that is one of the engine's helpers (premarket/agent/run.py). Every other field of the log is kept as LOG_KEEP says.
AGENT_ASKED_PATHS = ("path", "resolved")
AGENT_ASKED_HELPERS = ("agent", "agent_type", "subagent_type")
SKILL_KEEP = ("skill", "version", "previous", "because_of", "tests", "accepted_by", "role", "at")   # `because_of` is the path of a file
ISSUE_KEEP = ("day", "example", "issue_id", "opened_on", "recheck_before", "approved_by", "approved_at")     # not `text`
ISSUE_ITEMS = ("item_ids",)
LIMIT_KEEP = ("setting", "value", "set_by", "set_at", "file", "story_at")                             # not `why`

INPUTS_FOLDER = "inputs"      # under the repo's root: a day's input files are in inputs/<day>/
# Why a cited row has no fingerprint (`why_not` of a cite): the run has no receipt for the file, the file is gone or cannot be read, it is
# not the file the run read, or it has no row at that line.
NO_RECEIPT, FILE_MISSING, FILE_UNREADABLE, FILE_CHANGED, NO_SUCH_LINE = ("no_receipt", "file_missing", "file_unreadable", "file_changed",
                                                                         "no_such_line")
NOT_TAKEN = {"sha256": None, "why_not": NO_SUCH_LINE}      # the fingerprint of a cite that names no file or no line
SHA256 = re.compile(r"[0-9a-f]{64}")

# What `collect` asks to know of the history: the newest body held for a record (a table and a key), or None when it holds none.
Held = Callable[[str, str], Optional[Dict[str, Any]]]


@dataclass(frozen=True)
class Record:
    """One record of a source file, ready for the history: its table, its key, where it came from and what it says."""
    table: str
    key: str
    source: str
    body: Dict[str, Any]


def canonical(value: Any) -> str:
    """The value as canonical JSON: keys sorted, no spaces, and every character outside plain ASCII written as an escape, so the same
    value is the same text on any machine and in any database, whatever its characters or collation."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def fingerprint(value: Any) -> str:
    """The sha256 of the value's canonical JSON, in hex."""
    return hashlib.sha256(canonical(value).encode("ascii")).hexdigest()


def refuse_constant(name: str) -> Any:
    raise ValueError("%s is not JSON" % name)


def parse_json(text: str) -> Any:
    """The JSON in the text, as every reader of the engine parses it (atomic.parse_json), and more strictly: ValueError for NaN and Infinity too,
    which are not JSON, and which no other database reads."""
    return atomic.parse_json(text, parse_constant=refuse_constant)


def text_sha256(value: Any) -> Optional[str]:
    """The sha256, in hex, of what a field said: of a text as UTF-8, so a person who has the text gets it by hashing the text, and of anything
    else as canonical JSON. None for a field that said nothing (None or an empty text)."""
    if value is None or value == "":
        return None
    text = value if isinstance(value, str) else canonical(value)
    return hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()


CHECK_ID = re.compile(r"(?:0|[1-9][0-9]?)[a-z]?")             # the shape of the id of a check: "3", "6b", "10". Not the list of the checks: the
                                                               # history is loaded where the code that computes is not (premarket/practice)
ID_SEPARATOR = ":"                                             # between an item's check and its key: "<check>:<key>" (premarket/core/items.py)
ITEM_MARK = "#"                                                # in a flag's source, between the file and the item: "runs/<day>/evidence.json#3:<64 hex>"


def kept_item(item_id: Any) -> Optional[str]:
    """An item as the history keeps it: the id of its check, a colon and the sha256 of the whole id, `3:<64 hex>`. The id is "<check>:<the key
    cell as the file has it>", a value of the client's file, so it is never kept as it is; the same id is the same text wherever it is kept,
    so the history still joins the records of one item. An id that does not start with a check's id and a colon (so that a cell is not taken
    for one), and anything that is not text, is kept as its sha256 alone. None for an id that said nothing."""
    digest = text_sha256(item_id)
    check, separator, _ = item_id.partition(ID_SEPARATOR) if isinstance(item_id, str) else ("", "", "")
    return "%s%s%s" % (check, ID_SEPARATOR, digest) if digest and separator and CHECK_ID.fullmatch(check) else digest


def kept_items(value: Any) -> Any:
    """`kept_item` of each id of a list, and of whatever else a field that should hold a list of ids holds in its place."""
    return [kept_item(item_id) for item_id in value] if isinstance(value, list) else kept_item(value)


def reduced(entry: Dict[str, Any], keep: Collection[str], items: Collection[str] = ()) -> Dict[str, Any]:
    """What the history keeps of a record it does not choose field by field: the fields named in `keep` as they are, the fields named in
    `items` (they hold an item's id, or a list of ids) as `kept_items` says, and every other field as `<name>_sha256`, the fingerprint of
    what it said. The record is never kept whole, so a field the app adds tomorrow is fingerprinted and never copied."""
    kept: Dict[str, Any] = {}
    for name, value in entry.items():
        if name in items:
            kept[name] = kept_items(value)
        elif name in keep:
            kept[name] = value
        else:
            kept[name + SHA_OF] = text_sha256(value)
    return kept


def where_of(entry: Any) -> Dict[str, Any]:
    """The file and the line an entry names, and nothing else it holds: the cells of a row it cites are not copied."""
    entry = entry if isinstance(entry, dict) else {}
    return {"file": entry.get("file"), "line": entry.get("line")}


def row_key(entry: Dict[str, Any]) -> Optional[Tuple[str, int]]:
    """(file, line) of a cite that names a file and a line a row can be at, else None."""
    file, line = entry.get("file"), entry.get("line")
    named = isinstance(file, str) and file and isinstance(line, int) and not isinstance(line, bool) and line > 0
    return (file, line) if named else None


def line_body(line: bytes, keep: Collection[str], vouched: Callable[[str, Any], bool]) -> Dict[str, Any]:
    """What the history keeps of a line of a log: the line as a dict, `reduced` to the fields in `keep` that `vouched` lets be kept as they
    are (`Reading.vouched`: what the agent asked for is, only when the project or the engine has it). A line that is not a JSON object is
    kept as the sha256 of its bytes, under `unreadable_line_sha256`: a line is never dropped, and never kept as it stands."""
    try:
        value = parse_json(line.decode("utf-8"))
    except ValueError:
        value = None
    if not isinstance(value, dict):
        return {"unreadable_line" + SHA_OF: hashlib.sha256(line).hexdigest()}
    return reduced(value, [name for name in keep if vouched(name, value.get(name))])


class Reading:
    """One pass over a repo's files: the records it finds, and a sentence for each file that could not be read."""

    def __init__(self, root: Path, held: Optional[Held] = None) -> None:
        self.root = root
        self.records: List[Record] = []
        self.problems: List[str] = []
        self.receipts: Dict[str, Dict[str, Any]] = {}      # {run id: {input file: the receipt the run kept of it}}
        self._said: Dict[Tuple[str, str], int] = {}
        self._held = held
        self._places: Dict[str, bool] = {}                 # {a path a log named: whether the project has it}: a log names the same few paths

    def held(self, table: str, key: str) -> Optional[Dict[str, Any]]:
        """The newest body the history holds for a record, or None: it holds none, or this reading was not given a way to ask."""
        return self._held(table, key) if self._held is not None else None

    def name(self, path: Path) -> str:
        """A path as a person knows it: from the repo's folder, with forward slashes."""
        try:
            return path.relative_to(self.root).as_posix()
        except ValueError:
            return path.as_posix()

    def names_a_place(self, path: Any) -> bool:
        """True when `path` is a relative path that names a file or a folder the project has, by names that are all there (a name that is
        not there could hold anything the agent wrote, even when a `..` leads past it) and that stays inside the project. A path is where, not
        data. An absolute path is never one: the guard writes the project's own paths from its folder, and a folder of this machine is not
        kept."""
        if not isinstance(path, str) or not path or Path(path).is_absolute():
            return False
        if path not in self._places:
            try:
                self._places[path] = (self.root / path).resolve(strict=True).is_relative_to(self.root.resolve())
            except (OSError, ValueError, RuntimeError):      # a missing name, a NUL in the text, a loop of links
                self._places[path] = False
        return self._places[path]

    def vouched(self, name: str, value: Any) -> bool:
        """Whether a field of a line of a log may be kept as it is: every field may, but what the agent asked for (AGENT_ASKED_PATHS and
        AGENT_ASKED_HELPERS), which only when it names a place of the project or one of the engine's helpers. A field with no value may."""
        if value is None:
            return True
        if name in AGENT_ASKED_PATHS:
            return self.names_a_place(value)
        return name not in AGENT_ASKED_HELPERS or value in HELPERS

    def add(self, table: str, key: str, source: str, body: Dict[str, Any]) -> None:
        """Add a record. A row of a table that carries the rule (RESHAPED) is marked with its shape."""
        self.records.append(Record(table, key, source, dict(body, shape=SHAPE) if table in RESHAPED else body))

    def add_said(self, table: str, key: str, source: str, body: Dict[str, Any]) -> None:
        """Add a record that is only ever added and is named by what it says: the same text said again is another record, `key#2`."""
        count = self._said.get((table, key), 0) + 1
        self._said[(table, key)] = count
        self.add(table, key if count == 1 else "%s#%d" % (key, count), source, body)

    def problem(self, sentence: str) -> None:
        self.problems.append(sentence)

    def read(self, path: Path, what: str) -> Optional[Tuple[bytes, Any]]:
        """(the bytes of a file, its parsed JSON), or None when there is no such file. A file that is there and cannot be read is said in
        `problems` ("... so <what> were not added") and gives None. The bytes and the JSON come from one read, so they are the same file."""
        if not path.is_file():
            return None
        try:
            data = path.read_bytes()
            return data, parse_json(data.decode("utf-8"))
        except (OSError, ValueError) as reason:
            self.problem("%s cannot be read (%s), so %s were not added." % (self.name(path), reason, what))
            return None

    def document(self, path: Path, what: str) -> Any:
        """The parsed JSON of a file, or None when there is no such file or it cannot be read (said in `problems`, see `read`)."""
        found = self.read(path, what)
        return None if found is None else found[1]

    def lines(self, path: Path) -> Iterator[Tuple[int, bytes]]:
        """The complete lines of a log as (number, bytes), blank ones left out. What follows the last newline is a line still being
        written: it is read next time."""
        if not path.is_file():
            return
        try:
            data = path.read_bytes()
        except OSError as reason:
            self.problem("%s cannot be read (%s), so its lines were not added." % (self.name(path), reason))
            return
        pieces = data.split(b"\n")
        pieces.pop()
        for number, line in enumerate(pieces, start=1):
            if line.strip():
                yield number, line

    def folders(self, path: Path) -> List[Path]:
        """The folders in a folder, by name. None when it is not there. A folder that cannot be listed is said in `problems`."""
        try:
            return sorted(entry for entry in path.iterdir() if entry.is_dir())
        except FileNotFoundError:
            return []
        except OSError as reason:
            self.problem("%s cannot be listed (%s), so what is in it was not added." % (self.name(path), reason))
            return []

    def json_files(self, path: Path) -> List[Path]:
        try:
            return sorted(entry for entry in path.glob("*.json") if entry.is_file())
        except OSError as reason:
            self.problem("%s cannot be listed (%s), so what is in it was not added." % (self.name(path), reason))
            return []

    def row_fingerprints(self, day: str, run: str, wanted: Dict[str, Set[int]]) -> Dict[Tuple[str, int], Dict[str, Any]]:
        """{(file, line): {"sha256": ...}} for each row asked for, from the input files of the day. A row that cannot be fingerprinted has
        {"sha256": None, "why_not": <why>}. Each file is read once, and a row is fingerprinted only from the file the run read."""
        found: Dict[Tuple[str, int], Dict[str, Any]] = {}
        for file, lines in sorted(wanted.items()):
            rows, why = self.file_rows(day, run, file, lines)
            for line in sorted(lines):
                found[(file, line)] = {"sha256": rows[line]} if line in rows else {"sha256": None, "why_not": why or NO_SUCH_LINE}
        return found

    def file_rows(self, day: str, run: str, file: str, lines: Set[int]) -> Tuple[Dict[int, str], Optional[str]]:
        """({line: sha256} of the rows of `lines` in inputs/<day>/<file>, why not): why not is None when the file was read. The file must be
        one the run kept a receipt of, by a plain name (never a path that leads out of the day's folder), and must be that file."""
        receipt = self.receipts.get(run, {}).get(file)
        if not receipt or Path(file).name != file:
            return {}, NO_RECEIPT
        try:
            data = (self.root / INPUTS_FOLDER / day / file).read_bytes()
        except (FileNotFoundError, NotADirectoryError):
            return {}, FILE_MISSING
        except OSError:
            return {}, FILE_UNREADABLE
        if not history_rows.is_receipt_of(data, receipt):
            return {}, FILE_CHANGED
        try:
            return history_rows.record_fingerprints(data, lines), None
        except ValueError:
            return {}, FILE_UNREADABLE


# ---- a day of runs/ ----------------------------------------------------------------------------------------------
def steps_kept(steps: Any) -> Any:
    """The steps of a run by number, key and name, and what each one said as a sha256: a step's words can quote a cell of the client's file
    (the error that stopped the market table does). None when the run has no list of steps."""
    return [reduced(step, STEP_KEEP) if isinstance(step, dict) else {"step" + SHA_OF: text_sha256(step)} for step in steps] \
        if isinstance(steps, list) else None


def read_run(reading: Reading, day: str, folder: Path) -> Optional[str]:
    """Add the run of run.json in `folder` and its read receipts. Returns the run's id, or None when there is no run record to use."""
    path = folder / "run.json"
    record = reading.document(path, "its run and read receipts")
    if record is None:
        return None
    run = record.get("run_id") if isinstance(record, dict) else None
    if not isinstance(run, str) or not run:
        reading.problem("%s is not a run record: it has no run_id, so its run and read receipts were not added." % reading.name(path))
        return None
    source = reading.name(path)
    body = dict({"day": day}, **{name: record.get(field) for name, field in RUN_FIELDS.items()})
    reading.add("runs", run, source, dict(body, steps=steps_kept(body["steps"])))
    inputs = record.get("inputs")
    for entry in inputs if isinstance(inputs, list) else []:
        if isinstance(entry, dict) and isinstance(entry.get("file"), str):
            reading.receipts.setdefault(run, {})[entry["file"]] = entry.get("sha256")
            reading.add("read_receipts", "%s/%s" % (run, entry["file"]), "%s#%s" % (source, entry["file"]),
                        {"day": day, "run": run, "file": entry["file"], "rows": entry.get("rows"), "fingerprint": entry.get("sha256"),
                         "read_at": record.get("started_at"), "as_of": record.get("clock_utc")})
    return run


def cited(evidence: Any) -> List[Dict[str, Any]]:
    """The entries of an item's evidence, as dicts: the rows it cites."""
    return [entry for entry in evidence if isinstance(entry, dict)] if isinstance(evidence, list) else []


def cites(evidence: Any, proofs: Dict[Tuple[str, int], Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Where an item cites, as [{"file", "line", "sha256"}] (and `why_not` when the row could not be fingerprinted): the file, the line and the
    sha256 of the row's text, and never the cells of the row."""
    return [dict(where_of(entry), **proofs.get(row_key(entry) or ("", 0), NOT_TAKEN)) for entry in cited(evidence)]


def held_proofs(held: Optional[Dict[str, Any]]) -> Dict[Tuple[str, int], Dict[str, Any]]:
    """What a flag that the history holds already says of the rows it cites, by (file, line), where that is settled: a fingerprint that was
    taken, and that the file the run read has no row at that line. Why a row could not be fingerprinted now (the file is gone, or changed)
    is not settled: the file may be back."""
    found = {}
    for entry in cited(held.get("cites") if isinstance(held, dict) else None):
        sha, key = entry.get("sha256"), row_key(entry)
        if key is not None and isinstance(sha, str) and SHA256.fullmatch(sha):
            found[key] = {"sha256": sha}
        elif key is not None and sha is None and entry.get("why_not") == NO_SUCH_LINE:
            found[key] = dict(NOT_TAKEN)
    return found


def cited_rows(reading: Reading, day: str, run: str, items: List[Tuple[Dict[str, Any], Dict[str, Any]]]) -> Dict[Tuple[str, int], Dict[str, Any]]:
    """The fingerprint of each row the items of a run cite. One the history holds already is kept as it is, and never taken back because the
    input has been replaced since (the days' inputs are, every day). The others are taken from the input files, each file read once."""
    proofs: Dict[Tuple[str, int], Dict[str, Any]] = {}
    for _, item in items:
        # A history written before an item was kept as a fingerprint holds its flag under the item's own id: what it took of the rows is read
        # from there, so a fingerprint that was taken is still never taken back. The newer flag, when there is one, says it last.
        proofs.update(held_proofs(reading.held("flags", "%s/%s" % (run, item["item_id"]))))
        proofs.update(held_proofs(reading.held("flags", flag_key(run, item))))
    wanted: Dict[str, Set[int]] = {}
    for _, item in items:
        for key in (row_key(entry) for entry in cited(item.get("evidence"))):
            if key is not None and key not in proofs:
                wanted.setdefault(key[0], set()).add(key[1])
    proofs.update(reading.row_fingerprints(day, run, wanted))
    return proofs


def flag_name(item: Dict[str, Any]) -> str:
    """What names an item's flag inside its run, in its key and in its source: the item as the history keeps it, never its id."""
    return kept_item(item["item_id"]) or ""


def flag_key(run: str, item: Dict[str, Any]) -> str:
    return "%s/%s" % (run, flag_name(item))


def flag_body(day: str, run: str, check: Dict[str, Any], item: Dict[str, Any], proofs: Dict[Tuple[str, int], Dict[str, Any]]) -> Dict[str, Any]:
    rule = item.get("rule")
    body = {"day": day, "run": run, "check_name": check.get("name"), "rule": rule.get("name") if isinstance(rule, dict) else None,
            "cites": cites(item.get("evidence"), proofs)}
    body.update({name: kept_items(item.get(field)) if name in FLAG_ITEMS else item.get(field) for name, field in FLAG_FIELDS.items()})
    return body


def read_evidence(reading: Reading, day: str, folder: Path, run: str) -> None:
    """Add a flag for each item of the evidence sheet in `folder`, as an item of `run`, with the fingerprint of each row it cites."""
    path = folder / "evidence.json"
    sheet = reading.document(path, "its flags")
    if sheet is None:
        return
    checks = sheet.get("checks") if isinstance(sheet, dict) else None
    if not isinstance(checks, list):
        reading.problem("%s has no list of checks, so its flags were not added." % reading.name(path))
        return
    left = 0                                  # the checks without a list of items, and the items without an id: said, never skipped quietly
    whole: List[Tuple[Dict[str, Any], Dict[str, Any]]] = []
    for check in checks:
        items = check.get("items") if isinstance(check, dict) else None
        if not isinstance(items, list):
            left += 1
            continue
        for item in items:
            if isinstance(item, dict) and isinstance(item.get("item_id"), str):
                whole.append((check, item))
            else:
                left += 1
    proofs = cited_rows(reading, day, run, whole)
    for check, item in whole:
        reading.add("flags", flag_key(run, item), "%s%s%s" % (reading.name(path), ITEM_MARK, flag_name(item)),
                    flag_body(day, run, check, item, proofs))
    if left:
        reading.problem("%s has %s that %s not whole, so %s not added." % (
            reading.name(path), plural(left, "item or check", "items or checks"), "is" if left == 1 else "are",
            "it was" if left == 1 else "they were"))


def read_drafts(reading: Reading, day: str, folder: Path, run: str) -> None:
    """Add each draft in drafts/ as the draft of `run`: its owner, its name, the sha256 of its bytes and their length. Never its text."""
    drafts = folder / "drafts"
    for path in sorted(drafts.glob("*.md")) if drafts.is_dir() else []:
        try:
            data = path.read_bytes()
        except OSError as reason:
            reading.problem("%s cannot be read (%s), so it was not added." % (reading.name(path), reason))
            continue
        reading.add("drafts", "%s/%s" % (run, path.name), reading.name(path),
                    {"day": day, "run": run, "owner": path.stem, "name": path.name, "sha256": hashlib.sha256(data).hexdigest(),
                     "length": len(data)})


def decision_record(entry: Dict[str, Any]) -> Dict[str, Any]:
    """What the history keeps of a decision's own record: DECISION_KEEP as it is, the item it is about as `kept_item` says, and a note, and
    any field nobody chose, as a sha256. What an approval made beside out-of-date findings says was out of date (`out_of_date`) keeps its
    settings, which are the desk's own words about its limits, and its items as `kept_item`s, and the rest of it as sha256s."""
    record = reduced({name: value for name, value in entry.items() if name != OUT_OF_DATE}, DECISION_KEEP, DECISION_ITEMS)
    behind = entry.get(OUT_OF_DATE)
    if isinstance(behind, dict):
        record[OUT_OF_DATE] = reduced(behind, OUT_OF_DATE_KEEP, OUT_OF_DATE_ITEMS)
    elif OUT_OF_DATE in entry:
        record[OUT_OF_DATE + SHA_OF] = text_sha256(behind)
    return record


def read_decisions(reading: Reading, day: str, folder: Path) -> None:
    """Add every decision in the day's approvals, confirmations and board decisions: who decided what and when, and the seal they read. What a
    person wrote beside it (its note) is kept as a sha256, and an item as `kept_item` says. The decision is named by the sha256 of its whole entry,
    note included."""
    for file, kind, subject, seal in DECISION_FILES:
        path = folder / file
        entries = reading.document(path, "its decisions")
        if entries is None:
            continue
        if not isinstance(entries, list):
            reading.problem("%s is not a list of decisions, so its decisions were not added." % reading.name(path))
            continue
        for position, entry in enumerate(entries, start=1):
            if not isinstance(entry, dict):
                reading.problem("Entry %d of %s is not a decision, so it was not added." % (position, reading.name(path)))
                continue
            said = entry.get(subject)
            body = {"day": day, "kind": kind, "decision": entry.get("decision"), "subject": kept_items(said) if subject in DECISION_ITEMS else said,
                    "who": entry.get("by"), "role": entry.get("role"), "at": entry.get("at"), "seal": entry.get(seal) if seal else None,
                    "record": decision_record(entry)}
            reading.add_said("decisions", "%s/%s/%s" % (day, kind, fingerprint(entry)), "%s#%d" % (reading.name(path), position), body)


def read_archive(reading: Reading, day: str, folder: Path) -> None:
    """Add the runs of the day that a later run moved to history/<run id>/, each with its evidence sheet."""
    for archived in reading.folders(folder / "history"):
        run = read_run(reading, day, archived) or archived.name
        read_evidence(reading, day, archived, run)


def read_day(reading: Reading, day: str, folder: Path) -> None:
    run = read_run(reading, day, folder)
    if run is not None:
        read_evidence(reading, day, folder, run)
        read_drafts(reading, day, folder, run)
    elif (folder / "evidence.json").is_file() or (folder / "drafts").is_dir():
        reading.problem("%s has evidence or drafts but no run.json that can be read, so they were not added." % reading.name(folder))
    read_archive(reading, day, folder)
    read_decisions(reading, day, folder)


# ---- the logs and the files outside runs/<day>/ ---------------------------------------------------------------------
def read_log(reading: Reading, name: str, table: str) -> None:
    """Add each complete line of runs/<name> as a record of `table`: named by the sha256 of the line, so hashing the line proves it, and keeping
    who, what kind, when and where of it (LOG_KEEP). The words of a line are kept as a sha256."""
    path = reading.root / "runs" / name
    for number, line in reading.lines(path):
        reading.add_said(table, hashlib.sha256(line).hexdigest(), "%s:%d" % (reading.name(path), number),
                         line_body(line, LOG_KEEP[table], reading.vouched))


def read_skill_versions(reading: Reading) -> None:
    """Add each skill version `skill accept` recorded, through the reader that command has: one parser reads the record. A record it
    refuses (a line that is not an accepted version, a file that is not text) is said and none of it is added, as it would be a record
    with a hole in it; the next sync reads it again."""
    try:
        accepted = skill_versions.read_accepted(reading.root)
    except skill_versions.SkillVersionError as problem:
        reading.problem("The skill versions were not added: %s" % problem)
        return
    path = reading.name(reading.root / skill_versions.LOG)
    for position, entry in enumerate(accepted, start=1):
        try:
            key = fingerprint(entry)
        except ValueError:          # NaN and Infinity are read by the reader but are not JSON
            reading.problem("Version %d of %s holds a value that is not JSON, so it was not added." % (position, path))
            continue
        reading.add_said("skill_versions", key, "%s#%d" % (path, position), reduced(entry, SKILL_KEEP))


def issue_body(day: str, issue: Dict[str, Any], example: bool) -> Dict[str, Any]:
    """What the history keeps of an open issue. Its items are kept as `kept_item` says, and its `source` is the file and line it names, and
    nothing else it holds."""
    body = dict(issue, day=day, example=example)
    source = body.pop("source", None)
    kept = reduced(body, ISSUE_KEEP, ISSUE_ITEMS)
    if isinstance(source, dict):
        kept["source"] = where_of(source)
    elif source is not None:
        kept["source" + SHA_OF] = text_sha256(source)
    return kept


def read_memory(reading: Reading) -> None:
    """Add the open issues a person approved, from memory/<day>.json: their ids, dates and approver and the file and line they come from.
    The issue's text is kept as a sha256."""
    for path in reading.json_files(reading.root / "memory"):
        document = reading.document(path, "its open issues")
        if document is None:
            continue
        issues = document.get("open_issues") if isinstance(document, dict) else None
        if not isinstance(issues, list):
            reading.problem("%s has no list of open issues, so its open issues were not added." % reading.name(path))
            continue
        day = document["day"] if isinstance(document.get("day"), str) and document["day"] else path.stem
        for position, issue in enumerate(issues, start=1):
            if not isinstance(issue, dict):
                reading.problem("Open issue %d of %s is not an issue, so it was not added." % (position, reading.name(path)))
                continue
            name = issue["issue_id"] if isinstance(issue.get("issue_id"), str) and issue["issue_id"] else "#%d" % position
            reading.add("open_issues", "%s/%s" % (day, name), "%s#%s" % (reading.name(path), name),
                        issue_body(day, issue, document.get("example") is True))


def read_notes(reading: Reading) -> None:
    """Add what the history takes of the notes people left, feedback/notes/<day>.json: the receipt of each file, and with KEEP_FEEDBACK_TEXT
    also the notes. Read the comment at KEEP_FEEDBACK_TEXT before changing anything here."""
    for path in reading.json_files(reading.root.joinpath(*FEEDBACK_NOTES)):
        found = reading.read(path, "its notes")
        if found is None:
            continue
        data, notes = found
        name = reading.name(path)
        if not isinstance(notes, list):
            reading.problem("%s is not a list of notes, so its notes were not added." % name)
        elif not KEEP_FEEDBACK_TEXT:
            reading.add("feedback_cases", name, name, {"day": path.stem, "kind": "note_file", "file": name, "notes": len(notes),
                                                       "sha256": hashlib.sha256(data).hexdigest()})
        else:
            for position, note in enumerate(notes, start=1):
                if not isinstance(note, dict):
                    reading.problem("Note %d of %s is not a note, so it was not added." % (position, name))
                    continue
                reading.add_said("feedback_cases", "%s/%s" % (path.stem, fingerprint(note)), "%s#%d" % (name, position),
                                 dict(note, day=path.stem, kind="note"))


def limit_holders(reading: Reading) -> Iterator[Tuple[str, Dict[str, Any], str, Path]]:
    """(the setting's key, the block that holds it, its field, its file) for the borrow limit and each route's recheck minutes."""
    config = reading.root / "config"
    thresholds = reading.document(config / settings.THRESHOLDS, "its limit changes")
    borrow = thresholds.get("borrow") if isinstance(thresholds, dict) else None
    if isinstance(borrow, dict):
        yield settings.BORROW_LIMIT, borrow, "min_approval_ratio", config / settings.THRESHOLDS
    routing = reading.document(config / settings.ROUTING, "its limit changes")
    routes = routing.get("routes") if isinstance(routing, dict) else None
    for route, holder in sorted(routes.items()) if isinstance(routes, dict) else []:
        if isinstance(holder, dict):
            yield settings.RECHECK + route, holder, "recheck_minutes", config / settings.ROUTING


def read_limits(reading: Reading) -> None:
    """Add each limit a person set with `premarket set`: who, when and what it was set to, from the note that command writes beside the value.
    The reason the person gave is kept as a sha256. A limit nobody set that way has no note of that shape and is no change."""
    for key, holder, field, path in limit_holders(reading):
        shown = settings.view_of(key, holder, field)
        if not shown["set_by"]:
            continue
        body = {"setting": key, "value": shown["value"], "set_by": shown["set_by"], "set_at": shown["set_at"], "why": shown["why"],
                "file": shown["file"]}
        if "story_at" in shown:
            body["story_at"] = shown["story_at"]
        reading.add("limit_changes", "%s@%s" % (key, shown["set_at"]), "%s#%s" % (reading.name(path), key), reduced(body, LIMIT_KEEP))


def collect(root: Any, held: Optional[Held] = None) -> Tuple[List[Record], List[str]]:
    """Every record of the repo at `root`, in a fixed order, and a sentence for each file that could not be read. Nothing is written. `held`
    answers what the history holds of a record (see `cited_rows`: a fingerprint it holds is kept)."""
    reading = Reading(Path(root), held)
    for folder in reading.folders(reading.root / "runs"):
        if not folder.name.startswith("."):
            read_day(reading, folder.name, folder)
    for name, table in LOGS:
        read_log(reading, name, table)
    read_skill_versions(reading)
    read_memory(reading)
    read_notes(reading)
    read_limits(reading)
    return reading.records, reading.problems
