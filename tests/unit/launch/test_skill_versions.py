"""The record of skill versions: `skill accept` and `skill versions`, the version a skill's files have, and the versions a run's record
keeps. Every skill, proposal, person and gate here is made up, in a temporary root: the real gate is never run and nothing reads or
writes the repo's own runs/, config/ or feedback/."""
from __future__ import annotations

import json
import os
import stat
import unittest
from datetime import datetime, timezone

import support
from support import run_cli
from premarket.agent import record as agent_record, run as agent_run
from premarket.launch import commands, skill_versions
from premarket.skills import skills
from premarket.launch.skill_versions import SkillVersionError

SKILL = "borrow-followup"
OTHER = "alerts-triage"
PROPOSAL = "feedback/proposals/2026-12-10-borrow-followup.md"
NOW = datetime(2026, 12, 10, 10, 0, 0, tzinfo=timezone.utc)
GATE_WORDS = "ok   practice        check states 12/12, item states 40/40\nok   example run     the saved run scores in full"
DESK = {"roles": {"aomc_analyst": {"label": "AOMC analyst", "may": ["approve_drafts"]},
                  "execution_trader": {"label": "Execution trader", "may": ["decide_hold_or_trade"]},
                  "engineer": {"label": "Engineer", "may": []}},
        "sop_routes": {}}
PEOPLE = {"people": [{"name": "Ana Silva", "role": "aomc_analyst", "codes": False, "set_at": "2026-12-03T15:55:55Z"},
                     {"name": "Ben Okoye", "role": "engineer", "codes": True, "set_at": "2026-12-03T16:00:00Z"},
                     {"name": "Cy Dahl", "role": "execution_trader", "codes": False, "set_at": "2026-12-03T16:05:00Z"}]}
LINE_KEYS = ["skill", "version", "previous", "because_of", "tests", "accepted_by", "role", "at"]
HEX = r"^[0-9a-f]{64}$"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class Gate:
    """A gate that says what the test told it to, and counts how often it was asked. `during` runs while the gate is working."""

    def __init__(self, passed=True, output=GATE_WORDS, during=None):
        self.passed, self.output, self.during, self.asked = passed, output, during, 0

    def __call__(self, root):
        self.asked += 1
        if self.during is not None:
            self.during()
        return self.passed, self.output


class Skills(support.TempCase):
    """A temporary root with two made-up skills, three saved people, a made-up proposal and no record yet."""

    def setUp(self):
        super().setUp()
        self.root = self.tmp / "repo"
        self.skill(SKILL, "Follow up the borrow requests.\n", examples={"one.json": '{"a": 1}\n', "two.json": '{"b": 2}\n'})
        self.skill(OTHER, "Triage the alerts.\n", examples={"one.json": '{"c": 3}\n'})
        write(self.root / "config" / "desk.json", json.dumps(DESK))
        write(self.root / "config" / "people.json", json.dumps(PEOPLE))
        write(self.root / PROPOSAL, "A made-up proposal.\n")
        self.log = self.root / "runs" / "skill_versions.jsonl"

    def skill(self, name, text, schema='{"type": "object"}\n', examples=None):
        folder = self.root / ".claude" / "skills" / name
        write(folder / "SKILL.md", text)
        write(folder / "schema.json", schema)
        for filename, body in (examples or {}).items():
            write(folder / "examples" / filename, body)

    def edit(self, name=SKILL, text="Follow up the borrow requests, twice.\n"):
        write(self.root / ".claude" / "skills" / name / "SKILL.md", text)

    def lines(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()] if self.log.exists() else []

    def accept(self, gate=None, skill=SKILL, because=PROPOSAL, by="Ana Silva", now=NOW):
        return skill_versions.accept(self.root, skill, because, by, gate=gate or Gate(), now=now)

    def refused(self, **given):
        """The sentence a refused accept gives. Nothing is written, and that is checked here for every refusal."""
        before = self.log.read_text(encoding="utf-8") if self.log.is_file() else None
        with self.assertRaises(SkillVersionError) as stopped:
            self.accept(**given)
        self.assertEqual(self.log.read_text(encoding="utf-8") if self.log.is_file() else None, before)
        return str(stopped.exception)


