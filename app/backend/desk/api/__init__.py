"""The App's endpoints: one router an area, in its own module, each endpoint calling the views and the services directly. An area is added
here with one line, and its endpoints take their place in ORDER.

The App serves its endpoints, and the API document lists them, in the order of the contract's table (docs/dashboard/contract.md,
"Endpoints"); tests/test_api.py holds the two to be the same."""
from __future__ import annotations

from fastapi import APIRouter
from fastapi.routing import APIRoute
from starlette.routing import BaseRoute

from desk.api import board, controls, decisions, feedback, history, live, logs, morning, people, processes, session, terminal, tools

AREAS = (session.router, board.router, morning.router, tools.router, logs.router, controls.router,
         decisions.router, feedback.router, people.router, history.router, processes.router, terminal.router, live.router)
ORDER = (session.get_start, session.get_meta, session.get_version, morning.get_morning, board.get_board, morning.get_overview,
         decisions.post_board_decision, decisions.post_draft_decision, decisions.post_explanation_decision, feedback.get_feedback,
         feedback.get_feedback_file, decisions.post_note, logs.get_logs, logs.get_logs_export, history.get_history, morning.get_pipeline,
         controls.get_controls, controls.put_setting, morning.get_evals, morning.get_day_file, people.get_desk, people.put_desk,
         tools.post_checks, processes.get_agents, processes.post_agents, processes.post_agents_stop, processes.post_recheck,
         processes.get_scheduler, processes.post_scheduler_start, processes.post_scheduler_stop, tools.post_score, tools.post_path,
         terminal.get_terminal, terminal.post_terminal, tools.post_saved_run, tools.post_reset, processes.get_processes,
         processes.get_process, live.get_live, session.get_session)


def place_of(route: BaseRoute) -> int:
    """Where an endpoint stands in the contract's table. One that is not in ORDER fails the import (ValueError), so none is served out of
    place."""
    if not isinstance(route, APIRoute):
        raise TypeError(f"{route!r} is not an endpoint of the App.")
    return ORDER.index(route.endpoint)


api = APIRouter()
for area in AREAS:
    api.include_router(area)
api.routes.sort(key=place_of)
