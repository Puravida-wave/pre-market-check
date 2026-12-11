"""Two leaks a security review proved, each held by a canary: a value planted where the client's data or the agent's own words would be, which
must be nowhere in the history afterwards, in no column of no table, in no byte of the database file and in no sealed file.

1. An item's id is "<check>:<the key cell as the client's file has it>" (premarket/core/items.py), so the history must never keep it as it is: it
   keeps the item's check and the sha256 of its id, in the flag, in the key and the source of the flag, in the decisions and in the open
   issues, and the same item is the same text in all of them.
2. What the agent asked for (the path of a call, the helper it named) is its own words: kept only where it names something the project has,
   and as a sha256 otherwise.

Every value, file and sentence here is made up. The App's side of the first (GET /api/history) is app/backend/tests/test_history_values.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

import history_support as made_up
import support
from guard_support import HOOK
from premarket.ledger import history, sources as history_sources

CANARY = "CANARY-acct-7781-41000"
BANK = "Goldman Sachs " + CANARY                 # the key cell of a bank row of the borrow file
BANK_ITEM, ALERT_ITEM = "3:" + BANK, "5:" + CANARY
CELLS = (CANARY, BANK, "7781-41000")
BORROW = ("PrimeBrokerBankName,BorrowUtilisationStats.RequestedBorrowDollars,BorrowUtilisationStats.ApprovedBorrowDollars\n"
          "%s,125000000,118500000\n" % BANK)                      # line 2
ALERTS = "category,level,acknowledged,alertObjectName,timestamp\nFeed,Info,True,%s,2026-11-04T06:02:10Z\n" % CANARY       # line 2
SETTINGS = "the borrow limit was not set and is now 0.85"
LATER_DAY = "runs/second/"


def item_of(item_id, state, file):
    """An item as the engine writes it, whose id and whose cited row hold the canary."""
    return dict(made_up.item(item_id, state, "approved %s" % CANARY), check_id=item_id.split(":")[0],
                evidence=[{"file": file, "line": 2, "fields": {"key": CANARY}}])


class TheItemIsKeptAsAFingerprint(made_up.MadeUpRepo):
    """Every place the id of an item reaches the history carries the canary, and the history is taken in and sealed once."""

    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.receipts = self.put_inputs({"borrow_check.csv": BORROW, "alerts_check.csv": ALERTS})
        self.write_json("runs/practice/run.json", dict(made_up.RUN_RECORD, inputs=self.receipts))
        self.write_json("runs/practice/evidence.json", {"scenario": "practice", "checks": [
            {"check_id": "3", "name": "Borrow", "items": [item_of(BANK_ITEM, "missing_evidence", "borrow_check.csv")]},
            {"check_id": "5", "name": "Alerts", "items": [item_of(ALERT_ITEM, "discrepancy", "alerts_check.csv")]}]})
        self.write_json("runs/practice/approvals.json", [dict(made_up.APPROVAL, out_of_date={"settings": [SETTINGS],
                                                                                              "items": [BANK_ITEM, ALERT_ITEM]})])
        self.write_json("runs/practice/confirmations.json", [dict(made_up.CONFIRMATION, item_id=BANK_ITEM)])
        self.write_json("memory/practice.json", {"day": "practice", "example": True, "open_issues": [
            dict(made_up.ISSUE, item_ids=[BANK_ITEM, ALERT_ITEM])]})
        self.synced = self.sync()
        history.seal(self.root, now=made_up.NOW)
        self.bank, self.alert = made_up.kept_id(BANK_ITEM), made_up.kept_id(ALERT_ITEM)

    def test_the_history_is_taken_in_whole_and_intact(self):
        self.assertEqual(self.synced.problems, ())
        self.assertEqual(history.verify(self.root).problems, ())

    def test_no_value_of_the_key_cell_is_in_any_column_of_any_table_or_in_a_file_of_the_history(self):
        for cell in CELLS:
            with self.subTest(cell=cell):
                self.assertEqual(made_up.found_in(self.folder(), cell), [])
        self.assertTrue({"history.body", "flags.check_name", "history.db"} <= set(made_up.found_in(self.folder(), "Borrow")))     # it finds what is there

    def test_a_flag_names_its_item_by_its_check_and_the_sha256_of_its_id_in_its_field_its_key_and_its_source(self):
        rows = self.rows_of("flags")
        self.assertEqual([json.loads(row.body)["item_id"] for row in rows], [self.bank, self.alert])
        self.assertEqual([row.record_key for row in rows], ["%s/%s" % (made_up.RUN, item) for item in (self.bank, self.alert)])
        self.assertEqual([row.source for row in rows], ["runs/practice/evidence.json#%s" % item for item in (self.bank, self.alert)])
        self.assertEqual(self.bank, "3:" + made_up.sha_of(BANK_ITEM))
        self.assertRegex(self.bank, r"3:[0-9a-f]{64}")

    def test_a_flag_still_keeps_where_it_cites_and_the_fingerprint_of_the_row(self):
        (cite,) = json.loads(self.rows_of("flags")[0].body)["cites"]
        self.assertEqual(cite, {"file": "borrow_check.csv", "line": 2, "sha256": made_up.sha_of(BORROW.split("\n")[1])})

    def test_a_decision_names_its_item_the_same_way_in_its_subject_its_record_and_what_an_approval_says_was_out_of_date(self):
        approval, confirmation, _ = self.bodies_of("decisions")
        self.assertEqual((confirmation["subject"], confirmation["record"]["item_id"]), (self.bank, self.bank))
        self.assertEqual(approval["record"]["out_of_date"], {"settings": [SETTINGS], "items": [self.bank, self.alert]})
        self.assertEqual(confirmation["record"]["finding_id"], "F-10")

    def test_an_open_issue_names_its_items_the_same_way(self):
        (issue,) = self.bodies_of("open_issues")
        self.assertEqual(issue["item_ids"], [self.bank, self.alert])

    def test_the_same_item_is_the_same_text_in_the_flags_the_decisions_and_the_issues_and_a_view_joins_them(self):
        decided = self.sql("SELECT subject FROM decisions WHERE kind = 'explanation'")
        flagged = self.sql("SELECT item_id FROM flags ORDER BY seq")
        self.assertEqual((decided, flagged), ([(self.bank,)], [(self.bank,), (self.alert,)]))
        self.assertEqual(self.sql("SELECT item_ids FROM open_issues"), [(json.dumps([self.bank, self.alert], separators=(",", ":")),)])
        joined = self.sql("SELECT COUNT(*) FROM flags JOIN decisions ON flags.item_id = decisions.subject")
        self.assertEqual(joined, [(1,)])

    def test_the_same_item_of_another_run_is_the_same_text_under_the_key_of_its_own_run(self):
        self.write_json(LATER_DAY + "run.json", dict(made_up.RUN_RECORD, run_id=made_up.LATER_RUN, inputs=[]))
        self.write_json(LATER_DAY + "evidence.json", {"checks": [{"check_id": "3", "name": "Borrow", "items": [
            item_of(BANK_ITEM, "completed", "borrow_check.csv")]}]})
        self.assertEqual(self.sync(made_up.LATER).added, {"runs": 1, "flags": 1})
        again = [row for row in self.rows_of("flags") if json.loads(row.body)["item_id"] == self.bank]
        self.assertEqual([row.record_key for row in again],
                         ["%s/%s" % (made_up.RUN, self.bank), "%s/%s" % (made_up.LATER_RUN, self.bank)])
        self.assertEqual(made_up.found_in(self.folder(), CANARY), [])


class AnItemWithNoCheckId(unittest.TestCase):
    """The check is the one part of an item's id that the engine wrote and the client's file did not: a number of one or two digits and perhaps
    a letter. Where the id does not start with one and a colon, the history keeps the fingerprint alone, so that no cell is taken for a check.
    (The shape, not the list of the checks: the history is loaded where the code that computes is not, premarket/practice.)"""

    def test_an_id_that_starts_with_the_id_of_a_check_keeps_it(self):
        for item_id in ("3:UBS", "2b:T-1", "10:ENG-003", "3:input", "3:", "3:a:b", "0:XLON", "16:XTKS"):
            with self.subTest(item_id=item_id):
                self.assertEqual(history_sources.kept_item(item_id), "%s:%s" % (item_id.split(":")[0], made_up.sha_of(item_id)))

    def test_an_id_that_starts_with_no_check_id_is_kept_as_its_fingerprint_alone(self):
        for item_id in ("UBS", "3", "123:UBS", CANARY, "%s:3:UBS" % CANARY, " 3:UBS", "03:UBS", "3B:UBS", "3bb:UBS", ":UBS", "7203.T:UBS"):
            with self.subTest(item_id=item_id):
                self.assertEqual(history_sources.kept_item(item_id), made_up.sha_of(item_id))

    def test_what_is_not_an_id_is_kept_as_nothing_or_as_the_fingerprint_of_what_it_said(self):
        self.assertEqual([history_sources.kept_item(value) for value in (None, "")], [None, None])
        self.assertEqual(history_sources.kept_item(7), history_sources.text_sha256(7))
        self.assertEqual(history_sources.kept_item({"id": CANARY}), history_sources.text_sha256({"id": CANARY}))

    def test_a_list_of_ids_is_kept_id_by_id_and_anything_else_that_stands_in_its_place_as_a_fingerprint(self):
        self.assertEqual(history_sources.kept_items(["3:UBS", None, "UBS"]),
                         [history_sources.kept_item("3:UBS"), None, made_up.sha_of("UBS")])
        self.assertEqual(history_sources.kept_items(CANARY), made_up.sha_of(CANARY))
        self.assertEqual(history_sources.kept_items(None), None)

    def test_the_id_in_a_field_that_is_not_text_never_reaches_the_history_whole(self):
        entry = {"item_id": {"cells": [CANARY]}, "item_ids": CANARY, "out_of_date": {"settings": [SETTINGS], "items": CANARY, "why": CANARY},
                 "decision": "confirmed"}
        record = history_sources.decision_record(entry)
        self.assertEqual(record["item_id"], history_sources.text_sha256({"cells": [CANARY]}))
        self.assertEqual(record["out_of_date"], {"settings": [SETTINGS], "items": made_up.sha_of(CANARY),
                                                 "why_sha256": made_up.sha_of(CANARY)})
        self.assertNotIn(CANARY, json.dumps(record))
        self.assertEqual(history_sources.decision_record(dict(entry, out_of_date="said so"))["out_of_date_sha256"], made_up.sha_of("said so"))


class TheHistoryLoadsNoCodeThatComputes(unittest.TestCase):
    """The practice server loads the history, and it never loads the code that computes (tests/unit/practice/test_server_runs.py): so the history knows the
    shape of a check's id and not the list of the checks, which is the code of each of them."""

    def test_the_history_and_what_it_reads_are_loaded_without_the_checks_the_steps_or_the_runner(self):
        script = ("import json, sys, premarket.ledger, premarket.ledger.sources\n"
                  "print(json.dumps(sorted(name for name in sys.modules if name.startswith('premarket.') and any(part in\n"
                  "                        ('checks', 'steps', 'runner', 'correlate', 'context', 'verify', 'diffing', 'score', 'report', 'items') for part in name.split('.')[1:]))))\n")
        done = subprocess.run([sys.executable, "-c", script], cwd=str(support.REPO_ROOT), capture_output=True, text=True, timeout=60,
                              env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), check=False)
        self.assertEqual((done.returncode, json.loads(done.stdout)), (0, []), done.stderr)


