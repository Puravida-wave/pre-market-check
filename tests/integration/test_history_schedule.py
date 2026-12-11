"""A scheduled job adds to the history when its steps end, whatever the outcome, and a history that cannot be updated never changes the job: its
outcome, its record and the exit code of `schedule now` stay what the steps made them. Time and the steps are injected and every root here is a
temporary one: nothing starts Claude Code or the engine, and nothing touches the repo's own history/."""
from __future__ import annotations

import argparse
import json
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import history_support as made_up
import support
from premarket.ledger import history
from premarket.schedule import schedule
from premarket.schedule.schedule import Scheduler, parse_config

NOW = datetime(2026, 11, 4, 7, 0, 0, tzinfo=timezone.utc)
NO_WAIT = lambda root, day: {"drafts": 0, "to_confirm": 0}   # noqa: E731
JOB = {"name": "London", "at": "07:00", "steps": ["run", "agent", "cite"]}
SETTINGS = {"day": "practice", "timezone": "UTC", "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "jobs": [JOB],
            "late_after_minutes": 20, "judge_after_cite": False}


class Steps:
    """The step runner: each step leaves a line in the desk log, as a real step leaves its records, and answers with a chosen exit code."""

    def __init__(self, root, codes=None, raises=None):
        self.root, self.codes, self.raises, self.moment = root, dict(codes or {}), dict(raises or {}), NOW

    def __call__(self, step, day, folder):
        line = {"ts": "2026-11-04T07:0%d:00Z" % len(self.codes), "source": "scheduler", "actor": "scheduler", "kind": step, "text": "step %s" % step}
        with open(str(self.root / "runs" / "desk.log.jsonl"), "a", encoding="utf-8") as stream:
            stream.write(json.dumps(line) + "\n")
        self.moment += timedelta(seconds=30)
        if step in self.raises:
            raise self.raises[step]
        return self.codes.get(step, 0)

    def clock(self):
        return self.moment


class WithAScheduler(made_up.MadeUpRepo):
    def setUp(self):
        super().setUp()
        (self.root / "runs").mkdir()
        self.config = parse_config(SETTINGS)
        self.steps = Steps(self.root)

    def scheduler(self, codes=None, raises=None):
        self.steps = Steps(self.root, codes, raises)
        return Scheduler(self.config, self.root, clock=self.steps.clock, sleep=lambda seconds: None, runner=self.steps, waiting=NO_WAIT)

    def run_job(self, **given):
        return support.capture(self.scheduler(**given).run_job, self.config.jobs[0], "now")

    def lines_in_the_history(self):
        return [body["kind"] for body in self.bodies_of("desk_log")]


class AJobAddsToTheHistory(WithAScheduler):
    def test_a_job_that_is_done_has_its_records_in_the_history(self):
        record, _, err = self.run_job()
        self.assertEqual(record["outcome"], "done")
        self.assertEqual(self.lines_in_the_history(), ["run", "agent", "cite"])
        self.assertEqual(err, "")
        self.assertEqual(history.verify(self.root).problems, ())

    def test_a_job_that_failed_has_what_its_steps_wrote_in_the_history_too(self):
        record, _, _ = self.run_job(codes={"agent": 1})
        self.assertEqual((record["outcome"], [step["exit_code"] for step in record["steps"]]), ("failed", [0, 1]))
        self.assertEqual(self.lines_in_the_history(), ["run", "agent"])

    def test_a_step_that_blows_up_fails_its_job_and_the_history_still_catches_up(self):
        record, _, _ = self.run_job(raises={"run": RuntimeError("the engine fell over")})
        self.assertEqual(record["outcome"], "failed")
        self.assertEqual(self.lines_in_the_history(), ["run"])

    def test_a_job_a_person_stopped_with_ctrl_c_is_still_in_the_history_before_the_stop_goes_on(self):
        scheduler = self.scheduler(raises={"agent": KeyboardInterrupt()})
        with self.assertRaises(KeyboardInterrupt):
            scheduler.run_job(self.config.jobs[0], "now")
        self.assertEqual(self.lines_in_the_history(), ["run", "agent"])

    def test_the_next_job_adds_only_what_is_new(self):
        self.run_job()
        record, _, _ = self.run_job()                                    # the same steps again: the same three lines said again, so three more
        self.assertEqual(record["outcome"], "done")
        self.assertEqual(self.lines_in_the_history().count("run"), 2)
        self.assertEqual(history.verify(self.root).rows, 6)


class AHistoryThatCannotBeUpdatedNeverChangesTheJob(WithAScheduler):
    def setUp(self):
        super().setUp()
        self.write("config/history.json", "{not json")

    def test_the_outcome_and_the_record_are_what_the_steps_made_them_and_one_line_is_said_on_stderr(self):
        record, out, err = self.run_job()
        self.assertEqual(record["outcome"], "done")
        self.assertEqual([step["exit_code"] for step in record["steps"]], [0, 0, 0])
        lines = err.splitlines()
        self.assertEqual(len(lines), 1, err)
        self.assertTrue(lines[0].startswith("The history was not updated: "), lines[0])
        self.assertIn('"London" done', out)

    def test_a_failed_job_stays_failed_with_its_own_exit_code(self):
        record, _, err = self.run_job(codes={"run": 3})
        self.assertEqual((record["outcome"], record["steps"][0]["exit_code"], len(err.splitlines())), ("failed", 3, 1))

    def test_a_sync_that_blows_up_is_one_line_too(self):
        self.write("config/history.json", json.dumps({"folder": "history"}))
        scheduler = self.scheduler()
        with mock.patch.object(history, "sync", side_effect=RuntimeError("boom")):
            record, _, err = support.capture(scheduler.run_job, self.config.jobs[0], "now")
        self.assertEqual(record["outcome"], "done")
        self.assertEqual(len(err.splitlines()), 1)
        self.assertIn("boom", err)

    def test_schedule_now_exits_with_the_jobs_own_code(self):
        self.write("config/schedule.json", json.dumps(SETTINGS))
        steps = Steps(self.root)
        parser = argparse.ArgumentParser(prog="python -m premarket")
        schedule.add_parser(parser.add_subparsers(dest="command"))
        args = parser.parse_args(["schedule", "now", "--root", str(self.root)])
        code, _, err = support.capture(schedule.command_schedule, args, runner=steps, clock=steps.clock, waiting=NO_WAIT)
        self.assertEqual(code, 0)
        self.assertEqual(len(err.splitlines()), 1)
        steps = Steps(self.root, codes={"run": 1})
        code, _, _ = support.capture(schedule.command_schedule, args, runner=steps, clock=steps.clock, waiting=NO_WAIT)
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
