"""Validation on every step (premarket/days/validation.py): what each step checked, whether it held, and what was seen."""
from __future__ import annotations

import json
import unittest

import support
from premarket.days import validation
from premarket.pipeline.runner import build_evidence

DICTIONARY = json.loads((support.REPO_ROOT / "config" / "dictionary.json").read_text(encoding="utf-8"))
ROUTING = json.loads((support.REPO_ROOT / "config" / "routing.json").read_text(encoding="utf-8"))
NO_LIMIT = support.config_with({"borrow.min_approval_ratio": None})


def evidence():
    return build_evidence("practice", support.INPUTS, NO_LIMIT)


def run_record():
    return {"run_id": "practice-20261104T074500Z", "started_at": "2026-11-04T07:45:00Z", "finished_at": "2026-11-04T07:45:03Z",
            "inputs": [{"file": name, "rows": 3, "sha256": "x"} for name in sorted(DICTIONARY["files"])]}


class TheCodeSteps(unittest.TestCase):
    def test_a_step_with_nothing_to_read_has_no_validation(self):
        for n in range(1, 17):
            self.assertIsNone(validation.validate(n), n)

    def test_a_step_that_is_not_in_the_pipeline_has_none_to_make_up(self):
        self.assertIsNone(validation.validate(17, evidence=evidence(), run=run_record()))
        self.assertIsNone(validation.validate(0, evidence=evidence(), run=run_record()))

    def test_the_run_record_is_saved(self):
        self.assertTrue(validation.validate(1, run=run_record())["ok"])
        broken = dict(run_record(), finished_at=None)
        found = validation.validate(1, run=broken)
        self.assertFalse(found["ok"])
        self.assertIn("no complete run record", found["detail"])

    def test_every_market_has_a_phase(self):
        sheet = evidence()
        self.assertTrue(validation.validate(2, evidence=sheet)["ok"])
        sheet["markets"][0]["phase"] = "unknown"
        found = validation.validate(2, evidence=sheet)
        self.assertEqual((found["ok"], found["detail"]), (False, "XLON has no phase, so its checks cannot say whether they are due."))

    def test_columns_and_row_counts_are_checked_against_the_dictionary(self):
        headers = validation.input_headers(support.INPUTS / "practice")
        found = validation.validate(3, run=run_record(), dictionary=DICTIONARY, headers=headers)
        self.assertEqual((found["ok"], found["check"]), (True, "Columns and row counts match the dictionary"))
        shifted = dict(headers, **{"borrow_check.csv": ["PrimeBrokerBankName"]})
        found = validation.validate(3, run=run_record(), dictionary=DICTIONARY, headers=shifted)
        self.assertEqual((found["ok"], found["detail"]), (False, "borrow_check.csv: columns BorrowUtilisationStats.ApprovedBorrowDollars and "
                                                                 "BorrowUtilisationStats.RequestedBorrowDollars are missing."))
        empty = run_record()
        empty["inputs"][0]["rows"] = 0
        self.assertIn("has no rows", validation.validate(3, run=empty, dictionary=DICTIONARY, headers=headers)["detail"])

    def test_each_check_shows_the_rows_it_read(self):
        sheet = evidence()
        self.assertTrue(validation.validate(4, evidence=sheet)["ok"])
        sheet["checks"][0]["items"][0]["evidence"] = []
        found = validation.validate(4, evidence=sheet)
        self.assertEqual((found["ok"], found["detail"]), (False, "0:XLON cite no row they read."))

    def test_every_item_has_exactly_one_state_and_says_which_rule_decided_it(self):
        sheet = evidence()
        self.assertTrue(validation.validate(5, evidence=sheet)["ok"])
        sheet["checks"][0]["items"][0]["rule"] = {}
        self.assertIn("0:XLON has no state or no rule", validation.validate(5, evidence=sheet)["detail"])
        sheet = evidence()
        sheet["checks"][0]["items"].append(dict(sheet["checks"][0]["items"][0]))
        self.assertIn("0:XLON appears twice", validation.validate(5, evidence=sheet)["detail"])

    def test_every_flag_cites_its_file_and_line(self):
        sheet = evidence()
        self.assertTrue(validation.validate(6, evidence=sheet)["ok"])
        flagged = next(item for check in sheet["checks"] for item in check["items"] if item["state"] == "discrepancy")
        flagged["evidence"] = [{"file": "x.csv", "line": None, "fields": {}}]
        self.assertFalse(validation.validate(6, evidence=sheet)["ok"])


