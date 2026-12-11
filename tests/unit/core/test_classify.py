"""The one ordered classifier (premarket/core/states.py): first rule that matches wins, and every item says which rule decided it."""
from __future__ import annotations

import itertools
import unittest

import support
from premarket.core.states import (
    ALL_STATES,
    CATCH_ALL,
    RULES,
    RULES_VERSION,
    Facts,
    Rule,
    classify,
    COMPLETED,
    DISCREPANCY,
    KNOWN_EXPLANATION,
    MISSING_EVIDENCE,
    NOT_APPLICABLE,
    NOT_YET_DUE,
    TECHNICAL_FAILURE,
)

# Where two rules can match the same case on purpose: the earlier rule in the table wins, so the later one is never reached.
# Each pair says why. A new rule that overlaps an old one, or a change to a rule that makes two of them overlap, fails the
# test below until the overlap is added here with a reason, in a change a person reads.
INTENDED_OVERLAPS = {
    frozenset({"not_applicable", "not_yet_due"}): "A day's rule that does not cover an item says nothing about when it is due.",
    frozenset({"not_applicable", "missing_evidence"}): "An item the day does not cover is not missing anything.",
    frozenset({"not_applicable", "technical_failure"}): "An item the day does not cover is not a failure.",
    frozenset({"not_applicable", "completed"}): "Not covered is not completed.",
    frozenset({"not_applicable", "known_explanation"}): "Not covered needs no explanation.",
    frozenset({"not_yet_due", "missing_evidence"}): "A blank that is not due yet is waiting, not missing.",
    frozenset({"not_yet_due", "technical_failure"}): "A check that could not finish for something not due yet is waiting.",
    frozenset({"not_yet_due", "completed"}): "Nothing wrong yet is still waiting while it is not due.",
    frozenset({"not_yet_due", "known_explanation"}): "An explained difference that is not due yet is still waiting.",
    frozenset({"missing_evidence", "technical_failure"}): "A check that could not read what it needs reports it missing first.",
    frozenset({"missing_evidence", "completed"}): "An item with a blank is never completed: missing evidence comes first.",
    frozenset({"missing_evidence", "known_explanation"}): "An explained difference with a blank is still missing evidence.",
    frozenset({"technical_failure", "completed"}): "An item the check could not finish is never completed.",
    frozenset({"technical_failure", "known_explanation"}): "An item the check could not finish is never explained.",
}


def every_case():
    """Every combination of what a check can report, with each list empty or holding one entry."""
    for applies, due, missing, breaches, explained, failed in itertools.product(
            (True, False), (True, False), ((), ("a blank",)), ((), ("a breach",)), ("", "a reason"), ("", "an error")):
        yield Facts(applies=applies, due=due, missing=missing, breaches=breaches, explained_by=explained, failed=failed)


class EachRule(unittest.TestCase):
    def state_and_rule(self, **facts):
        state, rule = classify(Facts(**facts))
        return state, rule["name"]

    def test_a_day_that_does_not_cover_an_item_is_not_applicable(self):
        self.assertEqual(self.state_and_rule(applies=False), (NOT_APPLICABLE, "not_applicable"))

    def test_something_that_is_not_due_yet_is_waiting_even_when_it_is_already_wrong(self):
        self.assertEqual(self.state_and_rule(due=False, breaches=("a red alert",)), (NOT_YET_DUE, "not_yet_due"))

    def test_a_blank_with_nothing_wrong_is_missing_evidence(self):
        self.assertEqual(self.state_and_rule(missing=("approved is empty",)), (MISSING_EVIDENCE, "missing_evidence"))

    def test_a_blank_never_hides_a_breach_that_is_already_there(self):
        self.assertEqual(self.state_and_rule(missing=("reu is empty",), breaches=("qtg is 80 bps off",)), (DISCREPANCY, "discrepancy"))

    def test_a_check_that_could_not_finish_is_a_technical_failure(self):
        self.assertEqual(self.state_and_rule(failed="BadCell: not a number"), (TECHNICAL_FAILURE, "technical_failure"))

    def test_nothing_wrong_and_nothing_to_explain_is_completed(self):
        self.assertEqual(self.state_and_rule(), (COMPLETED, "completed"))

    def test_a_difference_with_a_recorded_reason_is_a_known_explanation(self):
        self.assertEqual(self.state_and_rule(explained_by="Tokyo was shut on 3 November"), (KNOWN_EXPLANATION, "known_explanation"))

    def test_an_explanation_does_not_cover_a_breach_it_does_not_account_for(self):
        self.assertEqual(self.state_and_rule(explained_by="a manual trade", breaches=("the extractor is off too",)),
                         (DISCREPANCY, "discrepancy"))

    def test_everything_else_is_a_discrepancy_for_a_person(self):
        self.assertEqual(self.state_and_rule(breaches=("approved 0",)), (DISCREPANCY, "discrepancy"))

    def test_the_rule_says_what_it_read(self):
        _, rule = classify(Facts(due=False, read={"waits_for": "XNAS", "due_from": "13:30Z"}))
        self.assertEqual(rule, {"name": "not_yet_due", "inputs": {"due": False, "waits_for": "XNAS", "due_from": "13:30Z"}})
        _, rule = classify(Facts(missing=("no limit set",), read={"ratio": 0.8, "limit": None}))
        self.assertEqual(rule["inputs"], {"missing": ["no limit set"], "breaches": [], "ratio": 0.8, "limit": None})


