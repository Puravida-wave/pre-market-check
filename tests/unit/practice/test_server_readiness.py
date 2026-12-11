"""Step 0, Set up: GET /api/ready, the quick checks of `./pm ready` for the app's set-up screen. Nothing slow is run, and the
programs it would start (Claude Code, python3 for the hook) are stood in for, so no test starts one."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import unittest
from unittest import mock

import support  # noqa: F401  (puts the repo on the path)
from premarket.launch import headless, lab, ready
from server_support import ServerCase

KEYS = ["python", "claude", "version", "signin", "model", "guard", "write", "practice", "workshop"]
CLAUDE = os.path.expanduser("~/.local/bin/claude")


class Laptop(ServerCase):
    """A server whose repo copy is in the workshop's start state, on a laptop where everything is as it should be."""

    def setUp(self):
        super().setUp()
        with contextlib.redirect_stdout(io.StringIO()):
            lab.command_workshop(self.repo, True)
        self.guard_calls = []
        self.app.readiness.guard = lambda root: self.guard_calls.append(root)      # the hook holds (None)
        self.app.readiness.which = lambda name: CLAUDE
        self.app.agent.signed_in = lambda program: True
        self.app.readiness.claude_version = lambda program: (2, 1, 300)

    def ready(self, fresh=True):
        answer = self.get("/api/ready" + ("?fresh=1" if fresh else ""))
        self.assertEqual(answer.status, 200, answer.text)
        return answer.json

    def check(self, key):
        return next(item for item in self.ready()["checks"] if item["key"] == key)


class TheShape(Laptop):
    def test_a_laptop_that_is_set_up_is_ready_with_one_line_to_send_back(self):
        answer = self.ready()
        self.assertEqual(sorted(answer), ["checks", "summary"])
        self.assertEqual([item["key"] for item in answer["checks"]], KEYS)
        for item in answer["checks"]:
            self.assertEqual(sorted(item), ["key", "level", "ok", "text"])
            self.assertEqual((item["ok"], item["level"]), (True, "ok"), item)
            self.assertIsInstance(item["text"], str)
        self.assertRegex(answer["summary"], r"^READY \| Python \d+\.\d+\.\d+ \| Claude Code found \| Claude Code 2\.1\.300 \| "
                                            r"Claude Code signed in \| model claude-opus-5-5$")

    def test_each_line_says_what_it_found_in_plain_words(self):
        texts = {item["key"]: item["text"] for item in self.ready()["checks"]}
        self.assertRegex(texts["python"], r"^Python \d+\.\d+\.\d+\.$")
        self.assertEqual(texts["claude"], "Claude Code is found at `~/.local/bin/claude`.")      # the home folder is not shown
        self.assertEqual(texts["version"], "Claude Code 2.1.300.")
        self.assertEqual(texts["signin"], "Claude Code is signed in, so the agent can run.")
        self.assertIn("uses the model `claude-opus-5-5`", texts["model"])
        self.assertIn("stops at 100 turns, 30 minutes or $10 (the job card, agent.json)", texts["model"])
        self.assertEqual(texts["guard"], ready.HOOK_WORKS)
        self.assertEqual(texts["write"], "You can write in this folder.")
        self.assertRegex(texts["practice"], r"^The practice morning is there: 22 files, every market judged at 07:45\.$")
        self.assertEqual(texts["workshop"], "The workshop start state is in place.")
        self.assertNotIn(os.path.expanduser("~"), "".join(texts.values()))
        self.assertNotIn(str(self.repo), "".join(texts.values()))

    def test_a_get_needs_no_token_and_the_host_check_holds_like_for_every_other_get(self):
        self.assertEqual(self.raw_request("GET", "/api/ready").status, 200)
        answer = self.raw_request("GET", "/api/ready", host="example.com")
        self.assertEqual((answer.status, answer.error["code"]), (403, "bad_host"))
        self.assertEqual(self.api("POST", "/api/ready", {}).status, 405)