class AcceptedWhenTheGatePasses(Skills):
    def test_a_passing_gate_appends_one_line_in_exactly_the_format_the_history_imports(self):
        gate = Gate()
        record = self.accept(gate)
        self.assertEqual(gate.asked, 1)
        (line,) = self.lines()
        self.assertEqual(list(line), LINE_KEYS)                         # the keys and their order are the contract
        self.assertEqual(line, record)
        self.assertRegex(line["version"], HEX)
        self.assertEqual(line["version"], skills.version_of(self.root, SKILL))
        self.assertEqual({key: line[key] for key in ("skill", "previous", "because_of", "accepted_by", "role", "at")},
                         {"skill": SKILL, "previous": None, "because_of": PROPOSAL, "accepted_by": "Ana Silva",
                          "role": "aomc_analyst", "at": "2026-12-10T10:00:00Z"})
        self.assertEqual(list(line["tests"]), ["passed", "summary"])
        self.assertIs(line["tests"]["passed"], True)
        self.assertIn("check states 12/12, item states 40/40", line["tests"]["summary"])
        self.assertEqual(self.log.read_text(encoding="utf-8").count("\n"), 1)   # one line, ended by a line break

    def test_previous_is_the_last_version_accepted_of_that_skill_and_of_no_other(self):
        first = self.accept()
        self.accept(skill=OTHER)
        self.edit()
        second = self.accept()
        self.assertEqual((first["previous"], second["previous"]), (None, first["version"]))
        self.assertNotEqual(second["version"], first["version"])
        self.assertEqual([(line["skill"], line["previous"]) for line in self.lines()],
                         [(SKILL, None), (OTHER, None), (SKILL, first["version"])])

    def test_every_saved_role_may_accept_and_the_role_is_recorded_as_saved(self):
        # config/desk.json gives no role a permission for this: nobody is refused for a role, and no new permission is made up.
        for name, role in (("Ana Silva", "aomc_analyst"), ("Ben Okoye", "engineer"), ("Cy Dahl", "execution_trader")):
            self.edit(text="Edited by %s.\n" % name)
            self.assertEqual(self.accept(by=name)["role"], role)

    def test_the_name_is_recorded_as_it_is_saved_whatever_the_case_and_spacing_it_was_typed_in(self):
        self.assertEqual(self.accept(by="  ana   SILVA ")["accepted_by"], "Ana Silva")

    def test_the_proposal_is_recorded_as_a_path_in_the_repo_whichever_way_it_was_written(self):
        absolute = self.accept(because=str(self.root / PROPOSAL))
        self.edit()
        dotted = self.accept(because="./" + PROPOSAL)
        self.assertEqual((absolute["because_of"], dotted["because_of"]), (PROPOSAL, PROPOSAL))

    def test_a_proposal_outside_the_repo_is_recorded_as_the_path_it_has(self):
        outside = self.tmp / "elsewhere" / "proposal.md"
        write(outside, "A made-up proposal.\n")
        self.assertEqual(self.accept(because=str(outside))["because_of"], str(outside))

    def test_the_proposal_is_checked_by_its_path_only_and_never_read(self):
        path = self.root / PROPOSAL
        path.chmod(0)                                                   # a file nobody can read still exists
        self.addCleanup(path.chmod, stat.S_IRUSR | stat.S_IWUSR)
        self.assertEqual(self.accept()["because_of"], PROPOSAL)

    def test_the_line_stays_when_a_later_accept_is_refused(self):
        self.accept()
        self.assertIn("Nothing changed", self.refused())
        self.assertEqual(len(self.lines()), 1)

    def test_the_last_accepted_version_is_read_again_when_the_gate_is_done_so_one_that_came_in_meanwhile_is_the_previous(self):
        other = "f" * 64

        def meanwhile():
            write(self.log, json.dumps({"skill": SKILL, "version": other}) + "\n")

        record = self.accept(Gate(during=meanwhile))
        self.assertEqual(record["previous"], other)
        self.assertEqual([line["version"] for line in self.lines()], [other, record["version"]])

    def test_going_back_to_an_older_version_is_a_change_and_is_accepted(self):
        first = self.accept()
        self.edit()
        self.accept()
        self.edit(text="Follow up the borrow requests.\n")             # the files are as they were at the first
        third = self.accept()
        self.assertEqual(third["version"], first["version"])
        self.assertNotEqual(third["previous"], first["version"])


