"""What a person's own work does to the engine's checks, and the one reset between two groups: `lab workshop --yes`."""
from __future__ import annotations

import json
import unittest

import support
from premarket.launch.lab import Lab
from unit.launch.test_lab import LabCase

APPROVED = "BorrowUtilisationStats.ApprovedBorrowDollars"
CHECK_03 = "premarket/checks/check_03_borrow.py"


class TheEngineReadsWhatAPairActuallyWrites(LabCase):
    """`./pm ready` runs the practice morning through the check files in the folder, so a mistake in one is a line, not a trace."""

    def test_a_print_in_the_rule_does_not_break_the_run(self):
        path = self.repo / CHECK_03
        text = path.read_text()
        path.write_text(text.replace("    limit = ctx.limit(", '    print("debug: borrow check running")\n    limit = ctx.limit(', 1)
                        + '\nprint("debug: module loaded")\n')
        self.assertIn('print("debug: borrow check running")', path.read_text())
        evidence, problem = Lab(self.repo).evidence()
        self.assertIsNone(problem)
        self.assertEqual(len(evidence["checks"]), 18)

    def test_a_rule_that_crashes_is_reported_as_a_crash_and_not_as_a_traceback(self):
        path = self.repo / CHECK_03
        path.write_text(path.read_text().replace("def run(", "def run(ctx):\n    raise ValueError('boom in my rule')\n\n\ndef old_run(", 1))
        evidence, problem = Lab(self.repo).evidence()
        broken = [c for c in (evidence or {}).get("checks", []) if c["check_id"] == "3"]
        self.assertTrue(problem is not None or (broken and broken[0].get("error")), (problem, broken))
        self.assertIn("boom in my rule", (problem or "") + str(broken))


class TheAgentIsToldEveryScenario(unittest.TestCase):
    def test_every_day_under_inputs_is_named_wherever_the_scenarios_are_listed(self):
        # A run once stopped with "<day> is not a valid scenario" because the skill's list had gone stale.
        days = sorted(path.name for path in (support.REPO_ROOT / "inputs").iterdir() if path.is_dir())
        self.assertIn("practice", days)
        for relative in (".claude/skills/premarket-run/SKILL.md", "CLAUDE.md"):
            text = (support.REPO_ROOT / relative).read_text(encoding="utf-8")
            for day in days:
                self.assertIn("`%s`" % day, text, "%s does not name %s" % (relative, day))


