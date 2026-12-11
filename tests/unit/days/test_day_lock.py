"""One piece of work on a day at a time (premarket/days/lock.py): the checks, the cite check, the recheck and a job of the scheduler
each hold the day's lock while they work, whoever started them, and what holds a day can be read by the apps.

The other work is a real process of its own that holds the lock, as a terminal's command or the scheduler would: the lock is the
operating system's, and it is between programs."""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from unittest import mock

import support
from premarket.cli import cli
from premarket.days import lock as day_lock
from premarket.launch import headless
from premarket.schedule.schedule import Scheduler, parse_config

HOLD = ("import sys\n"
        "from premarket.days import lock as day_lock\n"
        "held = day_lock.take(sys.argv[1], sys.argv[3:], sys.argv[2])\n"
        "print('held', flush=True)\n"
        "sys.stdin.read()\n")
SCHEDULER_JOB = 'the scheduler\'s job "Before the first open"'


def environment(**marks):
    """This process's environment for a program the test starts, with no mark of work but the ones given."""
    found = {name: value for name, value in os.environ.items() if name != day_lock.WORK_ENV}
    return dict(found, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(support.REPO_ROOT), **marks)


@contextlib.contextmanager
def held_elsewhere(runs, *days, what="python3 -m premarket run practice"):
    """Another program that holds these days until the `with` ends; answers its process."""
    process = subprocess.Popen([sys.executable, "-c", HOLD, str(runs), what, *days], cwd=str(support.REPO_ROOT), env=environment(),
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
    try:
        if process.stdout.readline().strip() != "held":
            raise AssertionError("the other program did not take the lock")
        yield process
    finally:
        process.stdin.close()
        process.wait(10)
        process.stdout.close()


def held_by_a_child(runs, day, work):
    """Run a program started with the mark `work` that takes the day: its exit code (0 when it took it or went on inside it)."""
    script = ("import sys\nfrom premarket.days import lock as day_lock\n"
              "try:\n    day_lock.take(sys.argv[1], [sys.argv[2]], 'a step').let_go()\n"
              "except day_lock.DayBusy:\n    sys.exit(3)\n")
    return subprocess.run([sys.executable, "-c", script, str(runs), day], cwd=str(support.REPO_ROOT),
                          env=environment(**{day_lock.WORK_ENV: work}), timeout=30).returncode


class TheLock(support.TempCase):
    def test_a_day_nothing_holds_has_no_holder_and_reading_it_makes_no_file(self):
        self.assertIsNone(day_lock.holder(self.runs, "practice"))
        self.assertFalse(self.runs.exists())

    def test_a_day_another_program_holds_names_that_program_until_it_ends(self):
        with held_elsewhere(self.runs, "practice") as other:
            found = day_lock.holder(self.runs, "practice")
            self.assertEqual((found["pid"], found["what"]), (other.pid, "python3 -m premarket run practice"))
            self.assertRegex(found["started_at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
            self.assertIsNone(day_lock.holder(self.runs, "sample_day"))
        self.assertIsNone(day_lock.holder(self.runs, "practice"))

    def test_a_program_that_dies_holding_a_day_leaves_no_lock_behind(self):
        with held_elsewhere(self.runs, "practice") as other:
            other.kill()
            other.wait(10)
            self.assertIsNone(day_lock.holder(self.runs, "practice"))
            day_lock.take(self.runs, ["practice"], "the checks").let_go()

    def test_a_day_another_program_holds_is_refused_with_what_holds_it_and_nothing_taken_is_kept(self):
        with held_elsewhere(self.runs, "sample_day") as other:
            with self.assertRaises(day_lock.DayBusy) as busy:
                day_lock.take(self.runs, ["sample_day", "practice"], "a recheck of two days")
            self.assertIsNone(day_lock.holder(self.runs, "practice"))
        self.assertEqual(str(busy.exception), "Something else is at work on sample_day: python3 -m premarket run practice (process %d, "
                                              "since %s). Nothing was run: wait for it to finish, then run this again."
                         % (other.pid, busy.exception.holder["started_at"]))
        self.assertNotIn(day_lock.WORK_ENV, os.environ)

    def test_what_a_holder_starts_goes_on_inside_its_lock_and_other_work_does_not(self):
        held = day_lock.take(self.runs, ["practice"], SCHEDULER_JOB)
        try:
            mark = os.environ[day_lock.WORK_ENV]
            self.assertEqual(held_by_a_child(self.runs, "practice", mark), 0)
            self.assertEqual(day_lock.holder(self.runs, "practice")["what"], SCHEDULER_JOB)    # the child took nothing from it
            self.assertEqual(held_by_a_child(self.runs, "practice", "work that is not its"), 3)
        finally:
            held.let_go()
        self.assertNotIn(day_lock.WORK_ENV, os.environ)
        self.assertIsNone(day_lock.holder(self.runs, "practice"))

    def test_a_name_that_is_not_a_days_name_keeps_its_lock_in_the_folder_of_locks(self):
        for name in ("../../config", "a/b", "", "inputs/.."):
            path = day_lock.lock_file(self.runs, name)
            self.assertEqual(path.parent, self.runs / ".locks")
            self.assertTrue(path.name.startswith("day-."))
        self.assertEqual(day_lock.lock_file(self.runs, "practice"), self.runs / ".locks" / "day-practice.lock")


class TheEngineHoldsTheDayItWorksOn(support.TempCase):
    def setUp(self):
        super().setUp()
        self.copy_scenario("best_case")
        self.copy_scenario("worst_case")

    def test_the_checks_are_not_run_on_a_day_other_work_holds(self):
        with held_elsewhere(self.runs, "best_case", what=SCHEDULER_JOB):
            code, said = self.cli("run", "best_case")
        self.assertEqual(code, 2)
        self.assertIn("Something else is at work on best_case: %s (process" % SCHEDULER_JOB, said)
        self.assertIn("Nothing was run", said)
        self.assertFalse((self.runs / "best_case" / "run.json").exists())

    def test_the_checks_hold_their_day_while_they_work_and_let_it_go_after(self):
        seen = []
        real = cli.execute

        def execute(*args, **kwargs):
            seen.append(day_lock.holder(self.runs, "best_case"))
            return real(*args, **kwargs)

        with mock.patch("premarket.cli.cli.execute", execute):
            code, _ = self.cli("run", "best_case")
        self.assertEqual(code, 0)
        self.assertEqual((seen[0]["pid"], seen[0]["what"]), (os.getpid(), "python3 -m premarket run best_case"))
        self.assertIsNone(day_lock.holder(self.runs, "best_case"))
        self.assertNotIn(day_lock.WORK_ENV, os.environ)

    def test_the_cite_check_is_not_run_on_a_day_other_work_holds(self):
        self.assertEqual(self.cli("run", "best_case")[0], 0)
        with held_elsewhere(self.runs, "best_case"):
            code, said = self.cli("cite", "best_case")
        self.assertEqual(code, 2)
        self.assertIn("Something else is at work on best_case", said)

    def test_a_recheck_of_two_days_is_not_run_when_either_day_is_held(self):
        for held in ("best_case", "worst_case"):
            with self.subTest(held=held), held_elsewhere(self.runs, held):
                code, said = self.cli("recheck", "best_case", "worst_case")
                self.assertEqual(code, 2)
                self.assertIn("Something else is at work on %s" % held, said)
                self.assertFalse((self.runs / "worst_case" / "changes_since_best_case.md").exists())

    def test_a_command_the_holders_own_work_started_goes_on_inside_its_lock(self):
        held = day_lock.take(self.runs, ["best_case"], SCHEDULER_JOB)
        try:
            code, _ = self.cli("run", "best_case")
            self.assertEqual(day_lock.holder(self.runs, "best_case")["what"], SCHEDULER_JOB)
        finally:
            held.let_go()
        self.assertEqual(code, 0)


class TheSchedulersJobHoldsItsDay(support.TempCase):
    def scheduler(self, runner, **options):
        settings = {"day": "practice", "timezone": "UTC", "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri"],
                    "jobs": [{"name": "Before the first open", "at": "06:00", "steps": ["run", "agent", "cite"]}],
                    "late_after_minutes": 20, "judge_after_cite": False}
        moment = datetime(2026, 11, 23, 6, 0, tzinfo=timezone.utc)
        return Scheduler(parse_config(settings), self.tmp, clock=lambda: moment, sleep=lambda seconds: None, runner=runner,
                         waiting=lambda root, day: {"drafts": 0, "to_confirm": 0}, **options)

    def log(self):
        return [json.loads(line) for line in (self.runs / "schedule.log.jsonl").read_text(encoding="utf-8").splitlines()]

    def test_the_day_is_held_from_the_first_step_to_the_last_and_each_step_carries_the_jobs_mark(self):
        seen = []

        def runner(step, day, root):
            seen.append((step, day_lock.holder(self.runs, day), os.environ.get(day_lock.WORK_ENV)))
            return 0

        scheduler = self.scheduler(runner)
        support.capture(scheduler.run_job, scheduler.config.jobs[0])
        self.assertEqual([step for step, _, _ in seen], ["run", "agent", "cite"])
        for step, found, mark in seen:
            self.assertEqual((found["what"], found["pid"], mark), (SCHEDULER_JOB, os.getpid(), found["work"]), step)
        self.assertIsNone(day_lock.holder(self.runs, "practice"))
        self.assertNotIn(day_lock.WORK_ENV, os.environ)

    def test_a_job_on_a_day_other_work_holds_runs_no_step_and_says_why(self):
        ran = []
        scheduler = self.scheduler(lambda step, day, root: ran.append(step) or 0, day_wait=0)
        with held_elsewhere(self.runs, "practice") as other:
            record, out, _ = support.capture(scheduler.run_job, scheduler.config.jobs[0])
        self.assertEqual(ran, [])
        self.assertEqual((record["outcome"], record["steps"]), ("failed", []))
        self.assertIn("Something else is at work on practice: python3 -m premarket run practice (process %d" % other.pid,
                      record["note"])
        self.assertEqual(self.log()[-1]["note"], record["note"])
        self.assertIn('"Before the first open" did not start: Something else is at work on practice', out)


class AnAppsCommandIsWorkOfItsOwn(unittest.TestCase):
    def test_a_command_an_app_starts_for_a_person_never_carries_the_mark_of_work_the_app_was_started_in(self):
        from premarket.launch.starting import engine_environment
        with mock.patch.dict(os.environ, {day_lock.WORK_ENV: "the work of a job"}):
            self.assertFalse(day_lock.WORK_ENV in engine_environment())     # the names alone: an environment is not printed


class ADayHeldIsADayAtWork(support.TempCase):
    def test_a_day_held_by_other_work_is_at_work_and_the_agents_own_reading_leaves_it_out(self):
        self.copy_scenario("best_case", "practice")
        with held_elsewhere(self.runs, "practice"):
            self.assertEqual(headless.days_at_work(self.tmp, ["sample_day", "practice"], runs=self.runs), ["practice"])
            self.assertEqual(headless.days_at_work(self.tmp, ["practice"], runs=self.runs, steps=False), [])
        self.assertEqual(headless.days_at_work(self.tmp, ["practice"], runs=self.runs), [])


if __name__ == "__main__":
    unittest.main()
