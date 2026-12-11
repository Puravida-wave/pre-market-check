"""The one plain line the history screen shows for a row of the history: what the row records, said in words, one function for each table.

A line is written from the fields of the row only, and from the fields that are the desk's own: who decided, what they decided, which run,
which check, which file was read. It never holds a cell of the client's input files (an item's `observed`, its id, the rows it cites) and
never the words a person or a program wrote beside a record (a note, a reason, a log line, the text of a draft). The history does not hold
those either: a row written since `"shape": 2` keeps their sha256 only, and a row of the older shape may still hold them, so this screen
leaves them out of both. A screen that shows what the history holds shows what happened, not what was said."""
from __future__ import annotations

import unicodedata
from collections.abc import Callable
from typing import Any

from premarket.core.names import HIDDEN_IN_A_NAME
from premarket.core.textutil import clip, plural
from premarket.launch.skill_versions import short
from premarket.ledger.sources import TABLES

from desk.views.pieces import state_words

LINE_LIMIT = 200                   # the longest line, with its mark of a cut
CUT = "…"
NO_NAME = "(no name)"              # a record that names nobody: said so, never made up
ROW_UNREADABLE = "a row whose text cannot be read"
TABLE_UNKNOWN = "a row of a table this program does not know"
SAID_AS_DONE = ("approved", "rejected", "confirmed", "refused")      # the decisions of a draft and of an explanation, as a verb
MODES_OF_THE_AGENTS = ("run", "recheck")


def plain(value: object) -> str:
    """A text as one plain line: a line break or a run of spaces is one space, and a character nobody can see (a control character, a
    zero width character, a direction mark) is left out."""
    seen = "".join(char for char in " ".join(str(value).split()) if unicodedata.category(char) not in HIDDEN_IN_A_NAME)
    return " ".join(seen.split())


def text(fields: dict[str, Any], key: str) -> str | None:
    """The text a field holds, as one plain line, or None when it holds no text: a field that is missing, empty, or not text is not said."""
    value = fields.get(key)
    return (plain(value) or None) if isinstance(value, str) else None


