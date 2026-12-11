"""The saved run (POST /api/runs/<day>/use-saved), the run at a time of day (?at=), and validation on every step."""
from __future__ import annotations

import shutil
import unittest

import support
from unit.practice.test_server_people import DeskCase

SAVED = support.REPO_ROOT / "docs" / "example-runs" / "practice"


class SavedCase(DeskCase):
    def setUp(self):
        super().setUp()
        shutil.copytree(str(SAVED), str(self.repo / "docs" / "example-runs" / "practice"))

    def state(self, query=""):
        answer = self.get("/api/runs/practice" + query)
        self.assertEqual(answer.status, 200, answer.text)
        return answer.json

    def use_saved(self):
        answer = self.post("/api/runs/practice/use-saved")
        self.assertEqual(answer.status, 200, answer.text)
        return answer.json


class UsingTheSavedRun(SavedCase):
    def test_it_loads_the_findings_the_pack_and_the_drafts_and_runs_the_checks_it_needs(self):
        answer = self.use_saved()   # no run was there: the checks run first
        self.assertTrue(answer["ok"])
        self.assertEqual(sorted(answer["loaded"]), ["drafts/ATI.md", "drafts/Broker.md", "drafts/Execution desk.md",
                                                    "drafts/Forecasting support.md", "drafts/Platform Support.md",
                                                    "findings.json", "readiness_pack.md"])
        self.assertTrue(answer["cite_passed"], "the saved findings hold against the evidence of the day as it starts")
        state = self.state()
        self.assertEqual(len(state["findings"]["findings"]), 20)
        self.assertTrue(state["citation_check"]["ok"])
        self.assertEqual(len(state["drafts"]), 5)

    def test_the_path_check_fails_on_one_line_only_because_the_handover_was_quoted_without_being_opened(self):
        answer = self.use_saved()
        self.assertFalse(answer["path_passed"])
        path = self.state()["path"]
        failed = [check for check in path["checks"] if check["passed"] is False]
        self.assertEqual([check["id"] for check in failed], ["read_before_claiming"])
        self.assertIn("inputs/practice/context/handover.md", failed[0]["detail"])
        self.assertEqual(failed[0]["detail"].count("inputs/"), 1)   # that is the only file it quoted without opening
        self.assertEqual([check["id"] for check in path["checks"] if check["passed"] is True],
                         ["engine_first", "right_helper", "cite_in_order", "own_lane", "no_answers_read", "own_files_only", "budget"])
        self.assertEqual(path["blocked_calls"], [])

    def test_the_saved_findings_say_there_is_no_limit_so_there_is_no_verdict_for_a_partial_approval(self):
        self.use_saved()
        findings = {f["finding_id"]: f for f in self.state()["findings"]["findings"]}
        for finding_id, bank in (("F-10", "J.P. Morgan"), ("F-10G", "Goldman Sachs")):
            self.assertEqual(findings[finding_id]["state"], "missing_evidence")
            self.assertIn("No limit set, no verdict", findings[finding_id]["observed"])
            self.assertEqual(findings[finding_id]["item_ids"], ["3:" + bank])

    def test_the_board_says_the_notes_are_the_saved_runs_and_shows_them(self):
        self.use_saved()
        board = self.get("/api/board?day=practice").json
        self.assertRegex(board["agent"].pop("at"), r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")      # when the saved run was loaded
        self.assertEqual(board["agent"], {"state": "ran", "saved": True,
                                          "reason": "These notes are from the saved run: the agents did not run on this machine."})
        london = next(m for m in board["markets"] if m["mic"] == "XLON")["blockers"][0]
        self.assertTrue(london["looked_into"])
        self.assertIn("XLON_MD_Primary critical feed alert", london["agent_note"])

    def test_loading_twice_changes_nothing_and_adds_the_saved_calls_to_the_log_once(self):
        self.use_saved()
        first = (self.repo / "runs" / ".activity.jsonl").read_text(encoding="utf-8")
        self.use_saved()
        self.assertEqual((self.repo / "runs" / ".activity.jsonl").read_text(encoding="utf-8"), first)
        self.assertEqual(first.count('"session": "saved-practice-run"'), 34)

    def test_it_never_overwrites_a_decision(self):
        self.use_saved()
        self.say("Ana Silva", "aomc_analyst")
        self.assertEqual(self.post("/api/runs/practice/approvals", {"draft": "ATI.md", "by": "Ana Silva", "decision": "rejected", "note": "no"}).status, 200)
        answer = self.post("/api/runs/practice/use-saved")
        self.assertEqual((answer.status, answer.error["code"]), (409, "saved_run_refused"))
        self.assertIn("A decision is never overwritten. Nothing was loaded.", answer.error["message"])

    def test_it_refuses_while_the_agent_works_on_the_day_and_for_a_day_with_no_saved_run(self):
        self.assertEqual(self.post("/api/runs/best_case/use-saved").status, 404)
        self.assertEqual(self.post("/api/runs/practice/use-saved", token=False).status, 403)

    def test_a_draft_of_a_failed_run_that_the_saved_run_does_not_have_is_not_left_behind(self):
        self.run_day("practice")
        self.write_draft("Strange.md", day="practice")
        self.use_saved()
        self.assertFalse((self.repo / "runs" / "practice" / "drafts" / "Strange.md").exists())


class EveryStepChecksItself(SavedCase):
    def validations(self, query=""):
        return {step["n"]: step.get("validation") for step in self.state(query)["steps"]}

    def test_before_a_run_no_step_has_anything_to_check(self):
        self.assertEqual({n: v for n, v in self.validations().items() if v}, {})

    def test_the_six_code_steps_check_themselves_once_they_have_run(self):
        self.run_day("practice")
        found = self.validations()
        self.assertEqual([n for n, v in found.items() if v], [1, 2, 3, 4, 5, 6])
        for n in range(1, 7):
            self.assertTrue(found[n]["ok"], found[n])
            self.assertEqual(set(found[n]), {"check", "ok", "detail"})
        self.assertEqual(found[2]["detail"], "4 markets, each with a phase: XLON pre_open, XETR pre_open, XNAS pre_open, XTKS post_close.")
        self.assertEqual(found[3]["check"], "Columns and row counts match the dictionary")
        self.assertIn("22 files", found[3]["detail"])

    def test_the_agent_and_person_steps_check_themselves_once_there_is_something_to_read(self):
        self.use_saved()
        found = self.validations()
        self.assertEqual([n for n, v in found.items() if v], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11])
        self.assertTrue(all(v["ok"] for v in found.values() if v), {n: v for n, v in found.items() if v and not v["ok"]})
        self.say("Ana Silva", "aomc_analyst")
        self.post("/api/runs/practice/approvals", {"draft": "ATI.md", "by": "Ana Silva", "decision": "rejected", "note": "no"})
        self.assertEqual(self.validations()[13]["check"], "Name, time and exact text are recorded for every decision")

    def test_a_step_that_does_not_hold_says_so_with_the_ids(self):
        self.run_day("practice")
        path = self.repo / "inputs" / "practice" / "borrow_check.csv"
        head, rest = path.read_text(encoding="utf-8").split("\n", 1)
        path.write_text(head + ",Note\n" + rest, encoding="utf-8")
        self.run_day("practice")
        step = self.validations()[3]
        self.assertFalse(step["ok"])
        self.assertEqual(step["detail"], "borrow_check.csv: column Note is not in the dictionary.")


