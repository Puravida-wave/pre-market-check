"""The seven states, the precedence between them, and the one ordered classifier that gives an item its state.

A check never picks a state. It reports what it found about one item as `Facts`, and `classify` applies the rules below in
order. The first rule that matches decides, and the item records which rule that was and what the rule was given
(`rule: {name, inputs}`), so a person can ask why. The last rule, discrepancy, is the catch-all: when nothing else
explains the item, a person decides.

  1 not applicable     the day's rules do not cover this item
  2 not yet due        it is not yet time to judge it, so a wait is never a failure
  3 missing evidence   something the rule needs is empty or unknown, and nothing read is already wrong
  4 technical failure  the check itself could not finish
  5 completed          nothing read is wrong and nothing needs explaining
  6 known explanation  something differs, and a recorded reason accounts for all of it
  7 discrepancy        everything else: for a person

`RULES_VERSION` changes whenever the order or a rule changes. tests/unit/core/test_classify.py fails when two rules can match the same
case unless the overlap is listed as intended, and when the table changes without a new version.
"""
from __future__ import annotations

from dataclasses import dataclass, field

COMPLETED = "completed"
DISCREPANCY = "discrepancy"
KNOWN_EXPLANATION = "known_explanation"
NOT_YET_DUE = "not_yet_due"
NOT_APPLICABLE = "not_applicable"
MISSING_EVIDENCE = "missing_evidence"
TECHNICAL_FAILURE = "technical_failure"

ALL_STATES = [
    COMPLETED,
    DISCREPANCY,
    KNOWN_EXPLANATION,
    NOT_YET_DUE,
    NOT_APPLICABLE,
    MISSING_EVIDENCE,
    TECHNICAL_FAILURE,
]

# Worst first. A check takes the worst state of its items.
PRECEDENCE = [
    TECHNICAL_FAILURE,
    DISCREPANCY,
    MISSING_EVIDENCE,
    NOT_YET_DUE,
    KNOWN_EXPLANATION,
    COMPLETED,
    NOT_APPLICABLE,
]

# "Not ok" for the recheck command: something is still unresolved, even if it is only waiting for its time.
UNRESOLVED_STATES = (DISCREPANCY, MISSING_EVIDENCE, TECHNICAL_FAILURE, NOT_YET_DUE)

# The agent may explain these states but may never erase them (cite rule 3).
MUST_EXPLAIN_STATES = (DISCREPANCY, MISSING_EVIDENCE, TECHNICAL_FAILURE)


def worst(states):
    """Return the worst state in the list. An empty list is not_applicable."""
    best = NOT_APPLICABLE
    for state in states:
        if PRECEDENCE.index(state) < PRECEDENCE.index(best):
            best = state
    return best


def needs_attention(state, needs_agent_review=False):
    """True when a person or the agent should look at the item."""
    if needs_agent_review:
        return True
    return state not in (COMPLETED, NOT_APPLICABLE)


# ---- the classifier ------------------------------------------------------------------------------------------
RULES_VERSION = "1"


@dataclass
class Facts:
    """What a check found about one item. Every list holds short sentences in desk words. None of it is a state.

    applies       False when the day's rules do not cover the item (a check that is switched off today).
    due           False while it is not yet time to judge the item (its market has not reached the time).
    missing       what the rule needs and does not have: an empty cell, an unknown label, a limit nobody set.
    breaches      what the rows read show to be wrong.
    explained_by  the recorded reason that accounts for every difference, or "".
    failed        why the check itself could not finish, or "".
    read          the values the check read to decide, such as {"ratio": 0.8, "limit": 0.85}.
    """

    applies: bool = True
    due: bool = True
    missing: tuple = ()
    breaches: tuple = ()
    explained_by: str = ""
    failed: str = ""
    read: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Rule:
    name: str
    state: str
    reads: tuple          # the Facts fields the rule looks at
    says: str             # the rule in one plain sentence
    matches: object       # Facts -> bool


RULES = (
    Rule("not_applicable", NOT_APPLICABLE, ("applies",),
         "The day's rules do not cover this item.", lambda f: not f.applies),
    Rule("not_yet_due", NOT_YET_DUE, ("due",),
         "It is not yet time to judge this item.", lambda f: not f.due),
    Rule("missing_evidence", MISSING_EVIDENCE, ("missing", "breaches"),
         "Something the rule needs is empty or unknown, and nothing read is already wrong.",
         lambda f: bool(f.missing) and not f.breaches),
    Rule("technical_failure", TECHNICAL_FAILURE, ("failed",),
         "The check could not finish.", lambda f: bool(f.failed)),
    Rule("completed", COMPLETED, ("breaches", "explained_by"),
         "Nothing read is wrong and nothing needs explaining.", lambda f: not f.breaches and not f.explained_by),
    Rule("known_explanation", KNOWN_EXPLANATION, ("explained_by", "breaches"),
         "A recorded reason accounts for every difference.", lambda f: bool(f.explained_by) and not f.breaches),
)

# The catch-all. It has no test of its own: it is what is left when no rule above matches.
CATCH_ALL = Rule("discrepancy", DISCREPANCY, ("breaches",),
                 "Nothing above explains it, so a person decides.", lambda f: True)


def classify(facts, rules=RULES):
    """(state, {"name", "inputs"}) for what a check found: the first rule that matches decides.

    `inputs` is what that rule read, plus the values the check read for it. It is plain data, ready for JSON."""
    rule = next((candidate for candidate in rules if candidate.matches(facts)), CATCH_ALL)
    inputs = {name: _plain(getattr(facts, name)) for name in rule.reads}
    inputs.update(_plain(facts.read))
    return rule.state, {"name": rule.name, "inputs": inputs}


def _plain(value):
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    return value
