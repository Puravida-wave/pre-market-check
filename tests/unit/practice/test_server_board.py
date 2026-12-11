"""The 07:55 board (GET /api/board, POST /api/board/decision): code sets each status from the desk's blocking list."""
from __future__ import annotations

import json
import unittest

from unit.practice.test_server_people import DeskCase


class BoardCase(DeskCase):
    def setUp(self):
        super().setUp()
        self.run_day("practice")

    def board(self, day="practice"):
        answer = self.get("/api/board?day=%s" % day)
        self.assertEqual(answer.status, 200, answer.text)
        return answer.json

    def market(self, mic, board=None):
        return next(m for m in (board or self.board())["markets"] if m["mic"] == mic)


class TheBoardAt0745(BoardCase):
    def test_each_market_has_a_status_set_by_code(self):
        board = self.board()
        self.assertEqual(board["at"], "07:55")
        self.assertEqual([(m["name"], m["status"]) for m in board["markets"]],
                         [("London", "not_ready"), ("Xetra", "ready_with_exceptions"), ("New York", "not_due_yet"), ("Tokyo", "closed")])

    def test_london_is_blocked_by_its_feed_alert_with_the_file_and_line_the_owner_and_the_next_step(self):
        blockers = self.market("XLON")["blockers"]
        self.assertEqual([b["item"] for b in blockers], ["5:XLON_MD_Primary"])
        blocker = blockers[0]
        self.assertEqual((blocker["file"], blocker["line"], blocker["owner"], blocker["blocks"]), ("alerts_check.csv", 2, "Platform Support", True))
        self.assertEqual(blocker["text"], "Critical alert (Feed), not acknowledged, raised 2026-11-04T07:42:18Z")
        self.assertEqual(blocker["next_step"], "Platform Support looks into it and checks again in 15 minutes.")

    def test_new_york_is_not_due_yet_but_shows_the_open_incident_with_its_owner(self):
        blockers = {b["item"]: b for b in self.market("XNAS")["blockers"]}
        self.assertEqual({item: blockers[item]["owner"] for item in ("5:ENG-003", "10:ENG-003")}, {"5:ENG-003": "ATI", "10:ENG-003": "ATI"})
        self.assertIn("XNAS opens at 14:30Z", blockers["10:ENG-003"]["next_step"])
        self.assertNotIn("14:00", json.dumps(self.market("XNAS")))
        self.assertEqual([m["status"] for m in self.board()["markets"] if m["mic"] == "XNAS"], ["not_due_yet"])

    def test_the_aapl_pieces_are_on_the_new_york_line_blockers_first_then_exceptions(self):
        blockers = self.market("XNAS")["blockers"]
        self.assertEqual([(b["item"], b["blocks"]) for b in blockers],
                         [("5:ENG-003", True), ("6b:RI-000782", True), ("10:ENG-003", True), ("1:AAPL.OQ", False), ("2:AAPL.OQ", False),
                          ("2b:MT-0004514", False)])

    def test_a_closed_market_lists_nothing_and_a_ready_one_lists_no_blocker(self):
        self.assertEqual(self.market("XTKS")["blockers"], [])
        self.assertEqual(self.market("XETR")["blockers"], [])

    def test_the_borrow_row_lists_the_brokers_with_no_verdict_in_the_engines_words(self):
        rows = {row["bank"]: row for row in self.board()["borrow"]}
        self.assertEqual({bank: row["state"] for bank, row in rows.items()},
                         {"Goldman Sachs": "missing_evidence", "J.P. Morgan": "missing_evidence", "UBS": "missing_evidence"})
        self.assertEqual(rows["J.P. Morgan"]["text"], "approved 61200000 of requested 76500000 (ratio 0.800). No limit set, no verdict.")

    def test_at_1415_new_york_is_not_ready_because_the_router_blocks_it(self):
        self.assertEqual(self.post("/api/runs/practice/engine", {"until": 6, "at": "14:15"}).status, 200)
        board = self.board()
        self.assertEqual(board["at"], "14:15")
        new_york = self.market("XNAS", board)
        self.assertEqual(new_york["status"], "not_ready")
        self.assertIn(("10:ENG-003", "ATI", True), [(b["item"], b["owner"], b["blocks"]) for b in new_york["blockers"]])


