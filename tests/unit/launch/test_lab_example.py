"""`lab example`: the facilitator's fallback that loads the finished example run when the agent's own run is not done.

It copies what an agent run writes and nothing else, never touches a decision, refuses while an agent looks busy, runs
the cite check, and says in plain words what still needs doing. Every test works on a temp copy of the repo."""
from __future__ import annotations

import json
import os
import shutil
import unittest
from datetime import datetime, timedelta, timezone

import support
from premarket.launch import lab as lab_module
from unit.launch.test_lab import LabCase

EXAMPLE = support.REPO_ROOT / "docs" / "example-runs" / "practice"
THE_AGENT_FILES = ["drafts/ATI.md", "drafts/Broker.md", "drafts/Execution desk.md", "drafts/Forecasting support.md",
                   "drafts/Platform Support.md", "findings.json", "readiness_pack.md"]
DECISION = [{"draft": "Broker.md", "sha256": "0" * 64, "decision": "approved", "by": "Ana Ruiz", "at": "2026-11-24T09:20:13Z",
             "note": ""}]


def stamp(seconds_ago):
    moment = datetime.now(timezone.utc) - timedelta(seconds=seconds_ago)
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def log_line(seconds_ago, summary="python3 -m premarket run practice"):
    return json.dumps({"ts": stamp(seconds_ago), "session": "s1", "tool": "Bash", "summary": summary, "blocked": False,
                       "reason": None, "agent": None}) + "\n"


class ExampleCase(LabCase):
    def setUp(self):
        super().setUp()
        self.day = self.repo / "runs" / "practice"

    def example(self, *argv):
        return self.lab("example", *argv)

    def files_in_run(self):
        return sorted(path.relative_to(self.day).as_posix() for path in self.day.rglob("*") if path.is_file())

    def agent_files_in_run(self):
        return [name for name in self.files_in_run() if name in THE_AGENT_FILES]

    def engine_files(self):
        """Stand-ins for what the engine wrote before the agent started. The command must leave them alone.

        (The cite check it runs rebuilds evidence.json and evidence.md from the inputs, as it always does. It never
        touches the run record, the history or a scorecard.)"""
        kept = {"run.json": '{"marker": "run"}\n', "history/20261124T060000Z/run.json": '{"marker": "history"}\n',
                "scorecard.md": "marker\n"}
        for name, text in kept.items():
            (self.day / name).parent.mkdir(parents=True, exist_ok=True)
            (self.day / name).write_text(text, encoding="utf-8")
        return kept

    def log(self, *lines):
        path = self.repo / "runs" / ".activity.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(lines), encoding="utf-8")


class WhatItCopies(ExampleCase):
    def test_it_copies_the_findings_the_pack_and_the_drafts_and_nothing_else(self):
        kept = self.engine_files()
        code, text = self.example()
        self.assertEqual(code, 0, text)
        for name in THE_AGENT_FILES:
            self.assertEqual((self.day / name).read_bytes(), (EXAMPLE / name).read_bytes(), name)
            self.assertIn("copied  runs/practice/%s" % name, text)
        # what the engine wrote stays exactly as it was
        for name, content in kept.items():
            self.assertEqual((self.day / name).read_text(encoding="utf-8"), content, name)
        # the only other files are the ones the cite check itself writes
        others = {name for name in set(self.files_in_run()) - set(THE_AGENT_FILES) - set(kept) if not name.startswith("evidence/")}   # the helpers' slices are the engine's
        self.assertIn("citation_check.json", others)
        self.assertLessEqual(others, {"citation_check.json", "evidence.json", "evidence.md"})
        for never in ("approvals.json", "confirmations.json", "changes.md", "handover.md", "usage.md", "README.md"):
            self.assertFalse((self.day / never).exists(), never)

    def test_the_day_is_the_practice_morning_and_no_other_day_has_an_example(self):
        code, text = self.example()
        self.assertEqual(code, 0, text)
        self.assertTrue((self.day / "findings.json").is_file())
        self.assertFalse((self.day / "approvals.json").exists())
        code, text = self.example("sample_day")
        self.assertEqual(code, 2, text)
        self.assertIn("There is no finished example run for sample_day in docs/example-runs/. Days that have one: practice.", text)

    def test_a_second_load_changes_nothing_and_says_so(self):
        self.assertEqual(self.example()[0], 0)
        before = {name: (self.day / name).stat().st_mtime_ns for name in THE_AGENT_FILES}
        code, text = self.example()
        self.assertEqual(code, 0, text)
        for name in THE_AGENT_FILES:
            self.assertIn("already in place  runs/practice/%s" % name, text)
            self.assertEqual((self.day / name).stat().st_mtime_ns, before[name], name)

    def test_a_draft_that_was_there_before_is_left_alone_and_named(self):
        (self.day / "drafts").mkdir(parents=True)
        (self.day / "drafts" / "Old Draft.md").write_text("half a draft\n", encoding="utf-8")
        code, text = self.example()
        self.assertEqual(code, 0, text)
        self.assertEqual((self.day / "drafts" / "Old Draft.md").read_text(encoding="utf-8"), "half a draft\n")
        self.assertIn("Old Draft.md", text)
        self.assertIn("left alone", text)

    def test_it_does_not_follow_a_link_out_of_the_example_folder(self):
        outside = self.tmp / "outside.md"
        outside.write_text("not an example\n", encoding="utf-8")
        link = self.repo / "docs" / "example-runs" / "practice" / "drafts" / "Linked.md"
        try:
            link.symlink_to(outside)
        except OSError:
            self.skipTest("this machine does not make links")
        self.assertEqual(self.example()[0], 0)
        self.assertFalse((self.day / "drafts" / "Linked.md").exists())


