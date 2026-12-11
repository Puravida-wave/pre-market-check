"""The run model: trading date, markets and the shared helpers every check uses.

Each market (MIC) is judged at its own capture time, which comes from
premarket_sample_sources.csv. One clock can replace that: clock_utc in
context/run_context.json, or --at on the command line, judges every market at the
same time of day on the trading date. The market table is built once here and passed
to every check.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from premarket.core.atomic import parse_json
from premarket.core.csvio import BadCell, MissingInput, read_table
from premarket.core.timeutil import at_clock, iso_z, minutes_text, parse_date, parse_utc

CONFIG_LABEL = "config/thresholds.json"


@dataclass
class Market:
    mic: str
    region: object
    is_valid_day: bool
    open_utc: object  # datetime or None
    close_utc: object
    captured_at: object
    phase: str  # holiday | pre_open | in_session | post_close | unknown
    minutes_to_open: object  # negative once the market is open
    connectivity_due: object  # True / False, or None when it cannot be judged
    due_from: object  # datetime when connectivity becomes due
    hours_row: object
    capture_row: object
    phase_forced: bool = False  # True when --phase pre-open / post-open set the phase, not the capture time

    def evidence(self):
        refs = [self.hours_row.evidence()]
        if self.capture_row is not None:
            refs.append(self.capture_row.evidence())
        return refs

    def timing_text(self):
        """'pre_open, 30 min to open' or 'in_session, opened 5 min before capture'."""
        if self.minutes_to_open is None:
            return self.phase
        if self.minutes_to_open >= 0:
            return "%s, %s min to open" % (self.phase, minutes_text(self.minutes_to_open))
        return "%s, opened %s min before capture" % (
            self.phase, minutes_text(-self.minutes_to_open))

    def to_dict(self):
        return {
            "mic": self.mic,
            "region": self.region,
            "is_valid_day": self.is_valid_day,
            "open_utc": iso_z(self.open_utc),
            "close_utc": iso_z(self.close_utc),
            "captured_at_utc": iso_z(self.captured_at),
            "phase": self.phase,
            "phase_forced": self.phase_forced,
            "minutes_to_open": self.minutes_to_open,
            "connectivity_due": self.connectivity_due,
            "connectivity_due_from_utc": iso_z(self.due_from),
            "evidence": self.evidence(),
        }


def market_phase(is_valid_day, captured, open_utc, close_utc):
    if not is_valid_day:
        return "holiday"
    if captured is None or open_utc is None or close_utc is None:
        return "unknown"
    if captured < open_utc:
        return "pre_open"
    if captured < close_utc:
        return "in_session"
    return "post_close"


PHASES = ("auto", "pre-open", "post-open")


class Context:
    """Step 1 builds it (run context, trading date). Step 2 calls load_markets()."""

    def __init__(self, scenario, folder, config, config_label=CONFIG_LABEL, phase="auto", routing=None, at=None):
        if phase not in PHASES:
            raise ValueError("phase must be one of %s, not %r" % (", ".join(PHASES), phase))
        self.scenario = scenario
        self.folder = Path(folder)
        self.config = config
        self.config_label = config_label
        self.phase = phase
        self.routing = routing or {}
        self.warnings = []
        self._tables = {}
        self.run_context = self._load_run_context()
        self.clock_utc = at or self.run_context.get("clock_utc")  # 'HH:MM', or None: each market at its own capture time
        self.environment = str(self.run_context.get("environment") or "PROD")
        self.market_error = None
        self.markets_loaded = False
        self.trading_date = None
        self.markets = {}
        try:
            self.trading_date = self._pick_trading_date()
        except Exception as error:  # the run goes on; checks that need a date will say why they cannot
            self.market_error = "%s: %s" % (type(error).__name__, error)

    def load_markets(self):
        """Step 2: build the market table once. A failure is kept in market_error (fail closed)."""
        self.markets_loaded = True
        if self.market_error:
            return self.markets
        try:
            self.markets = self._build_markets()
        except Exception as error:  # the run goes on; checks that need markets will say why they cannot
            self.market_error = "%s: %s" % (type(error).__name__, error)
            self.markets = {}
        return self.markets

    def route_for(self, hint):
        """(owner, recheck_minutes) for a route hint. No hint, or an unknown one, uses the default route."""
        routes = self.routing.get("routes", {})
        entry = routes.get(hint) if hint else None
        entry = entry or routes.get("default") or {}
        return entry.get("owner", ""), entry.get("recheck_minutes")

    # ---- files -----------------------------------------------------------
    def has_file(self, filename):
        return (self.folder / filename).is_file()

    def table(self, filename):
        """A table, read once. Raises MissingInput if the file is absent."""
        if filename not in self._tables:
            self._tables[filename] = read_table(self.folder / filename)
        return self._tables[filename]

    def optional_table(self, filename):
        """A table, or None when the file is absent."""
        if not self.has_file(filename):
            return None
        return self.table(filename)

    # ---- run context and thresholds -------------------------------------
    def _load_run_context(self):
        path = self.folder / "context" / "run_context.json"
        if not path.is_file():
            self.warnings.append("context/run_context.json not found, using defaults")
            return {}
        try:
            return parse_json(path.read_text(encoding="utf-8"))
        except ValueError as error:
            self.warnings.append("context/run_context.json is not valid JSON (%s), using defaults" % error)
            return {}

    def threshold(self, section, key):
        return self.config[section][key]

    def limit(self, section, key):
        """A limit the desk sets, as a number, or None when nobody has set it (null in the file means no limit yet).

        Raises BadCell, in desk words, when the file holds something that is not a number: the check stops with that one
        error, and no item is judged against a limit nobody can read."""
        value = self.config[section][key]
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise BadCell("The limit %s.%s in %s is %r, which is not a number. A person sets it with "
                          "./pm set %s.%s 0.85 --by NAME, or clears it with ./pm set %s.%s none --by NAME. "
                          "Nothing was judged against it." % (section, key, self.config_label, value, section, key, section, key))
        return float(value)

    def source(self, section, key):
        """Where a threshold comes from, for the 'expected_source' field."""
        note = str(self.config[section].get("_source", "")).strip()
        if note.lower().startswith("placeholder"):
            label = "placeholder"
        else:
            label = re.split(r"\.(?:\s|$)", note)[0] if note else "no source recorded"
        return "%s %s.%s (%s)" % (self.config_label, section, key, label)

    # ---- trading date and markets ----------------------------------------
    def _pick_trading_date(self):
        from_file = self.run_context.get("trading_date")
        if from_file:
            return str(from_file)
        if self.has_file("trading_hours.csv"):
            dates = [row.get("TradingDate") for row in self.hours_rows() if row.get("TradingDate")]
            if dates:
                return max(dates)
        return None

    def hours_rows(self):
        """The trading_hours rows for this run's environment (run_context 'environment', default PROD).

        Rows for any other environment are ignored: they must never decide a market's session."""
        return [row for row in self.table("trading_hours.csv") if row.get("Env") == self.environment]

    @property
    def trading_day(self):
        """The trading date as a date. Raises MissingInput if it is unknown."""
        if self.trading_date is None:
            raise MissingInput(["context/run_context.json or trading_hours.csv (trading date)"])
        return parse_date(self.trading_date)

    def _build_markets(self):
        if not self.has_file("trading_hours.csv") or self.trading_date is None:
            return {}
        lead = timedelta(minutes=self.config["connectivity"]["expected_lead_minutes"])
        session_rows = {}
        for row in self.hours_rows():
            if row.get("TradingDate") != self.trading_date:
                continue
            mic = row.get("Name")
            if mic is None:
                raise ValueError("%s: the exchange name is empty" % row.where("Name"))
            if mic in session_rows:
                raise ValueError("trading_hours.csv lines %d and %d both give %s a session on %s (Env %s): "
                                 "cannot tell which one is right" % (
                                     session_rows[mic].line, row.line, mic, self.trading_date, self.environment))
            session_rows[mic] = row
        clock = at_clock(self.trading_day, self.clock_utc) if self.clock_utc else None
        captures = {} if clock else self._latest_captures(set(session_rows))
        markets = {}
        for mic, row in session_rows.items():
            is_valid = row.flag("TradingHours.IsValidDay")
            if is_valid is None:
                raise ValueError("%s: IsValidDay is empty" % row.where("TradingHours.IsValidDay"))
            open_text = row.get("TradingHours.ContinuousOpenTimeUtc")
            close_text = row.get("TradingHours.ContinuousCloseTimeUtc")
            open_utc = parse_utc(open_text) if open_text else None
            close_utc = parse_utc(close_text) if close_text else None
            capture_row, captured = captures.get(mic, (None, clock))
            phase = market_phase(is_valid, captured, open_utc, close_utc)
            forced = False
            if is_valid and self.phase != "auto":
                phase = "pre_open" if self.phase == "pre-open" else "in_session"
                forced = True
            minutes = None
            due = None
            due_from = None
            if is_valid and open_utc is not None:
                due_from = open_utc - lead
                if captured is not None:
                    minutes = round((open_utc - captured).total_seconds() / 60, 1)
                    due = captured >= due_from
            markets[mic] = Market(mic, row.get("Region"), is_valid, open_utc, close_utc,
                                  captured, phase, minutes, due, due_from, row, capture_row, forced)
        return markets

    def _latest_captures(self, wanted):
        """MIC -> (row, captured_at) from premarket_sample_sources.csv, for the markets in `wanted`.

        A capture must be dated the session day or the day before (UTC). Anything else stops the
        market table instead of quietly winning."""
        found = {}
        sources = self.optional_table("premarket_sample_sources.csv")
        if sources is None:
            return found
        session_day = self.trading_day
        allowed = (session_day, session_day - timedelta(days=1))
        for row in sources:
            mic = row.get("capture_exchange")
            stamp = row.get("captured_at_utc")
            if mic not in wanted or not stamp:
                continue
            moment = parse_utc(stamp)
            if moment.date() not in allowed:
                raise ValueError("%s: %s was captured %s, which is not %s or the day before" % (
                    row.where("captured_at_utc"), mic, stamp, self.trading_date))
            if mic not in found or moment > found[mic][1]:
                found[mic] = (row, moment)
        return found

    def require_markets(self):
        """The market table. Raises if trading_hours.csv is missing or unreadable."""
        if not self.markets_loaded:
            self.load_markets()
        if self.market_error:
            raise RuntimeError("could not build the market table: " + self.market_error)
        if not self.has_file("trading_hours.csv"):
            raise MissingInput(["trading_hours.csv"])
        return self.markets

    def valid_day_markets(self):
        return [m for m in self.require_markets().values() if m.is_valid_day]

    def market(self, mic):
        """The market, or None when there is no session row for the trading date."""
        if not self.markets_loaded:
            self.load_markets()
        return self.markets.get(mic)

    def region_of(self, mic):
        market = self.market(mic)
        return market.region if market else None

    def minutes_to_open(self, mic):
        market = self.market(mic)
        return market.minutes_to_open if market else None

    def holiday_rows(self, mic):
        """date -> trading_hours row, for dates this exchange is marked not valid."""
        found = {}
        for row in self.hours_rows():
            if row.get("Name") == mic and row.flag("TradingHours.IsValidDay") is False:
                found[parse_date(row.get("TradingDate"))] = row
        return found
