"""What the history keeps: who, what, when and where (the file and the line), and the sha256 of what a check used. Never a value of the client's
files, and never text that may quote one: not in a row, not in a key or a source, not in the database file, not in a sealed file. Every value,
file and sentence here is made up. A value is the sentinel SENTINEL-41000 or the figure 41000013, put where the client's data or a person's
words would be, and it must come out of every row the history writes. The line each kept row makes on the App's history page is the App's
to test (app/backend/tests/test_history_words.py): the engine never imports the App."""
from __future__ import annotations

import json
import unittest
from unittest import mock

import history_support as made_up
import support
from premarket.ledger import history, rows as history_rows, sources as history_sources

SENTINEL = "SENTINEL-41000"
FIGURE = "41000013"
SENTENCE = "Chase UBS: it holds %s shares it has not confirmed." % FIGURE
VALUES = (SENTINEL, FIGURE, "has not confirmed", made_up.NOTE_SENTENCE, made_up.NOTE_ONLY[2])

BORROW = ("PrimeBrokerBankName,BorrowUtilisationStats.RequestedBorrowDollars,BorrowUtilisationStats.ApprovedBorrowDollars,Comment\n"
          "Goldman Sachs,125000000,118500000,\n"                                      # line 2
          'UBS,76500000,%s,"%s said on the call"\n' % (FIGURE, SENTINEL))              # line 3
ALERTS = ("category,level,acknowledged,alertObjectName,timestamp\n"
          "%s,Info,True,XLON_MD_Primary,2026-11-04T06:02:10Z\n" % SENTINEL)            # line 2
INPUTS = {"borrow_check.csv": BORROW, "alerts_check.csv": ALERTS}
DRAFT = "# Escalation draft: Broker\n\nUBS has not confirmed %s shares. %s\n" % (FIGURE, SENTINEL)
APPROVAL_NOTE = "approved, but %s" % SENTENCE
LIMIT_WHY = SENTENCE
TYPED = "./pm approve practice Broker.md --note \"%s\"" % SENTINEL


def cited(file, line, **cells):
    """An evidence entry as the engine writes it: the file, the line and the cells of that row."""
    return {"file": file, "line": line, "fields": cells}


def evidence_with_values():
    """An evidence sheet whose every item carries the values: in `observed`, in the cells it cites and in its rule's inputs."""
    ubs = dict(made_up.item("3:UBS", "discrepancy", "approved %s of requested 76500000 (%s)" % (FIGURE, SENTINEL)),
               evidence=[cited("borrow_check.csv", 3, Comment=SENTINEL, Approved=FIGURE), cited("borrow_check.csv", 2, Approved="118500000")],
               rule={"name": "below_limit", "inputs": {"breaches": [SENTINEL]}})
    nobody = dict(made_up.item("3:Nobody", "missing_evidence", "approved is blank, said %s" % SENTINEL),
                  evidence=[cited("borrow_check.csv", 9, Comment=SENTINEL)])       # a line the file does not have
    alert = dict(made_up.item("5:XLON_MD_Primary", "completed", "Info alert (%s)" % SENTINEL), check_id="5",
                 evidence=[cited("alerts_check.csv", 2, category=SENTINEL)])
    return {"scenario": "practice", "trading_date": "2026-11-04",
            "checks": [{"check_id": "3", "name": "Borrow", "items": [ubs, nobody]}, {"check_id": "5", "name": "Alerts", "items": [alert]}]}


