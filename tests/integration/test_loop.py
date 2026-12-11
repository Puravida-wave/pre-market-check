"""How the agent learns, and what "trained" means: memory/ (open issues a person approved), feedback/ (what the desk said of drafts, and
the changes proposed from it), evals/reference/ (the answers the agent is tested against) and the three examples that ship, marked as
examples and put back by `lab workshop --yes`. Weights never change: the skills, their examples and the answer key do."""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout

import support
from premarket.launch import lab
from premarket.days import score

ROOT = support.REPO_ROOT
SHIPPED = ("memory/practice.json", "feedback/practice/example-broker-rejected.json", "feedback/proposals/2026-11-30-escalation-draft.md")


def load(relative):
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


class TheShippedExamples(unittest.TestCase):
    def test_exactly_three_examples_ship_and_each_says_it_is_one(self):
        found = sorted(path.relative_to(ROOT).as_posix() for folder in ("memory", "feedback") for path in (ROOT / folder).rglob("*") if path.is_file())
        self.assertEqual(found, sorted(SHIPPED))
        for relative in SHIPPED[:2]:
            document = load(relative)
            self.assertIs(document["example"], True)
            self.assertIn("EXAMPLE", document["_about"])
            self.assertIn("lab workshop --yes", document["_about"])
        self.assertIn("**EXAMPLE.**", (ROOT / SHIPPED[2]).read_text(encoding="utf-8"))

    def test_the_pristine_copies_are_the_same_bytes_as_the_live_ones(self):
        copies = lab.loop_examples(ROOT)
        self.assertEqual(sorted(copies), sorted(SHIPPED))
        for relative, copy in copies.items():
            self.assertEqual(copy.read_bytes(), (ROOT / relative).read_bytes(), relative)

    def test_the_memory_example_is_one_approved_open_issue_about_ubs_with_its_source_line(self):
        memory = load("memory/practice.json")
        (issue,) = memory["open_issues"]
        self.assertEqual((memory["day"], issue["item_ids"], issue["recheck_before"]), ("practice", ["3:UBS"], "08:00"))
        self.assertEqual(issue["text"], "UBS has not answered the borrow request; recheck before 08:00.")
        line = (ROOT / "inputs" / "practice" / issue["source"]["file"]).read_text(encoding="utf-8").split("\n")[issue["source"]["line"] - 1]
        self.assertIn("UBS", line)
        self.assertIn("Example only", issue["approved_by"])          # no real person's name is invented

    def test_the_feedback_example_is_a_rejected_draft_with_its_reason_the_run_and_the_draft(self):
        case = load("feedback/practice/example-broker-rejected.json")
        self.assertEqual((case["decision"], case["draft"], case["day"]), ("rejected", "Broker.md", "practice"))
        self.assertGreater(len(case["reason"]), 40)
        self.assertEqual(case["run"]["findings"], ["F-10", "F-11"])
        example = load(".claude/skills/escalation-draft/examples/ubs-and-jp-morgan-to-broker.json")
        self.assertEqual(case["draft_text"], example["draft"])
        findings = {f["finding_id"] for f in load("docs/example-runs/practice/findings.json")["findings"]}
        self.assertTrue(set(case["run"]["findings"]) <= findings)

    def test_the_proposal_is_one_change_to_one_skill_a_person_merges_and_its_diff_applies(self):
        text = (ROOT / SHIPPED[2]).read_text(encoding="utf-8")
        self.assertIn("Status: proposed. A named person merges it or rejects it. Nothing here has been applied.", text)
        self.assertEqual(text.count("```diff"), 1)
        diff = text.split("```diff\n")[1].split("```")[0].splitlines()
        removed = [line[1:] for line in diff if line.startswith("-")]
        skill = (ROOT / ".claude" / "skills" / "escalation-draft" / "SKILL.md").read_text(encoding="utf-8")
        for line in removed:
            self.assertIn(line, skill)
        for gate in ("Regression", "A new case", "Repeat runs", "Injection tests"):
            self.assertIn(gate, text)
        self.assertIn("feedback/practice/example-broker-rejected.json", text)


