"""Adoption: whether the agent is used, and the handover note. All on temp folders."""
from __future__ import annotations

import hashlib
import json
import unittest
from datetime import date, datetime, timezone

import support
from premarket.skills import adoption

TODAY = date(2026, 11, 10)  # a Tuesday
FULL_CARD = {"name": "premarket-checks-agent", "purpose": "Run the checks.", "owner": "Ana Ruiz", "deputy_owner": "Bo Chen",
             "built_by": "Cy Lee", "used_means": "A person decides a draft every trading day.",
             "dormant_after_trading_days": 3,
             "job": {"replaces": "the 6am manual walk", "done_by_today": "two traders", "minutes_today": 40,
                     "target_minutes_after": 10, "runs_when": "60 minutes before each open",
                     "ready_by": "45 minutes before each open", "if_late": "alert the owner and the deputy",
                     "reader": "the senior trader", "delivered_to": "the desk's own tool",
                     "decision_it_feeds": "ready or not ready"},
             "next_actions": [{"what": "Ask Ops for live extracts", "owner": "Cy Lee", "by_date": "2026-12-01"}],
             "history": [{"event": "x"}]}


class AdoptionCase(support.TempCase):
    def setUp(self):
        super().setUp()
        self.root = self.tmp / "root"
        self.root.mkdir()

    def write(self, relative, content):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content, indent=2), encoding="utf-8")
        return path

    def run_record(self, scenario, when, run_id=None, history=False):
        run_id = run_id or "%s-%s" % (scenario, when.replace("-", "").replace(":", ""))
        folder = "runs/%s/history/%s" % (scenario, run_id) if history else "runs/%s" % scenario
        self.write(folder + "/run.json", {"run_id": run_id, "scenario": scenario, "started_at": when + "Z"})

    def decide(self, scenario, draft, decision, by, at, sha256=None):
        """Record a decision the way `approve` does: the sha256 is of the draft file as it is now.

        A draft that is not on disk yet is written first, so a decision always has a draft to match."""
        path = self.root / "runs" / scenario / "approvals.json"
        records = json.loads(path.read_text()) if path.exists() else []
        file = self.root / "runs" / scenario / "drafts" / draft
        if not file.is_file():
            self.draft(scenario, draft)
        records.append({"draft": draft, "sha256": sha256 or hashlib.sha256(file.read_bytes()).hexdigest(),
                        "decision": decision, "by": by, "at": at + "Z", "note": ""})
        self.write("runs/%s/approvals.json" % scenario, records)

    def draft(self, scenario, name, text="draft"):
        self.write("runs/%s/drafts/%s" % (scenario, name), text)

    def verdict(self, today=TODAY, **kwargs):
        return adoption.usage_facts(self.root, today=today, **kwargs)["verdict"]

    def cli(self, *argv):
        return support.run_cli(*argv, "--root", str(self.root))


