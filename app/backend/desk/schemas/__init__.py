"""The response models: a module for what a screen or a tool answers, the shapes they share in common.py, which says how a model is
written. `ENDPOINTS` gathers every module's declared rows of the contract's table (desk/schemas/endpoints.py), one line a module."""
from __future__ import annotations

from desk.schemas import controls, day_file, decisions, evals, live, logs, morning, overview, pipeline, processes, tools

ENDPOINTS = (*morning.ENDPOINTS, *overview.ENDPOINTS, *pipeline.ENDPOINTS, *evals.ENDPOINTS, *day_file.ENDPOINTS, *tools.ENDPOINTS,
             *decisions.ENDPOINTS, *logs.ENDPOINTS, *controls.ENDPOINTS, *processes.ENDPOINTS, *live.ENDPOINTS)
