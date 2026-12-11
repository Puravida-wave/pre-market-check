"""Who asks: a change that goes on the record under a role, or a command that starts the engine, the agents or the schedule, is a saved
person's. The name is held to the rule of a decision's name (the shared `need_decider`), and the person must be saved at the desk."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.practice.common import ApiError
from premarket.practice.desk import saved_person
from premarket.practice.runs import need_decider

if TYPE_CHECKING:
    from desk.core.context import DeskApp

NOT_SAVED = ("%s is not saved at the desk, so no role can go on the record. Say who you are first: click your name in the top bar. "
             "Nothing was recorded.")


def need_saved(app: DeskApp, body: dict[str, Any]) -> dict[str, Any]:
    """The saved entry of the person who asks ({name, role, codes, ...}). Refuses 400 `name_needed` or `bad_name_text` for a name that is
    not one, 403 `person_not_saved` for a person the desk has not saved, and 409 `desk_unreadable` when the desk's people cannot be read."""
    by = need_decider(body)
    who = saved_person(app, by)
    if who is None:
        raise ApiError(403, "person_not_saved", NOT_SAVED % by)
    return who