class Usage(AdoptionCase):
    def test_never_used(self):
        self.assertEqual(self.verdict(), "never used: built, but no run on record")
        self.write("runs/sample_day/notes.txt", "a run folder with no run.json")
        self.assertEqual(self.verdict(), "never used: built, but no run on record")

    def test_run_but_not_used(self):
        self.run_record("worst_case", "2026-11-09T07:30:00")
        self.draft("worst_case", "Platform Support.md")
        self.assertEqual(self.verdict(), "run but not used: no draft has been decided by a person")

    def test_dormant(self):
        self.run_record("worst_case", "2026-11-02T07:30:00")  # a Monday
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-02T08:00:00")
        # Tuesday 3rd to Tuesday 10th: Tue Wed Thu Fri Mon Tue = 6 trading days without a run
        self.assertEqual(self.verdict(), "dormant: no run in the last 5 trading days")
        self.assertEqual(self.verdict(today=date(2026, 11, 9)),  # Tue to Mon = 5
                         "dormant: no run in the last 5 trading days")
        self.assertTrue(self.verdict(today=date(2026, 11, 6)).startswith("alive"))  # Tue to Fri = 4

    def test_the_dormant_limit_comes_from_the_card_and_counts_weekdays_only(self):
        self.write("agent.json", {"dormant_after_trading_days": 2})
        self.run_record("worst_case", "2026-11-06T07:30:00")  # a Friday
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-06T08:00:00")
        self.assertTrue(self.verdict(today=date(2026, 11, 8)).startswith("alive"))  # the weekend: no trading day passed
        self.assertTrue(self.verdict(today=date(2026, 11, 9)).startswith("alive"))  # Monday: 1
        self.assertEqual(self.verdict(today=date(2026, 11, 10)), "dormant: no run in the last 2 trading days")

    def test_alive(self):
        self.run_record("worst_case", "2026-11-09T07:30:00")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-09T08:15:00")
        self.assertEqual(self.verdict(), "alive: last run 2026-11-09, last decision 2026-11-09")

    def test_a_rejection_is_a_decision_too(self):
        self.run_record("worst_case", "2026-11-09T07:30:00")
        self.decide("worst_case", "ATI.md", "rejected", "Bo", "2026-11-09T08:15:00")
        self.assertTrue(self.verdict().startswith("alive"))

    def test_the_numbers(self):
        self.write("agent.json", {"job": {"minutes_today": 20}})
        self.run_record("worst_case", "2026-11-06T07:30:00", run_id="r1")
        self.run_record("worst_case", "2026-11-09T07:30:00", run_id="r2", history=True)
        self.run_record("best_case", "2026-11-09T09:00:00", run_id="r3")
        self.write("runs/worst_case/history/r2-copy/run.json", {"run_id": "r2", "scenario": "worst_case",
                                                                "started_at": "2026-11-09T07:30:00Z"})  # the same run twice
        self.write("runs/worst_case/findings.json", {"findings": [{}, {}, {}]})
        self.write("runs/best_case/findings.json", {"findings": [{}]})
        for name in ("Platform Support.md", "ATI.md", "Broker.md"):
            self.draft("worst_case", name)
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-09T08:00:00")
        self.decide("worst_case", "Broker.md", "approved", "Ana", "2026-11-09T08:05:00")
        self.decide("worst_case", "Broker.md", "rejected", "Bo", "2026-11-09T08:20:00")  # the later decision stands
        facts = adoption.usage_facts(self.root, today=TODAY)
        self.assertEqual(facts["runs"], 3)
        self.assertEqual((facts["first"].date().isoformat(), facts["last"].date().isoformat()), ("2026-11-06", "2026-11-09"))
        self.assertEqual((facts["days_with_runs"], facts["span_days"]), (2, 4))
        self.assertEqual(facts["scenarios"], ["best_case", "worst_case"])
        self.assertEqual((facts["findings"], facts["drafts_written"]), (4, 3))
        self.assertEqual((len(facts["decided"]), facts["approved"], facts["rejected"]), (2, 1, 1))
        self.assertEqual(facts["by"], ["Ana", "Bo"])
        self.assertEqual(facts["waiting"], 1)
        text = adoption.render_usage(facts)
        self.assertIn("- Runs recorded: 3 (first 2026-11-06, last 2026-11-09)", text)
        self.assertIn("- Runs per day: 0.8 (on 2 of 4 days)", text)
        self.assertIn("- Drafts decided by a person: 2 (1 approved, 1 rejected; by Ana, Bo)", text)
        self.assertIn("- Drafts still waiting: 1", text)
        self.assertIn("at most about 20 minutes: 1 day with a run and a decision x 20 minutes from the job card (an upper bound, not measured)", text)

    def test_minutes_handed_back_is_unknown_without_minutes_on_the_card(self):
        self.run_record("worst_case", "2026-11-09T07:30:00")
        for card in ({}, {"job": {"minutes_today": ""}}, {"job": {"minutes_today": 0}}, {"job": {"minutes_today": "n/a"}}):
            self.write("agent.json", card)
            text = adoption.render_usage(adoption.usage_facts(self.root, today=TODAY))
            self.assertIn("Estimated minutes handed back: unknown", text, card)

    def test_days_limits_what_is_counted(self):
        self.run_record("worst_case", "2026-10-01T07:30:00", run_id="old")
        self.run_record("best_case", "2026-11-09T07:30:00", run_id="new")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-10-01T08:00:00")
        facts = adoption.usage_facts(self.root, today=TODAY, days=7)
        self.assertEqual((facts["runs"], facts["scenarios"], len(facts["decided"])), (1, ["best_case"], 0))
        self.assertEqual(facts["verdict"], "run but not used: no draft has been decided by a person")
        self.assertEqual(adoption.usage_facts(self.root, today=TODAY)["runs"], 2)

    def test_the_command_prints_writes_runs_usage_md_and_exits_zero(self):
        now = datetime.now(timezone.utc).replace(microsecond=0)
        self.run_record("worst_case", now.strftime("%Y-%m-%dT%H:%M:%S"))
        self.decide("worst_case", "ATI.md", "approved", "Ana", now.strftime("%Y-%m-%dT%H:%M:%S"))
        code, text = self.cli("usage")
        self.assertEqual(code, 0)
        written = (self.root / "runs" / "usage.md").read_text()
        self.assertIn(written, text)
        self.assertIn("**Verdict: alive: last run %s, last decision %s**" % (now.date(), now.date()), written)
        self.assertIn("Written: %s" % (self.root / "runs" / "usage.md"), text)

    def test_the_command_with_nothing_on_record(self):
        code, text = self.cli("usage", "--days", "7")
        self.assertEqual(code, 0)
        self.assertIn("never used: built, but no run on record", (self.root / "runs" / "usage.md").read_text())
        self.assertIn("the last 7 days", text)

    def test_a_broken_run_record_is_skipped(self):
        self.write("runs/a/run.json", "{nope")
        self.write("runs/b/run.json", "[]")
        self.write("runs/c/approvals.json", "{nope")
        self.assertEqual(self.verdict(), "never used: built, but no run on record")


