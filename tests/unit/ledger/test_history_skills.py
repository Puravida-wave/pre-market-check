"""The record of skill versions in the history: what `skill accept` writes to runs/skill_versions.jsonl is added to the history by the reader
of that record (premarket/launch/skill_versions.py) and by no other parser, and `skill accept` adds it when it is done. Every skill, person, proposal
and gate here is made up, in a temporary root: the real gate is never run, and nothing reads or writes the repo's own runs/ or config/."""
from __future__ import annotations

import json
import shutil
import unittest
from datetime import datetime, timezone
from unittest import mock

import history_support as made_up
import support
from premarket.ledger import history
from premarket.launch import skill_versions

SKILL = "borrow-followup"
OTHER = "alerts-triage"
PROPOSAL = "feedback/proposals/2026-12-10-borrow-followup.md"
ACCEPTED_AT = datetime(2026, 12, 10, 10, 0, 0, tzinfo=timezone.utc)
LATER_AT = datetime(2026, 12, 10, 11, 0, 0, tzinfo=timezone.utc)
DESK = {"roles": {"engineer": {"label": "Engineer", "may": []}}, "sop_routes": {}}
PEOPLE = {"people": [{"name": "Ana Silva", "role": "engineer", "codes": True, "set_at": "2026-12-03T15:55:55Z"}]}
ENTRY = {"skill": OTHER, "version": "ab12" * 16, "previous": None, "because_of": "feedback/proposals/made-up.md",
         "tests": {"passed": True, "summary": "ok   practice   fine"}, "accepted_by": "Ana Silva", "role": "engineer",
         "at": "2026-12-10T09:00:00Z"}


def passing_gate(root):
    return True, "ok   practice        fine\n"


class WithMadeUpSkills(made_up.MadeUpRepo):
    """A temporary root with two made-up skills, one saved person and a made-up proposal, and no record of versions yet."""

    def setUp(self):
        super().setUp()
        for name, text in ((SKILL, "Follow up the borrow requests.\n"), (OTHER, "Triage the alerts.\n")):
            self.write(".claude/skills/%s/SKILL.md" % name, text)
            self.write(".claude/skills/%s/schema.json" % name, '{"type": "object"}\n')
        self.write_json("config/desk.json", DESK)
        self.write_json("config/people.json", PEOPLE)
        self.write(PROPOSAL, "A made-up proposal.\n")
        self.log = self.root / skill_versions.LOG

    def accept(self, skill=SKILL, now=ACCEPTED_AT):
        return skill_versions.accept(self.root, skill, PROPOSAL, "Ana Silva", gate=passing_gate, now=now)

    def edit(self, skill=SKILL):
        self.write(".claude/skills/%s/SKILL.md" % skill, "Follow up the borrow requests, twice.\n")


class ImportedByTheirOwnReader(WithMadeUpSkills):
    def test_an_accepted_version_is_added_as_the_record_says_it(self):
        written = self.accept()
        result = self.sync()
        self.assertEqual(result.added, {"skill_versions": 1})
        self.assertEqual(result.problems, ())
        self.assertEqual(self.bodies_of("skill_versions"), [written])
        self.assertEqual(self.rows_of("skill_versions")[0].source, "runs/skill_versions.jsonl#1")

    def test_a_second_sync_adds_nothing_and_a_new_version_adds_one_row_that_replaces_none(self):
        first = self.accept()
        self.sync()
        self.assertEqual(self.sync(made_up.LATER).added, {})
        self.edit()
        second = self.accept(now=LATER_AT)
        self.assertEqual(self.sync(made_up.LATER).added, {"skill_versions": 1})
        rows = self.rows_of("skill_versions")
        self.assertEqual([json.loads(row.body) for row in rows], [first, second])
        self.assertEqual([row.replaces for row in rows], [0, 0])               # a version is a new fact, never a rewrite of the one before
        self.assertEqual(second["previous"], first["version"])

    def test_the_record_is_read_by_the_reader_of_skill_versions_and_no_other_parser(self):
        with mock.patch.object(skill_versions, "read_accepted", return_value=[ENTRY]) as reader:
            result = self.sync()
        reader.assert_called_once_with(self.root)
        self.assertEqual(result.added, {"skill_versions": 1})
        self.assertEqual(self.bodies_of("skill_versions"), [ENTRY])

    def test_the_view_gives_the_columns_of_the_table(self):
        written = self.accept()
        self.sync()
        columns = "skill, version, previous, because_of, tests_passed, tests_summary, accepted_by, role, at"
        self.assertEqual(self.sql("SELECT %s FROM skill_versions" % columns),
                         [(written["skill"], written["version"], None, PROPOSAL, 1, written["tests"]["summary"], "Ana Silva", "engineer",
                           written["at"])])

    def test_what_a_workshop_reset_clears_stays_in_the_history(self):
        written = self.accept()
        self.sync()
        shutil.rmtree(str(self.root / "runs"))                                  # what `lab workshop --yes` does to runs/
        again = self.sync(made_up.LATER)
        self.assertEqual((again.added, again.total), ({}, 1))
        self.assertEqual(self.bodies_of("skill_versions"), [written])
        self.assertEqual(history.verify(self.root).problems, ())

    def test_a_version_the_record_holds_twice_is_two_records_and_is_never_lost(self):
        written = self.accept()
        with open(str(self.log), "a", encoding="utf-8") as stream:
            stream.write(json.dumps(written) + "\n")
        self.assertEqual(self.sync().added, {"skill_versions": 2})


