"""`python3 -m premarket history sync | verify | seal`, the short command, the commands that sync the history when they end, and the wall: the
agent cannot run any of it."""
from __future__ import annotations

import json
import shutil
import unittest
from unittest import mock

import guard_support
import history_support as made_up
import support
from premarket.ledger import history
from premarket.cli import shortcuts
from premarket.cli.shortcuts import UsageError


class TheCommand(made_up.MadeUpRepo):
    def history(self, action):
        return support.run_cli("history", action, "--root", str(self.root))

    def setUp(self):
        super().setUp()
        self.make_the_morning()

    def test_sync_says_what_it_added_and_a_second_sync_says_there_was_nothing(self):
        code, text = self.history("sync")
        self.assertEqual(code, 0)
        self.assertIn("Added 20 rows to the history", text)
        self.assertIn("flags 2", text)
        self.assertIn("runs 1", text)
        code, text = self.history("sync")
        self.assertEqual(code, 0)
        self.assertIn("Nothing new to add. The history holds 20 rows.", text)

    def test_sync_says_every_file_it_could_not_read_and_exits_1(self):
        self.write("runs/practice/approvals.json", "[{ not json")
        code, text = self.history("sync")
        self.assertEqual(code, 1)
        self.assertIn("runs/practice/approvals.json cannot be read", text)
        self.assertIn("Added 19 rows", text)

    def test_verify_says_the_history_is_intact_with_its_row_count_and_exits_0(self):
        self.history("sync")
        code, text = self.history("verify")
        self.assertEqual((code, text.strip()), (0, "History intact: 20 rows."))

    def test_verify_says_the_first_row_where_it_breaks_and_exits_1(self):
        self.history("sync")
        self.sql("DROP TRIGGER history_refuses_update")
        self.sql("UPDATE history SET source = 'elsewhere' WHERE seq = 4")
        code, text = self.history("verify")
        self.assertEqual(code, 1)
        self.assertIn("History is not intact.", text)
        self.assertIn("Row 4", text)
        self.assertNotIn("History intact", text)

    def test_verify_with_no_history_says_so_and_exits_1(self):
        code, text = self.history("verify")
        self.assertEqual(code, 1)
        self.assertIn("There is no history yet", text)
        self.assertIn("history sync", text)

    def test_seal_says_the_file_it_wrote_and_a_second_seal_says_there_was_nothing_new(self):
        self.history("sync")
        code, text = self.history("seal")
        self.assertEqual(code, 0)
        self.assertIn("Sealed rows 1 to 20", text)
        self.assertIn("0000000001-0000000020.jsonl", text)
        code, text = self.history("seal")
        self.assertEqual(code, 0)
        self.assertIn("Nothing new to seal", text)
        self.assertEqual(self.history("verify")[1].splitlines()[0], "History intact: 20 rows.")

    def test_seal_of_a_history_that_is_not_intact_exits_1_and_writes_nothing(self):
        self.history("sync")
        self.sql("DROP TRIGGER history_refuses_delete")
        code, text = self.history("seal")
        self.assertEqual(code, 1)
        self.assertIn("not intact", text)
        self.assertFalse((self.folder() / "sealed").exists())

    def test_a_settings_file_that_cannot_be_used_stops_sync_and_seal_with_exit_2_and_says_which_file(self):
        self.write("config/history.json", "{ not json")
        for action in ("sync", "seal"):
            code, text = self.history(action)
            self.assertEqual(code, 2, action)
            self.assertIn("config/history.json", text)

    def test_a_word_that_is_not_a_history_command_is_refused(self):
        code, _ = support.run_cli("history", "erase", "--root", str(self.root))
        self.assertEqual(code, 2)
        self.assertFalse((self.root / "history").exists())


class TheShortCommand(support.TempCase):
    def test_each_word_runs_the_real_command_and_shows_it(self):
        for action in ("sync", "verify", "seal"):
            plan = shortcuts.plan_for("history", [action])
            self.assertEqual(plan.shown(), ["python3 -m premarket history %s" % action])

    def test_no_word_or_another_word_is_a_mistake_said_in_plain_words(self):
        for rest in ([], ["erase"], ["sync", "verify"]):
            with self.assertRaises(UsageError):
                shortcuts.plan_for("history", rest)

    def test_it_is_in_the_menu_under_keep_it_alive_and_has_its_help(self):
        self.assertIn("history", dict(shortcuts.GROUPS)["Keep it alive"])
        self.assertIn("history sync|verify|seal", shortcuts.menu_text())
        self.assertIn("python3 -m premarket history sync", shortcuts.help_text("history"))


