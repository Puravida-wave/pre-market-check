"""Check 14: post-open optimiser. Guidance only: no input files, it says when evidence is due."""
from __future__ import annotations

from premarket.checks.post_open_guidance import guidance_items

CHECK_ID = "14"
NAME = "Post-open optimiser"
SOP_STEP = "14"
STREAM = "forecasts-alphas"
FILES = []


def run(ctx):
    return guidance_items(ctx, CHECK_ID, SOP_STEP, "optimiser result")
