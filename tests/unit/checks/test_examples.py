"""The samples in examples/ must work when copied, so people copy them instead of regenerating code."""
from __future__ import annotations

import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import support
from premarket import checks
from premarket.core.context import Context
from premarket.pipeline.runner import load_config, load_routing, run_check
from premarket.core.states import ALL_STATES, COMPLETED, DISCREPANCY, MISSING_EVIDENCE, TECHNICAL_FAILURE

EXAMPLES = support.REPO_ROOT / "examples"


def load_sample_check():
    spec = importlib.util.spec_from_file_location("sample_check_17", EXAMPLES / "checks" / "check_17_alpha_strength_range.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def front_matter(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        raise AssertionError("%s has no front matter" % path)
    head = text.split("---\n", 2)[1]
    return {k.strip(): v.strip() for k, v in (line.split(":", 1) for line in head.splitlines() if ":" in line)}


class SampleCheck(unittest.TestCase):
    def run_on(self, scenario, folder=None):
        ctx = Context(scenario, folder or support.INPUTS / scenario, load_config(), routing=load_routing())
        return run_check(load_sample_check(), ctx)

    def test_runs_cleanly_on_every_day(self):
        for scenario in ("sample_day", "lab_day", "best_case", "worst_case", "held_out"):
            with self.subTest(scenario=scenario):
                check = self.run_on(scenario)
                self.assertNotEqual(check["state"], TECHNICAL_FAILURE, check["error"])
                self.assertTrue(check["items"])
                for item in check["items"]:
                    self.assertIn(item["state"], ALL_STATES)
                    self.assertEqual(item["evidence"][0]["file"], "alpha_status_check.csv")
                    self.assertTrue(item["owner"], "the routing table gives every item an owner")

    def test_empty_strength_is_missing_evidence_not_zero(self):
        items = {item["item_id"]: item for item in self.run_on("worst_case")["items"]}
        self.assertEqual(items["17:ALPHA_CARRY_04"]["state"], MISSING_EVIDENCE)

    def test_strength_above_full_is_a_discrepancy(self):
        tmp = Path(tempfile.mkdtemp(prefix="premarket_sample_"))
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "alpha_status_check.csv").write_text(
            "AlphaName,AlphaStrength,StalenessInfo.Status\nALPHA_X,1.4,Fresh\nALPHA_Y,0.5,Fresh\n", encoding="utf-8")
        items = {item["item_id"]: item for item in self.run_on("sample", tmp)["items"]}
        self.assertEqual(items["17:ALPHA_X"]["state"], DISCREPANCY)
        self.assertEqual(items["17:ALPHA_Y"]["state"], COMPLETED)

    def test_the_sample_is_not_registered(self):
        self.assertNotIn("17", [module.CHECK_ID for module in checks.CHECKS])


class SampleFiles(unittest.TestCase):
    def test_helper_template_can_only_read(self):
        meta = front_matter(EXAMPLES / "helpers" / "helper-template.md")
        self.assertEqual([tool.strip() for tool in meta["tools"].split(",")], ["Read", "Grep", "Glob"])
        self.assertTrue(meta["description"])

    def test_skill_samples_have_a_name_and_a_description(self):
        paths = [EXAMPLES / "skills" / "explain-finding" / "SKILL.md"] + sorted((support.REPO_ROOT / ".claude" / "skills").glob("*/SKILL.md"))
        for path in paths:
            with self.subTest(skill=path.parent.name):
                meta = front_matter(path)
                self.assertEqual(meta["name"], path.parent.name)
                self.assertTrue(meta["description"])

    def test_config_and_answer_key_samples_have_the_engine_shape(self):
        route = json.loads((EXAMPLES / "config" / "route-example.json").read_text(encoding="utf-8"))
        self.assertEqual(set(route["routes"]["my_route"]), {"owner", "recheck_minutes"})
        threshold = json.loads((EXAMPLES / "config" / "threshold-example.json").read_text(encoding="utf-8"))
        self.assertIn("_source", threshold["my_check"])
        key = json.loads((EXAMPLES / "evals" / "expected-finding-example.json").read_text(encoding="utf-8"))
        entry = key["expected_findings"][0]
        self.assertEqual(set(entry), {"name", "item_ids_any", "state", "owner_contains", "must_link"})
        self.assertIn(entry["state"], ALL_STATES)


if __name__ == "__main__":
    unittest.main()