class TheAgentAndPersonSteps(unittest.TestCase):
    def doc(self):
        return {"findings": [{"finding_id": "F-1", "item_ids": ["3:UBS"], "citations": [{"file": "borrow_check.csv", "line": 5}]}]}

    def test_the_run_has_a_time_and_cost_limit(self):
        card = json.loads((support.REPO_ROOT / "agent.json").read_text(encoding="utf-8"))
        self.assertTrue(validation.validate(7, card=card, findings_doc=self.doc())["ok"])
        card["run"].pop("max_budget_usd")
        found = validation.validate(7, card=card, findings_doc=self.doc())
        self.assertEqual((found["ok"], found["detail"]), (False, "The job card has no usable max_budget_usd, so the run's time and cost are not capped by it."))

    def test_the_chief_has_its_skills_each_with_the_form_of_its_answer(self):
        card = json.loads((support.REPO_ROOT / "agent.json").read_text(encoding="utf-8"))
        found = validation.validate(7, card=card, findings_doc=self.doc())
        self.assertEqual(found["check"], "The run has a time and cost limit, and the Chief has its skills")
        self.assertEqual(found["detail"], "The run stops at 100 turns, 30 minutes and $10 (agent.json), and the Chief has its 7 skills, each with the form of its answer.")
        from premarket.skills import skills
        library = skills.Library(chief={}, skills={}, drafter={})
        found = validation.validate(7, card=card, findings_doc=self.doc(), library=library)
        self.assertEqual(found["ok"], False)
        self.assertIn("the skill library is missing: the Chief has no schema to hold a finding to", found["detail"])

    def test_every_fact_cites_a_file_and_a_line(self):
        self.assertTrue(validation.validate(8, findings_doc=self.doc())["ok"])
        doc = self.doc()
        doc["findings"][0]["citations"] = [{"file": "borrow_check.csv"}]
        self.assertEqual(validation.validate(8, findings_doc=doc)["detail"], "F-1: a citation is missing its file or its line.")

    def test_a_link_between_findings_names_its_evidence(self):
        sheet = evidence()
        doc = {"findings": [{"finding_id": "F-T2", "item_ids": ["2:AAPL.OQ", "2b:MT-0004514"],
                             "citations": [{"file": "position_extractor.csv", "line": 5}, {"file": "manual_trades_check.csv", "line": 4}]}]}
        self.assertTrue(validation.validate(9, evidence=sheet, findings_doc=doc)["ok"])
        doc["findings"][0]["citations"] = [{"file": "position_extractor.csv", "line": 5}]
        found = validation.validate(9, evidence=sheet, findings_doc=doc)
        self.assertEqual((found["ok"], found["detail"]), (False, "finding F-T2 joins items but cites fewer rows than items."))

    def test_the_owner_comes_from_the_table(self):
        found = validation.validate(10, drafts_list=[{"owner": "ATI"}, {"owner": "Broker"}], routing=ROUTING)
        self.assertEqual((found["ok"], found["detail"]), (True, "2 drafts, and each owner is in the routing table."))
        found = validation.validate(10, drafts_list=[{"owner": "The Intern"}], routing=ROUTING)
        self.assertEqual((found["ok"], found["detail"]), (False, "The Intern is not an owner in config/routing.json."))

    def test_every_number_matches_its_source(self):
        good = {"ok": True, "counts": {"citations_checked": 12, "citations_resolved": 12, "numbers_not_in_sources": 0}}
        self.assertEqual(validation.validate(11, citation=good)["detail"], "12 of 12 citations reopened and held; no number is missing from its source.")
        bad = {"ok": False, "counts": {"citations_checked": 12, "citations_resolved": 11, "numbers_not_in_sources": 2}}
        self.assertEqual(validation.validate(11, citation=bad)["detail"], "11 of 12 citations held and 2 numbers are not in their source.")

    def test_every_decision_records_a_name_a_time_and_the_exact_text(self):
        good = [{"draft": "ATI.md", "by": "Ana Silva", "at": "2026-12-01T10:00:00Z", "sha256": "ab", "decision": "approved"}]
        self.assertTrue(validation.validate(13, approvals=good)["ok"])
        self.assertEqual(validation.validate(13, approvals=[dict(good[0], sha256="")])["detail"],
                         "ATI.md: a decision is missing its name, its time or the text it was made on.")

    def test_only_changes_go_forward_on_a_recheck(self):
        text = "## Resolved (open -> completed): 0\n## New (completed or absent -> open): 0\n## Changed state: 0\n## Unchanged open items: 3\n"
        self.assertTrue(validation.validate(15, changes=text)["ok"])
        self.assertFalse(validation.validate(15, changes="# Changes\n")["ok"])