class UsageDays(AdoptionCase):
    """A and B: which days count as used."""

    def facts(self, **kwargs):
        return adoption.usage_facts(self.root, today=TODAY, **kwargs)

    def test_every_decision_counts_toward_days_used_not_only_the_latest_per_draft(self):
        self.write("agent.json", {"job": {"minutes_today": 20}})
        for day in ("02", "03", "04", "05", "06"):  # Monday to Friday: Broker.md is decided each morning
            self.run_record("worst_case", "2026-11-%sT07:30:00" % day, history=True)  # a run folder per morning
            self.decide("worst_case", "Broker.md", "approved", "Ana", "2026-11-%sT08:00:00" % day)
        facts = self.facts()
        self.assertEqual(facts["days_used"], 5)
        # the per-draft counts still use the latest decision only
        self.assertEqual((len(facts["decided"]), facts["approved"], facts["rejected"], facts["waiting"]), (1, 1, 0, 0))
        self.assertIn("at most about 100 minutes: 5 days with a run and a decision x 20 minutes",
                      adoption.render_usage(facts))

    def test_a_decision_after_midnight_belongs_to_the_run_before_it(self):
        self.write("agent.json", {"job": {"minutes_today": 20}})
        self.run_record("worst_case", "2026-11-05T23:00:00")  # the Tokyo pre-open slot
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-06T00:10:00")
        facts = self.facts()
        self.assertEqual((facts["days_with_runs"], facts["days_used"]), (1, 1))
        self.assertIn("1 day with a run and a decision x 20 minutes", adoption.render_usage(facts))

    def test_a_decision_with_no_earlier_run_counts_for_nothing(self):
        self.run_record("worst_case", "2026-11-05T07:30:00")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-05T06:00:00")  # before the run
        self.assertEqual(self.facts()["days_used"], 0)
        self.write("runs/other/approvals.json", [])  # an empty file changes nothing
        self.assertEqual(self.facts()["days_used"], 0)

    def test_a_decision_at_the_very_second_of_a_run_follows_that_run(self):
        self.run_record("worst_case", "2026-11-05T07:30:00")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-05T07:30:00")
        self.assertEqual(self.facts()["days_used"], 1)

    def test_a_decision_follows_the_latest_run_before_it_and_two_decisions_make_one_day(self):
        self.run_record("worst_case", "2026-11-03T07:30:00")  # a Tuesday: the latest run before the decisions
        self.run_record("worst_case", "2026-11-09T07:30:00", run_id="later", history=True)  # after them: gets nothing
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-05T08:00:00")
        self.decide("worst_case", "Broker.md", "approved", "Ana", "2026-11-05T08:30:00")
        facts = self.facts()
        self.assertEqual((facts["days_with_runs"], facts["days_used"]), (2, 1))

    def test_times_with_an_offset_are_read_as_utc(self):
        self.run_record("worst_case", "2026-11-05T23:00:00")
        self.write("runs/worst_case/drafts/ATI.md", "draft")
        sha = hashlib.sha256(b"draft").hexdigest()
        self.write("runs/worst_case/approvals.json", [{"draft": "ATI.md", "sha256": sha, "decision": "approved",
                                                       "by": "Ana", "at": "2026-11-06T09:10:00+09:00", "note": ""}])
        self.assertEqual(self.facts()["days_used"], 1)  # 09:10 in Tokyo is 00:10Z
        self.assertEqual(adoption.parse_time("2026-11-06T08:00:00+09:00"),
                         datetime(2026, 11, 5, 23, 0, tzinfo=timezone.utc))


