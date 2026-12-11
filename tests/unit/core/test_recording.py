"""The engine's one way to change a record file: one change at a time, in every program that writes it, and checked before it is written.

A record (approvals.json, confirmations.json, board_decisions.json, people.json, a limit's file) is read, added to and written back
whole. These tests start two real programs at once on one record, and they look at what is on file afterwards: nothing may be lost."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import support
from premarket.review import approve, board
from premarket.core import people

TIMES = 40
WRITER = """
import sys
from pathlib import Path
from premarket.review import {module}
folder, draft, name = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
for number in range({times}):
    {call}
"""


class OneRecordAtATime(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="premarket_recording_")).resolve()
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        self.runs = self.tmp / "runs"
        self.folder = self.runs / "practice"
        (self.folder / "drafts").mkdir(parents=True)
        self.draft = self.folder / "drafts" / "Broker.md"
        self.draft.write_text("# To Broker\n\nOne line.\n", encoding="utf-8")

    def two_programs(self, module, call):
        """Two programs, each making TIMES changes to the record at once. Answers what each printed on stderr."""
        script = WRITER.format(module=module, times=TIMES, call=call)
        programs = [subprocess.Popen([sys.executable, "-c", script, str(self.folder), str(self.draft), name], cwd=str(support.REPO_ROOT),
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for name in ("Ana Ruiz", "Ola Trader")]
        for program in programs:
            _, err = program.communicate(timeout=120)
            self.assertEqual((program.returncode, err), (0, ""))

    def test_two_programs_deciding_on_drafts_lose_no_decision(self):
        self.two_programs("approve", "approve.record_decision(folder, draft, name, note=str(number))")
        records = json.loads((self.folder / "approvals.json").read_text(encoding="utf-8"))
        self.assertEqual(len(records), 2 * TIMES)
        for name in ("Ana Ruiz", "Ola Trader"):
            self.assertEqual([int(r["note"]) for r in records if r["by"] == name], list(range(TIMES)))

    def test_two_programs_holding_and_trading_lose_no_decision(self):
        self.two_programs("board", "board.record_decision(folder, folder, 'XLON', 'hold', name, 'execution_trader')")
        self.assertEqual(len(json.loads((self.folder / "board_decisions.json").read_text(encoding="utf-8"))), 2 * TIMES)

    def test_a_lock_file_is_never_in_the_config_or_the_day_but_under_the_runs_folder(self):
        approve.record_decision(self.folder, self.draft, "Ana Ruiz")
        found = sorted(path.relative_to(self.tmp).as_posix() for path in self.tmp.rglob("*") if path.is_file() and "lock" in path.name)
        self.assertEqual(found, ["runs/.locks/practice-approvals.json.lock"])

    def test_a_check_that_refuses_lets_the_next_change_in_and_writes_nothing(self):
        before = (self.folder / "approvals.json").exists()
        with self.assertRaises(approve.DraftChanged):
            approve.record_decision(self.folder, self.draft, "Ana Ruiz", expected_sha256="0" * 64)
        self.assertEqual((self.folder / "approvals.json").exists(), before)
        approve.record_decision(self.folder, self.draft, "Ana Ruiz")         # the lock was let go: this does not wait for ever
        self.assertEqual(len(json.loads((self.folder / "approvals.json").read_text(encoding="utf-8"))), 1)

    def test_a_change_is_checked_whole_before_anything_is_written_and_the_write_is_all_that_is_left(self):
        with approve.prepare_decision(self.folder, self.draft, "Ana Ruiz", note="Seen.") as change:
            self.assertEqual((change.record["by"], change.record["note"]), ("Ana Ruiz", "Seen."))
            self.assertFalse((self.folder / "approvals.json").exists())      # checked, not written
            change.write()
        self.assertEqual(json.loads((self.folder / "approvals.json").read_text(encoding="utf-8")), [change.record])

    def test_a_damaged_record_is_never_read_as_empty_and_what_is_on_file_stays(self):
        for name, text in (("approvals.json", '[{"draft": "A.md"'), ("approvals.json", "{}")):
            (self.folder / name).write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                approve.record_decision(self.folder, self.draft, "Ana Ruiz")
            self.assertEqual((self.folder / name).read_text(encoding="utf-8"), text)
        for text in ('[{"market": "XLON"', "{}", "[1, 2]"):
            (self.folder / "board_decisions.json").write_text(text, encoding="utf-8")
            with self.assertRaises(board.BoardError):
                board.record_decision(self.folder, self.folder, "XLON", "hold", "Ola Trader", "execution_trader")
            self.assertEqual((self.folder / "board_decisions.json").read_text(encoding="utf-8"), text)

    def test_a_damaged_people_file_is_never_read_as_nobody_and_nobody_is_saved_over_it(self):
        config = self.tmp / "config"
        config.mkdir()
        for text in ('{"people": [{"name": "Ana Ruiz"', "[]", '{"people": {}}', '{"people": [1]}'):
            (config / "people.json").write_text(text, encoding="utf-8")
            with self.assertRaises(people.DeskError):
                people.read_people(config)
            with self.assertRaises(people.DeskError):
                people.write_person(config, {"name": "Zoe", "role": "engineer", "codes": True, "set_at": "x"})
            self.assertEqual((config / "people.json").read_text(encoding="utf-8"), text)
        (config / "people.json").unlink()
        self.assertEqual(people.read_people(config), [])       # no file is still nobody


if __name__ == "__main__":
    unittest.main()