def marked(name, **changes):
    """One draft of a judge.json: marked on both questions, on the text `name` has in the fingerprints below."""
    return dict({"name": name, "sha256": FINGERPRINTS[name], "status": "graded", "errors": [],
                 "results": [{"id": "facts_cited", "verdict": "pass"}, {"id": "clear_ask", "verdict": "fail"}]}, **changes)


FINGERPRINTS = {"Broker.md": "aa", "ATI.md": "bb"}
DRAFTS = [{"name": name, "owner": name[:-3], "sha256": digest} for name, digest in FINGERPRINTS.items()]


class TheJudgeHoldAndRememberSteps(unittest.TestCase):
    def record(self, *drafts):
        return {"criteria": [{"id": "facts_cited", "question": "?"}, {"id": "clear_ask", "question": "?"}], "drafts": list(drafts)}

    def test_every_draft_has_its_marks_on_the_text_as_it_is_now(self):
        found = validation.validate(12, judge_doc=self.record(marked("Broker.md"), marked("ATI.md")), drafts_list=DRAFTS)
        self.assertEqual((found["ok"], found["check"]), (True, "Every draft has its marks, on the text as it is now"))
        self.assertEqual(found["detail"], "2 drafts, and each has its marks or the reason it has none, on the text as it is now.")

    def test_a_failed_mark_is_a_result_and_not_a_broken_step(self):
        failed = marked("Broker.md", results=[{"id": "facts_cited", "verdict": "fail"}, {"id": "clear_ask", "verdict": "fail"}])
        self.assertTrue(validation.validate(12, judge_doc=self.record(failed, marked("ATI.md")), drafts_list=DRAFTS)["ok"])

    def test_a_draft_that_could_not_be_graded_is_fine_when_it_says_why_and_not_when_it_does_not(self):
        error = marked("ATI.md", status="error", results=[], errors=[{"run": 1, "class": "refusal", "message": "The model refused."}])
        self.assertTrue(validation.validate(12, judge_doc=self.record(marked("Broker.md"), error), drafts_list=DRAFTS)["ok"])
        found = validation.validate(12, judge_doc=self.record(marked("Broker.md"), dict(error, errors=[])), drafts_list=DRAFTS)
        self.assertEqual((found["ok"], found["detail"]), (False, "ATI.md has no marks and no reason."))

    def test_a_draft_with_no_mark_for_a_question_is_named_with_the_question(self):
        thin = marked("Broker.md", results=[{"id": "facts_cited", "verdict": "pass"}])
        found = validation.validate(12, judge_doc=self.record(thin, marked("ATI.md")), drafts_list=DRAFTS)
        self.assertEqual((found["ok"], found["detail"]), (False, "Broker.md has no mark for clear_ask."))

    def test_a_draft_changed_removed_or_added_after_the_judge_ran_is_named(self):
        record = self.record(marked("Broker.md"), marked("ATI.md"))
        changed = [dict(DRAFTS[0], sha256="cc"), DRAFTS[1]]
        found = validation.validate(12, judge_doc=record, drafts_list=changed)
        self.assertEqual((found["ok"], found["detail"]), (False, "Broker.md was changed after the judge marked it."))
        found = validation.validate(12, judge_doc=record, drafts_list=DRAFTS[:1])
        self.assertEqual((found["ok"], found["detail"]), (False, "ATI.md is no longer a draft, so its marks are of nothing."))
        found = validation.validate(12, judge_doc=self.record(marked("Broker.md")), drafts_list=DRAFTS)
        self.assertEqual((found["ok"], found["detail"]), (False, "ATI.md has not been marked."))

    def test_every_hold_or_trade_names_the_market_the_word_a_person_and_a_time(self):
        good = [{"market": "XLON", "decision": "hold", "by": "Tom Reed", "role": "execution_trader", "at": "07:55", "recorded_at": "2026-11-04T07:55:10Z"}]
        found = validation.validate(14, decisions=good)
        self.assertEqual((found["ok"], found["detail"]), (True, "1 decision, each with a market, hold or trade, a name and a time."))
        self.assertEqual(found["check"], "Every decision names the market, hold or trade, a person and a time")
        self.assertTrue(validation.validate(14, decisions=[dict(good[0], at="")])["ok"])           # the real time is on record
        for broken in (dict(good[0], market=""), dict(good[0], decision="sell"), dict(good[0], by=""), dict(good[0], at="", recorded_at="")):
            found = validation.validate(14, decisions=[broken])
            self.assertEqual((found["ok"], found["detail"]), (False, "%s: a decision is missing its market, its word, its name or its time." % (
                broken["market"] or "?")), broken)

    def test_every_open_issue_names_who_approved_it_and_when(self):
        good = [{"issue_id": "M-1", "text": "UBS has not answered.", "approved_by": "Ana Silva", "approved_at": "2026-11-04T07:50:00Z"}]
        found = validation.validate(16, issues=good)
        self.assertEqual((found["ok"], found["detail"]), (True, "1 open issue, each with its text and the name and time of the person who approved it."))
        self.assertEqual(found["check"], "Every open issue names who approved it, and when")
        for field in ("text", "approved_by", "approved_at"):
            found = validation.validate(16, issues=[dict(good[0], **{field: ""})])
            self.assertEqual((found["ok"], found["detail"]), (False, "M-1: an open issue is missing its text, its approver or the time it was approved."))