class TheMorningWithValues(made_up.MadeUpRepo):
    """Every source of the history carries a value or a sentence that may quote one, and the history is taken in once."""

    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.receipts = self.put_inputs(INPUTS)
        self.write_json("runs/practice/run.json", dict(made_up.RUN_RECORD, inputs=self.receipts))
        self.write_json("runs/practice/evidence.json", evidence_with_values())
        self.write("runs/practice/drafts/Broker.md", DRAFT)
        self.write_json("runs/practice/approvals.json", [dict(made_up.APPROVAL, note=APPROVAL_NOTE)])
        self.write_json("runs/practice/confirmations.json", [dict(made_up.CONFIRMATION, note=SENTENCE)])
        self.write_lines("runs/desk.log.jsonl", [dict(made_up.DESK_LINES[0], text="typed in the Terminal: %s" % TYPED, detail=SENTENCE,
                                                      line=TYPED, starts="terminal")])
        self.write_lines("runs/.activity.jsonl", [{"ts": "2026-11-04T07:50:00Z", "session": "s1", "tool": "Grep", "summary": SENTINEL,
                                                   "pattern": SENTINEL, "path": "inputs/practice", "blocked": True,
                                                   "reason": "refused a search for %s" % SENTINEL, "agent": None, "description": SENTENCE}])
        self.write_lines("runs/agent.log.jsonl", [dict(made_up.AGENT_RUN, note=SENTENCE)])
        self.write_json("memory/practice.json", {"day": "practice", "example": True, "open_issues": [dict(made_up.ISSUE, text=SENTENCE)]})
        thresholds = json.loads(json.dumps(made_up.THRESHOLDS))
        thresholds["borrow"]["_source"] = "Set by Ana Silva at 2026-11-04T07:46:10Z. Why: %s" % LIMIT_WHY
        self.write_json("config/thresholds.json", thresholds)
        self.write_lines("runs/skill_versions.jsonl", [dict(made_up.SKILL_VERSION, because_of="feedback/proposals/2026-11-04-borrow.md")])
        self.synced = self.sync()

    def line_of(self, file, number):
        """A line of an input file as a person finds it: the text between two line ends."""
        return (self.root / "inputs" / "practice" / file).read_bytes().decode("utf-8").split("\n")[number - 1]

    def flag(self, item_id):
        return next(json.loads(row.body) for row in self.rows_of("flags") if row.record_key.endswith("/" + made_up.kept_id(item_id)))

    def everything(self):
        """All the text of the history a person could read: every field of every row, and the database file."""
        rows = "\n".join("\n".join(str(value) for value in (row.table_name, row.record_key, row.source, row.body)) for row in self.rows())
        return rows, (self.folder() / history.DATABASE).read_bytes()

    def test_the_history_is_taken_in_whole_and_intact(self):
        self.assertEqual(self.synced.problems, ())
        self.assertEqual(history.verify(self.root).problems, ())

    def test_no_value_reaches_a_row_a_key_a_source_the_database_file_or_a_sealed_file(self):
        history.seal(self.root, now=made_up.NOW)
        sealed = "".join(path.read_text(encoding="ascii") for path in sorted((self.folder() / history.SEALED).iterdir()))
        rows, database = self.everything()
        for value in VALUES:
            with self.subTest(value=value):
                self.assertNotIn(value, rows)
                self.assertNotIn(value, sealed)
                self.assertNotIn(value.encode("ascii"), database)
        self.assertIn(made_up.kept_id("3:UBS"), rows)               # the item is kept as its check and the sha256 of its id: the test looks at the right text
        self.assertNotIn("3:UBS", rows)

    def test_a_flag_keeps_who_what_where_and_the_fingerprint_of_each_row_it_cites_and_not_what_the_check_saw(self):
        self.assertEqual(self.flag("3:UBS"), {
            "shape": 2, "day": "practice", "run": made_up.RUN, "check": "3", "check_name": "Borrow", "rule": "below_limit",
            "item_id": made_up.kept_id("3:UBS"), "state": "discrepancy", "owner": "Broker", "limit_used": "approved borrow of at least 0.85 of requested",
            "limit_source": "config/thresholds.json borrow.min_approval_ratio", "settings_fingerprint": "93a2dbf144ba",
            "cites": [{"file": "borrow_check.csv", "line": 3, "sha256": made_up.sha_of(self.line_of("borrow_check.csv", 3))},
                      {"file": "borrow_check.csv", "line": 2, "sha256": made_up.sha_of(self.line_of("borrow_check.csv", 2))}]})

    def test_each_fingerprint_is_the_sha256_of_the_cited_line_of_the_input_file(self):
        proved = 0
        for body in self.bodies_of("flags"):
            for cite in body["cites"]:
                if cite["sha256"] is not None:
                    proved += 1
                    self.assertEqual(cite["sha256"], made_up.sha_of(self.line_of(cite["file"], cite["line"])), (body["item_id"], cite))
        self.assertEqual(proved, 3)
        alert = self.flag("5:XLON_MD_Primary")["cites"]
        self.assertEqual(alert, [{"file": "alerts_check.csv", "line": 2, "sha256": made_up.sha_of(self.line_of("alerts_check.csv", 2))}])

    def test_a_cited_line_the_file_does_not_have_is_said_so_and_never_given_a_fingerprint(self):
        self.assertEqual(self.flag("3:Nobody")["cites"], [{"file": "borrow_check.csv", "line": 9, "sha256": None, "why_not": "no_such_line"}])

    def test_a_draft_keeps_its_name_owner_run_sha256_and_length_and_none_of_its_text(self):
        (draft,) = [body for body in self.bodies_of("drafts") if body["name"] == "Broker.md"]
        self.assertEqual(draft, {"shape": 2, "day": "practice", "run": made_up.RUN, "owner": "Broker", "name": "Broker.md",
                                 "sha256": made_up.sha_of(DRAFT), "length": len(DRAFT.encode("utf-8"))})

    def test_a_decision_keeps_who_what_when_and_the_seal_and_a_note_only_as_its_fingerprint(self):
        approval, confirmation, hold = self.bodies_of("decisions")
        self.assertEqual(approval, {
            "shape": 2, "day": "practice", "kind": "draft", "decision": "approved", "subject": "Broker.md", "who": "Ana Silva",
            "role": "aomc_analyst", "at": "2026-11-04T07:56:00Z", "seal": "a" * 64,
            "record": {"draft": "Broker.md", "sha256": "a" * 64, "decision": "approved", "by": "Ana Silva", "role": "aomc_analyst",
                       "at": "2026-11-04T07:56:00Z", "note_sha256": made_up.sha_of(APPROVAL_NOTE)}})
        self.assertEqual(confirmation["record"]["note_sha256"], made_up.sha_of(SENTENCE))
        self.assertEqual(hold["record"], made_up.HOLD)               # a hold has no note: its record is kept as it is

    def test_a_decision_with_no_note_has_no_fingerprint_of_one(self):
        self.write_json("runs/practice/approvals.json", [dict(made_up.APPROVAL, note="")])
        self.sync(made_up.LATER)
        newest = [json.loads(row.body) for row in self.rows_of("decisions") if json.loads(row.body)["kind"] == "draft"][-1]
        self.assertEqual(newest["record"]["note_sha256"], None)

    def test_the_logs_keep_who_what_kind_when_and_where_and_the_text_of_a_line_only_as_its_fingerprint(self):
        (desk,) = self.bodies_of("desk_log")
        self.assertEqual(desk, {"shape": 2, "ts": "2026-11-04T07:56:00Z", "source": "person", "actor": "Ana Silva", "kind": "decision",
                                "blocked": False, "day": "practice", "starts": "terminal",
                                "text_sha256": made_up.sha_of("typed in the Terminal: %s" % TYPED), "detail_sha256": made_up.sha_of(SENTENCE),
                                "line_sha256": made_up.sha_of(TYPED)})
        (step,) = self.bodies_of("agent_steps")
        self.assertEqual(step, {"shape": 2, "ts": "2026-11-04T07:50:00Z", "session": "s1", "tool": "Grep", "path": "inputs/practice",
                                "blocked": True, "agent": None, "summary_sha256": made_up.sha_of(SENTINEL),
                                "pattern_sha256": made_up.sha_of(SENTINEL), "reason_sha256": made_up.sha_of("refused a search for %s" % SENTINEL),
                                "description_sha256": made_up.sha_of(SENTENCE)})
        (run,) = self.bodies_of("agent_runs")
        self.assertEqual(run, dict({key: value for key, value in made_up.AGENT_RUN.items() if key != "note"}, shape=2,
                                   note_sha256=made_up.sha_of(SENTENCE)))

    def test_a_line_that_is_not_json_is_kept_only_as_its_fingerprint(self):
        self.add_line_text("runs/.activity.jsonl", "not json, but it says %s" % SENTINEL)
        self.sync(made_up.LATER)
        self.assertEqual(self.bodies_of("agent_steps")[-1],
                         {"shape": 2, "unreadable_line_sha256": made_up.sha_of("not json, but it says %s" % SENTINEL)})

    def add_line_text(self, relative, text):
        with open(str(self.root / relative), "a", encoding="utf-8") as stream:
            stream.write(text + "\n")

    def test_a_field_nobody_chose_to_keep_is_a_fingerprint_and_never_a_copy(self):
        self.add_line("runs/desk.log.jsonl", dict(made_up.DESK_LINES[1], amount=FIGURE, extra={"cells": [SENTINEL]}, empty=None))
        self.sync(made_up.LATER)
        body = self.bodies_of("desk_log")[-1]
        self.assertEqual((body["amount_sha256"], body["empty_sha256"]), (made_up.sha_of(FIGURE), None))
        self.assertEqual(body["extra_sha256"], history_sources.fingerprint({"cells": [SENTINEL]}))
        self.assertTrue({"amount", "extra", "empty"}.isdisjoint(body))

    def test_an_open_issue_keeps_its_ids_dates_and_approver_and_its_text_only_as_a_fingerprint(self):
        (issue,) = self.bodies_of("open_issues")
        self.assertEqual(issue, {"shape": 2, "day": "practice", "example": True, "issue_id": "OI-1", "item_ids": [made_up.kept_id("3:UBS")],
                                 "source": {"file": "borrow_check.csv", "line": 3}, "opened_on": "2026-11-04", "recheck_before": "08:00",
                                 "approved_by": "Example only", "approved_at": "2026-11-04T07:30:00Z", "text_sha256": made_up.sha_of(SENTENCE)})

    def test_a_limit_keeps_who_when_and_what_it_was_set_to_and_why_only_as_a_fingerprint(self):
        borrow, recheck = self.bodies_of("limit_changes")
        self.assertEqual(borrow, {"shape": 2, "setting": "borrow.min_approval_ratio", "value": 0.85, "set_by": "Ana Silva",
                                  "set_at": "2026-11-04T07:46:10Z", "file": "config/thresholds.json", "story_at": "07:46",
                                  "why_sha256": made_up.sha_of(LIMIT_WHY)})
        self.assertEqual((recheck["set_by"], recheck["why_sha256"]), ("Ben Okoro", None))

    def test_a_run_keeps_its_steps_by_name_and_their_words_only_as_fingerprints(self):
        (run,) = self.bodies_of("runs")
        self.assertEqual(run["steps"], [{"n": 1, "key": "trigger", "name": "Trigger", "summary_sha256": made_up.sha_of("auto-phase run for practice")}])
        self.assertEqual(run["totals"], made_up.RUN_RECORD["totals"])

    def test_the_receipts_the_notes_receipt_and_the_skill_versions_are_kept_as_they_were_and_carry_no_mark(self):
        self.assertEqual(self.bodies_of("read_receipts")[0]["fingerprint"], self.receipts[0]["sha256"])
        for table in ("read_receipts", "feedback_cases", "skill_versions"):
            self.assertEqual({"shape" in body for body in self.bodies_of(table)}, {False}, table)
        self.assertEqual({json.loads(row.body)["shape"] for table in history_sources.RESHAPED for row in self.rows_of(table)}, {2})
        self.assertEqual(set(history_sources.RESHAPED), set(history_sources.TABLES) - {"read_receipts", "feedback_cases", "skill_versions"})

    def test_each_table_keeps_exactly_these_fields(self):
        kept = {table: sorted({key for body in self.bodies_of(table) for key in body}) for table in history_sources.TABLES}
        self.assertEqual(kept, {
            "read_receipts": ["as_of", "day", "file", "fingerprint", "read_at", "rows", "run"],
            "runs": ["at", "clock_utc", "day", "finished_at", "phase", "rules_version", "run", "settings_fingerprint", "shape", "started_at",
                     "steps", "totals", "until"],
            "flags": ["check", "check_name", "cites", "day", "item_id", "limit_source", "limit_used", "owner", "rule", "run",
                      "settings_fingerprint", "shape", "state"],
            "drafts": ["day", "length", "name", "owner", "run", "sha256", "shape"],
            "decisions": ["at", "day", "decision", "kind", "record", "role", "seal", "shape", "subject", "who"],
            "agent_runs": ["claude_code_version", "cost_usd", "day", "duration_s", "finished_at", "limits", "mode", "model_usage", "models",
                           "note_sha256", "outcome", "refused", "runtime", "sdk_version", "session_id", "settings_fingerprint", "shape",
                           "started_at", "subtype", "turns"],
            "agent_steps": ["agent", "blocked", "description_sha256", "path", "pattern_sha256", "reason_sha256", "session", "shape",
                            "summary_sha256", "tool", "ts"],
            "desk_log": ["actor", "blocked", "day", "detail_sha256", "kind", "line_sha256", "shape", "source", "starts", "text_sha256", "ts"],
            "open_issues": ["approved_at", "approved_by", "day", "example", "issue_id", "item_ids", "opened_on", "recheck_before", "shape",
                            "source", "text_sha256"],
            "feedback_cases": ["day", "file", "kind", "notes", "sha256"],
            "skill_versions": ["accepted_by", "at", "because_of", "previous", "role", "skill", "tests", "version"],
            "limit_changes": ["file", "set_at", "set_by", "setting", "shape", "story_at", "value", "why_sha256"],
        })

    def test_the_views_read_the_new_columns_and_none_of_the_dropped_ones(self):
        self.assertEqual(self.sql("SELECT shape, file, line, row_sha256, owner FROM flags ORDER BY seq")[0],
                         (2, "borrow_check.csv", 3, made_up.sha_of(self.line_of("borrow_check.csv", 3)), "Broker"))
        self.assertEqual(self.sql("SELECT shape, owner, sha256, length FROM drafts ORDER BY seq")[0],
                         (2, "Broker", made_up.sha_of(DRAFT), len(DRAFT.encode("utf-8"))))
        for table, dropped in (("flags", "observed"), ("drafts", "text"), ("desk_log", "text"), ("agent_steps", "summary"),
                               ("open_issues", "text"), ("limit_changes", "why")):
            columns = [found[1] for found in self.sql("PRAGMA table_info(%s)" % table)]
            self.assertNotIn(dropped, columns, table)


