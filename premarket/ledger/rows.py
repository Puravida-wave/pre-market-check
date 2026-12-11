"""The fingerprint of a row a check cited: the sha256 of the row's text exactly as the input file has it, so a person can prove what a check saw
by hashing the source themselves. The history keeps this and never the row's cells (premarket/ledger/sources.py).

A row's text is its line in the file, from its first character to its last, without the line ending that follows it: `Beta,"a note",2` for
the line `Beta,"a note",2` and its `\\r\\n`. A row whose quoted cell runs over several lines is one row, at the line it starts on, and its text
holds those line endings as they are inside the cell. A byte order mark at the start of the file is not part of line 1. The lines are counted
as `premarket/core/csvio.py` counts them (the header is line 1, a blank line is a line and no row), because they are the lines a check cites.
By hand: take the cited line, leave off its line ending, and hash it (`sed -n 3p borrow_check.csv | tr -d '\\r\\n' | shasum -a 256`).

A row's fingerprint is only ever taken from the file the run read. The run's read receipt is the first characters of the sha256 of that file,
and `is_receipt_of` says whether the file in hand is the one it is the receipt of. This module reads nothing from disk and writes nothing.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Collection, Dict

from premarket.core import csvio

MIN_RECEIPT = 12                                    # the engine writes 12 characters (premarket/pipeline/steps.py): a shorter one proves nothing
LINE_END = re.compile(r"(?:\r\n|\r|\n)\Z")


def is_receipt_of(data: bytes, receipt: Any) -> bool:
    """True when `receipt` (the first characters of a sha256, in hex) is the start of the sha256 of `data`. A receipt that is missing, not
    text or shorter than MIN_RECEIPT is no receipt."""
    if not isinstance(receipt, str) or len(receipt) < MIN_RECEIPT:
        return False
    return hashlib.sha256(data).hexdigest().startswith(receipt.lower())


def record_fingerprints(data: bytes, wanted: Collection[int]) -> Dict[int, str]:
    """{line: sha256 of the row's text} for each line in `wanted` that a row starts on, in the CSV `data`. A line that is blank, inside a
    row that began on an earlier line, or past the end of the file has no row and is not in the answer. Raises ValueError for text that is not
    UTF-8 and for a cell too long for the csv reader: nothing is guessed."""
    found: Dict[int, str] = {}
    if not wanted:
        return found
    last = max(wanted)
    for record in csvio.records(data):
        if record.start in wanted:
            found[record.start] = hashlib.sha256(LINE_END.sub("", record.raw).encode("utf-8")).hexdigest()
        if record.start >= last:
            break
    return found
