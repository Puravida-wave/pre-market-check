"""A day's run: the files the engine and the agents wrote in runs/<day>/, read the way the workshop app and the SDK read them."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

from premarket.days.board import NoRun, RunNotFinished, make_day_board
from premarket.days.reading import check_rows, count_states, look, market_rows
from premarket.days.run import read_history, read_parts, run_clock, run_totals, steps_of
from premarket.review import board
from premarket.review.board import DECISIONS, BoardError, borrow_items, read_decisions
from premarket.review.gate import explained
from premarket.sdk import Desk, Morning, waiting_of
from pydantic import TypeAdapter

from desk.schemas.board import HoldOrTrade
from desk.schemas.engine_files import CitationCheck, EvidenceSheet, Workflow
from desk.schemas.judged import DraftMarks, JudgeFile, PathResult
from desk.schemas.run import RunRecord
from desk.sources.decided import draft_rows, explanation_rows, hold_rows
from desk.sources.files import amount_text, is_a_file, modified_at, read_head, read_object
from desk.sources.held import whole
from desk.sources.shape import DataApp
from desk.sources.unreadable import RefusedError, UnreadableError, unreadable_on_disk_error

RUN = "run.json"
READ_AS = "snapshot"       # how the run read every input today: a file kept with the run
EVIDENCE = "evidence.json"
CITATION = "citation_check.json"
WORKFLOW = "workflow.json"


def thread_rows(sheet: dict[str, Any] | None) -> list[dict[str, Any]]:
    """The threads code joined, from the evidence sheet: [{"id", "key", "item_ids"}], or none when the checks have not run. The sheet was
    held (`RunFiles.evidence`), so every thread in it is one."""
    return [{"id": thread["thread_id"], "key": thread["key"], "item_ids": list(thread["item_ids"])}
            for thread in (sheet or {}).get("threads", [])]


def run_info(record: dict[str, Any]) -> dict[str, Any]:
    """The run as GET /morning says it: its id, when it started, the time of day it judged at, its phase and the step it ran to. A key the
    record lacks is None; what a key holds is otherwise as the record holds it, so the model says whether it is what a run is."""
    return {"run_id": record.get("run_id"), "started_at": record.get("started_at"), "at": run_clock(record), "phase": record.get("phase"),
            "until": record.get("until")}


def input_row(entry: Any, record: dict[str, Any]) -> Any:  # noqa: ANN401 - an entry of the file, whatever it is
    """One file the run read as GET /pipeline says it. An entry that is not an object stays as it is, so the model says it is not a file."""
    if not isinstance(entry, dict):
        return entry
    return {"file": entry.get("file"), "rows": entry.get("rows"), "fingerprint": entry.get("sha256") or None, "read_as": READ_AS,
            "as_of": record.get("clock_utc") or None}


def file_rows(record: dict[str, Any] | None) -> Any:  # noqa: ANN401 - a list of files, or what the record holds in its place
    """Every file the run read, as run.json has them: [{"file", "rows", "fingerprint", "read_as", "as_of"}], none when there is no record
    or it names none. The fingerprint is the engine's own `sha256` of the file (the first 12 hex characters). Every input is read as a
    snapshot today: a file kept with the run. It is as of the time of day the run judged every market at (`clock_utc`). A blank is null,
    never "" or 0. What the record holds in place of a list of inputs stays as it is, so the model says it is not one."""
    if record is None:
        return []
    inputs = record.get("inputs", [])
    return [input_row(entry, record) for entry in inputs] if isinstance(inputs, list) else inputs


def no_look(day: str) -> dict[str, Any]:
    """What `look` says of a day whose decisions cannot be read: nothing is known of them, so nothing is listed."""
    return {"day": day, "has_day": True, "drafts": [], "explained": [], "notes": []}


def empty_morning(day: str, looked: dict[str, Any], sentence: str) -> Morning:
    """The SDK's morning of a day whose evidence sheet cannot be used: the day has a run, and nothing of it is shown but the sentence."""
    return Morning(day, True, None, None, None, (), (), {}, (), (), (), waiting_of(looked), None, (), (), (sentence,))


def morning_values(morning: Morning) -> dict[str, Any]:
    """The SDK's morning as plain values, as `./pm export <day> --json` prints it, but for the cost of each run of the agents: the text the
    runs of GET /logs give (`amount_text`), or None when no cost is on record, never the number as the record holds it."""
    values = asdict(morning)
    values["agent_runs"] = [dict(run, cost_usd=amount_text(run["cost_usd"])) for run in values["agent_runs"]]
    return values


