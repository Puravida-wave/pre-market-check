"""Render the evidence sheet as Markdown (for people and the agent) and plain text (for the terminal)."""
from __future__ import annotations

from premarket.core.states import (
    ALL_STATES,
    COMPLETED,
    DISCREPANCY,
    KNOWN_EXPLANATION,
    MISSING_EVIDENCE,
    NOT_APPLICABLE,
    NOT_YET_DUE,
    PRECEDENCE,
    TECHNICAL_FAILURE,
    needs_attention,
)
from premarket.core.textutil import plural
from premarket.core.timeutil import minutes_text

COLOURS = {
    DISCREPANCY: "31", TECHNICAL_FAILURE: "31", MISSING_EVIDENCE: "33", NOT_YET_DUE: "36",
    KNOWN_EXPLANATION: "34", COMPLETED: "32", NOT_APPLICABLE: "2",
}


def paint(text, state, enabled):
    if not enabled:
        return text
    return "\033[%sm%s\033[0m" % (COLOURS.get(state, "0"), text)


def market_timing(market):
    """'pre_open, 30 min to open' from a market dict."""
    minutes = market["minutes_to_open"]
    if minutes is None:
        return market["phase"]
    if minutes >= 0:
        return "%s, %s min to open" % (market["phase"], minutes_text(minutes))
    return "%s, opened %s min before capture" % (market["phase"], minutes_text(-minutes))


def short_time(stamp):
    return stamp[11:16] + "Z" if stamp else "-"


def cite(ref):
    return "%s:%s" % (ref["file"], ref["line"])


# ---- Markdown ------------------------------------------------------------
def render_markdown(evidence):
    lines = []
    add = lines.append
    add("# Pre-market evidence sheet: %s" % evidence["scenario"])
    add("")
    add("- Trading date: %s" % evidence["trading_date"])
    add("- Generated at: %s" % evidence["generated_at"])
    add("- Thresholds: %s" % evidence["config_file"])
    for warning in evidence.get("warnings", []):
        add("- Warning: %s" % warning)
    if evidence.get("market_error"):
        add("- Warning: market table not built: %s" % evidence["market_error"])
    add("")
    add("## Markets")
    add("")
    add("Each market is judged at its own capture time.")
    add("")
    add("| Market | Region | Phase | Minutes to open | Captured | Open | Close | Connectivity due |")
    add("|---|---|---|---|---|---|---|---|")
    for market in evidence["markets"]:
        minutes = market["minutes_to_open"]
        due = market["connectivity_due"]
        add("| %s | %s | %s | %s | %s | %s | %s | %s |" % (
            market["mic"], market["region"] or "-", market["phase"],
            "-" if minutes is None else minutes_text(minutes),
            short_time(market["captured_at_utc"]), short_time(market["open_utc"]),
            short_time(market["close_utc"]),
            "-" if due is None else ("yes" if due else "no, from " + short_time(market["connectivity_due_from_utc"]))))
    add("")
    add("## Evidence sheet")
    add("")
    add("| Check | Name | State | SOP step | Stream | Summary |")
    add("|---|---|---|---|---|---|")
    for check in evidence["checks"]:
        add("| %s | %s | %s | %s | %s | %s |" % (
            check["check_id"], check["name"], check["state"], check["sop_step"], check["stream"],
            check["summary"].replace("|", "/")))
    add("")
    add("## Checks")
    for check in evidence["checks"]:
        add("")
        add("### Check %s: %s (%s)" % (check["check_id"], check["name"], check["state"]))
        add("")
        add(check["summary"])
        if check["error"]:
            add("")
            add("Error: %s" % check["error"])
        ordered = sorted(check["items"], key=lambda item: PRECEDENCE.index(item["state"]))
        open_items = [item for item in ordered if item["state"] not in (COMPLETED, NOT_APPLICABLE)
                      or item["needs_agent_review"]]
        quiet_items = [item for item in ordered if item not in open_items]
        for item in open_items:
            add("")
            lines.extend(item_block(item))
        if quiet_items:
            add("")
            add("Without findings:")
            add("")
            for item in quiet_items:
                add("- `%s` %s: %s [%s]" % (item["item_id"], item["state"], item["observed"],
                                           ", ".join(cite(ref) for ref in item["evidence"]) or "no file evidence"))
    add("")
    return "\n".join(lines)


def item_block(item):
    flags = []
    if item["needs_agent_review"]:
        flags.append("needs agent review")
    if item["blocking"] is not None:
        flags.append("blocking" if item["blocking"] else "non-blocking")
    if item["route_hint"]:
        flags.append("route: " + item["route_hint"])
    scope = item["scope"]
    block = ["- `%s` **%s** (%s %s%s)%s" % (
        item["item_id"], item["state"], scope["type"], scope["value"],
        ", " + scope["region"] if scope["region"] else "",
        " [" + "; ".join(flags) + "]" if flags else "")]
    block.append("  - Observed: %s" % item["observed"])
    block.append("  - Expected: %s (%s)" % (item["expected"], item["expected_source"]))
    if item["notes"]:
        block.append("  - Notes: %s" % item["notes"])
    if item["minutes_to_open"] is not None:
        block.append("  - Minutes to open: %s" % minutes_text(item["minutes_to_open"]))
    for ref in item["evidence"]:
        fields = list(ref["fields"].items())
        shown = ", ".join("%s=%s" % pair for pair in fields[:8])
        block.append("  - Evidence `%s`: %s%s" % (cite(ref), shown, ", ..." if len(fields) > 8 else ""))
    return block


# ---- Terminal ------------------------------------------------------------
def render_console(evidence, written, colour=False):
    lines = []
    add = lines.append
    add("Pre-market checks: %s, trading date %s" % (evidence["scenario"], evidence["trading_date"]))
    for warning in evidence.get("warnings", []):
        add("Warning: %s" % warning)
    if evidence.get("market_error"):
        add("Warning: market table not built: %s" % evidence["market_error"])
    add("")
    add("Markets (each judged at its own capture time)")
    for market in evidence["markets"]:
        add("  %-5s %-5s %s" % (market["mic"], market["region"] or "-", market_timing(market)))
    add("")
    add("Checks")
    name_width = max(len(check["name"]) for check in evidence["checks"])
    for check in evidence["checks"]:
        items = check["items"]
        attention = sum(1 for i in items if needs_attention(i["state"], i["needs_agent_review"]))
        state = check["state"].upper()
        padding = " " * (len(TECHNICAL_FAILURE) - len(state))
        add("  %-3s %-*s  %s%s  %d of %d items need attention" % (
            check["check_id"], name_width, check["name"], paint(state, check["state"], colour), padding,
            attention, len(items)))
    totals = evidence["totals"]
    add("")
    add("Totals")
    add("  checks: " + counts_text(totals["check_states"]))
    add("  items:  %d (%s)" % (totals["items"], counts_text(totals["item_states"])))
    add("  %s %s attention, %d flagged for agent review" % (
        plural(totals["needs_attention"], "item"), "needs" if totals["needs_attention"] == 1 else "need", totals["needs_agent_review"]))
    add("")
    add("Files written")
    for path in written:
        add("  %s" % path)
    return "\n".join(lines)


def counts_text(counts):
    return ", ".join("%d %s" % (counts[s], s) for s in ALL_STATES if counts.get(s))