class Refused(Skills):
    def test_a_failing_gate_appends_nothing_and_the_skill_is_not_accepted(self):
        gate = Gate(passed=False, output="FAIL practice  check states 11/12, item states 39/40")
        said = self.refused(gate=gate)
        self.assertEqual(gate.asked, 1)
        self.assertEqual(said, "The eval gate did not pass, so %s was not accepted. Nothing was changed." % SKILL)
        self.assertFalse(self.log.exists())

    def test_a_failing_gate_does_not_stop_a_later_accept_once_the_gate_passes(self):
        self.refused(gate=Gate(passed=False))
        self.assertEqual(self.accept()["previous"], None)

    def test_a_person_who_is_not_saved_is_refused_and_the_gate_is_not_run(self):
        gate = Gate()
        said = self.refused(gate=gate, by="Dee Mallory")
        self.assertEqual(gate.asked, 0)
        self.assertEqual(said, "Dee Mallory has not said who they are, so %s was not accepted. Step 0 of the app saves a name and a "
                               "role. Nothing was changed." % SKILL)

    def test_nobody_is_saved_when_there_is_no_people_file(self):
        (self.root / "config" / "people.json").unlink()
        self.assertIn("Ana Silva has not said who they are", self.refused())

    def test_a_people_file_that_cannot_be_read_refuses_and_is_left_as_it_is(self):
        write(self.root / "config" / "people.json", "not json")
        self.assertIn("cannot be read as the people of the desk", self.refused())
        self.assertEqual((self.root / "config" / "people.json").read_text(encoding="utf-8"), "not json")

    def test_a_name_that_is_not_a_name_is_refused(self):
        for by in ("", "   ", "NAME", "your name", "Ana\u200bSilva", None):
            with self.subTest(by=by):
                self.assertIn("Nothing was changed.", self.refused(by=by))

    def test_nothing_changed_is_refused_in_the_words_of_the_request_and_the_gate_is_not_run(self):
        first = self.accept()
        gate = Gate()
        said = self.refused(gate=gate)
        self.assertEqual(said, "Nothing changed in %s since version %s." % (SKILL, first["version"][:12]))
        self.assertEqual(gate.asked, 0)

    def test_a_skill_that_is_not_there_is_refused_with_the_skills_that_are(self):
        for skill in ("no-such-skill", "", "../borrow-followup", ".", "Borrow-Followup", "borrow-followup/", "extend-agent"):
            with self.subTest(skill=skill):
                self.assertEqual(self.refused(skill=skill), "There is no skill called %r in .claude/skills. The skills are: %s, %s. "
                                                            "Nothing was changed." % (skill, OTHER, SKILL))

    def test_a_folder_without_a_skill_file_is_not_a_skill(self):
        (self.root / ".claude" / "skills" / "empty").mkdir()
        self.assertIn("There is no skill called 'empty'", self.refused(skill="empty"))

    def test_a_proposal_that_is_not_a_file_is_refused(self):
        for because in ("feedback/proposals/nothing.md", "feedback/proposals", "", "  "):
            with self.subTest(because=because):
                said = self.refused(because=because)
                self.assertIn("is not a file", said)
                self.assertIn("feedback/proposals/<date>-<skill>.md", said)

    def test_the_same_version_accepted_meanwhile_is_not_accepted_a_second_time(self):
        version = skills.version_of(self.root, SKILL)

        def meanwhile():
            write(self.log, json.dumps({"skill": SKILL, "version": version}) + "\n")

        with self.assertRaises(SkillVersionError) as stopped:
            self.accept(Gate(during=meanwhile))
        self.assertEqual(str(stopped.exception), "Nothing changed in %s since version %s." % (SKILL, version[:12]))
        self.assertEqual(len(self.lines()), 1)                          # the one that came in meanwhile, and not another

    def test_a_skill_that_changes_while_the_gate_runs_is_not_accepted_on_that_gates_word(self):
        gate = Gate(during=self.edit)
        said = self.refused(gate=gate)
        self.assertEqual(said, "%s changed while the eval gate ran, so its answer is not about these files. Run it again. "
                               "Nothing was changed." % SKILL)

    def test_a_record_with_a_line_that_is_not_an_accepted_version_stops_everything_and_is_left_as_it_is(self):
        self.accept()
        self.edit()
        with open(str(self.log), "a", encoding="utf-8") as handle:
            handle.write("not json\n")
        before = self.log.read_text(encoding="utf-8")
        said = self.refused()
        self.assertEqual(said, "runs/skill_versions.jsonl has a line that is not an accepted version (line 2). It was left as it is. "
                               "Nothing was changed.")
        self.assertEqual(self.log.read_text(encoding="utf-8"), before)

    def test_a_record_that_cannot_be_written_is_refused(self):
        (self.root / "runs").mkdir()
        (self.root / "runs").chmod(stat.S_IRUSR | stat.S_IXUSR)
        self.addCleanup((self.root / "runs").chmod, stat.S_IRWXU)
        if os.access(str(self.root / "runs"), os.W_OK):
            self.skipTest("this account can write a folder whatever its permissions")
        self.assertEqual(self.refused(), "runs/skill_versions.jsonl could not be written (Permission denied). Nothing was changed.")

    def test_a_record_that_cannot_be_read_is_refused_and_not_taken_for_an_empty_one(self):
        self.log.mkdir(parents=True)                                    # a folder where the file should be
        self.assertEqual(self.refused(), "runs/skill_versions.jsonl could not be read (Is a directory). Nothing was changed.")