class WhatTheAgentsSaid(BoardCase):
    def test_an_item_with_no_agent_note_is_not_looked_into_yet_and_the_agent_block_says_why(self):
        board = self.board()
        for market in board["markets"]:
            for blocker in market["blockers"]:
                self.assertEqual((blocker["looked_into"], blocker["agent_note"], blocker["note_checked"]), (False, None, False))
        self.assertEqual(board["agent"], {"state": "not_started", "reason": "The agents have not started, so these are the findings of code alone."})

    def checked_findings(self, **change):
        """The agents' findings for the practice morning, with a change to the one about the London feed, and the number check run on them."""
        document = self.write_findings("practice")
        about = next(f for f in document["findings"] if "5:XLON_MD_Primary" in f["item_ids"])
        about.update(change)
        (self.repo / "runs" / "practice" / "findings.json").write_text(json.dumps(document), encoding="utf-8")
        answer = self.post("/api/runs/practice/cite")
        self.assertEqual(answer.status, 200, answer.text)
        return about, answer.json["passed"]

    def london(self):
        return self.market("XLON")["blockers"][0]

    def test_a_finding_for_an_item_becomes_its_note_once_the_number_check_has_passed_on_it(self):
        about, passed = self.checked_findings()
        self.assertTrue(passed)
        blocker = self.london()
        self.assertEqual((blocker["looked_into"], blocker["note_checked"]), (True, True))
        self.assertEqual(blocker["agent_note"], " ".join((about["title"], about["next_action"])))
        self.assertFalse(self.market("XNAS")["blockers"][0]["looked_into"])
        self.assertEqual(self.market("XNAS")["blockers"][0]["agent_note"], None)

    def test_without_a_number_check_the_note_is_not_sent_and_the_board_still_says_the_agents_wrote_about_it(self):
        (self.repo / "runs" / "practice" / "findings.json").write_text(json.dumps({"findings": [
            {"finding_id": "F-12", "title": "XLON_MD_Primary critical feed alert", "next_action": "Platform Support checks the feed.",
             "item_ids": ["5:XLON_MD_Primary"]}], "reviewed": []}), encoding="utf-8")
        blocker = self.london()
        self.assertEqual((blocker["looked_into"], blocker["agent_note"], blocker["note_checked"]), (True, None, False))

    def test_every_blocker_says_whether_its_note_was_checked_even_when_there_is_none(self):
        for market in self.board()["markets"]:
            for blocker in market["blockers"]:
                self.assertIs(blocker["note_checked"], False)
        self.checked_findings()
        for market in self.board()["markets"]:
            for blocker in market["blockers"]:
                self.assertIs(blocker["note_checked"], True)

    def test_a_made_up_figure_in_a_title_or_a_next_step_is_never_shown_beside_the_status(self):
        # The review's case: "London is safe to trade" and "99.9% of ticks arrived", written beside a blocker that code holds not ready.
        about, passed = self.checked_findings(title="False alarm, 0 of 14 feeds affected: London is safe to trade",
                                              next_action="Trade as normal. 99.9% of ticks arrived.")
        self.assertFalse(passed)
        self.assertEqual(self.market("XLON")["status"], "not_ready")
        blocker = self.london()
        self.assertEqual((blocker["agent_note"], blocker["note_checked"], blocker["looked_into"]), (None, False, True))
        self.assertNotIn("safe to trade", json.dumps(self.board()))

    def test_findings_changed_after_the_check_are_not_the_findings_it_passed(self):
        self.checked_findings()
        path = self.repo / "runs" / "practice" / "findings.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        next(f for f in document["findings"] if "5:XLON_MD_Primary" in f["item_ids"])["next_action"] = "Trade as normal."
        path.write_text(json.dumps(document), encoding="utf-8")
        self.assertEqual((self.london()["agent_note"], self.london()["note_checked"]), (None, False))

    def test_the_files_of_the_day_or_the_settings_changed_after_the_check_leave_it_unvouched_too(self):
        import support
        self.checked_findings()
        self.assertTrue(self.london()["note_checked"])
        self.say("Ana Silva", "aomc_analyst")
        self.assertTrue(self.london()["note_checked"])                       # saving who you are moves nothing the check looked at
        self.put("/api/settings", {"key": "borrow.min_approval_ratio", "value": 0.85, "by": "Ana Silva"})
        self.assertEqual((self.london()["agent_note"], self.london()["note_checked"]), (None, False))
        self.post("/api/runs/practice/engine", {})
        self.checked_findings()
        support.edit_cell(self.repo / "inputs" / "practice", "borrow_check.csv", 5, "BorrowUtilisationStats.ApprovedBorrowDollars", "41500000")
        self.assertEqual((self.london()["agent_note"], self.london()["note_checked"]), (None, False))

    def test_a_reviewed_entrys_verdict_is_a_note_too_and_is_held_the_same_way(self):
        from premarket.review import board
        document = {"findings": [], "reviewed": [{"item_id": "1:X", "verdict": "in order"}]}
        self.assertEqual(board.agent_note("1:X", document, frozenset()), ("in order", True, True))
        self.assertEqual(board.agent_note("1:X", document, None), (None, True, False))
        self.assertEqual(board.agent_note("1:X", document, frozenset({"reviewed 1:X"})), (None, True, False))
        self.assertEqual(board.agent_note("2:Y", document, frozenset()), (None, False, True))

    def test_a_note_is_held_only_when_its_own_finding_is_out_of_date_and_says_why(self):
        from premarket.review import board
        document = {"findings": [{"finding_id": "F-12", "title": "London feed alert", "next_action": "Platform Support checks.",
                                  "item_ids": ["5:XLON_MD_Primary"]},
                                 {"finding_id": "F-10", "title": "J.P. Morgan", "next_action": "Set a limit.", "item_ids": ["3:J.P. Morgan"]},
                                 {"title": "A finding with no id", "next_action": "", "item_ids": ["9:Z"]}], "reviewed": []}
        held = frozenset({"F-10", "finding #3"})
        self.assertEqual(board.agent_note("5:XLON_MD_Primary", document, held), ("London feed alert Platform Support checks.", True, True))
        self.assertEqual(board.agent_note("3:J.P. Morgan", document, held), (None, True, False))
        self.assertEqual(board.agent_note("9:Z", document, held), (None, True, False))             # named as the check names it
        self.assertEqual(board.agent_note("3:J.P. Morgan", document, None), (None, True, False))   # a failed check holds every note
        self.assertEqual(board.agent_note("5:XLON_MD_Primary", document, None), (None, True, False))
        item = {"item_id": "3:J.P. Morgan", "observed": "x", "state": "discrepancy", "evidence": [], "owner": "Broker"}
        blocker = board.blocker_of(item, False, document, held, "the borrow limit was not set and is now 0.85")
        self.assertEqual((blocker["agent_note"], blocker["note_checked"]), (None, False))
        self.assertEqual(blocker["note_held"], "This note is out of date: it was written before a setting moved (the borrow limit was not "
                                               "set and is now 0.85). Run the agent again.")
        self.assertEqual(board.blocker_of(item, False, document, None, "")["note_held"], board.UNCHECKED)
        shown = board.blocker_of(dict(item, item_id="5:XLON_MD_Primary"), True, document, held, "x")
        self.assertEqual((shown["note_checked"], shown["note_held"]), (True, None))

    def test_the_saved_runs_status_is_passed_on_as_saved_and_the_persons_own_is_not(self):
        from premarket.review import board
        folder = self.repo / "runs" / "practice"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "agent_status.json").write_text(json.dumps({"state": "ran", "reason": "From the saved run.", "saved": True}), encoding="utf-8")
        self.assertEqual(board.agent_status(folder), {"state": "ran", "reason": "From the saved run.", "saved": True})
        (folder / "agent_status.json").write_text(json.dumps({"state": "ran", "reason": "Finished.", "saved": False}), encoding="utf-8")
        self.assertEqual(board.agent_status(folder), {"state": "ran", "reason": "Finished."})

    def test_the_agent_block_reads_agent_status_json_and_a_missing_file_is_not_started(self):
        path = self.repo / "runs" / "practice" / "agent_status.json"
        for state in ("ran", "off", "unavailable", "over_budget", "not_started"):
            path.write_text(json.dumps({"state": state}), encoding="utf-8")
            block = self.board()["agent"]
            self.assertEqual(block["state"], state)
            self.assertTrue(block["reason"].startswith("The agent"), block)
        path.write_text(json.dumps({"state": "over_budget", "reason": "It stopped at its budget of $10."}), encoding="utf-8")
        self.assertEqual(self.board()["agent"], {"state": "over_budget", "reason": "It stopped at its budget of $10."})
        path.write_text("not json", encoding="utf-8")
        self.assertEqual(self.board()["agent"]["state"], "unavailable")
        path.unlink()
        self.assertEqual(self.board()["agent"]["state"], "not_started")

    def test_the_time_of_the_last_agent_start_is_passed_on_and_the_board_and_the_run_state_agree(self):
        from datetime import datetime, timezone
        from premarket.agent import stage as agent_stage
        written = agent_stage.write_status(self.repo, "practice", agent_stage.UNAVAILABLE, "Claude Code is not signed in.",
                                           now=datetime(2026, 12, 1, 20, 16, 5, tzinfo=timezone.utc))
        self.assertEqual(written["at"], "2026-12-01T20:16:05Z")
        block = self.board()["agent"]
        self.assertEqual(block, {"state": "unavailable", "reason": "Claude Code is not signed in.", "at": "2026-12-01T20:16:05Z"})
        self.assertEqual(self.get("/api/runs/practice").json["agent"], block)
        path = self.repo / "runs" / "practice" / "agent_status.json"
        path.write_text(json.dumps({"state": "ran", "reason": "Finished.", "at": 5}), encoding="utf-8")      # a time that is not text is left out
        self.assertEqual(self.board()["agent"], {"state": "ran", "reason": "Finished."})

    def test_the_findings_of_code_reach_the_board_whatever_the_agents_did(self):
        (self.repo / "runs" / "practice" / "agent_status.json").write_text(json.dumps({"state": "unavailable"}), encoding="utf-8")
        board = self.board()
        self.assertEqual(board["agent"]["state"], "unavailable")
        self.assertEqual([m["status"] for m in board["markets"]], ["not_ready", "ready_with_exceptions", "not_due_yet", "closed"])


