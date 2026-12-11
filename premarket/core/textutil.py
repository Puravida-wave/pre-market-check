"""Small things for saying a result in plain words: lines of output, times, counts and cut text. No other module's business."""
from __future__ import annotations

import os
import sys

PM = ".\\pm" if os.name == "nt" else "./pm"      # how a person starts the short commands
LINE_LIMIT = 1024 * 1024


def say(text="", file=None):
    """Print one line now. Output is never held back, so a long step shows its progress."""
    print(text, file=file if file is not None else sys.stdout, flush=True)


def complain(text):
    say(text, file=sys.stderr)


def how_long(seconds):
    """'45 s', '8 min 24 s' or '1 h 2 min'."""
    seconds = int(round(seconds))
    if seconds < 60:
        return "%d s" % seconds
    minutes, rest = divmod(seconds, 60)
    if minutes < 60:
        return "%d min %d s" % (minutes, rest) if rest else "%d min" % minutes
    hours, minutes = divmod(minutes, 60)
    return "%d h %d min" % (hours, minutes) if minutes else "%d h" % hours


def clip(text, limit, mark="..."):
    """The text on one line, cut to `limit` characters with `mark` at the cut."""
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit - len(mark)].rstrip() + mark


def clipped(actor, text, detail):
    """(actor, text, detail) as the activity feed keeps them: each in one line of at most 80, 400 and 600 characters, cut with an ellipsis.
    detail may be empty. The desk log keeps its lines the same way."""
    return clip(actor, 80, "…"), clip(text, 400, "…"), clip(detail, 600, "…") if detail else None


def plural(count, word, many=None):
    return "%d %s" % (count, word if count == 1 else (many or word + "s"))


def lines_of(stream):
    """Complete lines from a binary stream. A line over the limit is read to its end and left out."""
    too_long = False
    while True:
        chunk = stream.readline(LINE_LIMIT + 1)
        if not chunk:
            return
        if len(chunk) > LINE_LIMIT and not chunk.endswith(b"\n"):
            too_long = True
            continue
        if too_long:
            too_long = False
            continue
        yield chunk


def and_list(words):
    """'a', 'a and b', 'a, b and c' for a list of words."""
    words = [str(word) for word in words]
    if len(words) < 2:
        return "".join(words)
    return ", ".join(words[:-1]) + " and " + words[-1]