class TheVersion(Skills):
    def version(self, root=None, skill=SKILL):
        return skills.version_of(root or self.root, skill)

    def test_it_is_a_sha256_and_is_the_same_every_time(self):
        self.assertRegex(self.version(), HEX)
        self.assertEqual(self.version(), self.version())

    def test_two_folders_with_the_same_files_have_the_same_version_whatever_order_the_files_were_made_in(self):
        other = self.tmp / "other"
        folder = other / ".claude" / "skills" / SKILL
        write(folder / "examples" / "two.json", '{"b": 2}\n')
        write(folder / "examples" / "one.json", '{"a": 1}\n')
        write(folder / "schema.json", '{"type": "object"}\n')
        write(folder / "SKILL.md", "Follow up the borrow requests.\n")
        self.assertEqual(self.version(other), self.version())

    def test_each_of_the_three_parts_moves_it(self):
        first = self.version()
        folder = self.root / ".claude" / "skills" / SKILL
        for name, change in (("SKILL.md", lambda text: text + "More.\n"), ("schema.json", lambda text: text.replace("object", "array")),
                             ("examples/one.json", lambda text: text.replace("1", "9"))):
            path = folder / name
            original = path.read_text(encoding="utf-8")
            path.write_text(change(original), encoding="utf-8")
            self.assertNotEqual(self.version(), first, name)
            path.write_text(original, encoding="utf-8")
            self.assertEqual(self.version(), first, name)

    def test_an_example_added_removed_or_renamed_moves_it_and_a_deeper_folder_counts(self):
        first = self.version()
        examples = self.root / ".claude" / "skills" / SKILL / "examples"
        write(examples / "three.json", "{}\n")
        added = self.version()
        (examples / "three.json").rename(examples / "four.json")
        renamed = self.version()
        (examples / "four.json").unlink()
        write(examples / "deeper" / "five.json", "{}\n")
        deeper = self.version()
        (examples / "deeper" / "five.json").unlink()
        self.assertEqual(len({first, added, renamed, deeper}), 4)
        self.assertEqual(self.version(), first)                         # the empty folder left behind is not a file

    def test_a_file_that_is_not_one_of_the_three_parts_does_not_move_it(self):
        first = self.version()
        folder = self.root / ".claude" / "skills" / SKILL
        write(folder / "notes.txt", "a note\n")
        write(folder / "scratch" / "a.json", "{}\n")
        self.assertEqual(self.version(), first)

    def test_a_file_the_computer_leaves_behind_does_not_move_it(self):
        first = self.version()
        folder = self.root / ".claude" / "skills" / SKILL
        write(folder / "examples" / ".DS_Store", "x")
        write(folder / ".DS_Store", "x")
        self.assertEqual(self.version(), first)

    def test_a_skill_without_a_schema_or_examples_has_a_version_of_its_own(self):
        write(self.root / ".claude" / "skills" / "extend-agent" / "SKILL.md", "Extend the agent.\n")
        self.assertRegex(self.version(skill="extend-agent"), HEX)
        self.assertNotEqual(self.version(skill="extend-agent"), self.version())

    def test_the_text_of_one_file_cannot_be_moved_into_another_to_keep_the_version(self):
        first = self.version()
        folder = self.root / ".claude" / "skills" / SKILL
        write(folder / "examples" / "one.json", '{"a": 1}\n{"b": 2}\n')
        write(folder / "examples" / "two.json", "")
        self.assertNotEqual(self.version(), first)

    def test_every_skill_by_name_and_only_the_folders_that_hold_a_skill(self):
        (self.root / ".claude" / "skills" / "empty").mkdir()
        write(self.root / ".claude" / "skills" / "stray.txt", "x")
        self.assertEqual(skills.skill_names(self.root), [OTHER, SKILL])
        self.assertEqual(skills.versions_of(self.root), {OTHER: self.version(skill=OTHER), SKILL: self.version()})
        self.assertEqual(list(skills.versions_of(self.root)), [OTHER, SKILL])

    def test_a_repo_without_skills_has_none(self):
        self.assertEqual(skills.skill_names(self.tmp / "nowhere"), [])
        self.assertEqual(skills.versions_of(self.tmp / "nowhere"), {})


