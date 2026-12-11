"""Small things every part of the server shares: the error type, the name rules, the scrubber."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from premarket.days.names import NAME
from premarket.core.names import note_problem
from premarket.core.settings import BadName, SettingError, person
from premarket.core.textutil import clip as text_clip

PHASES = ("auto", "pre-open", "post-open")
CLOSING_SENTENCE = re.compile(r" Nothing was (?:recorded|changed|reset)\.$")   # how a refusal says that it wrote nothing


class ApiError(Exception):
    """An answer a person can act on. status is the HTTP status, code is snake_case, message is a plain sentence."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def clip(value, limit=300):
    """One line of at most `limit` characters."""
    return text_clip(value, limit, "…")


def as_refused(message):
    """The words a refusal has in the log: 'was refused: ' and the sentence, without the closing sentence that says nothing was written."""
    return "was refused: %s" % CLOSING_SENTENCE.sub("", message)


def record_change(app, change, actor, kind, text, **more):
    """Put one change on the record, with the line on the app's log that says so, and answer the record. `change` is a recording
    (premarket/core/recording.py) inside its `with`: it has passed every check and only its write is left.

    The order of the two is the log's own (`app.store.record`): Practice's log has its line after the record, the dashboard's before it,
    so a record never lacks its line. Nothing that could refuse the change is left after the line."""
    app.store.record(change.write, actor, kind, text, **more)
    return change.record


def need_note(value, what="note"):
    """The note a person wrote, as it is, or the refusal (400 `bad_note`) with the sentence of the rule it broke: one for the length, another
    for the character. A note is text of up to 500 characters."""
    problem = note_problem(value, what)
    if problem:
        raise ApiError(400, "bad_note", "%s Nothing was recorded." % problem)
    return value


def finite(value):
    """The same data with every NaN and infinity turned into null, so the answer is always valid JSON."""
    if isinstance(value, float):
        return value if value == value and value not in (float("inf"), float("-inf")) else None
    if isinstance(value, dict):
        return {key: finite(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [finite(item) for item in value]
    return value


def to_json(value):
    try:
        return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except ValueError:
        return json.dumps(finite(value), ensure_ascii=False, allow_nan=False, separators=(",", ":"))


class Scrubber:
    """Takes this machine out of a text: the repo folder goes, the home folder becomes ~.

    Every answer and every file the app writes passes through here, so a path such as <the repo folder>/runs/x
    reaches the screen as runs/x."""

    def __init__(self, *roots):
        forms = set()
        for root in roots:
            for form in (str(root), str(Path(root).resolve())):
                form = form.rstrip("/\\")
                if form and form != ".":
                    forms.add(form)
        ordered = sorted(forms, key=len, reverse=True)
        self._with_slash = [re.compile(re.escape(form) + r"[/\\]+") for form in ordered]
        self._bare = [re.compile(re.escape(form) + r"(?![\w.\-])") for form in ordered]
        home = os.path.expanduser("~")
        self._home = home if home and home not in ("~", os.sep) else None

    def __call__(self, text):
        if not isinstance(text, str) or not text:
            return text
        for pattern in self._with_slash:
            text = pattern.sub("", text)
        for pattern in self._bare:
            text = pattern.sub(".", text)
        if self._home:
            text = text.replace(self._home, "~")
        return text


def need_name(value, what="day"):
    """The name of a day, or a refusal. Used before a name goes anywhere near a path."""
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ApiError(400, "bad_name", "A %s name has only letters, digits and underscores." % what)
    return value


def need_object(body):
    if not isinstance(body, dict):
        raise ApiError(400, "bad_body", "Send the details as a JSON object.")
    return body


def need_person(body):
    """Who makes a change only a person may make: body["by"], held to the rule `premarket set` keeps (their own name, in
    one short line, not NAME or Your name). The change is refused without it, and the app records it under that name."""
    try:
        return person(body.get("by") if isinstance(body, dict) else None, "who makes this change, with your own name")
    except BadName as problem:
        raise ApiError(400, "bad_name_text", str(problem))
    except SettingError as problem:
        raise ApiError(400, "name_needed", str(problem))