class TheInputsMoveOn(made_up.MadeUpRepo):
    """A cited row is fingerprinted only from the file the run read: the file's receipt says so. Inputs are replaced every day."""

    def setUp(self):
        super().setUp()
        self.receipts = self.put_inputs(INPUTS)
        self.write_json("runs/practice/run.json", dict(made_up.RUN_RECORD, inputs=self.receipts))
        self.write_json("runs/practice/evidence.json", evidence_with_values())

    def cites(self, item_id="3:UBS"):
        rows = [row for row in self.rows_of("flags") if row.record_key.endswith("/" + made_up.kept_id(item_id))]
        return [[(cite["line"], cite["sha256"], cite.get("why_not")) for cite in json.loads(row.body)["cites"]] for row in rows]

    def replace_the_file(self):
        self.write("inputs/practice/borrow_check.csv", BORROW.replace(FIGURE, "999"))

    def test_a_file_that_is_not_the_one_the_run_read_gives_no_fingerprint_and_says_why(self):
        self.replace_the_file()
        self.assertEqual(self.sync().problems, ())
        self.assertEqual(self.cites(), [[(3, None, "file_changed"), (2, None, "file_changed")]])

    def test_a_file_that_is_gone_a_file_with_no_receipt_and_a_name_that_is_a_path_give_no_fingerprint(self):
        (self.root / "inputs" / "practice" / "alerts_check.csv").unlink()
        self.write_json("runs/practice/run.json", dict(made_up.RUN_RECORD, inputs=[entry for entry in self.receipts if entry["file"] != "borrow_check.csv"]))
        self.sync()
        self.assertEqual(self.cites("5:XLON_MD_Primary"), [[(2, None, "file_missing")]])
        self.assertEqual(self.cites("3:UBS"), [[(3, None, "no_receipt"), (2, None, "no_receipt")]])

    def test_a_name_that_leads_out_of_the_days_folder_is_never_opened(self):
        outside = "id\nsecret\n"
        (self.root / "inputs" / "outside.csv").write_text(outside, encoding="utf-8")
        evidence = evidence_with_values()
        evidence["checks"][0]["items"][1]["evidence"] = [cited("../outside.csv", 2)]
        self.write_json("runs/practice/evidence.json", evidence)
        self.write_json("runs/practice/run.json", dict(made_up.RUN_RECORD, inputs=self.receipts + [
            {"file": "../outside.csv", "rows": 1, "sha256": made_up.receipt_of(outside.encode("utf-8"))}]))
        self.sync()
        self.assertEqual(self.cites("3:Nobody"), [[(2, None, "no_receipt")]])

    def test_a_fingerprint_that_was_taken_is_kept_when_the_file_is_replaced_later(self):
        self.sync()
        before = self.cites()
        self.replace_the_file()
        self.assertEqual(self.sync(made_up.LATER).added, {})
        self.assertEqual(self.cites(), before)

    def test_a_flag_that_changes_after_the_file_was_replaced_keeps_the_fingerprints_it_had(self):
        self.sync()
        first = self.cites()
        self.replace_the_file()
        evidence = evidence_with_values()
        evidence["checks"][0]["items"][0]["state"] = "completed"
        self.write_json("runs/practice/evidence.json", evidence)
        self.assertEqual(self.sync(made_up.LATER).added, {"flags": 1})
        self.assertEqual(self.cites(), first + first)
        self.assertEqual(json.loads(self.rows_of("flags")[-1].body)["state"], "completed")

    def test_a_flag_that_had_no_fingerprint_gets_one_as_a_new_version_when_the_file_is_back(self):
        self.replace_the_file()
        self.sync()
        self.write("inputs/practice/borrow_check.csv", BORROW)
        self.assertEqual(self.sync(made_up.LATER).added, {"flags": 2})                 # the two items that cite the file
        ubs = [row for row in self.rows_of("flags") if row.record_key.endswith("/" + made_up.kept_id("3:UBS"))]
        self.assertEqual([row.replaces for row in ubs], [0, ubs[0].seq])
        self.assertEqual([cite[1] is not None for cite in self.cites()[-1]], [True, True])

    def test_the_input_files_are_not_read_again_when_every_fingerprint_is_already_kept(self):
        self.sync()
        with mock.patch.object(history_rows, "record_fingerprints", side_effect=AssertionError("read again")):
            self.assertEqual(self.sync(made_up.LATER).added, {})


