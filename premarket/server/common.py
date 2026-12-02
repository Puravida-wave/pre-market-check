"""Small things every part of the server shares: the error type, the name rules, the scrubber."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from premarket.settings import SettingError, person
from premarket.textutil import clip as text_clip

# A day (a scenario folder under inputs/) is named with letters, digits and underscores. Nothing else, ever.
NAME = re.compile(r"[A-Za-z0-9_]{1,64}")
PHASES = ("auto", "pre-open", "post-open")


class ApiError(Exception):
    """An answer a person can act on. status is the HTTP status, code is snake_case, message is a plain sentence."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


def now_z():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def clip(value, limit=300):
    """One line of at most `limit` characters."""
    return text_clip(value, limit, "…")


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
    except SettingError as problem:
        raise ApiError(400, "name_needed", str(problem))