class NeverOverwritesADecision(ExampleCase):
    def test_a_decision_on_the_day_stops_it_before_anything_is_copied(self):
        for name in ("approvals.json", "confirmations.json"):
            with self.subTest(name):
                shutil.rmtree(self.day, ignore_errors=True)
                self.day.mkdir(parents=True)
                (self.day / name).write_text(json.dumps(DECISION), encoding="utf-8")
                for flags in ([], ["--yes"]):    # --yes replaces the agent's files, never a decision
                    code, text = self.example(*flags)
                    self.assertEqual(code, 1, text)
                    self.assertIn("a decision is never overwritten", text)
                    self.assertIn(name, text)
                    self.assertIn("Nothing was copied", text)
                    self.assertEqual(self.files_in_run(), [name])
                    self.assertEqual(json.loads((self.day / name).read_text(encoding="utf-8")), DECISION)

    def test_a_decision_file_that_cannot_be_read_is_taken_as_a_decision(self):
        self.day.mkdir(parents=True)
        (self.day / "approvals.json").write_text("{not json", encoding="utf-8")
        code, text = self.example("--yes")
        self.assertEqual(code, 1, text)
        self.assertEqual((self.day / "approvals.json").read_text(encoding="utf-8"), "{not json")
        self.assertEqual(self.files_in_run(), ["approvals.json"])

    def test_an_empty_list_is_no_decision_and_the_file_is_left_as_it_is(self):
        self.day.mkdir(parents=True)
        (self.day / "approvals.json").write_text("[]\n", encoding="utf-8")
        code, text = self.example()
        self.assertEqual(code, 0, text)
        self.assertEqual((self.day / "approvals.json").read_text(encoding="utf-8"), "[]\n")

    def test_the_examples_own_decisions_are_never_copied_in(self):
        for name in ("approvals.json", "confirmations.json"):       # even when somebody puts a decision into the example folder
            (self.repo / "docs" / "example-runs" / "practice" / name).write_text(json.dumps(DECISION), encoding="utf-8")
        self.assertEqual(self.example()[0], 0)
        self.assertFalse((self.day / "approvals.json").exists())
        self.assertFalse((self.day / "confirmations.json").exists())

    def test_the_code_never_names_a_decision_file_as_something_to_write(self):
        self.assertEqual(sorted(lab_module.example_outputs(self.repo, "practice")), THE_AGENT_FILES)
        self.assertTrue(set(lab_module.DECISION_FILES).isdisjoint(lab_module.AGENT_FILES))


