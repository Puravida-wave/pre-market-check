"""No file the engine writes under runs/ names a path of the machine it ran on.

The scorecard, the usage note and the handover note are passed from person to person. They name files the way
the repo does (evals/golden/lab_day.engine.json), never from the disk's root. All on temp folders.
"""
from __future__ import annotations

import unittest

import support


class NoLocalPaths(support.TempCase):
    def machine_paths(self):
        """The temp folder as the disk names it, with and without the symlinks resolved."""
        return {str(self.tmp), str(self.tmp.resolve())}

    def assertNoMachinePath(self, text, where):
        for path in self.machine_paths() | {str(support.REPO_ROOT)}:
            self.assertNotIn(path, text, "%s names a path of this machine" % where)

    def test_the_default_golden_folder_is_named_from_the_repo(self):
        code, text = self.cli("score", "lab_day")
        self.assertEqual(code, 0)
        card = (self.runs / "lab_day" / "scorecard.md").read_text(encoding="utf-8")
        for shown in (text, card):  # on the screen and in the file
            self.assertIn("Engine: no golden file evals/golden/lab_day.engine.json", shown)
            self.assertIn("Agent: not scored (needs evals/golden/lab_day.agent.json and runs/lab_day/findings.json)", shown)
        self.assertNoMachinePath(card, "scorecard.md")  # the screen also says where the file went: that is not in it

    def test_a_scenario_or_config_problem_is_named_without_its_folder(self):
        code, _ = self.cli("score", "best_case")  # the golden file exists, the scenario folder does not
        self.assertEqual(code, 0)
        card = (self.runs / "best_case" / "scorecard.md").read_text(encoding="utf-8")
        self.assertIn("Engine: Scenario folder not found: inputs/best_case", card)
        self.assertNoMachinePath(card, "scorecard.md")
        code, _ = self.real("score", "best_case", "--config", str(self.tmp / "nope.json"))
        card = (self.runs / "best_case" / "scorecard.md").read_text(encoding="utf-8")
        self.assertIn("Engine: Thresholds file not found: nope.json", card)
        self.assertNoMachinePath(card, "scorecard.md")

    def test_the_scorecard_usage_and_handover_of_a_temp_repo_hold_no_path_of_this_machine(self):
        repo = support.copy_repo(self.tmp / "repo")
        where = ["--inputs-dir", str(repo / "inputs"), "--runs-dir", str(repo / "runs"),
                 "--config", str(repo / "config" / "thresholds.json"), "--golden-dir", str(repo / "evals" / "golden")]
        for scenario in ("lab_day", "best_case"):  # one without a golden file, one with
            self.assertEqual(support.run_cli("score", scenario, *where)[0], 0)
        drafts = repo / "runs" / "lab_day" / "drafts"
        drafts.mkdir(parents=True)
        (drafts / "Broker.md").write_text("a draft", encoding="utf-8")
        support.passed_cite_check(repo / "runs", "lab_day", repo / "inputs")   # approve below uses the default config
        self.assertEqual(support.run_cli("approve", "lab_day", "Broker.md", "--by", "Ana", *where[:4])[0], 0)
        self.assertEqual(support.run_cli("usage", "--root", str(repo))[0], 0)
        self.assertEqual(support.run_cli("handover", "--root", str(repo))[0], 0)

        files = {"runs/lab_day/scorecard.md": repo / "runs" / "lab_day" / "scorecard.md",
                 "runs/best_case/scorecard.md": repo / "runs" / "best_case" / "scorecard.md",
                 "runs/usage.md": repo / "runs" / "usage.md", "runs/handover.md": repo / "runs" / "handover.md"}
        for name, path in files.items():
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.strip(), name)
            for machine in self.machine_paths():
                self.assertNotIn(machine, text, "%s names a path of this machine" % name)
        note = files["runs/handover.md"].read_text(encoding="utf-8")
        self.assertIn("- Engine check states   18/18", note)  # the scored lines of best_case are still there
        self.assertIn("- (no scored lines)", note)  # lab_day has no golden file, so nothing to show
        self.assertNotIn("no golden file", note)


if __name__ == "__main__":
    unittest.main()
