"""GET /controls: how the desk controls the system, each part read from the file that holds it. A part that cannot be read is null,
and one sentence in `problems` says why."""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

from desk.views.pieces import JOB_CARD_KEYS, Problems, people_rows, schedule_part

if TYPE_CHECKING:
    from desk.sources import Source

# Each wall of the harness: what it holds, and what holds it ("hook", "rule", "setting" or "code"), in the order the page shows them.
WALLS = (
    ("hook_wired", "The guard hook is asked before every call that writes or runs something.", ("setting",)),
    ("hook_refuses", "The guard hook refuses a test call to the web and lets the engine through.", ("hook",)),
    ("stop_check", "A run cannot end with findings nobody checked.", ("hook", "setting")),
    ("deny_rules", "What only a person may do, and the helpers and workflows the agent may not start, are denied before the hook is asked.",
     ("rule",)),
    ("switch", "The agent stage can be switched off, and stays off when the switch cannot be read.", ("setting",)),
    ("models", "Every run uses the model the job card names, and stops at its limits.", ("setting",)),
    ("connectors", "No connector the project did not name can be used.", ("code", "rule")),
)


def job_card_view(card: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """The job card's owner, deputy, deadline and what happens if it is late, or None when the card cannot be read."""
    return None if card is None else {key: card[key] for key in JOB_CARD_KEYS}


def harness_view(source: Source) -> list[dict[str, Any]]:
    """One line for each wall as it stands now: what it holds, what holds it, whether it holds, and the sentence that says so. The one
    check that starts a process says in its sentence when it was asked."""
    checks = source.harness.checks()
    return [{"part": part, "holds": holds, "held_by": list(held_by), "ok": checks[part].ok, "sentence": checks[part].sentence}
            for part, holds, held_by in WALLS]


def controls_answer(source: Source, day: str) -> dict[str, Any]:
    """How the desk controls the system for a day: the limits, what stops a market, the owners, the roles and the people, what the
    agents can never do and each wall as it stands, the agents, the switch, the limits and the cost of a run, the schedule, the job card
    and the handover."""
    problems, config = Problems(), source.config
    desk = problems.take_for(("roles", "people"), config.desk)
    schedule, schedule_problem = schedule_part(problems, config.schedule)
    card = problems.take("job_card", config.job_card)
    return {"limits": problems.take("limits", config.limits), "alert_levels": problems.take("alert_levels", config.alert_levels),
            "blocking": problems.take("blocking", config.blocking), "owners": problems.take("owners", config.owners),
            "roles": desk["roles"] if desk else None, "people": people_rows(desk["people"]) if desk else None,
            "locked_actions": config.locked_actions(), "harness": harness_view(source),
            "agents": problems.take("agents", source.agents.all), "agent_stage": config.agent_stage(),
            "run_limits": problems.take("run_limits", config.run_limits_shown), "spend": problems.take("spend", source.spend.spend),
            "schedule": schedule, "schedule_problem": schedule_problem, "job_card": job_card_view(card),
            "handover": problems.take("handover", config.handover), "has_answer_key": source.days.has_answer_key(day),
            "problems": problems.list()}
