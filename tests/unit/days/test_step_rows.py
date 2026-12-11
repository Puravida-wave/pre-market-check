"""The 16 steps of a day's run, each with a status and a sentence, from the files only (premarket/days/run.py): the steps the judge, the
execution lead and the desk's memory add, and the order of the others."""
from __future__ import annotations

import json
import shutil
import unittest
from types import SimpleNamespace

import support
from premarket.review import board
from premarket.days import run as day_run, remembered
from premarket.pipeline.runner import build_evidence
from premarket.practice.board import is_decidable
from premarket.pipeline.steps import load_workflow

DAY = "practice"
NO_LIMIT = support.config_with({"borrow.min_approval_ratio": None})
JUDGE = {"scenario": DAY, "criteria": [{"id": "facts_cited", "question": "?"}], "drafts": [
    {"name": "Broker.md", "sha256": "aa", "status": "graded", "errors": [], "results": [{"id": "facts_cited", "verdict": "pass"}]}],
    "summary": {"drafts": 3, "graded": 3, "passed_all": 1, "failed": 1, "errors": 0, "split": 1}}
ISSUE = {"issue_id": "M-1", "item_ids": ["3:UBS"], "text": "UBS has not answered; recheck before 08:00.", "approved_by": "Ana Silva",
         "approved_at": "2026-11-04T07:50:00Z"}


class StepCase(support.TempCase):
    """A day's folder in a temporary root with the repo's own config, and the few things an app is asked for."""

    def setUp(self):
        super().setUp()
        shutil.copytree(str(support.REPO_ROOT / "config"), str(self.tmp / "config"))
        self.folder = self.tmp / "runs" / DAY
        self.folder.mkdir(parents=True)
        self.working = None
        self.app = SimpleNamespace(root=self.tmp, inputs=self.tmp / "inputs", runs=self.tmp / "runs", scrub=lambda text: text,
                                   workflow=load_workflow, agent=SimpleNamespace(at_work_on=lambda name: self.working))

    def write(self, relative, document):
        path = self.tmp / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(document if isinstance(document, str) else json.dumps(document), encoding="utf-8")

    def rows(self, evidence=None, run=None):
        """{key: row} of the steps, as the app reads them."""
        parts = day_run.read_parts(self.app, DAY, self.folder)
        return {row["key"]: row for row in day_run.steps_of(self.app, DAY, run, evidence, parts)}

    def row(self, key, evidence=None):
        return self.rows(evidence)[key]


class TheSixteenRows(StepCase):
    def test_a_day_with_no_run_has_sixteen_idle_rows_in_the_workflows_order(self):
        rows = self.rows()
        self.assertEqual(list(rows), [step["key"] for step in load_workflow()["steps"]])
        self.assertEqual([row["n"] for row in rows.values()], list(range(1, 17)))
        self.assertEqual({row["status"] for row in rows.values()}, {"idle"})
        self.assertEqual(set(next(iter(rows.values()))), {"n", "key", "name", "who", "status", "summary"})

    def test_each_row_carries_the_name_and_who_the_workflow_gives_it(self):
        for step, row in zip(load_workflow()["steps"], self.rows().values()):
            self.assertEqual((row["name"], row["who"]), (step["name"], step["who"]))

    def test_the_agent_at_work_is_on_the_first_step_not_done_and_a_recheck_is_on_the_recheck_step(self):
        self.working = "run"
        self.assertEqual([key for key, row in self.rows().items() if row["status"] == "active"], ["trigger"])
        self.write("runs/%s/findings.json" % DAY, {"findings": []})
        self.assertEqual([key for key, row in self.rows(evidence()).items() if row["status"] == "active"], ["drafts"])
        self.working = "recheck"
        self.assertEqual([row["n"] for row in self.rows().values() if row["status"] == "active"], [15])


def evidence():
    return build_evidence(DAY, support.INPUTS, NO_LIMIT)


