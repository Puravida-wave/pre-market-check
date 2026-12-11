"""The history (premarket/ledger/history.py) after what a person does in the App.

The engine's commands that write add what they wrote to the history at their end (premarket/cli/cli.py `synced`); what a person records in
the
App, and what a run of the agents, a recheck or the scheduler the App started wrote, is added the same way, by the history's one writer.
A history that cannot be updated is a line on the desk log and never changes the answer or its status. A sandbox keeps a history of its
own, in the copy, and never writes the repo's, even when the repo's settings name a folder outside it.

What holds in both modes is asked of the App in each (the `desk` fixture). The App's runner is the stand-in (tests/processes_support.py),
so a run of the agents never starts Claude Code. Reading the history, GET /history, is tests/test_history.py."""
from __future__ import annotations

import hashlib
import json
import os
import signal
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest import mock

import httpx
import pytest
from deciding_support import ANALYST, DRAFT, TRADER, explained_by_the_agent, save_the_desk
from desk_support import LIMIT, PORT, PRACTICE, digest_of, done, refused, tree
from history_support import kept_id
from premarket.ledger import history
from premarket.ledger.history import NOT_UPDATED, NOT_WHOLE, HistoryError
from premarket.ledger.sources import LOG_KEEP, SHAPE, collect, reduced
from processes_support import Desk, desk_of
from server_support import wait_for

from desk.core.context import open_context
from desk.settings import SANDBOX, Settings
from desk.sources.sandbox import ITS_OWN_HISTORY

BOARD = f"/api/board?day={PRACTICE}"
BUSY = "The history is busy: another program is writing to it. Try again in a moment."
SYNC = "premarket.ledger.history.sync"              # the history's one writer, as `sync_safely` calls it for the App
AGENTS = ("agents", PRACTICE)
SCHEDULE = {"day": PRACTICE, "timezone": "UTC", "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
            "jobs": [{"name": "Checks", "at": "06:00", "steps": ["run"]}]}
OUTSIDE = str(Path(tempfile.gettempdir()) / "the desk's history")      # a folder outside any copy of the repo


@pytest.fixture(params=["settings", "real_settings"], ids=["sandbox", "real"])
def desk(request: pytest.FixtureRequest) -> Iterator[Desk]:
    """The App in each mode, on the sandbox's copy and on a repo of the test's own, with an analyst, a trader and an engineer saved."""
    with desk_of(request.getfixturevalue(request.param)) as opened:
        save_the_desk(opened.root)
        yield opened


@pytest.fixture
def sandbox(settings: Settings) -> Iterator[Desk]:
    with desk_of(settings) as opened:
        save_the_desk(opened.root)
        yield opened


def rows(root: Path, table: str) -> list[dict[str, Any]]:
    """The bodies of one table's rows in the history of a data folder, oldest first."""
    with history.open_store(history.history_folder(root), create=False, read_only=True) as store:
        return [json.loads(row.body) for row in store.rows() if row.table_name == table]