class HoldOrTrade(BoardCase):
    def setUp(self):
        super().setUp()
        self.say("Tom Reed", "execution_trader")

    def decide(self, market="XLON", decision="hold", by="Tom Reed"):
        return self.post("/api/board/decision", {"market": market, "decision": decision, "by": by})

    def test_the_execution_trader_decides_under_their_name_and_the_board_shows_it(self):
        answer = self.decide()
        self.assertEqual(answer.status, 200, answer.text)
        decided = answer.json["decisions"]
        self.assertEqual([(d["market"], d["decision"], d["by"], d["at"]) for d in decided], [("XLON", "hold", "Tom Reed", "07:55")])
        record = json.loads((self.repo / "runs" / "practice" / "board_decisions.json").read_text())[0]
        self.assertEqual((record["role"], record["at"]), ("execution_trader", "07:55"))
        self.assertRegex(record["recorded_at"], r"^\d{4}-\d\d-\d\dT")   # the real UTC time is kept as well
        self.assertEqual(self.board()["decisions"], decided)

    def test_a_market_that_is_not_due_yet_or_closed_has_nothing_to_decide(self):
        for mic, word in (("XNAS", "not due yet"), ("XTKS", "closed")):
            answer = self.decide(mic)
            self.assertEqual((answer.status, answer.error["code"]), (409, "nothing_to_decide"))
            self.assertIn(word, answer.error["message"])
        self.assertFalse((self.repo / "runs" / "practice" / "board_decisions.json").exists())

    def test_it_says_in_plain_words_what_is_wrong(self):
        self.assertEqual(self.decide(decision="maybe").error["code"], "bad_decision")
        self.assertEqual(self.decide(market="XXXX").error["code"], "market_not_found")
        self.assertEqual(self.decide(by="NAME").error["code"], "name_needed")
        self.assertEqual(self.post("/api/board/decision", {"decision": "hold", "by": "Tom Reed"}).error["code"], "bad_market")

    def test_it_needs_the_token(self):
        self.assertEqual(self.post("/api/board/decision", {"market": "XLON", "decision": "hold", "by": "Tom Reed"}, token=False).status, 403)

    def test_a_decision_is_a_line_in_the_activity_feed(self):
        self.decide()
        self.assertIn(("Tom Reed", "decided to hold London. Nothing was sent."),
                      [(e["actor"], e["text"]) for e in self.get("/api/activity").json["events"]])


class WithoutARun(DeskCase):
    def test_there_is_nothing_to_show_until_the_checks_have_run(self):
        answer = self.get("/api/board?day=practice")
        self.assertEqual((answer.status, answer.error["code"]), (409, "no_run"))

    def test_the_findings_of_code_appear_when_step_6_is_done_and_not_before(self):
        self.run_day("practice", until=5)
        answer = self.get("/api/board?day=practice")
        self.assertEqual((answer.status, answer.error["code"]), (409, "run_not_finished"))
        self.assertIn("run to step 5", answer.error["message"])
        self.run_day("practice", until=6)
        self.assertEqual(self.get("/api/board?day=practice").status, 200)

    def test_a_day_that_does_not_exist_is_not_found(self):
        self.assertEqual(self.get("/api/board?day=nope").status, 404)


if __name__ == "__main__":
    unittest.main()