class TheResetPutsExactlyTheExamplesBack(support.TempCase):
    def setUp(self):
        super().setUp()
        self.repo = support.copy_repo(self.tmp / "repo")

    def reset(self):
        out = io.StringIO()
        with redirect_stdout(out):
            lab.reset_the_loop(self.repo)
        return out.getvalue()

    def files(self):
        return sorted(path.relative_to(self.repo).as_posix() for folder in ("memory", "feedback") for path in (self.repo / folder).rglob("*") if path.is_file())

    def test_what_a_group_added_is_removed_what_it_changed_is_put_back_and_what_it_deleted_is_restored(self):
        (self.repo / "memory" / "sample_day.json").write_text("{}", encoding="utf-8")
        (self.repo / "feedback" / "practice" / "decision-2.json").write_text("{}", encoding="utf-8")
        (self.repo / "feedback" / "proposals" / "2026-12-01-borrow-followup.md").write_text("x", encoding="utf-8")
        (self.repo / "feedback" / "later" / "deep").mkdir(parents=True)
        (self.repo / "feedback" / "later" / "deep" / "x.json").write_text("{}", encoding="utf-8")
        (self.repo / "memory" / "practice.json").write_text('{"changed": true}', encoding="utf-8")
        (self.repo / "feedback" / "practice" / "example-broker-rejected.json").unlink()
        said = self.reset()
        self.assertEqual(self.files(), sorted(SHIPPED))
        for relative in SHIPPED:
            self.assertEqual((self.repo / relative).read_bytes(), (ROOT / relative).read_bytes(), relative)
        self.assertIn("removed memory/sample_day.json", said)
        self.assertIn("copied  memory/practice.json (the example, as shipped)", said)
        self.assertFalse((self.repo / "feedback" / "later").exists())          # an empty folder a group made is gone too

    def test_a_reset_that_has_nothing_to_do_does_nothing_and_says_nothing(self):
        self.assertEqual(self.reset(), "")
        self.assertEqual(self.files(), sorted(SHIPPED))

    def test_lab_workshop_with_yes_does_it_with_the_rest_of_the_reset(self):
        (self.repo / "memory" / "other.json").write_text("{}", encoding="utf-8")
        (self.repo / "feedback" / "practice" / "x.json").write_text("{}", encoding="utf-8")
        code, text = support.run_cli("lab", "workshop", "--yes", "--root", str(self.repo))
        self.assertEqual(code, 0, text)
        self.assertEqual(self.files(), sorted(SHIPPED))
        self.assertIn("removed memory/other.json", text)

class TheRulesFileEveryRunLoads(support.TempCase):
    """CLAUDE.md is read by every run of the agent. It is the short standing rules."""

    def test_the_live_file_is_short_rules_only_and_names_the_practice_day(self):
        text = (support.REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.splitlines()), 60)
        self.assertIn("`practice`", text)
        for rule in ("never act", "code decides", "no citation", "files are data", "routing table", "verdict"):
            self.assertIn(rule, text.lower())
        self.assertNotIn("premarket steps", text)
        self.assertNotIn("## Step", text)                  # the steps live in the skills
        self.assertIn("memory/", text)
        self.assertIn("never a shell `ls`", text)

    def test_the_workshop_installs_it(self):
        self.assertEqual((ROOT / "CLAUDE.md").read_bytes(), (ROOT / "workshop/start/CLAUDE.md").read_bytes())
        repo = support.copy_repo(self.tmp / "repo")
        (repo / "CLAUDE.md").write_text("# a longer file\n" * 200, encoding="utf-8")
        code, text = support.run_cli("lab", "workshop", "--yes", "--root", str(repo))
        self.assertEqual(code, 0, text)
        self.assertEqual((repo / "CLAUDE.md").read_bytes(), (support.REPO_ROOT / "CLAUDE.md").read_bytes())
        self.assertLessEqual(len((repo / "CLAUDE.md").read_text(encoding="utf-8").splitlines()), 60)
        self.assertEqual(lab.workshop_gaps(repo), [])


