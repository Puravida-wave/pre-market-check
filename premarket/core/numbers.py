"""The figures in a text, as the number check reads them (rule 6 of premarket/review/verify.py) and as the approval gate compares them.

Every run of digits is a figure, and a figure must be in a source. Backticks hide nothing: what stands inside them is read like
any other text. Only these are not read as figures:
  - a file reference: `borrow_check.csv`, `borrow_check.csv:4`, `context/handover.md:20-22`;
  - a list number at the start of a line, and "check 3", "step 3", "line 3" or "rule 3": two digits at most, so none of them can
    carry a figure;
  - the digits of a name: a plain run of digits joined to a word (F-10, ENG-003, MT-0004514, ALPHA_REV_02), eight at most;
    straight after letters (F5), four at most; before a dot and letters (7203.T), six at most; straight before letters (10G, 2nd),
    two at most.
A number with thousands separators, a decimal point, a percent sign or a currency sign is a figure wherever it stands. Times and
dates are not worked out either: they must be in the sources as written.
"""
from __future__ import annotations

import html
import re
from decimal import Decimal, InvalidOperation

FILE_REFERENCE = re.compile(r"(?<![\w.\-/])[\w.\-/]+\.(?:csv|md|txt|json)(?::\d{1,6}(?:-\d{1,6})?)?(?![\w\-]|\.\w)")
LIST_NUMBER = re.compile(r"(?m)^\s*(?:[-*]\s+)?\d{1,2}[.)](?=\s)")
POINTER = re.compile(r"(?i)\b(?:checks?|steps?|lines?|rules?)\s+\d{1,2}(?!\d|[.,]\d)(?:\s*(?:,|and|to|or|&)\s*\d{1,2}(?!\d|[.,]\d))*")
DATE_TIME = re.compile(r"\b\d{4}-\d{2}-\d{2}(?:[T ]\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?)?Z?|\b\d{1,2}:\d{2}(?::\d{2})?Z?")
DIGITS = re.compile(r"[$\u00a3\u20ac]?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?:\s?(bn|mm|[kKmMbB])(?![A-Za-z]))?(%)?")
SOURCE_NUMBER = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?(?:\s?(bn|mm|[kKmMbB])(?![A-Za-z]))?")
SCALE = {"k": 3, "m": 6, "mm": 6, "b": 9, "bn": 9}
JOINED, AFTER_LETTERS, BEFORE_A_DOT, BEFORE_LETTERS = 8, 4, 6, 2       # the most digits a name may hold, by where they stand


def number_value(digits, fraction, suffix=None):
    try:
        value = Decimal(digits.replace(",", "") + (fraction or ""))
    except InvalidOperation:
        return None
    return value.scaleb(SCALE[suffix.lower()]) if suffix else value


def known_numbers(text):
    """Every number in the sources, as written and, with a k, m or bn after it, scaled up too."""
    found = set()
    for match in SOURCE_NUMBER.finditer(text):
        found.add(number_value(match.group(1), match.group(2)))
        if match.group(3):
            found.add(number_value(match.group(1), match.group(2), match.group(3)))
    return found - {None}


def is_a_file(found):
    """A file reference names a file: the name before its ending holds a letter, so `987654321.csv` is a figure and not a file."""
    name = found.group(0).split(":", 1)[0].rsplit("/", 1)[-1].rsplit(".", 1)[0]
    return any(char.isalpha() for char in name)


def readable(text):
    """A text with what is never read as a figure taken out: file references, list numbers and "check 3". Backticks become spaces,
    and a character written as `&#57;` is read as the character it shows."""
    clean = FILE_REFERENCE.sub(lambda found: " " if is_a_file(found) else found.group(0), html.unescape(str(text)).replace("`", " "))
    return POINTER.sub(" ", LIST_NUMBER.sub(" ", clean))


def in_a_name(text, found):
    """True when the digits found are part of a name and not a figure (see the top of this file)."""
    digits, start = found.group(1), found.start()
    if "," in digits or found.group(2) or found.group(4) or text[start] in "$\u00a3\u20ac":
        return False
    before, earlier, after = text[max(0, start - 1):start], text[max(0, start - 2):max(0, start - 1)], text[found.end():found.end() + 2]
    if before in ("-", "/", "#", ".", "_") and (earlier.isalnum() or earlier == "_"):
        return len(digits) <= JOINED
    if before.isalpha():
        return len(digits) <= AFTER_LETTERS and not found.group(3)
    if found.group(3):
        return False
    if after[:1] == "." and after[1:2].isalpha():
        return len(digits) <= BEFORE_A_DOT
    return (after[:1].isalpha() or after[:1] == "_") and len(digits) <= BEFORE_LETTERS


def figures_in(clean):
    """[(the match, its value)] for each figure in a text that `readable` has cleaned and that holds no time or date any more."""
    return [(found, number_value(found.group(1), found.group(2), found.group(3))) for found in DIGITS.finditer(clean)
            if not in_a_name(clean, found)]


def figures(text):
    """The value of every figure a text holds, as the number check reads it: 61,200,000 and $61.2M are both 61200000."""
    return {value for _, value in figures_in(DATE_TIME.sub(" ", readable(text))) if value is not None}


def unverified_numbers(text, numbers, source_text):
    """[(what was written, the words around it)] for each number, time or date in text that the sources lack."""
    clean = readable(text)
    missing = []

    def around(match):
        return " ".join(clean[max(0, match.start() - 30):match.end() + 30].split())

    for match in DATE_TIME.finditer(clean):
        if match.group(0).rstrip("Z") not in source_text:
            missing.append((match.group(0), around(match)))
    clean = DATE_TIME.sub(" ", clean)
    for match, value in figures_in(clean):
        if value is None or value in numbers or (match.group(4) and value / 100 in numbers):
            continue
        missing.append((match.group(0).strip(), around(match)))
    return missing
