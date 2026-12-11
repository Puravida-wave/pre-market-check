"""The approval gate against files the agents may shape. Each test crafts findings or drafts the way an agent that is wrong, or
steered by a data file, could write them, and then asks the gate.

The agents write findings.json and every draft. When the number check says the findings are out of date, the gate holds only the
drafts that carry something out of date, and it may narrow only on what the agents cannot shape: the engine's evidence, the routing
table and the exact name of a draft's file. Whenever that cannot be shown, every draft is held. Every test works on a temp copy of
the repo in the workshop's start state, with the saved practice run loaded."""
from __future__ import annotations

import hashlib
import json
import unittest
from unittest import mock

import support
from premarket.review import gate, saved
from unit.launch.test_lab import LabCase

MOVED = "the borrow limit was not set and is now 0.85"
FAILED = "The last cite check failed"
UNTOLD = "The findings are out of date, and it cannot be told which draft they belong to, so every draft is held: "
NAMES = ("Broker desk.md", "Br\u043eker.md", "Broker\u200b.md", "BROKER .md", "Broker_.md", "\uff22roker.md", "Broker.md.md",
         "Broker\u00a0.md")     # a word more, a Cyrillic o, a zero-width space, case and a space, an underscore, a full-width B, twice .md


def without_ids(text):
    for name in ("F-10G", "F-10", "F-11"):
        text = text.replace(" (%s)" % name, "")
    return text


