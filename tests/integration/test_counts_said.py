"""A count in a sentence the engine prints takes its noun in the singular for one and the plural for any other number ("1 problem",
"2 problems"), through the engine's one helper for it, textutil.plural. Each sentence is asked with one and with two."""
from __future__ import annotations

import json
import unittest
from types import SimpleNamespace
from unittest import mock

import support
from premarket.days import run as day_run, validation
from premarket.launch import lab, ready
from premarket.pipeline import report, steps
from premarket.review import verify
from premarket.core.states import DISCREPANCY

DAY = "practice"


def reads(evidence=None, root=None, citation=None):
    """What the step rows are made from, with only the parts these sentences read."""
    app = SimpleNamespace(runs=root / "runs") if root is not None else None
    return day_run.Reads(app=app, name=DAY, run=None, evidence=evidence, findings_there=True, citation=citation, drafts=[], pack=None,
                         changes=None, more={})


def item(number):
    return {"item_id": "%d:XLON" % number, "state": DISCREPANCY, "rule": {"name": "r"}, "needs_agent_review": True,
            "evidence": [{"file": "f.csv", "line": number + 1}]}


def evidence_of(count):
    """`count` checks, each in a stream of its own, each with one item to explain, and `count` threads."""
    checks = [{"check_id": "C%d" % n, "stream": "s%d" % n, "items": [item(n)]} for n in range(count)]
    return {"checks": checks, "threads": [{"thread_id": "T%d" % n} for n in range(count)],
            "totals": {"item_states": {DISCREPANCY: count}}, "markets": [{"mic": "X%d" % n, "phase": "pre_open"} for n in range(count)]}


class TheStepRowsOfADay(support.TempCase):
    def test_the_citation_check_says_1_problem_and_2_problems(self):
        said = [day_run.citation_outcome({"ok": False, "failures": [{}] * count})[1] for count in (1, 2)]
        self.assertEqual([text.split(". ")[0] for text in said],
                         ["The citation check failed with 1 problem", "The citation check failed with 2 problems"])

    def test_the_investigators_step_says_1_open_item_and_1_investigator(self):
        said = [day_run.investigate(reads(evidence_of(count)))[1] for count in (1, 2)]
        self.assertEqual(said, ["1 open item went to 1 investigator.", "2 open items went to 2 investigators."])

    def test_the_linking_step_says_1_finding_from_1_candidate_thread(self):
        said = []
        for count in (1, 2):
            folder = self.tmp / "runs" / DAY
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "findings.json").write_text(json.dumps({"findings": [{"finding_id": "F%d" % n} for n in range(count)]}),
                                                  encoding="utf-8")
            said.append(day_run.correlate(reads(evidence_of(count), self.tmp))[1])
        self.assertEqual(said, ["1 finding, from 1 candidate thread.", "2 findings, from 2 candidate threads."])


class TheCiteChecksReport(unittest.TestCase):
    def test_a_failed_check_says_1_problem_and_2_problems(self):
        counts = {"findings": 1, "reviewed": 1, "citations_resolved": 1, "citations_checked": 1, "items_requiring_coverage": 1,
                  "items_uncovered": 0}
        failure = {"rule": "1", "where": "F1", "message": "no quote"}
        said = [verify.render_report({"scenario": DAY, "counts": counts, "ok": False, "failures": [failure] * count}, "findings.json",
                                     "runs/practice/citation.json") for count in (1, 2)]
        self.assertIn("Result: FAIL (1 problem)", said[0])
        self.assertIn("Result: FAIL (2 problems)", said[1])


class TheEnginesOwnSteps(unittest.TestCase):
    def test_the_market_clocks_say_1_market_and_2_markets(self):
        def run_of(count):
            markets = {"X%d" % n: SimpleNamespace(phase="pre_open", connectivity_due=True) for n in range(count)}
            return SimpleNamespace(ctx=SimpleNamespace(load_markets=lambda: markets, market_error=None))
        said = [steps.context(run_of(count))["summary"] for count in (1, 2)]
        self.assertEqual(said, ["1 market: 1 pre-open", "2 markets: 2 pre-open"])

    def test_the_checks_step_says_1_check_and_2_checks(self):
        said = []
        for count in (1, 2):
            with mock.patch.object(steps, "CHECKS", [object()] * count), mock.patch.object(steps, "run_check", lambda module, ctx: {"error": None}):
                said.append(steps.checks(SimpleNamespace(ctx=None))["summary"])
        self.assertEqual(said, ["1 check ran in code", "2 checks ran in code"])