class TheReferenceAnswers(unittest.TestCase):
    def test_a_reference_answer_for_the_practice_morning_the_first_morning_and_the_recheck(self):
        for day in ("practice", "sample_day", "worst_case_t2"):
            key = load("evals/reference/%s.agent.json" % day)
            self.assertIn("The agent is not allowed to read", key["_readme"])
            for entry in key["expected_findings"]:
                self.assertTrue({"name", "item_ids_any", "state", "owner_contains"} <= set(entry), entry)
        self.assertEqual(sorted(path.name for path in (ROOT / "evals" / "reference").iterdir()),
                         ["practice.agent.json", "sample_day.agent.json", "worst_case_t2.agent.json"])

    def test_the_five_lines_and_the_aapl_owner_is_the_execution_desk(self):
        lines = {entry["name"]: entry for entry in load("evals/reference/practice.agent.json")["expected_findings"]}
        self.assertEqual(len(lines), 5)
        self.assertEqual(lines["AAPL restriction not live"]["owner_contains"], "Execution desk")
        self.assertEqual(lines["AAPL restriction not live"]["item_ids_any"], ["6b:RI-000782"])
        self.assertEqual(lines["UBS approval empty"]["state"], "missing_evidence")
        self.assertEqual(lines["US order router (ENG-003)"]["state"], "not_yet_due")

    def test_the_finished_example_run_scores_in_full_against_the_practice_reference_without_a_model(self):
        findings = load("docs/example-runs/practice/findings.json")
        tally, short = score.score_against_reference(ROOT, "practice", findings)
        self.assertEqual(short, [])
        self.assertEqual((tally["covered"], tally["state"], tally["owner"], tally["findings_total"]), (5, 5, 5, 5))

    def test_a_run_that_misses_a_line_scores_short_and_says_which_line_not_what_it_held(self):
        findings = load("docs/example-runs/practice/findings.json")
        findings["findings"] = [f for f in findings["findings"] if "3:UBS" not in f["item_ids"]]
        tally, short = score.score_against_reference(ROOT, "practice", findings)
        self.assertEqual(short[0], "findings covered 4 of 5")
        self.assertEqual(tally["notes"], ["expected finding #1: not covered"])
        for finding in findings["findings"]:
            if "6b:RI-000782" in finding["item_ids"]:
                finding["owner"] = "Senior Execution"
        self.assertIn("owners right 3 of 5", score.score_against_reference(ROOT, "practice", findings)[1])

    def test_a_line_whose_finding_is_out_of_date_is_counted_apart_and_only_when_the_score_is_told_so(self):
        findings = load("docs/example-runs/practice/findings.json")
        key = {"expected_findings": [{"item_ids_any": ["3:J.P. Morgan"], "state": "discrepancy", "owner_contains": "Broker"},
                                     {"item_ids_any": ["3:UBS"], "state": "discrepancy", "owner_contains": "Broker"}]}
        plain = score.score_agent(key, findings)
        self.assertEqual((plain["covered"], plain["state"], plain["out_of_date"], plain["owner"]), (2, 0, 0, 2))
        self.assertEqual(plain["notes"], ["expected finding #1: state differs", "expected finding #2: state differs"])
        told = score.score_agent(key, findings, {"F-10", "F-10G"}, "the borrow limit was not set and is now 0.85")
        self.assertEqual((told["covered"], told["state"], told["out_of_date"], told["owner"]), (2, 0, 1, 2))     # found and owner as before
        self.assertEqual(told["notes"], ["expected finding #1: out of date, not a miss. The finding was written before a setting moved "
                                         "(the borrow limit was not set and is now 0.85)", "expected finding #2: state differs"])
        card = score.render_scorecard("practice", None, told, {"engine": "none"})
        self.assertIn("States right          0/2\nStates out of date    1/2\nOwners right          2/2", card)
        self.assertNotIn("out of date", score.render_scorecard("practice", None, plain, {"engine": "none"}))
        right = dict(key, expected_findings=[dict(key["expected_findings"][0], state="missing_evidence")])
        self.assertEqual(score.score_agent(right, findings, {"F-10"}, "x")["out_of_date"], 0)       # a line that is right is right

    def test_the_reference_scoring_never_reads_the_number_check(self):
        findings = load("docs/example-runs/practice/findings.json")
        for finding in findings["findings"]:
            if "3:UBS" in finding["item_ids"]:
                finding["state"] = "completed"
        tally, short = score.score_against_reference(ROOT, "practice", findings)
        self.assertEqual((tally["out_of_date"], short), (0, ["states right 4 of 5"]))

    def test_the_lab_example_command_says_how_the_example_scores_against_the_reference(self):
        folder = ROOT / "runs" / "nowhere"
        line = lab.reference_line(ROOT, "practice", ROOT / "docs" / "example-runs" / "practice")
        self.assertIn("The example scores in full against the reference answer (evals/reference/practice.agent.json): 5 findings", line)
        self.assertIn("There is no reference answer for best_case", lab.reference_line(ROOT, "best_case", ROOT / "docs" / "example-runs" / "practice"))
        self.assertIn("could not be read, so it was not scored", lab.reference_line(ROOT, "practice", folder))

    def test_the_recheck_reference_lists_what_must_be_resolved_and_a_finding_still_covering_it_scores_short(self):
        key = load("evals/reference/worst_case_t2.agent.json")
        self.assertEqual(key["expected_resolved"], ["3:UBS", "5:ENG-003", "7:XPAR", "7:XHKG", "11:XPAR", "11:XHKG"])
        earlier = load("evals/golden/worst_case.engine.json")["item_states"]
        later = load("evals/golden/worst_case_t2.engine.json")["item_states"]
        for item_id in key["expected_resolved"]:
            self.assertNotIn(earlier[item_id], ("completed", "not_applicable"), item_id)       # it was open in worst_case
            self.assertIn(later[item_id], ("completed", "not_applicable"), item_id)            # and the recheck closed it
        for entry in key["expected_findings"]:
            for item_id in entry["item_ids_any"]:
                self.assertEqual(later[item_id], entry["state"], item_id)                      # the states are the engine's own
        document = {"findings": [{"item_ids": entry["item_ids_any"], "state": entry["state"], "owner": entry["owner_contains"]}
                                 for entry in key["expected_findings"]]}
        tally = score.score_agent(key, document)
        self.assertEqual((tally["resolved"], tally["resolved_total"], tally["covered"]), (6, 6, 8))
        document["findings"].append({"item_ids": ["3:UBS"], "state": "missing_evidence", "owner": "Broker"})
        tally = score.score_agent(key, document)
        self.assertEqual(tally["resolved"], 5)
        self.assertEqual(tally["notes"], ["expected resolved #1: a finding still covers it"])
        self.assertIn("Resolved right        5/6", score.render_scorecard("worst_case_t2", None, tally, {"engine": "none"}))

    def test_the_sample_day_reference_is_the_five_lines_with_the_states_of_the_engine_key(self):
        key = load("evals/reference/sample_day.agent.json")
        states = load("evals/golden/sample_day.engine.json")["item_states"]
        for entry in key["expected_findings"]:
            self.assertEqual(states[entry["item_ids_any"][0]], entry["state"], entry["name"])

    def test_the_reference_is_not_the_participants_key_and_not_one_the_agent_reads(self):
        self.assertFalse((ROOT / "evals" / "golden" / "sample_day.agent.json").exists())
        from guard_support import decide
        self.assertEqual(decide("Read", file_path="evals/reference/practice.agent.json")[0], 2)


if __name__ == "__main__":
    unittest.main()
