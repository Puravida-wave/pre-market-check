"""Check 16: T0 desired trades. Guidance only: no input files, it says when evidence is due."""
from __future__ import annotations

from premarket.checks.post_open_guidance import guidance_items

CHECK_ID = "16"
NAME = "T0 desired trades"
SOP_STEP = "16"
STREAM = "forecasts-alphas"
FILES = []

ROUTE = "t0_threshold_breach"


def run(ctx):
    return guidance_items(ctx, CHECK_ID, SOP_STEP, "T0 desired trades", route=ROUTE)