class UsageStandsOnTheDraft(AdoptionCase):
    """C: a decision counts only while the draft is the text that was decided."""
    LINE = "- Approvals that no longer match the draft: 1 (the text changed after it was decided)"

    def setUp(self):
        super().setUp()
        self.run_record("worst_case", "2026-11-09T07:30:00")
        self.draft("worst_case", "ATI.md", "version one")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-09T08:00:00")

    def facts(self):
        return adoption.usage_facts(self.root, today=TODAY)

    def test_an_unchanged_draft_stays_decided_and_the_note_says_nothing_extra(self):
        facts = self.facts()
        self.assertEqual((len(facts["decided"]), facts["approved"], facts["waiting"], facts["changed"]), (1, 1, 0, 0))
        self.assertTrue(facts["verdict"].startswith("alive"))
        self.assertNotIn("no longer match", adoption.render_usage(facts))

    def test_a_draft_rewritten_after_it_was_approved_is_waiting_again(self):
        self.draft("worst_case", "ATI.md", "version two")
        facts = self.facts()
        self.assertEqual((len(facts["decided"]), facts["approved"], facts["waiting"], facts["changed"]), (0, 0, 1, 1))
        self.assertEqual(facts["verdict"], "run but not used: no draft has been decided by a person")
        text = adoption.render_usage(facts)
        self.assertIn(self.LINE, text)
        self.assertIn("- Drafts decided by a person: 0 (0 approved, 0 rejected; by nobody)", text)
        self.assertIn("- Drafts still waiting: 1", text)
        self.assertEqual(facts["days_used"], 1)  # history is history

    def test_one_changed_byte_is_enough(self):
        self.draft("worst_case", "ATI.md", "version one\n")
        self.assertEqual((self.facts()["changed"], self.facts()["waiting"]), (1, 1))

    def test_a_new_decision_on_the_new_text_counts_again(self):
        self.draft("worst_case", "ATI.md", "version two")
        self.decide("worst_case", "ATI.md", "rejected", "Bo", "2026-11-09T09:00:00")
        facts = self.facts()
        self.assertEqual((len(facts["decided"]), facts["rejected"], facts["waiting"], facts["changed"]), (1, 1, 0, 0))

    def test_only_the_latest_decision_is_judged_so_an_older_match_does_not_rescue_it(self):
        self.draft("worst_case", "ATI.md", "version two")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-09T09:00:00")  # sha of version two
        self.draft("worst_case", "ATI.md", "version one")  # back to the text of the first decision
        facts = self.facts()
        self.assertEqual((len(facts["decided"]), facts["waiting"], facts["changed"]), (0, 1, 1))

    def test_a_decision_with_no_sha256_does_not_count(self):
        self.write("runs/worst_case/approvals.json", [{"draft": "ATI.md", "decision": "approved", "by": "Ana",
                                                       "at": "2026-11-09T08:00:00Z", "note": ""}])
        facts = self.facts()
        self.assertEqual((len(facts["decided"]), facts["waiting"], facts["changed"]), (0, 1, 1))

    def test_the_draft_name_may_be_written_with_or_without_md(self):
        self.write("runs/worst_case/approvals.json", [{"draft": "ATI", "sha256": hashlib.sha256(b"version one").hexdigest(),
                                                       "decision": "approved", "by": "Ana", "at": "2026-11-09T08:00:00Z"}])
        self.assertEqual((len(self.facts()["decided"]), self.facts()["waiting"]), (1, 0))

    def test_a_decision_for_a_draft_that_no_longer_exists_is_not_waiting(self):
        (self.root / "runs" / "worst_case" / "drafts" / "ATI.md").unlink()
        facts = self.facts()
        self.assertEqual((len(facts["decided"]), facts["waiting"], facts["drafts_written"]), (0, 0, 0))
        self.assertNotIn("no longer match", adoption.render_usage(facts))  # the text did not change: it is gone
        self.assertEqual(facts["days_used"], 1)

    def test_the_usage_command_writes_the_line(self):
        self.draft("worst_case", "ATI.md", "version two")
        code, text = self.cli("usage")
        self.assertEqual(code, 0)
        self.assertIn(self.LINE, (self.root / "runs" / "usage.md").read_text())
        self.assertIn(self.LINE, text)