class AFingerprintTakenBeforeTheItemWasKeptAsOne(made_up.MadeUpRepo):
    """A history written before this keeps its flags under the item's own id. What it took of the rows they cite is read from there once, so
    a fingerprint that was taken is still never taken back when the input has been replaced since."""

    def test_the_new_flag_keeps_the_fingerprints_the_old_one_held_and_the_old_row_is_left_as_it_is(self):
        receipts = self.put_inputs({"borrow_check.csv": BORROW, "alerts_check.csv": ALERTS})
        self.write_json("runs/practice/run.json", dict(made_up.RUN_RECORD, inputs=receipts))
        self.write_json("runs/practice/evidence.json", {"checks": [
            {"check_id": "3", "name": "Borrow", "items": [item_of(BANK_ITEM, "missing_evidence", "borrow_check.csv")]}]})
        taken = made_up.sha_of(BORROW.split("\n")[1])
        old_body = {"day": "practice", "run": made_up.RUN, "check": "3", "check_name": "Borrow", "rule": "no_answer", "item_id": BANK_ITEM,
                    "state": "missing_evidence", "owner": "Broker", "cites": [{"file": "borrow_check.csv", "line": 2, "sha256": taken}],
                    "limit_used": "approved borrow of at least 0.85 of requested", "limit_source": "config/thresholds.json",
                    "settings_fingerprint": "93a2dbf144ba", "shape": 2}
        with history.open_store(self.folder()) as store, store.writing():
            store.append(history.link(store.tail(), "flags", "%s/%s" % (made_up.RUN, BANK_ITEM), "2026-11-03T08:00:00Z",
                                      "runs/practice/evidence.json#" + BANK_ITEM, history_sources.canonical(old_body), 0))
        before = self.rows()
        self.write("inputs/practice/borrow_check.csv", BORROW.replace("118500000", "999"))           # the day's input has been replaced
        self.assertEqual(self.sync(made_up.LATER).added["flags"], 1)
        self.assertEqual(self.rows()[:len(before)], before)
        (new,) = [json.loads(row.body) for row in self.rows()[len(before):] if row.table_name == "flags"]
        self.assertEqual((new["item_id"], new["cites"]), (made_up.kept_id(BANK_ITEM), [{"file": "borrow_check.csv", "line": 2, "sha256": taken}]))


