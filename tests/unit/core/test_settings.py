"""The desk's settings: `premarket set`, and the file shape it keeps. A person sets a limit under their own name."""
from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import support
from premarket.core import atomic, settings
from premarket.core.context import Context
from premarket.core.settings import SettingError

BORROW = "borrow.min_approval_ratio"
BROKER = "recheck.borrow_broker_side"
NOW = datetime(2026, 11, 4, 7, 46, 10, tzinfo=timezone.utc)


def shipped(name):
    return json.loads((support.REPO_ROOT / "config" / name).read_text(encoding="utf-8"))


class SettingsCase(support.TempCase):
    """A config folder of its own: the borrow limit unset and the broker route at 15 minutes, as the workshop starts."""

    def setUp(self):
        super().setUp()
        self.config = self.tmp / "config"
        self.config.mkdir()
        thresholds = shipped("thresholds.json")
        thresholds["borrow"] = {"min_approval_ratio": None, "_source": "Not set yet. The desk sets it."}
        atomic.write_json(self.config / "thresholds.json", thresholds)
        atomic.write_json(self.config / "routing.json", {"routes": {
            "borrow_broker_side": {"owner": "Broker", "recheck_minutes": 15},
            "market_access": {"owner": "ATI", "recheck_minutes": 15},
            "default": {"owner": "Execution desk", "recheck_minutes": 15}}})

    def read(self, name):
        return json.loads((self.config / name).read_text(encoding="utf-8"))

    def set(self, key, value, by="Ana Silva", why="", now=NOW):
        return settings.change_setting(self.config, key, value, by, why, now)


class TheBorrowLimit(SettingsCase):
    def test_it_starts_unset_and_a_person_sets_it_with_their_name_the_time_and_why(self):
        self.assertEqual(settings.read_setting(self.config, BORROW),
                         {"key": BORROW, "label": "Lowest share of a borrow request you accept", "value": None, "set_by": "",
                          "set_at": "", "why": "", "file": "config/thresholds.json"})
        shown = self.set(BORROW, "0.85", why="the room's number")
        self.assertEqual(shown, {"key": BORROW, "label": "Lowest share of a borrow request you accept", "value": 0.85,
                                 "set_by": "Ana Silva", "set_at": "2026-11-04T07:46:10Z", "why": "the room's number",
                                 "file": "config/thresholds.json"})
        borrow = self.read("thresholds.json")["borrow"]
        self.assertEqual(borrow, {"min_approval_ratio": 0.85,
                                  "_source": "Set by Ana Silva at 2026-11-04T07:46:10Z. Why: the room's number"})

    def test_a_number_or_its_text_is_accepted_up_to_one_and_the_reason_is_optional(self):
        for value, stored in ((0.5, 0.5), ("0.5", 0.5), (1, 1.0), ("1", 1.0), (" 0.01 ", 0.01), ("1e-1", 0.1)):
            self.assertEqual(self.set(BORROW, value)["value"], stored, value)
        self.assertEqual(self.read("thresholds.json")["borrow"]["_source"], "Set by Ana Silva at 2026-11-04T07:46:10Z.")

    def test_none_unsets_it_and_says_who_did(self):
        self.set(BORROW, 0.85)
        for value in ("none", "None", " NONE ", None):
            self.set(BORROW, 0.85)
            shown = self.set(BORROW, value, by="Ben", why="no limit until the desk agrees")
            self.assertIsNone(shown["value"], value)
            self.assertEqual((shown["set_by"], shown["why"]), ("Ben", "no limit until the desk agrees"))

    def test_a_value_that_is_not_above_zero_and_up_to_one_is_refused_and_nothing_is_written(self):
        before = (self.config / "thresholds.json").read_bytes()
        for value in (0, "0", -0.5, 1.01, "85", 85, "abc", "", "nan", "inf", float("nan"), True, False, [0.5], {"v": 1}):
            with self.assertRaises(SettingError, msg=repr(value)) as stopped:
                self.set(BORROW, value)
            self.assertIn("a number above 0 and up to 1, like 0.85. Use none to leave it unset. Nothing was changed.",
                          str(stopped.exception))
        self.assertEqual((self.config / "thresholds.json").read_bytes(), before)

    def test_the_engines_evidence_names_who_set_the_limit(self):
        self.set(BORROW, 0.85, why="the room's number. From the poll")
        ctx = Context("practice", self.tmp, self.read("thresholds.json"))
        self.assertEqual(ctx.source("borrow", "min_approval_ratio"),
                         "config/thresholds.json borrow.min_approval_ratio (Set by Ana Silva at 2026-11-04T07:46:10Z)")


