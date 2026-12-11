"""The days that ship with the repo: the workshop's sample data, and what each one is about. A day the desk made itself is none of them."""
from __future__ import annotations

ABOUT = {
    "practice": "The practice morning: the 22 sample files as they arrived, every market judged at one time",
    "sample_day": "The 22 sample files exactly as received",
    "best_case": "A clean morning. The agent has almost nothing to do",
    "worst_case": "The same morning gone wrong: every check has something",
    "worst_case_t2": "The worst case one capture later, for the recheck",
    "held_out": "A day nobody has tuned against, for scoring",
}


def is_sample(day):
    """True for a day that ships with the repo."""
    return day in ABOUT
