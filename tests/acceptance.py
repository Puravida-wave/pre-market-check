"""The acceptance tables, written down as data.

These come from the workshop design, NOT from the engine output. Items that are
not listed are expected to be `completed`. `expected_items()` needs the list of
item ids that exist in a scenario (the tables do not enumerate them), and takes
only the ids from the engine, never the states.
"""
from __future__ import annotations

CHECK_IDS = ["0", "1", "2", "2b", "3", "4", "5", "6", "6b", "7", "8", "9", "10", "11", "12", "13", "14", "16"]

D = "discrepancy"
M = "missing_evidence"
K = "known_explanation"
N = "not_yet_due"
A = "not_applicable"
C = "completed"

# ---- worst_case -------------------------------------------------------------
WORST_CHECK_STATES = {check_id: D for check_id in CHECK_IDS}
WORST_CHECK_STATES.update({"0": M, "14": M, "16": M})

WORST_ITEM_STATES = {
    "0:XNYS": M,
    "1:AAPL.OQ": M, "1:7203.T": K, "1:HSBA.L": D, "1:BNP.PA": M, "1:MSFT.OQ": M, "1:SIE.DE": D,
    "2:SAP.DE": K, "2:AAPL.OQ": D, "2:BNP.PA": M,
    "2b:MT-0004513": K, "2b:MT-0004514": D,
    "3:J.P. Morgan": D, "3:UBS": M, "3:Nomura": D,
    "4:APAC_EQUITY:stale_quote": D,
    "4:EU_EQUITY:crossed_book": A, "4:EU_EQUITY:stale_quote": A,
    "4:US_EQUITY:crossed_book": A, "4:US_EQUITY:wide_spread": A,
    "5:XLON_MD_Primary": D, "5:ENG-003": D, "5:BorrowGenerator_Nomura": D,
    "6:CHG-20261104-0005": D, "6:CHG-20261104-0006": D,
    "6b:RI-000782": D, "6b:RI-000783": K,
    "6b:CHG-20261104-0005": D, "6b:CHG-20261104-0006": D,
    "7:XTKS": D, "7:XPAR": D, "7:XHKG": N,
    "8:XTKS:IcebergOrders": D,
    "9:ALPHA_REV_02:EU": D, "9:ALPHA_VOL_03:EU": M, "9:ALPHA_CARRY_04:APAC": M,
    "10:ENG-003": D,
    "11:XTKS": D, "11:XPAR": D, "11:XHKG": N,
    "12:APAC": D,
    "13:ALPHA_REV_02": D, "13:ALPHA_CARRY_04": M, "13:ALPHA_QUAL_05": D,
}
for _check in ("14", "16"):
    for _mic in ("XNAS", "XTKS"):
        WORST_ITEM_STATES["%s:%s" % (_check, _mic)] = M
    for _mic in ("XLON", "XETR", "XPAR", "XHKG"):
        WORST_ITEM_STATES["%s:%s" % (_check, _mic)] = N

# Items that are `completed` but flagged needs_agent_review. Check 8 flags every item.
WORST_REVIEW_ITEMS = {"5:ALPHA_REV_02", "5:XPAR_MD_Primary", "6b:RI-000781", "6b:RI-000784"}

# ---- worst_case_t2 = worst_case, except ----------------------------------------
T2_CHECK_STATES = dict(WORST_CHECK_STATES)
T2_ITEM_CHANGES = {
    "11:XPAR": C, "11:XHKG": C, "7:XPAR": C, "7:XHKG": C, "3:UBS": C,
    "5:ENG-003": C,  # completed with needs_agent_review
    "11:XLON": D, "7:XLON": D,
}
T2_REVIEW_ITEMS = WORST_REVIEW_ITEMS | {"5:ENG-003"}

