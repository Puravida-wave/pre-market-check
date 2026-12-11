"""The numbers behind the run flow are a view of what the run has written. They never invent a state. The app reads three things of
them: `totals`, `cardHead` and `flow`."""
from __future__ import annotations

import hashlib
import json
import unittest

import support
from premarket.skills import adoption
from premarket.practice.canvas import build_data
from premarket.pipeline.runner import build_evidence, write_evidence


class RunCanvas(support.TempCase):
    def engine_only(self, scenario):
        write_evidence(build_evidence(scenario, support.INPUTS, support.config_with(support.ACCEPTANCE_SETTINGS)), self.runs)
        return build_data(scenario, support.INPUTS, self.runs)

    def write(self, name, content):
        folder = self.runs / "worst_case"
        (folder / name).write_text(json.dumps(content), encoding="utf-8")

    def with_agent(self, drafts=("Platform Support", "ATI")):
        self.engine_only("worst_case")
        self.write("findings.json", {"findings": [{"title": "t", "owner": "ATI"}]})
        (self.runs / "worst_case" / "drafts").mkdir()
        for name in drafts:
            (self.runs / "worst_case" / "drafts" / (name + ".md")).write_text("draft", encoding="utf-8")

    def sha(self, draft):
        """The sha256 of the draft file as it is now: what `approve` records."""
        return hashlib.sha256((self.runs / "worst_case" / "drafts" / (draft + ".md")).read_bytes()).hexdigest()

    def approvals(self, *decisions):
        """Record decisions like `approve`: after the ones already on record, with the sha256 of the draft now."""
        path = self.runs / "worst_case" / "approvals.json"
        records = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
        records += [{"draft": draft + ".md", "sha256": self.sha(draft), "decision": decision, "by": "A",
                     "at": "2026-11-04T08:00:00Z", "note": ""} for draft, decision in decisions]
        self.write("approvals.json", records)

    def rewrite(self, draft, text="edited after the decision"):
        (self.runs / "worst_case" / "drafts" / (draft + ".md")).write_text(text, encoding="utf-8")

    def test_no_canvas_before_the_engine_has_run(self):
        self.assertIsNone(build_data("worst_case", support.INPUTS, self.runs))

    def test_it_holds_what_the_app_reads_and_nothing_else(self):
        self.assertEqual(sorted(self.engine_only("worst_case")), ["cardHead", "flow", "totals"])

    def test_worst_case_counts_come_from_the_engine(self):
        data = self.engine_only("worst_case")
        gap = support.ratio_gap()   # J.P. Morgan is one more flag once the approval-ratio rule is built (chapter 3)
        self.assertEqual(data["totals"], {"files": 22, "checks": 18, "items": 105, "open": 38 - gap, "flags": 42 - gap,
                                          "findings": 0, "threads": 8, "drafts": 0, "approved": 0, "sent": 0})
        self.assertEqual(data["flow"], "22 files → %d flags → ? findings → 0 sent" % (42 - gap))
        self.assertRegex(data["cardHead"], r"^.+ · \d+ pre-open · \d+ open$")

    def test_after_the_agent_the_flow_counts_its_findings(self):
        self.with_agent()
        data = build_data("worst_case", support.INPUTS, self.runs)
        self.assertEqual(data["totals"]["findings"], 1)
        self.assertEqual(data["totals"]["threads"], 8)
        self.assertIn("→ 1 finding →", data["flow"])

    def test_a_clean_day_has_no_threads(self):
        self.assertEqual(self.engine_only("best_case")["totals"]["threads"], 0)

    def test_drafts_wait_for_a_person_and_nothing_is_sent(self):
        self.with_agent()
        data = build_data("worst_case", support.INPUTS, self.runs)
        self.assertEqual((data["totals"]["drafts"], data["totals"]["approved"], data["totals"]["sent"]), (2, 0, 0))

    def test_part_decided_drafts_show_the_approved_count(self):
        self.with_agent()
        self.approvals(("Platform Support", "approved"))
        self.assertEqual(build_data("worst_case", support.INPUTS, self.runs)["totals"]["approved"], 1)

    def test_the_latest_decision_on_a_draft_counts(self):
        self.with_agent(drafts=("ATI",))
        self.approvals(("ATI", "approved"), ("ATI", "rejected"))
        self.assertEqual(build_data("worst_case", support.INPUTS, self.runs)["totals"]["approved"], 0)

    def test_a_draft_edited_after_it_was_decided_is_waiting_again(self):
        self.with_agent()
        self.approvals(("Platform Support", "approved"), ("ATI", "approved"))
        self.rewrite("Platform Support")
        self.assertEqual(build_data("worst_case", support.INPUTS, self.runs)["totals"]["approved"], 1)  # the approval was of text that is gone
        self.rewrite("ATI")
        self.assertEqual(build_data("worst_case", support.INPUTS, self.runs)["totals"]["approved"], 0)

    def test_a_new_decision_on_the_edited_text_counts_and_only_the_latest_is_judged(self):
        self.with_agent(drafts=("ATI",))
        self.approvals(("ATI", "approved"))
        self.rewrite("ATI", "version two")
        self.assertEqual(build_data("worst_case", support.INPUTS, self.runs)["totals"]["approved"], 0)
        self.approvals(("ATI", "approved"))  # a person reads version two and approves it
        self.assertEqual(build_data("worst_case", support.INPUTS, self.runs)["totals"]["approved"], 1)
        self.rewrite("ATI", "version three")  # and it changes again: the older matches do not rescue it
        self.assertEqual(build_data("worst_case", support.INPUTS, self.runs)["totals"]["approved"], 0)

    def test_a_decision_with_no_sha256_does_not_count(self):
        self.with_agent(drafts=("ATI",))
        self.write("approvals.json", [{"draft": "ATI.md", "decision": "approved", "by": "A", "at": "t"}])
        self.assertEqual(build_data("worst_case", support.INPUTS, self.runs)["totals"]["approved"], 0)

    def test_the_canvas_and_the_usage_note_apply_the_same_rule(self):
        from premarket.practice import canvas
        self.assertIs(canvas.decision_standing, adoption.decision_standing)  # one rule, not two copies
        self.with_agent()
        self.approvals(("Platform Support", "approved"), ("ATI", "approved"))
        self.rewrite("ATI")
        data = build_data("worst_case", support.INPUTS, self.runs)
        facts = adoption.usage_facts(self.tmp)
        self.assertEqual((data["totals"]["approved"], facts["approved"]), (1, 1))
        self.assertEqual((facts["waiting"], facts["changed"]), (1, 1))


if __name__ == "__main__":
    unittest.main()
