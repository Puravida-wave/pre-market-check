"""Check 12: desires and forecasts. The limits come from the data file itself."""
from __future__ import annotations

from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts

CHECK_ID = "12"
NAME = "Desires and forecasts"
SOP_STEP = "12"
STREAM = "forecasts-alphas"
FILES = ["forecast_desire_check.csv"]

ROUTE = "alpha_or_forecasting"

GOOD = "VanillaForecastStats.GoodPercentage"
GOOD_MIN = "VanillaForecastStats.GoodPercentageThreshold"
MISSING = "ForecastValidityStats.MissingForecast"
MISSING_MAX = "ForecastValidityStats.MaxAllowedMissingForecast"
BAD = "ForecastValidityStats.ProportionOfAlphasWithBadForecasts"
BAD_MAX = "ForecastValidityStats.MaxAllowedProportionOfAlphasWithBadForecasts"

SOURCE = "limits in the data file (forecast_desire_check.csv threshold columns)"


def select_rows(ctx):
    """(rows kept, rows left out). Kept rows are the configured Env and the TTO regions."""
    env = ctx.threshold("forecast", "env")
    regions = ctx.run_context.get("tto_regions")
    kept, left_out = [], []
    for row in ctx.table("forecast_desire_check.csv"):
        in_env = row.get("Env") == env
        in_region = regions is None or row.get("Region") in regions
        (kept if in_env and in_region else left_out).append(row)
    return kept, left_out


# (measure, limit, short name, True when the measure must be at least the limit)
PAIRS = [
    (GOOD, GOOD_MIN, "GoodPercentage", True),
    (MISSING, MISSING_MAX, "MissingForecast", False),
    (BAD, BAD_MAX, "ProportionOfAlphasWithBadForecasts", False),
]


def run(ctx):
    items = []
    for row in select_rows(ctx)[0]:
        region = row.get("Region")
        values = {name: row.number(name) for name in (GOOD, GOOD_MIN, MISSING, MISSING_MAX, BAD, BAD_MAX)}
        empty = [name for name, value in values.items() if value is None]
        breaches = []
        for measure, limit, short, must_be_at_least in PAIRS:
            if values[measure] is None or values[limit] is None:
                continue  # an empty cell does not excuse the pairs that can still be tested
            if must_be_at_least and values[measure] < values[limit]:
                breaches.append("%s %s is below %s" % (short, row.get(measure), row.get(limit)))
            if not must_be_at_least and values[measure] > values[limit]:
                breaches.append("%s %s is above %s" % (short, row.get(measure), row.get(limit)))
        observed = "; ".join(breaches)
        if empty:
            observed += ("; " if observed else "") + "empty cell(s): " + ", ".join(empty)
        if not observed:
            observed = "GoodPercentage %s, MissingForecast %s, bad-forecast proportion %s, all within limits" % (
                row.get(GOOD), row.get(MISSING), row.get(BAD))
        items.append(make_item(
            CHECK_ID, key_of(region, row),
            Facts(missing=tuple("%s is empty" % name for name in empty), breaches=tuple(breaches)), scope("region", region or "(empty)", region), observed,
            "good percentage at or above its threshold; missing forecasts and bad-forecast proportion at or below their maximums",
            SOURCE, [row.evidence()], route=ROUTE))
    return items


def summary_note(ctx):
    left_out = select_rows(ctx)[1]
    if not left_out:
        return ""
    names = ["Env %s %s (line %d)" % (row.get("Env"), row.get("Region"), row.line) for row in left_out]
    return "Left out: " + "; ".join(names)
