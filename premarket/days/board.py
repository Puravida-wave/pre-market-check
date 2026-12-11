"""The 07:55 board of a day, made from the files of its run. The workshop app and the desk dashboard both ask it: each says what its
answer is when there is no board. Code sets every status (premarket/review/board.py); this file reads the run's files and hands them over."""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from premarket.review import board, gate
from premarket.core import story
from premarket.days.reading import read_evidence, read_json


class NoRun(board.BoardError):
    """The checks have not run for the day, so there is nothing for the board to show."""


class RunNotFinished(board.BoardError):
    """The checks have not run to step 6, where code lists what it found against each market."""


def board_time(root: Path, evidence: Dict[str, Any]) -> str:
    """The time the board is for: the story's board time when the run was judged at the day's own clock, else the run's own clock."""
    own = evidence.get("clock_utc")
    day_clock = story.read_story(root / "config")["clock"]
    return (story.moment(root / "config", "board") or own or "") if own in (None, day_clock) else own


def make_day_board(root: Path, runs: Path, inputs: Path, name: str) -> Dict[str, Any]:
    """The board of day `name`, from `runs/<name>` and `inputs/<name>`. Raises NoRun before the checks have run, RunNotFinished before
    they have run to step 6, and BoardError (its own sentence) when a file the board needs cannot be read."""
    folder = runs / name
    evidence = read_evidence(folder)
    if evidence is None:
        raise NoRun("There is no run for %s yet, so there is nothing for the board to show. Run the checks first." % name)
    record = read_json(folder / "run.json")
    if isinstance(record, dict) and isinstance(record.get("until"), int) and record["until"] < 6:
        raise RunNotFinished("The checks for %s have run to step %d, and the board needs step 6, where code lists what it found against each "
                             "market. Run the checks to the end first." % (name, record["until"]))
    findings = read_json(folder / "findings.json")
    held = gate.checked_notes(folder, inputs / name, root / "config")    # the agents' words are shown only once code has checked them
    check = read_json(folder / "citation_check.json")
    behind = check.get("out_of_date") if isinstance(check, dict) and isinstance(check.get("out_of_date"), dict) else {}
    return board.build_board(root / "config", evidence, findings if isinstance(findings, dict) else None, board.lenient_decisions(folder),
                             board.agent_status(folder), board_time(root, evidence), held, gate.what_moved(behind))
