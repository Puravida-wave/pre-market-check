"""The days under inputs/: a day is a folder named with letters, digits and underscores, and what the data says of it that is not in a run.
Both apps list the days through this file."""
from __future__ import annotations

import os
import re

from premarket.core import csvedit
from premarket.days.reading import read_json
from premarket.days.sample_days import ABOUT

# A day (a scenario folder under inputs/) is named with letters, digits and underscores. Nothing else, ever.
NAME = re.compile(r"[A-Za-z0-9_]{1,64}")


def days_in(inputs):
    """The days in an inputs/ folder, sorted: its folders named with letters, digits and underscores. No link is followed. A folder that
    is not there holds no days. A folder that is there and cannot be listed raises OSError: it is not an empty one."""
    try:
        entries = list(os.scandir(str(inputs)))
    except FileNotFoundError:
        return []      # no inputs/ folder, no days
    return sorted(entry.name for entry in entries if entry.is_dir(follow_symlinks=False) and NAME.fullmatch(entry.name))


def trading_date(folder):
    context = read_json(folder / "context" / "run_context.json")
    if isinstance(context, dict) and isinstance(context.get("trading_date"), str) and context["trading_date"]:
        return context["trading_date"]
    try:
        text, _ = csvedit.decode((folder / "trading_hours.csv").read_bytes())
        header, rows = csvedit.open_table(text)
        if header and "TradingDate" in header:
            index = header.index("TradingDate")
            latest = max((row.cells[index] for row in rows if len(row.cells) > index and row.cells[index].strip()), default=None)
            return latest.strip() if latest is not None else None
    except (OSError, csvedit.Unsafe):
        pass
    return None


def day_info(inputs, name):
    """What a day's folder says of it: its name, how many csv files it holds, its trading date and what it is about."""
    folder = inputs / name
    return {"name": name, "csv_files": sum(1 for path in folder.glob("*.csv") if path.is_file()),
            "trading_date": trading_date(folder), "about": ABOUT.get(name, "A day of mocked data.")}