class WhenTheAgentIsStillWorking(ExampleCase):
    def test_a_recent_call_in_the_hooks_log_stops_it_and_nothing_is_copied(self):
        self.engine_files()
        before = self.files_in_run()
        self.log(log_line(600), log_line(10))
        for flags in ([], ["--yes"]):
            code, text = self.example(*flags)
            self.assertEqual(code, 1, text)
            self.assertIn("An agent looks busy", text)
            self.assertIn("Stop the agent first", text)
            self.assertIn("seconds ago", text)
            self.assertEqual(self.files_in_run(), before)

    def test_it_says_how_long_to_wait(self):
        self.log(log_line(30))
        code, text = self.example()
        self.assertEqual(code, 1)
        waits = [int(word) for word in text.replace(".", " ").split() if word.isdigit()]
        self.assertTrue(any(55 <= number <= 61 for number in waits), text)    # 90 seconds, minus the 30 that have passed

    def test_an_old_call_means_it_is_stopped_and_the_example_loads(self):
        self.log(log_line(600), log_line(120))
        code, text = self.example()
        self.assertEqual(code, 0, text)
        self.assertNotIn("looks busy", text)
        self.assertNotIn("cannot tell", text)
        self.assertEqual(self.agent_files_in_run(), THE_AGENT_FILES)

    def test_with_no_log_it_cannot_tell_and_says_so_but_goes_on(self):
        code, text = self.example()
        self.assertEqual(code, 0, text)
        self.assertIn("cannot tell whether an agent is working", text)

    def test_the_newest_line_counts_whatever_order_the_lines_are_in(self):
        self.log(log_line(5), log_line(900), "not json\n", json.dumps(["not", "an", "object"]) + "\n",
                 json.dumps({"summary": "no time"}) + "\n", json.dumps({"ts": "never"}) + "\n")
        age = lab_module.seconds_since_the_agent_acted(self.repo)
        self.assertTrue(0 <= age < 30, age)

    def test_only_the_end_of_a_big_log_is_read(self):
        old = log_line(86400)
        self.log(old * (lab_module.LOG_TAIL_BYTES // len(old) + 100), log_line(3))
        age = lab_module.seconds_since_the_agent_acted(self.repo)
        self.assertTrue(0 <= age < 30, age)

    def test_a_log_that_says_nothing_gives_none(self):
        self.assertIsNone(lab_module.seconds_since_the_agent_acted(self.repo))
        self.log("")
        self.assertIsNone(lab_module.seconds_since_the_agent_acted(self.repo))
        self.log("garbage\n")
        self.assertIsNone(lab_module.seconds_since_the_agent_acted(self.repo))

    def test_a_time_far_in_the_future_is_a_wrong_clock_and_does_not_lock_it_out(self):
        self.log(log_line(-86400))
        self.assertIsNone(lab_module.seconds_since_the_agent_acted(self.repo))
        self.assertEqual(self.example()[0], 0)

    def test_the_hooks_own_line_is_what_it_reads(self):
        """A call the real hook logs is a line the check understands."""
        import subprocess
        import sys
        hook = self.repo / ".claude" / "hooks" / "guard.py"
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(self.repo), PYTHONDONTWRITEBYTECODE="1")
        env.pop("PREMARKET_ACTIVITY", None)
        call = {"tool_name": "Bash", "tool_input": {"command": "python3 -m premarket run practice"}}
        done = subprocess.run([sys.executable, str(hook)], input=json.dumps(call), cwd=str(self.repo), env=env,
                              capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        code, text = self.example()
        self.assertEqual(code, 1, text)
        self.assertIn("An agent looks busy", text)


class ReplacingTheAgentsOwnFiles(ExampleCase):
    def test_a_different_findings_file_is_kept_unless_the_person_says_yes(self):
        self.day.mkdir(parents=True)
        (self.day / "findings.json").write_text('{"findings": [], "reviewed": []}\n', encoding="utf-8")
        code, text = self.example()
        self.assertEqual(code, 1, text)
        self.assertIn("findings.json", text)
        self.assertIn("Nothing was copied", text)
        self.assertIn("--yes", text)
        self.assertEqual((self.day / "findings.json").read_text(encoding="utf-8"), '{"findings": [], "reviewed": []}\n')
        self.assertFalse((self.day / "readiness_pack.md").exists())
        code, text = self.example("--yes")
        self.assertEqual(code, 0, text)
        self.assertIn("replaced  runs/practice/findings.json", text)
        self.assertEqual((self.day / "findings.json").read_bytes(), (EXAMPLE / "findings.json").read_bytes())

    def test_yes_does_not_let_it_past_a_decision_or_a_busy_agent(self):
        self.day.mkdir(parents=True)
        (self.day / "findings.json").write_text("{}\n", encoding="utf-8")
        (self.day / "approvals.json").write_text(json.dumps(DECISION), encoding="utf-8")
        self.assertEqual(self.example("--yes")[0], 1)
        self.assertEqual((self.day / "findings.json").read_text(encoding="utf-8"), "{}\n")
        (self.day / "approvals.json").unlink()
        self.log(log_line(2))
        self.assertEqual(self.example("--yes")[0], 1)
        self.assertEqual((self.day / "findings.json").read_text(encoding="utf-8"), "{}\n")


class WhenAFileCannotBeWritten(ExampleCase):
    def test_it_says_which_file_and_stops_with_a_plain_sentence_and_no_trace(self):
        (self.day / "findings.json").mkdir(parents=True)     # a folder where the file should go
        code, text = self.example("--yes")
        self.assertEqual(code, 1, text)
        self.assertIn("Could not write runs/practice/findings.json", text)
        self.assertNotIn("Traceback", text)
        self.assertFalse((self.day / "approvals.json").exists())


class WhatStillNeedsDoing(ExampleCase):
    """What is missing here is said in plain words, in the order to do it."""

    def to_do(self, text):
        return text.split("What still needs doing", 1)[1] if "What still needs doing" in text else ""

    def test_it_asks_for_the_engine_when_it_has_not_run(self):
        code, text = self.example()
        self.assertEqual(code, 0, text)
        self.assertIn("The engine has not run on practice here yet", self.to_do(text))
        self.assertIn("python3 -m premarket run practice", self.to_do(text))

    def test_with_the_engine_run_the_cite_check_passes_and_what_waits_for_a_person_is_counted(self):
        self.engine_files()
        code, text = self.example()
        self.assertEqual(code, 0, text)
        self.assertIn("Result: PASS", text)
        self.assertEqual(json.loads((self.day / "citation_check.json").read_text(encoding="utf-8"))["ok"], True)
        todo = self.to_do(text)
        self.assertNotIn("The engine has not run", todo)
        self.assertIn("Waiting for a person: 5 drafts to decide", todo)
        self.assertIn("Nothing was approved or confirmed for anyone", todo)
        self.assertFalse((self.day / "approvals.json").exists())
        self.assertFalse((self.day / "confirmations.json").exists())

    def test_loaded_after_a_person_set_the_limit_it_says_out_of_date_not_failed_and_which_draft_is_held(self):
        self.limit(0.85)
        self.engine_files()
        code, text = self.example()
        self.assertEqual(code, 0, text)
        self.assertIn("Result: OUT OF DATE", text)
        todo = self.to_do(text)
        self.assertNotIn("The cite check fails", todo)
        self.assertIn("The cite check says the findings are out of date, not wrong: the example was written before a setting moved "
                      "(the borrow limit was not set and is now 0.85). Held until then: Broker.md, Execution desk.md. The other drafts can be decided. "
                      "Running the agent again brings the findings up to date.", todo)
        self.assertIn("Waiting for a person: 5 drafts to decide", todo)

    def test_a_cite_check_that_fails_still_says_it_fails(self):
        self.engine_files()
        self.assertEqual(self.example()[0], 0)
        findings = json.loads((self.day / "findings.json").read_text(encoding="utf-8"))
        findings["findings"][0]["citations"][0]["line"] = 99999
        (self.day / "findings.json").write_text(json.dumps(findings), encoding="utf-8")
        code, text = lab_module.run_cite_check(self.repo, "practice")
        self.assertEqual(code, 1, text)
        todo = lab_module.example_to_do(self.repo, "practice", code, True)
        self.assertIn("The cite check fails. Each problem above names its rule and its finding.", todo[0])

    def test_it_says_how_the_example_scores_against_the_reference_answer_with_no_model(self):
        code, text = self.example()
        self.assertEqual(code, 0, text)
        self.assertIn("The example scores in full against the reference answer (evals/reference/practice.agent.json): "
                      "5 findings with the right outcome and owner.", text)

    def test_it_says_when_nobody_has_written_the_expected_findings(self):
        code, text = self.example()
        self.assertIn("Nobody has written the expected findings yet", self.to_do(text))
        self.write("evals/golden/practice.agent.json", {"expected_findings": [], "expected_reviews": []})
        self.assertNotIn("Nobody has written the expected findings yet", self.to_do(self.example("--yes")[1]))


class TheAgentCannotRunIt(unittest.TestCase):
    def test_it_is_a_command_of_the_lab_tool_and_not_a_shortcut(self):
        from premarket.cli import shortcuts
        self.assertNotIn("example", shortcuts.SHORTCUTS)
        text = shortcuts.menu_text() + "".join(shortcuts.help_text(name) for name in shortcuts.SHORTCUTS)
        self.assertNotIn("lab example", text)

    def test_the_parser_knows_it(self):
        code, text = support.run_cli("lab", "--help")
        self.assertEqual(code, 0)
        self.assertIn("example", text)


if __name__ == "__main__":
    unittest.main()