class WhatWasWrittenBeforeIsLeftAsItWas(made_up.MadeUpRepo):
    """A history written before this change holds rows of the older shape, with values in them. They are never rewritten: the new rows are
    added after them, `verify` and `seal` take both, and every reader reads both."""

    def setUp(self):
        super().setUp()
        self.receipts = self.put_inputs(INPUTS)
        self.write_json("runs/practice/run.json", dict(made_up.RUN_RECORD, inputs=self.receipts))
        self.write_json("runs/practice/evidence.json", evidence_with_values())
        self.write("runs/practice/drafts/Broker.md", DRAFT)
        self.write_lines("runs/desk.log.jsonl", [dict(made_up.DESK_LINES[0], text=SENTENCE)])
        old_flag = {"day": "practice", "run": made_up.RUN, "check": "3", "check_name": "Borrow", "rule": "below_limit",
                    "cites": [{"file": "borrow_check.csv", "line": 3}, {"file": "borrow_check.csv", "line": 2}], "item_id": "3:UBS",
                    "state": "discrepancy", "observed": "approved %s of requested 76500000" % FIGURE, "owner": "Broker",
                    "limit_used": "approved borrow of at least 0.85 of requested", "settings_fingerprint": "93a2dbf144ba",
                    "limit_source": "config/thresholds.json borrow.min_approval_ratio"}
        old_draft = {"day": "practice", "run": made_up.RUN, "owner": "Broker", "name": "Broker.md", "text": DRAFT, "sha256": made_up.sha_of(DRAFT)}
        line = json.dumps(dict(made_up.DESK_LINES[0], text=SENTENCE))
        self.plant([("flags", "%s/3:UBS" % made_up.RUN, "runs/practice/evidence.json#3:UBS", old_flag),
                    ("drafts", "%s/Broker.md" % made_up.RUN, "runs/practice/drafts/Broker.md", old_draft),
                    ("desk_log", made_up.sha_of(line), "runs/desk.log.jsonl:1", dict(made_up.DESK_LINES[0], text=SENTENCE))])
        self.before = self.rows()

    def plant(self, records):
        """Add rows the way the program wrote them before: the whole record, as it stood in its file."""
        with history.open_store(self.folder()) as store, store.writing():
            for table, key, source, body in records:
                store.append(history.link(store.tail(), table, key, "2026-11-03T08:00:00Z", source, history_sources.canonical(body), 0))

    def test_the_older_rows_stay_exactly_as_they_were_and_the_new_ones_replace_them(self):
        added = self.sync(made_up.LATER).added
        self.assertEqual((added["flags"], added["drafts"], added["desk_log"]), (3, 1, 1))
        self.assertEqual(self.rows()[:len(self.before)], self.before)
        replaced = {(row.table_name, row.record_key): row.replaces for row in self.rows()[len(self.before):] if row.replaces}
        old = {(row.table_name, row.record_key): row.seq for row in self.before if row.table_name != "flags"}      # a flag: see the next test
        self.assertEqual(replaced, old)

    def test_a_flag_written_before_is_never_replaced_and_its_item_is_a_flag_of_its_own_key_now(self):
        """The key of a flag was the item's own id, a value of the client's file, so it is the item's fingerprint now: the older row is the newest
        of its key for good, holding what it held, and the item's flag is a new record, a first version, under the new key."""
        self.sync(made_up.LATER)
        (old,) = [row for row in self.before if row.table_name == "flags"]
        later = [row for row in self.rows()[len(self.before):] if row.table_name == "flags"]
        self.assertEqual(sorted(row.record_key for row in later), sorted("%s/%s" % (made_up.RUN, made_up.kept_id(item)) for item in
                                                                         ("3:UBS", "3:Nobody", "5:XLON_MD_Primary")))
        self.assertEqual({row.replaces for row in later}, {0})
        self.assertNotIn(old.record_key, [row.record_key for row in self.rows()[len(self.before):]])

    def test_the_newest_version_of_each_record_holds_no_value_and_the_older_ones_hold_what_they_held(self):
        self.sync(made_up.LATER)
        newest = {}
        for row in self.rows():
            newest[(row.table_name, row.record_key)] = row
        for key in [(row.table_name, row.record_key) for row in self.before if row.table_name != "flags"]:
            self.assertEqual(json.loads(newest[key].body)["shape"], 2, key)
            for value in VALUES:
                self.assertNotIn(value, newest[key].body, key)
        self.assertIn(FIGURE, self.before[0].body)

    def test_verify_and_seal_take_both_shapes_and_the_history_stays_intact(self):
        self.sync(made_up.LATER)
        self.assertEqual(history.verify(self.root).problems, ())
        sealed = history.seal(self.root, now=made_up.LATER)
        self.assertEqual(sealed.first, 1)
        verdict = history.verify(self.root)
        self.assertEqual((verdict.problems, verdict.sealed_rows, verdict.rows), ((), sealed.last, sealed.last))
        self.assertEqual(self.sync(made_up.LATER).added, {})

    def test_the_counts_and_the_newest_rows_read_both_shapes(self):
        self.sync(made_up.LATER)
        with history.open_store(self.folder(), create=False, read_only=True) as store:
            counts, newest = store.counts(), store.newest(5)
        self.assertEqual((counts["flags"], counts["drafts"], counts["desk_log"]), (4, 2, 2))
        self.assertEqual(len(newest), 5)


