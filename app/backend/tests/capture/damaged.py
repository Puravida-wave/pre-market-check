"""The moments of a morning on a copy somebody damaged: a wall of the harness that is down, files of the config that are no longer JSON, a
day whose records cannot be read, and a folder of feedback/ whose files can be listed and not read. Each part that cannot be read is null
and says why, and every screen still opens."""
from __future__ import annotations

import json

from desk_support import PRACTICE

from capture.agents import DRAFTS, drafts_to_decide
from capture.desk import DRAFT, decision_on, waiting_drafts
from capture.recording import Recording, Wanted, every_get

NOT_JSON = "not json {"         # what a file holds when it cannot be read
# Of a day's run: the decisions on drafts, the holds and trades, the path check and the grader.
UNREADABLE_RECORDS = ("approvals.json", "board_decisions.json", "path.json", "judge.json")
LOCKED = "locked"               # a folder of feedback/ whose files can be listed and not read
UNREADABLE = ("config/desk.json", "config/thresholds.json")     # the roles and the people; the limits and the alert levels
SETTINGS_FILE = ".claude/settings.json"
LISTED_NOT_READ, OPEN = 0o400, 0o700


# ---- a harness that is not whole ---------------------------------------------------------------------------------------------------
def a_wall_that_is_down(m: Recording) -> None:
    """The copy's settings without their hooks: the guard no longer stands in front of the agents, and Controls must say so."""
    path = m.case.repo / SETTINGS_FILE
    settings = json.loads(path.read_text(encoding="utf-8"))
    del settings["hooks"]
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    every_get(m, "wall-down", board=409)


def files_that_cannot_be_read(m: Recording) -> None:
    """Two files of the copy's config that are no longer JSON: each part they hold is null and says why, and the page still opens."""
    for name in UNREADABLE:
        (m.case.repo / name).write_text(NOT_JSON, encoding="utf-8")
    every_get(m, "unreadable", board=409)


# A third morning, on a copy somebody damaged: first a wall of the harness, then two files of the config.
WHAT_IS_BROKEN = (a_wall_that_is_down, files_that_cannot_be_read)


# ---- a day whose records cannot be read --------------------------------------------------------------------------------------------
def records_that_cannot_be_read(m: Recording) -> None:
    """A fourth morning: there is a morning to decide, and then four files of the day's run are no longer JSON. Each part they
    hold is null and says why, the other parts are still there, and every screen still opens. A decision on a draft that was read
    before is refused, because a damaged record is never read as empty: what is on file stays."""
    drafts_to_decide(m.case)
    read_before = waiting_drafts(m)[DRAFTS[0]]
    for name in UNREADABLE_RECORDS:
        (m.case.repo / "runs" / PRACTICE / name).write_text(NOT_JSON, encoding="utf-8")
    every_get(m, "record-unreadable")
    m.when_served("refused.approvals-unreadable", "POST", DRAFT, decision_on(read_before), Wanted(409, "approvals_unreadable"))
    for what in ("feedback", "logs"):
        m.get(f"still-unreadable.{what}", f"/api/{what}?day={PRACTICE}")


def a_folder_that_cannot_be_read(m: Recording) -> None:
    """A folder of feedback/ whose files can be listed and not read: its file keeps its row, with no time and one sentence. The
    folder is opened again before the copy is removed."""
    folder = m.case.repo / "feedback" / LOCKED
    folder.mkdir(parents=True)
    (folder / "a_case.json").write_text("{}", encoding="utf-8")
    folder.chmod(LISTED_NOT_READ)
    try:
        for what in ("feedback", "version", "morning"):
            m.when_served(f"folder-unreadable.{what}", "GET", f"/api/{what}?day={PRACTICE}")
    finally:
        folder.chmod(OPEN)


RECORDS_THAT_CANNOT_BE_READ = (records_that_cannot_be_read, a_folder_that_cannot_be_read)
