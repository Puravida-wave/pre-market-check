"""Steps 10, 12 and 13 on the command line: cite, approve, recheck."""
from __future__ import annotations

import copy
import hashlib
import json
import unittest
from pathlib import Path

import support
from premarket.pipeline.runner import build_evidence, write_evidence

SCENARIO = "worst_case"
XPAR_THREAD = ["11:XPAR", "7:XPAR", "5:XPAR_MD_Primary", "1:BNP.PA"]  # discrepancy, discrepancy, completed+review, missing


class Recheck(support.TempCase):
    def setUp(self):
        super().setUp()
        self.folder = self.copy_scenario(SCENARIO)

    def fix_nomura(self):
        line = support.line_of(self.folder, "borrow_check.csv", "Nomura")
        support.edit_cell(self.folder, "borrow_check.csv", line, "BorrowUtilisationStats.ApprovedBorrowDollars", "30000000")

    def test_one_argument_reports_what_changed_since_the_run_before(self):
        self.cli("run", SCENARIO)
        self.fix_nomura()  # new evidence arrives
        code, text = self.cli("recheck", SCENARIO)
        self.assertEqual(code, 0)
        report = (self.runs / SCENARIO / "changes.md").read_text()
        self.assertEqual(report.strip(), text.split("Written:")[0].strip())
        self.assertIn("## Resolved (open -> completed): 1", report)
        self.assertIn("`3:Nomura`: discrepancy -> completed", report)
        self.assertIn("## New (completed or absent -> open): 0", report)
        self.assertEqual(len(list((self.runs / SCENARIO / "history").iterdir())), 1)  # the earlier run was kept
        record = json.loads((self.runs / SCENARIO / "run.json").read_text())
        self.assertIn(record["run_id"], report)  # the report names both runs

    def test_the_run_on_record_is_the_new_one(self):
        self.cli("run", SCENARIO)
        before = json.loads((self.runs / SCENARIO / "run.json").read_text())["run_id"]
        self.fix_nomura()
        self.cli("recheck", SCENARIO)
        after = json.loads((self.runs / SCENARIO / "run.json").read_text())["run_id"]
        self.assertNotEqual(before, after)
        evidence = json.loads((self.runs / SCENARIO / "evidence.json").read_text())
        self.assertEqual(support.items_of(evidence)["3:Nomura"]["state"], "completed")

    def test_if_the_run_on_record_is_already_current_it_compares_it_with_the_run_before(self):
        self.cli("run", SCENARIO)
        self.fix_nomura()
        self.cli("run", SCENARIO)  # a person ran it again themselves
        history_before = sorted(p.name for p in (self.runs / SCENARIO / "history").iterdir())
        code, text = self.cli("recheck", SCENARIO)
        self.assertIn("`3:Nomura`: discrepancy -> completed", text)
        self.assertEqual(sorted(p.name for p in (self.runs / SCENARIO / "history").iterdir()), history_before)

    def test_the_new_side_is_never_read_from_the_evidence_file(self):
        self.cli("run", SCENARIO)
        self.fix_nomura()
        self.cli("run", SCENARIO)
        path = self.runs / SCENARIO / "evidence.json"
        fake = json.loads(path.read_text())
        for check in fake["checks"]:
            for item in check["items"]:
                item["state"] = "completed"
        path.write_text(json.dumps(fake))
        code, text = self.cli("recheck", SCENARIO)
        self.assertIn("`3:Nomura`: discrepancy -> completed", text)
        rewritten = json.loads(path.read_text())
        self.assertEqual(support.items_of(rewritten)["5:ENG-003"]["state"], "discrepancy")

    def test_the_first_ever_run_has_nothing_to_compare_with(self):
        code, text = self.cli("recheck", SCENARIO)
        self.assertEqual(code, 0)
        self.assertIn("no earlier run to compare with", text)
        self.assertTrue((self.runs / SCENARIO / "changes.md").is_file())

    def test_a_missing_scenario_exits_two(self):
        self.assertEqual(self.cli("recheck", "nope")[0], 2)

    def test_two_arguments_compare_two_scenarios_like_diff_did(self):
        code, text = self.real("recheck", "worst_case", "worst_case_t2")
        self.assertEqual(code, 0)
        self.assertIn("## Resolved (open -> completed): 6", text)
        self.assertIn("## New (completed or absent -> open): 2", text)
        self.assertTrue((self.runs / "worst_case_t2" / "changes_since_worst_case.md").is_file())


