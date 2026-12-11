"""The one plain line the history page shows for a row, its `what` on GET /history (desk/views/history_words.py). One function for each
table, written from the fields of the row only. It never holds a value from the client's input files and never the words of a note, a
reason or a log line, whatever the row carries.

The first test asks it of the App: what a person records is on the page in its line, and the words of their note are not. The next two ask
it of the rows the engine's own writer keeps of the made-up histories of tests/unit/ledger/test_history_keeps.py: every table says its line
from the
fields it keeps, and a row of the older shape says the line of the row that replaces it (both moved from that file, as the engine no
longer imports the App's words). The rest ask the function GET /history calls for each row,
table-driven, because the history keeps only the rows its own writer makes from the repo's
files: a row that carries a cell of a client's file, a row whose text cannot be read and a table nobody knows cannot be put on the page
by a request. Each case is a table, the body of a row of it, and the line it makes."""
from __future__ import annotations

import json
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import history_support as made_up
import pytest
from deciding_support import ANALYST, DRAFT, change, draft_digest, morning_to_decide, save_the_desk
from desk_support import PRACTICE
from fastapi.testclient import TestClient
from premarket.ledger import history
from premarket.ledger.sources import TABLES
from unit.ledger import test_history_keeps

from desk.core.context import DeskContext
from desk.views.history_words import LINE_LIMIT, what_of, writers

RUN = "practice-20261210T172902Z"
SENTINEL = "ZZ_FROM_THE_CLIENTS_FILE_OR_A_NOTE"

# (table, the body of a row, the line). The first case of each table is its whole row; the cases after it leave a field out, and a field
# that is not there is never said as nothing or as 0.
CASES = (
    ("read_receipts", {"day": "practice", "run": RUN, "file": "borrow_check.csv", "rows": 3, "fingerprint": "0f0e0d0c0b0a"},
     f"read borrow_check.csv in run {RUN}: 3 rows"),
    ("read_receipts", {"run": RUN, "file": "borrow_check.csv", "rows": 1}, f"read borrow_check.csv in run {RUN}: 1 row"),
    ("read_receipts", {"run": RUN, "file": "borrow_check.csv", "rows": None}, f"read borrow_check.csv in run {RUN}"),
    ("runs", {"run": RUN, "day": "practice", "totals": {"checks": 18, "items": 82}}, f"run {RUN}: 82 items"),
    ("runs", {"run": RUN, "totals": {"checks": 1, "items": 1}}, f"run {RUN}: 1 item"),
    ("runs", {"run": RUN, "totals": None}, f"run {RUN}"),
    ("flags", {"check": "3", "check_name": "Borrow", "state": "missing_evidence", "owner": "Broker"},
     "check 3 Borrow: an item in state missing evidence, owner Broker"),
    ("flags", {"check": "3", "check_name": "Borrow", "state": "discrepancy", "owner": None},
     "check 3 Borrow: an item in state discrepancy"),
    ("flags", {"state": "completed"}, "a flagged item in state completed"),
    ("drafts", {"owner": "Broker", "name": "Broker.md", "run": RUN}, f"draft for Broker, written in run {RUN}"),
    ("drafts", {"owner": "Broker"}, "draft for Broker"),
    ("decisions", {"kind": "draft", "decision": "approved", "subject": "Broker.md", "who": "Ana Ruiz"}, "Ana Ruiz approved the draft for Broker"),
    ("decisions", {"kind": "draft", "decision": "rejected", "subject": "Execution desk.md", "who": "Ana Silva"},
     "Ana Silva rejected the draft for Execution desk"),
    ("decisions", {"kind": "explanation", "decision": "confirmed", "subject": "3:UBS", "who": "Ana Silva"},
     "Ana Silva confirmed the agent's explanation of a flagged item"),
    ("decisions", {"kind": "explanation", "decision": "refused", "who": "Ana Silva"},
     "Ana Silva refused the agent's explanation of a flagged item"),
    ("decisions", {"kind": "market", "decision": "hold", "subject": "XLON", "who": "Ben Okoro"}, "Ben Okoro decided to hold XLON"),
    ("decisions", {"kind": "market", "decision": "trade", "subject": "XNYS", "who": "Ben Okoro"}, "Ben Okoro decided to trade XNYS"),
    ("decisions", {"kind": "draft", "decision": "approved", "subject": "Broker.md", "who": None},
     "(no name) approved the draft for Broker"),
    ("decisions", {"kind": "market", "decision": "pause", "subject": "XLON", "who": "Ben Okoro"}, "Ben Okoro recorded a decision on XLON"),
    ("agent_runs", {"day": "practice", "mode": "run", "outcome": "done", "turns": 31}, "agent run on practice: done, 31 turns"),
    ("agent_runs", {"day": "practice", "mode": "recheck", "outcome": "stopped", "turns": 1}, "agent recheck on practice: stopped, 1 turn"),
    ("agent_runs", {"day": "practice", "mode": "run", "outcome": None, "turns": None}, "agent run on practice"),
    ("agent_steps", {"tool": "Read", "blocked": False, "agent": None}, "the agent used Read"),
    ("agent_steps", {"tool": "Bash", "blocked": True, "agent": None}, "the agent used Bash, and the guard blocked it"),
    ("agent_steps", {"tool": "Grep", "blocked": False, "agent": "systems-connectivity"}, "helper systems-connectivity used Grep"),
    ("desk_log", {"actor": "Ana Silva", "kind": "decision", "source": "person", "blocked": False, "day": "practice"},
     "desk log: Ana Silva, decision, for practice"),
    ("desk_log", {"actor": "the wall", "kind": "blocked", "source": "wall", "blocked": True, "day": None},
     "desk log: the wall, blocked, refused"),
    ("open_issues", {"day": "practice", "issue_id": "OI-1", "approved_by": "Example only", "recheck_before": "08:00"},
     "open issue OI-1 for practice, approved by Example only, to recheck before 08:00"),
    ("open_issues", {"day": "practice", "issue_id": "OI-2"}, "open issue OI-2 for practice"),
    ("feedback_cases", {"kind": "note_file", "file": "feedback/notes/practice.json", "notes": 2},
     "receipt of feedback/notes/practice.json, 2 notes"),
    ("feedback_cases", {"kind": "note_file", "file": "feedback/notes/practice.json", "notes": 1},
     "receipt of feedback/notes/practice.json, 1 note"),
    ("feedback_cases", {"kind": "note", "day": "practice", "about": {"kind": "item", "id": "3:UBS"}, "by": "Nora Notetaker",
                        "text": SENTINEL},
     "a note on an item, by Nora Notetaker, for practice"),
    ("skill_versions", {"skill": "borrow-followup", "version": "7c2e9a1f" * 8, "accepted_by": "Ana Silva"},
     "borrow-followup changed to version 7c2e9a1f7c2e, accepted by Ana Silva"),
    ("limit_changes", {"setting": "borrow.min_approval_ratio", "value": 0.85, "set_by": "Ana Silva"},
     "Ana Silva set borrow.min_approval_ratio to 0.85"),
    ("limit_changes", {"setting": "recheck.borrow_broker_side", "value": 10, "set_by": None},
     "(no name) set recheck.borrow_broker_side to 10"),
)
EACH_CASE = pytest.mark.parametrize(("table", "body", "line"), CASES, ids=[line for _, _, line in CASES])

