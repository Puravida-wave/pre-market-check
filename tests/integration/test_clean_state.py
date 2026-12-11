"""The repo ships in the clean workshop state: the borrow limit unset, an empty job card, and the desk's procedure routes."""
from __future__ import annotations

import json
import unittest

import support
from premarket.launch import lab

SOP_ROUTES = {"feed_connectivity": "Platform Support", "market_access": "ATI", "borrow_broker_side": "Broker",
              "alpha_or_forecasting": "Forecasting support", "risk_instruction": "Execution desk"}


def read(root, relative):
    return json.loads((root / relative).read_text(encoding="utf-8"))


class AsShipped(unittest.TestCase):
    def test_the_borrow_limit_is_unset_and_nobody_has_set_it(self):
        borrow = read(support.REPO_ROOT, "config/thresholds.json")["borrow"]
        self.assertIsNone(borrow["min_approval_ratio"])
        self.assertEqual(borrow["_source"], "Not set yet. The desk sets it.")
        self.assertNotIn("_story_at", borrow)

    def test_the_job_card_is_empty(self):
        card = read(support.REPO_ROOT, "agent.json")
        self.assertEqual((card["owner"], card["deputy_owner"], card["built_by"]), ("", "", ""))
        self.assertEqual({key: card["job"][key] for key in ("replaces", "done_by_today", "ready_by", "if_late", "reader", "decision_it_feeds")},
                         {key: "" for key in ("replaces", "done_by_today", "ready_by", "if_late", "reader", "decision_it_feeds")})
        self.assertEqual(card["job"]["minutes_today"], 0)

    def test_the_routing_table_holds_the_desks_procedure_routes_and_no_leftover_of_a_test(self):
        routes = read(support.REPO_ROOT, "config/routing.json")["routes"]
        for route, owner in SOP_ROUTES.items():
            self.assertEqual(routes[route]["owner"], owner, route)
        self.assertEqual(routes["borrow_under_approval"]["owner"], "Broker")
        self.assertNotIn("Workshop Test", json.dumps(routes))
        self.assertNotIn("_source", routes["borrow_broker_side"])

    def test_nothing_of_a_person_is_left_in_config(self):
        self.assertFalse((support.REPO_ROOT / "config" / "people.json").exists())
        self.assertFalse((support.REPO_ROOT / "config" / "schedule.json").exists())

    def test_the_workshop_start_state_is_in_place_but_for_a_chapter_taken_out_to_be_built_by_hand(self):
        taken_out = {rel for chapter in lab.unbuilt_chapters(support.REPO_ROOT)
                     for rel in lab.folder_files(support.REPO_ROOT, chapter["folder"])}
        self.assertEqual([rel for rel in lab.workshop_gaps(support.REPO_ROOT) if rel not in taken_out], [])


class TheResetBetweenTwoGroups(support.TempCase):
    def test_lab_workshop_puts_the_clean_state_back_whatever_a_walk_through_left(self):
        repo = support.copy_repo(self.tmp / "repo")
        code, text = support.run_cli("lab", "workshop", "--yes", "--root", str(repo))
        self.assertEqual(code, 0, text)
        clean = {name: (repo / name).read_bytes() for name in ("config/thresholds.json", "config/routing.json", "agent.json")}
        for name, shipped in clean.items():
            self.assertEqual(shipped, (support.REPO_ROOT / name).read_bytes(), name)   # the reset gives the files the repo ships
        # a walk through the app: a limit, a job card, a person, a route recheck, a run
        code, text = support.run_cli("set", "borrow.min_approval_ratio", "0.85", "--by", "Workshop Test", "--config", str(repo / "config/thresholds.json"))
        self.assertEqual(code, 0, text)
        support.run_cli("set", "recheck.borrow_broker_side", "10", "--by", "Workshop Test", "--config", str(repo / "config/thresholds.json"))
        card = read(repo, "agent.json")
        card.update(owner="Workshop Test", deputy_owner="Workshop Deputy", built_by="Workshop Test, AOMC analyst")
        (repo / "agent.json").write_text(json.dumps(card), encoding="utf-8")
        (repo / "config" / "people.json").write_text('{"people": [{"name": "Workshop Test", "role": "engineer"}]}', encoding="utf-8")
        (repo / "runs" / "practice").mkdir(parents=True)
        (repo / "runs" / "practice" / "findings.json").write_text("{}", encoding="utf-8")
        self.assertIn("config/thresholds.json", lab.workshop_gaps(repo))
        code, text = support.run_cli("lab", "workshop", "--yes", "--root", str(repo))
        self.assertEqual(code, 0, text)
        for name, shipped in clean.items():
            self.assertEqual((repo / name).read_bytes(), shipped, name)
        self.assertFalse((repo / "config" / "people.json").exists())
        self.assertFalse((repo / "runs" / "practice").exists())
        self.assertEqual(lab.workshop_gaps(repo), [])


if __name__ == "__main__":
    unittest.main()
