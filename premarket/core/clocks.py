"""The market clocks: is each market's session in trading_hours.csv the one its own clock gives on its trading date, and does every
time in the day's files say which time zone it is in.

A report for a person, not one of the checks: it judges no item and moves no state. Code works out every time here. The local hours
of config/markets.json are turned into UTC on the row's own trading date with the time zone database, so a change to or from summer
time is followed, and each is compared with the open and close the file gives, to the second. Only a time that ends in Z or in an
offset such as +01:00 is compared. A time that does not (a date alone, a date and time with no zone) is never taken as UTC: a session
that has one is not compared, and a date and time with no zone is listed. Every market comes out as one of three words: matches,
differs or not_checked. Only a session that was compared and agrees on both ends matches.
"""
from __future__ import annotations

import argparse
import re
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from premarket.core.atomic import parse_json
from premarket.core.csvio import BadCell, Row, Table, read_table
from premarket.core.textutil import complain, say
from premarket.core.timeutil import at_clock, clock_text, iso_z, minutes_text, parse_date, parse_utc

CONFIG_FILE = "markets.json"
SESSIONS = "trading_hours.csv"
NAME, DATE, VALID_DAY = "Name", "TradingDate", "TradingHours.IsValidDay"
OPEN, CLOSE = "TradingHours.ContinuousOpenTimeUtc", "TradingHours.ContinuousCloseTimeUtc"
MATCHES, DIFFERS, NOT_CHECKED = "matches", "differs", "not_checked"
LISTED = 50   # the times without a zone listed one by one; the rest are counted
# A date and a time of day, with or without seconds and a fraction, and with nothing after it: no Z and no offset.
UNZONED = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?")
# How a time says its zone: Z, or an offset such as +01:00 or -05:00, at the end. Nothing else is read as a zone.
ZONE_AT_END = re.compile(r"(Z|[+-]\d{2}:\d{2})$")


class NotChecked(Exception):
    """A session that cannot be put on its market's clock. The message says why, in desk words."""


def report(day_folder: Path | str, config_folder: Path | str) -> dict:
    """What the day's files say about each market's clock.

    {"markets": one line for each session (see market_line), "unzoned": the first LISTED times that say no time zone,
     "unzoned_total": how many there are, "problems": a sentence for each file that could not be read or is missing}."""
    day_folder, config_folder = Path(day_folder), Path(config_folder)
    hours, problem = read_hours(config_folder)
    problems = [problem] if problem else []
    unzoned = []
    sessions = None
    for path in sorted(day_folder.glob("*.csv")):
        try:
            table = read_table(path)
        except (OSError, UnicodeDecodeError, BadCell) as why:
            problems.append("%s could not be read, so its times were not looked at: %s." % (path.name, why))
            continue
        unzoned.extend(unzoned_cells(table))
        if path.name == SESSIONS:
            sessions = table
    if not (day_folder / SESSIONS).is_file():
        problems.append("%s is missing, so no market's hours were compared." % SESSIONS)
    markets = [market_line(row, hours) for row in (sessions or []) if is_session(row)]
    return {"markets": markets, "unzoned": unzoned[:LISTED], "unzoned_total": len(unzoned), "problems": problems}


