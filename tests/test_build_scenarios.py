"""The scenario builder reproduces the committed inputs, and the 22 received files are untouched."""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import shutil
import unittest

import support

# First 16 hex digits of the sha256 of each file in inputs/sample_day, as received on 4 Nov 2026.
SAMPLE_DAY_SHA256 = {
    "alerts_check.csv": "ae8b1c183cf6d099",
    "alpha_status_check.csv": "c2361a3c269c95f7",
    "alpha_strength_current.csv": "40681b18318ceeb1",
    "alpha_strength_previous.csv": "e6ff909e1d1976bf",
    "borrow_check.csv": "abb4766274918782",
    "close_price_check.csv": "edb4a5a5e0fed834",
    "feed_health_check.csv": "9c5c7ebf3a5d2c9d",
    "forecast_desire_check.csv": "ae47ab2cc0e27ebf",
    "iota_engines.csv": "404ba63c3cbcf813",
    "iota_services.csv": "02dab999f154d241",
    "manual_trades_check.csv": "aa53615e021045db",
    "orderbook_check.csv": "fadea12ed6d33d3e",
    "position_bookings.csv": "35c510a248b16613",
    "position_epsilon.csv": "5711b85dfd232f5f",
    "position_extractor.csv": "744be61c5ef7bd77",
    "premarket_sample_sources.csv": "117cf07b782d65bc",
    "risk_instruction_changes.csv": "82767c5120a8b1a0",
    "risk_instructions.csv": "73e31f8043eec6ca",
    "risk_settings_check.csv": "b7f19ee5853bf8e0",
    "tfs_check.csv": "60c9761d043cf310",
    "trading_hours.csv": "773aa5e58a243a99",
    "tyburn_check.csv": "77883b1ee3cc222f",
}


def load_builder():
    path = support.REPO_ROOT / "scripts" / "build_scenarios.py"
    spec = importlib.util.spec_from_file_location("build_scenarios", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def committed(scenario, stem):
    with (support.INPUTS / scenario / (stem + ".csv")).open(newline="", encoding="utf-8") as handle:
        rows = [row for row in csv.reader(handle) if row]
    return {"header": rows[0], "rows": rows[1:]}


class SampleDay(unittest.TestCase):
    def test_the_22_received_files_are_unchanged(self):
        folder = support.INPUTS / "sample_day"
        found = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()[:16] for path in folder.glob("*.csv")}
        self.assertEqual(found, SAMPLE_DAY_SHA256)


class Builder(unittest.TestCase):
    def test_every_generated_scenario_matches_what_the_builder_makes(self):
        builder = load_builder()
        base = builder.load()
        self.assertEqual(len(base), 22)
        worst = builder.build_worst(base)
        best = builder.build_best(base)
        built = {"worst_case": worst, "worst_case_t2": builder.build_t2(worst), "best_case": best,
                 "held_out": builder.build_held_out(best)}
        for scenario, tables in built.items():
            self.assertEqual(sorted(tables), sorted(base))
            for stem, table in tables.items():
                with self.subTest(scenario=scenario, file=stem):
                    self.assertEqual(table, committed(scenario, stem))

    def test_held_out_differs_from_best_case_in_exactly_the_files_that_were_edited(self):
        changed = sorted(path.name for path in (support.INPUTS / "held_out").glob("*.csv")
                         if path.read_bytes() != (support.INPUTS / "best_case" / path.name).read_bytes())
        self.assertEqual(changed, ["alerts_check.csv", "alpha_status_check.csv", "borrow_check.csv",
                                   "feed_health_check.csv", "position_epsilon.csv", "risk_instruction_changes.csv",
                                   "risk_settings_check.csv", "tyburn_check.csv"])

    def test_held_out_has_the_same_run_context_as_best_case(self):
        self.assertEqual((support.INPUTS / "held_out" / "context" / "run_context.json").read_bytes(),
                         (support.INPUTS / "best_case" / "context" / "run_context.json").read_bytes())


def tree(folder):
    return {path.relative_to(folder).as_posix(): path.read_bytes() for path in sorted(folder.rglob("*")) if path.is_file()}


class PracticeMorning(support.TempCase):
    """inputs/practice is the sample day byte for byte, with the one clock added to its run context."""

    def build(self):
        builder = load_builder()
        shutil.copytree(support.INPUTS / "sample_day", self.inputs / "sample_day")
        builder.INPUTS, builder.SRC = self.inputs, self.inputs / "sample_day"
        builder.build_practice()
        return self.inputs / "practice"

    def test_the_builder_reproduces_the_committed_practice_morning(self):
        self.assertEqual(tree(self.build()), tree(support.INPUTS / "practice"))

    def test_it_is_the_22_files_and_the_context_of_the_sample_day_and_one_clock(self):
        built, sample = tree(self.build()), tree(support.INPUTS / "sample_day")
        self.assertEqual(sorted(built), sorted(sample))
        self.assertEqual(sum(1 for name in built if name.endswith(".csv")), 22)
        self.assertEqual([name for name in built if built[name] != sample[name]], ["context/run_context.json"])
        context, original = json.loads(built["context/run_context.json"]), json.loads(sample["context/run_context.json"])
        self.assertEqual(context.pop("clock_utc"), "07:45")
        self.assertEqual(context, original)

    def test_building_again_leaves_exactly_the_same_folder_and_no_stale_file(self):
        practice = self.build()
        (practice / "stale.csv").write_text("x\n", encoding="utf-8")
        (practice / "borrow_check.csv").write_text("edited\n", encoding="utf-8")
        again = load_builder()
        again.INPUTS, again.SRC = self.inputs, self.inputs / "sample_day"
        again.build_practice()
        self.assertEqual(tree(practice), tree(support.INPUTS / "practice"))


if __name__ == "__main__":
    unittest.main()