class TheTable(unittest.TestCase):
    def test_the_order_is_the_one_the_desk_decided(self):
        order = tuple(rule.name for rule in RULES + (CATCH_ALL,))
        self.assertEqual(order, ("not_applicable", "not_yet_due", "missing_evidence", "technical_failure", "completed",
                                 "known_explanation", "discrepancy"))
        self.assertEqual(set(rule.state for rule in RULES + (CATCH_ALL,)), set(ALL_STATES))

    def test_the_table_changes_only_with_a_new_version(self):
        # Change the order, a rule or what it reads, and this fails: bump RULES_VERSION, then change the line below.
        shape = [(rule.name, rule.state, rule.reads) for rule in RULES + (CATCH_ALL,)]
        self.assertEqual((RULES_VERSION, shape), ("1", [
            ("not_applicable", NOT_APPLICABLE, ("applies",)), ("not_yet_due", NOT_YET_DUE, ("due",)),
            ("missing_evidence", MISSING_EVIDENCE, ("missing", "breaches")), ("technical_failure", TECHNICAL_FAILURE, ("failed",)),
            ("completed", COMPLETED, ("breaches", "explained_by")), ("known_explanation", KNOWN_EXPLANATION, ("explained_by", "breaches")),
            ("discrepancy", DISCREPANCY, ("breaches",))]))

    def overlaps(self, rules):
        found = {}
        for facts in every_case():
            matching = [rule.name for rule in rules if rule.matches(facts)]
            for pair in itertools.combinations(matching, 2):
                found.setdefault(frozenset(pair), facts)
        return found

    def test_no_two_rules_match_the_same_case_unless_the_overlap_is_listed_as_intended(self):
        found = self.overlaps(RULES)
        unlisted = {tuple(sorted(pair)): facts for pair, facts in found.items() if pair not in INTENDED_OVERLAPS}
        self.assertEqual(unlisted, {}, "two rules match the same case: list the overlap in INTENDED_OVERLAPS, with a reason, or fix the rules")

    def test_every_listed_overlap_still_happens(self):
        self.assertEqual(set(INTENDED_OVERLAPS) - set(self.overlaps(RULES)), set(), "an overlap that is gone: take it off the list")

    def test_the_overlap_test_fails_when_a_rule_is_added_that_overlaps_an_old_one(self):
        greedy = Rule("any_breach", DISCREPANCY, ("breaches",), "Anything wrong.", lambda facts: bool(facts.breaches))
        found = self.overlaps(RULES + (greedy,))
        unlisted = {pair for pair in found if pair not in INTENDED_OVERLAPS}
        self.assertIn(frozenset({"any_breach", "not_applicable"}), unlisted)

    def test_the_first_rule_that_matches_decides_whatever_the_later_ones_say(self):
        for facts in every_case():
            matching = [rule for rule in RULES if rule.matches(facts)]
            state, rule = classify(facts)
            self.assertEqual(rule["name"], matching[0].name if matching else CATCH_ALL.name, facts)

    def test_every_case_gets_exactly_one_state(self):
        for facts in every_case():
            self.assertIn(classify(facts)[0], ALL_STATES)

    def test_a_table_in_another_order_decides_differently(self):
        facts = Facts(due=False, missing=("a blank",))
        self.assertEqual(classify(facts)[0], NOT_YET_DUE)
        reordered = (RULES[2], RULES[1]) + RULES[3:]
        self.assertEqual(classify(facts, reordered)[0], MISSING_EVIDENCE)


class EveryItemOnEveryDay(unittest.TestCase):
    def test_every_item_says_which_rule_decided_it_and_what_it_read(self):
        for scenario in support.SCENARIOS + ["sample_day", "practice"]:
            evidence = support.evidence_for(scenario) if scenario in support.SCENARIOS else support.build_evidence(
                scenario, support.INPUTS, support.config_with(support.ACCEPTANCE_SETTINGS))
            for item in support.items_of(evidence).values():
                with self.subTest(scenario=scenario, item=item["item_id"]):
                    self.assertEqual(item["rule"]["name"], item["state"])   # each rule is named for the state it gives
                    self.assertIsInstance(item["rule"]["inputs"], dict)
                    self.assertEqual(item["rules_version"], RULES_VERSION)
                    self.assertEqual(len(item["settings_fingerprint"]), 12)

    def test_the_settings_fingerprint_follows_the_limits_and_not_who_set_them(self):
        a = support.build_evidence("practice", support.INPUTS, support.config_with({"borrow.min_approval_ratio": 0.85}))
        b = support.build_evidence("practice", support.INPUTS, support.config_with({"borrow.min_approval_ratio": 0.85}))
        c = support.build_evidence("practice", support.INPUTS, support.config_with({"borrow.min_approval_ratio": 0.75}))
        self.assertEqual(a["settings_fingerprint"], b["settings_fingerprint"])
        self.assertNotEqual(a["settings_fingerprint"], c["settings_fingerprint"])
        self.assertEqual({item["settings_fingerprint"] for item in support.items_of(a).values()}, {a["settings_fingerprint"]})
        self.assertEqual(a["rules_version"], RULES_VERSION)


if __name__ == "__main__":
    unittest.main()
