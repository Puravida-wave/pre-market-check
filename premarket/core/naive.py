"""naive: the one-script alert check the desk's notebook describes, and nothing more.

It keeps the alerts whose level is "Error" and whose acknowledged cell is "False". If none is left it says London
is ready. It never says what it read, which levels the file uses or which alerts it skipped: that silence is the
lesson. Run the whole engine to see what the file holds.

    python3 -m premarket naive <day>        the same as ./pm naive
"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

from premarket.core.csvio import BadCell, MissingInput, read_table

ALERTS_FILE = "alerts_check.csv"
ALL_CLEAR = "No unacknowledged errors. London is ready."


def unacknowledged_errors(table):
    """The rows of the alerts table that say Error and False, exactly as the notebook filters them."""
    return [row for row in table if row.get("level") == "Error" and row.get("acknowledged") == "False"]


def report(folder):
    """(text, how many alerts matched) for a day's folder. Raises MissingInput or BadCell when the file cannot be read."""
    table = read_table(Path(folder) / ALERTS_FILE)
    matched = unacknowledged_errors(table)
    if not matched:
        return ALL_CLEAR, 0
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(table.header)
    writer.writerows([row.raw[name] for name in table.header] for row in matched)
    return out.getvalue().rstrip("\n"), len(matched)


def command_naive(args):
    folder = Path(args.data_dir) / args.scenario
    if not folder.is_dir():
        print("Scenario folder not found: %s" % folder, file=sys.stderr)
        return 2
    try:
        text, matched = report(folder)
    except (MissingInput, BadCell) as problem:
        print("The alert check could not read %s: %s" % (ALERTS_FILE, problem), file=sys.stderr)
        return 2
    print(text)
    return 1 if matched else 0