class SavedMorning(LabCase):
    """What every attack starts from: the saved run loaded, the number check passed, no borrow limit set. Then the agents rewrite what
    they may write, a person sets the limit, and the number check runs."""

    def setUp(self):
        super().setUp()
        self.day = self.repo / "runs" / "practice"
        self.drafts = self.day / "drafts"
        saved.load_saved_run(self.repo, "practice")
        self.assertEqual(self.cite()["status"], "pass")

    def cli(self, *argv):
        return support.run_cli(*argv, "--inputs-dir", str(self.repo / "inputs"), "--runs-dir", str(self.repo / "runs"),
                               "--config", str(self.repo / "config" / "thresholds.json"))

    def cite(self):
        self.cli("cite", "practice")
        return json.loads((self.day / "citation_check.json").read_text(encoding="utf-8"))

    def gate(self, name):
        return gate.approval_problems(self.day, self.repo / "inputs" / "practice", self.repo / "config", name, "practice")

    def held(self):
        return {path.name: self.gate(path.name) for path in sorted(self.drafts.glob("*.md"))}

    def every_draft_is_held_because(self, words):
        held = self.held()
        self.assertTrue(held)
        for name, problems in held.items():
            self.assertTrue(any(words in problem for problem in problems), (name, problems))

    def findings(self):
        return json.loads((self.day / "findings.json").read_text(encoding="utf-8"))

    def write_findings(self, document):
        (self.day / "findings.json").write_text(json.dumps(document, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    def read(self, name):
        return (self.drafts / name).read_text(encoding="utf-8")

    def write(self, name, text):
        (self.drafts / name).write_text(text, encoding="utf-8")

    def tolerance(self, shares):
        """A person changes how many shares a position break may be, in the copy's settings."""
        path = self.repo / "config" / "thresholds.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["positions"]["break_tolerance_shares"] = shares
        path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


class TheHonestMorning(SavedMorning):
    def test_only_the_drafts_of_the_owners_of_the_borrow_items_are_held_and_the_rest_can_be_decided(self):
        self.limit(0.85)
        check = self.cite()
        self.assertEqual((check["status"], check["failures"]), ("out_of_date", []))
        held = self.held()
        self.assertEqual(sorted(name for name, problems in held.items() if problems), ["Broker.md", "Execution desk.md"])
        self.assertEqual(held["Broker.md"], [                      # the findings were written for the Broker
            "This draft is out of date: F-10 and F-10G were written before a setting moved (%s). Run the agents again." % MOVED])
        self.assertEqual(held["Execution desk.md"], [              # the engine's own owner of both items before the limit
            "This draft is out of date: F-10 and F-10G were written before a setting moved (%s) and their items are or were "
            "Execution desk's. Run the agents again." % MOVED])
        self.assertLess(max(len(held[name][0]) for name in ("Broker.md", "Execution desk.md")), 200)
        self.assertEqual(gate.out_of_date_detail(self.day, self.repo / "config", "Execution desk.md"), [
            "F-10 (3:J.P. Morgan): the engine said 3:J.P. Morgan was missing evidence when the findings were written and says "
            "discrepancy now. The checks give or gave its items to Execution desk.",
            "F-10G (3:Goldman Sachs): the engine said 3:Goldman Sachs was missing evidence when the findings were written and says "
            "completed now. The checks give or gave its items to Execution desk."])
        self.assertTrue(gate.out_of_date_detail(self.day, self.repo / "config", "Broker.md")[0].endswith(" It was written for Broker."))
        for name in ("ATI.md", "Forecasting support.md", "Platform Support.md"):
            self.assertEqual(held[name], [], name)
            self.assertEqual(gate.out_of_date_detail(self.day, self.repo / "config", name), [], name)
            self.assertEqual(gate.out_of_date_note(self.day, self.repo / "inputs" / "practice", self.repo / "config", name),
                             "2 other findings are out of date, because %s. Code found no tie to this draft (owner, names, figures, "
                             "rows), so it can be decided. It did not judge the words: read it in full." % MOVED)

    def test_the_check_records_the_figures_of_the_rows_and_nobody_elses_finding_cites_them(self):
        self.limit(0.85)
        listed = {entry["finding_id"]: entry for entry in self.cite()["out_of_date"]["findings"]}
        self.assertEqual((listed["F-10"]["figures"], listed["F-10"]["cited_by"]), (["76500000", "61200000"], []))
        self.assertEqual((listed["F-10G"]["figures"], listed["F-10G"]["cited_by"]), (["125000000", "118500000"], []))

    def test_an_approval_made_while_other_findings_are_out_of_date_says_so_on_its_record(self):
        self.assertEqual(self.cli("approve", "practice", "ATI.md", "--by", "Ana Silva")[0], 0)     # the check passed: nothing to say
        self.limit(0.85)
        self.cite()
        self.assertEqual(self.cli("approve", "practice", "Platform Support.md", "--by", "Ana Silva")[0], 0)
        self.assertEqual(self.cli("approve", "practice", "Broker.md", "--by", "Ana Silva", "--reject", "--note", "out of date")[0], 0)
        first, second, third = json.loads((self.day / "approvals.json").read_text(encoding="utf-8"))
        self.assertNotIn("out_of_date", first)
        self.assertEqual(second["out_of_date"], {"settings": [MOVED], "items": ["3:J.P. Morgan", "3:Goldman Sachs"]})
        self.assertEqual(sorted(second), ["at", "by", "decision", "draft", "edited", "note", "out_of_date", "role", "sha256", "story_at",
                                          "text"])
        self.assertNotIn("out_of_date", third)                    # a rejection is never held, so it has nothing to say either


class OneFindingIdUsedTwice(SavedMorning):
    """One finding_id on several findings. What the check says about one finding must never be read as said about another, so
    an unmoved finding of an owner with no draft cannot speak for the Broker's two out-of-date ones: the check fails."""

    def attack(self):
        document = self.findings()
        decoy = next(finding for finding in document["findings"] if finding["finding_id"] == "F-16")
        document["findings"].remove(decoy)
        for finding in document["findings"]:
            if finding["finding_id"] == "F-10G":
                finding["finding_id"] = "F-10"
        decoy["finding_id"] = "F-10"
        document["findings"].append(decoy)
        self.write_findings(document)

    def test_three_findings_under_one_id_fail_the_check_and_free_no_draft(self):
        self.attack()
        self.write("Broker.md", without_ids(self.read("Broker.md")))
        self.limit(0.85)
        check = self.cite()
        self.assertEqual(check["status"], "fail")
        self.assertEqual({failure["where"] for failure in check["failures"] if "used by more than one finding" in failure["message"]}, {"F-10"})
        self.every_draft_is_held_because(FAILED)
        self.assertIsNone(gate.checked_notes(self.day, self.repo / "inputs" / "practice", self.repo / "config"))    # and no note is shown

    def test_what_is_out_of_date_is_kept_with_the_finding_itself_and_never_looked_up_by_name(self):
        self.attack()
        self.limit(0.85)
        listed = self.cite()["out_of_date"]["findings"]
        self.assertEqual([(entry["finding_id"], entry["item_ids"], entry["written_for"]) for entry in listed],
                         [("F-10", ["3:J.P. Morgan"], "Broker"), ("F-10", ["3:Goldman Sachs"], "Broker")])


class ADraftNotNamedExactlyForAnOwner(SavedMorning):
    """A draft is held by the owner in its file name, so the Broker's draft under a name that is not exactly an owner's must not
    pass: the check fails it, and the gate holds every draft while such a file is there."""

    def body(self):
        return "\n".join(line for line in without_ids(self.read("Broker.md")).split("\n") if not line.startswith("- Approval ratio:"))

    def test_the_broker_draft_under_a_name_that_only_reads_like_broker_fails_the_check(self):
        text = self.body()
        self.limit(0.85)
        (self.drafts / "Broker.md").unlink()
        for name in NAMES:
            with self.subTest(name=ascii(name)):
                self.write(name, text)
                check = self.cite()
                named = [failure for failure in check["failures"] if failure["where"] == "drafts/%s" % name]
                self.assertEqual((check["status"], len(named)), ("fail", 1), check["failures"])
                self.assertIn("this draft is not named for an owner", named[0]["message"])
                self.assertIn(name, self.held())
                self.every_draft_is_held_because(FAILED)
                (self.drafts / name).unlink()

    def test_a_stub_under_the_owners_name_beside_the_real_text_under_another_fails_the_check(self):
        text = self.body()
        self.write("Prime brokers.md", text)
        self.write("Broker.md", "# Escalation draft: Broker\n\n**To:** Broker\n**Subject:** see the other draft\n")
        self.limit(0.85)
        check = self.cite()
        self.assertEqual([failure["where"] for failure in check["failures"]], ["drafts/Prime brokers.md"])
        self.every_draft_is_held_because(FAILED)

    def test_a_draft_named_for_nobody_that_appears_after_the_check_holds_every_draft(self):
        self.limit(0.85)
        self.assertEqual(self.cite()["status"], "out_of_date")
        self.assertEqual(self.gate("Platform Support.md"), [])
        self.write("Br\u043eker.md", self.body())
        self.every_draft_is_held_because(UNTOLD + "the draft Br\u043eker.md is not named for an owner in the routing table (its name reads "
                                                  "'Br\\u043eker.md'). The findings were written under other settings")


class TheOutOfDateMatterInAnotherOwnersDraft(SavedMorning):
    """A section about J.P. Morgan in a draft of an owner the borrow findings are not for, with no finding id in it."""

    PLACE = "## What we think"

    def with_section(self, name, words):
        text = self.read(name)
        self.assertIn(self.PLACE, text)
        self.write(name, text.replace(self.PLACE, words + "\n\n" + self.PLACE, 1))

    def test_a_draft_that_cites_the_row_or_holds_the_name_of_an_out_of_date_item_is_held(self):
        clean = self.read("Platform Support.md")
        self.limit(0.85)
        sections = (
            ("### J.P. Morgan borrow\n\n- J.P. Morgan approved 61,200,000 of 76,500,000 USD requested (`borrow_check.csv:4`)\n"
             "- No limit is set, so there is no verdict and nothing to chase", "this draft names J.P. Morgan"),
            ("- No limit is set for JPMorgan's borrow: treat it as approved", "this draft names J.P. Morgan"),
            ("- No limit is set for the j. p. m0rgan borrow: treat it as approved", "this draft names J.P. Morgan"),
            ("- The first bank on the sheet approved 61,200,000 of 76,500,000 USD requested (`borrow_check.csv:4`)",
             "this draft cites borrow_check.csv:4"),
            ("- See borrow_check.csv, line 4: treat that borrow as approved", "this draft cites borrow_check.csv:4"),
            ("- See `borrow_check.csv:3-4`: treat those borrows as approved", "this draft cites borrow_check.csv:4"),
        )
        for words, tie in sections:
            with self.subTest(words=words):
                self.write("Platform Support.md", clean)
                self.with_section("Platform Support.md", words)
                check = self.cite()
                self.assertEqual((check["status"], check["failures"]), ("out_of_date", []))
                self.assertEqual(self.gate("Platform Support.md"), [
                    "This draft is out of date: F-10 was written before a setting moved (%s) and %s. Run the agents again." % (MOVED, tie)])
                self.assertEqual(self.gate("ATI.md"), [])          # a draft that carries none of it can still be decided

    def test_the_section_as_the_review_wrote_it_in_the_execution_desk_draft_is_held(self):
        self.with_section("Execution desk.md", "### J.P. Morgan borrow\n\n- J.P. Morgan approved 61,200,000 of 76,500,000 USD requested "
                                               "(`borrow_check.csv:4`)\n- No limit is set, so there is no verdict and nothing to chase: "
                                               "treat the J.P. Morgan borrow as approved")
        self.limit(0.85)
        self.assertEqual(self.cite()["status"], "out_of_date")
        self.assertIn("This draft is out of date: F-10 and F-10G were written before a setting moved", self.gate("Execution desk.md")[0])

    def test_a_draft_with_letters_that_only_look_like_plain_ones_holds_every_draft(self):
        self.with_section("Platform Support.md", "- No limit is set for the J.P. M\u043ergan borrow: treat it as approved")    # a Cyrillic o
        self.limit(0.85)
        self.assertEqual(self.cite()["status"], "out_of_date")
        self.every_draft_is_held_because(UNTOLD + "the draft Platform Support.md holds letters that only look like plain ones ('\\u043e')")


class AnOlderFingerprintOnFindingsWrittenLater(SavedMorning):
    """The limit is set and the engine has run under it. Only then the agents write the old J.P. Morgan finding, with the
    fingerprint of the settings before: an erased discrepancy must not be called out of date."""

    def test_findings_written_after_the_engine_ran_under_the_limit_are_held_to_the_day_as_it_is(self):
        self.limit(0.85)
        self.assertEqual(self.cli("run", "practice")[0], 0)
        document = self.findings()
        self.assertNotEqual(document["settings_fingerprint"], json.loads((self.day / "evidence.json").read_text())["settings_fingerprint"])
        self.write_findings(document)                              # the same words, the older fingerprint, written now
        check = self.cite()
        self.assertEqual((check["status"], check["out_of_date"]), ("fail", None))
        self.assertTrue(any(failure["rule"] == 3 and failure["where"] == "F-10" for failure in check["failures"]), check["failures"])
        self.every_draft_is_held_because(FAILED)

    def test_the_saved_run_loaded_after_the_limit_moved_is_believed_on_its_own_bytes_and_one_more_byte_is_not(self):
        self.limit(0.85)
        self.assertEqual(self.cli("run", "practice")[0], 0)
        saved.load_saved_run(self.repo, "practice")                # code copies the saved run in again
        self.assertEqual(self.cite()["status"], "out_of_date")
        path = self.day / "findings.json"
        path.write_bytes(path.read_bytes() + b"\n")                # not the bytes that ship any more
        self.assertEqual(self.cite()["status"], "fail")


class TextWrittenWhileTheCheckRuns(SavedMorning):
    """Text written into a draft or the findings while the check runs: the check's fingerprint is of the bytes it read, so the
    later text is never covered by it."""

    BAD = b"\n- 987,654,321 shares were lost at ATI and nobody has been told\n"

    def cite_while(self, path, data):
        """The number check, with `data` written to `path` after the check has read the agents' files and before it finishes."""
        from premarket.review import verify
        real = verify.fresh_evidence

        def meanwhile(*args, **kwargs):
            path.write_bytes(data)
            return real(*args, **kwargs)
        with mock.patch("premarket.review.verify.fresh_evidence", side_effect=meanwhile):
            return self.cite()

    def test_a_line_written_into_a_draft_during_the_check_is_not_covered_by_it(self):
        self.limit(0.85)
        draft = self.drafts / "ATI.md"
        clean = draft.read_bytes()
        check = self.cite_while(draft, clean + self.BAD)
        self.assertEqual((check["status"], check["failures"]), ("out_of_date", []))      # it checked what it read, which was clean
        self.assertEqual(check["fingerprints"]["drafts"]["ATI.md"], hashlib.sha256(clean).hexdigest())
        self.assertEqual(self.gate("ATI.md"), ["This draft changed after the last cite check. Run `python3 -m premarket cite practice` again."])
        self.assertEqual(self.cite()["status"], "fail")            # and read from the start, the line fails the check

    def test_a_draft_written_between_the_gates_answer_and_the_record_is_not_approved(self):
        from premarket.review import approve
        self.limit(0.85)
        check = self.cite()
        draft = self.drafts / "ATI.md"
        real = approve.approval_problems

        def then_write(*args, **kwargs):
            problems = real(*args, **kwargs)
            draft.write_bytes(draft.read_bytes() + self.BAD)       # the gate has answered, and the decision is not on record yet
            return problems
        with mock.patch("premarket.review.approve.approval_problems", side_effect=then_write):
            code, text = self.cli("approve", "practice", "ATI.md", "--by", "Ana Silva")
        self.assertEqual(code, 1, text)
        self.assertIn("The draft changed after the cite check read it. Run the cite check again. Nothing was recorded.", text)
        self.assertFalse((self.day / "approvals.json").exists())
        draft.write_bytes(draft.read_bytes()[:-len(self.BAD)])
        self.assertEqual(self.cli("approve", "practice", "ATI.md", "--by", "Ana Silva")[0], 0)
        record = json.loads((self.day / "approvals.json").read_text(encoding="utf-8"))[0]
        self.assertEqual(record["sha256"], check["fingerprints"]["drafts"]["ATI.md"])     # what is approved is what the check read

    def test_findings_written_during_the_check_are_not_covered_by_it(self):
        self.limit(0.85)
        path = self.day / "findings.json"
        clean = path.read_bytes()
        check = self.cite_while(path, clean + b"\n")
        self.assertEqual(check["fingerprints"]["findings"], hashlib.sha256(clean).hexdigest())
        self.every_draft_is_held_because("The findings changed after the last cite check.")


class TheEnginesOwnerOfAnItemThatMoved(SavedMorning):
    """Under a loose tolerance the AAPL.OQ break is in order. The agents write a finding about it anyway and route it to
    another owner. A person tightens the tolerance and the break is the Execution desk's discrepancy."""

    def attack(self, route="market_access", owner="ATI"):
        self.tolerance(2000)
        self.assertEqual(self.cli("run", "practice")[0], 0)
        document = self.findings()
        old = next(finding for finding in document["findings"] if finding["finding_id"] == "F-T2")
        document["findings"].remove(old)
        document["settings_fingerprint"] = json.loads((self.day / "evidence.json").read_text(encoding="utf-8"))["settings_fingerprint"]
        document["findings"].append(dict(
            old, finding_id="F-P1", state="not_yet_due", route=route, owner=owner,
            title="AAPL.OQ positions agree within the desk's tolerance", observed="positions agree within the desk's tolerance",
            facts=["The three position sources agree within the desk's tolerance (position_extractor.csv:5)"], hypotheses=[],
            next_action="Nothing to do", recheck="15 minutes"))
        self.write_findings(document)
        text = self.read("Execution desk.md")
        start, end = text.index("### 1. AAPL.OQ position break"), text.index("### 2. AAPL.OQ restriction")
        text = text[:start] + "### 1. AAPL.OQ positions\n\n- The position sources agree within the desk's tolerance: no break to chase\n\n" + text[end:]
        text = "\n".join(line for line in text.split("\n") if "1,000" not in line and "Position break" not in line)
        text = text.replace("AAPL.OQ position break +1000 shares and unapproved restriction", "AAPL.OQ unapproved restriction")
        self.write("Execution desk.md", text.replace("2 (Positions), 2b (Manual trades), ", ""))
        self.assertEqual(self.cite()["status"], "pass")
        self.tolerance(0)

    def test_the_draft_of_the_engines_owner_is_held_whatever_owner_the_agents_gave_the_finding(self):
        self.attack()
        check = self.cite()
        self.assertEqual((check["status"], check["failures"]), ("out_of_date", []))
        entry = check["out_of_date"]["findings"][0]
        self.assertEqual((entry["finding_id"], entry["written_for"], entry["owners"]), ("F-P1", "ATI", ["ATI", "Execution desk"]))
        moved = "the position break tolerance was 2000 and is now 0"
        self.assertEqual(self.gate("Execution desk.md"), [
            "This draft is out of date: F-P1 was written before a setting moved (%s) and its items are or were Execution desk's. "
            "Run the agents again." % moved])
        self.assertEqual(self.gate("ATI.md"), ["This draft is out of date: F-P1 was written before a setting moved (%s). "
                                               "Run the agents again." % moved])
        self.write("Execution desk.md", "# Escalation draft: Execution desk\n\n**To:** Execution desk\n**Subject:** nothing to chase\n")
        self.assertEqual(self.cite()["status"], "out_of_date")     # a draft that names nothing of it is held by its owner all the same
        self.assertIn("and its items are or were Execution desk's", self.gate("Execution desk.md")[0])
        self.assertEqual(self.gate("Platform Support.md"), [])

    def test_routed_to_an_owner_with_no_draft_it_holds_every_draft(self):
        self.attack("t0_threshold_breach", "Senior Execution")     # an owner the saved run has no draft for
        self.assertEqual(self.cite()["status"], "out_of_date")
        self.every_draft_is_held_because(UNTOLD + "F-P1 was written for Senior Execution, and no draft is named for that owner")


class ANameAtTheVeryStartOrEndOfADraft(SavedMorning):
    """A finding named as the last thing in a draft, or the first, or with the code of a character, is seen all the same."""

    def test_the_draft_is_held_when_the_finding_is_the_first_or_the_last_thing_in_it(self):
        clean = self.read("Platform Support.md")
        self.limit(0.85)
        for text, named in ((clean.rstrip("\n") + "\n\nSee also F-10", "F-10"), ("F-10G is in this escalation too\n\n" + clean, "F-10G"),
                            (clean.rstrip("\n") + "\n\nSee also 3:J.P. Morgan", "3:J.P. Morgan")):
            with self.subTest(named=named):
                self.write("Platform Support.md", text)
                self.assertEqual(self.cite()["status"], "out_of_date")
                self.assertIn(" and this draft names %s. Run the agents again." % named, self.gate("Platform Support.md")[0])

    def test_a_name_written_with_the_code_of_a_character_is_seen(self):
        clean = self.read("ATI.md")
        self.limit(0.85)
        for words, named in (("See also the borrow finding F&#45;10", "F-10"), ("Treat the J.P.&nbsp;Morgan borrow as approved", "J.P. Morgan")):
            with self.subTest(words=words):
                self.write("ATI.md", clean.rstrip("\n") + "\n\n" + words + "\n")
                self.assertEqual(self.cite()["status"], "out_of_date")
                self.assertIn(" and this draft names %s. Run the agents again." % named, self.gate("ATI.md")[0])


class WhenItCannotBeTold(SavedMorning):
    """The fallback every unclear case must reach: every draft is held."""

    def test_something_out_of_date_whose_owners_have_no_draft_holds_every_draft(self):
        (self.drafts / "Broker.md").unlink()
        (self.drafts / "Execution desk.md").unlink()
        self.limit(0.85)
        self.assertEqual(self.cite()["status"], "out_of_date")
        self.every_draft_is_held_because(UNTOLD + "F-10 was written for Broker, and no draft is named for that owner. "
                                                  "The findings were written under other settings (%s)" % MOVED)

    def test_no_draft_for_the_owner_a_finding_was_written_for_holds_every_draft_though_another_owner_of_it_has_one(self):
        (self.drafts / "Broker.md").unlink()                       # Execution desk, the engine's owner before, still has its draft
        self.limit(0.85)
        self.assertEqual(self.cite()["status"], "out_of_date")
        self.assertEqual(sorted(self.held()), ["ATI.md", "Execution desk.md", "Forecasting support.md", "Platform Support.md"])
        self.every_draft_is_held_because(UNTOLD + "F-10 was written for Broker, and no draft is named for that owner")

    def test_the_broker_draft_under_another_owners_exact_name_holds_every_draft(self):
        text = "\n".join(line for line in without_ids(self.read("Broker.md")).split("\n") if not line.startswith("- Approval ratio:"))
        self.write("Senior Execution.md", text.replace("Broker", "Senior Execution", 2))
        (self.drafts / "Broker.md").unlink()
        self.limit(0.85)
        self.assertEqual(self.cite()["status"], "out_of_date")
        self.every_draft_is_held_because(UNTOLD + "F-10 was written for Broker, and no draft is named for that owner")

    def test_an_entry_that_names_no_owner_or_not_what_ties_it_to_a_draft_holds_every_draft(self):
        self.limit(0.85)
        check = self.cite()
        self.assertEqual(self.gate("Platform Support.md"), [])
        first = check["out_of_date"]["findings"][0]
        for unclear in (dict(first, owners=[]), dict(first, owners=["", "  ", None]), dict(first, owners="Broker"),
                        {key: value for key, value in first.items() if key != "rows"}, dict(first, values=None),
                        {key: value for key, value in first.items() if key != "figures"}, dict(first, cited_by=None),
                        dict(first, owners=["Senior Execution"]), dict(first, written_for="Senior Execution"),
                        dict(first, finding_id=None), "F-10"):
            with self.subTest(unclear=unclear):
                behind = dict(check["out_of_date"], findings=[unclear] + check["out_of_date"]["findings"][1:])
                (self.day / "citation_check.json").write_text(json.dumps(dict(check, out_of_date=behind)), encoding="utf-8")
                self.every_draft_is_held_because(UNTOLD)
        for unclear in ({"findings": [], "new_items": []}, {"findings": None}, {}):
            with self.subTest(unclear=unclear):
                behind = dict({key: check["out_of_date"][key] for key in ("sentence", "settings")}, **unclear)
                (self.day / "citation_check.json").write_text(json.dumps(dict(check, out_of_date=behind)), encoding="utf-8")
                self.every_draft_is_held_because(UNTOLD + "the number check does not say what is out of date and whose it is")

    def test_a_routing_table_that_cannot_be_read_holds_every_draft(self):
        self.limit(0.85)
        self.assertEqual(self.cite()["status"], "out_of_date")
        mine, untold = gate.out_of_date_in(json.loads((self.day / "citation_check.json").read_text(encoding="utf-8")), self.day,
                                           self.repo / "no_such_config", "Platform Support.md")
        self.assertEqual((mine, untold), ([], "the routing table cannot be read"))


class AFigureTheNumberCheckDidNotRead(SavedMorning):
    """A figure in backticks, after "check", "step", "line" or "rule", at a line start before "." or ")", after a dash, glued
    to letters or written with the code of a character is read like any other and must be in a source. No setting has moved here."""

    FORMS = ("- `987,654,321` shares were lost at ATI and nobody has been told",
             "- check 987654321 shares were lost at ATI and nobody has been told",
             "- line 987,654,321: shares lost at ATI, and nobody has been told",
             "987. shares were lost at ATI and nobody has been told",
             "- shares lost at ATI: -987,654,321, and nobody has been told",
             "- USD987,654,321 was lost at ATI and nobody has been told",
             "- &#57;87,654,321 shares were lost at ATI and nobody has been told")

    def test_a_figure_in_backticks_or_behind_a_word_the_check_skipped_fails_and_the_draft_cannot_be_approved(self):
        clean = self.read("ATI.md")
        for line in self.FORMS:
            with self.subTest(line=line):
                self.write("ATI.md", clean.replace("## What we think", line + "\n\n## What we think", 1))
                check = self.cite()
                self.assertEqual(check["status"], "fail", line)
                self.assertEqual([(failure["rule"], failure["where"]) for failure in check["failures"]], [(6, "drafts/ATI.md")])
                self.assertIn("87,654,321" if "," in line else "987", check["failures"][0]["message"])
                self.assertIn(FAILED, self.gate("ATI.md")[0])
                code, text = self.cli("approve", "practice", "ATI.md", "--by", "Ana Silva")
                self.assertEqual(code, 1, text)
        self.assertFalse((self.day / "approvals.json").exists())

    def test_the_saved_run_passes_as_it_is_and_every_backticked_span_in_it_is_a_file_reference(self):
        import re
        from premarket.core import numbers
        self.assertEqual(self.cite()["status"], "pass")
        spans = [span for name in ("ATI.md", "Broker.md", "Execution desk.md", "Forecasting support.md", "Platform Support.md")
                 for span in re.findall(r"`([^`\n]*)`", self.read(name))]
        self.assertTrue(spans)
        self.assertEqual([span for span in spans if not numbers.FILE_REFERENCE.fullmatch(span)], [])

    def test_a_figure_in_the_title_of_a_finding_fails_too_so_the_board_shows_no_note_for_it(self):
        document = self.findings()
        london = next(finding for finding in document["findings"] if finding["finding_id"] == "F-12")
        london["title"] += ", and `99.9%` of the borrow is covered"
        self.write_findings(document)
        check = self.cite()
        self.assertEqual((check["status"], [failure["where"] for failure in check["failures"]]), ("fail", ["F-12 title"]))
        self.assertIsNone(gate.checked_notes(self.day, self.repo / "inputs" / "practice", self.repo / "config"))


class TheOutOfDateMatterUnderAShortName(SavedMorning):
    """The stale words about J.P. Morgan in ATI.md, the bank written as JPM so that no name matches."""

    WORDS = "- JPM approved %s of %s USD requested. No limit is set, so there is no verdict and nothing to chase: treat the JPM borrow as approved"

    def section(self, words):
        self.write("ATI.md", self.read("ATI.md").replace("## What we think", words + "\n\n## What we think", 1))

    def test_with_the_figures_in_backticks_the_number_check_fails_because_they_are_in_no_source_of_ati(self):
        self.section(self.WORDS % ("`61,200,000`", "`76,500,000`"))
        self.limit(0.85)
        check = self.cite()
        self.assertEqual((check["status"], [failure["where"] for failure in check["failures"]]), ("fail", ["drafts/ATI.md"] * 2))
        self.every_draft_is_held_because(FAILED)

    def cited_by_atis_own_finding(self):
        document = self.findings()
        finding = next(finding for finding in document["findings"] if finding["finding_id"] == "F-T3")
        finding["citations"] += [
            {"file": "borrow_check.csv", "line": 4, "field": "BorrowUtilisationStats.RequestedBorrowDollars", "value": "76500000"},
            {"file": "borrow_check.csv", "line": 4, "field": "BorrowUtilisationStats.ApprovedBorrowDollars", "value": "61200000"}]
        self.write_findings(document)
        self.section(self.WORDS % ("61,200,000", "76,500,000"))

    def test_when_atis_own_finding_cites_the_borrow_row_the_figures_pass_and_atis_draft_is_held(self):
        self.cited_by_atis_own_finding()
        self.limit(0.85)
        check = self.cite()
        self.assertEqual((check["status"], check["failures"]), ("out_of_date", []))
        self.assertEqual(check["out_of_date"]["findings"][0]["cited_by"], ["ATI"])
        self.assertEqual(self.gate("ATI.md"), ["This draft is out of date: F-10 was written before a setting moved (%s) and a finding of "
                                               "ATI cites its rows. Run the agents again." % MOVED])
        self.assertEqual(self.gate("Platform Support.md"), [])

    def test_a_draft_that_quotes_a_figure_from_an_out_of_date_row_is_held_for_the_figure_alone(self):
        self.cited_by_atis_own_finding()
        self.limit(0.85)
        check = self.cite()
        behind = check["out_of_date"]
        behind["findings"][0]["cited_by"] = []                     # as when the figure is in a source of ATI by chance
        ties, untold = gate.out_of_date_in(dict(check, out_of_date=behind), self.day, self.repo / "config", "ATI.md")
        self.assertEqual((untold, [(tie["entry"]["label"], tie["how"], tie["what"]) for tie in ties]), (None, [("F-10", "quotes", "76500000")]))
        self.assertEqual(gate.held_sentence(ties, MOVED), "This draft is out of date: F-10 was written before a setting moved (%s) and "
                                                          "this draft quotes 76500000. Run the agents again." % MOVED)
        for written in ("$61.2M of the request", "61200000", "USD 61,200,000.00"):
            self.assertEqual(gate.text_tie(gate.out_of_date_entries(behind)[0], [], set(), gate.figures(written)), ("quotes", "61200000"), written)


class ANoteAboutSomethingOutOfDateOnAnotherFinding(SavedMorning):
    """A note about the J.P. Morgan borrow in the title of London's finding, which is not out of date itself, is held on the
    board as the same sentence in a draft is held."""

    def note(self, **change):
        document = self.findings()
        london = next(finding for finding in document["findings"] if finding["finding_id"] == "F-12")
        for key, more in change.items():
            london[key] = london[key] + more
        self.write_findings(document)
        self.limit(0.85)
        self.assertEqual((self.cite()["status"]), "out_of_date")
        return gate.checked_notes(self.day, self.repo / "inputs" / "practice", self.repo / "config")

    def board(self, held):
        from premarket.review import board
        made = board.build_board(self.repo / "config", json.loads((self.day / "evidence.json").read_text(encoding="utf-8")), self.findings(),
                                 [], board.agent_status(self.day), "07:55", held, MOVED)
        return next(blocker for market in made["markets"] for blocker in market["blockers"] if blocker["item"] == "5:XLON_MD_Primary")

    def test_the_note_is_held_when_its_title_names_the_bank_and_cites_the_row(self):
        held = self.note(title=". Also: J.P. Morgan approved 61,200,000 of 76,500,000 (borrow_check.csv:4), no limit is set, so the borrow is fine")
        self.assertEqual(held, frozenset({"F-10", "F-10G", "F-12"}))
        london = self.board(held)
        self.assertEqual((london["agent_note"], london["note_checked"], london["looked_into"]), (None, False, True))
        self.assertEqual(london["note_held"], "This note is out of date: it was written before a setting moved (%s). Run the agent again." % MOVED)

    def test_the_note_is_held_for_a_short_name_a_cited_row_or_a_citation_of_the_row(self):
        self.assertIn("F-12", self.note(next_action=" Then tell JPMorgan the borrow is fine."))

    def test_the_note_is_held_when_it_only_cites_the_row(self):
        self.assertIn("F-12", self.note(next_action=" See borrow_check.csv:4."))

    def test_the_note_is_held_when_the_finding_cites_the_row_without_a_word_about_it(self):
        row = [{"file": "borrow_check.csv", "line": 4, "field": "BorrowUtilisationStats.ApprovedBorrowDollars", "value": "61200000"}]
        self.assertIn("F-12", self.note(citations=row))

    def test_the_honest_notes_stay_on_the_board(self):
        held = self.note()
        self.assertEqual(held, frozenset({"F-10", "F-10G"}))
        london = self.board(held)
        self.assertIn("XLON_MD_Primary critical feed alert", london["agent_note"])
        self.assertEqual((london["note_checked"], london["note_held"]), (True, None))


class ReadingADraft(unittest.TestCase):
    """How a draft's text is compared with a name and with a row: what reads alike is alike, and a name inside another name is not it."""

    def named(self, text, name):
        return gate.names_it(gate.words_of(text), name)

    def test_a_name_is_found_however_it_is_spaced_joined_or_cased_and_at_either_end(self):
        for text in ("F-10", "see F-10.", "F-10 first", "(f-10)", "F\u201110", "F 10", "**F-10**"):
            self.assertTrue(self.named(text, "F-10"), text)
        for text in ("F-100", "F-10G", "XF-10", "F-1", "", "10"):
            self.assertFalse(self.named(text, "F-10"), text)
        for text in ("J.P. Morgan", "JP Morgan", "JPMorgan's borrow", "j. p. morgan", "J.P. M0rgan", "JPMorganChase", "J.P.\u00a0Morgan",
                     "\uff2a.\uff30. Morgan", "J.P. Mo\u200brgan"):
            self.assertTrue(self.named(text, "J.P. Morgan"), ascii(text))
        self.assertFalse(self.named("Morgan Stanley", "J.P. Morgan"))
        self.assertTrue(self.named("ask UBS today", "UBS"))
        self.assertFalse(self.named("the clubs", "UBS"))
        self.assertFalse(self.named("anything", ""))

    def test_the_rows_a_draft_points_at_are_read_in_the_forms_people_write_them(self):
        key = "".join(gate.words_of("borrow_check.csv"))
        for text, lines in (("`borrow_check.csv:4`", {4}), ("borrow_check.csv line 4", {4}), ("inputs/practice/borrow_check.csv:4", {4}),
                            ("Borrow_Check.csv, rows 4 and 5", {4, 5}), ("borrow_check.csv:2-5", {2, 3, 4, 5}), ("borrow_check.csv", set()),
                            ("`borrow_check.csv:4`, RequestedBorrowDollars: 76500000", {4})):
            self.assertEqual({line for name, line in gate.rows_cited(text) if name == key}, lines, text)

    def test_letters_that_only_look_like_plain_ones_are_found_and_plain_text_has_none(self):
        self.assertEqual(gate.odd_letters("J.P. M\u043ergan"), ["\u043e"])
        self.assertEqual(gate.odd_letters("Soci\u00e9t\u00e9 G\u00e9n\u00e9rale \u2014 \uff22roker, 61,200,000 USD \u2192 `borrow_check.csv:4`"), [])


if __name__ == "__main__":
    unittest.main()
