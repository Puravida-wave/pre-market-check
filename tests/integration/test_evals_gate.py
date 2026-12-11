"""scripts/ci_evals_gate.py also scores the saved run of the practice morning against the day's reference answer, with no model."""
from __future__ import annotations

import importlib.util
import json
import shutil
import unittest
from pathlib import Path

import support

spec = importlib.util.spec_from_file_location("ci_evals_gate", support.REPO_ROOT / "scripts" / "ci_evals_gate.py")
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class TheSavedRun(support.TempCase):
    def folder(self):
        root = self.tmp / "repo"
        (root / "docs" / "example-runs").mkdir(parents=True)
        shutil.copytree(str(support.REPO_ROOT / "docs" / "example-runs" / "practice"), str(root / "docs" / "example-runs" / "practice"))
        shutil.copytree(str(support.REPO_ROOT / "evals" / "reference"), str(root / "evals" / "reference"))
        return root

    def test_the_saved_run_as_shipped_scores_in_full(self):
        ok, line = gate.gate_example_run()
        self.assertTrue(ok, line)
        self.assertIn("scores in full against the reference answer", line)

    def test_a_saved_run_that_lost_a_finding_does_not(self):
        root = self.folder()
        path = root / "docs" / "example-runs" / "practice" / "findings.json"
        document = json.loads(path.read_text(encoding="utf-8"))
        document["findings"] = [f for f in document["findings"] if "3:UBS" not in (f.get("item_ids") or [])]
        path.write_text(json.dumps(document), encoding="utf-8")
        ok, line = gate.gate_example_run(root)
        self.assertFalse(ok)
        self.assertIn("does not score in full", line)

    def test_a_missing_reference_answer_or_findings_file_fails_in_plain_words(self):
        root = self.folder()
        (root / "evals" / "reference" / "practice.agent.json").unlink()
        self.assertEqual(gate.gate_example_run(root)[0], False)
        self.assertIn("no reference answer", gate.gate_example_run(root)[1])
        (root / "docs" / "example-runs" / "practice" / "findings.json").unlink()
        self.assertIn("cannot be read", gate.gate_example_run(root)[1])

    def test_it_calls_no_model(self):
        source = Path(gate.__file__).read_text(encoding="utf-8")
        for word in ("anthropic", "claude -p", "urllib"):
            self.assertNotIn(word, source)


if __name__ == "__main__":
    unittest.main()