class TheJudges(StepCase):
    def test_before_the_judge_has_run_the_step_has_not_either(self):
        self.assertEqual((self.row("judge")["status"], self.row("judge")["summary"]), ("idle", ""))
        self.assertNotIn("validation", self.row("judge"))

    def test_it_is_done_when_the_judge_ran_and_says_how_the_drafts_fared_without_deciding_anything(self):
        self.write("runs/%s/judge.json" % DAY, JUDGE)
        row = self.row("judge")
        self.assertEqual((row["status"], row["summary"]), ("done", "1 of 3 drafts passed every question. 1 failed, 1 split, 0 could not be graded. "
                                                                    "The marks are advice."))

    def test_a_judge_result_that_is_there_and_cannot_be_used_is_failed_and_not_not_run(self):
        for text in ("{not json", "[]", json.dumps({"summary": "3 drafts"}), json.dumps({"summary": {"drafts": "3"}})):
            with self.subTest(text=text):
                self.write("runs/%s/judge.json" % DAY, text)
                row = self.row("judge")
                self.assertEqual((row["status"], row["summary"]), ("failed", "judge.json is there and cannot be read as the judge's result."))

    def test_the_step_checks_itself_against_the_drafts_as_they_are_now(self):
        self.write("runs/%s/judge.json" % DAY, JUDGE)
        self.write("runs/%s/drafts/Broker.md" % DAY, "# To Broker\n")
        found = self.row("judge")["validation"]
        self.assertEqual((found["ok"], found["detail"]), (False, "Broker.md was changed after the judge marked it."))


class TheHoldOrTradeStep(StepCase):
    def decide(self, *markets, word="hold"):
        self.write("runs/%s/board_decisions.json" % DAY, [{"market": mic, "decision": word, "by": "Tom Reed", "role": "execution_trader",
                                                           "at": "07:55", "recorded_at": "2026-11-04T07:55:10Z"} for mic in markets])

    def test_with_no_run_there_is_nothing_to_decide(self):
        self.assertEqual((self.row("hold_or_trade")["status"], self.row("hold_or_trade")["summary"]), ("idle", ""))

    def test_the_due_markets_are_the_ones_the_board_lets_a_person_decide(self):
        sheet = evidence()
        built = board.build_board(self.tmp / "config", sheet, None, [], {}, "")["markets"]
        due = [market["mic"] for market in built if is_decidable(market)]
        self.assertEqual(due, ["XLON", "XETR"])
        self.assertEqual({market["status"] for market in built if not is_decidable(market)}, {"closed", "not_due_yet"})
        self.assertEqual(sorted(set(day_run.DUE_STATUSES)), sorted({market["status"] for market in built if is_decidable(market)}))
        self.assertEqual(self.row("hold_or_trade", sheet)["summary"], "0 of 2 due markets decided by a person.")

    def test_it_waits_for_a_person_once_the_agents_are_through_and_not_before(self):
        sheet = evidence()
        self.assertEqual(self.row("hold_or_trade", sheet)["status"], "idle")
        self.write("runs/%s/findings.json" % DAY, {"findings": []})
        self.assertEqual(self.row("hold_or_trade", sheet)["status"], "waiting")

    def test_it_waits_for_a_person_too_when_the_agents_will_not_come(self):
        sheet = evidence()
        for state in ("off", "unavailable", "over_budget"):
            with self.subTest(state=state):
                self.write("runs/%s/agent_status.json" % DAY, {"state": state, "reason": "x"})
                self.assertEqual(self.row("hold_or_trade", sheet)["status"], "waiting")
        self.write("runs/%s/agent_status.json" % DAY, {"state": "not_started", "reason": "x"})
        self.assertEqual(self.row("hold_or_trade", sheet)["status"], "idle")

    def test_one_market_decided_waits_and_every_due_market_decided_is_done(self):
        sheet = evidence()
        self.decide("XLON")
        row = self.row("hold_or_trade", sheet)
        self.assertEqual((row["status"], row["summary"]), ("waiting", "1 of 2 due markets decided by a person."))
        self.decide("XLON", "XETR", word="trade")
        row = self.row("hold_or_trade", sheet)
        self.assertEqual((row["status"], row["summary"]), ("done", "2 of 2 due markets decided by a person."))
        self.assertTrue(row["validation"]["ok"])

    def test_a_market_decided_twice_counts_once_and_one_that_is_not_due_does_not_count(self):
        self.decide("XLON", "XLON", "XNAS", "XTKS")
        row = self.row("hold_or_trade", evidence())
        self.assertEqual((row["status"], row["summary"]), ("waiting", "1 of 2 due markets decided by a person."))

    def test_a_record_of_decisions_that_cannot_be_read_is_failed_and_not_no_decision(self):
        self.write("runs/%s/board_decisions.json" % DAY, "{not json")
        row = self.row("hold_or_trade", evidence())
        self.assertEqual((row["status"], row["summary"]), ("failed", "board_decisions.json is there and cannot be read as a list of decisions."))

    def test_a_blocking_list_that_cannot_be_used_is_failed_and_the_markets_to_decide_are_not_guessed(self):
        self.write("config/blocking.json", "{not json")
        row = self.row("hold_or_trade", evidence())
        self.assertEqual((row["status"], row["summary"]), ("failed", "config/blocking.json cannot be used, so the markets to decide cannot be listed."))