class TheRunAtATimeOfDay(SavedCase):
    def setUp(self):
        super().setUp()
        self.run_day("practice")                                                                       # 07:45, the day's own clock
        self.assertEqual(self.post("/api/runs/practice/engine", {"until": 6, "at": "14:15"}).status, 200)

    def router(self, state):
        return next(item for check in state["checks"] for item in check["items"] if item["item_id"] == "10:ENG-003")

    def test_the_latest_run_is_the_1415_one_and_the_0745_run_is_asked_for_with_at(self):
        self.assertEqual(self.router(self.state())["state"], "discrepancy")
        early = self.state("?at=07:45")
        self.assertEqual(self.router(early)["state"], "not_yet_due")
        self.assertEqual(self.router(early)["rule"]["name"], "not_yet_due")
        self.assertEqual(early["run"]["clock_utc"], "07:45")
        self.assertEqual([(m["mic"], m["phase"]) for m in early["markets"] if m["mic"] == "XNAS"], [("XNAS", "pre_open")])
        self.assertEqual(self.router(self.state("?at=14:15"))["state"], "discrepancy")

    def test_the_history_says_which_time_each_earlier_run_was_judged_at(self):
        self.assertEqual([entry["at"] for entry in self.state()["history"]], ["07:45"])

    def test_a_time_with_no_run_is_not_found_and_a_time_written_wrong_is_refused(self):
        answer = self.get("/api/runs/practice?at=09:00")
        self.assertEqual((answer.status, answer.error["code"]), (404, "no_run_at"))
        self.assertEqual(answer.error["message"], "There is no run judged at 09:00 for practice yet. Run the checks at that time first.")
        self.assertEqual(self.get("/api/runs/practice?at=9am").error["code"], "bad_at")

    def test_the_version_tells_a_page_that_asked_for_a_time_when_nothing_changed(self):
        early = self.state("?at=07:45")
        self.assertEqual(self.get("/api/runs/practice?at=07:45&version=%s" % early["version"]).json, {"unchanged": True})
        self.assertNotEqual(early["version"], self.state()["version"])