class UsageVerdict(AdoptionCase):
    """D: the verdict follows the last run and the last decision, and a window that is empty is not never used."""

    def test_dormant_when_the_last_decision_is_old_even_if_a_run_happened_today(self):
        self.run_record("worst_case", "2026-11-10T07:30:00")  # today, a Tuesday
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-02T08:00:00")  # 6 trading days ago
        self.assertEqual(self.verdict(), "dormant: no draft decided by a person in the last 5 trading days")

    def test_the_decision_limit_is_the_same_count_as_the_run_limit(self):
        self.run_record("worst_case", "2026-11-10T07:30:00")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-03T08:00:00")  # Tue to Tue: 5
        self.assertTrue(self.verdict().startswith("dormant: no draft decided"))
        self.run_record("worst_case", "2026-11-10T07:30:00", run_id="again")
        self.decide("worst_case", "Broker.md", "approved", "Ana", "2026-11-04T08:00:00")  # Wed to Tue: 4
        self.assertTrue(self.verdict().startswith("alive"))

    def test_the_decision_limit_comes_from_the_card_and_skips_the_weekend(self):
        self.write("agent.json", {"dormant_after_trading_days": 2})
        self.run_record("worst_case", "2026-11-10T07:30:00")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-06T08:00:00")  # Fri to Tue: Mon, Tue = 2
        self.assertEqual(self.verdict(), "dormant: no draft decided by a person in the last 2 trading days")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-09T08:00:00")  # Mon to Tue: 1
        self.assertTrue(self.verdict().startswith("alive"))

    def test_a_stale_run_is_still_reported_before_a_stale_decision(self):
        self.run_record("worst_case", "2026-11-02T07:30:00")
        self.decide("worst_case", "ATI.md", "approved", "Ana", "2026-11-02T08:00:00")
        self.assertEqual(self.verdict(), "dormant: no run in the last 5 trading days")

    def test_a_window_with_no_run_in_it_is_dormant_not_never_used(self):
        self.run_record("worst_case", "2026-10-01T07:30:00")
        self.assertEqual(self.verdict(days=7), "dormant: no run in the last 7 days")
        self.assertEqual(self.verdict(), "run but not used: no draft has been decided by a person")  # all time
        self.assertEqual(self.verdict(days=60), "run but not used: no draft has been decided by a person")

    def test_a_window_with_nothing_on_record_is_still_never_used(self):
        self.assertEqual(self.verdict(days=7), "never used: built, but no run on record")
        self.write("runs/sample_day/notes.txt", "a run folder with no run.json")
        self.assertEqual(self.verdict(days=7), "never used: built, but no run on record")

    def test_the_command_says_it_too(self):
        self.run_record("worst_case", "2026-10-01T07:30:00")
        code, text = self.cli("usage", "--days", "7")
        self.assertEqual(code, 0)
        self.assertIn("**Verdict: dormant: no run in the last 7 days**", (self.root / "runs" / "usage.md").read_text())
        self.assertIn("the last 7 days", text)