def count(fields: object, key: str) -> int | None:
    """The whole number a field holds, or None: a field that is missing or not a count is never said as 0."""
    value = fields.get(key) if isinstance(fields, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def number(fields: dict[str, Any], key: str) -> str | None:
    """A number or a text a field holds, as it is written, or None. A true or false is not one."""
    value = fields.get(key)
    if isinstance(value, str):
        return text(fields, key)
    return str(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def said(fields: dict[str, Any], key: str, template: str) -> str:
    """The template with a field's text in it (", approved by %s"), or nothing when the field holds none."""
    value = text(fields, key)
    return template % value if value else ""


def read_receipts(fields: dict[str, Any]) -> str:
    """A file a run read: "read borrow_check.csv in run practice-...: 3 rows"."""
    line = "read {}{}".format(text(fields, "file") or "a file", said(fields, "run", " in run %s"))
    rows = count(fields, "rows")
    return line if rows is None else "{}: {}".format(line, plural(rows, "row"))


def runs(fields: dict[str, Any]) -> str:
    """A run of the checks: "run practice-20261210T172902Z: 82 items"."""
    line = said(fields, "run", "run %s") or "a run"
    items = count(fields.get("totals"), "items")
    return line if items is None else "{}: {}".format(line, plural(items, "item"))


def flags(fields: dict[str, Any]) -> str:
    """An item a check flagged: the check, the state the engine gave it and its owner. Never the item's id or what it observed."""
    label = " ".join(part for part in (text(fields, "check"), text(fields, "check_name")) if part)
    state = text(fields, "state")
    line = f"check {label}: an item" if label else "a flagged item"
    return line + (f" in state {state_words(state)}" if state else "") + said(fields, "owner", ", owner %s")


def drafts(fields: dict[str, Any]) -> str:
    """A draft of the agent's: its owner and the run, never its text."""
    return (said(fields, "owner", "draft for %s") or "a draft") + said(fields, "run", ", written in run %s")


def decided_on(fields: dict[str, Any]) -> str:
    """What a decision was about: the owner a draft is for, an explanation, or a market."""
    kind, subject = text(fields, "kind"), text(fields, "subject")
    if kind == "explanation":
        return "the agent's explanation of a flagged item"        # its id holds a value of the client's files: it is not said
    if kind != "draft":
        return subject or "a market"
    owner = subject.rsplit("/", 1)[-1] if subject else ""
    owner = owner[:-3] if owner.lower().endswith(".md") else owner
    return f"the draft for {owner}" if owner else "a draft"


def decisions(fields: dict[str, Any]) -> str:
    """What a person decided: approved or rejected a draft, confirmed or refused an explanation, held or traded a market."""
    who, decision, thing = text(fields, "who") or NO_NAME, text(fields, "decision"), decided_on(fields)
    if text(fields, "kind") == "market" and decision in ("hold", "trade"):
        return f"{who} decided to {decision} {thing}"
    if decision in SAID_AS_DONE:
        return f"{who} {decision} {thing}"
    return f"{who} recorded a decision on {thing}"


def agent_runs(fields: dict[str, Any]) -> str:
    """A run or a recheck of the agents: the day, how it ended and how many turns it took."""
    mode = text(fields, "mode")
    line = (f"agent {mode}" if mode in MODES_OF_THE_AGENTS else "agent work") + said(fields, "day", " on %s")
    turns = count(fields, "turns")
    ended = [word for word in (text(fields, "outcome"), plural(turns, "turn") if turns is not None else None) if word]
    return "{}: {}".format(line, ", ".join(ended)) if ended else line


def agent_steps(fields: dict[str, Any]) -> str:
    """A call the guard logged: which tool, and whether the guard blocked it. Never what the call was given."""
    who = said(fields, "agent", "helper %s") or "the agent"
    line = "{} used {}".format(who, text(fields, "tool") or "a tool")
    return line + (", and the guard blocked it" if fields.get("blocked") is True else "")


def desk_log(fields: dict[str, Any]) -> str:
    """A line of the desk log: who, what kind of line, the day and whether it was refused. Never the words of the line."""
    parts = [text(fields, "actor") or NO_NAME, text(fields, "kind"), said(fields, "day", "for %s"),
             "refused" if fields.get("blocked") is True else ""]
    return "desk log: {}".format(", ".join(part for part in parts if part))


def open_issues(fields: dict[str, Any]) -> str:
    """An open issue a person approved for a day: who approved it and when it is to be rechecked. Never its text."""
    line = said(fields, "issue_id", "open issue %s") or "an open issue"
    return (line + said(fields, "day", " for %s") + said(fields, "approved_by", ", approved by %s")
            + said(fields, "recheck_before", ", to recheck before %s"))


def feedback_cases(fields: dict[str, Any]) -> str:
    """What the history keeps of the notes: a receipt of a notes file and how many notes it holds, or (when a person has turned the text on)
    a note, said by who left it and what it is about, never by its words."""
    if text(fields, "kind") == "note_file":
        notes = count(fields, "notes")
        line = "receipt of %s" % (text(fields, "file") or "a notes file")
        return line if notes is None else "{}, {}".format(line, plural(notes, "note"))
    about = fields.get("about")
    about_kind = text(about, "kind") if isinstance(about, dict) else None
    line = {"item": "a note on an item", "market": "a note on a market", "draft": "a note on a draft"}.get(about_kind or "", "a note")
    return line + said(fields, "by", ", by %s") + said(fields, "day", ", for %s")


def skill_versions(fields: dict[str, Any]) -> str:
    """A version of a skill a person accepted: the skill, the version as a sentence shows it and who accepted it."""
    version = text(fields, "version")
    line = (text(fields, "skill") or "a skill") + (f" changed to version {short(version)}" if version else " changed")
    return line + said(fields, "accepted_by", ", accepted by %s")


def limit_changes(fields: dict[str, Any]) -> str:
    """A limit a person set: who, which setting and its new value. Never why."""
    value = number(fields, "value")
    line = "{} set {}".format(text(fields, "set_by") or NO_NAME, text(fields, "setting") or "a limit")
    return line if value is None else f"{line} to {value}"


def writers() -> dict[str, Callable[[dict[str, Any]], str]]:
    """The function that writes the line of each table of the history, by the table's name. The tables are the engine's one list of them
    (premarket/ledger/sources.py TABLES), and each table's function is the one above named as the table: a table with none is left out,
    and a row of it is said to be of a table this program does not know."""
    named = globals()
    return {table: named[table] for table in TABLES if callable(named.get(table))}


def what_of(table: str, fields: dict[str, Any] | None) -> str:
    """The line for a row of `table` whose record is `fields` (None when the row's text is not a record): one plain line of at most
    LINE_LIMIT characters. A table this program does not know, or a row that cannot be read, is said so and nothing of it is quoted."""
    write = writers().get(table)
    if write is None:
        return TABLE_UNKNOWN
    if fields is None:
        return ROW_UNREADABLE
    return clip(plain(write(fields)), LINE_LIMIT, CUT)
