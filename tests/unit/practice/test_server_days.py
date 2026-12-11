"""The days: meta, the files of a day, and the cells a person may change."""
from __future__ import annotations

import csv
import io
import json
import unittest

from server_support import ServerCase, fake_claude
from premarket.core import states

APPROVED = "BorrowUtilisationStats.ApprovedBorrowDollars"
REQUESTED = "BorrowUtilisationStats.RequestedBorrowDollars"


class Meta(ServerCase):
    def test_meta_has_the_app_the_workflow_the_days_the_agent_and_the_card(self):
        meta = self.get("/api/meta").json
        self.assertEqual(sorted(meta), ["app", "card", "claude", "clock_utc", "owners", "practice_day", "scenarios", "states", "workflow"])
        self.assertEqual(meta["states"], states.ALL_STATES)      # the outcomes, in states.py's order: the app copies none of them
        self.assertEqual((meta["practice_day"], meta["clock_utc"]), ("practice", "07:45"))
        self.assertEqual(meta["app"], {"name": "Pre-market agent", "version": "0.2.0", "folder": "repo"})
        self.assertEqual(len(meta["workflow"]["steps"]), 16)
        self.assertEqual([step["n"] for step in meta["workflow"]["steps"]], list(range(1, 17)))
        for key in ("n", "key", "block", "name", "who", "plain", "command", "writes", "dies_without", "production"):
            self.assertIn(key, meta["workflow"]["steps"][0])
        blocks = meta["workflow"]["blocks"]
        self.assertEqual([(block["n"], block["id"]) for block in blocks], [(1, 1), (2, 2), (3, 3)])
        self.assertEqual(meta["workflow"]["steps"], json.loads((self.repo / "workflow.json").read_text())["steps"])
        self.assertEqual(meta["card"], json.loads((self.repo / "agent.json").read_text()))
        self.assertEqual(meta["claude"], {"available": False})

    def test_the_owners_an_answer_key_can_name_are_the_ones_the_routing_table_has_in_its_order(self):
        routes = json.loads((self.repo / "config/routing.json").read_text())["routes"].values()
        owners = self.get("/api/meta").json["owners"]
        self.assertEqual(owners, list(dict.fromkeys(route["owner"] for route in routes)))
        self.assertEqual(len(owners), len(set(owners)))
        self.assertIn("Platform Support", owners)

    def test_no_owners_are_listed_when_the_routing_table_cannot_be_read(self):
        (self.repo / "config/routing.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(self.get("/api/meta").json["owners"], [])
        (self.repo / "config/routing.json").write_text('{"routes": [1]}', encoding="utf-8")
        self.assertEqual(self.get("/api/meta").json["owners"], [])

    def test_the_days_are_listed_with_what_a_trader_needs(self):
        days = {day["name"]: day for day in self.get("/api/meta").json["scenarios"]}
        self.assertEqual(sorted(days), ["best_case", "held_out", "lab_day", "practice", "sample_day", "worst_case", "worst_case_t2"])
        self.assertEqual(days["practice"], {"name": "practice", "csv_files": 22, "trading_date": "2026-11-04",
                                            "about": "The practice morning: the 22 sample files as they arrived, every market judged at one time"})
        self.assertTrue(all(day["csv_files"] == 22 for day in days.values()))

    def test_claude_is_found_when_it_is_on_the_machine(self):
        program = fake_claude(self.tmp / "bin", [])
        self.addCleanup(self.running.stop)
        self.app.agent.executable = str(program)
        self.assertEqual(self.get("/api/meta").json["claude"], {"available": True})

    def test_a_missing_workflow_file_is_said_plainly(self):
        (self.repo / "workflow.json").unlink()
        answer = self.get("/api/meta")
        self.assertEqual(answer.status, 503)
        self.assertEqual(answer.error["code"], "workflow_missing")


class Files(ServerCase):
    def test_a_day_lists_its_22_csv_files_then_its_notes(self):
        files = self.get("/api/scenarios/lab_day/files").json["files"]
        self.assertEqual(len(files), 25)
        self.assertEqual([f["kind"] for f in files].count("csv"), 22)
        self.assertEqual([f["kind"] for f in files[:22]], ["csv"] * 22)
        borrow = next(f for f in files if f["path"] == "borrow_check.csv")
        self.assertEqual(borrow, {"path": "borrow_check.csv", "kind": "csv", "rows": 5, "columns": 3})
        handover = next(f for f in files if f["path"] == "context/handover.md")
        self.assertEqual(handover, {"path": "context/handover.md", "kind": "text", "lines": 20})
        self.assertEqual(sorted(f["path"] for f in files if f["kind"] == "text"),
                         ["context/handover.md", "context/releases.md", "context/run_context.json"])

    def test_a_csv_opens_as_a_table_with_the_lines_an_editor_shows(self):
        answer = self.get("/api/scenarios/lab_day/file?path=borrow_check.csv").json
        self.assertEqual(answer["header"], ["PrimeBrokerBankName", REQUESTED, APPROVED])
        self.assertEqual(answer["rows"][0], {"line": 2, "cells": ["Goldman Sachs", "125000000", "118500000"]})
        self.assertEqual(answer["rows"][3], {"line": 5, "cells": ["UBS", "42000000", ""]})   # empty stays empty
        self.assertEqual([row["line"] for row in answer["rows"]], [2, 3, 4, 5, 6])
        extractor = self.get("/api/scenarios/lab_day/file?path=position_extractor.csv").json
        self.assertEqual(extractor["rows"][0]["cells"][0], "00012345")   # leading zeros stay

    def test_a_note_opens_as_lines(self):
        answer = self.get("/api/scenarios/lab_day/file?path=context/handover.md").json
        self.assertEqual(answer["kind"], "text")
        self.assertEqual(answer["lines"], (self.repo / "inputs/lab_day/context/handover.md").read_text().splitlines())

    def test_a_quoted_cell_that_spans_two_lines_keeps_the_line_of_its_first_line(self):
        path = self.repo / "inputs/practice/borrow_check.csv"
        path.write_text('name,a,b\nx,"one\ntwo",3\ny,4,5\n', encoding="utf-8")
        rows = self.get("/api/scenarios/practice/file?path=borrow_check.csv").json["rows"]
        self.assertEqual([(r["line"], r["cells"]) for r in rows], [(2, ["x", "one\ntwo", "3"]), (4, ["y", "4", "5"])])
        from premarket.core.csvio import read_table      # the engine reads the same lines
        self.assertEqual([row.line for row in read_table(path)], [2, 4])

    def test_a_file_the_app_cannot_read_as_text_is_said_plainly(self):
        (self.repo / "inputs/practice/borrow_check.csv").write_bytes(b"a,b\n\xff\xfe,2\n")
        answer = self.get("/api/scenarios/practice/file?path=borrow_check.csv")
        self.assertEqual((answer.status, answer.error["code"]), (409, "not_text"))
        listing = self.get("/api/scenarios/practice/files").json["files"]
        self.assertIsNone(next(f for f in listing if f["path"] == "borrow_check.csv")["rows"])


    def test_a_file_the_csv_reader_cannot_read_is_said_plainly_too(self):
        (self.repo / "inputs/practice/borrow_check.csv").write_bytes(b'a,b\n"' + b"x" * 200000 + b'",2\n')
        answer = self.get("/api/scenarios/practice/file?path=borrow_check.csv")
        self.assertEqual((answer.status, answer.error["code"]), (409, "not_text"))
        listing = self.get("/api/scenarios/practice/files")
        self.assertEqual(listing.status, 200, listing.text)
        self.assertIsNone(next(f for f in listing.json["files"] if f["path"] == "borrow_check.csv")["rows"])

    def test_a_trading_hours_file_the_csv_reader_cannot_read_leaves_the_days_listed(self):
        (self.repo / "inputs/practice/trading_hours.csv").write_bytes(b'a,b\n"' + b"x" * 200000 + b'",2\n')
        (self.repo / "inputs/practice/context/run_context.json").unlink()      # the trading date is then asked of the file
        answer = self.get("/api/meta")
        self.assertEqual(answer.status, 200, answer.text)
        self.assertIsNone(next(day for day in answer.json["scenarios"] if day["name"] == "practice")["trading_date"])

class Cells(ServerCase):
    def setUp(self):
        super().setUp()
        self.path = self.repo / "inputs/practice/borrow_check.csv"

    def edit(self, **change):
        body = {"by": "Ana Silva", "path": "borrow_check.csv", "line": 3, "column": APPROVED, "value": ""}
        body.update(change)
        return self.put("/api/scenarios/practice/cell", body)

    def test_one_cell_changes_and_every_other_byte_stays(self):
        before = self.path.read_text()
        answer = self.edit(value="")
        self.assertEqual(answer.json, {"ok": True, "changed": [{"path": "borrow_check.csv", "line": 3, "column": APPROVED,
                                                                "before": "98000000", "after": ""}]})
        after = self.path.read_text()
        self.assertEqual(before.replace("Morgan Stanley,98000000,98000000", "Morgan Stanley,98000000,"), after)
        self.assertEqual(self.get("/api/scenarios/practice/file?path=borrow_check.csv").json["rows"][1]["cells"],
                         ["Morgan Stanley", "98000000", ""])

    def test_the_engine_sees_the_change(self):
        self.edit(value="")
        self.run_day("practice")
        self.assertEqual(self.items("practice")["3:Morgan Stanley"]["state"], "missing_evidence")

    def test_line_endings_a_byte_order_mark_and_quoting_survive(self):
        raw = b'\xef\xbb\xbfname,a,b\r\n"x, y",1,"q ""z"""\r\nplain,2,3\r\n'
        self.path.write_bytes(raw)
        self.assertEqual(self.edit(path="borrow_check.csv", line=3, column="b", value="9").status, 200)
        self.assertEqual(self.path.read_bytes(), b'\xef\xbb\xbfname,a,b\r\n"x, y",1,"q ""z"""\r\nplain,2,9\r\n')
        self.assertEqual(self.edit(line=2, column="a", value='say "hi", ok').status, 200)
        rows = list(csv.reader(io.StringIO(self.path.read_text(encoding="utf-8-sig"), newline="")))
        self.assertEqual(rows[1], ["x, y", 'say "hi", ok', 'q "z"'])
        self.assertTrue(self.path.read_bytes().startswith(b"\xef\xbb\xbf"))
        self.assertEqual(self.path.read_bytes().count(b"\r\n"), 3)

    def test_a_file_the_csv_reader_cannot_read_is_refused_and_left_as_it_is(self):
        raw = b'a,b\n"' + b"x" * 200000 + b'",2\n'
        self.path.write_bytes(raw)
        answer = self.edit(line=2, column="b", value="5")
        self.assertEqual((answer.status, answer.error["code"]), (409, "cannot_change"))
        self.assertEqual(self.path.read_bytes(), raw)

    def test_a_file_without_a_final_newline_stays_that_way(self):
        self.path.write_bytes(b"a,b\n1,2")
        self.assertEqual(self.edit(line=2, column="b", value="5").status, 200)
        self.assertEqual(self.path.read_bytes(), b"a,b\n1,5")

    def test_a_cell_in_a_row_with_fewer_cells_is_added_in_place(self):
        self.path.write_bytes(b"a,b,c\n1,2\n3,4,5\n")
        self.assertEqual(self.edit(line=2, column="c", value="9").status, 200)
        self.assertEqual(self.path.read_bytes(), b"a,b,c\n1,2,9\n3,4,5\n")

    def test_an_edit_that_changes_nothing_writes_nothing(self):
        before = self.path.stat().st_mtime_ns
        self.edit(value="98000000")
        self.assertEqual(self.path.stat().st_mtime_ns, before)

    def test_a_shipped_day_is_read_only(self):
        before = (self.repo / "inputs/worst_case/borrow_check.csv").read_bytes()
        answer = self.put("/api/scenarios/worst_case/cell", {"by": "Ana Silva", "path": "borrow_check.csv", "line": 3, "column": APPROVED, "value": ""})
        self.assertEqual((answer.status, answer.error["code"]), (403, "read_only"))
        self.assertEqual(answer.error["message"], "This day is read-only.")
        self.assertEqual((self.repo / "inputs/worst_case/borrow_check.csv").read_bytes(), before)

    def test_on_the_practice_morning_only_the_borrow_data_can_change(self):
        alerts = (self.repo / "inputs/practice/alerts_check.csv").read_bytes()
        answer = self.put("/api/scenarios/practice/cell", {"by": "Ana Silva", "path": "alerts_check.csv", "line": 2, "column": "level", "value": "x"})
        self.assertEqual((answer.status, answer.error["code"]), (403, "read_only"))
        self.assertIn("only the borrow data", answer.error["message"])
        self.assertEqual((self.repo / "inputs/practice/alerts_check.csv").read_bytes(), alerts)
        answer = self.put("/api/scenarios/practice/cell", {"by": "Ana Silva", "path": "borrow_check.csv", "line": 5, "column": APPROVED, "value": "41500000"})
        self.assertTrue(answer.json["ok"])
        self.assertEqual(answer.json["changed"][0]["before"], "")
        self.assertIn("UBS,42000000,41500000", (self.repo / "inputs/practice/borrow_check.csv").read_text())

    def test_the_practice_morning_resets_to_how_the_sample_day_came(self):
        original = (self.repo / "inputs/sample_day/borrow_check.csv").read_bytes()
        self.assertEqual((self.repo / "inputs/practice/borrow_check.csv").read_bytes(), original)
        self.put("/api/scenarios/practice/cell", {"by": "Ana Silva", "path": "borrow_check.csv", "line": 5, "column": APPROVED, "value": "41500000"})
        self.assertNotEqual((self.repo / "inputs/practice/borrow_check.csv").read_bytes(), original)
        answer = self.post("/api/scenarios/practice/reset", {"by": "Ana Silva"})
        self.assertEqual(answer.json, {"ok": True, "restored": ["borrow_check.csv"]})
        self.assertEqual((self.repo / "inputs/practice/borrow_check.csv").read_bytes(), original)
        self.assertEqual(self.post("/api/scenarios/practice/reset", {"by": "Ana Silva"}).json["restored"], [])   # nothing to put back
        for other in ("worst_case", "sample_day"):
            refused = self.post("/api/scenarios/%s/reset" % other, {"by": "Ana Silva"})
            self.assertEqual((refused.status, refused.error["code"]), (403, "read_only"), other)

    def test_the_reset_needs_a_name_and_says_who_pressed_it(self):
        self.put("/api/scenarios/practice/cell", {"by": "Ana Silva", "path": "borrow_check.csv", "line": 5, "column": APPROVED, "value": "1"})
        changed = (self.repo / "inputs/practice/borrow_check.csv").read_bytes()
        for body in ({}, {"by": ""}, {"by": "Your name"}):
            answer = self.post("/api/scenarios/practice/reset", body)
            self.assertEqual((answer.status, answer.error["code"]), (400, "name_needed"), body)
        self.assertEqual(self.post("/api/scenarios/practice/reset").status, 400)
        self.assertEqual((self.repo / "inputs/practice/borrow_check.csv").read_bytes(), changed)
        self.post("/api/scenarios/practice/reset", {"by": "Ben Okoye"})
        last = self.get("/api/activity").json["events"][-1]
        self.assertEqual((last["source"], last["actor"], last["scenario"], last["text"]),
                         ("person", "Ben Okoye", "practice", "put the practice morning's borrow data back as it came"))

    def test_the_reset_keeps_the_clock_of_the_practice_morning(self):
        context = (self.repo / "inputs/practice/context/run_context.json").read_bytes()
        self.post("/api/scenarios/practice/reset", {"by": "Ana Silva"})
        self.assertEqual((self.repo / "inputs/practice/context/run_context.json").read_bytes(), context)

    def test_the_reset_says_so_when_the_sample_day_is_not_there_to_copy_from(self):
        (self.repo / "inputs/sample_day/borrow_check.csv").unlink()
        answer = self.post("/api/scenarios/practice/reset", {"by": "Ana Silva"})
        self.assertEqual((answer.status, answer.error["code"]), (409, "no_original"))

    def test_a_bad_cell_request_is_refused_and_says_what_to_fix(self):
        before = self.path.read_bytes()
        cases = [({"line": 1}, "bad_line"), ({"line": 0}, "bad_line"), ({"line": "3"}, "bad_line"), ({"line": True}, "bad_line"),
                 ({"line": 2.5}, "bad_line"), ({"line": 99}, "no_such_cell"), ({"column": "Nope"}, "no_such_cell"),
                 ({"column": ""}, "bad_column"), ({"column": 3}, "bad_column"), ({"value": 5}, "bad_value"),
                 ({"value": None}, "bad_value"), ({"value": "a\nb"}, "bad_value"), ({"value": "x" * 1001}, "bad_value")]
        for change, code in cases:
            answer = self.edit(**change)
            self.assertEqual((answer.status, answer.error["code"]), (400, code), change)
        for path in ("context/handover.md", "nope.csv", 5):      # only the borrow data of the practice morning can change at all
            answer = self.edit(path=path)
            self.assertEqual((answer.status, answer.error["code"]), (403, "read_only"), path)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.api("PUT", "/api/scenarios/practice/cell", [1]).status, 403)

    def test_a_cell_changes_only_under_a_persons_own_name(self):
        before = self.path.read_bytes()
        for by, message in ((None, "Say who makes this change, with your own name. Nothing was changed."),
                            ("", "Say who makes this change, with your own name. Nothing was changed."),
                            ("NAME", "Put your own name, not NAME. Nothing was changed."),
                            ("your name", "Put your own name, not your name. Nothing was changed.")):
            answer = self.edit(by=by)
            self.assertEqual((answer.status, answer.error["code"], answer.error["message"]), (400, "name_needed", message), by)
        self.assertEqual(self.put("/api/scenarios/practice/cell", {"path": "borrow_check.csv", "line": 3, "column": APPROVED,
                                                                   "value": ""}).status, 400)
        too_long = self.edit(by="A" * 81)
        self.assertEqual((too_long.status, too_long.error["code"]), (400, "bad_name_text"))      # the name rule's own refusal (Rulings 4), not "name needed"
        self.assertEqual(self.path.read_bytes(), before)

    def test_the_header_line_cannot_be_edited(self):
        answer = self.edit(line=1, column=APPROVED, value="x")
        self.assertIn("header", answer.error["message"])

    def test_nobody_edits_a_day_the_agent_is_working_on(self):
        program = fake_claude(self.tmp / "bin", [], hold=True)
        self.app.agent.executable = str(program)
        self.run_day("practice")
        self.assertEqual(self.post("/api/agent/start", {"scenario": "practice"}).status, 202)
        self.addCleanup(lambda: (self.tmp / "bin" / "release").write_text("x"))
        answer = self.edit(value="")
        self.assertEqual((answer.status, answer.error["code"]), (409, "agent_busy"))
        self.assertEqual(self.post("/api/runs/practice/engine", {}).status, 409)
        self.assertEqual(self.post("/api/runs/worst_case/engine", {}).status, 200)       # another day is not the agent's


if __name__ == "__main__":
    unittest.main()
