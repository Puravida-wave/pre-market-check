"""Check 6b: risk instructions effective today, against the changes that were entered.

The engine does NOT read the free-text 'details' of an instruction. It lines the
instruction text up next to the entered value so the agent can compare them.
A matching ticket does not prove the entered value is right.
"""
from __future__ import annotations

from premarket.core.items import key_of, make_item, scope
from premarket.core.states import Facts

CHECK_ID = "6b"
NAME = "Risk instructions"
SOP_STEP = "6"
STREAM = "risk-changes"
FILES = ["risk_instructions.csv", "risk_instruction_changes.csv", "risk_settings_check.csv"]
EMPTY_OK = True  # a day with no instruction effective today is a normal day
ROUTE = "risk_instruction"   # a risk instruction that is not live is the Execution desk's

EXPECTED = ("each instruction effective today has an approved change that was entered, "
            "and each entered change has an instruction")


def run(ctx):
    instructions = ctx.table("risk_instructions.csv")
    changes = ctx.table("risk_instruction_changes.csv")
    settings = ctx.table("risk_settings_check.csv")
    source = "SOP step %s" % SOP_STEP
    items = []
    for instruction in instructions:
        if instruction.get("eff_d") != ctx.trading_date:
            continue
        items.append(instruction_item(instruction, changes, settings, source))
    known_tickets = {ticket_of(row) for row in instructions}
    for entered in settings:
        if entered.get("settingDate") == ctx.trading_date and entered.get("jiraTicket") not in known_tickets:
            items.append(make_item(
                CHECK_ID, key_of(entered.get("changeId"), entered),
                Facts(breaches=("an entered change has a ticket that no instruction mentions",)),
                scope("change", entered.get("changeId") or "(empty)", entered.get("regionCode")),
                "entered change %s (%s = %s for %s) has ticket %s, which no instruction mentions" % (
                    entered.get("changeId"), entered.get("field"), entered.get("value"),
                    entered.get("objectName"), entered.get("jiraTicket")),
                EXPECTED, source, [entered.evidence()],
                notes="Entered change with no originating instruction.", route=ROUTE))
    return items


def ticket_of(instruction):
    """'https://jira.example.com/browse/RISK-1042' -> 'RISK-1042'."""
    url = instruction.get("url") or ""
    return url.rstrip("/").rsplit("/", 1)[-1]


def describe_entered(entered):
    return "%s = %s for %s (%s), change %s approved by %s" % (
        entered.get("field"), entered.get("value"), entered.get("objectName"),
        entered.get("objectId"), entered.get("changeId"), entered.get("approvingUser") or "(nobody)")


def live_value(change, settings):
    """The most recent non-rejected entered row for the same object and field."""
    candidates = [row for row in settings
                  if row.get("objectId") == change.get("objectId")
                  and row.get("field") == change.get("field")
                  and row.flag("rejected") is False]
    if not candidates:
        return None
    return max(candidates, key=lambda row: (row.get("settingDate") or "", row.get("requestTime") or ""))


def instruction_item(instruction, changes, settings, source):
    iid = key_of(instruction.get("iid"), instruction)
    ticket = ticket_of(instruction)
    linked = [row for row in changes if row.get("jiraTicket") == ticket]
    region = linked[0].get("regionCode") if linked else None
    evidence = [instruction.evidence()] + [row.evidence() for row in linked]
    text = instruction.get("details") or "(empty)"
    head = "instruction %s (%s, ticket %s): \"%s\"" % (iid, instruction.get("state"), ticket, text)
    item_scope = scope("instruction", iid, region)

    def result(facts, observed, notes="", review=False):
        return make_item(CHECK_ID, iid, facts, item_scope, observed, EXPECTED, source, evidence,
                         notes=notes, review=review, route=ROUTE)

    if instruction.get("state") == "Rejected":
        entered_anyway = [row for row in (settings.find("changeId", c.get("changeId")) for c in linked)
                          if row is not None and row.flag("rejected") is not True]
        if entered_anyway:
            evidence.extend(row.evidence() for row in entered_anyway)
            return result(Facts(breaches=("the instruction was rejected, yet its change is entered and not rejected",)),
                          head + "; but change %s is entered in risk_settings_check and is not rejected there" % (
                              ", ".join(row.get("changeId") for row in entered_anyway)),
                          "The instruction was rejected, yet its change is in the entered settings (see check 6).")

    if instruction.get("state") == "Rejected" and all(row.flag("rejected") for row in linked):
        notes = "Instruction was rejected, so no change should be live."
        if linked:
            live = live_value(linked[0], settings)
            if live is not None:
                evidence.append(live.evidence())
                notes += " Current live value: %s = %s for %s, from %s." % (
                    live.get("field"), live.get("value"), live.get("objectName"), live.get("changeId"))
            else:
                notes += " No non-rejected entered value found for that object and field."
        else:
            notes += " No change record is linked to the ticket."
        observed = head + "; " + ("linked change(s) rejected: " + ", ".join(r.get("changeId") for r in linked)
                                  if linked else "no linked change")
        return result(Facts(explained_by="the instruction was rejected and its linked changes were rejected too"),
                      observed, notes)

    if not linked:
        return result(Facts(breaches=("no change record has this ticket",)), head + "; no change record has this ticket",
                      "Instruction is effective today but no change was requested for its ticket.")

    problems = []
    entered_rows = []
    for change in linked:
        change_id = change.get("changeId")
        if change.get("approvingUser") is None:
            problems.append("%s is not approved (no approving user)" % change_id)
        entered = settings.find("changeId", change_id)
        if entered is None:
            problems.append("%s is not in risk_settings_check (not entered)" % change_id)
        else:
            entered_rows.append(entered)
            evidence.append(entered.evidence())
    if problems:
        return result(Facts(breaches=tuple(problems)), head + "; " + "; ".join(problems),
                      "Instruction effective today is not approved/entered.")
    entered_text = "; ".join(describe_entered(row) for row in entered_rows)
    notes = ("Engine does not read the instruction text. Compare it with the entered value: "
             "a ticket match does not prove correctness.")
    return result(Facts(), head + " | entered: " + entered_text, notes, review=True)