class TheRecheckMinutes(SettingsCase):
    def test_a_route_is_checked_again_after_the_minutes_a_person_sets(self):
        shown = self.set(BROKER, "10", why="UBS said 08:15")
        self.assertEqual(shown, {"key": BROKER, "label": "Check a broker again after", "value": 10, "unit": "minutes",
                                 "set_by": "Ana Silva", "set_at": "2026-11-04T07:46:10Z", "why": "UBS said 08:15",
                                 "file": "config/routing.json"})
        route = self.read("routing.json")["routes"]["borrow_broker_side"]
        self.assertEqual(route, {"owner": "Broker", "recheck_minutes": 10,
                                 "_source": "Set by Ana Silva at 2026-11-04T07:46:10Z. Why: UBS said 08:15"})

    def test_the_other_routes_are_left_alone_and_every_route_can_be_set(self):
        before = self.read("routing.json")["routes"]
        self.set(BROKER, 5)
        after = self.read("routing.json")["routes"]
        self.assertEqual({k: v for k, v in after.items() if k != "borrow_broker_side"},
                         {k: v for k, v in before.items() if k != "borrow_broker_side"})
        shown = self.set("recheck.market_access", 20)
        self.assertEqual((shown["label"], shown["value"], shown["unit"]), ("Check market access again after", 20, "minutes"))

    def test_minutes_are_whole_numbers_from_1_to_120(self):
        for value, stored in ((1, 1), (120, 120), ("45", 45), (" 7 ", 7), ("10.0", 10), (15.0, 15)):
            self.assertEqual(self.set(BROKER, value)["value"], stored, value)
        before = (self.config / "routing.json").read_bytes()
        for value in (0, 121, -5, "10.5", 0.5, "ten", "", None, "none", True, [10]):
            with self.assertRaises(SettingError, msg=repr(value)) as stopped:
                self.set(BROKER, value)
            self.assertEqual(str(stopped.exception), "Minutes must be a whole number from 1 to 120. Nothing was changed.")
        self.assertEqual((self.config / "routing.json").read_bytes(), before)

    def test_a_route_that_is_not_in_the_table_is_named_with_the_ones_that_are(self):
        with self.assertRaises(SettingError) as stopped:
            self.set("recheck.nowhere", 10)
        self.assertEqual(str(stopped.exception), "There is no route called 'nowhere' in config/routing.json. The routes are: "
                                                 "borrow_broker_side, default, market_access.")


class WhoSetsIt(SettingsCase):
    def test_the_names_on_the_menu_and_an_empty_name_are_refused(self):
        before = (self.config / "thresholds.json").read_bytes()
        for by in ("NAME", "name", "Your name", "your_name", "<name>", "", "   ", None):
            with self.assertRaises(SettingError, msg=repr(by)):
                self.set(BORROW, 0.85, by=by)
        self.assertEqual((self.config / "thresholds.json").read_bytes(), before)

    def test_a_name_and_a_reason_are_one_short_line_each(self):
        shown = self.set(BORROW, 0.85, by="  Ana \n Silva ", why="the room's\nnumber  from the poll")
        self.assertEqual((shown["set_by"], shown["why"]), ("Ana Silva", "the room's number from the poll"))
        for by, why in (("A" * 81, ""), ("Ana", "w" * 301)):
            with self.assertRaises(SettingError):
                self.set(BORROW, 0.85, by=by, why=why)

    def test_the_setting_must_be_one_the_desk_owns(self):
        for key in ("alerts.red_levels", "borrow.max_approval_ratio", "recheck", "recheck.", "", "tyburn.max_age_seconds"):
            with self.assertRaises(SettingError, msg=key):
                self.set(key, 1)

    def test_a_file_that_cannot_be_read_is_said_and_left_as_it_is(self):
        (self.config / "thresholds.json").write_text("[1, 2]", encoding="utf-8")
        with self.assertRaises(SettingError) as stopped:
            self.set(BORROW, 0.85)
        self.assertEqual(str(stopped.exception), "thresholds.json must hold one block of settings. Nothing was changed.")
        (self.config / "thresholds.json").write_text("{not json", encoding="utf-8")
        with self.assertRaises(SettingError):
            self.set(BORROW, 0.85)
        (self.config / "thresholds.json").unlink()
        with self.assertRaises(SettingError):
            settings.read_setting(self.config, BORROW)