SCORECARD = "scorecard.md"
SCORECARD_BYTES = 1024 * 1024         # a scorecard is a few lines: a file larger than this is not one
PATH_CHECK = "path.json"
JUDGE = "judge.json"
MARKS_SUFFIX = ".marks.json"       # the judge's marks on a draft, beside it: drafts/<owner>.marks.json
PATH_RESULT = TypeAdapter(PathResult)
JUDGE_RESULT = TypeAdapter(JudgeFile)
DRAFT_MARKS = TypeAdapter(DraftMarks)
BOARD_HOLDS = TypeAdapter(list[HoldOrTrade])
RUN_RECORD = TypeAdapter(RunRecord)
EVIDENCE_SHEET = TypeAdapter(EvidenceSheet)
WORKFLOW_FILE = TypeAdapter(Workflow)
CITATION_RESULT = TypeAdapter(CitationCheck)


@unreadable_on_disk_error
class RunFiles:
    """What a day's run holds, read once per question under the day's lock, so a decision being written is never half seen."""

    def __init__(self, app: DataApp) -> None:
        self._app = app

    def record(self, day: str) -> dict[str, Any] | None:
        """The record the engine wrote when it ran the day, or None when there is none. A record that cannot be read, or holds of what the
        screens show of it (the run, the files it read) something that is not what their models say, is UnreadableError."""
        record = read_object(self._app.runs / day / RUN)
        if record is not None:
            whole(RUN_RECORD, {**run_info(record), "files": file_rows(record)}, RUN, "the record of the run")
        return record

    def evidence(self, day: str) -> dict[str, Any] | None:
        """The evidence sheet of the day's run, or None when the checks have not run. A sheet that is there and cannot be used (it is not
        JSON, or does not fit `EvidenceSheet`: what the readers index is missing or of the wrong kind) is UnreadableError: damage is never
        "no run"."""
        return whole(EVIDENCE_SHEET, read_object(self._app.runs / day / EVIDENCE), EVIDENCE, "the evidence sheet of the run")

    def has_run(self, day: str) -> bool:
        """True when the day has a run: its evidence sheet is there, whether it can be read or not. This is the one meaning of "has a run"
        the dashboard uses."""
        return is_a_file(self._app.runs / day / EVIDENCE)

    def has_draft(self, day: str, name: str) -> bool:
        """True when the day's run holds a draft of this name, as To decide lists the drafts (`decide` of GET /morning, the engine's
        premarket/days/run.py `read_drafts`): a file runs/<day>/drafts/<name>.md that is not a link. The name is looked up among the
        drafts listed, never joined to a path."""
        folder = self._app.runs / day / "drafts"
        if not folder.is_dir():
            return False
        return any(path.name == name for path in folder.glob("*.md") if path.is_file() and not path.is_symlink())

    def items(self, day: str) -> list[dict[str, Any]]:
        """Every item of the day's run, as the evidence sheet has them, or none when the checks have not run."""
        evidence = self.evidence(day)
        return [item for check in check_rows(evidence) for item in check["items"]] if evidence else []

    def board(self, day: str) -> dict[str, Any]:
        """The 07:55 board for a day, as the workshop app builds it, the engine's own id of the item each borrow row is about (in the
        order of the rows), each market's open as the run read it from the same evidence sheet ({mic: `open_utc`}, None when the row has
        none), and what of it cannot be read, as {part: sentence}: the record of holds and trades (`decisions`, which the board
        then shows none of) and the number check's result (`number_check`, without which the agents' notes are held back). Refused as
        `no_run` before the checks have run, `run_not_finished` before they have run to step 6 and `board_unreadable` when the board
        cannot be made; UnreadableError when the evidence sheet cannot be used."""
        with self._app.day_lock(day):
            evidence = self.evidence(day)                 # a sheet that cannot be used is said, never "no run"
            try:
                board = make_day_board(self._app.root, self._app.runs, self._app.inputs, day)
            except NoRun as problem:
                raise RefusedError("no_run", str(problem)) from problem
            except RunNotFinished as problem:
                raise RefusedError("run_not_finished", str(problem)) from problem
            except BoardError as problem:
                raise RefusedError("board_unreadable", str(problem)) from problem
            damage = self._board_damage(day, board["decisions"])
        borrowed = borrow_items(evidence) if evidence is not None else []
        if len(borrowed) != len(board["borrow"]):
            raise UnreadableError(f"The run of {day} changed while its board was read. Read the board again.")
        opens = {row["mic"]: row.get("open_utc") for row in (evidence or {}).get("markets") or []}
        return {"board": board, "borrow_item_ids": [item["item_id"] for item in borrowed], "opens": opens, "damage": damage}

    def _board_damage(self, day: str, shown: list[dict[str, Any]]) -> dict[str, str]:
        """{part: sentence} for what the board is made of and cannot be read: the holds and trades, and the number check's result."""
        damage: dict[str, str] = {}
        holds = self._holds_damage(day, shown)
        if holds is not None:
            damage["decisions"] = holds
        self._said(damage, "number_check", lambda: self.citation_file(day))
        return damage

    def _holds_damage(self, day: str, shown: list[dict[str, Any]]) -> str | None:
        """The sentence that says the record of holds and trades cannot be read, or is not what the board says of it (`shown`, the
        decisions the board was made with) or what GET /feedback says of it, or None when it can be: the same file, the same verdict."""
        try:
            read_decisions(self._app.runs / day)
        except BoardError:
            return f"{DECISIONS} cannot be read, so the holds and trades are not shown."
        try:
            hold_rows(self._app.runs, day)
            whole(BOARD_HOLDS, shown, DECISIONS, "the holds and trades")
        except UnreadableError as sentence:
            return str(sentence)
        return None

    def morning_parts(self, day: str) -> dict[str, Any]:
        """Everything the first screen shows of a day: the SDK's morning, the run, the files the steps read, what the engine says waits
        for a person, the agent's explanations and whether the agents ran. `damage` says, for each part whose file cannot be read, why:
        {part: sentence}. A part that is damaged is empty where the screen counts it, and is never taken for having none."""
        app, folder = self._app, self._app.runs / day
        damage: dict[str, str] = {}
        with app.day_lock(day):
            record, _ = self._said(damage, "run", lambda: self.record(day))
            sheet, sheet_ok = self._said(damage, "evidence", lambda: self.evidence(day))
            _, readable = self._said(damage, "decide", lambda: self.decisions_on_file(day))
            citation, _ = self._said(damage, "number_check", lambda: self.citation_file(day))
            looked = look(app.root, day) if readable else no_look(day)
            morning = Desk(app.root).morning(day) if sheet_ok else empty_morning(day, looked, damage["evidence"])
            if "run" in damage:        # the SDK took its run id from the same record: none is told of a record that cannot be read
                morning = replace(morning, run_id=None)
            parts = dict(read_parts(app, day, folder), citation=citation)
            self._hold_marks(damage, folder, parts["drafts"])
            return {"morning": morning_values(morning), "record": record, "parts": parts, "looked": looked,
                    "explained": explained(folder) if readable else [], "agent": board.agent_status(folder),
                    "threads": thread_rows(sheet), "damage": damage}

    @staticmethod
    def _hold_marks(damage: dict[str, str], folder: Path, drafts: list[dict[str, Any]]) -> None:
        """Hold the judge's marks beside each draft against `DraftMarks`: the marks of a draft are those of the file, or None when it has
        none, or when it cannot be read, and `damage` then says which file and why. The engine's reader of the drafts gives a file that is
        not an object as no marks, so the seam reads each marks file itself: damage never reads as "the judge has not marked it"."""
        said = []
        for draft in drafts:
            path = folder / "drafts" / f"{draft['owner']}{MARKS_SUFFIX}"
            try:
                draft["marks"] = whole(DRAFT_MARKS, read_object(path), path.name, "the judge's marks on a draft")
            except UnreadableError as sentence:
                draft["marks"] = None
                said.append(str(sentence))
        if said:
            damage["marks"] = " ".join(said)

    def decisions_on_file(self, day: str) -> None:
        """UnreadableError naming the file of the decisions or of the confirmations of a day that cannot be read, or is not what GET
        /feedback says of it (desk/sources/decided.py): the drafts and the explanations are shown by what is on file, so a record that
        cannot be read is said and never taken for none."""
        draft_rows(self._app.runs, day, "the decisions")
        explanation_rows(self._app.runs, day)

    @staticmethod
    def _said(damage: dict[str, str], part: str, ask: Callable[[], Any]) -> tuple[Any, bool]:
        """(what `ask()` answers, True), or (None, False) with the sentence of the part that cannot be read kept in `damage`."""
        try:
            return ask(), True
        except UnreadableError as sentence:
            damage[part] = str(sentence)
            return None, False

    def workflow(self) -> dict[str, Any]:
        """workflow.json of the data's folder, as the pipeline needs it. UnreadableError when it is missing, damaged or does not fit
        `Workflow`, so a screen is never a stack trace."""
        flow = read_object(self._app.root / WORKFLOW)
        if flow is None:
            raise UnreadableError(f"{WORKFLOW} is missing in this folder, so the pipeline is not shown.")
        return whole(WORKFLOW_FILE, flow, WORKFLOW, "the workflow of the data")

    def pipeline_parts(self, day: str) -> dict[str, Any]:
        """The steps of the day as the workshop app gives them, with the totals of the run, its history and the workflow."""
        app, folder = self._app, self._app.runs / day
        with app.day_lock(day):
            flow = self.workflow()
            evidence = self.evidence(day)
            parts = dict(read_parts(app, day, folder), citation=self.citation_file(day))
            steps = steps_of(app, day, self.record(day), evidence, parts)
            totals = run_totals(app, day, evidence) if evidence is not None else None
            return {"steps": steps, "totals": totals, "history": read_history(folder), "workflow": flow,
                    "files": file_rows(self.record(day))}

    def checks_runs(self, day: str) -> list[dict[str, Any]]:
        """Every run of the checks of a day on file, oldest first: [{"run_id", "started_at", "at"}], the earlier ones from history/ and the
        current one last. `at` is the time of day the run judged every market at."""
        current = self.record(day)
        shown = [{"run_id": str(current.get("run_id") or ""), "started_at": current.get("started_at"), "at": run_clock(current)}] \
            if current is not None else []
        before = [{key: entry[key] for key in ("run_id", "started_at", "at")} for entry in reversed(read_history(self._app.runs / day))]
        return before + shown

    def scorecard(self, day: str) -> str | None:
        """The scorecard a person's score wrote, or None when the day was not scored. A scorecard that is there and is not text is
        UnreadableError: it is never "not scored"."""
        path = self._app.runs / day / SCORECARD
        return read_head(path, SCORECARD_BYTES) if is_a_file(path) else None

    def scorecard_at(self, day: str) -> str:
        """When the scorecard was written. Asked only for a scorecard that was found: UnreadableError when it cannot be looked at."""
        return modified_at(self._app.runs / day / SCORECARD)

    def path_check(self, day: str) -> dict[str, Any] | None:
        """What a person's path check wrote, or None when it was not run. A file that cannot be read, or does not fit `PathResult`, is
        UnreadableError."""
        return whole(PATH_RESULT, read_object(self._app.runs / day / PATH_CHECK), PATH_CHECK, "the path check's result")

    def judge_result(self, day: str) -> dict[str, Any] | None:
        """What the AI grader wrote, or None when it did not grade the day. A file that cannot be read, or does not fit `JudgeFile`, is
        UnreadableError. The one read of judge.json: GET /agents and GET /evals take the same verdict from it."""
        return whole(JUDGE_RESULT, read_object(self._app.runs / day / JUDGE), JUDGE, "the judge's result")

    def citation_file(self, day: str) -> dict[str, Any] | None:
        """The number check's result for the day, or None when it has not run. A file that cannot be read, or does not fit
        `CitationCheck`, is UnreadableError: it is never "has not run". The one read of citation_check.json: the screens that show the
        check, and the steps of the pipeline, take the same verdict from it."""
        return whole(CITATION_RESULT, read_object(self._app.runs / day / CITATION), CITATION, "the number check's result")

    def citation(self, day: str) -> dict[str, Any] | None:
        """The number check's result for the day under the day's lock, or None when it has not run (see `citation_file`)."""
        with self._app.day_lock(day):
            return self.citation_file(day)

    def case_of(self, day: str) -> dict[str, Any]:
        """One line of the cases: whether the day has a run, the time it was judged at, its score and its items by state."""
        with self._app.day_lock(day):
            card, _ = self._said({}, "score", lambda: self.scorecard(day))      # one scorecard that cannot be read is not the whole list's
            return {"has_run": self.has_run(day), "at": run_clock(self.record(day)), "card": card,
                    "item_counts": count_states(self.items(day))}

    def has_market(self, day: str, mic: str) -> bool:
        """True when the day's run judged this market."""
        evidence = self.evidence(day)
        return evidence is not None and any(market["mic"] == mic for market in market_rows(evidence))

    def has_item(self, day: str, item_id: str) -> bool:
        """True when this item is in the day's run."""
        return any(item["item_id"] == item_id for item in self.items(day))