class TheHeadersOfTheInputs(support.TempCase):
    TOO_LONG = b'"' + b"x" * 200000 + b'",b\n'

    def folder(self, **files):
        folder = self.tmp / "day"
        folder.mkdir()
        for name, data in files.items():
            (folder / (name + ".csv")).write_bytes(data)
        return folder

    def test_a_file_that_cannot_be_read_has_no_header_and_the_files_beside_it_keep_theirs(self):
        folder = self.folder(a=b"id,qty\nA,1\n", not_utf8=b"id,\xff\xfe\n", too_long=self.TOO_LONG, d=b"name\nx\n")
        self.assertEqual(validation.input_headers(folder), {"a.csv": ["id", "qty"], "d.csv": ["name"]})

    def test_the_header_is_the_first_record_with_cells_as_the_engine_reads_it(self):
        folder = self.folder(x=b"\n id , qty \nA,1\n", bom=b"\xef\xbb\xbfid,qty\n", empty=b"", blank=b"\n\n")
        self.assertEqual(validation.input_headers(folder), {"x.csv": ["id", "qty"], "bom.csv": ["id", "qty"], "empty.csv": [], "blank.csv": []})

    def test_no_folder_has_no_headers(self):
        self.assertEqual(validation.input_headers(self.tmp / "no_such_day"), {})

    def test_step_3_says_a_file_that_could_not_be_read_could_not_be_read(self):
        folder = self.folder(not_utf8=b"id,\xff\xfe\n", too_long=self.TOO_LONG)
        run = dict(run_record(), inputs=[{"file": "not_utf8.csv", "rows": None, "sha256": "x"}, {"file": "too_long.csv", "rows": None, "sha256": "y"}])
        found = validation.validate(3, run=run, dictionary=DICTIONARY, headers=validation.input_headers(folder))
        self.assertEqual((found["ok"], found["detail"]), (False, "not_utf8.csv could not be read; too_long.csv could not be read."))


if __name__ == "__main__":
    unittest.main()