class TheEngineWritesWhatTheHistoryTakes(support.TempCase):
    """The real engine on a made-up day, with values put in its inputs: `run` syncs the history when it ends, and the fingerprints are the
    ones a person gets by hashing the lines of the input file."""

    def setUp(self):
        super().setUp()
        folder = self.copy_scenario("lab_day")
        borrow = folder / "borrow_check.csv"
        borrow.write_text(borrow.read_text(encoding="utf-8").replace("61200000", FIGURE), encoding="utf-8")
        alerts = folder / "alerts_check.csv"
        alerts.write_text(alerts.read_text(encoding="utf-8").replace("Feed,Info", "%s,Info" % SENTINEL), encoding="utf-8")
        self.assertEqual(self.cli("run", "lab_day")[0], 0)
        (self.runs / "lab_day" / "drafts").mkdir(parents=True)
        (self.runs / "lab_day" / "drafts" / "Broker.md").write_text(DRAFT, encoding="utf-8")
        history.sync(self.tmp)
        self.folder = history.history_folder(self.tmp)
        with history.open_store(self.folder, create=False, read_only=True) as store:
            self.rows = list(store.rows())

    def test_every_cited_row_of_every_flag_is_fingerprinted_from_the_file_the_run_read(self):
        flags = [json.loads(row.body) for row in self.rows if row.table_name == "flags"]
        self.assertGreater(len(flags), 10)
        cites = [cite for body in flags for cite in body["cites"]]
        self.assertGreater(len(cites), 10)
        for cite in cites:
            data = (self.inputs / "lab_day" / cite["file"]).read_bytes().decode("utf-8-sig")
            self.assertEqual(cite["sha256"], made_up.sha_of(data.split("\n")[cite["line"] - 1].rstrip("\r")), cite)

    def test_the_values_of_the_inputs_and_of_the_draft_are_nowhere_in_the_history(self):
        evidence = (self.runs / "lab_day" / "evidence.json").read_text(encoding="utf-8")
        self.assertIn(FIGURE, evidence)                      # they were in the run's own files
        self.assertIn(SENTINEL, evidence)
        text = "\n".join(row.body + row.record_key + row.source for row in self.rows)
        for value in (SENTINEL, FIGURE, "has not confirmed"):
            self.assertNotIn(value, text)
            self.assertNotIn(value.encode("ascii"), (self.folder / history.DATABASE).read_bytes())
        self.assertEqual(history.verify(self.tmp).problems, ())

    def test_the_draft_is_kept_by_its_sha256_which_is_the_one_a_decision_points_at(self):
        (draft,) = [json.loads(row.body) for row in self.rows if row.table_name == "drafts"]
        self.assertEqual((draft["name"], draft["sha256"], draft["length"]), ("Broker.md", made_up.sha_of(DRAFT), len(DRAFT.encode("utf-8"))))


if __name__ == "__main__":
    unittest.main()