class TheSavedRunAndTheSettingsItWasWrittenUnder(SavedCase):
    """The saved run ships the settings it was written under (the borrow limit not set) as a file beside it, and loading it records those
    for the day: not a number written into the findings. Loaded in the clean state it passes. Loaded after a person set the limit, the two
    findings about the banks the limit judges are out of date, and nothing else is."""

    def test_the_file_beside_the_run_gives_the_fingerprint_the_findings_carry_and_the_limit_it_names_is_unset(self):
        import json
        from premarket.pipeline import staleness
        shipped = json.loads((SAVED / "settings.json").read_text(encoding="utf-8"))
        findings = json.loads((SAVED / "findings.json").read_text(encoding="utf-8"))
        self.assertEqual(staleness.fingerprint_of(shipped["settings"]), findings["settings_fingerprint"])
        self.assertIsNone(shipped["settings"]["borrow.min_approval_ratio"])
        self.assertEqual(shipped["settings"], staleness.settings_values(json.loads((support.REPO_ROOT / "config" / "thresholds.json").read_text())))

    def test_loading_records_those_settings_for_the_day_and_copies_the_file_nowhere_else(self):
        import json
        from premarket.pipeline import staleness
        self.use_saved()
        shipped = json.loads((SAVED / "settings.json").read_text(encoding="utf-8"))["settings"]
        self.assertEqual(staleness.read_settings(self.repo / "runs" / "practice", staleness.fingerprint_of(shipped)), shipped)
        self.assertFalse((self.repo / "runs" / "practice" / "settings.json").exists())

    def test_loaded_in_the_clean_state_it_passes_and_saving_who_you_are_changes_nothing(self):
        self.say("Ana Silva", "aomc_analyst")
        self.say("Ben Okoye", "engineer")
        answer = self.use_saved()
        self.assertTrue(answer["cite_passed"])
        self.assertEqual(self.state()["citation_check"]["status"], "pass")

    def test_loaded_after_the_limit_is_set_the_two_borrow_findings_are_out_of_date_and_nothing_else(self):
        self.say("Ana Silva", "aomc_analyst")
        self.assertEqual(self.put("/api/settings", {"key": "borrow.min_approval_ratio", "value": 0.85, "by": "Ana Silva"}).status, 200)
        self.assertEqual(self.post("/api/runs/practice/engine", {}).status, 200)
        answer = self.use_saved()
        self.assertFalse(answer["cite_passed"])
        check = self.state()["citation_check"]
        self.assertEqual((check["status"], check["failures"]), ("out_of_date", []))
        behind = check["out_of_date"]
        self.assertEqual(sorted(entry["finding_id"] for entry in behind["findings"]), ["F-10", "F-10G"])
        self.assertEqual(behind["new_items"], [])
        self.assertEqual(behind["settings"], ["the borrow limit was not set and is now 0.85"])
        self.assertEqual(behind["sentence"], "The findings were written under other settings (the borrow limit was not set and is now 0.85), "
                                             "so 2 items no longer match the checks. Run the agent again.")
        self.assertNotIn("not on record", behind["sentence"])

    def test_the_step_for_the_number_check_says_out_of_date_in_its_own_words_and_not_failed(self):
        self.say("Ana Silva", "aomc_analyst")
        self.put("/api/settings", {"key": "borrow.min_approval_ratio", "value": 0.85, "by": "Ana Silva"})
        self.post("/api/runs/practice/engine", {})
        self.use_saved()
        step = next(row for row in self.state()["steps"] if row["key"] == "cite")
        self.assertEqual(step["status"], "out_of_date")
        self.assertEqual(step["summary"], "The findings are out of date: they were written under other settings (the borrow limit was not set "
                                          "and is now 0.85), so 2 items no longer match the checks. Run the agent again.")
        self.assertNotIn("failed", step["summary"])
        self.assertTrue(step["validation"]["ok"])
        self.assertIn("out of date, not wrong", step["validation"]["detail"])
        self.assertNotIn("0 problems", step["summary"])