class TheReadinessCheck(support.TempCase):
    def test_the_engine_ran_1_check_and_2_checks(self):
        said = [ready.check_engine(SimpleNamespace(evidence=lambda count=count: ({"checks": [{}] * count}, None)))[1] for count in (1, 2)]
        self.assertEqual(said, ["The engine ran the practice morning: 1 check.", "The engine ran the practice morning: 2 checks."])

    def test_the_practice_morning_has_1_file_and_2_files(self):
        folder = self.tmp / "inputs" / lab.PRACTICE
        folder.mkdir(parents=True)
        said = []
        for name in ("a.csv", "b.csv"):
            (folder / name).write_text("x\n1\n", encoding="utf-8")
            said.append(ready.check_practice(self.tmp)[1])
        self.assertEqual(said, ["The practice morning is there: 1 file.", "The practice morning is there: 2 files."])


class TheConsoleReport(unittest.TestCase):
    def test_the_totals_say_1_item_needs_attention_and_2_items_need_it(self):
        def totals_line(count):
            evidence = {"scenario": DAY, "trading_date": "2026-11-04", "markets": [], "checks": [
                {"check_id": "C1", "name": "check", "state": DISCREPANCY, "items": []}],
                "totals": {"check_states": {}, "items": count, "item_states": {}, "needs_attention": count, "needs_agent_review": 0}}
            return [line.strip() for line in report.render_console(evidence, []).splitlines() if "attention," in line]
        self.assertEqual(totals_line(1) + totals_line(2), ["1 item needs attention, 0 flagged for agent review",
                                                           "2 items need attention, 0 flagged for agent review"])


class TheValidationOfEachStep(unittest.TestCase):
    def said(self, check, **values):
        """What the validation says with one of each thing and with two."""
        return [check(**{name: value(count) for name, value in values.items()})[1] for count in (1, 2)]

    def test_each_count_takes_its_noun_in_the_singular_for_one(self):
        cases = [
            (validation.context, {"evidence": evidence_of}, "1 market, each", "2 markets, each"),
            (validation.checks, {"evidence": evidence_of}, "1 item from 1 check,", "2 items from 2 checks,"),
            (validation.classify, {"evidence": evidence_of}, "1 item, each", "2 items, each"),
            (validation.findings, {"evidence": evidence_of}, "1 flag, each", "2 flags, each"),
            (validation.investigate, {"findings_doc": lambda n: {"findings": [
                {"finding_id": "F%d" % i, "citations": [{"file": "f.csv", "line": 2}]} for i in range(n)]}}, "1 finding, and", "2 findings, and"),
            (validation.drafts, {"drafts_list": lambda n: [{"owner": "Desk"}] * n, "routing": lambda n: {"routes": {"r": {"owner": "Desk"}}}},
             "1 draft, and", "2 drafts, and"),
            (validation.approval, {"approvals": lambda n: [{"draft": "D", "by": "A", "at": "t", "sha256": "s", "decision": "approve"}] * n},
             "1 decision, each", "2 decisions, each"),
        ]
        for check, values, one, two in cases:
            with self.subTest(check.__name__):
                said = self.said(check, **values)
                self.assertTrue(said[0].startswith(one), said[0])
                self.assertTrue(said[1].startswith(two), said[1])

    def test_the_load_step_says_1_file_and_1_row(self):
        said = self.said(validation.load, run=lambda n: {"inputs": [{"file": "f%d.csv" % i, "rows": 1} for i in range(n)]},
                         dictionary=lambda n: {"files": {"f%d.csv" % i: {"columns": ["a"]} for i in range(n)}}, headers=lambda n: {})
        self.assertEqual([text.split(":")[0] for text in said], ["1 file, 1 row", "2 files, 2 rows"])

    def test_the_linking_validation_says_1_thread_and_1_joined_finding(self):
        def evidence(n):
            return {"threads": [{"thread_id": "T%d" % i, "edges_used": ["e"], "item_ids": ["a"], "sources": {"a": ["f.csv:2"]}}
                                for i in range(n)]}

        def findings_doc(n):
            return {"findings": [{"finding_id": "F%d" % i, "item_ids": ["a", "b"],
                                  "citations": [{"file": "f.csv", "line": 2}, {"file": "f.csv", "line": 3}]} for i in range(n)]}
        said = self.said(validation.correlate, evidence=evidence, findings_doc=findings_doc)
        self.assertTrue(said[0].startswith("1 thread, each member with its own sources; 1 joined finding cites"), said[0])
        self.assertTrue(said[1].startswith("2 threads, each member with its own sources; 2 joined findings cite"), said[1])

    def test_a_number_not_in_its_source_is_1_number_and_2_numbers(self):
        said = [validation.cite({"ok": False, "counts": {"citations_checked": 3, "citations_resolved": 3, "numbers_not_in_sources": count}})[1]
                for count in (1, 2)]
        self.assertEqual(said, ["3 of 3 citations held and 1 number is not in its source.",
                                "3 of 3 citations held and 2 numbers are not in their source."])


if __name__ == "__main__":
    unittest.main()
