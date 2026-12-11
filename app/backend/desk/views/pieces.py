"""The pieces more than one answer is built from: the parts that could not be read, the number check, the run, and the schedule."""
from __future__ import annotations

import builtins
from collections.abc import Callable, Sequence
from types import MappingProxyType
from typing import Any, TypeVar

from premarket.days.run import changes_summary, citation_outcome

from desk.sources.files import Tail
from desk.sources.run import run_info
from desk.sources.unreadable import UnreadableError

# the step's words, and the number check's
NUMBER_CHECK_WORDS = MappingProxyType({"done": "pass", "failed": "fail", "out_of_date": "out_of_date"})
NOT_RUN = "The number check has not run for this day yet."
JOB_CARD_KEYS = ("owner", "deputy", "ready_by", "if_late")
PERSON_KEYS = ("name", "role", "codes", "set_at")                        # a person in /meta and /controls
LIMIT_KEYS = ("key", "label", "value", "unit", "set_by", "set_at")       # a limit in /meta: /controls adds why and file
ANSWER = TypeVar("ANSWER")
STORY_AT = "story_at"      # beside a time a person set, when the record holds the story's time: a record that has none has no such key


def state_words(state: object) -> str:
    """A word of the engine's (`missing_evidence`, `not_ready`) as a person reads it: "missing evidence", "not ready"."""
    return " ".join(str(state).split("_"))


def left_out(damaged: int, name: str, log: str, as_a: str = "record") -> str:
    """The one sentence that says how many lines of a log (`log`, in its own file `name`) cannot be read as a record, or as a run, and are
    left out of what is shown: a damaged line is never silently gone."""
    many = damaged != 1
    return (f"{damaged:d} line{'s' if many else ''} of {log} ({name}) could not be read as a {as_a}, so "
            f"{'they are' if many else 'it is'} left out.")


def runs_left_out(runs: Tail) -> str:
    """The sentence for the lines of the agents' log that cannot be read as a run and are left out."""
    return left_out(runs.damaged, runs.name, "the log of the agents' runs", "run")


class Problems:
    """The parts of an answer that could not be read, each with one plain sentence: [{"part", "sentence"}]. A part that could not
    be read is null in the answer, never an empty list that looks like nothing."""

    def __init__(self) -> None:
        self._found: list[dict[str, str]] = []

    def take(self, part: str, ask: Callable[[], ANSWER]) -> ANSWER | None:
        """What `ask()` answers, or None with the sentence that says why added under `part`."""
        return self.take_for((part,), ask)

    def take_for(self, parts: Sequence[str], ask: Callable[[], ANSWER]) -> ANSWER | None:
        """What `ask()` answers, or None with the same sentence added under each of `parts`, once each."""
        try:
            return ask()
        except UnreadableError as sentence:
            for part in parts:
                self.add(part, str(sentence))
            return None

    def add(self, part: str, sentence: str) -> None:
        """Say that a part could not be read. The same sentence for the same part is said once."""
        found = {"part": part, "sentence": sentence}
        if found not in self._found:
            self._found.append(found)

    def sentence_of(self, part: str) -> str | None:
        """The sentence said for a part, or None."""
        return next((found["sentence"] for found in self._found if found["part"] == part), None)

    def list(self) -> builtins.list[dict[str, str]]:
        """The problems, in the order they were found."""
        return list(self._found)


def people_rows(rows: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
    """The people of the desk with the keys of the contract's row, and `story_at` beside `set_at` when the person has one. None stays None:
    the file could not be read."""
    if rows is None:
        return None
    return [{key: row[key] for key in (*PERSON_KEYS, STORY_AT) if key in row or key in PERSON_KEYS} for row in rows]


def limit_rows(rows: list[dict[str, Any]] | None) -> list[dict[str, Any]] | None:
    """The limits as /meta gives them: who set each and when, with `story_at` beside `set_at` when the limit has one, and no more. None
    stays None: the file could not be read."""
    return None if rows is None else [{key: row[key] for key in (*LIMIT_KEYS, STORY_AT) if key in row} for row in rows]


def schedule_part(problems: Problems, ask: Callable[[], dict[str, Any]]) -> tuple[dict[str, Any] | None, str | None]:
    """(the schedule, None) or (None, the sentence that says why it cannot be used), the sentence also added under "schedule"."""
    return problems.take("schedule", ask), problems.sentence_of("schedule")


def number_check(citation: dict[str, Any] | None, unreadable: str | None = None) -> dict[str, Any]:
    """The number check as the page says it: pass, fail, out_of_date or none, one sentence in the engine's words, and its failures. When
    the file cannot be read (`unreadable` is the sentence that says so) it is none, and says that, never that it has not run."""
    if unreadable is not None:
        return {"status": "none", "sentence": unreadable, "failures": []}
    if citation is None:
        return {"status": "none", "sentence": NOT_RUN, "failures": []}
    status, sentence = citation_outcome(citation)
    return {"status": NUMBER_CHECK_WORDS[status], "sentence": sentence, "failures": list(citation.get("failures") or [])}


def run_view(record: dict[str, Any] | None) -> dict[str, Any] | None:
    """The run as the page says it: its id, when it started, the time of day it judged at, its phase and the step it ran to."""
    return None if record is None else run_info(record)


def changes_view(text: str | None) -> dict[str, str] | None:
    """What the last recheck wrote: one line that counts it and the text, or None when there was no recheck."""
    return None if text is None else {"summary": changes_summary(text), "text": text}
