"""A person's marks on the drafts, and how far the AI grader agrees: evals/golden/judge_labels.json and runs/judge_calibration.json.

Read the way premarket/judge/labels.py reads them. A draft's text is stored in the labels file and is never sent: only the mark."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from premarket.judge.judge import CALIBRATION_FILE, CONFIG_FILE, JudgeError, read_rubric, read_settings
from premarket.judge.labels import latest_labels, read_labels
from pydantic import TypeAdapter

from desk.schemas.judged import Agreement, Mark
from desk.sources.files import read_object
from desk.sources.held import whole
from desk.sources.shape import DataApp
from desk.sources.unreadable import UnreadableError, unreadable_on_disk_error

MARK_KEYS = ("criterion", "label", "by", "at", "note")
AGREEMENT_KEYS = ("status", "reason", "labelled_drafts", "overall_agreement")
CRITERION_KEYS = ("id", "catch_rate", "pass_rate", "kappa", "agreement", "fail_labels", "pass_labels")
MARKS = TypeAdapter(list[Mark])
AGREEMENT = TypeAdapter(Agreement)


def criterion_row(criterion: object) -> object:
    """One criterion of the calibration as the answer gives it: its keys, a key it lacks as None. What is not an object stays as it is, so
    the model says it is not a criterion."""
    return {key: criterion.get(key) for key in CRITERION_KEYS} if isinstance(criterion, dict) else criterion


@unreadable_on_disk_error
class MarkFiles:
    """What people marked, and the grader's agreement with them."""

    def __init__(self, app: DataApp) -> None:
        self._root = app.root
        self._runs = app.runs

    def of(self) -> dict[str, Any] | None:
        """{"marks", "agreement"} or None when nobody has labelled. A file that cannot be read is UnreadableError."""
        try:
            settings = read_settings(self._root / "config" / CONFIG_FILE, self._root)
            document = read_labels(self._root / settings["labels"], self._root)
            ids = {criterion["id"] for criterion in read_rubric(self._root / settings["rubric"], self._root)["criteria"]}
        except JudgeError as problem:
            raise UnreadableError(str(problem)) from problem
        latest, _ = latest_labels(document, ids)
        if not latest:
            return None
        name = Path(settings["labels"]).name
        return {"marks": whole(MARKS, self._marks(document, latest), name, "what people marked"), "agreement": self._agreement()}

    @staticmethod
    def _marks(document: dict[str, Any], latest: dict[Any, dict[str, Any]]) -> list[dict[str, Any]]:
        """The latest mark for each draft and criterion, in the order they were given, each with its draft's name and day."""
        rows = []
        for row in latest.values():
            draft = document["drafts"][row["draft_key"]]
            rows.append(dict({"draft": draft.get("draft"), "day": draft.get("day")}, **{key: row.get(key) for key in MARK_KEYS}))
        return rows

    def _agreement(self) -> dict[str, Any] | None:
        """What the last calibration measured, or None when there has been none."""
        record = read_object(self._runs / CALIBRATION_FILE)
        if record is None:
            return None
        found = {key: record.get(key) for key in AGREEMENT_KEYS}
        criteria = record.get("criteria")
        if isinstance(criteria, list):
            found["criteria"] = [criterion_row(criterion) for criterion in criteria]
        else:
            found["criteria"] = [] if criteria is None else criteria
        return whole(AGREEMENT, found, CALIBRATION_FILE, "what the last calibration measured")
