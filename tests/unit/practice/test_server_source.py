"""Under the hood: GET /api/source shows the real files behind a chapter, for an explicit list of them and nothing else."""
from __future__ import annotations

import os
import unittest
from urllib.parse import quote

from server_support import ServerCase

LISTED = ("premarket/checks/check_05_alerts.py", "premarket/checks/check_03_borrow.py", "premarket/core/csvio.py",
          "config/thresholds.json", "config/routing.json", "agent.json", ".claude/skills/premarket-run/SKILL.md",
          ".claude/hooks/guard.py", ".claude/settings.json")
AGENTS = ("systems-connectivity", "prices-positions", "risk-changes", "forecasts-alphas")
KEY = "evals/golden/best_case.agent.json"


class Source(ServerCase):
    def source(self, path):
        return self.get("/api/source?path=" + quote(path, safe="/"))

    def refused(self, path, code="source_not_shown"):
        answer = self.source(path)
        self.assertEqual((answer.status, answer.error["code"]), (404, code), path)
        self.assertNotIn("lines", answer.json)
        return answer


class WhatItShows(Source):
    def test_every_file_on_the_list_comes_back_as_its_lines(self):
        for path in LISTED + tuple(".claude/agents/%s.md" % name for name in AGENTS):
            answer = self.source(path)
            self.assertEqual(answer.status, 200, (path, answer.text))
            self.assertEqual(answer.json, {"path": path, "lines": (self.repo / path).read_text(encoding="utf-8").splitlines(),
                                           "is_example": False}, path)

    def test_the_run_record_of_a_day_is_shown_once_there_is_one(self):
        self.refused("runs/lab_day/run.json", "file_not_found")
        self.run_day("lab_day")
        answer = self.source("runs/lab_day/run.json")
        self.assertEqual((answer.status, answer.json["path"], answer.json["is_example"]), (200, "runs/lab_day/run.json", False))
        self.assertIn('"scenario": "lab_day"', "\n".join(answer.json["lines"]))

    def test_without_a_schedule_of_its_own_the_example_is_shown_and_flagged(self):
        answer = self.source("config/schedule.json")
        self.assertEqual((answer.status, answer.json["path"], answer.json["is_example"]), (200, "config/schedule.example.json", True))
        self.assertEqual(answer.json["lines"], (self.repo / "config/schedule.example.json").read_text().splitlines())
        self.put("/api/schedule", {"jobs": [{"name": "London", "at": "07:00", "steps": ["run"]}], "by": "Ana Silva"})
        answer = self.source("config/schedule.json")
        self.assertEqual((answer.json["path"], answer.json["is_example"]), ("config/schedule.json", False))
        self.assertIn('"name": "London"', "\n".join(answer.json["lines"]))

    def test_the_example_itself_is_not_on_the_list(self):
        self.refused("config/schedule.example.json")

    def test_a_get_needs_no_token_and_the_host_check_holds_like_for_every_other_get(self):
        answer = self.raw_request("GET", "/api/source?path=agent.json")
        self.assertEqual(answer.status, 200)
        answer = self.raw_request("GET", "/api/source?path=agent.json", host="example.com")
        self.assertEqual((answer.status, answer.error["code"]), (403, "bad_host"))
        self.assertNotIn("Access-Control-Allow-Origin", answer.headers)


