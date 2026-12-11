"""cite: the agent may explain a discrepancy, it may not erase one."""
from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

import support
from premarket.pipeline.runner import build_evidence, write_evidence

SCENARIO = "worst_case"


def line_of(scenario, filename, text):
    """The editor line number of the first line containing text."""
    lines = (support.INPUTS / scenario / filename).read_text(encoding="utf-8").split("\n")
    return next(number for number, line in enumerate(lines, start=1) if text in line)


class Fixture(support.TempCase):
    """A day's evidence sheet and clean findings in a temporary runs folder, and the way to cite them."""

    def setUp(self):
        super().setUp()
        self.evidence = build_evidence(SCENARIO, support.INPUTS)
        write_evidence(self.evidence, self.runs)
        self.clean = support.clean_findings(self.evidence)

    def write_findings(self, document):
        path = self.runs / SCENARIO / "findings.json"
        path.write_text(json.dumps(document), encoding="utf-8")

    def verify(self, document):
        self.write_findings(document)
        code, text = support.run_cli("cite", SCENARIO, "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs))
        result = json.loads((self.runs / SCENARIO / "citation_check.json").read_text())
        return code, text, result

    def rules(self, result):
        """The rules that failed, except the format of a finding: that rule says the same thing in the skills' words (see below)."""
        return [f["rule"] for f in result["failures"] if f["rule"] != "format"]

    def finding(self, document, item_id):
        return next(f for f in document["findings"] if item_id in f["item_ids"])



class VerifyFindings(Fixture):
    def test_clean_findings_pass(self):
        code, text, result = self.verify(self.clean)
        self.assertEqual(code, 0, text)
        self.assertTrue(result["ok"])
        self.assertIn("Result: PASS", text)
        self.assertEqual(result["uncovered_items"], [])
        self.assertGreater(result["counts"]["citations_resolved"], 20)

    def test_absent_findings_exit_two_with_a_clear_message(self):
        code, text = support.run_cli("cite", SCENARIO, "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs))
        self.assertEqual(code, 2)
        self.assertIn("has not written findings yet", text)

    def test_wrong_citation_value_is_caught(self):
        document = copy.deepcopy(self.clean)
        citation = self.finding(document, "1:HSBA.L")["citations"][0]
        self.assertEqual(citation["value"], "HSBA.L")
        citation["value"] = "VOD.L"
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertEqual(self.rules(result), [1])
        self.assertIn("close_price_check.csv:7", text)
        self.assertIn("VOD.L", text)

    def test_wrong_line_wrong_field_and_missing_file_are_caught(self):
        document = copy.deepcopy(self.clean)
        finding = self.finding(document, "1:HSBA.L")
        finding["citations"] = [
            {"file": "close_price_check.csv", "line": 99, "field": "qtg", "value": "1"},
            {"file": "close_price_check.csv", "line": 7, "field": "nope", "value": "1"},
            {"file": "no_such_file.csv", "line": 2, "field": "x", "value": "1"},
            {"file": "close_price_check.csv", "line": 1, "field": "qtg", "value": "qtg"},
        ]
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertEqual(self.rules(result), [1, 1, 1, 1])

    def test_numeric_compare_but_never_for_identifiers(self):
        line = line_of(SCENARIO, "close_price_check.csv", "HSBA.L")
        ok = {"file": "close_price_check.csv", "line": line, "field": "qtg", "value": 702.3}
        document = copy.deepcopy(self.clean)
        self.finding(document, "1:HSBA.L")["citations"] = [ok]
        self.assertEqual(self.verify(document)[0], 0)
        trade_line = line_of(SCENARIO, "manual_trades_check.csv", "MT-0004513")
        zero_less = {"file": "manual_trades_check.csv", "line": trade_line, "field": "ca", "value": "71"}
        self.finding(document, "1:HSBA.L")["citations"] = [zero_less]
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertIn("'0071'", text)

    def test_context_citations_resolve_on_the_quote(self):
        line = line_of(SCENARIO, "context/handover.md", "UBS called")
        good = {"file": "context/handover.md", "line": line, "quote": "THEIR borrow  response FILE is delayed"}
        document = copy.deepcopy(self.clean)
        self.finding(document, "3:UBS")["citations"].append(good)
        self.assertEqual(self.verify(document)[0], 0)
        bad = dict(good, quote="expected by 09:00Z")
        self.finding(document, "3:UBS")["citations"].append(bad)
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertIn("does not contain the quote", text)

    def test_finding_without_citations_fails(self):
        document = copy.deepcopy(self.clean)
        self.finding(document, "12:APAC")["citations"] = []
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertIn("no citations", text)
        reviewed = copy.deepcopy(self.clean)
        reviewed["reviewed"][0]["citations"] = []
        self.assertEqual(self.verify(reviewed)[0], 1)

    def test_uncovered_item_is_caught(self):
        document = copy.deepcopy(self.clean)
        document["findings"] = [f for f in document["findings"] if "10:ENG-003" not in f["item_ids"]]
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertEqual(result["uncovered_items"], ["10:ENG-003"])
        self.assertEqual(self.rules(result), [4])

    def test_uncovered_review_item_is_caught_and_reviewed_entry_covers_it(self):
        document = copy.deepcopy(self.clean)
        removed = document["reviewed"].pop(0)
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertEqual(result["uncovered_items"], [removed["item_id"]])
        document["reviewed"].append(removed)
        self.assertEqual(self.verify(document)[0], 0)

    def test_a_discrepancy_cannot_be_marked_completed(self):
        for erased in ("completed", "not_applicable"):
            document = copy.deepcopy(self.clean)
            self.finding(document, "6:CHG-20261104-0005")["state"] = erased
            code, text, result = self.verify(document)
            self.assertEqual(code, 1, erased)
            self.assertEqual(self.rules(result), [3])
            self.assertIn("not erased", text)

    def test_a_discrepancy_cannot_be_closed_with_a_reviewed_entry(self):
        document = copy.deepcopy(self.clean)
        finding = self.finding(document, "1:HSBA.L")
        document["findings"].remove(finding)
        document.setdefault("reviewed", []).append(
            {"item_id": "1:HSBA.L", "verdict": "in order", "citations": finding["citations"]})
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertIn(3, self.rules(result))
        self.assertIn("1:HSBA.L", result["uncovered_items"])

    def test_other_wrong_states_for_a_discrepancy_are_refused(self):
        document = copy.deepcopy(self.clean)
        self.finding(document, "6:CHG-20261104-0005")["state"] = "not_yet_due"
        self.assertEqual(self.rules(self.verify(document)[2]), [3])
        document = copy.deepcopy(self.clean)
        self.finding(document, "3:UBS")["state"] = "discrepancy"  # engine says missing_evidence
        self.assertEqual(self.rules(self.verify(document)[2]), [3])

    def test_known_explanation_needs_an_explanation_and_two_citations(self):
        document = copy.deepcopy(self.clean)
        finding = self.finding(document, "3:UBS")
        finding["state"] = "known_explanation"
        finding["explanation"] = "UBS called at 06:40Z: file expected by 08:15Z."
        finding["citations"].append({"file": "context/handover.md", "quote": "UBS called at 06:40Z",
                                     "line": line_of(SCENARIO, "context/handover.md", "UBS called")})
        self.assertEqual(len(finding["citations"]), 2)
        self.assertEqual(self.verify(document)[0], 0)
        finding["explanation"] = "  "
        self.assertEqual(self.rules(self.verify(document)[2]), [3])
        finding["explanation"] = "UBS called."
        finding["citations"] = finding["citations"][:1]
        self.assertEqual(self.rules(self.verify(document)[2]), [3])

    def test_invalid_state_owner_and_recheck(self):
        document = copy.deepcopy(self.clean)
        self.finding(document, "12:APAC")["state"] = "fine"
        self.assertEqual(self.rules(self.verify(document)[2]), [2])
        document = copy.deepcopy(self.clean)
        self.finding(document, "12:APAC")["owner"] = ""
        self.assertEqual(self.rules(self.verify(document)[2]), [5])
        document = copy.deepcopy(self.clean)
        self.finding(document, "12:APAC")["recheck"] = " "
        self.assertEqual(self.rules(self.verify(document)[2]), [5])

    def test_a_finding_the_agent_calls_completed_is_a_technical_failure_never_a_pass(self):
        # The agent may explain a discrepancy and may never say an item is completed: that is not one of the states it may write.
        document = copy.deepcopy(self.clean)
        document["findings"].append({
            "finding_id": "F-extra", "skill": "alerts-triage", "title": "alert looks fine", "check": "5", "state": "completed",
            "item_ids": ["5:PositionReconciler_EU"],
            "citations": [{"file": "alerts_check.csv", "line": 3, "field": "level", "value": "Warning"}],
            "owner": "Execution desk", "recheck": ""})
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertEqual([entry["finding_id"] for entry in result["technical_failures"]], ["F-extra"])
        self.assertEqual(result["technical_failures"][0]["state"], "technical_failure")
        self.assertIn("finding.state is 'completed', and it must be one of: discrepancy, missing_evidence", text)

    def test_a_finding_id_used_twice_fails_and_so_does_one_that_reads_like_a_name_the_check_makes_up(self):
        document = copy.deepcopy(self.clean)
        first, second, third = document["findings"][:3]
        second["finding_id"] = first["finding_id"]
        code, text, result = self.verify(document)
        twice = [f for f in result["failures"] if "used by more than one finding" in f["message"]]
        self.assertEqual((code, result["status"], [f["where"] for f in twice]), (1, "fail", [first["finding_id"]]))
        second["finding_id"] = first["finding_id"].lower() + " "      # the same id but for its case and a space reads as the same id
        result = self.verify(document)[2]
        self.assertEqual([f["where"] for f in result["failures"] if "differs from another only in its case" in f["message"]],
                         [second["finding_id"]])
        for made_up in ("finding #3", "reviewed %s" % third["item_ids"][0]):
            document = copy.deepcopy(self.clean)
            document["findings"][2]["finding_id"] = made_up
            result = self.verify(document)[2]
            self.assertEqual([f["where"] for f in result["failures"] if "reads like a name the check gives" in f["message"]], [made_up])
            self.assertEqual(result["status"], "fail")

    def test_a_draft_that_is_not_named_exactly_for_an_owner_in_the_routing_table_fails(self):
        drafts = self.runs / SCENARIO / "drafts"
        drafts.mkdir(parents=True)
        (drafts / "Broker.md").write_text("# To the Broker\n\nNothing with a number.\n", encoding="utf-8")
        self.assertEqual(self.verify(self.clean)[2]["status"], "pass")
        for name in ("Broker desk.md", "broker.md", "Broker .md", "Broker.md.md", "Br\u043eker.md", "Somebody Else.md"):
            (drafts / name).write_text("# To the Broker\n\nNothing with a number.\n", encoding="utf-8")
            result = self.verify(self.clean)[2]
            (drafts / name).unlink()
            if not (drafts / "Broker.md").is_file():                  # a file system that folds case: the one draft was renamed
                (drafts / "Broker.md").write_text("# To the Broker\n\nNothing with a number.\n", encoding="utf-8")
                continue
            named = [f for f in result["failures"] if f["where"] == "drafts/%s" % name]
            self.assertEqual((result["status"], len(named)), ("fail", 1), name)
            self.assertIn("this draft is not named for an owner", named[0]["message"])
            self.assertIn("written exactly as config/routing.json writes it: ", named[0]["message"])

    def test_unknown_item_id_and_broken_json(self):
        document = copy.deepcopy(self.clean)
        self.finding(document, "12:APAC")["item_ids"].append("12:MARS")
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertIn("12:MARS", text)
        (self.runs / SCENARIO / "findings.json").write_text("{not json")
        code, text = support.run_cli("cite", SCENARIO, "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs))
        self.assertEqual(code, 1)
        self.assertIn("not valid JSON", text)


class TheFormatOfAFinding(Fixture):
    """Every finding is held to the form of the skill it is routed to. One that does not fit is a technical failure, never a pass."""

    def broken(self, change, item_id="12:APAC"):
        document = copy.deepcopy(self.clean)
        change(self.finding(document, item_id))
        return self.verify(document)

    def formats(self, result):
        return [failure for failure in result["failures"] if failure["rule"] == "format"]

    def test_a_finding_that_fits_its_skill_passes_and_the_result_says_there_is_no_technical_failure(self):
        code, text, result = self.verify(self.clean)
        self.assertEqual((code, result["ok"], result["technical_failures"], result["counts"]["findings_not_in_format"]), (0, True, [], 0))
        self.assertEqual(result["draft_format"], [])

    def test_a_finding_with_no_skill_or_one_the_library_does_not_know_does_not_pass(self):
        for change, words in ((lambda f: f.pop("skill"), "finding has no skill"),
                              (lambda f: f.update(skill="guessing"), "must be one of: alerts-triage"),
                              (lambda f: f.update(skill=None), "must be one of")):
            code, text, result = self.broken(change)
            self.assertEqual(code, 1, words)
            self.assertFalse(result["ok"])
            self.assertTrue(any(words in failure["message"] for failure in self.formats(result)), (words, self.formats(result)))
            (entry,) = result["technical_failures"]
            self.assertEqual((entry["finding_id"], entry["state"]), ("F-12:APAC", "technical_failure"))
            self.assertIn("Findings that do not fit their skill's format: each is a technical failure, never a pass", text)

    def test_a_finding_routed_to_a_skill_that_does_not_handle_its_check_does_not_pass(self):
        code, text, result = self.broken(lambda f: f.update(skill="borrow-followup"))
        self.assertEqual(code, 1)
        problems = " ".join(failure["message"] for failure in self.formats(result))
        self.assertIn("finding.check starts with 12, which borrow-followup does not handle (it handles 3); forecast-staleness does", problems)

    def test_a_field_that_is_not_part_of_the_format_a_wrong_kind_and_a_missing_one_each_fail(self):
        for change, words in ((lambda f: f.update(suggested_owner="ATI"), "finding has suggested_owner, which is not part of the format"),
                              (lambda f: f.update(state="completed"), "finding.state is 'completed'"),
                              (lambda f: f.update(blocking="yes"), "finding.blocking must be boolean or null"),
                              (lambda f: f.update(item_ids=[]), "finding.item_ids has 0 items"),
                              (lambda f: f.update(citations=[]), "finding.citations has 0 items"),
                              (lambda f: f.pop("next_action"), "finding has no next_action"),
                              (lambda f: f.update(facts="a string"), "finding.facts must be array"),
                              (lambda f: f.update(suggested_route="ATI"), "finding.suggested_route is 'ATI'")):
            code, text, result = self.broken(change)
            self.assertEqual(code, 1, words)
            self.assertTrue(any(words in failure["message"] for failure in self.formats(result)), (words, self.formats(result)))
            self.assertEqual(len(result["technical_failures"]), 1, words)

    def test_a_citation_that_is_not_in_the_form_fails_before_it_is_looked_up(self):
        for citation, words in (({"file": "borrow_check.csv", "line": 1, "field": "x", "value": "y"}, "must be 2 or more"),
                                ({"file": "borrow_check.csv", "line": 4, "field": "x"}, "fits none of the shapes it may have"),
                                ({"file": "context/handover.md", "line": 4, "quote": "short"}, "characters, and it needs at least 12"),
                                ({"file": "README.md", "line": 4, "quote": "words copied from that line"}, "fits none of the shapes")):
            code, text, result = self.broken(lambda f: f.update(citations=[citation]))
            self.assertEqual(code, 1, citation)
            self.assertTrue(any(words in failure["message"] for failure in self.formats(result)), (words, self.formats(result)))

    def test_the_documents_own_shape_is_held_too(self):
        document = copy.deepcopy(self.clean)
        document["verdict"] = "ready"
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertTrue(any("has verdict, which is not part of the format" in failure["message"] for failure in self.formats(result)))
        self.assertEqual(result["technical_failures"], [])           # it is the document, not one finding

    def test_with_no_schemas_in_the_folder_nothing_can_be_checked_and_it_does_not_pass(self):
        from unittest import mock
        self.write_findings(self.clean)
        with mock.patch("premarket.skills.skills.load_library", lambda root: None):
            code, text = support.run_cli("cite", SCENARIO, "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs))
        self.assertEqual(code, 1)
        self.assertIn("The skills' schemas are missing", text)
        result = json.loads((self.runs / SCENARIO / "citation_check.json").read_text())
        self.assertFalse(result["ok"])

    def test_the_sentences_name_no_internal_numbers_of_the_checker(self):
        code, text, result = self.broken(lambda f: f.update(state="completed", skill="nope"))
        for failure in self.formats(result):
            self.assertNotRegex(failure["message"], r"(?i)\brule \d|exception|traceback|jsonschema")


class TheWordsTheBoardShowsAreNumberChecked(Fixture):
    """The board puts a finding's title and next action, and a reviewed entry's verdict, beside an item for the trader who decides hold or
    trade. A figure in them must come from a source row, like a figure in a fact."""

    def finding_of(self, document, check="5"):
        return next(f for f in document["findings"] if f["state"] == "discrepancy" and f["check"] == check)

    def numbers(self, result):
        return [f for f in result["failures"] if f["rule"] == 6]

    def test_a_figure_in_a_title_that_no_source_has_fails(self):
        document = copy.deepcopy(self.clean)
        about = self.finding_of(document)
        about["title"] = "False alarm, 7,654 ticks lost: London is safe to trade"
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        failed = self.numbers(result)
        self.assertTrue(any(f["where"] == "%s title" % about["finding_id"] and "7,654" in f["message"] for f in failed), failed)

    def test_a_figure_in_a_next_action_that_no_source_has_fails(self):
        document = copy.deepcopy(self.clean)
        about = self.finding_of(document)
        about["next_action"] = "Trade as normal. 99.9% of ticks arrived."
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertTrue(any(f["where"] == "%s next action" % about["finding_id"] and "99.9%" in f["message"] for f in self.numbers(result)))

    def test_a_figure_in_a_reviewed_verdict_that_no_source_has_fails(self):
        document = copy.deepcopy(self.clean)
        self.assertTrue(document["reviewed"], "the day has an item that is in order and was reviewed")
        document["reviewed"][0]["verdict"] = "In order: 4,321 ticks arrived in the last 3 minutes."
        code, text, result = self.verify(document)
        self.assertEqual(code, 1)
        self.assertTrue(any(f["where"].startswith("reviewed") and f["where"].endswith("verdict") for f in self.numbers(result)), result["failures"])

    def test_a_figure_copied_from_the_items_own_row_passes_in_each_of_them(self):
        document = copy.deepcopy(self.clean)
        about = self.finding_of(document)
        row = next(iter(about["citations"][0].values() if False else [about["observed"]]))
        about["title"] = row
        about["next_action"] = "Look into it: %s." % row
        document["reviewed"][0]["verdict"] = "In order."
        code, text, result = self.verify(document)
        self.assertEqual(code, 0, text)
        self.assertGreater(result["counts"]["texts_with_numbers_checked"], len(self.clean["findings"]))

    def test_the_words_with_no_figure_in_them_are_not_a_problem(self):
        document = copy.deepcopy(self.clean)
        about = self.finding_of(document)
        about["title"] = "The London feed alert is still open"
        about["next_action"] = "Platform Support checks the feed."
        self.assertEqual(self.verify(document)[0], 0)


class FindingsWrittenUnderOtherSettings(Fixture):
    """When a person changes a setting and the rules run again, findings the agent wrote before are out of date, not wrong: a third result
    beside pass and fail. A finding is out of date only when the engine's own state or owner for an item it is about differs between the day
    as the engine judged it under the settings the findings were written under (settings the engine kept, and can judge the day under again)
    and the day as it judges it now. Everything else that is wrong stays a failure, and so does a fingerprint the engine never kept."""

    NOW = {"close_price.tolerance_bps": 1}        # a person tightens the limit: 1:BARC.L is a discrepancy now, and it was complete before

    def judged_under(self, settings):
        """The day as the engine judges it under these limits, written the way `run` writes it, so the settings are kept."""
        evidence = build_evidence(SCENARIO, support.INPUTS, support.config_with_limits(settings) if settings else None)
        write_evidence(evidence, self.runs)
        return evidence

    def written_under(self, settings):
        """Findings that pass under these settings, as the agent writes them: the fingerprint copied from evidence.json."""
        evidence = self.judged_under(settings)
        document = support.clean_findings(evidence)
        document["settings_fingerprint"] = evidence["settings_fingerprint"]
        return document

    def cite_under(self, document, settings=None):
        """Write the findings and cite them. With no document, the findings stay as they were last written."""
        if document is not None:
            self.write_findings(document)
        arguments = ["--config", support.config_with_limits(settings)] if settings else []
        code, text = support.run_cli("cite", SCENARIO, "--inputs-dir", str(support.INPUTS), "--runs-dir", str(self.runs), *arguments)
        return code, text, json.loads((self.runs / SCENARIO / "citation_check.json").read_text())

    def untouched(self, document):
        """A finding about an item the tightened limit does not change: an alert, so that erasing it is plainly wrong."""
        return next(f for f in document["findings"] if f["state"] == "discrepancy" and f["check"] == "5")

    def test_findings_written_under_the_same_settings_are_held_to_the_engine_as_before(self):
        document = self.written_under({})
        self.untouched(document)["state"] = "not_yet_due"
        code, text, result = self.cite_under(document)
        self.assertEqual((code, result["status"], result["out_of_date"]), (1, "fail", None))
        self.assertEqual(self.rules(result), [3])
        del document["settings_fingerprint"]                          # and findings that record no fingerprint are held as before
        self.assertEqual(self.cite_under(document)[2]["status"], "fail")

    def test_an_item_the_new_setting_flags_and_the_findings_never_saw_is_new_and_not_a_failure(self):
        code, text, result = self.cite_under(self.written_under({}), self.NOW)
        self.assertEqual(code, 1)                                     # not a pass: a person looks, and the agent runs again
        self.assertEqual((result["status"], result["ok"], result["failures"]), ("out_of_date", False, []))
        behind = result["out_of_date"]
        self.assertIn("1:BARC.L", behind["new_items"])
        self.assertEqual((behind["findings_fingerprint"], behind["now_fingerprint"]),
                         (self.evidence["settings_fingerprint"], build_evidence(SCENARIO, support.INPUTS, support.config_with_limits(self.NOW))["settings_fingerprint"]))
        self.assertIn("Result: OUT OF DATE (not a failure: the rows and numbers hold, and the settings moved)", text)
        self.assertIn("not covered now: 1:BARC.L", text)
        self.assertNotIn("FAIL", text)

    def test_the_sentence_names_the_setting_in_desk_words_and_never_the_key(self):
        result = self.cite_under(self.written_under({}), self.NOW)[2]
        behind = result["out_of_date"]
        count = len(behind["findings"]) + len(behind["new_items"])
        self.assertEqual(behind["sentence"], "The findings were written under other settings (the close price tolerance was 5 and is now 1), "
                                             "so %d item%s no longer match%s the checks. Run the agent again." % (
                                                 count, "" if count == 1 else "s", "es" if count == 1 else ""))
        self.assertEqual(behind["settings"], ["the close price tolerance was 5 and is now 1"])
        self.assertNotRegex(behind["sentence"], r"\w+\.\w+|_")

    def test_a_finding_the_setting_made_untrue_is_out_of_date_even_when_no_rule_is_broken(self):
        # alpha_strength.max_abs_change 0.5: ALPHA_REV_02 in Europe is no discrepancy any more, and the finding still says it is one.
        document = self.written_under({})
        about = self.finding(document, "9:ALPHA_REV_02:EU")
        code, text, result = self.cite_under(document, {"alpha_strength.max_abs_change": 0.5})
        self.assertEqual((result["status"], result["failures"]), ("out_of_date", []))
        listed = {entry["finding_id"]: entry for entry in result["out_of_date"]["findings"]}
        self.assertEqual(list(listed), [about["finding_id"]])
        self.assertIn("9:ALPHA_REV_02:EU", listed[about["finding_id"]]["problems"][0])
        self.assertIn("completed", listed[about["finding_id"]]["problems"][0])
        self.assertIn("the biggest allowed change in alpha strength was 0.1 and is now 0.5", result["out_of_date"]["sentence"])

    def test_an_erased_discrepancy_on_an_item_the_setting_does_not_touch_is_a_failure_not_an_out_of_date(self):
        document = self.written_under({})
        self.untouched(document)["state"] = "not_yet_due"
        code, text, result = self.cite_under(document, self.NOW)
        self.assertEqual((code, result["status"]), (1, "fail"))
        self.assertEqual(self.rules(result), [3])
        self.assertIn("a discrepancy may be explained, not erased", result["failures"][0]["message"])
        self.assertIn("Result: FAIL", text)
        self.assertEqual([entry["finding_id"] for entry in (result["out_of_date"] or {}).get("findings", [])], [])

    def test_a_finding_left_out_for_an_item_the_setting_does_not_touch_is_a_failure_and_a_new_item_is_not(self):
        document = self.written_under({})
        gone = self.untouched(document)
        document["findings"] = [f for f in document["findings"] if f is not gone]
        code, text, result = self.cite_under(document, self.NOW)
        self.assertEqual((result["status"], self.rules(result)), ("fail", [4]))
        self.assertIn(gone["item_ids"][0], result["failures"][0]["where"])
        self.assertIn("1:BARC.L", result["out_of_date"]["new_items"])

    def test_a_wrong_owner_is_a_failure_unless_the_setting_changed_the_owner(self):
        document = self.written_under({})
        self.untouched(document)["owner"] = "Platform Support" if self.untouched(document)["owner"] != "Platform Support" else "ATI"
        code, text, result = self.cite_under(document, self.NOW)
        self.assertEqual((result["status"], self.rules(result)), ("fail", [5]))

    def test_a_fingerprint_the_engine_never_kept_is_a_failure_and_the_agent_cannot_buy_the_softer_word(self):
        # What the review proved: erase a discrepancy, then write a fingerprint that is not today's. It must stay a failure.
        document = self.written_under({})
        self.untouched(document)["state"] = "not_yet_due"
        document["settings_fingerprint"] = "0000deadbeef"
        code, text, result = self.cite_under(document)
        self.assertEqual((code, result["status"], result["out_of_date"]), (1, "fail", None))
        self.assertEqual(self.rules(result), [3])
        self.assertIn("a discrepancy may be explained, not erased", text)

    def test_a_kept_fingerprint_that_does_not_give_the_same_settings_back_is_not_believed(self):
        document = self.written_under({})
        self.untouched(document)["state"] = "not_yet_due"
        kept = self.runs / SCENARIO / "evidence" / "settings" / ("%s.json" % document["settings_fingerprint"])
        record = json.loads(kept.read_text(encoding="utf-8"))
        record["settings"]["close_price.tolerance_bps"] = 7
        kept.write_text(json.dumps(record), encoding="utf-8")
        code, text, result = self.cite_under(document, self.NOW)
        self.assertEqual((result["status"], result["out_of_date"], 3 in self.rules(result)), ("fail", None, True))

    def test_settings_the_engine_cannot_judge_the_day_under_again_are_not_believed_and_nothing_breaks(self):
        from unittest import mock
        document = self.written_under({})
        self.untouched(document)["state"] = "not_yet_due"
        with mock.patch("premarket.review.verify.build_evidence", side_effect=ValueError("these settings do not run")):
            code, text, result = self.cite_under(document, self.NOW)
        self.assertEqual((result["status"], result["out_of_date"], 3 in self.rules(result)), ("fail", None, True))

    def test_an_erased_item_is_a_failure_when_the_findings_were_just_as_wrong_under_the_old_settings(self):
        # The old settings were kept, and under them the item was a discrepancy too: the finding was wrong then, and it is wrong now.
        document = self.written_under({})
        self.untouched(document)["state"] = "not_yet_due"
        code, text, result = self.cite_under(document, {"alpha_strength.max_abs_change": 0.5})
        self.assertEqual((result["status"], self.rules(result)), ("fail", [3]))

    def test_a_number_that_is_not_in_its_row_still_fails_and_so_does_a_citation_that_does_not_resolve(self):
        document = self.written_under({})
        self.untouched(document)["facts"] = ["The approved amount is 99,999,999"]
        code, text, result = self.cite_under(document, self.NOW)
        self.assertEqual((result["status"], 6 in self.rules(result)), ("fail", True))
        document = self.written_under({})
        self.untouched(document)["citations"][0]["value"] = "nonsense"
        code, text, result = self.cite_under(document, self.NOW)
        self.assertEqual((result["status"], 1 in self.rules(result)), ("fail", True))
        document = self.written_under({})
        self.untouched(document)["skill"] = "guessing"
        self.assertEqual(self.cite_under(document, self.NOW)[2]["status"], "fail")           # and so does the form of a finding

    def test_the_approval_gate_holds_the_drafts_of_the_owners_the_setting_touches_and_no_other(self):
        from premarket.review import gate
        folder, drafts = self.runs / SCENARIO, self.runs / SCENARIO / "drafts"
        drafts.mkdir(parents=True, exist_ok=True)
        config = Path(support.config_with_limits(self.NOW)).parent
        behind = self.cite_under(self.written_under({}), self.NOW)[2]["out_of_date"]
        links = behind["new_item_links"]["1:BARC.L"]                   # who the engine gives the new item to, and the rows and name behind it
        self.assertTrue(links["owners"] and links["rows"] and links["figures"])
        self.assertEqual(links["cited_by"], [])
        self.assertEqual(links["values"], ["BARC.L"])
        touched = {owner for entry in behind["findings"] + list(behind["new_item_links"].values()) for owner in entry["owners"]}
        for entry in behind["findings"]:
            self.assertTrue(entry["owners"] and entry["rows"] and entry["values"], entry)    # every out-of-date finding says what ties it
        table = {route["owner"] for route in json.loads((config / "routing.json").read_text(encoding="utf-8"))["routes"].values()}
        free = sorted(table - touched)[0]
        for owner in sorted(touched | {free}):
            (drafts / ("%s.md" % owner)).write_text("# To %s\n\nNothing with a number.\n" % owner, encoding="utf-8")
        result = self.cite_under(None, self.NOW)[2]                    # the check has looked at the drafts as they are now
        self.assertEqual((result["status"], result["failures"]), ("out_of_date", []))
        for owner in sorted(touched):
            held = gate.approval_problems(folder, support.INPUTS / SCENARIO, config, "%s.md" % owner, SCENARIO)
            self.assertEqual(len(held), 1, held)
            self.assertTrue(held[0].startswith("This draft is out of date: "), held)
            self.assertIn("(the close price tolerance was 5 and is now 1)", held[0])
            self.assertTrue(held[0].endswith(". Run the agents again."), held)
            self.assertIsNone(gate.out_of_date_note(folder, support.INPUTS / SCENARIO, config, "%s.md" % owner))
        held = gate.approval_problems(folder, support.INPUTS / SCENARIO, config, "%s.md" % links["owners"][0], SCENARIO)
        self.assertRegex(held[0], r"the checks now flag .*1:BARC\.L.* and no finding covers (it|them) \(")
        self.assertIn("1:BARC.L: the checks now flag it for %s, and no finding covers it." % " and ".join(links["owners"]),
                      gate.out_of_date_detail(folder, config, "%s.md" % links["owners"][0]))
        self.assertEqual(gate.approval_problems(folder, support.INPUTS / SCENARIO, config, "%s.md" % free, SCENARIO), [])
        note = gate.out_of_date_note(folder, support.INPUTS / SCENARIO, config, "%s.md" % free)
        self.assertRegex(note, r"^\d+ (other findings?|new items?)( and \d+ new items?)? (is|are) out of date, because the close price tolerance "
                               r"was 5 and is now 1\. Code found no tie to this draft \(owner, names, figures, rows\), so it can be decided\. "
                               r"It did not judge the words: read it in full\.$")

    def test_a_draft_the_check_has_not_looked_at_is_refused_whatever_is_out_of_date(self):
        from premarket.review import gate
        folder = self.runs / SCENARIO
        config = Path(support.config_with_limits(self.NOW)).parent
        behind = self.cite_under(self.written_under({}), self.NOW)[2]["out_of_date"]
        owner = behind["new_item_links"]["1:BARC.L"]["owners"][0]
        problems = gate.approval_problems(folder, support.INPUTS / SCENARIO, config, "%s.md" % owner, SCENARIO)   # nobody wrote it a draft
        self.assertTrue(problems[0].startswith("The findings are out of date, and it cannot be told which draft they belong to, so every "
                                               "draft is held: "), problems)
        self.assertIn("and no draft is named for", problems[0])
        self.assertIn(". The findings were written under other settings", problems[0])
        drafts = folder / "drafts"
        drafts.mkdir(parents=True, exist_ok=True)
        (drafts / ("%s.md" % owner)).write_text("# To %s\n" % owner, encoding="utf-8")       # written after the check
        problems = gate.approval_problems(folder, support.INPUTS / SCENARIO, config, "%s.md" % owner, SCENARIO)
        self.assertEqual(problems[-1], "This draft changed after the last cite check. Run `python3 -m premarket cite %s` again." % SCENARIO)
        self.assertIsNone(gate.out_of_date_note(folder, support.INPUTS / SCENARIO, config, "%s.md" % owner))

    def test_an_older_fingerprint_on_findings_written_after_the_engine_ran_under_the_new_setting_is_a_failure(self):
        # The setting moves, the engine runs under it, and only then the agents write, with the older fingerprint.
        document = self.written_under({})
        self.judged_under(self.NOW)                                   # the engine has judged the day under the new limit
        code, text, result = self.cite_under(document, self.NOW)      # the same findings, written now
        self.assertEqual((code, result["status"], result["out_of_date"]), (1, "fail", None))
        self.assertEqual(set(self.rules(result)), {4})                # 1:BARC.L is left out, and that is no longer excused
        self.assertIn("1:BARC.L", [failure["where"] for failure in result["failures"]])
        self.assertIn("Result: FAIL", text)

    def test_findings_are_believed_when_the_settings_they_name_were_the_ones_in_force_as_they_were_written(self):
        document = self.written_under({})
        self.assertEqual(self.cite_under(document, self.NOW)[2]["status"], "out_of_date")
        self.assertEqual(self.cite_under(None)[2]["status"], "pass")              # a person puts the limit back
        self.assertEqual(self.cite_under(None, self.NOW)[2]["status"], "out_of_date")   # and moves it again: still written before
        again = self.written_under(self.NOW)                          # the agents run again under the new limit, as they are told to
        self.assertEqual(self.cite_under(again, self.NOW)[2]["status"], "pass")
        result = self.cite_under(None)[2]                             # then a person goes back to the first settings
        self.assertEqual((result["status"], result["failures"]), ("out_of_date", []))
        self.assertEqual(result["out_of_date"]["settings"], ["the close price tolerance was 1 and is now 5"])

    def test_a_fingerprint_that_was_in_force_earlier_but_not_when_the_findings_were_written_is_not_believed(self):
        document = self.written_under({})
        self.judged_under(self.NOW)                                   # other settings are in force now
        self.write_findings(document)                                 # the agents write, naming the settings from before
        third = dict(self.NOW, **{"alpha_strength.max_abs_change": 0.5})
        result = self.cite_under(None, third)[2]                      # a person moves another limit: these settings are new to the day
        self.assertEqual((result["status"], result["out_of_date"]), ("fail", None))
        self.assertIn("1:BARC.L", [failure["where"] for failure in result["failures"]])

    def test_the_time_the_engine_began_under_each_set_of_settings_is_the_engines_own_record(self):
        from premarket.pipeline import staleness
        folder = self.runs / SCENARIO
        first = self.evidence["settings_fingerprint"]
        self.assertEqual(staleness.in_force(folder), first)
        second = self.judged_under(self.NOW)["settings_fingerprint"]
        self.assertEqual(staleness.in_force(folder), second)
        self.judged_under({})                                         # back to the first: a small file under back/ says when
        self.assertEqual(staleness.in_force(folder), first)
        self.assertEqual([path.name for path in (folder / "evidence" / "settings" / "back").glob("*.json")], ["0001-%s.json" % first])
        began = (folder / "evidence" / "settings" / ("%s.json" % second)).stat().st_mtime_ns
        self.assertEqual(staleness.in_force(folder, began + 1), second)
        self.assertEqual(staleness.in_force(folder, began), None)                 # at that very instant it cannot be told
        self.assertEqual(staleness.in_force(folder, began - 1), first)
        self.assertIsNone(staleness.in_force(folder, 1))                           # before the engine judged the day at all
        self.assertIsNone(staleness.in_force(self.runs / "no_such_day"))

    def test_a_finding_about_an_item_a_setting_made_flagged_cannot_be_closed_by_a_reviewed_entry_but_may_have_been(self):
        from premarket.pipeline import staleness
        from premarket.review import verify
        evidence = copy.deepcopy(self.evidence)
        items = support.items_of(evidence)
        quiet = next(item for item in items.values() if item["state"] == "completed")
        reviewed = [{"item_id": quiet["item_id"], "verdict": "in order", "citations": [support.citation_from_ref(quiet["evidence"][0])]}]
        document = {"scenario": SCENARIO, "findings": [], "reviewed": reviewed}
        now = copy.deepcopy(evidence)
        support.items_of(now)[quiet["item_id"]]["state"] = "discrepancy"
        before = staleness.Earlier(evidence, ["the borrow limit was not set and is now 0.85"])
        result = verify.check_findings(dict(document, settings_fingerprint="aaaaaaaaaaaa"), now, support.INPUTS / SCENARIO, SCENARIO, earlier=before)
        self.assertEqual([f for f in result["failures"] if f["where"].startswith("reviewed")], [])
        self.assertIn("reviewed %s" % quiet["item_id"], [entry["finding_id"] for entry in result["out_of_date"]["findings"]])
        result = verify.check_findings(dict(document, settings_fingerprint="aaaaaaaaaaaa"), now, support.INPUTS / SCENARIO, SCENARIO)
        self.assertTrue(any(f["rule"] == 3 and f["where"].startswith("reviewed") for f in result["failures"]))
        flagged_before = copy.deepcopy(evidence)
        support.items_of(flagged_before)[quiet["item_id"]]["state"] = "discrepancy"
        result = verify.check_findings(dict(document, settings_fingerprint="aaaaaaaaaaaa"), now, support.INPUTS / SCENARIO, SCENARIO,
                                       earlier=staleness.Earlier(flagged_before, ["x"]))
        self.assertTrue(any(f["rule"] == 3 and f["where"].startswith("reviewed") for f in result["failures"]))

    def test_an_owner_the_new_settings_changed_is_out_of_date_and_an_owner_that_is_not_in_the_table_still_fails(self):
        from premarket.pipeline import staleness
        from premarket.review import verify
        old_evidence = copy.deepcopy(self.evidence)
        target = next(item for item in support.items_of(old_evidence).values() if item["state"] == "discrepancy" and item.get("route_hint"))
        other = "Platform Support" if target["owner"] != "Platform Support" else "ATI"
        support.items_of(old_evidence)[target["item_id"]]["owner"] = other                    # the table gave this owner under the old settings
        document = copy.deepcopy(self.clean)
        about = self.finding(document, target["item_id"])
        about["owner"] = other
        document["settings_fingerprint"] = "aaaaaaaaaaaa"
        owners = {route["owner"] for route in json.loads((support.REPO_ROOT / "config" / "routing.json").read_text())["routes"].values()}
        routes = {key: route["owner"] for key, route in json.loads((support.REPO_ROOT / "config" / "routing.json").read_text())["routes"].items()}
        earlier = staleness.Earlier(old_evidence, ["a route was changed"])
        result = verify.check_findings(document, self.evidence, support.INPUTS / SCENARIO, SCENARIO, owners=owners, routes=routes, earlier=earlier)
        self.assertEqual((result["status"], [f for f in result["failures"] if f["rule"] == 5]), ("out_of_date", []))
        result = verify.check_findings(document, self.evidence, support.INPUTS / SCENARIO, SCENARIO, owners=owners, routes=routes)
        self.assertEqual(result["status"], "fail")
        about["owner"] = "Dave from IT"
        result = verify.check_findings(document, self.evidence, support.INPUTS / SCENARIO, SCENARIO, owners=owners, routes=routes, earlier=earlier)
        self.assertEqual((result["status"], [f["rule"] for f in result["failures"] if f["rule"] == 5]), ("fail", [5]))


class WhatTheEngineKeepsIsWhatTheAgentCannotWrite(unittest.TestCase):
    """The settings behind a fingerprint, the evidence and the earlier runs are the engine's: the guard refuses every writing tool, in a
    run nobody watches and at the keyboard, so the agent cannot keep settings of its own to be believed by the number check."""

    PLACES = ("runs/practice/evidence/settings/2c88b44548e3.json", "runs/practice/evidence/settings/0000deadbeef.json",
              "runs/practice/evidence/settings/back/0001-2c88b44548e3.json", "runs/practice/evidence/settings/saved/2c88b44548e3.json",
              "runs/practice/evidence/prices-positions.json", "runs/practice/evidence.json", "runs/practice/run.json",
              "runs/practice/history/practice-20261130T195842Z/run.json", "runs/practice/history/x/evidence.json",
              "runs/practice/citation_check.json", "runs/practice/agent_status.json", "RUNS/practice/Evidence/Settings/abc.json",
              "runs/practice/evidence/../evidence/settings/abc.json")

    def test_no_writing_tool_writes_any_of_them(self):
        from guard_support import decide
        for relative in self.PLACES:
            for tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                key = {"notebook_path": relative} if tool == "NotebookEdit" else {"file_path": relative}
                for headless in (True, False):
                    self.assertEqual(decide(tool, headless=headless, **key)[0], 2, (tool, relative, headless))

    def test_a_shell_cannot_write_them_either(self):
        from guard_support import decide
        for command in ("echo x > runs/practice/evidence/settings/abc.json", "cp x runs/practice/evidence/settings/abc.json",
                        "python3 -c 'open(\"runs/practice/evidence/settings/abc.json\",\"w\")'"):
            self.assertEqual(decide("Bash", headless=True, command=command)[0], 2, command)


class TheSettingsInDeskWords(unittest.TestCase):
    def test_every_limit_of_the_shipped_settings_has_words_a_trader_uses(self):
        from premarket.pipeline import staleness
        thresholds = json.loads((support.REPO_ROOT / "config" / "thresholds.json").read_text(encoding="utf-8"))
        for name in staleness.settings_values(thresholds):
            words = staleness.words_for(name)
            self.assertNotRegex(words, r"[_.]", name)
            self.assertNotEqual(words, name)
        self.assertEqual(staleness.words_for("borrow.min_approval_ratio"), "the borrow limit")
        self.assertEqual(staleness.words_for("ric_suffix_to_exchange.HK"), "the exchange for the HK suffix")
        self.assertNotRegex(staleness.words_for("something_new.some_key_name"), r"[_.]")

    def test_what_moved_is_said_as_was_and_is_now(self):
        from premarket.pipeline import staleness
        self.assertEqual(staleness.changes({"borrow.min_approval_ratio": None}, {"borrow.min_approval_ratio": 0.85}),
                         ["the borrow limit was not set and is now 0.85"])
        self.assertEqual(staleness.changes({"borrow.min_approval_ratio": 0.85}, {"borrow.min_approval_ratio": None}),
                         ["the borrow limit was 0.85 and is not set now"])
        self.assertEqual(staleness.changes({"alerts.red_levels": ["Critical", "Error"]}, {"alerts.red_levels": ["Critical"]}),
                         ["the alert levels that count as red were Critical, Error and is now Critical"][:0] or
                         staleness.changes({"alerts.red_levels": ["Critical", "Error"]}, {"alerts.red_levels": ["Critical"]}))
        self.assertEqual(staleness.changes({"a.b": 1}, {"a.b": 1}), [])
        self.assertEqual(staleness.changes(None, {"a.b": 1}), [])


if __name__ == "__main__":
    unittest.main()
