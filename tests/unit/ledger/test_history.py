"""The history database: what `sync` takes in from runs/, memory/, feedback/notes/ and config/, and the promises it keeps. Every record here is
made up, in a temp folder, in the shape the app writes it."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import unittest

import history_support as made_up
import support
from premarket.core import atomic
from premarket.ledger import history, sources as history_sources
from premarket.ledger.history import HistoryError


class TheFirstSync(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.synced = self.sync()

    def test_every_kind_of_record_lands_in_its_own_table(self):
        counts = {table: len(self.rows_of(table)) for table in made_up.TABLES}
        self.assertEqual(counts, made_up.ROWS_OF_THE_MORNING)
        self.assertEqual(self.synced.added, made_up.ROWS_OF_THE_MORNING)
        self.assertEqual((self.synced.total, self.synced.problems), (20, ()))

    def test_each_row_carries_the_fingerprint_of_the_row_before_it(self):
        rows = self.rows()
        self.assertEqual([row.seq for row in rows], list(range(1, 21)))
        self.assertEqual(rows[0].prev_hash, history.GENESIS)
        for before, row in zip(rows, rows[1:]):
            self.assertEqual(row.prev_hash, before.hash)
        for row in rows:
            self.assertEqual(row.hash, history.row_hash(row))
            self.assertEqual(row.recorded_at, "2026-11-04T08:00:00Z")

    def test_a_body_is_canonical_json_with_sorted_keys_and_plain_ascii(self):
        self.write("runs/practice/drafts/Zoë.md", "Zoë wrote: ß\n")
        self.sync(made_up.LATER)
        row = next(row for row in self.rows_of("drafts") if row.record_key.endswith("Zoë.md"))
        body = json.loads(row.body)
        self.assertEqual(row.body, history_sources.canonical(body))
        self.assertTrue(row.body.isascii())
        self.assertEqual((body["owner"], body["name"]), ("Zoë", "Zoë.md"))
        self.assertEqual(list(body), sorted(body))

    def test_no_row_of_the_clients_files_is_ever_stored(self):
        everything = "".join(row.body + row.record_key + row.source for row in self.rows())
        self.assertNotIn(made_up.CELL, everything)
        self.assertNotIn('"fields"', everything)

    def test_a_read_receipt_is_the_file_its_rows_its_fingerprint_and_when_it_was_read(self):
        first, second = self.bodies_of("read_receipts")
        self.assertEqual(first, {"day": "practice", "run": made_up.RUN, "file": "alerts_check.csv", "rows": 5, "fingerprint": "ae8b1c183cf6",
                                 "read_at": "2026-11-04T07:45:00Z", "as_of": "07:45"})
        self.assertEqual((second["file"], second["rows"], second["fingerprint"]), ("borrow_check.csv", 3, "0f0e0d0c0b0a"))

    def test_a_run_keeps_its_times_its_settings_and_its_totals_and_leaves_its_inputs_to_the_receipts(self):
        (body,) = self.bodies_of("runs")
        self.assertEqual((body["day"], body["run"], body["started_at"], body["finished_at"]),
                         ("practice", made_up.RUN, "2026-11-04T07:45:00Z", "2026-11-04T07:45:03Z"))
        self.assertEqual((body["settings_fingerprint"], body["totals"]["items"], body["clock_utc"]), ("93a2dbf144ba", 2, "07:45"))
        self.assertNotIn("inputs", body)

    def test_a_flag_is_the_check_the_item_its_state_where_it_cites_its_owner_and_the_limit_used_and_not_what_was_observed(self):
        missing, discrepancy = self.bodies_of("flags")
        self.assertEqual(missing["item_id"], made_up.kept_id("3:UBS"))         # the item as the history keeps it, never its id: tests/unit/ledger/test_history_canary.py
        self.assertEqual((missing["check"], missing["check_name"], missing["state"], missing["owner"]), ("3", "Borrow", "missing_evidence", "Broker"))
        self.assertEqual(missing["cites"], [{"file": "borrow_check.csv", "line": 3, "sha256": None, "why_not": "file_missing"}])    # no inputs/ here
        self.assertNotIn("observed", missing)
        self.assertEqual(missing["limit_used"], "approved borrow of at least 0.85 of requested")
        self.assertEqual(missing["limit_source"], "config/thresholds.json borrow.min_approval_ratio")
        self.assertEqual((missing["run"], missing["rule"]), (made_up.RUN, "no_answer"))
        self.assertEqual(discrepancy["state"], "discrepancy")

    def test_a_draft_keeps_its_owner_its_sha256_its_length_and_its_run_and_not_its_text(self):
        broker, platform = self.bodies_of("drafts")
        self.assertEqual((broker["owner"], broker["run"]), ("Broker", made_up.RUN))
        self.assertNotIn("text", broker)
        self.assertEqual(broker["length"], len(made_up.DRAFTS["Broker.md"].encode("utf-8")))
        self.assertEqual(broker["sha256"], hashlib.sha256(made_up.DRAFTS["Broker.md"].encode("utf-8")).hexdigest())
        self.assertEqual(platform["owner"], "Platform_Support")

    def test_a_decision_keeps_who_their_role_when_and_the_seal_they_read(self):
        approval, confirmation, hold = self.bodies_of("decisions")
        self.assertEqual((approval["kind"], approval["decision"], approval["subject"], approval["who"], approval["role"], approval["at"]),
                         ("draft", "approved", "Broker.md", "Ana Silva", "aomc_analyst", "2026-11-04T07:56:00Z"))
        self.assertEqual(approval["seal"], "a" * 64)
        self.assertEqual((confirmation["kind"], confirmation["decision"], confirmation["subject"], confirmation["seal"]),
                         ("explanation", "confirmed", made_up.kept_id("3:UBS"), "b" * 64))
        self.assertEqual((hold["kind"], hold["decision"], hold["subject"], hold["who"], hold["role"]),
                         ("market", "hold", "XLON", "Ben Okoro", "execution_trader"))
        self.assertIsNone(hold["seal"])           # the board's record keeps no seal: the app checks the market's digest and does not write it
        self.assertEqual(approval["record"], dict({key: value for key, value in made_up.APPROVAL.items() if key != "note"},
                                                  note_sha256=made_up.sha_of(made_up.APPROVAL["note"])))     # a note is kept as its sha256

    def test_the_three_logs_keep_who_what_kind_and_when_of_each_line_and_its_words_as_their_sha256(self):
        first, second = self.bodies_of("desk_log")
        self.assertEqual(first, {"shape": 2, "ts": "2026-11-04T07:56:00Z", "source": "person", "actor": "Ana Silva", "kind": "decision",
                                 "blocked": False, "day": "practice", "text_sha256": made_up.sha_of("approved Broker.md"), "detail_sha256": None})
        self.assertEqual((second["actor"], second["kind"], second["blocked"], second["day"]), ("the wall", "blocked", True, None))
        self.assertEqual(second["text_sha256"], made_up.sha_of("refused 1 request at the wall (host)"))
        read, bash = self.bodies_of("agent_steps")
        self.assertEqual(read, {"shape": 2, "ts": "2026-11-04T07:50:00Z", "session": "s1", "tool": "Read", "blocked": False, "agent": None,
                                "summary_sha256": made_up.sha_of("runs/practice/evidence.json"), "reason_sha256": None})
        self.assertEqual((bash["tool"], bash["blocked"]), ("Bash", True))
        self.assertEqual((bash["summary_sha256"], bash["reason_sha256"]),
                         (made_up.sha_of("python3 -m premarket approve practice Broker.md"), made_up.sha_of("Only a named person approves.")))
        (agent,) = self.bodies_of("agent_runs")
        self.assertEqual(agent, dict({key: value for key, value in made_up.AGENT_RUN.items() if key != "note"}, shape=2, note_sha256=None))
        self.assertEqual([row.source for row in self.rows_of("desk_log")], ["runs/desk.log.jsonl:1", "runs/desk.log.jsonl:2"])

    def test_the_skill_versions_the_other_command_writes_are_imported_as_they_are(self):
        self.assertEqual(self.bodies_of("skill_versions"), [made_up.SKILL_VERSION])
        self.assertEqual(self.rows_of("skill_versions")[0].source, "runs/skill_versions.jsonl#1")

    def test_an_open_issue_a_person_approved_is_kept_without_its_text(self):
        (issue,) = self.bodies_of("open_issues")
        self.assertEqual((issue["day"], issue["issue_id"], issue["text_sha256"], issue["example"]),
                         ("practice", "OI-1", made_up.sha_of(made_up.ISSUE["text"]), True))
        self.assertNotIn("text", issue)

    def test_a_limit_a_person_set_keeps_who_and_when_and_why_as_a_sha256_and_a_limit_nobody_set_is_not_a_change(self):
        borrow, recheck = self.bodies_of("limit_changes")
        self.assertEqual(borrow, {"shape": 2, "setting": "borrow.min_approval_ratio", "value": 0.85, "set_by": "Ana Silva",
                                  "set_at": "2026-11-04T07:46:10Z", "why_sha256": made_up.sha_of("the room's number."),
                                  "file": "config/thresholds.json", "story_at": "07:46"})
        self.assertEqual((recheck["setting"], recheck["value"], recheck["set_by"], recheck["why_sha256"]),
                         ("recheck.borrow_broker_side", 10, "Ben Okoro", None))


class RunningItAgain(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.sync()

    def test_a_second_sync_adds_nothing(self):
        before = self.rows()
        again = self.sync(made_up.LATER)
        self.assertEqual(again.added, {})
        self.assertEqual((again.total, again.problems), (20, ()))
        self.assertEqual(self.rows(), before)

    def test_a_line_added_to_a_log_adds_exactly_that_line(self):
        self.add_line("runs/desk.log.jsonl", dict(made_up.DESK_LINES[0], ts="2026-11-04T08:30:00Z"))
        again = self.sync(made_up.LATER)
        self.assertEqual(again.added, {"desk_log": 1})
        self.assertEqual(self.rows()[-1].source, "runs/desk.log.jsonl:3")

    def test_a_line_still_being_written_waits_for_its_newline(self):
        with open(str(self.root / "runs/desk.log.jsonl"), "a", encoding="utf-8") as stream:
            stream.write('{"ts": "2026-11-04T08:30:00Z", "text": "half a li')
        self.assertEqual(self.sync(made_up.LATER).added, {})
        with open(str(self.root / "runs/desk.log.jsonl"), "a", encoding="utf-8") as stream:
            stream.write('ne"}\n')
        self.assertEqual(self.sync(made_up.LATER).added, {"desk_log": 1})
        self.assertEqual(self.bodies_of("desk_log")[-1]["text_sha256"], made_up.sha_of("half a line"))

    def test_the_same_line_twice_is_two_records_and_stays_two(self):
        self.add_line("runs/desk.log.jsonl", made_up.DESK_LINES[0])
        self.assertEqual(self.sync(made_up.LATER).added, {"desk_log": 1})
        self.assertEqual(self.sync(made_up.LATER).added, {})
        self.assertEqual(len(self.rows_of("desk_log")), 3)

    def test_a_line_that_is_not_json_is_kept_as_its_sha256_and_not_dropped(self):
        with open(str(self.root / "runs/.activity.jsonl"), "a", encoding="utf-8") as stream:
            stream.write("not json at all\n")
        self.assertEqual(self.sync(made_up.LATER).added, {"agent_steps": 1})
        self.assertEqual(self.bodies_of("agent_steps")[-1], {"shape": 2, "unreadable_line_sha256": made_up.sha_of("not json at all")})

    def test_a_record_a_run_rewrote_becomes_a_new_row_that_replaces_the_earlier_one(self):
        before = self.rows()
        evidence = json.loads(json.dumps(made_up.EVIDENCE))
        evidence["checks"][0]["items"][0]["state"] = "completed"
        self.write_json("runs/practice/evidence.json", evidence)
        self.write("runs/practice/drafts/Broker.md", "# Escalation draft: Broker\nrewritten\n")
        again = self.sync(made_up.LATER)
        self.assertEqual(again.added, {"flags": 1, "drafts": 1})
        old_flag = next(row for row in before if row.table_name == "flags" and row.record_key.endswith(made_up.kept_id("3:UBS")))
        old_draft = next(row for row in before if row.table_name == "drafts" and row.record_key.endswith("Broker.md"))
        new_flag, new_draft = self.rows()[-2:]
        self.assertEqual((new_flag.table_name, new_flag.record_key, new_flag.replaces), ("flags", old_flag.record_key, old_flag.seq))
        self.assertEqual((new_draft.table_name, new_draft.record_key, new_draft.replaces), ("drafts", old_draft.record_key, old_draft.seq))
        self.assertEqual(json.loads(new_flag.body)["state"], "completed")
        self.assertEqual(self.rows()[:20], before)                 # the earlier rows are exactly as they were
        self.assertEqual(new_flag.recorded_at, "2026-11-04T09:00:00Z")

    def test_a_first_version_replaces_nothing(self):
        self.assertEqual({row.replaces for row in self.rows()}, {0})

    def test_going_back_to_an_earlier_text_is_a_new_row_too(self):
        original = (self.root / "runs/practice/drafts/Broker.md").read_text(encoding="utf-8")
        self.write("runs/practice/drafts/Broker.md", "changed\n")
        self.sync(made_up.LATER)
        self.write("runs/practice/drafts/Broker.md", original)
        self.sync(made_up.LATER)
        broker = [row for row in self.rows_of("drafts") if row.record_key.endswith("Broker.md")]
        self.assertEqual([json.loads(row.body)["sha256"] for row in broker], [made_up.sha_of(text) for text in (original, "changed\n", original)])
        self.assertEqual([row.replaces for row in broker], [0, broker[0].seq, broker[1].seq])

    def test_a_new_run_of_the_day_adds_its_own_rows_and_the_earlier_run_moves_to_history_without_being_added_twice(self):
        archive = self.root / "runs/practice/history" / made_up.RUN
        archive.mkdir(parents=True)
        (self.root / "runs/practice/run.json").replace(archive / "run.json")
        (self.root / "runs/practice/evidence.json").replace(archive / "evidence.json")
        newer = dict(made_up.RUN_RECORD, run_id=made_up.LATER_RUN, started_at="2026-11-04T14:00:00Z", finished_at="2026-11-04T14:00:02Z")
        self.write_json("runs/practice/run.json", newer)
        self.write_json("runs/practice/evidence.json", made_up.EVIDENCE)
        again = self.sync(made_up.LATER)
        self.assertEqual(again.added["runs"], 1)
        self.assertEqual((again.added["flags"], again.added["read_receipts"], again.added["drafts"]), (2, 2, 2))
        self.assertEqual({row.replaces for row in self.rows()}, {0})       # a new run is a new record, not a rewrite
        self.assertEqual(self.sync(made_up.LATER).added, {})              # and the archived run is the run already on record
        self.assertEqual(len(self.rows_of("runs")), 2)

    def test_a_run_that_was_archived_before_it_was_ever_synced_is_still_taken_in(self):
        other = self.tmp / "other"
        other.mkdir()
        archive = other / "runs/practice/history" / made_up.RUN
        archive.mkdir(parents=True)
        (archive / "run.json").write_text(json.dumps(made_up.RUN_RECORD), encoding="utf-8")
        (archive / "evidence.json").write_text(json.dumps(made_up.EVIDENCE), encoding="utf-8")
        added = history.sync(other, now=made_up.NOW).added
        self.assertEqual(added, {"runs": 1, "read_receipts": 2, "flags": 2})

    def test_an_open_issue_a_person_edited_and_a_limit_changed_by_hand_are_rewrites(self):
        self.write_json("memory/practice.json", {"day": "practice", "example": True, "open_issues": [dict(made_up.ISSUE, text="Edited.")]})
        thresholds = json.loads(json.dumps(made_up.THRESHOLDS))
        thresholds["borrow"]["min_approval_ratio"] = 0.5            # the value changed and the note did not: not by `set`
        self.write_json("config/thresholds.json", thresholds)
        again = self.sync(made_up.LATER)
        self.assertEqual(again.added, {"open_issues": 1, "limit_changes": 1})
        self.assertTrue(all(row.replaces > 0 for row in self.rows()[-2:]))

    def test_a_limit_set_again_is_a_new_change_and_not_a_rewrite(self):
        thresholds = json.loads(json.dumps(made_up.THRESHOLDS))
        thresholds["borrow"].update(min_approval_ratio=0.9, _source="Set by Ana Silva at 2026-11-04T08:30:00Z. Why: tighter.")
        self.write_json("config/thresholds.json", thresholds)
        self.assertEqual(self.sync(made_up.LATER).added, {"limit_changes": 1})
        self.assertEqual(self.rows()[-1].replaces, 0)
        self.assertEqual(len(self.rows_of("limit_changes")), 3)


class WhatCannotBeRead(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()

    def test_a_damaged_file_is_said_and_the_rest_still_goes_in_and_it_goes_in_once_it_is_whole(self):
        self.write("runs/practice/approvals.json", "[{ not json")
        first = self.sync()
        self.assertEqual(len(first.problems), 1)
        self.assertIn("runs/practice/approvals.json cannot be read", first.problems[0])
        self.assertIn("decisions", first.problems[0])
        self.assertEqual(first.added["decisions"], 2)                         # the confirmation and the hold
        self.write_json("runs/practice/approvals.json", [made_up.APPROVAL])
        second = self.sync(made_up.LATER)
        self.assertEqual((second.added, second.problems), ({"decisions": 1}, ()))

    def test_a_file_that_is_not_a_list_of_decisions_is_said_and_not_read_as_empty(self):
        self.write_json("runs/practice/approvals.json", {"draft": "Broker.md"})
        self.assertIn("approvals.json", self.sync().problems[0])

    def test_evidence_with_no_run_record_beside_it_is_said_and_not_added(self):
        (self.root / "runs/practice/run.json").unlink()
        result = self.sync()
        self.assertTrue(any("run.json" in problem and "evidence" in problem for problem in result.problems))
        self.assertEqual((result.added.get("flags"), result.added.get("drafts"), result.added.get("runs")), (None, None, None))

    def test_a_record_whose_numbers_are_not_json_is_said_and_not_stored(self):
        self.write("runs/practice/run.json", '{"run_id": "r1", "totals": NaN}')
        self.assertTrue(any("run.json cannot be read" in problem for problem in self.sync().problems))

    def test_a_missing_folder_is_not_a_problem(self):
        bare = self.tmp / "bare"
        bare.mkdir()
        result = history.sync(bare, now=made_up.NOW)
        self.assertEqual((result.added, result.total, result.problems), ({}, 0, ()))


class TheFolderIsASetting(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()

    def test_by_default_the_history_is_the_history_folder_under_the_root(self):
        self.sync()
        self.assertEqual(self.folder(), self.root / "history")
        self.assertTrue((self.root / "history" / "history.db").is_file())

    def test_a_relative_folder_is_taken_from_the_root(self):
        self.write_json("config/history.json", {"_about": "where the history lives", "folder": "var/records"})
        self.sync()
        self.assertTrue((self.root / "var" / "records" / "history.db").is_file())
        self.assertFalse((self.root / "history").exists())

    def test_an_absolute_folder_is_used_as_it_is(self):
        elsewhere = self.tmp / "firm-disk" / "history"
        self.write_json("config/history.json", {"folder": str(elsewhere)})
        self.sync()
        self.assertTrue((elsewhere / "history.db").is_file())

    def test_a_settings_file_that_cannot_be_used_is_never_read_as_the_default(self):
        for text in ("{ not json", "[]", '{"folder": ""}', '{"folder": 7}', "{}"):
            with self.subTest(text=text):
                self.write("config/history.json", text)
                with self.assertRaises(HistoryError) as refused:
                    self.sync()
                self.assertIn("config/history.json", str(refused.exception))
        self.assertFalse((self.root / "history").exists())


class RowsAreOnlyEverAdded(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        self.make_the_morning()
        self.sync()
        self.before = self.rows()

    def refused(self, statement, *values):
        with self.assertRaises(sqlite3.DatabaseError) as raised:
            self.sql(statement, *values)
        self.assertIn("only takes new rows", str(raised.exception))
        self.assertEqual(self.rows(), self.before)

    def test_update_is_refused(self):
        self.refused("UPDATE history SET body = '{}' WHERE seq = 1")
        self.refused("UPDATE history SET hash = 'x'")

    def test_delete_is_refused(self):
        self.refused("DELETE FROM history WHERE seq = 20")
        self.refused("DELETE FROM history")

    def test_a_row_cannot_be_written_over_by_inserting_one_in_its_place(self):
        insert = ("%s INTO history (seq, table_name, record_key, recorded_at, source, body, prev_hash, hash, replaces) "
                  "VALUES (5, 'flags', 'k', 't', 's', '{}', 'p', 'h', 0)")
        self.refused(insert % "INSERT OR REPLACE")
        self.refused(insert % "REPLACE")
        self.refused(insert % "INSERT")

    def test_a_second_version_of_the_same_record_cannot_be_written_twice(self):
        flag = next(row for row in self.before if row.table_name == "flags")
        statement = ("INSERT OR REPLACE INTO history (seq, table_name, record_key, recorded_at, source, body, prev_hash, hash, replaces) "
                     "VALUES (99, ?, ?, 't', 's', '{}', 'p', 'h', 0)")
        self.refused(statement, flag.table_name, flag.record_key)

    def test_the_tables_definition_is_one_plain_part_and_two_that_are_sqlite_only(self):
        sections = history.schema_sections()
        self.assertEqual(list(sections), ["tables (portable)", "pragmas (SQLite only)", "triggers and views (SQLite only)"])
        portable = sections["tables (portable)"]
        for word in ("TRIGGER", "PRAGMA", "json_extract", "AUTOINCREMENT", "sqlite"):
            self.assertNotIn(word.lower(), portable.lower(), word)
        self.assertIn("UNIQUE (table_name, record_key, replaces)", portable)
        self.assertIn("PRIMARY KEY", portable)
        self.assertEqual(portable.count("CREATE TABLE"), 1)

    def test_each_table_can_be_read_by_its_plain_columns_through_its_view(self):
        wanted = {
            "read_receipts": ("file", "rows", "fingerprint", "read_at", "as_of", "run"),
            "runs": ("day", "run", "phase", "started_at", "finished_at", "as_of", "settings_fingerprint"),
            "flags": ("run", "check_id", "item_id", "state", "file", "line", "row_sha256", "owner", "limit_used", "shape"),
            "drafts": ("owner", "name", "sha256", "length", "run", "shape"),
            "decisions": ("day", "kind", "decision", "subject", "who", "role", "decided_at", "seal"),
            "agent_runs": ("day", "mode", "runtime", "outcome", "session_id", "cost_usd"),
            "agent_steps": ("ts", "session", "tool", "path", "summary_sha256", "blocked", "reason_sha256"),
            "desk_log": ("ts", "origin", "actor", "kind", "text_sha256", "blocked", "day"),
            "open_issues": ("day", "issue_id", "text_sha256", "recheck_before", "approved_by", "approved_at"),
            "feedback_cases": ("day", "kind", "file", "notes", "sha256"),
            "skill_versions": ("skill", "version", "previous", "because_of", "tests_passed", "tests_summary", "accepted_by", "role", "at"),
            "limit_changes": ("setting", "value", "set_by", "set_at", "why_sha256", "file"),
        }
        self.assertEqual(sorted(wanted), sorted(made_up.TABLES))
        for table, columns in wanted.items():
            with self.subTest(table=table):
                shown = self.sql("SELECT %s FROM %s" % (", ".join(columns), table))
                self.assertEqual(len(shown), made_up.ROWS_OF_THE_MORNING[table])
        self.assertEqual(self.sql("SELECT file, rows, fingerprint, as_of FROM read_receipts ORDER BY seq")[0],
                         ("alerts_check.csv", 5, "ae8b1c183cf6", "07:45"))
        self.assertEqual(self.sql("SELECT item_id, state, file, line, owner FROM flags ORDER BY seq")[0],
                         (made_up.kept_id("3:UBS"), "missing_evidence", "borrow_check.csv", 3, "Broker"))
        self.assertEqual(self.sql("SELECT who, role, seal FROM decisions ORDER BY seq")[0], ("Ana Silva", "aomc_analyst", "a" * 64))
        self.assertEqual(self.sql("SELECT skill, version, tests_passed, accepted_by FROM skill_versions")[0],
                         ("borrow-followup", "7c2e9a1f" * 8, 1, "Ana Silva"))


class TwoSyncsAtOnce(made_up.MadeUpRepo):
    def test_each_record_goes_in_once_however_many_syncs_run_together(self):
        self.make_the_morning()
        self.write_lines("runs/.activity.jsonl", [dict(made_up.STEP_LINES[0], summary="step %d" % number) for number in range(400)])
        ready = threading.Barrier(4)
        results, failures = [], []

        def work():
            ready.wait()
            try:
                results.append(self.sync())
            except Exception as problem:  # noqa: BLE001 - the test reports whatever a sync raised
                failures.append(problem)

        threads = [threading.Thread(target=work) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(60)
        self.assertEqual(failures, [])
        self.assertEqual(len(results), 4)
        self.assertEqual(len(self.rows()), 18 + 400)
        self.assertEqual(sum(sum(result.added.values()) for result in results), 18 + 400)
        verdict = history.verify(self.root)
        self.assertEqual((verdict.rows, verdict.problems), (418, ()))


class WritingAFileThatIsNeverReplaced(support.TempCase):
    def test_a_new_file_is_written_whole_and_an_old_one_is_never_touched(self):
        path = self.tmp / "sealed.jsonl"
        atomic.write_new(path, "first\n")
        self.assertEqual(path.read_text(encoding="utf-8"), "first\n")
        with self.assertRaises(FileExistsError):
            atomic.write_new(path, "second\n")
        self.assertEqual(path.read_text(encoding="utf-8"), "first\n")
        self.assertEqual(sorted(entry.name for entry in self.tmp.iterdir()), ["sealed.jsonl"])      # no half-written file is left beside it


class EveryFieldTheEngineWritesIsAccountedFor(support.TempCase):
    """The history takes in what it knows. A field the engine adds tomorrow must be chosen for it or left out on purpose, here."""

    def test_every_key_of_run_json_and_of_an_item_is_stored_or_left_out_on_purpose(self):
        self.copy_scenario("lab_day")
        code, _ = self.cli("run", "lab_day")
        self.assertEqual(code, 0)
        run = json.loads((self.runs / "lab_day" / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(set(run), set(history_sources.RUN_FIELDS.values()) | set(history_sources.RUN_LEFT_OUT))
        sheet = json.loads((self.runs / "lab_day" / "evidence.json").read_text(encoding="utf-8"))
        seen = {key for check in sheet["checks"] for item in check["items"] for key in item}
        known = set(history_sources.FLAG_FIELDS.values()) | set(history_sources.ITEM_LEFT_OUT) | {"evidence", "rule"}
        self.assertEqual(seen - known, set())
        self.assertEqual(known - seen, set())


if __name__ == "__main__":
    unittest.main()