def read_hours(config_folder: Path) -> tuple[dict | None, str | None]:
    """(the desk's markets as {MIC: its entry}, None), or (None, the sentence that says why config/markets.json cannot be used)."""
    try:
        document = parse_json((config_folder / CONFIG_FILE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None, "config/%s is missing, so no market's hours were compared." % CONFIG_FILE
    except (OSError, ValueError) as problem:
        return None, "config/%s could not be read, so no market's hours were compared: %s." % (CONFIG_FILE, problem)
    markets = document.get("markets") if isinstance(document, dict) else None
    if not isinstance(markets, dict):
        return None, "config/%s has no \"markets\" table, so no market's hours were compared." % CONFIG_FILE
    return markets, None


def unzoned_cells(table: Table) -> list[dict]:
    """Every cell of the table that is a date and a time with no Z and no offset, as {"file", "line", "column", "value"}."""
    return [{"file": table.filename, "line": row.line, "column": column, "value": row.raw[column].strip()}
            for row in table for column in table.header if UNZONED.fullmatch(row.raw.get(column, "").strip())]


def is_session(row: Row) -> bool:
    """False for a day the market is closed: it has no session to compare (whether it should be closed is check 0's).
    A blank, a word that is not True or False, or a missing column keeps the row, so its line says what is wrong instead of
    the market quietly dropping out."""
    try:
        return row.flag(VALID_DAY) is not False
    except BadCell:
        return True


def market_line(row: Row, hours: dict | None) -> dict:
    """One session of trading_hours.csv put on its market's own clock.

    `state` is matches, differs or not_checked, and `sentence` says why in plain words and names the file and line. The clock's
    open and close are UTC with a Z, and None when the session was not checked."""
    mic = text_of(row, NAME) or "(no name)"
    line = {"mic": mic, "trading_date": text_of(row, DATE), "zone": None,
            "file_open": text_of(row, OPEN), "file_close": text_of(row, CLOSE), "clock_open": None, "clock_close": None,
            "where": row.where(), "state": NOT_CHECKED, "sentence": ""}
    try:
        require_day_flag(row)
        entry = desk_entry(hours, mic)
        line["zone"] = entry.get("zone")
        zone = find_zone(line["zone"])
        desk_times = [desk_time(entry, key) for key in ("open", "close")]
        file_times = [file_time(row, end, column) for end, column in (("open", OPEN), ("close", CLOSE))]
        day = trading_date(row)
    except (NotChecked, BadCell) as why:   # a BadCell already says which column or cell is wrong
        line["sentence"] = "%s was not checked: %s (%s)." % (mic, why, row.where())
        return line
    clock_times = [on_clock(day, text, zone) for text in desk_times]
    line["clock_open"], line["clock_close"] = (iso_z(moment) for moment in clock_times)
    gaps = [gap_sentence(line, verb, desk_text, clock, in_file)
            for verb, desk_text, clock, in_file in zip(("opens", "closes"), desk_times, clock_times, file_times) if in_file != clock]
    if gaps:
        line["state"], line["sentence"] = DIFFERS, " ".join(gaps)
    else:
        line["state"] = MATCHES
        line["sentence"] = "%s opens %s and closes %s on its own clock (%s), as %s says." % (
            mic, desk_times[0], desk_times[1], line["zone"], line["where"])
    return line


def text_of(row: Row, column: str) -> str | None:
    """The cell as the file has it, or None when it is blank or the file has no such column."""
    return row.raw.get(column, "").strip() or None


def require_day_flag(row: Row) -> None:
    """Raises NotChecked when IsValidDay is blank, and BadCell when it is not True or False or is not a column of the file."""
    if row.flag(VALID_DAY) is None:
        raise NotChecked("IsValidDay is blank")


def desk_entry(hours: dict | None, mic: str) -> dict:
    """The market's entry in config/markets.json. Raises NotChecked when the file could not be read or has none for it."""
    if hours is None:
        raise NotChecked("the desk's hours in config/%s could not be read" % CONFIG_FILE)
    entry = hours.get(mic)
    if not isinstance(entry, dict):
        raise NotChecked("config/%s gives no hours for it" % CONFIG_FILE)
    return entry


def find_zone(name: object) -> ZoneInfo:
    """The time zone called `name`. Raises NotChecked when this machine's time zone database does not have it."""
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, TypeError, OSError):   # not there, not a zone name, not text, or a folder
        raise NotChecked("the time zone %r is not in this machine's time zone database" % (name,))


def desk_time(entry: dict, key: str) -> str:
    """The market's local open or close from config/markets.json, as HH:MM. Raises NotChecked when it is not written that way."""
    try:
        return clock_text(entry.get(key))
    except ValueError:
        raise NotChecked("config/%s gives its %s as %r, which is not a time of day written HH:MM" % (
            CONFIG_FILE, key, entry.get(key)))


def file_time(row: Row, end: str, column: str) -> datetime:
    """The open or close trading_hours.csv gives, as an aware UTC time. Raises NotChecked when the cell is blank, does not end in
    Z or an offset (so it says no time zone, as a date alone does) or is not a time, and BadCell when the file has no such column.
    parse_utc takes a time with no zone as UTC, so a time is only handed to it once it has said its zone."""
    text = row.get(column)
    if text is None:
        raise NotChecked("its %s is blank in %s, column %s" % (end, SESSIONS, column))
    if not ZONE_AT_END.search(text):
        raise NotChecked("its %s, %s, in column %s has no time zone, so it cannot be put on a clock" % (end, text, column))
    try:
        return parse_utc(text)
    except ValueError:
        raise NotChecked("its %s, %r, is not a time" % (end, text))


def trading_date(row: Row) -> date:
    """The row's TradingDate. Raises NotChecked when it is blank or not a date, and BadCell when the file has no such column."""
    text = row.get(DATE)
    if text is None:
        raise NotChecked("its %s is blank" % DATE)
    try:
        return parse_date(text)
    except ValueError:
        raise NotChecked("its %s, %r, is not a date" % (DATE, text))


def on_clock(day: date, text: str, zone: ZoneInfo) -> datetime:
    """The wall clock time `text` (HH:MM) on `day` in `zone`, as an aware UTC time. The zone database says whether summer
    time is in force that day."""
    return at_clock(day, text).replace(tzinfo=zone).astimezone(timezone.utc)   # at_clock reads HH:MM; the zone then owns it


def gap_sentence(line: dict, verb: str, desk_text: str, clock: datetime, in_file: datetime) -> str:
    """One end of a session that is not where its market's own clock puts it: what the clock gives, what the file says, and how
    far apart they are, in minutes."""
    minutes = abs((in_file - clock).total_seconds()) / 60
    return "%s %s at %s %s time, which is %s on %s; %s says %s, %s %s %s." % (
        line["mic"], verb, desk_text, line["zone"], utc_text(clock), clock.date().isoformat(), line["where"], utc_text(in_file),
        minutes_text(minutes), "minute" if minutes == 1 else "minutes", "later" if in_file > clock else "earlier")


def utc_text(moment: datetime) -> str:
    """'07:00 UTC', or '07:00:30 UTC' when the time is not on a whole minute."""
    return moment.strftime("%H:%M:%S UTC" if moment.second or moment.microsecond else "%H:%M UTC")


def is_clean(found: dict) -> bool:
    """True when a market was compared, every market matches, every time says its zone and every file could be read."""
    return (bool(found["markets"]) and all(market["state"] == MATCHES for market in found["markets"])
            and found["unzoned_total"] == 0 and not found["problems"])


def report_lines(day: str, found: dict) -> list[str]:
    """The report as plain lines for the command line."""
    lines = ["Market clocks for %s. Each market's hours come from config/%s, which the desk confirms." % (day, CONFIG_FILE)]
    for market in found["markets"]:
        lines.append("  %-5s %-12s %s" % (market["mic"], market["state"], market["sentence"]))
    if not found["markets"]:
        lines.append("  No market's session was compared.")
    total, listed = found["unzoned_total"], found["unzoned"]
    if total:
        lines.append("Times in the day's files with no time zone: %d. None is taken as UTC." % total)
        lines.extend("  %s line %d, column %s: %s" % (cell["file"], cell["line"], cell["column"], cell["value"]) for cell in listed)
        if total > len(listed):
            lines.append("  and %d more." % (total - len(listed)))
    else:
        lines.append("Every time in the day's files says its time zone.")
    lines.extend(found["problems"])
    return lines


def command_clocks(args: argparse.Namespace) -> int:
    """Print the market clocks of a day. 0 when every session matches its own clock and every time says its zone, 1 when anything
    differs, is not checked or has no zone, 2 when the day cannot be found. It only reads."""
    folder = Path(args.data_dir) / args.scenario
    if not folder.is_dir():
        complain("Scenario folder not found: %s" % folder)
        return 2
    found = report(folder, Path(args.config).resolve().parent)
    say("\n".join(report_lines(args.scenario, found)))
    return 0 if is_clean(found) else 1
