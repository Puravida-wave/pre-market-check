"""The data SDK and `export`: the morning read without the app. Every test works on a temp copy of the practice example
run (docs/example-runs/practice), plus the evidence sheet the real engine writes for the practice day."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError, asdict
from datetime import datetime, timezone

import support
from premarket.agent import record as agent_record
from premarket.review import approve, gate
from premarket.days import reading
from premarket.schedule import schedule
from premarket.cli import shortcuts
from premarket.sdk import (AgentRun, Desk, Draft, Explanation, Finding, Item, Market, Morning, NextRun, ScoreLine,
                           Scorecard, Source, Statement, Waiting, render)
from premarket.core.states import ALL_STATES
from premarket.core.textutil import PM

EXAMPLE = support.REPO_ROOT / "docs" / "example-runs" / "practice"
MONDAY_EIGHT = datetime(2026, 11, 30, 8, 0, tzinfo=timezone.utc)      # 30 Nov 2026 is a Monday
ENTRY = {"item_id": "5:BorrowRunner_UBS", "engine_state": "missing_evidence", "finding_id": "F-11",
         "explanation": "UBS called to say its file is late.", "citations": []}


class Practice(support.TempCase):
    """A repo folder with the practice morning: the example's findings, pack and drafts, and the engine's own evidence."""

    def setUp(self):
        super().setUp()
        self.root = self.tmp
        shutil.copytree(str(EXAMPLE), str(self.runs / "practice"))
        shutil.copytree(str(support.REPO_ROOT / "config"), str(self.root / "config"))
        self.folder = self.runs / "practice"
        self.copy_scenario("practice")
        code, out = support.run_cli("run", "practice", "--inputs-dir", str(self.inputs), "--runs-dir", str(self.runs),
                                    "--config", str(self.root / "config" / "thresholds.json"))
        self.assertEqual(code, 0, out)
        self.desk = Desk(self.root)

    def snapshot(self):
        return {str(path): (path.read_bytes(), path.stat().st_mtime_ns) for path in self.root.rglob("*") if path.is_file()}

    def cite(self, explained=()):
        support.passed_cite_check(self.runs, "practice", self.inputs, self.root / "config", explained=list(explained))

    def set_the_schedule(self):
        """A person's own config/schedule.json, which here says what the example says."""
        shutil.copyfile(str(self.root / "config" / "schedule.example.json"), str(self.root / "config" / "schedule.json"))


class TheMarketsAndTheItems(Practice):
    def test_the_markets_have_their_phase_and_the_minutes_to_open(self):
        markets = {market.mic: market for market in self.desk.markets("practice")}
        self.assertTrue({"XLON", "XNAS", "XTKS"} <= set(markets), sorted(markets))
        self.assertIsInstance(markets["XLON"], Market)
        self.assertEqual((markets["XLON"].phase, markets["XLON"].minutes_to_open), ("pre_open", 15.0))
        self.assertEqual(markets["XNAS"].minutes_to_open, 405.0)
        self.assertEqual(markets["XTKS"].phase, "post_close")
        self.assertRegex(markets["XLON"].open_utc, r"^\d{4}-\d\d-\d\dT08:00:00Z$")

    def test_the_items_come_by_status_and_every_status_is_there(self):
        by_status = self.desk.items_by_status("practice")
        self.assertEqual(list(by_status), ALL_STATES)
        everything = self.desk.items("practice")
        self.assertEqual(sum(len(found) for found in by_status.values()), len(everything))
        self.assertGreater(len(by_status["discrepancy"]), 0)
        self.assertTrue(all(item.state == "discrepancy" for item in by_status["discrepancy"]))
        self.assertEqual(self.desk.items("practice", "missing_evidence"), by_status["missing_evidence"])

    def test_an_item_says_what_was_observed_who_owns_it_and_which_file_lines_it_rests_on(self):
        ubs = next(item for item in self.desk.items("practice") if item.item_id.startswith("3:") and "UBS" in item.item_id)
        self.assertIsInstance(ubs, Item)
        self.assertEqual((ubs.state, ubs.check_id, bool(ubs.owner)), ("missing_evidence", "3", True))
        self.assertIn(Source("borrow_check.csv", 5), ubs.sources)
        self.assertTrue(ubs.observed and ubs.expected and ubs.stream)

    def test_a_state_that_does_not_exist_is_refused_with_the_list(self):
        with self.assertRaises(ValueError) as caught:
            self.desk.items("practice", "broken")
        self.assertIn("discrepancy", str(caught.exception))

    def test_a_day_with_no_run_gives_empty_lists_and_never_an_error(self):
        self.assertEqual((self.desk.markets("lab_day"), self.desk.items("lab_day"), self.desk.findings("lab_day"),
                          self.desk.drafts("lab_day"), self.desk.explanations("lab_day"), self.desk.scorecard("lab_day")),
                         ([], [], [], [], [], None))
        self.assertEqual(self.desk.waiting("lab_day"), Waiting((), ()))
        self.assertEqual(self.desk.agent_runs("lab_day"), [])

    def test_a_day_is_a_name_and_never_a_path(self):
        for day in ("../x", "a/b", "", None, "practice now"):
            with self.assertRaises(ValueError, msg=repr(day)):
                self.desk.items(day)
            with self.assertRaises(ValueError, msg=repr(day)):
                self.desk.waiting(day)


