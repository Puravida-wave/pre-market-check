"""GET /meta: what the page needs to start: the mode, the days, the states, the owners, who is at the desk, the card and the limits."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from premarket.core.states import ALL_STATES

from desk.views.pieces import Problems, limit_rows, people_rows

if TYPE_CHECKING:
    from desk.sources import Source

APP = "desk-dashboard"


def meta_answer(source: Source) -> dict[str, Any]:
    """The first answer of the page. A part that cannot be read is null (the owners too: never an empty list) and `problems` says why:
    the page still opens, and Controls shows the sentence."""
    problems, config = Problems(), source.config
    desk = problems.take_for(("roles", "people"), config.desk)
    refused = problems.take("people", config.refused_names)
    if refused:
        problems.add("people", refused)
    made_at = source.sandbox_made_at()
    return {"app": APP, "mode": source.mode, "day": source.opening_day, "days": source.days.rows(), "states": list(ALL_STATES),
            "owners": problems.take("owners", config.owner_names), "roles": desk["roles"] if desk else None,
            "people": people_rows(desk["people"]) if desk else None, "card": problems.take("card", config.job_card),
            "limits": limit_rows(problems.take("limits", config.limits)), "agent_stage": config.agent_stage(),
            "sandbox": {"made_at": made_at} if made_at is not None else None, "problems": problems.list()}