class TheList(SettingsCase):
    def test_the_two_settings_the_app_shows_in_order(self):
        shown = settings.read_settings(self.config)
        self.assertEqual([(s["key"], s["label"], s["value"], s.get("unit")) for s in shown],
                         [(BORROW, "Lowest share of a borrow request you accept", None, None),
                          (BROKER, "Check a broker again after", 15, "minutes")])

    def test_a_note_written_by_hand_reads_as_nobody_having_set_it(self):
        thresholds = self.read("thresholds.json")
        thresholds["borrow"]["_source"] = "Agreed in the poll."
        atomic.write_json(self.config / "thresholds.json", thresholds)
        self.assertEqual(settings.read_setting(self.config, BORROW)["set_by"], "")


class TheCommand(SettingsCase):
    def run_set(self, *argv):
        return support.run_cli("set", *argv, "--config", str(self.config / "thresholds.json"))

    def test_it_says_what_it_did_and_where(self):
        code, text = self.run_set(BORROW, "0.85", "--by", "Ana Silva", "--why", "the room's number")
        self.assertEqual(code, 0, text)
        self.assertRegex(text, r"^Lowest share of a borrow request you accept is now 0\.85, set by Ana Silva at "
                               r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ\. Written to config/thresholds\.json\.\n$")
        self.assertEqual(self.read("thresholds.json")["borrow"]["min_approval_ratio"], 0.85)
        code, text = self.run_set(BROKER, "10", "--by", "Ana")
        self.assertIn("Check a broker again after is now 10 minutes, set by Ana", text)
        code, text = self.run_set(BORROW, "none", "--by", "Ana")
        self.assertIn("is now not set, set by Ana", text)

    def test_a_refusal_is_a_sentence_and_exit_2(self):
        for argv, sentence in (((BORROW, "85", "--by", "Ana"), "Nothing was changed."),
                               ((BORROW, "0.85", "--by", "NAME"), "Put your own name, not NAME. Nothing was changed."),
                               (("recheck.nowhere", "10", "--by", "Ana"), "There is no route called 'nowhere'")):
            code, text = self.run_set(*argv)
            self.assertEqual(code, 2, argv)
            self.assertIn(sentence, text)
        self.assertEqual(self.read("thresholds.json")["borrow"]["min_approval_ratio"], None)

    def test_it_needs_a_name(self):
        code, text = self.run_set(BORROW, "0.85")
        self.assertEqual(code, 2)
        self.assertIn("--by", text)


class TheFilesKeepTheirShape(unittest.TestCase):
    def test_the_config_files_are_written_back_as_they_were_kept(self):
        for name in ("thresholds.json", "routing.json", "schedule.example.json", "dependencies.json"):
            text = (support.REPO_ROOT / "config" / name).read_text(encoding="utf-8")
            self.assertEqual(atomic.pretty_json(json.loads(text)) + "\n", text, name)

    def test_a_list_of_plain_values_stays_on_one_line_and_a_list_of_objects_has_one_object_a_line(self):
        document = {"a": [1, "b"], "c": [{"d": 1, "e": [2]}, {"f": 3}], "g": {"h": {}}, "i": [], "j": None}
        self.assertEqual(atomic.pretty_json(document), "\n".join((
            "{", '  "a": [1, "b"],', '  "c": [', '    {"d": 1, "e": [2]},', '    {"f": 3}', "  ],",
            '  "g": {', '    "h": {}', "  },", '  "i": [],', '  "j": null', "}")))
        self.assertEqual(json.loads(atomic.pretty_json(document)), document)

    def test_a_set_changes_the_value_the_note_and_the_story_time_and_nothing_else_in_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config"
            shutil.copytree(str(support.REPO_ROOT / "config"), str(config))
            # the workshop's file, whatever limit somebody has set in the repo since: the limit is empty until a person sets it
            shutil.copyfile(str(support.REPO_ROOT / "workshop/start/config/thresholds.json"), str(config / "thresholds.json"))
            before = (config / "thresholds.json").read_text(encoding="utf-8").splitlines()
            settings.change_setting(config, BORROW, 0.85, "Ana", "why", NOW)
            after = (config / "thresholds.json").read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(after), len(before) + 1)   # the time of the story, beside the note
        changed = [line for line in after if line not in before]
        self.assertEqual(len(changed), 3)
        self.assertIn('"min_approval_ratio": 0.85,', changed[0])
        self.assertIn('"_source": "Set by Ana at 2026-11-04T07:46:10Z. Why: why",', changed[1])
        self.assertIn('"_story_at": "07:46"', changed[2])


if __name__ == "__main__":
    unittest.main()