class TheList(Skills):
    def versions(self, *skill, root=None):
        return run_cli("skill", "versions", *skill, "--root", str(root or self.root))

    def test_the_accepted_versions_are_listed_newest_first_and_the_one_the_files_have_now_is_marked(self):
        first = self.accept(now=NOW)
        self.edit()
        second = self.accept(now=NOW.replace(hour=11), by="Ben Okoye")
        code, out = self.versions(SKILL)
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [
            SKILL,
            "  now  %s  accepted 2026-12-10T11:00:00Z by Ben Okoye, Engineer, because of %s" % (second["version"][:12], PROPOSAL),
            "       %s  accepted 2026-12-10T10:00:00Z by Ana Silva, AOMC analyst, because of %s" % (first["version"][:12], PROPOSAL)])

    def test_files_that_are_not_accepted_yet_are_said_so_above_the_versions_that_are(self):
        first = self.accept()
        self.edit()
        now = skills.version_of(self.root, SKILL)
        code, out = self.versions(SKILL)
        self.assertEqual(out.splitlines()[1], "  now  %s  not accepted yet" % now[:12])
        self.assertIn(first["version"][:12], out.splitlines()[2])
        self.assertNotIn("now  %s" % first["version"][:12], out)

    def test_a_skill_that_was_never_accepted_says_so(self):
        code, out = self.versions(SKILL)
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [SKILL, "  now  %s  not accepted yet" % skills.version_of(self.root, SKILL)[:12]])

    def test_a_version_accepted_twice_is_marked_once_at_its_newest(self):
        first = self.accept()
        self.edit()
        self.accept()
        self.edit(text="Follow up the borrow requests.\n")
        self.accept()
        rows = self.versions(SKILL)[1].splitlines()[1:]
        self.assertEqual([row.startswith("  now  ") for row in rows], [True, False, False])
        self.assertEqual([first["version"][:12] in row for row in rows], [True, False, True])

    def test_without_a_name_every_skill_is_listed_by_name_with_its_own_versions(self):
        accepted = self.accept()
        code, out = self.versions()
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [
            OTHER, "  now  %s  not accepted yet" % skills.version_of(self.root, OTHER)[:12],
            SKILL, "  now  %s  accepted 2026-12-10T10:00:00Z by Ana Silva, AOMC analyst, because of %s" % (accepted["version"][:12], PROPOSAL)])

    def test_a_skill_that_is_not_there_is_refused_in_the_same_words(self):
        code, out = self.versions("no-such-skill")
        self.assertEqual(code, 2)
        self.assertIn("There is no skill called 'no-such-skill' in .claude/skills. The skills are: %s, %s." % (OTHER, SKILL), out)

    def test_a_desk_file_that_is_gone_does_not_stop_the_list_and_the_role_is_shown_as_saved(self):
        self.accept()
        (self.root / "config" / "desk.json").unlink()
        code, out = self.versions(SKILL)
        self.assertEqual(code, 0)
        self.assertIn("by Ana Silva, aomc_analyst, because of", out)

    def test_a_record_that_cannot_be_read_is_said_and_nothing_is_listed(self):
        write(self.log, "not json\n")
        code, out = self.versions(SKILL)
        self.assertEqual(code, 2)
        self.assertIn("has a line that is not an accepted version (line 1)", out)

    def test_a_folder_of_skills_that_cannot_be_read_is_said_and_nothing_is_changed(self):
        folder = self.root / ".claude" / "skills"
        folder.chmod(0)
        self.addCleanup(folder.chmod, stat.S_IRWXU)
        if os.access(str(folder), os.R_OK):
            self.skipTest("this account can read a folder whatever its permissions")
        code, out = self.versions()
        self.assertEqual((code, out.strip()), (2, ".claude/skills could not be read (Permission denied). Nothing was changed."))

    def test_blank_lines_in_the_record_are_not_a_problem(self):
        self.accept()
        with open(str(self.log), "a", encoding="utf-8") as handle:
            handle.write("\n\n")
        self.assertEqual(self.versions(SKILL)[0], 0)


