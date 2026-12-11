"""Small time helpers. Every timestamp in the data is UTC."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

# .NET ticks are 100 ns units since 0001-01-01T00:00:00Z.
# This is the tick count at the Unix epoch (1970-01-01T00:00:00Z).
UNIX_EPOCH_TICKS = 621355968000000000
_UNIX_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
CLOCK = re.compile(r"([01][0-9]|2[0-3]):([0-5][0-9])")
AT_ENV = "PREMARKET_AT"      # the time of day --at takes when it is not given: how the scheduler tells the agent's engine calls


def parse_utc(text):
    """'2026-11-04T07:30:00Z' -> aware datetime. Raises ValueError if it is not a time."""
    clean = text.strip()
    if clean.endswith("Z"):
        clean = clean[:-1] + "+00:00"
    # Python 3.9 only reads a fraction of exactly 3 or 6 digits: cut or pad it to 6.
    clean = re.sub(r"\.(\d+)", lambda m: "." + (m.group(1) + "000000")[:6], clean, count=1)
    moment = datetime.fromisoformat(clean)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc)


def parse_date(text):
    """'2026-11-04' -> date. Raises ValueError if it is not a date."""
    return date.fromisoformat(text.strip())


def clock_text(text):
    """'07:45' -> '07:45'. Raises ValueError if the text is not a time of day written HH:MM (24 hour)."""
    clean = text.strip() if isinstance(text, str) else ""
    if not CLOCK.fullmatch(clean):
        raise ValueError("%r is not a time of day. Write it as HH:MM, like 07:45." % (text,))
    return clean


def at_clock(day, text):
    """'07:45' on a date -> aware datetime. Raises ValueError if the text is not HH:MM."""
    hours, minutes = clock_text(text).split(":")
    return datetime(day.year, day.month, day.day, int(hours), int(minutes), tzinfo=timezone.utc)


def iso_z(moment):
    """Aware datetime -> '2026-11-04T07:30:00Z'. None stays None."""
    if moment is None:
        return None
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now_z():
    """The time now, as '2026-11-04T07:30:00Z'."""
    return iso_z(datetime.now(timezone.utc))


def hhmm(moment):
    """Aware datetime -> '07:30Z' for short messages."""
    if moment is None:
        return "-"
    return moment.astimezone(timezone.utc).strftime("%H:%MZ")


def ticks_to_utc(ticks):
    """.NET ticks (int) -> aware datetime."""
    return _UNIX_EPOCH + timedelta(microseconds=(ticks - UNIX_EPOCH_TICKS) // 10)


def minutes_text(minutes):
    """30.0 -> '30', 1.5 -> '1.5'."""
    return "%g" % minutes