# ---- best_case --------------------------------------------------------------
BEST_CHECK_STATES = {
    "0": C, "1": K, "2": C, "2b": C, "3": C, "4": A, "5": C, "6": C, "6b": K, "7": N, "8": C,
    "9": D, "10": C, "11": N, "12": C, "13": C, "14": N, "16": N,
}
BEST_ITEM_STATES = {
    "1:7203.T": K,
    "4:EU_EQUITY:crossed_book": A, "4:EU_EQUITY:stale_quote": A,
    "4:US_EQUITY:crossed_book": A, "4:US_EQUITY:wide_spread": A, "4:APAC_EQUITY:stale_quote": A,
    "6b:RI-000783": K,
    "7:XHKG": N, "11:XHKG": N,
    "9:ALPHA_CARRY_04:APAC": D,
}
for _check in ("14", "16"):
    for _mic in ("XLON", "XETR", "XPAR", "XNAS", "XNYS", "XTKS", "XHKG"):
        BEST_ITEM_STATES["%s:%s" % (_check, _mic)] = N
# 6b:RI-000781 is completed; the 6b rule flags it for agent review in every scenario.
BEST_REVIEW_ITEMS = {"6b:RI-000781"}


# ---- held_out: best_case with seven new faults, for testing the agent on a day it has not seen ---------
HELD_OUT_CHECK_STATES = {
    "0": C, "1": K, "2": D, "2b": D, "3": M, "4": A, "5": D, "6": C, "6b": K, "7": D, "8": C,
    "9": D, "10": C, "11": D, "12": C, "13": D, "14": N, "16": N,
}
HELD_OUT_ITEM_STATES = {
    "1:7203.T": K,
    "2:VOD.L": D, "2b:MT-0004512": D,
    "3:Morgan Stanley": M,
    "4:EU_EQUITY:crossed_book": A, "4:EU_EQUITY:stale_quote": A,
    "4:US_EQUITY:crossed_book": A, "4:US_EQUITY:wide_spread": A, "4:APAC_EQUITY:stale_quote": A,
    "5:XETR_MD_Primary": D,
    "6b:RI-000783": K,
    "7:XETR": D, "7:XHKG": N,
    "9:ALPHA_CARRY_04:APAC": D,
    "11:XETR": D, "11:XHKG": N,
    "13:ALPHA_MOM_01": D,
}
for _check in ("14", "16"):
    for _mic in ("XLON", "XETR", "XPAR", "XNAS", "XNYS", "XTKS", "XHKG"):
        HELD_OUT_ITEM_STATES["%s:%s" % (_check, _mic)] = N
# 5:ALPHA_MOM_01 is an unacknowledged warning (completed, flagged); 6b:RI-000781 has a ticket match to check by hand.
HELD_OUT_REVIEW_ITEMS = {"5:ALPHA_MOM_01", "6b:RI-000781"}


def expected_checks(scenario):
    return {
        "best_case": BEST_CHECK_STATES,
        "worst_case": WORST_CHECK_STATES,
        "worst_case_t2": T2_CHECK_STATES,
        "held_out": HELD_OUT_CHECK_STATES,
    }[scenario]


def listed_items(scenario):
    """Only the items the tables mention."""
    if scenario == "best_case":
        return dict(BEST_ITEM_STATES)
    if scenario == "held_out":
        return dict(HELD_OUT_ITEM_STATES)
    states = dict(WORST_ITEM_STATES)
    if scenario == "worst_case_t2":
        states.update(T2_ITEM_CHANGES)
    return states


def review_items(scenario, all_item_ids):
    """Items expected to carry needs_agent_review. Check 8 flags all of its items."""
    base = {"best_case": BEST_REVIEW_ITEMS, "worst_case": WORST_REVIEW_ITEMS,
            "worst_case_t2": T2_REVIEW_ITEMS, "held_out": HELD_OUT_REVIEW_ITEMS}[scenario]
    check_8 = {item_id for item_id in all_item_ids if item_id.startswith("8:")}
    return set(base) | check_8


def expected_items(scenario, all_item_ids):
    """Expected state for every item id: the listed state, or `completed`.

    Raises if the tables name an item that does not exist (a table typo or a missing engine item).
    """
    listed = listed_items(scenario)
    unknown = sorted(set(listed) - set(all_item_ids))
    if unknown:
        raise ValueError("acceptance table names items that the engine does not produce: %s" % unknown)
    return {item_id: listed.get(item_id, C) for item_id in all_item_ids}