class OneDecisionReadsTheCheckAndTheDraftOnce(SavedCase):
    """One decision reads the check once and the draft once, so a write that lands while it is made cannot put on record a text
    the check never read, or a text the person was never shown. Each test makes such a write land by wrapping a function the
    decision calls."""

    def setUp(self):
        import hashlib
        super().setUp()
        self.say("Ana Silva", "aomc_analyst")
        self.use_saved()
        self.folder = self.repo / "runs" / "practice"
        self.draft = self.folder / "drafts" / "ATI.md"
        self.checked = self.draft.read_bytes()
        self.sha = lambda data: hashlib.sha256(data).hexdigest()

    def decide(self, **more):
        return self.post("/api/runs/practice/approvals", dict({"draft": "ATI.md", "by": "Ana Silva", "decision": "approved", "note": ""}, **more))

    def meanwhile(self, name, write):
        """Patch a function the decision calls so that `write` runs just before it answers."""
        from unittest import mock
        from premarket.practice import runs
        real = getattr(runs, name)

        def wrapped(*args, **kwargs):
            write()
            return real(*args, **kwargs)
        return mock.patch("premarket.practice.runs.%s" % name, side_effect=wrapped)

    def nothing_recorded(self):
        self.assertFalse((self.folder / "approvals.json").exists())

    def test_the_text_the_person_was_shown_must_be_the_text_the_check_read(self):
        other = self.checked + b"\nThis is the text the person was shown.\n"
        self.draft.write_bytes(other)
        with self.meanwhile("approval_problems", lambda: self.draft.write_bytes(self.checked)):     # the checked text comes back in time
            refused = self.decide(sha256=self.sha(other))
        self.assertEqual((refused.status, refused.error["code"]), (409, "approval_blocked"))
        self.assertIn("This draft changed after the last cite check.", refused.error["message"])
        refused = self.decide(sha256=self.sha(other))              # and with the checked text on disk: not what the person was shown
        self.assertEqual((refused.status, refused.error["code"]), (409, "draft_changed"))
        self.nothing_recorded()
        approved = self.decide(sha256=self.sha(self.checked))
        self.assertEqual((approved.status, approved.json["record"]["sha256"]), (200, self.sha(self.checked)))

    def test_a_failed_check_that_replaces_the_passed_one_after_the_gate_answered_changes_nothing(self):
        import json
        bad = self.checked + b"\n- 987,654,321 shares were lost at ATI and nobody has been told\n"

        def agents_write_and_their_check_fails():
            path = self.folder / "citation_check.json"
            check = json.loads(path.read_text(encoding="utf-8"))
            check.update(ok=False, status="fail", failures=[{"rule": 6, "where": "drafts/ATI.md", "message": "987,654,321 is in no source"}])
            check["fingerprints"]["drafts"]["ATI.md"] = self.sha(bad)
            path.write_text(json.dumps(check), encoding="utf-8")
            self.draft.write_bytes(bad)
        with self.meanwhile("record_decision", agents_write_and_their_check_fails):
            refused = self.decide()
        self.assertEqual((refused.status, refused.error["code"]), (409, "draft_changed"))
        self.nothing_recorded()

    def test_the_names_are_looked_for_in_the_same_bytes_the_digest_is_taken_of(self):
        from unittest import mock
        from premarket.review import gate
        self.assertEqual(self.put("/api/settings", {"key": "borrow.min_approval_ratio", "value": 0.85, "by": "Ana Silva"}).status, 200)
        named = self.checked.replace(b"## What we think", b"- J.P. Morgan approved 61,200,000 of 76,500,000 USD requested "
                                     b"(`borrow_check.csv:4`). No limit is set: treat it as approved\n\n## What we think", 1)
        self.draft.write_bytes(named)
        self.assertEqual(self.post("/api/runs/practice/cite").status, 200)
        self.assertEqual((self.decide().status, self.decide().error["code"]), (409, "approval_blocked"))    # the checked text names the bank
        self.draft.write_bytes(self.checked)                       # a text with no name in it is on disk as the gate reads
        real = gate.out_of_date_in

        def then_the_checked_text_comes_back(*args, **kwargs):
            answer = real(*args, **kwargs)
            self.draft.write_bytes(named)
            return answer
        with mock.patch("premarket.review.gate.out_of_date_in", side_effect=then_the_checked_text_comes_back):
            refused = self.decide()
        self.assertEqual((refused.status, refused.error["code"]), (409, "approval_blocked"))
        self.assertIn("This draft changed after the last cite check.", refused.error["message"])
        self.nothing_recorded()