# What a row can carry that no line may hold: a cell of the client's file (`observed`, `item_id`, `cites`), the words of a note, a reason, a
# log line or a draft, and the whole of a record. Every case is made again with all of them filled in, and the line must not move.
NEVER_SAID = ("observed", "item_id", "item_ids", "cites", "evidence", "limit_used", "limit_source", "text", "note", "why", "reason",
              "summary", "detail", "record", "fingerprint", "sha256", "because_of", "tests", "previous")


def dirty(body: dict[str, Any]) -> dict[str, Any]:
    """The body of a row with the words and cells no line may hold added to it."""
    return dict(body, **{key: SENTINEL for key in NEVER_SAID if key not in body})


def test_what_a_person_records_is_on_the_history_page_in_its_line_and_the_words_of_their_note_are_not(client: TestClient,
                                                                                                       context: DeskContext) -> None:
    save_the_desk(context.root)
    morning_to_decide(context)
    history.sync(context.root)                    # what was there before: the page's newest rows are then the approval's
    body = {"day": PRACTICE, "draft": DRAFT, "decision": "approved", "by": ANALYST, "note": SENTINEL, "sha256": draft_digest(context)}
    answer = change(client, context, "POST", "/api/drafts/decision", body)
    assert answer.status_code == 200, answer.text[:300]
    latest = client.get("/api/history").json()["latest"]
    shown = [(row["table"], row["what"]) for row in latest]
    assert ("decisions", f"{ANALYST} approved the draft for Broker") in shown
    assert ("desk_log", f"desk log: {ANALYST}, decision, for {PRACTICE}") in shown
    assert [what for _, what in shown if SENTINEL in what] == []


@contextmanager
def made_up_history(case: type[made_up.MadeUpRepo]) -> Iterator[Any]:
    """A made-up history of tests/unit/ledger/test_history_keeps.py, set up as that file's own tests set it up, removed when it ends."""
    repo = case()
    try:
        repo.setUp()
        yield repo
    finally:
        repo.doCleanups()


@pytest.fixture
def kept_rows() -> Iterator[list[Any]]:
    """Every row the engine's own writer keeps of the made-up morning `TheMorningWithValues`: each of its sources carries a value or a
    sentence that may quote one, and the history is taken in once."""
    with made_up_history(test_history_keeps.TheMorningWithValues) as morning:
        yield morning.rows()