class Approve(support.TempCase):
    def setUp(self):
        super().setUp()
        self.drafts = self.runs / SCENARIO / "drafts"
        self.drafts.mkdir(parents=True)
        self.draft = self.drafts / "Platform Support.md"
        self.draft.write_text("To: Platform Support\nXPAR feed is down.\n", encoding="utf-8")
        support.passed_cite_check(self.runs, SCENARIO, self.inputs)   # the gate before approval is tested in test_gate.py

    def records(self):
        return json.loads((self.runs / SCENARIO / "approvals.json").read_text())

    def test_an_approval_is_recorded_with_the_hash_of_the_draft(self):
        code, text = self.cli("approve", SCENARIO, "Platform Support.md", "--by", "J Smith", "--note", "read it")
        self.assertEqual(code, 0)
        record, = self.records()
        self.assertEqual(sorted(record), ["at", "by", "decision", "draft", "edited", "note", "role", "sha256", "story_at", "text"])
        self.assertEqual((record["edited"], record["text"]), (False, None))      # the draft approved as the agent wrote it
        self.assertIsNone(record["role"])           # nobody saved "J Smith": the command line is not gated, and the name stays as typed
        self.assertEqual((record["draft"], record["decision"], record["by"], record["note"]),
                         ("Platform Support.md", "approved", "J Smith", "read it"))
        self.assertEqual(record["sha256"], hashlib.sha256(self.draft.read_bytes()).hexdigest())
        self.assertRegex(record["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertIn("Recorded", text)
        self.assertIn("Nothing was sent", text)
        self.assertIn("cannot send", text)

    def test_reject_records_a_rejection_and_decisions_accumulate(self):
        self.cli("approve", SCENARIO, "Platform Support.md", "--by", "A")
        self.draft.write_text("changed after approval\n", encoding="utf-8")
        self.cli("approve", SCENARIO, "Platform Support.md", "--by", "B", "--reject", "--note", "wrong owner")
        first, second = self.records()
        self.assertEqual((first["decision"], second["decision"]), ("approved", "rejected"))
        self.assertNotEqual(first["sha256"], second["sha256"])  # the approval keeps the draft as it was seen
        self.assertEqual(second["by"], "B")

    def test_the_draft_name_may_leave_out_dot_md(self):
        self.assertEqual(self.cli("approve", SCENARIO, "Platform Support", "--by", "A")[0], 0)
        self.assertEqual(self.records()[0]["draft"], "Platform Support.md")

    def test_a_missing_draft_exits_two_and_records_nothing(self):
        code, text = self.cli("approve", SCENARIO, "Nobody.md", "--by", "A")
        self.assertEqual(code, 2)
        self.assertIn("Draft not found", text)
        self.assertFalse((self.runs / SCENARIO / "approvals.json").exists())

    def test_a_decision_needs_a_name(self):
        code, text = self.cli("approve", SCENARIO, "Platform Support.md")  # --by is required
        self.assertEqual(code, 2)
        self.assertFalse((self.runs / SCENARIO / "approvals.json").exists())
        self.assertEqual(self.cli("approve", SCENARIO, "Platform Support.md", "--by", "  ")[0], 2)

    def test_a_path_cannot_reach_outside_the_drafts_folder(self):
        (self.runs / SCENARIO / "secret.md").write_text("x")
        self.assertEqual(self.cli("approve", SCENARIO, "../secret.md", "--by", "A")[0], 2)

    def test_there_is_no_way_to_send(self):
        import premarket.review.approve as module
        source = Path(module.__file__).read_text(encoding="utf-8")
        for word in ("smtplib", "socket", "urllib", "subprocess", "requests"):
            self.assertNotIn(word, source)


class CiteMixedStatesAndOwners(support.TempCase):
    """Step 11. A thread may cover items in different engine states. Owners come from config/routing.json."""

    def setUp(self):
        super().setUp()
        self.evidence = build_evidence(SCENARIO, support.INPUTS, support.config_with(support.ACCEPTANCE_SETTINGS))   # as `cite` judges it
        write_evidence(self.evidence, self.runs)
        self.items = support.items_of(self.evidence)
        self.clean = support.clean_findings(self.evidence)

    def cite(self, document):
        (self.runs / SCENARIO / "findings.json").write_text(json.dumps(document), encoding="utf-8")
        code, text = self.real("cite", SCENARIO)
        return code, text, json.loads((self.runs / SCENARIO / "citation_check.json").read_text())

    def thread_document(self, state, owner="Platform Support", citations=None, explanation=""):
        document = copy.deepcopy(self.clean)
        document["findings"] = [f for f in document["findings"] if not set(f["item_ids"]) <= set(XPAR_THREAD)]
        if citations is None:
            citations = [support.citation_from_ref(self.items[i]["evidence"][0]) for i in ("11:XPAR", "7:XPAR")]
        document["reviewed"] = [r for r in document["reviewed"] if r["item_id"] != "5:XPAR_MD_Primary"]
        document["findings"].append(support.complete_finding({
            "finding_id": "T1", "title": "XPAR feed down", "check": "11", "state": state, "item_ids": XPAR_THREAD,
            "citations": citations, "owner": owner, "recheck": "after the next capture", "explanation": explanation}))
        return document

    def test_the_engine_states_in_the_thread_are_mixed(self):
        self.assertEqual([self.items[i]["state"] for i in XPAR_THREAD],
                         ["discrepancy", "discrepancy", "completed", "missing_evidence"])

    def test_a_thread_finding_in_the_most_severe_state_passes(self):
        code, text, result = self.cite(self.thread_document("discrepancy"))
        self.assertEqual(code, 0, text)
        self.assertEqual(result["explained_by_agent"], [])

    def test_a_thread_finding_in_a_milder_state_is_refused(self):
        for state in ("missing_evidence", "completed", "not_yet_due"):
            code, text, result = self.cite(self.thread_document(state))
            self.assertEqual(code, 1, state)
            self.assertEqual({f["rule"] for f in result["failures"]} - {"format"}, {3}, state)         # `completed` is not a state the agent may write
            self.assertIn("most severe state among these items is discrepancy", text)

    def test_a_thread_finding_cannot_claim_a_state_worse_than_the_engine_either(self):
        code, text, result = self.cite(self.thread_document("technical_failure"))
        self.assertEqual(code, 1)

    def test_an_explanation_is_still_judged_item_by_item(self):
        rows = [support.citation_from_ref(self.items[i]["evidence"][0]) for i in ("11:XPAR", "7:XPAR", "1:BNP.PA")]
        code, text, result = self.cite(self.thread_document("known_explanation", citations=rows, explanation="PS-8841 is open."))
        self.assertEqual(code, 0, text)
        self.assertEqual([e["item_id"] for e in result["explained_by_agent"]], ["11:XPAR", "7:XPAR", "1:BNP.PA"])
        only_one = self.thread_document("known_explanation", explanation="PS-8841 is open.",
                                        citations=[rows[0], {"file": "alerts_check.csv", "line": 8, "field": "level",
                                                             "value": "Error"}])
        code, text, result = self.cite(only_one)
        self.assertEqual(code, 1)
        self.assertIn("7:XPAR is discrepancy in the engine; known_explanation needs at least one citation", text)
        self.assertIn("1:BNP.PA is missing_evidence in the engine", text)

    def test_the_owner_must_be_one_of_the_routing_table(self):
        for owner in ("Dave from IT", "platform support", "Platform Support Team", "Execution Desk"):
            code, text, result = self.cite(self.thread_document("discrepancy", owner=owner))
            self.assertEqual(code, 1, owner)
            self.assertEqual({f["rule"] for f in result["failures"]}, {5}, owner)
            self.assertIn("is not in config/routing.json", text)

    def test_the_engines_route_decides_the_owner_not_the_model(self):
        # The feed item in this thread carries the engine's own route, so that route's owner stands.
        routed = {i: (self.items[i]["route_hint"], self.items[i]["owner"]) for i in XPAR_THREAD if self.items[i]["route_hint"]}
        self.assertTrue(routed, "the thread has an item the engine routed")
        engine_owners = {owner for _, owner in routed.values()}
        for owner in engine_owners:
            self.assertEqual(self.cite(self.thread_document("discrepancy", owner=owner))[0], 0, owner)
        for owner in {"Broker", "ATI", "Platform Support", "Forecasting support", "Senior Execution", "Execution desk"} - engine_owners:
            code, text, result = self.cite(self.thread_document("discrepancy", owner=owner))
            self.assertEqual(code, 1, owner)
            self.assertEqual({f["rule"] for f in result["failures"]}, {5}, owner)
            self.assertIn("The engine chose that route, so the table's owner counts", text)
        # naming another route does not get round it
        document = self.thread_document("discrepancy", owner="Broker")
        document["findings"][-1]["route"] = "borrow_broker_side"
        self.assertEqual(self.cite(document)[0], 1)

    def unrouted(self):
        """A flagged item the engine gave no route, as (document, finding)."""
        document = copy.deepcopy(self.clean)
        finding = next(f for f in document["findings"] if not self.items[f["item_ids"][0]]["route_hint"])
        self.assertEqual(finding["owner"], "Execution desk")   # the default route
        return document, finding

    def test_an_item_the_engine_did_not_route_keeps_the_default_owner(self):
        document, finding = self.unrouted()
        code, text, result = self.cite(document)
        self.assertEqual(code, 0, text)
        self.assertEqual(result["routed_by_agent"], [])
        finding["owner"] = "Broker"                              # the model picks an owner by itself
        code, text, result = self.cite(document)
        self.assertEqual(code, 1)
        self.assertEqual({f["rule"] for f in result["failures"]}, {5})
        self.assertIn("put a route key from config/routing.json in `route`", text)

    def test_the_agent_may_choose_a_route_and_the_table_names_the_owner(self):
        document, finding = self.unrouted()
        finding.update({"owner": "Broker", "route": "borrow_broker_side"})
        code, text, result = self.cite(document)
        self.assertEqual(code, 0, text)
        self.assertEqual(result["routed_by_agent"], [{"finding_id": finding["finding_id"], "route": "borrow_broker_side",
                                                     "owner": "Broker", "item_ids": finding["item_ids"]}])
        self.assertEqual(result["counts"]["routed_by_agent"], 1)
        self.assertIn("Routes chosen by the agent", text)
        finding.update({"owner": "ATI", "route": "borrow_broker_side"})   # the route's owner is not ATI
        code, text, result = self.cite(document)
        self.assertEqual(code, 1)
        self.assertIn("belongs to 'Broker'", text)
        finding.update({"owner": "Broker", "route": "wake_the_broker"})   # not a route in the table
        code, text, result = self.cite(document)
        self.assertEqual(code, 1)
        self.assertIn("is not a key of routes", text)

    def test_an_empty_owner_is_still_refused(self):
        code, text, result = self.cite(self.thread_document("discrepancy", owner=" "))
        self.assertEqual(code, 1)
        self.assertIn("owner is empty", text)

    def test_the_report_is_called_citation_check(self):
        code, text, result = self.cite(self.clean)
        self.assertEqual(code, 0, text)
        self.assertIn("Cite check:", text)
        self.assertTrue((self.runs / SCENARIO / "citation_check.json").is_file())
        self.assertFalse((self.runs / SCENARIO / "claims_check.json").exists())


if __name__ == "__main__":
    unittest.main()