class WhatAnOlderHistoryHeldStaysAndIsStoodInFor(made_up.MadeUpRepo):
    """Rows written before hold the canary, and the history only takes new rows: they stay as they are. A record whose key did not hold it is
    added again without it, as a new version that replaces the older one."""

    def test_an_older_decision_and_an_older_line_of_the_log_are_each_replaced_by_a_version_with_no_canary_and_stay_in_the_history(self):
        confirmation = dict(made_up.CONFIRMATION, item_id=BANK_ITEM)
        spoken = "inputs/practice/UBS approved %s.csv" % CANARY
        line = {"ts": "2026-11-04T07:50:00Z", "session": "s1", "tool": "Read", "path": spoken, "summary": spoken, "blocked": False}
        self.write_json("runs/practice/confirmations.json", [confirmation])
        self.write_lines("runs/.activity.jsonl", [line])
        old_decision = {"shape": 2, "day": "practice", "kind": "explanation", "decision": "confirmed", "subject": BANK_ITEM, "who": "Ana Silva",
                        "role": "aomc_analyst", "at": confirmation["at"], "seal": confirmation["digest"], "record": dict(
                            {key: value for key, value in confirmation.items() if key != "note"}, note_sha256=None)}
        old_step = {"shape": 2, "ts": line["ts"], "session": "s1", "tool": "Read", "path": spoken, "blocked": False,
                    "summary_sha256": made_up.sha_of(spoken)}
        with history.open_store(self.folder()) as store, store.writing():
            for table, key, source, body in (
                    ("decisions", "practice/explanation/" + history_sources.fingerprint(confirmation), "runs/practice/confirmations.json#1", old_decision),
                    ("agent_steps", made_up.sha_of(json.dumps(line)), "runs/.activity.jsonl:1", old_step)):
                store.append(history.link(store.tail(), table, key, "2026-11-03T08:00:00Z", source, history_sources.canonical(body), 0))
        before = self.rows()
        self.assertEqual(self.sync(made_up.LATER).added, {"decisions": 1, "agent_steps": 1})
        rows = self.rows()
        self.assertEqual(rows[:len(before)], before)                                   # what they hold, they hold
        self.assertEqual([(row.table_name, row.replaces) for row in rows[len(before):]], [("decisions", 1), ("agent_steps", 2)])
        self.assertEqual([seq for (seq,) in self.sql("SELECT seq FROM history WHERE instr(body, ?) > 0", CANARY)], [1, 2])
        decision, step = [json.loads(row.body) for row in rows[len(before):]]
        self.assertEqual((decision["subject"], decision["record"]["item_id"]), (made_up.kept_id(BANK_ITEM),) * 2)
        self.assertEqual((step["path_sha256"], "path" in step), (made_up.sha_of(spoken), False))
        self.assertEqual(self.sync(made_up.LATER).added, {})
        self.assertEqual(history.verify(self.root).problems, ())