class OnTheCommandLine(Skills):
    """`python3 -m premarket skill ...` with the gate a script of the temporary root, as the real one is a script of the repo."""

    def gate_script(self, code, words):
        write(self.root / "scripts" / "ci_evals_gate.py", "import sys\nprint(%r)\nsys.exit(%d)\n" % (words, code))

    def command(self, by="Ana Silva"):
        return run_cli("skill", "accept", SKILL, "--because", PROPOSAL, "--by", by, "--root", str(self.root))

    def test_a_passing_gate_accepts_and_says_what_was_recorded(self):
        self.gate_script(0, "ok   practice        check states 12/12, item states 40/40")
        code, out = self.command()
        self.assertEqual(code, 0, out)
        (line,) = self.lines()
        version = line["version"][:12]
        self.assertIn("Running the eval gate: python3 scripts/ci_evals_gate.py", out)
        self.assertIn("ok   practice        check states 12/12, item states 40/40", out)         # the gate's own words
        self.assertIn("Accepted %s as version %s, its first." % (SKILL, version), out)
        self.assertIn("Accepted by Ana Silva, AOMC analyst, at ", out)
        self.assertIn("because of %s. Written to runs/skill_versions.jsonl." % PROPOSAL, out)
        self.assertEqual(line["tests"], {"passed": True, "summary": "ok practice check states 12/12, item states 40/40"})

    def test_the_second_version_says_which_one_it_follows(self):
        self.gate_script(0, "ok   practice        fine")
        self.command()
        first = self.lines()[0]["version"]
        self.edit()
        code, out = self.command()
        self.assertEqual(code, 0, out)
        self.assertIn("Accepted %s as version %s, after version %s." % (SKILL, self.lines()[1]["version"][:12], first[:12]), out)

    def test_a_failing_gate_prints_its_own_words_appends_nothing_and_exits_with_2(self):
        self.gate_script(1, "FAIL practice        check states 11/12, item states 39/40")
        code, out = self.command()
        self.assertEqual(code, 2)
        self.assertIn("FAIL practice        check states 11/12, item states 39/40", out)
        self.assertIn("The eval gate did not pass, so %s was not accepted. Nothing was changed." % SKILL, out)
        self.assertFalse(self.log.exists())

    def test_a_refusal_before_the_gate_exits_with_2_and_runs_no_gate(self):
        self.gate_script(0, "SHOULD NOT RUN")
        for by, words in (("Dee Mallory", "has not said who they are"), ("NAME", "Put your own name")):
            code, out = self.command(by=by)
            self.assertEqual(code, 2)
            self.assertIn(words, out)
            self.assertNotIn("SHOULD NOT RUN", out)
        self.assertFalse(self.log.exists())

    def test_a_name_and_a_proposal_are_required(self):
        for words in (("skill", "accept", SKILL, "--because", PROPOSAL), ("skill", "accept", SKILL, "--by", "Ana Silva")):
            self.assertEqual(run_cli(*words, "--root", str(self.root))[0], 2)
        self.assertFalse(self.log.exists())

    def test_the_gate_is_run_in_the_root_and_nothing_is_left_but_the_record_its_lock_and_the_history(self):
        self.gate_script(0, "ok   practice        fine")
        before = sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*"))
        self.command()
        after = sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob("*"))
        self.assertEqual([name for name in after if name not in before],
                         ["history", "history/history.db", "runs", "runs/.locks", "runs/.locks/runs-skill_versions.jsonl.lock",
                          "runs/skill_versions.jsonl"])