class WorkshopYesIsTheResetBetweenGroups(LabCase):
    """One documented reset: `lab workshop --yes` returns the repo to the workshop's start state, whatever a group left."""

    def leave_a_session_behind(self):
        args = ("--inputs-dir", str(self.repo / "inputs"), "--runs-dir", str(self.repo / "runs"))
        self.assertEqual(support.run_cli("run", "practice", *args)[0], 0)
        self.write("runs/practice/approvals.json", [{"draft": "Broker.md", "by": "Ana Silva", "decision": "approved"}])
        self.write("runs/practice/scorecard.md", "Found 3/5\n")
        self.write("runs/.activity.jsonl", "")
        for name in ("evals/golden/practice.agent.json", "config/schedule.json"):
            self.write(name, {"x": 1})
        self.write("tests/test_borrow_rule.py", "# a participant's test\n")
        support.edit_cell(self.repo / "inputs/practice", "borrow_check.csv", 5, APPROVED, "41500000")
        self.write("config/thresholds.json", {"borrow": {"min_approval_ratio": 0.85, "_source": "Set by Ana Silva at 2026-11-04T07:46:00Z."}})
        self.write("agent.json", {"owner": "Ana Silva"})

    def start_state(self):
        return {name: (self.repo / name).read_bytes() for name in (
            "agent.json", "config/thresholds.json", "config/routing.json", CHECK_03, "tests/test_borrow_rule.py",
            ".claude/agents/prices-positions.md", ".claude/skills/premarket-run/SKILL.md", "inputs/practice/borrow_check.csv", "CLAUDE.md")}

    def test_the_reset_gives_back_exactly_the_state_a_fresh_workshop_starts_from(self):
        fresh = self.start_state()
        self.leave_a_session_behind()
        self.assertEqual(self.lab("workshop")[0], 1)          # without --yes it refuses to overwrite what a group made
        code, text = self.lab("workshop", "--yes")
        self.assertEqual(code, 0, text)
        self.assertEqual(self.start_state(), fresh)                                         # the rule's test is the one that ships again
        self.assertEqual(sorted(p.name for p in (self.repo / "runs").iterdir()), [])        # the run, its decisions, the scorecard and the log
        for gone in ("evals/golden/practice.agent.json", "config/schedule.json"):
            self.assertFalse((self.repo / gone).exists(), gone)
        self.assertTrue((self.repo / "evals/golden/best_case.agent.json").is_file())        # the keys that ship stay
        self.assertEqual(json.loads((self.repo / "config/thresholds.json").read_text())["borrow"]["min_approval_ratio"], None)
        self.assertIn("never used", support.run_cli("usage", "--root", str(self.repo))[1])

    def test_without_yes_it_never_removes_what_a_person_made(self):
        self.leave_a_session_behind()
        self.lab("workshop")
        for kept in ("runs/practice/approvals.json", "evals/golden/practice.agent.json", "config/schedule.json", "runs/.activity.jsonl"):
            self.assertTrue((self.repo / kept).exists(), kept)

    def test_run_again_after_the_reset_it_changes_nothing(self):
        self.lab("workshop", "--yes")
        code, text = self.lab("workshop", "--yes")
        self.assertEqual(code, 0, text)
        self.assertNotIn("copied", text)
        self.assertNotIn("removed", text)


WALL = (".claude/hooks/guard.py", ".claude/hooks/stop.py", ".claude/settings.json", "config/flags.json")


class TheWallIsPutBackWithTheStartState(LabCase):
    """The guard, the stop check, the settings that run them and the switch for the agent stage are start files: the reset puts each back
    as it ships, so a group that changed one leaves the next group the wall that holds."""

    def test_each_start_copy_is_the_file_in_use_byte_for_byte(self):
        for name in WALL:
            self.assertEqual((support.REPO_ROOT / "workshop" / "start" / name).read_bytes(), (support.REPO_ROOT / name).read_bytes(), name)

    def test_the_reset_puts_back_a_stop_check_a_guard_settings_and_a_switch_that_were_changed_or_removed(self):
        shipped = {name: (self.repo / name).read_bytes() for name in WALL}
        (self.repo / ".claude/hooks/stop.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        (self.repo / ".claude/hooks/guard.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        (self.repo / ".claude/settings.json").write_text("{}", encoding="utf-8")
        (self.repo / "config/flags.json").unlink()
        self.assertEqual(self.lab("workshop")[0], 1)          # without --yes it will not overwrite what looks like somebody's own work
        code, text = self.lab("workshop", "--yes")
        self.assertEqual(code, 0, text)
        for name in WALL:
            self.assertEqual((self.repo / name).read_bytes(), shipped[name], name)

    def test_the_settings_the_reset_installs_run_the_stop_check_the_reset_installs(self):
        self.lab("workshop", "--yes")
        hooks = json.loads((self.repo / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"]
        self.assertIn("stop.py", json.dumps(hooks["Stop"]))
        self.assertTrue((self.repo / ".claude/hooks/stop.py").is_file())
        from premarket.launch import headless
        self.assertIsNone(headless.guard_problem(self.repo))              # a runner would start the agent here

    def test_a_missing_switch_is_put_back_on_and_the_stage_then_runs(self):
        from premarket.agent import stage as agent_stage
        (self.repo / "config/flags.json").unlink()
        self.assertIn("is missing", agent_stage.switched_off(self.repo))
        self.lab("workshop", "--yes")
        self.assertIsNone(agent_stage.switched_off(self.repo))


if __name__ == "__main__":
    unittest.main()
