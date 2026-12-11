"""A person's own version of a draft (premarket/review/edited.py): kept beside the agent's draft, which is never changed, and held to
the checks a draft's text is held to before it is approved."""
from __future__ import annotations

import hashlib
import json

import support
from premarket.pipeline.runner import build_evidence, write_evidence
from premarket.review.approve import record_decision
from premarket.review.edited import MAX_TEXT, BadText, text_problem
from premarket.review.gate import approval_problems, read_for_decision

SCENARIO = "worst_case"
AGENT_TEXT = "To: Broker\nPlease look at `borrow_check.csv:6`.\n"


class ApproveEdited(support.TempCase):
    def setUp(self):
        super().setUp()
        self.copy_scenario(SCENARIO)
        evidence = build_evidence(SCENARIO, self.inputs)
        write_evidence(evidence, self.runs)
        self.folder = self.runs / SCENARIO
        (self.folder / "findings.json").write_text(json.dumps(support.clean_findings(evidence)), encoding="utf-8")
        (self.folder / "drafts").mkdir()
        self.draft = self.folder / "drafts" / "Broker.md"
        self.draft.write_text(AGENT_TEXT, encoding="utf-8")
        support.passed_cite_check(self.runs, SCENARIO, self.inputs)
        self.agent_bytes = self.draft.read_bytes()
        self.digest = hashlib.sha256(self.agent_bytes).hexdigest()

    def problems(self, text):
        return approval_problems(self.folder, self.inputs / SCENARIO, support.REPO_ROOT / "config", "Broker.md", SCENARIO,
                                 read_for_decision(self.folder, "Broker.md"), text)

    def record(self, text, reject=False):
        return record_decision(self.folder, self.draft, "Ana", reject, "", self.digest, edited_text=text)[0]

    def test_an_approval_with_edits_keeps_the_persons_version_beside_the_agents_digest(self):
        mine = AGENT_TEXT + "Please answer before the open.\n"
        self.assertEqual(self.problems(mine), [])
        record = self.record(mine)
        self.assertEqual((record["decision"], record["edited"], record["text"]), ("approved", True, mine))
        self.assertEqual(record["text_sha256"], hashlib.sha256(mine.encode("utf-8")).hexdigest())
        self.assertEqual(record["sha256"], self.digest)

    def test_the_agents_draft_is_never_changed(self):
        self.record(AGENT_TEXT + "Mine.\n")
        self.assertEqual(self.draft.read_bytes(), self.agent_bytes)

    def test_the_same_text_is_not_an_edit(self):
        record = self.record(AGENT_TEXT)
        self.assertEqual((record["edited"], record["text"]), (False, None))
        self.assertNotIn("text_sha256", record)

    def test_no_text_is_not_an_edit(self):
        record = self.record(None)
        self.assertEqual((record["edited"], record["text"]), (False, None))

    def test_a_rejection_with_a_text_is_refused_and_nothing_is_written(self):
        with self.assertRaises(BadText):
            self.record("Mine.", reject=True)
        self.assertFalse((self.folder / "approvals.json").exists())

    def test_a_rejection_keeps_no_text(self):
        record = self.record(None, reject=True)
        self.assertEqual((record["decision"], record["edited"], record["text"]), ("rejected", False, None))

    def test_a_blank_or_too_long_version_is_refused(self):
        for text in ("", "  \n ", "x" * (MAX_TEXT + 1)):
            with self.subTest(length=len(text)), self.assertRaises(BadText):
                self.record(text)
        self.assertFalse((self.folder / "approvals.json").exists())

    def test_a_version_that_cannot_be_written_as_utf8_is_refused_before_any_check(self):
        # JSON may carry half of a surrogate pair ("\ud800"): it reads as a str that no file can hold.
        self.assertIsNotNone(text_problem("My words \ud800."))
        with self.assertRaises(BadText):
            self.record("My words \ud800.")
        self.assertFalse((self.folder / "approvals.json").exists())

    def test_a_version_of_the_longest_length_is_kept(self):
        text = "x" * MAX_TEXT
        self.assertEqual(self.problems(text), [])
        self.assertEqual(self.record(text)["text"], text)

    def test_the_gate_holds_a_version_with_a_worked_out_number(self):
        problems = self.problems(AGENT_TEXT + "The approval is 123.45% of the request.\n")
        self.assertEqual(len(problems), 1)
        self.assertTrue(problems[0].startswith("Your version: "), problems)
        self.assertIn("123.45%", problems[0])

    def test_the_gate_lets_a_copied_number_through(self):
        self.assertEqual(self.problems(AGENT_TEXT + "We read `borrow_check.csv:6` again.\n"), [])

    def test_the_agents_draft_alone_is_not_held_to_the_persons_numbers(self):
        self.assertEqual(self.problems(None), [])
        self.assertEqual(self.problems(AGENT_TEXT), [])

    def test_the_agents_draft_changed_since_the_check_still_holds_an_edited_approval(self):
        self.draft.write_text(AGENT_TEXT + "Later.\n", encoding="utf-8")
        problems = self.problems(AGENT_TEXT + "Mine.\n")
        self.assertTrue(any("This draft changed after the last cite check" in problem for problem in problems), problems)