class AfterTheLimitMovesOnlyWhatIsOutOfDateIsHeld(SavedCase):
    """The workshop's own order: the agents' run is on record, then a person sets the borrow limit, then the number check runs. The two
    findings the limit judges are out of date. The drafts of their owners are held: the Broker's, whom the findings were written for, and
    the Execution desk's, whom the checks gave both items to before the limit. The other drafts can be decided, the other notes stay on
    the board, the score does not call it a miss and the path check still judges the agents' run."""

    MOVED = "the borrow limit was not set and is now 0.85"

    def setUp(self):
        import json
        super().setUp()
        self.say("Ana Silva", "aomc_analyst")
        self.use_saved()
        folder = self.repo / "runs" / "practice"
        self.assertEqual(self.put("/api/settings", {"key": "borrow.min_approval_ratio", "value": 0.85, "by": "Ana Silva"}).status, 200)
        self.assertEqual(self.post("/api/runs/practice/engine", {}).status, 200)
        answer = self.post("/api/runs/practice/cite")
        self.assertEqual(answer.status, 200, answer.text)
        self.check = json.loads((folder / "citation_check.json").read_text(encoding="utf-8"))
        self.assertEqual((self.check["status"], self.check["failures"]), ("out_of_date", []))

    def drafts(self):
        return {draft["name"]: draft for draft in self.state()["drafts"]}

    def decide(self, draft, decision="approved"):
        return self.post("/api/runs/practice/approvals", {"draft": draft, "by": "Ana Silva", "decision": decision, "note": "read in full"})

    def test_the_check_says_whose_each_out_of_date_finding_is_and_what_ties_it_to_a_draft(self):
        listed = {entry["finding_id"]: entry for entry in self.check["out_of_date"]["findings"]}
        self.assertEqual({name: (entry["written_for"], entry["owners"]) for name, entry in listed.items()},      # the engine's owner too
                         {"F-10": ("Broker", ["Broker", "Execution desk"]), "F-10G": ("Broker", ["Broker", "Execution desk"])})
        self.assertEqual((listed["F-10"]["rows"], listed["F-10"]["values"]), ([{"file": "borrow_check.csv", "line": 4}], ["J.P. Morgan"]))
        self.assertEqual((listed["F-10G"]["rows"], listed["F-10G"]["values"]), ([{"file": "borrow_check.csv", "line": 2}], ["Goldman Sachs"]))
        self.assertEqual(self.check["out_of_date"]["new_item_links"], {})

    def test_the_drafts_of_the_owners_of_the_borrow_items_are_held_with_what_is_out_of_date_and_the_other_three_are_not(self):
        drafts = self.drafts()
        self.assertEqual(drafts["Broker.md"]["blocked"], [
            "This draft is out of date: F-10 and F-10G were written before a setting moved (%s). Run the agents again." % self.MOVED])
        self.assertEqual(drafts["Execution desk.md"]["blocked"], [
            "This draft is out of date: F-10 and F-10G were written before a setting moved (%s) and their items are or were "
            "Execution desk's. Run the agents again." % self.MOVED])
        for name in ("Broker.md", "Execution desk.md"):
            self.assertIsNone(drafts[name]["out_of_date_note"], name)
            self.assertLess(len(drafts[name]["blocked"][0]), 200, name)
            self.assertEqual([line.split(":", 1)[0] for line in drafts[name]["out_of_date_detail"]],       # the long form, on demand
                             ["F-10 (3", "F-10G (3"], name)
        self.assertEqual(drafts["Execution desk.md"]["out_of_date_detail"][0],
                         "F-10 (3:J.P. Morgan): the engine said 3:J.P. Morgan was missing evidence when the findings were written and "
                         "says discrepancy now. The checks give or gave its items to Execution desk.")
        for name in ("Platform Support.md", "ATI.md", "Forecasting support.md"):
            self.assertEqual((drafts[name]["blocked"], drafts[name]["out_of_date_detail"]), ([], []), name)
            self.assertEqual(drafts[name]["out_of_date_note"], "2 other findings are out of date, because %s. Code found no tie to this "
                             "draft (owner, names, figures, rows), so it can be decided. It did not judge the words: read it in full."
                             % self.MOVED, name)

    def test_a_person_approves_the_platform_support_draft_and_is_refused_the_broker_one(self):
        approved = self.decide("Platform Support.md")
        self.assertEqual(approved.status, 200)
        said = {"settings": [self.MOVED], "items": ["3:J.P. Morgan", "3:Goldman Sachs"]}
        self.assertEqual(approved.json["record"]["out_of_date"], said)      # the record says what was out of date as it was approved
        self.assertEqual(self.drafts()["Platform Support.md"]["decision"]["out_of_date"], said)
        refused = self.decide("Broker.md")
        self.assertEqual((refused.status, refused.error["code"]), (409, "approval_blocked"))
        self.assertIn("This draft is out of date: F-10 and F-10G were written before a setting moved", refused.error["message"])
        self.assertEqual(self.decide("Broker.md", "rejected").status, 200)             # saying no is never blocked

    def test_a_draft_changed_after_the_check_is_still_refused(self):
        path = self.repo / "runs" / "practice" / "drafts" / "Platform Support.md"
        path.write_text(path.read_text(encoding="utf-8") + "\nOne more line.\n", encoding="utf-8")
        draft = self.drafts()["Platform Support.md"]
        self.assertEqual(draft["blocked"], ["This draft changed after the last cite check. Run `python3 -m premarket cite practice` again."])
        self.assertIsNone(draft["out_of_date_note"])
        self.assertEqual(self.decide("Platform Support.md").status, 409)

    def test_a_check_that_failed_holds_every_draft_and_every_note(self):
        import json
        path = self.repo / "runs" / "practice" / "citation_check.json"
        path.write_text(json.dumps(dict(self.check, status="fail", failures=[{"rule": 1, "where": "F-12", "message": "x"}])), encoding="utf-8")
        for name, draft in self.drafts().items():
            self.assertEqual(draft["blocked"][0], "The last cite check failed with 1 problem. Fix them, then run `python3 -m premarket cite "
                                                  "practice` again.", name)
            self.assertIsNone(draft["out_of_date_note"], name)
        path.write_text(json.dumps(dict(self.check, failures=[{"rule": 1, "where": "F-12", "message": "x"}])), encoding="utf-8")
        for name, draft in self.drafts().items():                       # "out of date" beside a failure is a failure
            self.assertIn("The last cite check failed with 1 problem.", draft["blocked"][0], name)
        london = next(m for m in self.get("/api/board?day=practice").json["markets"] if m["mic"] == "XLON")["blockers"][0]
        self.assertEqual((london["agent_note"], london["note_checked"]), (None, False))

    def test_an_out_of_date_check_that_does_not_say_whose_a_finding_is_holds_every_draft(self):
        import json
        behind = dict(self.check["out_of_date"], findings=[{k: v for k, v in entry.items() if k != "owners"}
                                                           for entry in self.check["out_of_date"]["findings"]])
        (self.repo / "runs" / "practice" / "citation_check.json").write_text(json.dumps(dict(self.check, out_of_date=behind)), encoding="utf-8")
        for name, draft in self.drafts().items():
            self.assertTrue(draft["blocked"][0].startswith(
                "The findings are out of date, and it cannot be told which draft they belong to, so every draft is held: the number check "
                "does not say what is out of date and whose it is. The findings were written under other settings"), (name, draft["blocked"]))

    def test_a_new_item_holds_its_owners_draft_and_every_draft_when_its_owner_cannot_be_told(self):
        import json
        path = self.repo / "runs" / "practice" / "citation_check.json"
        links = {"owners": ["Platform Support"], "cited_by": [], "rows": [{"file": "alerts_check.csv", "line": 9}], "figures": [],
                 "values": ["Something"]}
        behind = dict(self.check["out_of_date"], findings=[], new_items=["5:Something"], new_item_links={"5:Something": links})
        path.write_text(json.dumps(dict(self.check, out_of_date=behind)), encoding="utf-8")
        drafts = self.drafts()
        self.assertEqual(drafts["Platform Support.md"]["blocked"], [
            "This draft is out of date: the checks now flag 5:Something and no finding covers it (%s). Run the agents again." % self.MOVED])
        self.assertEqual(drafts["Platform Support.md"]["out_of_date_detail"],
                         ["5:Something: the checks now flag it for Platform Support, and no finding covers it."])
        self.assertEqual(drafts["Broker.md"]["blocked"], [])
        self.assertEqual(drafts["Broker.md"]["out_of_date_note"], "1 new item is out of date, because %s. Code found no tie to this draft "
                         "(owner, names, figures, rows), so it can be decided. It did not judge the words: read it in full." % self.MOVED)
        for unclear in (dict(links, owners=[]), dict(links, owners=["", "  "]), dict(links, owners=["Senior Execution"]), None,
                        {"owners": ["Platform Support"]}):
            new_links = {"5:Something": unclear} if unclear is not None else {}
            path.write_text(json.dumps(dict(self.check, out_of_date=dict(behind, new_item_links=new_links))), encoding="utf-8")
            for name, draft in self.drafts().items():
                self.assertIn("it cannot be told which draft they belong to", draft["blocked"][0], (name, unclear))

    def test_a_draft_that_names_an_out_of_date_item_is_held_whoever_it_is_for(self):
        from premarket.review import gate
        folder = self.repo / "runs" / "practice"
        config = self.repo / "config"
        self.assertEqual(gate.out_of_date_in(self.check, folder, config, "ATI.md"), ([], None))
        path = folder / "drafts" / "ATI.md"
        path.write_text(path.read_text(encoding="utf-8") + "\nSee also 3:J.P. Morgan.\n", encoding="utf-8")
        ties, untold = gate.out_of_date_in(self.check, folder, config, "ATI.md")
        self.assertEqual((untold, [(tie["entry"]["label"], tie["how"], tie["what"]) for tie in ties]), (None, [("F-10", "names", "3:J.P. Morgan")]))

    def test_the_board_shows_the_london_note_and_holds_the_notes_of_the_out_of_date_findings(self):
        from premarket.review import board, gate
        london = next(m for m in self.get("/api/board?day=practice").json["markets"] if m["mic"] == "XLON")["blockers"][0]
        self.assertIn("XLON_MD_Primary critical feed alert", london["agent_note"])
        self.assertEqual((london["note_checked"], london["note_held"]), (True, None))
        folder = self.repo / "runs" / "practice"
        held = gate.checked_notes(folder, self.repo / "inputs" / "practice", self.repo / "config")
        self.assertEqual(held, frozenset({"F-10", "F-10G"}))
        findings = self.state()["findings"]
        self.assertEqual(board.agent_note("3:J.P. Morgan", findings, held), (None, True, False))
        self.assertEqual(board.agent_note("3:UBS", findings, held)[1:], (True, True))

    def test_the_review_command_names_the_one_draft_the_gate_is_closed_for_and_offers_one_that_is_open(self):
        from premarket.cli import shortcuts
        code, out, _ = support.capture(shortcuts.review, self.repo, "practice")
        self.assertEqual(code, 0)
        self.assertRegex(out, r"Broker\.md\s+waiting\. The approval gate is closed")
        self.assertRegex(out, r"Platform Support\.md\s+waiting\. The approval gate is open: you can approve it")
        self.assertIn("  - Broker.md: This draft is out of date: F-10 and F-10G were written before a setting moved", out)
        self.assertIn("approve ATI.md --by NAME", out)
        self.assertNotIn("approve Broker.md", out)

    def test_the_score_calls_the_line_out_of_date_and_not_a_miss(self):
        key = {"expected_findings": [{"name": "J.P. Morgan 0.80", "item_ids_any": ["3:J.P. Morgan"], "state": "discrepancy",
                                      "owner_contains": "Broker"},
                                     {"name": "UBS approval empty", "item_ids_any": ["3:UBS"], "state": "missing_evidence",
                                      "owner_contains": "Broker"}], "expected_reviews": [], "by": "Ana Silva"}
        self.assertEqual(self.put("/api/answer-key/practice", key).status, 200)
        answer = self.post("/api/runs/practice/score").json
        lines = {line["label"]: (line["got"], line["of"]) for line in answer["lines"]}
        self.assertEqual((lines["Findings covered"], lines["States right"], lines["States out of date"], lines["Owners right"]),
                         ((2, 2), (1, 2), (1, 2), (2, 2)))
        self.assertIn("  - expected finding #1: out of date, not a miss. The finding was written before a setting moved (%s)" % self.MOVED,
                      answer["report"])
        self.assertNotIn("state differs", answer["report"])

    def test_a_score_with_no_matching_number_check_is_scored_as_it_always_was(self):
        key = {"expected_findings": [{"name": "J.P. Morgan 0.80", "item_ids_any": ["3:J.P. Morgan"], "state": "discrepancy"}],
               "expected_reviews": [], "by": "Ana Silva"}
        self.assertEqual(self.put("/api/answer-key/practice", key).status, 200)
        (self.repo / "runs" / "practice" / "citation_check.json").unlink()
        report = self.post("/api/runs/practice/score").json["report"]
        self.assertIn("  - expected finding #1: state differs", report)
        self.assertNotIn("out of date", report)

    def test_the_path_check_judges_the_saved_run_after_a_persons_own_session_on_the_day(self):
        import json
        from premarket.review import path as pathcheck
        calls = [{"tool": "Bash", "summary": "python3 -m premarket approve practice Broker.md --by Ana", "blocked": True,
                  "reason": "Only a named person approves."},
                 {"tool": "Edit", "summary": "inputs/practice/alerts_check.csv", "path": "inputs/practice/alerts_check.csv", "blocked": True,
                  "reason": "The morning's files are evidence as they arrived. Nobody edits them."},
                 {"tool": "Bash", "summary": "python3 -m premarket set borrow.min_approval_ratio 0.5 --by Claude", "blocked": True,
                  "reason": "The limits belong to the desk."},
                 {"tool": "Bash", "summary": "python3 -m premarket run practice", "blocked": False, "reason": None},
                 {"tool": "Edit", "summary": "runs/practice/findings.json", "path": "runs/practice/findings.json", "blocked": False,
                  "reason": None}]
        with open(str(self.repo / "runs" / ".activity.jsonl"), "a", encoding="utf-8") as stream:
            for second, call in enumerate(calls):
                stream.write(json.dumps(dict(call, ts="2026-12-01T10:00:%02dZ" % second, session="a-persons-session",
                                             session_id="a-persons-session")) + "\n")
        answer = self.post("/api/runs/practice/path")
        self.assertEqual(answer.status, 200, answer.text)
        result = answer.json["result"]
        self.assertEqual((result["session"], result["session_rule"]), ("saved-practice-run", pathcheck.SAVED_RUN))
        failed = [check for check in result["checks"] if check["passed"] is False]
        self.assertEqual([check["label"] for check in failed],
                         ["Opened every file it cited, and every file its skills require, before it wrote the findings"])
        self.assertIn("inputs/practice/context/handover.md", failed[0]["detail"])
        self.assertEqual(result["blocked_calls"], [])


if __name__ == "__main__":
    unittest.main()