class ARecordThatCannotBeReadIsSaidAndNeverTakenForEmpty(WithMadeUpSkills):
    def damaged(self, line):
        self.accept()
        self.add_line("runs/desk.log.jsonl", made_up.DESK_LINES[0])
        with open(str(self.log), "a", encoding="utf-8") as stream:
            stream.write(line + "\n")

    def test_a_line_that_is_not_an_accepted_version_is_said_with_its_number_and_none_of_the_record_is_added(self):
        self.damaged('{"hello": "world"}')                                      # valid JSON, but not a version: a second parser would take it
        result = self.sync()
        self.assertEqual(len(result.problems), 1)
        self.assertIn("runs/skill_versions.jsonl", result.problems[0])
        self.assertIn("line 2", result.problems[0])
        self.assertEqual(result.added, {"desk_log": 1})                         # the rest of the history is still taken in
        self.assertEqual(self.rows_of("skill_versions"), [])

    def test_a_value_that_is_not_json_is_said_and_does_not_stop_the_rest(self):
        self.accept()
        with open(str(self.log), "a", encoding="utf-8") as stream:
            stream.write('{"skill": "%s", "version": "ab", "tests": {"passed": NaN}}\n' % OTHER)     # the reader takes NaN, JSON does not
        result = self.sync()
        self.assertEqual(result.added, {"skill_versions": 1})
        self.assertEqual(len(result.problems), 1)
        self.assertIn("Version 2 of runs/skill_versions.jsonl", result.problems[0])

    def test_the_command_says_so_and_exits_1_and_the_next_sync_after_the_record_is_put_right_adds_it(self):
        self.damaged("not json at all")
        code, text = support.run_cli("history", "sync", "--root", str(self.root))
        self.assertEqual(code, 1)
        self.assertIn("line 2", text)
        kept = self.log.read_text(encoding="utf-8").splitlines()[0]
        self.log.write_text(kept + "\n", encoding="utf-8")
        code, text = support.run_cli("history", "sync", "--root", str(self.root))
        self.assertEqual(code, 0, text)
        self.assertEqual(len(self.rows_of("skill_versions")), 1)


class TheRunsOfTheAgentNameTheirSkills(WithMadeUpSkills):
    def test_the_view_of_agent_runs_gives_the_version_of_each_skill_a_run_used(self):
        versions = {SKILL: "11aa" * 16, OTHER: "22bb" * 16}
        self.write_lines("runs/agent.log.jsonl", [dict(made_up.AGENT_RUN, skills=versions)])
        self.sync()
        (shown,), = self.sql("SELECT skills FROM agent_runs")
        self.assertEqual(json.loads(shown), versions)


class SkillAcceptAddsToTheHistoryWhenItIsDone(WithMadeUpSkills):
    """`python3 -m premarket skill accept ...` adds what it wrote to the history when it has accepted a version, and only then. `skill versions`
    only looks and never syncs. The gate is a script of the temporary root, as the real one is a script of the repo."""

    def accept_on_the_command_line(self, by="Ana Silva"):
        self.write("scripts/ci_evals_gate.py", "import sys\nprint('ok   practice        fine')\nsys.exit(0)\n")
        return support.run_cli("skill", "accept", SKILL, "--because", PROPOSAL, "--by", by, "--root", str(self.root))

    def test_accepting_a_version_adds_it_to_the_history_when_it_is_done(self):
        code, text = self.accept_on_the_command_line()
        self.assertEqual(code, 0, text)
        self.assertEqual([body["skill"] for body in self.bodies_of("skill_versions")], [SKILL])
        self.assertEqual(history.verify(self.root).problems, ())

    def test_the_sync_is_the_one_every_caller_uses(self):
        with mock.patch.object(history, "sync_safely", wraps=history.sync_safely) as used:
            code, _ = self.accept_on_the_command_line()
        self.assertEqual(code, 0)
        used.assert_called_once_with(self.root.resolve())

    def test_a_refused_accept_leaves_the_history_alone(self):
        with mock.patch.object(history, "sync_safely") as used:
            code, _ = self.accept_on_the_command_line(by="Nobody Saved")
        self.assertEqual(code, 2)
        used.assert_not_called()
        self.assertFalse((self.root / "history").exists())

    def test_listing_the_versions_only_looks_and_never_syncs(self):
        self.accept()
        with mock.patch.object(history, "sync_safely") as used:
            code, _ = support.run_cli("skill", "versions", "--root", str(self.root))
        self.assertEqual(code, 0)
        used.assert_not_called()
        self.assertFalse((self.root / "history").exists())

    def test_a_history_that_cannot_be_updated_is_one_line_and_the_accept_still_stands(self):
        self.write("config/history.json", "{not json")
        code, text = self.accept_on_the_command_line()
        self.assertEqual(code, 0, text)
        self.assertEqual(sum(line.startswith("The history was not updated") for line in text.splitlines()), 1, text)
        self.assertEqual(len(self.log.read_text(encoding="utf-8").splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
