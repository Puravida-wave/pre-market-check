"""The item: one row of the evidence sheet."""
from __future__ import annotations

from dataclasses import dataclass, field

from premarket.core.states import classify


def scope(kind, value, region=None):
    """What an item is about. kind: exchange, security, broker, engine, alpha,
    region, instruction, change, alert, trade, umbrella."""
    return {"type": kind, "value": value, "region": region}


def key_of(value, row):
    """The key of an item. A row whose key cell is empty is named by its line: '(empty)@line5'."""
    return value if value is not None else "(empty)@line%d" % row.line


@dataclass
class Item:
    item_id: str
    check_id: str
    state: str
    scope: dict
    observed: str
    expected: str
    expected_source: str
    evidence: list = field(default_factory=list)
    notes: str = ""
    blocking: object = None  # True, False or None (the agent decides)
    needs_agent_review: bool = False
    route_hint: object = None  # a key of "routes" in config/routing.json
    owner: str = ""  # who gets the escalation: looked up from route_hint in config/routing.json, set by the runner
    recheck_minutes: object = None  # minutes until the recheck: looked up the same way
    minutes_to_open: object = None  # number, or None when no market applies
    rule: dict = field(default_factory=dict)  # {name, inputs}: the first classifier rule that matched, and what it read
    incident: bool = False  # an open incident: a notice that goes to its owner at once, whatever state it blocks in
    rules_version: str = ""  # the version of the rule table that decided the state (set by the runner)
    settings_fingerprint: str = ""  # a fingerprint of the settings the check read (set by the runner)

    def to_dict(self):
        return {
            "item_id": self.item_id,
            "check_id": self.check_id,
            "state": self.state,
            "scope": self.scope,
            "observed": self.observed,
            "expected": self.expected,
            "expected_source": self.expected_source,
            "evidence": self.evidence,
            "notes": self.notes,
            "blocking": self.blocking,
            "needs_agent_review": self.needs_agent_review,
            "route_hint": self.route_hint,
            "owner": self.owner,
            "recheck_minutes": self.recheck_minutes,
            "minutes_to_open": self.minutes_to_open,
            "rule": self.rule,
            "incident": self.incident,
            "rules_version": self.rules_version,
            "settings_fingerprint": self.settings_fingerprint,
        }


def make_item(check_id, key, facts, item_scope, observed, expected, source,
              evidence=None, notes="", blocking=None, review=False,
              route=None, minutes=None, incident=False):
    """Build an item. The item id is '<check id>:<key>', for example '1:HSBA.L'.

    `facts` is what the check found (premarket.core.states.Facts). The classifier gives the item its state and says which
    rule decided it: a check never picks a state itself."""
    state, rule = classify(facts)
    return Item(
        item_id="%s:%s" % (check_id, key),
        check_id=check_id,
        state=state,
        scope=item_scope,
        observed=observed,
        expected=expected,
        expected_source=source,
        evidence=list(evidence or []),
        notes=notes,
        blocking=blocking,
        needs_agent_review=review,
        route_hint=route,
        minutes_to_open=minutes,
        rule=rule,
        incident=incident,
    )