class TheFindings(Practice):
    def finding(self, finding_id):
        return next(found for found in self.desk.findings("practice") if found.finding_id == finding_id)

    def test_every_finding_of_the_example_is_there_with_its_owner_and_state(self):
        found = self.desk.findings("practice")
        document = json.loads((self.folder / "findings.json").read_text(encoding="utf-8"))
        self.assertEqual([f.finding_id for f in found], [f["finding_id"] for f in document["findings"]])
        first = self.finding("F-T3")
        self.assertIsInstance(first, Finding)
        self.assertEqual((first.state, first.owner, first.blocking), ("not_yet_due", "ATI", False))
        self.assertEqual(first.item_ids, ("5:ENG-003",))

    def test_the_facts_carry_the_file_and_line_the_agent_cited_and_the_guesses_are_apart(self):
        first = self.finding("F-T3")
        self.assertIsInstance(first.facts[0], Statement)
        self.assertEqual(first.facts[0].sources, (Source("alerts_check.csv", 6),))
        self.assertIn(Source("iota_services.csv", 8), [s for fact in first.facts for s in fact.sources])
        self.assertEqual(len(first.guesses), 1)
        self.assertIn("order-router being down", first.guesses[0].text)
        self.assertNotIn(first.guesses[0].text, [fact.text for fact in first.facts])

    def test_a_fact_with_no_line_says_so_with_an_empty_tuple_and_a_context_line_keeps_its_folder(self):
        sources = [fact for found in self.desk.findings("practice") for fact in found.facts]
        self.assertTrue(any(fact.sources == () for fact in sources))
        self.assertIn(Source("context/handover.md", 20), [s for fact in sources for s in fact.sources])

    def test_findings_that_are_not_there_or_are_not_findings_give_an_empty_list(self):
        (self.folder / "findings.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(self.desk.findings("practice"), [])
        (self.folder / "findings.json").write_text('{"findings": [1, {"finding_id": "F-1"}]}', encoding="utf-8")
        self.assertEqual([f.finding_id for f in self.desk.findings("practice")], ["F-1"])


class TheDraftsAndWhatWaits(Practice):
    def test_the_drafts_are_waiting_with_their_text_and_why_the_gate_is_closed(self):
        drafts = self.desk.drafts("practice")
        self.assertEqual([d.name for d in drafts], sorted(p.name for p in (self.folder / "drafts").glob("*.md")))
        broker = next(d for d in drafts if d.name == "Broker.md")
        self.assertIsInstance(broker, Draft)
        self.assertEqual((broker.owner, broker.state, broker.by, broker.at), ("Broker", "waiting", "", ""))
        self.assertEqual(broker.text, (self.folder / "drafts" / "Broker.md").read_text(encoding="utf-8"))
        self.assertTrue(any("cite check" in reason for reason in broker.gate_closed_because))

    def test_a_decision_shows_who_decided_and_a_changed_draft_is_waiting_again(self):
        self.cite()
        approve.record_decision(self.folder, self.folder / "drafts" / "Broker.md", "Ana Silva")
        approve.record_decision(self.folder, self.folder / "drafts" / "ATI.md", "Ana Silva", reject=True, note="wrong owner")
        drafts = {d.name: d for d in self.desk.drafts("practice")}
        self.assertEqual((drafts["Broker.md"].state, drafts["Broker.md"].by), ("approved", "Ana Silva"))
        self.assertEqual((drafts["ATI.md"].state, drafts["ATI.md"].by), ("rejected", "Ana Silva"))
        self.assertRegex(drafts["Broker.md"].at, r"^\d{4}-\d\d-\d\dT")
        self.assertNotIn("Broker.md", self.desk.waiting("practice").drafts)
        (self.folder / "drafts" / "Broker.md").write_text("Edited afterwards.\n", encoding="utf-8")
        self.assertEqual({d.name: d.state for d in self.desk.drafts("practice")}["Broker.md"], "changed")
        self.assertIn("Broker.md", self.desk.waiting("practice").drafts)

    def test_what_waits_is_the_drafts_to_decide_and_the_explanations_to_confirm(self):
        self.cite([ENTRY])
        waiting = self.desk.waiting("practice")
        self.assertIsInstance(waiting, Waiting)
        self.assertEqual(waiting.drafts, ("ATI.md", "Broker.md", "Execution desk.md", "Forecasting support.md", "Platform Support.md"))
        self.assertEqual(waiting.explanations, ("5:BorrowRunner_UBS",))
        explanation, = self.desk.explanations("practice")
        self.assertIsInstance(explanation, Explanation)
        self.assertEqual((explanation.item_id, explanation.engine_state, explanation.state),
                         ("5:BorrowRunner_UBS", "missing_evidence", "waiting"))
        gate.record_confirmation(self.folder, "5:BorrowRunner_UBS", "Ana Silva")
        self.assertEqual(self.desk.waiting("practice").explanations, ())
        self.assertEqual(self.desk.explanations("practice")[0].state, "confirmed")

    def test_it_agrees_with_what_the_app_and_review_count(self):
        self.cite([ENTRY])
        waiting = self.desk.waiting("practice")
        self.assertEqual(reading.waiting_counts(self.root, "practice"),
                         {"drafts": len(waiting.drafts), "to_confirm": len(waiting.explanations)})


class TheScoreTheScheduleAndTheAgent(Practice):
    def test_there_is_no_scorecard_until_a_person_scores_the_day(self):
        self.assertIsNone(self.desk.scorecard("practice"))
        (self.folder / "scorecard.md").write_text("# Scorecard\nEngine findings 4/5\nAgent owners 5 / 5\n- not a score 1/2\n", encoding="utf-8")
        card = self.desk.scorecard("practice")
        self.assertIsInstance(card, Scorecard)
        self.assertEqual(card.lines, (ScoreLine("Engine findings", 4, 5), ScoreLine("Agent owners", 5, 5)))
        self.assertIn("# Scorecard", card.text)

    def test_with_no_schedule_set_nothing_runs_by_itself_and_the_example_is_not_a_next_run(self):
        self.assertEqual(self.desk.next_runs(MONDAY_EIGHT), [])
        self.assertEqual(self.desk.morning("practice", MONDAY_EIGHT).next_runs, ())
        code, out = support.run_cli("export", "practice", "--root", str(self.root))
        self.assertIn("Next runs\n  None.", out)

    def test_the_next_five_runs_are_the_schedules_with_the_time_in_its_zone(self):
        self.set_the_schedule()
        runs = self.desk.next_runs(MONDAY_EIGHT)
        self.assertEqual(len(runs), 5)
        self.assertIsInstance(runs[0], NextRun)
        self.assertEqual((runs[0].job, runs[0].at), ("New York", "2026-11-30T13:30:00Z"))
        self.assertEqual([r.job for r in runs], ["New York", "London", "New York", "London", "New York"])
        self.assertIn("13:30", runs[0].local)

    def test_a_schedule_that_cannot_be_used_raises_with_plain_sentences_and_the_morning_notes_it(self):
        (self.root / "config" / "schedule.json").write_text('{"jobs": []}', encoding="utf-8")
        with self.assertRaises(schedule.ConfigError):
            self.desk.next_runs(MONDAY_EIGHT)
        morning = self.desk.morning("practice", MONDAY_EIGHT)
        self.assertEqual(morning.next_runs, ())
        self.assertTrue(any("The schedule cannot be used" in note for note in morning.notes), morning.notes)

    def test_the_runs_of_the_agent_through_the_sdk_come_with_their_turns_and_cost(self):
        agent_record.write_record(self.root, {"day": "practice", "mode": "run", "runtime": "sdk", "started_at": "2026-11-30T07:00:00Z",
                                           "finished_at": "2026-11-30T07:08:24Z", "outcome": "done", "duration_s": 504.0,
                                           "turns": 31, "cost_usd": 0.4321, "note": ""})
        agent_record.write_record(self.root, {"day": "lab_day", "mode": "run", "outcome": "done"})
        run, = self.desk.agent_runs("practice")
        self.assertEqual(run, AgentRun("run", "2026-11-30T07:00:00Z", "2026-11-30T07:08:24Z", "done", 504.0, 31, 0.4321, "", "sdk"))


class TheWholeMorning(Practice):
    def test_it_is_all_there_in_one_frozen_value(self):
        self.cite([ENTRY])
        self.set_the_schedule()
        morning = self.desk.morning("practice", MONDAY_EIGHT)
        self.assertIsInstance(morning, Morning)
        self.assertEqual((morning.day, morning.has_run, morning.trading_date), ("practice", True, "2026-11-04"))
        self.assertRegex(morning.run_id, r"^practice-")
        self.assertEqual(len(morning.markets), len(self.desk.markets("practice")))
        self.assertEqual(sum(morning.item_counts.values()), len(morning.items))
        self.assertEqual(len(morning.findings), 20)   # the saved run: one finding for each broker with no verdict
        self.assertEqual(len(morning.drafts), 5)
        self.assertEqual(morning.waiting, self.desk.waiting("practice"))
        self.assertEqual(len(morning.next_runs), 5)
        with self.assertRaises(FrozenInstanceError):
            morning.day = "other"

    def test_it_turns_into_json_a_tool_can_read(self):
        morning = self.desk.morning("practice", MONDAY_EIGHT)
        document = json.loads(json.dumps(asdict(morning)))
        self.assertEqual(set(document), {"day", "has_run", "run_id", "phase", "trading_date", "markets", "items", "item_counts",
                                         "findings", "drafts", "explanations", "waiting", "scorecard", "next_runs",
                                         "agent_runs", "notes"})
        self.assertEqual(document["waiting"]["drafts"][0], "ATI.md")
        self.assertEqual(document["findings"][0]["facts"][0]["sources"][0], {"file": "alerts_check.csv", "line": 6})

    def test_it_changes_nothing_on_disk(self):
        self.cite([ENTRY])
        before = self.snapshot()
        desk = Desk(self.root)
        desk.morning("practice", MONDAY_EIGHT)
        desk.morning("no_such_day")
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.root / "runs" / "agent.log.jsonl").exists())

    def test_it_has_no_way_to_write_decide_or_run_anything(self):
        source = (support.REPO_ROOT / "premarket" / "sdk.py").read_text(encoding="utf-8")
        body = source.split('"""', 2)[2]      # the code, not the words about it
        for word in ("open(", ".write", "mkdir", "unlink", "rename", "subprocess", "record_decision",
                     "record_confirmation", "change_setting", "atomic"):
            self.assertNotIn(word, body, word)
        public = [name for name in dir(Desk) if not name.startswith("_")]
        self.assertEqual(sorted(public), ["agent_runs", "drafts", "explanations", "findings", "folder", "items", "items_by_status",
                                          "markets", "morning", "next_runs", "scorecard", "waiting"])

    def test_a_day_without_a_run_says_so_in_the_morning(self):
        morning = self.desk.morning("lab_day", MONDAY_EIGHT)
        self.assertEqual((morning.has_run, morning.markets, morning.findings, morning.waiting), (False, (), (), Waiting((), ())))
        self.assertEqual(render(morning)[0], "There is no run of lab_day yet (runs/lab_day is not there). Start with: %s morning lab_day"
                         % PM)