class TheGate(Skills):
    def test_a_gate_that_exits_with_0_passes_and_gives_back_its_words(self):
        write(self.root / "scripts" / "ci_evals_gate.py", "print('ok   practice        fine')\n")
        self.assertEqual(support.capture(commands.run_gate, self.root)[0], (True, "ok   practice        fine\n"))

    def test_a_gate_that_exits_with_1_fails_and_gives_back_its_words_with_what_it_said_on_the_error_stream(self):
        write(self.root / "scripts" / "ci_evals_gate.py",
              "import sys\nprint('FAIL practice        wrong')\nprint('and why', file=sys.stderr)\nsys.exit(1)\n")
        (passed, said), out, err = support.capture(commands.run_gate, self.root)
        self.assertFalse(passed)
        self.assertIn("FAIL practice        wrong", said)
        self.assertIn("and why", said)
        self.assertIn("and why", out)

    def test_a_gate_that_is_not_there_is_not_a_pass(self):
        (passed, said), out, err = support.capture(commands.run_gate, self.root)
        self.assertFalse(passed)
        self.assertEqual(said, "The eval gate is not there: scripts/ci_evals_gate.py.")
        self.assertIn(said, err)

    def test_a_gate_that_does_not_finish_in_time_is_not_a_pass(self):
        write(self.root / "scripts" / "ci_evals_gate.py", "import time\ntime.sleep(60)\n")
        original = commands.GATE_MINUTES
        commands.GATE_MINUTES = 0.02                              # a little over a second
        self.addCleanup(setattr, commands, "GATE_MINUTES", original)
        (passed, said), out, err = support.capture(commands.run_gate, self.root)
        self.assertFalse(passed)
        self.assertEqual(said, "The eval gate did not finish in 0.02 minutes.")

    def test_the_gate_is_started_with_no_bytecode_so_it_leaves_nothing_in_the_repo(self):
        write(self.root / "scripts" / "ci_evals_gate.py", "import os\nprint(os.environ.get('PYTHONDONTWRITEBYTECODE'))\n")
        self.assertEqual(support.capture(commands.run_gate, self.root)[0], (True, "1\n"))

    def test_the_summary_is_the_gates_result_lines_on_one_line_and_has_a_limit(self):
        said = "ok   practice        check states 12/12\nFAIL worst_case      check states 1/2\n      detail\n\nScorecards and evidence: /tmp/x\n"
        self.assertEqual(skill_versions.summary_of(said), "ok practice check states 12/12; FAIL worst_case check states 1/2")
        self.assertEqual(skill_versions.summary_of(""), "The eval gate passed.")
        self.assertLessEqual(len(skill_versions.summary_of("ok   day  " + "x" * 5000)), skill_versions.SUMMARY_LIMIT)