class TheAgentsOwnWordsAreKeptAsFingerprints(made_up.MadeUpRepo):
    """The calls are made to the real guard hook (.claude/hooks/guard.py), which logs them as it logs the agent's own: what the history keeps
    of them is what the guard wrote."""
    WORDS = "UBS approved 118500000 of 125000000 %s" % CANARY

    def setUp(self):
        super().setUp()
        self.write("inputs/practice/borrow_check.csv", BORROW)
        self.write("runs/practice/findings.json", "{}")

    def ask_the_guard(self, tool, nobody_watches=False, **tool_input):
        """One call to the guard, in this repo as its project, with its log on: it adds a line to runs/.activity.jsonl."""
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.root), PYTHONDONTWRITEBYTECODE="1")
        env.pop("PREMARKET_ACTIVITY", None)
        env.pop("PREMARKET_HEADLESS", None)
        if nobody_watches:
            env["PREMARKET_HEADLESS"] = "1"
        subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"tool_name": tool, "tool_input": tool_input}), cwd=str(self.root),
                       env=env, capture_output=True, text=True, timeout=60, check=False)

    def steps(self):
        self.sync()
        return self.bodies_of("agent_steps")

    def test_a_path_the_agent_asked_for_is_kept_when_the_project_has_it_and_as_a_fingerprint_when_it_does_not(self):
        spoken = "inputs/practice/%s.csv" % self.WORDS
        self.ask_the_guard("Read", file_path="inputs/practice/borrow_check.csv")
        self.ask_the_guard("Read", file_path=spoken)
        self.ask_the_guard("Write", file_path="runs/practice/findings.json")
        self.ask_the_guard("Write", file_path="runs/practice/%s.md" % self.WORDS)
        had, said, wrote, spoke = self.steps()
        self.assertEqual(made_up.found_in(self.folder(), CANARY), [])
        self.assertEqual(had["path"], "inputs/practice/borrow_check.csv")
        self.assertEqual((said["path_sha256"], "path" in said), (made_up.sha_of(spoken), False))
        self.assertEqual((wrote["path"], wrote["resolved"]), ("runs/practice/findings.json", "runs/practice/findings.json"))
        self.assertEqual((spoke["path_sha256"], "path" in spoke, "resolved" in spoke), (made_up.sha_of("runs/practice/%s.md" % self.WORDS), False, False))
        self.assertEqual(spoke["resolved_sha256"], made_up.sha_of(("runs/practice/%s.md" % self.WORDS).lower()))      # the guard folds the case

    def test_the_helper_the_agent_named_is_kept_when_it_is_one_of_the_four_and_as_a_fingerprint_when_it_is_not(self):
        self.ask_the_guard("Task", nobody_watches=True, subagent_type="systems-connectivity", description="alerts")
        self.ask_the_guard("Task", nobody_watches=True, subagent_type=self.WORDS, description="alerts")
        named, spoken = self.steps()
        self.assertEqual(made_up.found_in(self.folder(), CANARY), [])
        self.assertEqual((named["subagent_type"], spoken["subagent_type_sha256"], "subagent_type" in spoken),
                         ("systems-connectivity", made_up.sha_of(self.WORDS), False))
        self.assertTrue(named["blocked"] and spoken["blocked"])           # this repo has no helpers of its own: the guard refused both, and logged both

    def test_a_name_of_a_helper_in_any_field_of_a_line_is_kept_only_when_it_is_one_of_the_four(self):
        self.write_lines("runs/.activity.jsonl", [
            {"tool": "Grep", "agent": "prices-positions", "agent_type": "prices-positions", "subagent_type": "risk-changes"},
            {"tool": "Grep", "agent": self.WORDS, "agent_type": self.WORDS, "subagent_type": self.WORDS},
            {"tool": "Grep", "agent": None, "agent_type": 7, "subagent_type": ""}])
        named, spoken, nothing = self.steps()
        self.assertEqual(made_up.found_in(self.folder(), CANARY), [])
        self.assertEqual((named["agent"], named["agent_type"], named["subagent_type"]), ("prices-positions", "prices-positions", "risk-changes"))
        self.assertEqual({field + "_sha256": made_up.sha_of(self.WORDS) for field in ("agent", "agent_type", "subagent_type")},
                         {key: value for key, value in spoken.items() if key.endswith("_sha256")})
        self.assertTrue({"agent", "agent_type", "subagent_type"}.isdisjoint(spoken))
        self.assertEqual((nothing["agent"], nothing["agent_type_sha256"], nothing["subagent_type_sha256"]), (None, history_sources.text_sha256(7), None))

    def test_a_path_is_kept_only_when_every_part_of_it_is_there_and_it_stays_inside_the_project(self):
        outside = self.tmp / "outside.csv"
        outside.write_text("id\n", encoding="utf-8")
        (self.root / "inputs" / "link.csv").symlink_to(outside)
        paths = ["inputs/practice/borrow_check.csv", "inputs/practice", "./inputs/practice/borrow_check.csv",       # in the project: kept
                 "inputs/%s.csv/../practice/borrow_check.csv" % self.WORDS, "../outside.csv", str(outside), "inputs/link.csv",
                 "~/.ssh/id_rsa", "", "inputs/practice/borrow_check.csv\x00%s" % self.WORDS, 7]
        self.write_lines("runs/.activity.jsonl", [{"tool": "Read", "path": path, "resolved": path} for path in paths])
        kept = [("path" in body, "resolved" in body) for body in self.steps()]
        self.assertEqual(made_up.found_in(self.folder(), CANARY), [])
        self.assertEqual(kept, [(True, True)] * 3 + [(False, False)] * 8)

    def test_a_line_that_says_no_path_says_none(self):
        self.write_lines("runs/.activity.jsonl", [{"tool": "Bash", "path": None}, {"tool": "Bash"}])
        none, absent = self.steps()
        self.assertEqual((none["path"], "path" in absent), (None, False))


if __name__ == "__main__":
    unittest.main()