class TheExportCommand(Practice):
    def export(self, *words):
        return support.run_cli("export", *words, "--root", str(self.root))

    def test_it_prints_the_morning_in_plain_lines(self):
        self.cite([ENTRY])
        code, out = self.export("practice")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertEqual(lines[0], "The morning of practice. This only reads: it changes nothing.")
        for words in ("Markets", "XLON", "15 min to open", "Findings", "F-T3", "Drafts", "Broker.md", "waiting (gate closed)",
                      "Waiting for a person: 5 drafts to decide and 1 explanation to confirm.", "Next runs"):
            self.assertIn(words, out)
        self.assertNotIn(str(self.root), out)

    def test_the_last_run_of_the_agent_through_the_sdk_is_one_line_with_the_estimated_cost(self):
        agent_record.write_record(self.root, {"day": "practice", "mode": "run", "runtime": "sdk", "started_at": "2026-11-30T07:00:00Z",
                                           "finished_at": "2026-11-30T07:08:24Z", "outcome": "done", "duration_s": 504.0,
                                           "turns": 31, "cost_usd": 0.4321, "models": ["claude-opus-5-5", "claude-sonnet-5-5"],
                                           "claude_code_version": "2.1.290"})
        self.assertIn("The agent, last run (sdk): done in 8 min 24 s, 31 turns, cost $0.43 (an estimate), by claude-opus-5-5, "
                      "claude-sonnet-5-5 on Claude Code 2.1.290.", self.export("practice")[1])
        agent_record.write_record(self.root, {"day": "practice", "outcome": "failed", "duration_s": 3.0})
        self.assertIn("last run: failed in 3 s, 0 turns, cost not known.", self.export("practice")[1])

    def test_with_json_it_prints_one_document_the_sdk_would_give(self):
        self.set_the_schedule()
        code, out = self.export("practice", "--json")
        self.assertEqual(code, 0, out)
        document = json.loads(out)
        expected = json.loads(json.dumps(asdict(self.desk.morning("practice", datetime.now(timezone.utc)))))
        self.assertEqual({k: v for k, v in document.items() if k != "next_runs"}, {k: v for k, v in expected.items() if k != "next_runs"})
        self.assertEqual(len(document["next_runs"]), 5)

    def test_a_day_with_no_run_is_a_clear_answer_and_a_bad_name_is_refused(self):
        code, out = self.export("lab_day")
        self.assertEqual(code, 0)
        self.assertIn("There is no run of lab_day yet", out)
        self.assertFalse(json.loads(self.export("lab_day", "--json")[1])["has_run"])
        code, out = self.export("../etc")
        self.assertEqual(code, 2)
        self.assertIn("A day is a name like practice", out)

    def test_it_changes_nothing_on_disk(self):
        before = self.snapshot()
        self.export("practice")
        self.export("practice", "--json")
        self.assertEqual(self.snapshot(), before)

    def test_the_shortcut_builds_the_real_command(self):
        self.assertEqual(shortcuts.plan_for("export", ["practice"]).shown(), ["python3 -m premarket export practice"])
        self.assertEqual(shortcuts.plan_for("export", ["practice", "--json"]).shown(), ["python3 -m premarket export practice --json"])
        self.assertEqual(shortcuts.plan_for("export", []).shown(), ["python3 -m premarket export practice"])
        self.assertIn("export", dict(shortcuts.GROUPS)["Keep it alive"])
        self.assertIn("only reads", shortcuts.SHORTCUTS["export"].summary)
        self.assertIn("python3 -m premarket export practice", shortcuts.help_text("export"))

    def test_the_docs_list_it(self):
        text = (support.REPO_ROOT / "docs" / "short-commands.md").read_text(encoding="utf-8")
        self.assertIn("`./pm export [day] [--json]`", text)
        self.assertIn("--sdk", text)
        self.assertTrue((support.REPO_ROOT / "docs" / "sdk.md").is_file())


class TheDataSdkIsNotTheServer(unittest.TestCase):
    def test_importing_it_loads_none_of_the_apps_http_server(self):
        # A tool that reads the morning must not start an HTTP server's modules to do it. The readers both use are in
        # premarket/days/reading.py.
        code = ("import sys, premarket.sdk, premarket.cli.cli; "
                "found = sorted(name for name in sys.modules if name.startswith('premarket.practice')); "
                "assert not found, found")
        done = subprocess.run([sys.executable, "-c", code], cwd=str(support.REPO_ROOT), capture_output=True, text=True, timeout=120)
        self.assertEqual((done.returncode, done.stderr), (0, ""))


if __name__ == "__main__":
    unittest.main()