class WhatIsNotReady(Laptop):
    def test_what_needs_fixing_is_named_in_the_line_and_a_note_is_not_a_fix(self):
        self.app.readiness.which = lambda name: None                       # no Claude Code on this laptop
        answer = self.ready()
        claude = next(item for item in answer["checks"] if item["key"] == "claude")
        self.assertEqual((claude["ok"], claude["level"]), (True, "note"))      # not a blocker: it may be opened from an editor
        self.assertIn("does not answer in this terminal", claude["text"])
        self.assertTrue(answer["summary"].startswith("READY | "))
        self.app.agent.signed_in = lambda program: False
        self.app.readiness.which = lambda name: CLAUDE
        signin = self.check("signin")
        self.assertEqual((signin["ok"], signin["level"]), (False, "fix"))
        self.assertIn("is not signed in", signin["text"])
        self.assertRegex(self.ready()["summary"], r"^NOT READY \| fix: Claude sign-in \| Python \d+\.\d+\.\d+ \| ")

    def test_an_old_claude_code_is_a_fix_with_the_way_to_update_and_a_model_that_cannot_be_used_is_a_fix_too(self):
        self.app.readiness.claude_version = lambda program: (2, 1, 98)
        version = self.check("version")
        self.assertEqual((version["ok"], version["level"]), (False, "fix"))
        self.assertIn("older than 2.1.284", version["text"])
        self.assertIn("https://claude.ai/install.sh", version["text"])
        self.assertTrue(self.ready()["summary"].startswith("NOT READY | fix: Claude Code version"))
        self.app.readiness.claude_version = lambda program: (2, 1, 300)
        card = json.loads((self.repo / "agent.json").read_text())
        card["run"]["model"] = "--bad"
        (self.repo / "agent.json").write_text(json.dumps(card), encoding="utf-8")
        model = self.check("model")
        self.assertEqual((model["ok"], model["level"]), (False, "fix"))
        self.assertIn("fix: agent model", self.ready()["summary"])

    def test_a_guard_hook_that_does_not_hold_is_a_fix_with_the_sentence_the_runners_give(self):
        self.app.readiness.guard = lambda root: "The guard hook did not refuse a test call to the web (exit 0). Get a fresh copy."
        guard = self.check("guard")
        self.assertEqual((guard["ok"], guard["level"]), (False, "fix"))
        self.assertIn("did not refuse a test call to the web", guard["text"])
        self.assertIn("fix: guard hook", self.ready()["summary"])

    def test_the_real_hook_is_asked_the_way_the_agent_start_asks_it(self):
        from premarket.practice.readiness import Readiness
        self.assertIs(Readiness(self.app).guard, headless.guard_trouble)       # the default: the same question the runners put
        self.app.readiness.guard = headless.guard_trouble
        self.assertEqual(self.check("guard")["text"], ready.HOOK_WORKS)
        (self.repo / ".claude/hooks/guard.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        self.assertIn("did not refuse a test call to the web (exit 0)", self.check("guard")["text"])

    def test_a_check_that_cannot_finish_is_a_fix_and_the_others_still_answer(self):
        def broken(root):
            raise OSError("no disk")
        self.app.readiness.guard = broken
        answer = self.ready()
        guard = next(item for item in answer["checks"] if item["key"] == "guard")
        self.assertEqual((guard["ok"], guard["level"]), (False, "fix"))
        self.assertIn("could not finish (OSError)", guard["text"])
        self.assertEqual(len(answer["checks"]), len(KEYS))

    def test_a_folder_that_cannot_be_written_to_is_a_fix(self):
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("root can write anywhere")
        os.chmod(str(self.repo), 0o555)
        self.addCleanup(os.chmod, str(self.repo), 0o755)
        write = self.check("write")
        self.assertEqual((write["ok"], write["level"]), (False, "fix"))
        self.assertIn("This folder cannot be written to", write["text"])

    def test_without_the_practice_morning_it_says_so(self):
        import shutil
        shutil.rmtree(str(self.repo / "inputs" / "practice"))
        practice = self.check("practice")
        self.assertEqual((practice["ok"], practice["level"]), (False, "fix"))
        self.assertIn("The practice morning (inputs/practice) is not in this folder", practice["text"])

    def test_a_folder_that_is_not_in_the_workshop_start_state_says_which_files_and_what_to_run(self):
        (self.repo / "premarket/checks/check_03_borrow.py").write_text("# somebody's own\n")
        self.app.readiness.get(fresh=True)
        workshop = self.check("workshop")
        self.assertEqual((workshop["ok"], workshop["level"]), (False, "fix"))
        self.assertEqual(workshop["text"], "The workshop start state is not in place: 1 file differs from it "
                         "(premarket/checks/check_03_borrow.py). Ask whoever runs the session to run `python3 -m premarket lab workshop`.")
        for name in ("agent.json", "config/routing.json", "config/thresholds.json", ".claude/settings.json"):
            (self.repo / name).write_text("{}\n")
        text = self.check("workshop")["text"]
        self.assertIn("5 files differ from it", text)
        self.assertIn("and 2 more", text)

    def test_a_copy_with_the_rule_taken_out_to_be_built_by_hand_is_ready_and_says_so(self):
        with contextlib.redirect_stdout(io.StringIO()):
            lab.command_unbuild(self.repo, "3", False)
        answer = self.ready()
        self.assertEqual([item["key"] for item in answer["checks"] if not item["ok"]], [])
        workshop = next(item for item in answer["checks"] if item["key"] == "workshop")
        self.assertEqual((workshop["ok"], workshop["level"]), (True, "ok"))
        self.assertEqual(workshop["text"], "The workshop start state is in place, with the approval-ratio rule of chapter 3 taken out, "
                                           "to be built by hand.")
        self.assertTrue(answer["summary"].startswith("READY | "), answer["summary"])

    def test_a_rule_somebody_is_building_or_any_other_difference_is_still_to_fix(self):
        with contextlib.redirect_stdout(io.StringIO()):
            lab.command_unbuild(self.repo, "3", False)
        rule = self.repo / "premarket/checks/check_03_borrow.py"
        rule.write_text(rule.read_text() + "\n# half a rule\n")
        answer = self.ready()
        self.assertEqual([item["key"] for item in answer["checks"] if not item["ok"]], ["workshop"])
        self.assertIn("NOT READY | fix: workshop start state | ", answer["summary"])
        self.assertIn("2 files differ from it (premarket/checks/check_03_borrow.py, tests/test_borrow_rule.py)", self.check("workshop")["text"])
        with contextlib.redirect_stdout(io.StringIO()):
            lab.command_unbuild(self.repo, "3", True)             # the unbuilt rule again, and one other file changed
        (self.repo / "config/thresholds.json").write_text("{}\n")
        text = self.check("workshop")["text"]
        self.assertIn("3 files differ from it", text)
        self.assertIn("config/thresholds.json", text)

    def test_the_unbuilt_rule_with_its_test_still_there_is_not_the_unbuilt_state(self):
        unbuilt = support.REPO_ROOT / "workshop/unbuilt/chapter-3/premarket/checks/check_03_borrow.py"
        (self.repo / "premarket/checks/check_03_borrow.py").write_bytes(unbuilt.read_bytes())
        workshop = self.check("workshop")
        self.assertEqual((workshop["ok"], workshop["level"]), (False, "fix"))
        self.assertIn("1 file differs from it (premarket/checks/check_03_borrow.py)", workshop["text"])


class WhatStepZeroWritesIsNotAChange(Laptop):
    """Saving who you are at Step 0 writes the person on the job card (`built_by`, and `owner` when it is empty) and in
    config/people.json. That is the step done right, so the start state is still in place. Anything else that differs still shows."""

    ANA = {"name": "Ana Silva", "role": "aomc_analyst", "codes": False, "by": "Ana Silva"}

    def card(self):
        return json.loads((self.repo / "agent.json").read_text(encoding="utf-8"))

    def write_card(self, **change):
        (self.repo / "agent.json").write_text(json.dumps(dict(self.card(), **change), indent=2) + "\n", encoding="utf-8")

    def test_after_step_0_alone_the_start_state_is_in_place_and_the_reset_still_lists_what_step_0_wrote(self):
        self.assertEqual(self.put("/api/desk", self.ANA).status, 200)
        card = self.card()
        self.assertEqual(card["owner"], "Ana Silva")
        self.assertTrue(card["built_by"].startswith("Ana Silva, "), card["built_by"])
        self.assertIn("agent.json", lab.workshop_gaps(self.repo))                   # the file is not the shipped one any more
        workshop = self.check("workshop")
        self.assertEqual((workshop["ok"], workshop["text"]), (True, "The workshop start state is in place."))
        self.assertEqual([item["key"] for item in self.ready()["checks"] if not item["ok"]], [])
        self.assertEqual(self.get("/api/reset").json,                               # a reset does remove both, so its preview names them
                         {"replaces": ["agent.json"], "removes": ["config/people.json"], "record": []})

    def test_step_0_and_a_limit_is_not_in_place_and_names_the_limit_and_not_the_job_card(self):
        self.put("/api/desk", self.ANA)
        self.assertEqual(self.put("/api/settings", {"key": "borrow.min_approval_ratio", "value": 0.85, "by": "Ana Silva"}).status, 200)
        workshop = self.check("workshop")
        self.assertEqual((workshop["ok"], workshop["level"]), (False, "fix"))
        self.assertIn("1 file differs from it (config/thresholds.json)", workshop["text"])
        self.assertNotIn("agent.json", workshop["text"])

    def test_a_field_of_the_job_card_that_step_0_does_not_write_still_shows(self):
        self.put("/api/desk", self.ANA)
        saved = self.card()
        for change in ({"deputy_owner": "Ben Okoye"}, {"run": dict(saved["run"], max_minutes=60)}, {"purpose": "Something else."},
                       {"next_actions": [{"what": "ship it"}]}, {"extra": True}):
            with self.subTest(change=change):
                self.write_card(**change)
                workshop = self.check("workshop")
                self.assertEqual(workshop["ok"], False)
                self.assertIn("1 file differs from it (agent.json)", workshop["text"])
                (self.repo / "agent.json").write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")
        self.assertTrue(self.check("workshop")["ok"])

    def test_a_name_on_the_job_card_that_nobody_saved_at_step_0_still_shows(self):
        self.put("/api/desk", self.ANA)
        saved = self.card()
        for change in ({"built_by": "Somebody Else, Engineer"}, {"owner": "The trading desk"}, {"built_by": "Ana Silva"}):
            with self.subTest(change=change):
                self.write_card(**change)
                self.assertIn("1 file differs from it (agent.json)", self.check("workshop")["text"])
                (self.repo / "agent.json").write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")
        self.put("/api/desk", {"name": "Ben Okoye", "role": "engineer", "codes": True, "by": "Ben Okoye"})      # a second person saves themselves
        self.assertTrue(self.card()["built_by"].startswith("Ben Okoye, "))
        self.assertEqual(self.card()["owner"], "Ana Silva")
        self.assertTrue(self.check("workshop")["ok"])

    def test_with_nobody_saved_a_name_on_the_job_card_is_somebodys_own_change(self):
        self.write_card(built_by="Ana Silva, AOMC analyst", owner="Ana Silva")
        self.assertIn("1 file differs from it (agent.json)", self.check("workshop")["text"])


class WhatItDoesNotDo(Laptop):
    def test_it_runs_no_engine_scans_no_port_and_starts_no_process(self):
        refuse = AssertionError("a slow check or a process was started")
        with mock.patch.object(lab.Lab, "evidence", side_effect=refuse), mock.patch.object(ready, "check_port", side_effect=refuse), \
                mock.patch.object(ready, "check_engine", side_effect=refuse), \
                mock.patch.object(subprocess, "run", side_effect=refuse), mock.patch.object(subprocess, "Popen", side_effect=refuse):
            self.assertEqual(self.ready()["checks"][0]["level"], "ok")

    def test_it_is_the_functions_of_the_ready_command_and_the_command_line_says_what_it_said(self):
        results = ready.run_all(self.repo, which=lambda name: None, is_free=lambda port: True, version=(3, 11, 8),
                                probe=lambda python: (3, 11, 8), signed_in=lambda program: True)
        self.assertEqual([name for name, *_ in results], ["Python version", "python3 command", "Claude Code", "Claude Code version",
                                                          "Claude sign-in", "agent model", "Agent SDK package", "agent stage", "activity log", "files", "write access",
                                                          "guard hook", "engine", "app port"])
        for row in results:
            self.assertEqual(len(row), 4)                                          # the command line's rows are what they were


class Kept(Laptop):
    def test_the_answer_is_kept_for_twenty_seconds_and_fresh_asks_again(self):
        self.assertEqual(self.app.readiness.ttl, 20.0)
        first = self.ready(fresh=False)
        self.assertEqual(len(self.guard_calls), 1)
        self.app.readiness.guard = lambda root: "The guard hook is gone."           # the folder changed, but the answer is kept
        self.assertEqual(self.ready(fresh=False), first)
        self.assertEqual(self.get("/api/ready").json, first)
        self.assertEqual(self.get("/api/ready?fresh=0").json, first)
        self.assertFalse(self.ready(fresh=True)["checks"][KEYS.index("guard")]["ok"])      # ?fresh=1 looks again
        self.assertFalse(self.get("/api/ready").json["checks"][KEYS.index("guard")]["ok"])  # and what it found is what is kept now

    def test_after_twenty_seconds_it_looks_again(self):
        clock = [1000.0]
        with mock.patch("premarket.practice.readiness.time.monotonic", lambda: clock[0]):
            self.ready(fresh=False)
            clock[0] += 19.9
            self.ready(fresh=False)
            self.assertEqual(len(self.guard_calls), 1)
            clock[0] += 0.2
            self.ready(fresh=False)
            self.assertEqual(len(self.guard_calls), 2)


if __name__ == "__main__":
    unittest.main()
