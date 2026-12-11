"""The story clock: the time a person sees on what they record, such as 07:46, which is not the clock of the machine.

config/story.json says which story time goes with each thing a person records. The record keeps both: the real UTC time
(`set_at`, `at`) and the story time (`story_at`). Nothing here reads the wall clock.
"""
from __future__ import annotations

import re
from pathlib import Path

from premarket.core.atomic import read_json

STORY = "story.json"
CLOCK = re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def read_story(config_folder):
    """config/story.json as {"clock": "07:45", "moments": {...}}. A missing or broken file gives no moments."""
    document = read_json(Path(config_folder) / STORY)
    if not isinstance(document, dict):
        return {"clock": None, "moments": {}}
    moments = document.get("moments")
    moments = {name: at for name, at in moments.items() if isinstance(at, str) and CLOCK.fullmatch(at)} if isinstance(moments, dict) else {}
    clock = document.get("clock")
    return {"clock": clock if isinstance(clock, str) and CLOCK.fullmatch(clock) else None, "moments": moments}


def moment(config_folder, name):
    """The story time of one thing a person records ("setting:borrow.min_approval_ratio", "draft_decision"), or None."""
    return read_story(config_folder)["moments"].get(name)