class Handover(AdoptionCase):
    def make_repo(self, with_production=False):
        self.write("agent.json", FULL_CARD)
        steps = [{"n": 1, "name": "Trigger", "who": "code", "production": "A scheduler entry per market."},
                 {"n": 2, "name": "Context", "who": "code"},
                 {"n": 12, "name": "Wait for approval", "who": "person", "production": ""}]
        if not with_production:
            steps[0].pop("production")
        self.write("workflow.json", {"steps": steps})
        self.write("config/thresholds.json", {
            "_readme": "PLACEHOLDER numbers for the workshop.",
            "close_price": {"tolerance_bps": 5, "missing_sentinels": [-1, 0], "_source": "placeholder. SOP step 1."},
            "tyburn": {"max_age_seconds": 600, "_source": "from the check implementation."},
            "ric_suffix_to_exchange": {"L": "XLON"}})
        self.write("config/routing.json", {"_readme": "Recheck minutes are placeholders.", "routes": {}})
        self.write("config/dependencies.json", {"_readme": "What depends on what.", "edges": []})

    def handover(self):
        code, text = self.cli("handover")
        self.assertEqual(code, 0)
        self.assertEqual(text.strip(), "Handover note written: %s" % (self.root / "runs" / "handover.md"))
        return (self.root / "runs" / "handover.md").read_text()

    def test_to_fill_appears_where_a_step_has_no_production_string(self):
        self.make_repo()
        note = self.handover()
        self.assertIn("| 1 Trigger | code | TO FILL |", note)
        self.assertIn("| 2 Context | code | TO FILL |", note)
        self.assertIn("| 12 Wait for approval | person | TO FILL |", note)  # an empty string is also missing

    def test_a_production_string_is_shown(self):
        self.make_repo(with_production=True)
        self.assertIn("| 1 Trigger | code | A scheduler entry per market. |", self.handover())

    def test_every_placeholder_is_listed_with_its_file_and_key(self):
        self.make_repo()
        note = self.handover()
        self.assertIn("| config/thresholds.json | _readme (the whole file) | says placeholder |", note)
        self.assertIn("| config/thresholds.json | close_price.tolerance_bps | 5 |", note)
        self.assertIn("| config/thresholds.json | close_price.missing_sentinels | [-1, 0] |", note)
        self.assertIn("| config/routing.json | _readme (the whole file) | says placeholder |", note)
        self.assertNotIn("tyburn.max_age_seconds", note)  # its source is not a placeholder
        self.assertNotIn("ric_suffix_to_exchange", note)
        self.assertNotIn("dependencies.json", note)  # its readme says nothing about placeholders

    def test_the_job_the_people_the_usage_and_the_next_actions(self):
        self.make_repo()
        self.run_record("worst_case", "2026-11-09T07:30:00")
        note = self.handover()
        for expected in ("the 6am manual walk", "Ana Ruiz", "Bo Chen", "Cy Lee", "60 minutes before each open",
                         "ready or not ready", "run but not used: no draft has been decided by a person",
                         "| Ask Ops for live extracts | Cy Lee | 2026-12-01 |", "Runs recorded: 1"):
            self.assertIn(expected, note)

    def test_the_latest_scorecard_lines_per_scenario(self):
        self.make_repo()
        self.write("runs/worst_case/scorecard.md", "Scorecard: worst_case\n\nEngine check states   18/18\n"
                   "Engine item states    105/105\n\nFindings covered      6/9\nStates right          5/9\n"
                   "  - expected finding #3: owner differs\nWritten: x\n")
        self.write("runs/best_case/scorecard.md", "Scorecard: best_case\nEngine check states   18/18\n")
        note = self.handover()
        self.assertIn("**worst_case**", note)
        self.assertIn("- Engine check states   18/18", note)
        self.assertIn("- Findings covered      6/9", note)
        self.assertIn("**best_case**", note)
        self.assertNotIn("owner differs", note)
        self.assertNotIn("Written: x", note)

    def test_the_unseen_days_scores_are_not_copied_into_the_note_the_agent_may_read(self):
        # The agent reads runs/handover.md. The scores of held_out stay unseen: the hook refuses its scorecard, so the note must not carry it.
        self.make_repo()
        for day, items in (("held_out", "92/92"), ("worst_case", "105/105")):
            self.write("runs/%s/scorecard.md" % day, "Scorecard: %s\n\nEngine check states   18/18\nEngine item states    %s\n"
                       "Findings covered      6/9\n" % (day, items))
        note = self.handover()
        self.assertIn("**worst_case**", note)
        self.assertIn("105/105", note)
        self.assertNotIn("held_out", note)
        self.assertNotIn("92/92", note)
        self.assertNotIn("held_out", adoption.scorecards(self.root / "runs"))
        on_disk = (self.root / "runs" / "handover.md").read_text(encoding="utf-8")
        self.assertNotIn("held_out", on_disk)

    def test_a_scorecard_line_without_a_score_is_not_shown_as_one(self):
        self.make_repo()
        self.write("runs/lab_day/scorecard.md", "Scorecard: lab_day\n\n"
                   "Engine: no golden file /Users/someone/repo/evals/golden/lab_day.engine.json\n\n"
                   "Agent: not scored (needs evals/golden/lab_day.agent.json and runs/lab_day/findings.json)\n")
        self.write("runs/old/scorecard.md", "Scorecard: old\n\nEngine: no golden file evals/2026/11/old.engine.json\n")
        self.write("runs/worst_case/scorecard.md", "Scorecard: worst_case\n\nEngine check states   18/18\n"
                   "Engine: re-run done on evals/golden/x.json\nFindings covered      6/9\n")
        note = self.handover()
        self.assertNotIn("no golden file", note)
        self.assertNotIn("/Users/someone", note)
        self.assertEqual(note.count("- (no scored lines)"), 2)  # lab_day and old have no score to show
        self.assertIn("- Engine check states   18/18", note)
        self.assertIn("- Findings covered      6/9", note)
        self.assertNotIn("re-run done", note)
        self.assertEqual(adoption.scorecards(self.root / "runs")["lab_day"], [])

    def test_an_empty_repo_still_gives_a_note_with_every_gap_marked(self):
        note = self.handover()
        self.assertIn("agent.json not found", note)
        self.assertIn("(not filled in yet)", note)
        self.assertIn("None found.", note)
        self.assertIn("No scorecard on record.", note)
        self.assertIn("None recorded.", note)
        self.assertIn("never used", note)
        self.assertNotIn("Build-along", note)

    def test_the_note_lists_what_engineering_must_add_to_each_step_and_counts_no_parts(self):
        repo = support.copy_repo(self.tmp / "repo")
        note = adoption.render_handover(repo)
        self.assertNotRegex(note, r"Build-along|of 16|parts? built|Built here")
        self.assertNotIn("The 13 steps", note)
        self.assertIn("## What Engineering must add, step by step", note)
        self.assertIn("| Step | Who | What Engineering must add |", note)
        steps = json.loads((support.REPO_ROOT / "workflow.json").read_text())["steps"]
        for step in steps:
            self.assertIn("| %s %s | %s | %s |" % (step["n"], step["name"], step["who"], step["production"]), note)
        self.assertNotIn("| yes |", note)
        self.assertNotIn("| TO FILL |", note)                                # every step says what it needs

    def test_every_step_of_the_real_workflow_has_a_production_string(self):
        for step in json.loads((support.REPO_ROOT / "workflow.json").read_text())["steps"]:
            self.assertTrue(str(step.get("production") or "").strip(), step["n"])


if __name__ == "__main__":
    unittest.main()