@pytest.fixture
def both_shapes() -> Iterator[tuple[list[Any], list[Any]]]:
    """(the rows of the older shape a history held, every row once the engine has taken the history in again): the made-up history
    `WhatWasWrittenBeforeIsLeftAsItWas`."""
    with made_up_history(test_history_keeps.WhatWasWrittenBeforeIsLeftAsItWas) as written_before:
        written_before.sync(made_up.LATER)
        yield written_before.before, written_before.rows()


def test_every_table_says_its_line_from_the_fields_the_history_keeps(kept_rows: list[Any]) -> None:
    said: dict[str, str] = {}
    for row in kept_rows:
        said.setdefault(row.table_name, what_of(row.table_name, json.loads(row.body)))
    assert said == {
        "read_receipts": f"read borrow_check.csv in run {made_up.RUN}: 2 rows",
        "runs": f"run {made_up.RUN}: 2 items",
        "flags": "check 3 Borrow: an item in state discrepancy, owner Broker",
        "drafts": f"draft for Broker, written in run {made_up.RUN}",
        "decisions": "Ana Silva approved the draft for Broker",
        "agent_runs": "agent run on practice: done, 31 turns",
        "agent_steps": "the agent used Grep, and the guard blocked it",
        "desk_log": "desk log: Ana Silva, decision, for practice",
        "open_issues": "open issue OI-1 for practice, approved by Example only, to recheck before 08:00",
        "feedback_cases": "receipt of feedback/notes/practice.json, 1 note",
        "skill_versions": "borrow-followup changed to version 7c2e9a1f7c2e, accepted by Ana Silva",
        "limit_changes": "Ana Silva set borrow.min_approval_ratio to 0.85",
    }


def test_a_row_of_the_older_shape_says_the_line_of_the_row_that_replaces_it(both_shapes: tuple[list[Any], list[Any]]) -> None:
    before, rows = both_shapes
    for old in before:
        # A flag's key is the item's fingerprint now (not its id, a value of the client's file), so no row replaces the older flag: the
        # item's flag is a new record under the new key.
        key, replaces = (f"{made_up.RUN}/{made_up.kept_id('3:UBS')}", 0) if old.table_name == "flags" else (old.record_key, old.seq)
        new = next(row for row in rows if (row.table_name, row.record_key) == (old.table_name, key) and row.replaces == replaces)
        assert what_of(old.table_name, json.loads(old.body)) == what_of(new.table_name, json.loads(new.body)), old.table_name


# ---- one function for each table -----------------------------------------------------------------------------------------------------
def test_every_table_of_the_history_has_its_function_and_there_is_none_for_another() -> None:
    assert sorted(writers()) == sorted(TABLES)


def test_every_table_has_a_case_whose_row_is_whole() -> None:
    assert sorted({table for table, _, _ in CASES}) == sorted(TABLES)


@EACH_CASE
def test_each_row_makes_its_line(table: str, body: dict[str, Any], line: str) -> None:
    assert what_of(table, body) == line


# ---- only the fields of the row ------------------------------------------------------------------------------------------------------
@EACH_CASE
def test_a_cell_of_the_clients_file_and_the_words_of_a_note_or_a_log_line_never_change_a_line(table: str, body: dict[str, Any],
                                                                                               line: str) -> None:
    assert what_of(table, dirty(body)) == line


@pytest.mark.parametrize("table", TABLES)
def test_nothing_the_rows_carry_is_said_when_the_row_has_nothing_else(table: str) -> None:
    assert SENTINEL not in what_of(table, dirty({}))


def test_a_row_whose_text_cannot_be_read_is_said_so_and_a_table_nobody_knows_is_not_named() -> None:
    assert what_of("runs", None) == "a row whose text cannot be read"
    assert what_of(f"not_a_table_{SENTINEL}", {"run": RUN}) == "a row of a table this program does not know"


# ---- a line is one plain line --------------------------------------------------------------------------------------------------------
def test_a_character_nobody_can_see_is_left_out_and_a_line_break_is_a_space() -> None:
    who = "Ana\N{RIGHT-TO-LEFT OVERRIDE}\N{ZERO WIDTH SPACE}Silva\nRuiz\x00"
    line = what_of("decisions", {"kind": "draft", "decision": "approved", "subject": "Broker.md", "who": who})
    assert line == "AnaSilva Ruiz approved the draft for Broker"
    assert [char for char in line if unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp")] == []


def test_a_long_line_is_cut_with_a_mark_at_the_limit() -> None:
    line = what_of("decisions", {"kind": "draft", "decision": "approved", "subject": "Broker.md", "who": "A" * 500})
    assert (len(line), line[-1]) == (LINE_LIMIT, "…")


def test_a_value_that_is_not_text_is_not_said() -> None:
    assert what_of("decisions", {"kind": "draft", "decision": "approved", "subject": "Broker.md", "who": 5}) == (
        "(no name) approved the draft for Broker")
    assert what_of("runs", {"run": RUN, "totals": {"items": True}}) == f"run {RUN}"
    assert what_of("runs", {"run": RUN, "totals": {"items": -1}}) == f"run {RUN}"