class WhatItRefuses(Source):
    def test_the_answer_keys_are_never_served_whatever_the_spelling(self):
        keys = sorted(os.listdir(str(self.repo / "evals/golden")))
        self.assertIn("best_case.agent.json", keys)
        for name in keys:
            for spelling in ("evals/golden/%s", "Evals/Golden/%s", "EVALS/GOLDEN/%s", "./evals/golden/%s", "evals//golden/%s",
                             "config/../evals/golden/%s", "agent.json/../evals/golden/%s", ".claude/agents/../../evals/golden/%s"):
                self.refused(spelling % name)
            self.refused(str(self.repo / "evals/golden" / name))                         # an absolute path
            self.refused(str(self.repo).upper() + "/evals/golden/" + name)               # and in other letters
        for folder in ("evals", "evals/golden", "evals/golden/", "Evals/GOLDEN"):
            self.refused(folder)

    def test_everything_else_in_the_repo_is_refused(self):
        for path in ("CLAUDE.md", "workflow.json", "workshop/finished/chapter-3/premarket/checks/check_03_borrow.py",
                     "workshop/start/CLAUDE.md", "workshop/workshop.json", "premarket/launch/lab.py", "premarket/practice/app.py", "premarket/checks/check_01_close_prices.py",
                     "config/judge.json", "config/dependencies.json", "config/agent_run.json", "inputs/lab_day/borrow_check.csv",
                     "runs/lab_day/evidence.json", "runs/lab_day/approvals.json", "runs/lab_day/scorecard.md", "runs/.activity.jsonl",
                     "runs/held_out/judge.json", "runs/a/b/run.json", "runs/run.json",
                     "runs/lab day/run.json", ".claude/agents/sub/x.md", ".claude/agents/x.txt", ".claude/agents", ".claude/rules/coding.md",
                     ".claude/settings.local.json", "tests/support.py", ".git/config", ".env", "agent.json.bak"):
            self.refused(path)

    def test_nothing_that_is_not_a_path_in_the_repo_is_shown(self):
        for path in ("", "   ", ".", "/", "..", "../", "../agent.json", "../../etc/passwd", "/etc/passwd", "~/.ssh/id_rsa",
                     "..%2Fagent.json", "%2e%2e/agent.json", "agent.json\x00.md", "..\\agent.json", "agent.json\\..\\..\\x"):
            self.refused(path)
        self.assertEqual(self.get("/api/source").status, 404)                         # no path at all
        for encoded in ("..%2Fagent.json", "%2e%2e/agent.json", "%2e%2e%2f%2e%2e%2fetc%2fpasswd", "config%2F..%2F..%2Fagent.json",
                        "evals%2Fgolden%2Fbest_case.agent.json", "agent.json%00", "agent.json%00.md"):
            answer = self.get("/api/source?path=" + encoded)                           # as a browser sends it, not quoted again
            self.assertEqual(answer.status, 404, encoded)

    def test_a_link_never_leads_out_of_the_list(self):
        for link, target in ((".claude/agents/leak.md", "evals/golden/best_case.agent.json"),
                             ("config/routing.json", "evals/golden/best_case.agent.json"),
                             ("agent.json", "workshop/finished/chapter-3/premarket/checks/check_03_borrow.py"),
                             ("runs/lab_day/run.json", "../../../../../etc/hosts")):
            path = self.repo / link
            path.parent.mkdir(parents=True, exist_ok=True)
            if path.exists() or path.is_symlink():
                path.unlink()
            path.symlink_to(os.path.join(str(self.repo), target) if not target.startswith("..") else target)
            self.refused(link)
        folder = self.repo / ".claude" / "agents"
        folder.rename(self.repo / ".claude" / "agents_real")
        folder.symlink_to(self.repo / "evals" / "golden")                                # a whole folder that is a link
        self.refused(".claude/agents/best_case.agent.json")

    def test_a_very_large_file_and_a_file_that_is_not_text_are_said_so(self):
        (self.repo / "premarket/core/csvio.py").write_bytes(b"x" * (1024 * 1024 + 1))
        answer = self.source("premarket/core/csvio.py")
        self.assertEqual((answer.status, answer.error["code"]), (409, "file_too_big"))
        (self.repo / "premarket/core/csvio.py").write_bytes(b"\xff\xfe\x00bad")
        answer = self.source("premarket/core/csvio.py")
        self.assertEqual((answer.status, answer.error["code"]), (409, "not_text"))


class CaseVariants(Source):
    def test_another_spelling_of_a_listed_file_is_that_file_and_the_answer_names_it_as_the_repo_does(self):
        for asked, expected in (("Agent.JSON", "agent.json"), ("CONFIG/Thresholds.json", "config/thresholds.json"),
                                (".CLAUDE/Hooks/GUARD.py", ".claude/hooks/guard.py"), ("Premarket/Checks/Check_03_Borrow.PY",
                                                                                        "premarket/checks/check_03_borrow.py"),
                                (".claude/agents/RISK-changes.md", ".claude/agents/risk-changes.md")):
            answer = self.source(asked)
            self.assertEqual((answer.status, answer.json["path"]), (200, expected), asked)
            self.assertEqual(answer.json["lines"], (self.repo / expected).read_text(encoding="utf-8").splitlines())
        self.assertEqual(self.source("CONFIG/Schedule.JSON").json["is_example"], True)

    def test_a_different_spelling_of_the_repo_folder_is_the_same_folder(self):
        upper = str(self.repo).upper()
        self.assertEqual(self.source(upper + "/agent.json").json["path"], "agent.json")
        self.refused(upper + "/premarket/launch/lab.py")


if __name__ == "__main__":
    unittest.main()