class TheRunsRecord(Skills):
    """An agent run's record says which version of each skill it ran with: the version `skill accept` writes, from the same function."""

    def finish(self, root=None):
        recorder = agent_record.Recorder(root or self.root, "practice", "run", "cli", agent_run.DEFAULTS, runs=self.tmp / "runs-out")
        return recorder.finish(0)

    def test_the_record_has_the_version_of_every_skill_by_name(self):
        record = self.finish()
        self.assertEqual(record["skills"], {OTHER: skills.version_of(self.root, OTHER), SKILL: skills.version_of(self.root, SKILL)})
        for version in record["skills"].values():
            self.assertRegex(version, HEX)
        (written,) = agent_record.read_records(self.root, runs=self.tmp / "runs-out")
        self.assertEqual(written["skills"], record["skills"])

    def test_a_run_links_to_the_accepted_version_it_used(self):
        accepted = self.accept()
        self.assertEqual(self.finish()["skills"][SKILL], accepted["version"])
        self.edit()
        self.assertNotEqual(self.finish()["skills"][SKILL], accepted["version"])        # the files moved on: not that version any more

    def test_every_field_the_record_had_is_still_there_and_the_fingerprint_is_the_same(self):
        record = self.finish()
        self.assertEqual(list(record)[-2:], ["settings_fingerprint", "skills"])      # the new field comes last: nothing moved
        for key in ("day", "mode", "runtime", "started_at", "finished_at", "outcome", "subtype", "duration_s", "turns", "cost_usd", "refused",
                    "note", "session_id", "claude_code_version", "sdk_version", "models", "model_usage", "limits", "settings_fingerprint"):
            self.assertIn(key, record)
        self.assertEqual(record["settings_fingerprint"], agent_record.settings_fingerprint(self.root, agent_run.DEFAULTS))

    def test_a_repo_without_skills_has_an_empty_record_of_them_and_the_run_still_records(self):
        nowhere = self.tmp / "bare"
        nowhere.mkdir()
        self.assertEqual(self.finish(nowhere)["skills"], {})

    def test_a_skill_that_cannot_be_read_does_not_fail_the_run_and_its_versions_are_left_out(self):
        path = self.root / ".claude" / "skills" / SKILL / "SKILL.md"
        path.chmod(0)
        self.addCleanup(path.chmod, stat.S_IRUSR | stat.S_IWUSR)
        if os.access(str(path), os.R_OK):
            self.skipTest("this account can read a file whatever its permissions")
        self.assertIsNone(self.finish()["skills"])


if __name__ == "__main__":
    unittest.main()