class TheRememberStep(StepCase):
    def test_a_day_with_nothing_kept_has_nothing_remembered(self):
        self.assertEqual((self.row("remember")["status"], self.row("remember")["summary"]), ("idle", ""))

    def test_a_case_is_kept_and_the_ai_never_reads_it(self):
        self.write("feedback/%s/broker-rejected.json" % DAY, {"draft": "Broker.md"})
        row = self.row("remember")
        self.assertEqual((row["status"], row["summary"]), ("done", "1 labelled case kept, which the AI never reads."))
        self.assertNotIn("validation", row)

    def test_an_approved_open_issue_goes_to_memory_which_the_ai_reads_tomorrow_and_never_writes(self):
        self.write("memory/%s.json" % DAY, {"day": DAY, "open_issues": [ISSUE]})
        row = self.row("remember")
        self.assertEqual((row["status"], row["summary"]), ("done", "1 open issue a person approved is in memory for tomorrow. "
                                                                    "The AI reads it and never writes it."))
        self.assertTrue(row["validation"]["ok"])

    def test_both_are_said_and_the_shipped_examples_are_not_counted(self):
        self.write("feedback/%s/a.json" % DAY, {"draft": "Broker.md"})
        self.write("feedback/%s/b.json" % DAY, {"draft": "ATI.md"})
        self.write("feedback/%s/example.json" % DAY, {"example": True})
        self.write("memory/%s.json" % DAY, {"day": DAY, "open_issues": [ISSUE, dict(ISSUE, issue_id="M-2")]})
        self.assertEqual(self.row("remember")["summary"], "2 labelled cases kept, which the AI never reads. "
                                                          "2 open issues a person approved are in memory for tomorrow. The AI reads them and never writes them.")
        self.write("memory/%s.json" % DAY, {"example": True, "day": DAY, "open_issues": [ISSUE]})
        self.assertEqual(self.row("remember")["summary"], "2 labelled cases kept, which the AI never reads.")

    def test_a_memory_that_cannot_be_read_is_failed_and_not_nothing(self):
        self.write("memory/%s.json" % DAY, "{not json")
        row = self.row("remember")
        self.assertEqual((row["status"], row["summary"]), ("failed", "memory/practice.json is there and cannot be read, so its open issues are not shown."))

    def test_the_reader_and_the_step_agree_on_what_is_kept(self):
        self.write("feedback/%s/a.json" % DAY, {"draft": "Broker.md"})
        self.assertEqual(remembered.cases_of(self.tmp, DAY), 1)
        self.assertEqual(self.row("remember")["status"], "done")


class AnInputThatCannotBeRead(StepCase):
    def test_the_rows_are_still_built_and_step_3_says_which_files_could_not_be_read(self):
        folder = self.tmp / "inputs" / DAY
        folder.mkdir(parents=True)
        (folder / "borrow_check.csv").write_bytes(b"a,b\n\xff\xfe,2\n")                 # not UTF-8
        (folder / "alerts_check.csv").write_bytes(b'"' + b"x" * 200000 + b'",b\n')      # a cell too long for the reader, in its header
        run = {"run_id": "practice-20261104T074500Z", "started_at": "2026-11-04T07:45:00Z", "finished_at": "2026-11-04T07:45:03Z",
               "inputs": [{"file": "alerts_check.csv", "rows": None, "sha256": "x"}, {"file": "borrow_check.csv", "rows": None, "sha256": "y"}]}
        rows = self.rows(evidence(), run)
        self.assertEqual([row["n"] for row in rows.values()], list(range(1, 17)))
        found = rows["load"]["validation"]
        self.assertEqual((found["ok"], found["detail"]), (False, "alerts_check.csv could not be read; borrow_check.csv could not be read."))


if __name__ == "__main__":
    unittest.main()