def kept(table: str, lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The lines of a log as the history keeps them (premarket/ledger/sources.py): who, what kind and when as they are, the words of a
    line as their sha256, and the mark of the shape."""
    return [dict(reduced(line, LOG_KEEP[table]), shape=SHAPE) for line in lines]


def runs_logged(root: Path) -> list[dict[str, Any]]:
    """Every line of runs/agent.log.jsonl as the runner wrote it, each read as JSON."""
    text = (root / "runs" / "agent.log.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def decided(root: Path, kind: str) -> list[tuple[str, str, str]]:
    return [(row["subject"], row["decision"], row["who"]) for row in rows(root, "decisions") if row["kind"] == kind]


def said_by_the_history(desk: Desk) -> list[dict[str, Any]]:
    return [line for line in desk.lines() if line["source"] == "history"]


def a_market(desk: Desk) -> str:
    """A market of the practice board that a trader can hold or trade."""
    return next(market["mic"] for market in desk.read(BOARD)["markets"] if market["status"] in ("not_ready", "ready_with_exceptions"))


def hold(desk: Desk, mic: str, **changed: object) -> httpx.Response:
    """The trader holds a market, carrying its digest as the board shows it now."""
    market = next(market for market in desk.read(BOARD)["markets"] if market["mic"] == mic)
    return desk.post("/api/board/decision",
                     dict({"day": PRACTICE, "market": mic, "decision": "hold", "by": TRADER, "digest": market["digest"]}, **changed))


def started(desk: Desk) -> int:
    """Start a run of the agents on the practice day and wait until it says it began: its process's number."""
    done(desk.ask("/api/agents"))
    desk.began()
    at_work = desk.app.processes.at_work(AGENTS)
    assert at_work is not None, "no run of the agents is at work"
    return at_work.pid


# ---- in both modes -------------------------------------------------------------------------------------------------------------------
def test_a_hold_made_in_the_app_is_in_the_history_with_its_line_and_the_history_is_whole(desk: Desk) -> None:
    desk.run_checks()
    market = a_market(desk)
    done(hold(desk, market))
    assert history.verify(desk.root).problems == ()
    assert decided(desk.root, "market") == [(market, "hold", TRADER)]
    assert rows(desk.root, "desk_log") == kept("desk_log", desk.lines())          # the decision's line is in it too
    assert said_by_the_history(desk) == []


def test_a_word_on_an_explanation_or_a_draft_a_note_and_a_limit_are_each_in_the_history_when_the_answer_comes(desk: Desk) -> None:
    item_id = explained_by_the_agent(desk.app)["item_id"]
    digest = desk.read(f"/api/morning?day={PRACTICE}")["decide"]["explanations"][0]["digest"]
    done(desk.post("/api/explanations/decision", {"day": PRACTICE, "item_id": item_id, "decision": "confirmed", "by": ANALYST, "note": "",
                                                  "digest": digest}))
    assert decided(desk.root, "explanation") == [(kept_id(item_id), "confirmed", ANALYST)]       # the item as the history keeps it
    text = digest_of(desk.root / "runs" / PRACTICE / "drafts" / DRAFT)
    done(desk.post("/api/drafts/decision", {"day": PRACTICE, "draft": DRAFT, "decision": "approved", "by": ANALYST, "note": "",
                                            "sha256": text}))
    assert decided(desk.root, "draft") == [(DRAFT, "approved", ANALYST)]
    done(desk.post("/api/notes", {"day": PRACTICE, "about": {"kind": "market", "id": a_market(desk)}, "text": "Seen.", "by": ANALYST}))
    notes = desk.root / "feedback" / "notes" / f"{PRACTICE}.json"
    receipts = [(row["notes"], row["sha256"]) for row in rows(desk.root, "feedback_cases") if row.get("day") == PRACTICE]
    assert receipts[-1] == (len(json.loads(notes.read_text(encoding="utf-8"))), digest_of(notes))
    limit = {"key": LIMIT, "value": 0.85, "by": ANALYST, "why": "the room's number"}
    done(desk.client.put("/api/settings", json=limit, headers={"X-App-Token": desk.app.token}))
    newest = [row for row in rows(desk.root, "limit_changes") if row["setting"] == LIMIT][-1]   # the copy may bring older rows along
    assert (newest["value"], newest["set_by"], newest["why_sha256"]) == (
        0.85, ANALYST, hashlib.sha256(b"the room's number").hexdigest())
    assert history.verify(desk.root).problems == ()
    assert said_by_the_history(desk) == []


def test_a_change_that_is_refused_adds_nothing_to_the_history(desk: Desk) -> None:
    desk.run_checks()
    before = tree(desk.root / "history")
    refused(hold(desk, a_market(desk), digest="0" * 64), 409, "board_changed")
    assert tree(desk.root / "history") == before
    assert said_by_the_history(desk) == []


def test_a_history_that_cannot_be_updated_is_a_line_on_the_desk_log_and_the_answer_and_its_status_are_as_they_were(desk: Desk) -> None:
    desk.run_checks()
    market = a_market(desk)
    failures = ((HistoryError(BUSY), NOT_UPDATED % BUSY),
                (RuntimeError("the disk went away"), NOT_UPDATED % "RuntimeError: the disk went away."))
    for raised, said in failures:
        with mock.patch(SYNC, side_effect=raised):
            answer = hold(desk, market)
        assert answer.status_code == 200, answer.text[:300]
        assert answer.json() == desk.read(BOARD)                 # the board as it stands: nothing of the history
        decision, behind = desk.lines()[-2:]
        assert (decision["actor"], decision["kind"], decision["blocked"]) == (TRADER, "decision", False)
        assert (behind["actor"], behind["kind"], behind["text"], behind["blocked"], behind["day"]) == (
            "the history", "blocked", said, True, PRACTICE), type(raised).__name__
    assert decided(desk.root, "market") == []               # nothing was added, and the files are the record that was made
    history.sync(desk.root)
    assert decided(desk.root, "market") == [(market, "hold", TRADER)] * 2


def test_a_file_the_history_cannot_take_in_is_a_line_on_the_desk_log_and_the_rest_is_taken_in(desk: Desk) -> None:
    desk.run_checks()
    other = desk.root / "runs" / "worst_case"
    other.mkdir(parents=True, exist_ok=True)
    (other / "board_decisions.json").write_text("{}", encoding="utf-8")        # not a list of decisions
    market = a_market(desk)
    done(hold(desk, market))
    problems = collect(desk.root)[1]
    assert problems
    assert [(line["text"], line["blocked"], line["day"]) for line in said_by_the_history(desk)] == [
        (NOT_WHOLE % problem, True, PRACTICE) for problem in problems]
    assert decided(desk.root, "market") == [(market, "hold", TRADER)]


def test_a_run_of_the_agents_that_ends_by_itself_is_in_the_history_when_the_day_is_free(desk: Desk) -> None:
    desk.run_checks()
    os.kill(started(desk), signal.SIGUSR1)
    assert wait_for(lambda: desk.app.processes.at_work(AGENTS) is None)
    runs = runs_logged(desk.root)
    assert runs
    assert rows(desk.root, "agent_runs") == kept("agent_runs", runs)
    assert rows(desk.root, "desk_log") == kept("desk_log", desk.lines())
    assert said_by_the_history(desk) == []


def test_a_run_and_the_scheduler_stopped_in_the_app_are_in_the_history_when_the_stop_answers(desk: Desk) -> None:
    desk.run_checks()
    started(desk)
    done(desk.ask("/api/agents/stop"))
    assert rows(desk.root, "agent_runs") == kept("agent_runs", runs_logged(desk.root))
    assert rows(desk.root, "desk_log") == kept("desk_log", desk.lines())          # the line of the stop as well
    (desk.root / "config" / "schedule.json").write_text(json.dumps(SCHEDULE), encoding="utf-8")
    done(desk.post("/api/scheduler/start", {"by": ANALYST}))
    done(desk.post("/api/scheduler/stop", {"by": ANALYST}))
    assert rows(desk.root, "desk_log") == kept("desk_log", desk.lines())
    assert said_by_the_history(desk) == []


# ---- the sandbox's own history -------------------------------------------------------------------------------------------------------
def test_the_copy_keeps_a_history_of_its_own_and_the_repos_is_never_written(sandbox: Desk, settings: Settings) -> None:
    theirs = settings.root / "history"
    before = tree(theirs) if theirs.exists() else {}
    sandbox.run_checks()
    market = a_market(sandbox)
    done(hold(sandbox, market))
    assert history.history_folder(sandbox.root) == sandbox.root / "history"
    assert decided(sandbox.root, "market") == [(market, "hold", TRADER)]
    assert (tree(theirs) if theirs.exists() else {}) == before


def test_the_copy_of_a_repo_whose_history_lies_outside_it_keeps_its_own_and_never_writes_that_one(own_repo: Path, tmp_path: Path) -> None:
    theirs = tmp_path / "the desk's history"
    path = own_repo / "config" / "history.json"
    about = json.loads(path.read_text(encoding="utf-8"))["_about"]
    path.write_text(json.dumps({"_about": about, "folder": str(theirs)}), encoding="utf-8")
    with desk_of(Settings(root=own_repo, mode=SANDBOX, port=PORT)) as desk:      # copied from a repo naming a folder outside it
        for made in ("the copy as it was made", "the copy made again"):
            save_the_desk(desk.root)
            done(desk.post("/api/checks", {"day": PRACTICE, "by": TRADER}))     # the engine's own `run`, in the copy, adds to a history
            done(hold(desk, a_market(desk)))
            assert not theirs.exists(), made
            assert json.loads((desk.root / "config" / "history.json").read_text(encoding="utf-8")) == {
                "_about": f"{about} {ITS_OWN_HISTORY}", "folder": "history"}, made
            assert history.history_folder(desk.root) == desk.root / "history", made
            assert rows(desk.root, "desk_log") == kept("desk_log", desk.lines()), made
            assert said_by_the_history(desk) == [], made
            done(desk.post("/api/sandbox/reset", {"by": TRADER}))


# ---- the copy's history settings, as the App's launch makes the copy -----------------------------------------------------------------
@contextmanager
def the_copy_of(repo: Path, settings: bytes) -> Iterator[Path]:
    """The App launched in sandbox mode on a repo whose config/history.json holds `settings`: the copy's root, while the launch is open."""
    (repo / "config" / "history.json").write_bytes(settings)
    opened = open_context(Settings(root=repo, mode=SANDBOX, port=PORT))
    try:
        yield opened.root
    finally:
        opened.stop()


@pytest.mark.parametrize(("about", "folder"), [("Where it lives.", OUTSIDE), ("Where it lives.", "../history"),
                                               ("Where it lives.", "history/../../history"), (None, OUTSIDE)],
                         ids=["a folder elsewhere", "../history", "history/../../history", "a folder elsewhere and no _about"])
def test_a_folder_outside_the_copy_becomes_the_copys_own_with_the_repos_words_and_why(own_repo: Path, about: str | None,
                                                                                      folder: str) -> None:
    given = {"folder": folder} if about is None else {"_about": about, "folder": folder}
    words = ITS_OWN_HISTORY if about is None else f"{about} {ITS_OWN_HISTORY}"
    with the_copy_of(own_repo, json.dumps(given).encode("utf-8")) as copy:
        assert json.loads((copy / "config" / "history.json").read_text(encoding="utf-8")) == {"_about": words, "folder": "history"}
        assert history.history_folder(copy) == copy / "history"


@pytest.mark.parametrize("settings", [b'{\n  "_about": "Where it lives.",\n  "folder": "history"\n}\n', b'{"folder": "runs/../history"}',
                                      b'{"folder": ', b'{"folder": ""}'])
def test_a_folder_inside_the_copy_and_a_file_the_history_refuses_stay_as_the_repo_has_them(own_repo: Path, settings: bytes) -> None:
    with the_copy_of(own_repo, settings) as copy:
        assert (copy / "config" / "history.json").read_bytes() == settings
