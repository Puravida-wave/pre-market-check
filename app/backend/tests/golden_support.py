"""The golden harness: the App's answer at every moment of the capture, held to the recorded one (app/contract/real/*.json) byte for byte.

replay() runs the capture (tests/capture/, imported) into a folder of its own: the same mornings, in the same order, through the App
`app_of` makes, on the story's clock, each answer kept the way the capture keeps one. Replayed.difference(name) holds the file kept there to
the recorded file of the same name, byte for byte, and says where the two first differ: at a value, or, when every value is the same, at
the first line written otherwise (a key in another place).

The capture holds each answer to the status its moment expects, and to nothing more while a morning runs: an answer that is not the
recorded one is that moment's difference, and the morning goes on. A morning that cannot go on stops the replay with its own error, as it
came, and a note of the first answers kept before then that were not the recorded ones (a change the App answered otherwise is the usual
cause)."""
from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from capture.mornings import MORNINGS, Mornings, capture
from capture.recording import AppOf
from contract_support import RECORDED, endpoint_of

from desk.main import create_app

SHOWN = 5                       # the differences the note on a replay that stopped names, at most


def recorded(*endpoints: str) -> list[str]:
    """The names of the recorded answers to these endpoints, a GET or a change (`GET /api/board`, `PUT /api/desk`), in order."""
    found = []
    for path in sorted(RECORDED.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if endpoint_of(record["method"], record["path"]) in endpoints:
            found.append(path.stem)
    return found


@dataclass(frozen=True)
class Replayed:
    """The App's answers, kept in `folder` under `names` in the order they were kept; the answers that held a folder of this machine
    before the scrub; and the requests of the contract the App did not serve."""

    folder: Path
    names: tuple[str, ...]
    leaks: tuple[str, ...] = ()
    not_served: tuple[str, ...] = ()

    def difference(self, name: str) -> str | None:
        """None when the App answered byte for byte as recorded, else where the two first differ, or why they were not compared."""
        theirs, mine = RECORDED / f"{name}.json", self.folder / f"{name}.json"
        if not theirs.is_file():
            return f"{name} was never recorded."
        if not mine.is_file():
            return f"{name}: the capture kept no answer: the desk App was not asked it, or does not serve it."
        recorded_text, desk_text = theirs.read_text(encoding="utf-8"), mine.read_text(encoding="utf-8")
        if recorded_text == desk_text:
            return None
        return (first_difference(json.loads(recorded_text), json.loads(desk_text), name)
                or first_line_otherwise(recorded_text, desk_text, name))


def replay(folder: Path, *, mornings: Mornings = MORNINGS, app_of: AppOf = create_app) -> Replayed:
    """Play the recorded mornings again (every one, or only `mornings`) through the App `app_of` makes, keeping its answers in `folder`:
    the capture, as it stands, into a folder that is not the recording.

    A replay that stops before its end raises the error it stopped on, as it came, with a note of the first answers the App gave before
    then that were not the recorded ones."""
    kept: list[str] = []
    try:
        captured = capture(folder, mornings, app_of, on_kept=kept.append)
    except Exception as problem:  # raised again as it came, with the note: never swallowed, never changed
        problem.add_note(stopped(Replayed(folder, tuple(kept))))
        raise
    return Replayed(folder, captured.names, captured.leaks, captured.not_served)


def stopped(replayed: Replayed) -> str:
    """The note on a replay that stopped: the first answers the App kept before then, in order, that were not the recorded ones, one a
    line."""
    found = [difference for name in replayed.names if (RECORDED / f"{name}.json").is_file() and (difference := replayed.difference(name))]
    if not found:
        return "The replay stopped before its end. Before then, the desk App answered every recorded moment as recorded."
    return "\n".join([f"The replay stopped before its end. Before then, the desk App answered {len(found)} recorded moments otherwise; "
                      f"the first {min(len(found), SHOWN)}:", *(f"  {line}" for line in found[:SHOWN])])


def first_difference(recorded_value: object, desk_value: object, where: str) -> str | None:
    """Where two JSON values first differ, in words, or None when they are equal."""
    if isinstance(recorded_value, dict) and isinstance(desk_value, dict):
        for key in [*recorded_value, *(key for key in desk_value if key not in recorded_value)]:
            if key not in desk_value:
                return f"{where}.{key}: recorded, and the desk App left it out"
            if key not in recorded_value:
                return f"{where}.{key}: the desk App added it"
            found = first_difference(recorded_value[key], desk_value[key], f"{where}.{key}")
            if found:
                return found
        return None
    if isinstance(recorded_value, list) and isinstance(desk_value, list):
        for at, (left, right) in enumerate(zip(recorded_value, desk_value, strict=False)):
            found = first_difference(left, right, f"{where}[{at}]")
            if found:
                return found
        if len(recorded_value) != len(desk_value):
            return f"{where}: recorded {len(recorded_value)} rows, the desk App {len(desk_value)}"
        return None
    if recorded_value == desk_value and type(recorded_value) is type(desk_value):
        return None
    return f"{where}: recorded {json.dumps(recorded_value)[:200]}, the desk App {json.dumps(desk_value)[:200]}"


def first_line_otherwise(recorded_text: str, desk_text: str, where: str) -> str:
    """Where two texts of the same values first differ, by line: a key the App writes in another place than the recording has it."""
    recorded_lines, desk_lines = recorded_text.splitlines(), desk_text.splitlines()
    for at, (left, right) in enumerate(zip(recorded_lines, desk_lines, strict=False), start=1):
        if left != right:
            return (f"{where}, line {at}: the same values, written otherwise: "
                    f"recorded `{left.strip()[:200]}`, the desk App `{right.strip()[:200]}`")
    return f"{where}: the same values, written otherwise: recorded {len(recorded_lines)} lines, the desk App {len(desk_lines)}"


def recorded_names() -> Sequence[str]:
    """The name of every recorded answer, in order."""
    return [path.stem for path in sorted(RECORDED.glob("*.json"))]