class TheAgentCannotRunIt(support.TempCase):
    COMMANDS = ("python3 -m premarket history sync", "python3 -m premarket history verify", "python3 -m premarket history seal",
                "python3 -m premarket history", "python -m premarket history sync", "./pm history sync")

    def test_the_guards_list_of_engine_commands_does_not_have_it(self):
        guard = support.load_guard()
        self.assertIsNotNone(guard.ALLOWED_SHELL.fullmatch("python3 -m premarket checks"))      # this is the list the agent is held to
        for command in self.COMMANDS:
            with self.subTest(command=command):
                self.assertIsNone(guard.ALLOWED_SHELL.fullmatch(command))

    def test_the_hook_refuses_each_one_and_every_way_to_write_into_the_history(self):
        for command in self.COMMANDS:
            with self.subTest(command=command):
                code, reason = guard_support.decide("Bash", command=command, headless=True)
                self.assertEqual(code, 2)
                self.assertIn("only the engine commands may run", reason)
        for path in ("history/history.db", "history/sealed/0000000001-0000000002.jsonl", "config/history.json"):
            with self.subTest(path=path):
                self.assertEqual(guard_support.decide("Write", file_path=path, content="x", headless=True)[0], 2)


class TheCommandsThatWriteAlsoSyncTheHistory(support.TempCase):
    """`run`, `recheck`, `approve`, `confirm` and `set` add what they wrote to the history when they end, and never change their own exit code."""

    def setUp(self):
        super().setUp()
        self.copy_scenario("lab_day")

    def rows(self, table=None):
        with history.open_store(history.history_folder(self.tmp), create=False, read_only=True) as store:
            return [row for row in store.rows() if table in (None, row.table_name)]

    def test_run_adds_the_run_its_receipts_and_one_flag_for_every_item(self):
        self.assertEqual(self.cli("run", "lab_day")[0], 0)
        record = json.loads((self.runs / "lab_day" / "run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(self.rows("runs")), 1)
        self.assertEqual(len(self.rows("read_receipts")), len(record["inputs"]))
        self.assertEqual(len(self.rows("flags")), record["totals"]["items"])
        self.assertEqual(history.verify(self.tmp).problems, ())

    def test_run_twice_adds_the_second_run_and_the_first_one_is_not_added_again(self):
        self.cli("run", "lab_day")
        first = len(self.rows())
        flags = len(self.rows("flags"))
        self.cli("run", "lab_day")
        self.assertEqual(len(self.rows("runs")), 2)
        self.assertEqual(len(self.rows("flags")), 2 * flags)
        self.assertGreater(len(self.rows()), first)
        self.assertEqual(history.verify(self.tmp).problems, ())

    def test_recheck_adds_what_it_wrote(self):
        self.cli("run", "lab_day")
        before = len(self.rows())
        (self.runs / "lab_day" / "drafts").mkdir()
        (self.runs / "lab_day" / "drafts" / "Broker.md").write_text("To: Broker\n", encoding="utf-8")
        code, _ = self.cli("recheck", "lab_day")
        self.assertIn(code, (0, 1))
        self.assertEqual(len(self.rows("drafts")), 1)       # the draft that stood in the folder is on record once recheck has run
        self.assertGreater(len(self.rows()), before)

    def test_approve_and_confirm_add_the_decision_with_the_seal_the_person_read(self):
        downgrade = {"item_id": "5:Example", "engine_state": "discrepancy", "finding_id": "F5",
                     "explanation": "A planned restart, written in the handover.", "citations": []}
        drafts = self.runs / "lab_day" / "drafts"
        drafts.mkdir(parents=True)
        (drafts / "Broker.md").write_text("To: Broker\nUBS has not answered.\n", encoding="utf-8")
        support.passed_cite_check(self.runs, "lab_day", self.inputs, explained=[downgrade])
        self.assertEqual(self.cli("confirm", "lab_day", "5:Example", "--by", "Ana")[0], 0)
        self.assertEqual(self.cli("approve", "lab_day", "Broker.md", "--by", "Ana")[0], 0)
        confirmation, approval = [json.loads(row.body) for row in self.rows("decisions")]
        self.assertEqual((confirmation["kind"], confirmation["decision"], confirmation["who"]), ("explanation", "confirmed", "Ana"))
        self.assertEqual((approval["kind"], approval["decision"], approval["subject"]), ("draft", "approved", "Broker.md"))
        self.assertEqual(len(approval["seal"]), 64)

    def test_set_adds_the_limit_change_with_who_and_when_and_why_as_a_sha256(self):
        shutil.copytree(str(support.REPO_ROOT / "config"), str(self.tmp / "config"))
        code, _ = support.run_cli("set", "borrow.min_approval_ratio", "0.9", "--by", "Ana Silva", "--why", "tighter",
                                  "--config", str(self.tmp / "config" / "thresholds.json"))
        self.assertEqual(code, 0)
        changes = [json.loads(row.body) for row in self.rows("limit_changes")]
        borrow = next(change for change in changes if change["setting"] == "borrow.min_approval_ratio")
        self.assertEqual((borrow["value"], borrow["set_by"], borrow["why_sha256"]), (0.9, "Ana Silva", made_up.sha_of("tighter")))
        self.assertNotIn("why", borrow)

    def test_a_history_that_cannot_be_updated_is_said_and_the_command_keeps_its_own_exit_code(self):
        (self.tmp / "config").mkdir()
        (self.tmp / "config" / "history.json").write_text("{ not json", encoding="utf-8")
        code, text = self.cli("run", "lab_day")
        self.assertEqual(code, 0)
        self.assertIn("The history was not updated", text)
        self.assertIn("config/history.json", text)
        self.assertIn("history sync", text)
        self.assertTrue((self.runs / "lab_day" / "run.json").is_file())

    def test_a_command_that_could_not_do_its_work_does_not_touch_the_history(self):
        code, _ = self.cli("run", "no_such_day")
        self.assertEqual(code, 2)
        self.assertFalse((self.tmp / "history").exists())

    def test_a_runs_folder_that_is_not_called_runs_is_not_a_repos_and_nothing_is_synced(self):
        elsewhere = self.tmp / "output"
        code, _ = support.run_cli("run", "lab_day", "--inputs-dir", str(self.inputs), "--runs-dir", str(elsewhere),
                                  "--config", support.config_with(support.ACCEPTANCE_SETTINGS))
        self.assertEqual(code, 0)
        self.assertTrue((elsewhere / "lab_day" / "run.json").is_file())
        self.assertFalse((self.tmp / "history").exists())


class TheOutcomeAnyCallerCanUse(made_up.MadeUpRepo):
    """`history.sync_safely(root)` is what the end of a command, a scheduled job and the App all use: it never raises, and it gives the
    outcome with the sentences to say, so every caller says the same words. `catch_up` says them on stderr."""

    def test_a_sync_that_went_through_says_what_it_added_and_has_nothing_to_say(self):
        self.make_the_morning()
        outcome = history.sync_safely(self.root)
        self.assertTrue(outcome.updated)
        self.assertEqual(outcome.sentences, ())
        self.assertEqual((outcome.synced.total, outcome.synced.added["flags"]), (20, 2))

    def test_a_history_that_cannot_be_updated_says_so_in_one_sentence_and_does_not_raise(self):
        self.write("config/history.json", "{not json")
        outcome = history.sync_safely(self.root)
        self.assertFalse(outcome.updated)
        self.assertIsNone(outcome.synced)
        (sentence,) = outcome.sentences
        self.assertTrue(sentence.startswith("The history was not updated: "), sentence)
        self.assertTrue(sentence.endswith("Run `python3 -m premarket history sync` when that is put right."), sentence)

    def test_a_file_that_could_not_be_read_is_a_sentence_and_the_rest_was_still_added(self):
        self.make_the_morning()
        self.write("runs/practice/approvals.json", "{not json")
        outcome = history.sync_safely(self.root)
        self.assertTrue(outcome.updated)
        self.assertGreater(outcome.synced.total, 0)
        (sentence,) = outcome.sentences
        self.assertTrue(sentence.startswith("The history could not take in everything: "), sentence)
        self.assertIn("runs/practice/approvals.json", sentence)

    def test_whatever_goes_wrong_in_a_sync_is_a_sentence_and_never_an_exception(self):
        with mock.patch.object(history, "sync", side_effect=RuntimeError("boom")):
            outcome = history.sync_safely(self.root)
        self.assertFalse(outcome.updated)
        self.assertIn("boom", outcome.sentences[0])

    def test_a_person_stopping_the_program_is_not_swallowed(self):
        with mock.patch.object(history, "sync", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                history.sync_safely(self.root)

    def test_catch_up_says_those_same_sentences_on_stderr_and_gives_the_code_back(self):
        self.write("config/history.json", "{not json")
        (code, out, err) = support.capture(history.catch_up, 1, runs=self.root / "runs")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertEqual(err.splitlines(), list(history.sync_safely(self.root).sentences))


class TheDocsSayIt(unittest.TestCase):
    def read(self, relative):
        return (support.REPO_ROOT / relative).read_text(encoding="utf-8")

    def test_the_short_commands_and_the_engine_reference_list_it(self):
        self.assertIn("./pm history sync|verify|seal", self.read("docs/short-commands.md"))
        self.assertIn("python3 -m premarket history", self.read("docs/engine.md"))

    def test_the_production_guide_puts_the_sealed_files_on_write_once_storage_and_not_the_database(self):
        guide = self.read("docs/production-guide.md")
        self.assertIn("write-once", guide)
        self.assertIn("WORM", guide)
        self.assertIn("history seal", guide)
        self.assertIn("Moving the history to the firm's database", guide)
        self.assertIn("schema.sql", guide)
        self.assertIn("INSERT and SELECT", guide)

    def test_the_schema_file_is_where_the_guide_says(self):
        self.assertTrue((support.REPO_ROOT / "premarket" / "ledger" / "schema.sql").is_file())

    def test_a_built_wheel_carries_the_schema_file(self):
        text = self.read("pyproject.toml")
        self.assertIn("[tool.setuptools.package-data]", text)
        self.assertRegex(text, r'"premarket\.ledger" = \[[^\]]*"schema\.sql"')


if __name__ == "__main__":
    unittest.main()
