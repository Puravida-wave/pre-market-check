"""The local scheduler: the settings, the next run times, the missed rule, the lock, the log and the commands.

Time and the steps are injected: no test sleeps, and none starts Claude Code or the engine."""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

import support
from support import capture
from premarket.launch import commands
from premarket.schedule import schedule
from premarket.schedule.schedule import ConfigError, Lock, LockHeld, Scheduler, parse_config
from premarket.core.textutil import PM

UTC = timezone.utc
EXAMPLE = support.REPO_ROOT / "config" / "schedule.example.json"
ISO_Z = re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
NO_WAIT = lambda root, day: {"drafts": 0, "to_confirm": 0}   # noqa: E731


def at(day, hour=0, minute=0, second=0, month=11):
    """A UTC time in November 2026. 20 Nov is a Friday, 23 Nov a Monday."""
    return datetime(2026, month, day, hour, minute, second, tzinfo=UTC)


def settings(**changes):
    data = {"day": "practice", "timezone": "UTC", "weekdays": ["Mon", "Tue", "Wed", "Thu", "Fri"],
            "jobs": [{"name": "Before the first open", "at": "06:00", "steps": ["run", "agent", "cite"]},
                     {"name": "Recheck", "at": "07:30", "steps": ["recheck"]}],
            "late_after_minutes": 20, "judge_after_cite": False}
    data.update(changes)
    return data


def config(**changes):
    return parse_config(settings(**changes))


def problems_of(**changes):
    with contextlib.suppress(ConfigError):
        parse_config(settings(**changes))
        return []
    try:
        parse_config(settings(**changes))
    except ConfigError as problem:
        return problem.problems


def zone_or_skip(testcase, name):
    try:
        schedule.load_zone(name)
    except ValueError:
        testcase.skipTest("this computer has no time zone data for %s" % name)


class Clock:
    """Time that only moves when something sleeps or a step takes time."""

    def __init__(self, start):
        self.moment = start
        self.sleeps = []

    def now(self):
        return self.moment

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.moment += timedelta(seconds=seconds)

    def sleep_jumping_to(self, target):
        """A sleep that wakes at `target` the first time (a machine that slept), and sleeps normally after that."""
        jumps = [target]

        def sleep(seconds):
            self.sleeps.append(seconds)
            self.moment = jumps.pop() if jumps else self.moment + timedelta(seconds=seconds)

        return sleep


class Steps:
    """The step runner: records (step, day), takes a little time, and answers with a chosen exit code."""

    def __init__(self, clock, codes=None, takes=60, raises=None):
        self.clock, self.codes, self.takes, self.raises = clock, dict(codes or {}), takes, dict(raises or {})
        self.calls = []

    def __call__(self, step, day, root):
        self.calls.append((step, day))
        self.clock.moment += timedelta(seconds=self.takes)
        if step in self.raises:
            raise self.raises[step]
        return self.codes.get(step, 0)

    @property
    def names(self):
        return [step for step, _ in self.calls]


class Case(support.TempCase):
    """A temp repo folder (self.tmp) holding example settings of its own: two jobs on practice, not the shipped ones."""

    def setUp(self):
        super().setUp()
        (self.tmp / "config").mkdir()
        (self.tmp / "config" / "schedule.example.json").write_text(json.dumps(settings()), encoding="utf-8")

    def write_settings(self, **changes):
        (self.tmp / "config" / "schedule.json").write_text(json.dumps(settings(**changes)), encoding="utf-8")

    def scheduler(self, start, codes=None, takes=60, waiting=NO_WAIT, raises=None, **changes):
        self.clock = Clock(start)
        self.steps = Steps(self.clock, codes, takes, raises)
        return Scheduler(config(**changes), self.tmp, clock=self.clock.now, sleep=self.clock.sleep, runner=self.steps,
                         waiting=waiting)

    def log(self):
        path = self.tmp / "runs" / "schedule.log.jsonl"
        if not path.is_file():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def snapshot(self):
        found = {}
        for here, folders, files in os.walk(str(self.tmp)):
            for name in files + folders:
                path = os.path.join(here, name)
                found[path] = os.stat(path).st_mtime_ns if os.path.isfile(path) else None
        return found

    def args(self, *argv):
        parser = argparse.ArgumentParser(prog="python -m premarket")
        schedule.add_parser(parser.add_subparsers(dest="command"))
        return parser.parse_args(["schedule"] + list(argv) + ["--root", str(self.tmp)])

    def run_command(self, *argv, **inject):
        return capture(schedule.command_schedule, self.args(*argv), **inject)


# ---- the settings ---------------------------------------------------------------------------------------------
class Settings(Case):
    def test_the_example_is_valid_and_is_the_one_in_the_brief(self):
        data = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        self.assertIn("_about", data)
        found = parse_config(data, schedule.EXAMPLE)
        self.assertEqual((found.day, found.timezone, found.late_after_minutes, found.judge_after_cite), ("practice", "UTC", 20, False))
        self.assertEqual(found.agent_runtime, "cli")
        self.assertEqual(found.weekdays, (0, 1, 2, 3, 4))
        self.assertEqual([(job.name, job.at, job.steps) for job in found.jobs],
                         [("London", "07:00", ("run", "agent", "cite")), ("New York", "13:30", ("recheck",))])
        self.assertTrue((support.REPO_ROOT / "inputs" / found.day).is_dir())

    def test_a_schedule_that_names_no_day_runs_the_practice_morning_the_app_shows(self):
        data = settings()
        del data["day"]
        self.assertEqual(parse_config(data).day, "practice")

    def test_the_real_file_wins_and_the_example_is_used_and_flagged_when_it_is_missing(self):
        found = schedule.load_config(self.tmp)
        self.assertTrue(found.is_example)
        self.assertEqual(found.source, schedule.EXAMPLE)
        self.write_settings(late_after_minutes=5)
        found = schedule.load_config(self.tmp)
        self.assertFalse(found.is_example)
        self.assertEqual((found.source, found.late_after_minutes), (schedule.CONFIG, 5))

    def test_a_missing_file_pair_and_bad_json_say_so_plainly(self):
        (self.tmp / "config" / "schedule.example.json").unlink()
        with self.assertRaises(ConfigError) as stopped:
            schedule.load_config(self.tmp)
        self.assertIn("Neither config/schedule.json nor config/schedule.example.json is there", stopped.exception.problems[0])
        (self.tmp / "config" / "schedule.json").write_text('{"day": "practice",}', encoding="utf-8")
        with self.assertRaises(ConfigError) as stopped:
            schedule.load_config(self.tmp)
        self.assertIn("not valid JSON", stopped.exception.problems[0])
        self.assertIn("missing comma", stopped.exception.problems[0])

    def test_a_day_that_has_no_folder_is_refused_with_the_days_there_are(self):
        (self.tmp / "inputs" / "practice").mkdir(parents=True)
        self.write_settings(day="sample_day")
        with self.assertRaises(ConfigError) as stopped:
            schedule.load_config(self.tmp)
        self.assertIn("'sample_day' is not one of the folders in inputs/", stopped.exception.problems[0])
        self.assertIn("practice", stopped.exception.problems[0])

    def test_a_bad_time_is_named(self):
        for bad in ("7:30am", "25:00", "0730", "06:60", "", "6", None, 630):
            found = problems_of(jobs=[{"name": "A", "at": bad, "steps": ["run"]}])
            self.assertEqual(len(found), 1, bad)
            self.assertIn("Job 1 (A)", found[0])
            self.assertIn("is not a time", found[0])
            self.assertIn("HH:MM", found[0])
        for good in ("06:00", "6:05", "23:59", "00:00"):
            self.assertEqual(problems_of(jobs=[{"name": "A", "at": good, "steps": ["run"]}]), [], good)

    def test_an_unknown_step_is_named_with_a_did_you_mean(self):
        found = problems_of(jobs=[{"name": "A", "at": "06:00", "steps": ["run", "agnet"]}])
        self.assertEqual(len(found), 1)
        self.assertIn("'agnet' is not a step", found[0])
        self.assertIn("Did you mean 'agent'", found[0])
        self.assertIn("run, agent, cite, recheck, judge", found[0])
        self.assertTrue(problems_of(jobs=[{"name": "A", "at": "06:00", "steps": []}]))
        self.assertTrue(problems_of(jobs=[{"name": "A", "at": "06:00", "steps": "run"}]))
        self.assertTrue(problems_of(jobs=[{"name": "A", "at": "06:00", "steps": [3]}]))

    def test_a_job_can_never_be_told_to_decide(self):
        for word in ("approve", "confirm", "reject", "send", "Approve"):
            found = problems_of(jobs=[{"name": "A", "at": "06:00", "steps": ["run", word]}])
            self.assertEqual(len(found), 1, word)
            self.assertIn("a job never %ss" % word.lower(), found[0])
            self.assertIn("A person decides", found[0])
        self.assertEqual(sorted(schedule.STEPS), sorted(["run", "agent", "cite", "recheck", "judge"]))

    def test_an_unknown_weekday_is_named(self):
        found = problems_of(weekdays=["Mon", "Mn"])
        self.assertEqual(len(found), 1)
        self.assertIn("'Mn' is not a weekday", found[0])
        self.assertIn("Mon, Tue, Wed, Thu, Fri, Sat or Sun", found[0])
        self.assertTrue(problems_of(weekdays=[]))
        self.assertTrue(problems_of(weekdays="Mon"))
        self.assertEqual(config(weekdays=["monday", "FRI", "Sat", "mon"]).weekdays, (0, 4, 5))

    def test_an_unknown_time_zone_is_named(self):
        found = problems_of(timezone="Mars/Base")
        self.assertEqual(len(found), 1)
        self.assertIn("'Mars/Base' is not known", found[0])
        self.assertTrue(problems_of(timezone=""))
        self.assertTrue(problems_of(timezone=5))
        self.assertEqual(config(timezone="UTC").tz, UTC)

    def test_the_other_settings_are_checked(self):
        for value in (0, -5, 1441, "20", 2.5, True, None):
            found = problems_of(late_after_minutes=value)
            self.assertEqual(len(found), 1, value)
            self.assertIn("late_after_minutes", found[0])
        self.assertEqual(problems_of(late_after_minutes=1), [])
        self.assertTrue(problems_of(judge_after_cite="yes"))
        self.assertTrue(problems_of(day="../x"))
        self.assertTrue(problems_of(day=""))
        self.assertTrue(problems_of(jobs=[]))
        self.assertTrue(problems_of(jobs="Recheck"))
        self.assertTrue(problems_of(jobs=["Recheck"]))
        self.assertTrue(problems_of(jobs=[{"at": "06:00", "steps": ["run"]}]))

    def test_two_jobs_cannot_share_a_name(self):
        found = problems_of(jobs=[{"name": "A", "at": "06:00", "steps": ["run"]}, {"name": "a", "at": "07:00", "steps": ["cite"]}])
        self.assertEqual(len(found), 1)
        self.assertIn("same name", found[0])

    def test_a_typo_in_a_setting_is_caught_and_notes_are_allowed(self):
        data = settings()
        data["weekdys"] = ["Mon"]
        data["_note"] = "free text"
        with self.assertRaises(ConfigError) as stopped:
            parse_config(data)
        self.assertEqual(len(stopped.exception.problems), 1)
        self.assertIn("Did you mean 'weekdays'", stopped.exception.problems[0])
        data = settings()
        data["jobs"][0]["step"] = ["run"]
        with self.assertRaises(ConfigError) as stopped:
            parse_config(data)
        self.assertIn("Did you mean 'steps'", " ".join(stopped.exception.problems))
        with self.assertRaises(ConfigError):
            parse_config(["not", "settings"])

    def test_every_problem_is_listed_at_once(self):
        found = problems_of(timezone="Mars/Base", weekdays=["Xyz"], late_after_minutes=0,
                            jobs=[{"name": "A", "at": "99:99", "steps": ["fly"]}])
        self.assertEqual(len(found), 5, found)

    def test_a_bad_file_stops_every_command_with_the_list_of_problems(self):
        self.write_settings(weekdays=["Mn"], jobs=[{"name": "A", "at": "7:30am", "steps": ["run"]}])
        steps = Steps(Clock(at(23, 5)))
        code, out, err = self.run_command("now", runner=steps)
        self.assertEqual(code, 2)
        self.assertIn("The schedule settings cannot be used (config/schedule.json)", err)
        self.assertIn("'Mn' is not a weekday", err)
        self.assertIn("is not a time", err)
        self.assertEqual(steps.calls, [])

    def test_judge_follows_cite_when_asked(self):
        found = config(judge_after_cite=True, jobs=[{"name": "A", "at": "06:00", "steps": ["run", "agent", "cite"]},
                                                    {"name": "B", "at": "07:00", "steps": ["recheck"]},
                                                    {"name": "C", "at": "08:00", "steps": ["cite", "judge"]}])
        self.assertEqual(schedule.steps_of(found, found.jobs[0]), ["run", "agent", "cite", "judge"])
        self.assertEqual(schedule.steps_of(found, found.jobs[1]), ["recheck"])
        self.assertEqual(schedule.steps_of(found, found.jobs[2]), ["cite", "judge"])
        self.assertEqual(schedule.steps_of(config(), config().jobs[0]), ["run", "agent", "cite"])


# ---- the next run times ---------------------------------------------------------------------------------------
class NextRuns(Case):
    def times(self, found, now, count=5):
        return [(moment, job.name) for moment, job in schedule.next_runs(found, now, count)]

    def test_after_the_last_job_on_a_friday_the_next_run_is_monday(self):
        found = self.times(config(), at(20, 8), 5)
        self.assertEqual(found, [(at(23, 6), "Before the first open"), (at(23, 7, 30), "Recheck"),
                                 (at(24, 6), "Before the first open"), (at(24, 7, 30), "Recheck"),
                                 (at(25, 6), "Before the first open")])

    def test_before_the_first_job_on_a_friday_the_next_run_is_that_morning(self):
        self.assertEqual(self.times(config(), at(20, 5), 2), [(at(20, 6), "Before the first open"), (at(20, 7, 30), "Recheck")])
        self.assertEqual(self.times(config(), at(20, 6, 30), 1), [(at(20, 7, 30), "Recheck")])

    def test_a_weekend_has_no_runs(self):
        for now in (at(21, 3), at(21, 23, 59), at(22, 12)):
            self.assertEqual(self.times(config(), now, 1), [(at(23, 6), "Before the first open")])

    def test_a_run_at_exactly_this_moment_is_not_the_next_one(self):
        self.assertEqual(self.times(config(), at(20, 6), 1), [(at(20, 7, 30), "Recheck")])
        self.assertEqual(self.times(config(), at(20, 5, 59, 59), 1), [(at(20, 6), "Before the first open")])

    def test_other_weekdays(self):
        weekend = config(weekdays=["Sat", "Sun"])
        self.assertEqual([m for m, _ in self.times(weekend, at(20, 8), 3)], [at(21, 6), at(21, 7, 30), at(22, 6)])
        one = config(weekdays=["Wed"])
        self.assertEqual([m for m, _ in self.times(one, at(20, 8), 3)], [at(25, 6), at(25, 7, 30), at(2, 6, month=12)])

    def test_jobs_at_the_same_time_keep_the_order_of_the_file(self):
        both = config(jobs=[{"name": "B", "at": "06:00", "steps": ["run"]}, {"name": "A", "at": "06:00", "steps": ["cite"]}])
        self.assertEqual([name for _, name in self.times(both, at(20, 5), 2)], ["B", "A"])

    def test_a_time_zone_moves_the_time_and_the_weekday(self):
        zone_or_skip(self, "America/New_York")
        zone_or_skip(self, "Asia/Tokyo")
        new_york = config(timezone="America/New_York")                       # November: UTC minus 5
        self.assertEqual(self.times(new_york, at(20, 8), 2), [(at(20, 11), "Before the first open"), (at(20, 12, 30), "Recheck")])
        tokyo = config(timezone="Asia/Tokyo")                               # UTC plus 9
        # Sunday 20:00 UTC is Monday 05:00 in Tokyo: the next 06:00 there is Monday, which is Sunday 21:00 UTC.
        self.assertEqual(self.times(tokyo, at(22, 20), 1), [(at(22, 21), "Before the first open")])
        # Friday 20:00 UTC is Saturday 05:00 in Tokyo, a day with no runs: the next is Monday 06:00 Tokyo, Sunday 21:00 UTC.
        self.assertEqual(self.times(tokyo, at(20, 20), 1), [(at(22, 21), "Before the first open")])

    def test_summer_time_is_followed_and_never_compared_by_wall_clock(self):
        zone_or_skip(self, "Europe/London")
        london = config(timezone="Europe/London")
        winter = datetime(2026, 1, 15, 0, tzinfo=UTC)
        summer = datetime(2026, 7, 15, 0, tzinfo=UTC)
        self.assertEqual(self.times(london, winter, 1)[0][0], datetime(2026, 1, 15, 6, tzinfo=UTC))
        self.assertEqual(self.times(london, summer, 1)[0][0], datetime(2026, 7, 15, 5, tzinfo=UTC))
        # Friday 27 March 06:00 is GMT. The clocks go forward on Sunday 29 March, so Monday 30 March 06:00 is 05:00 UTC:
        # 71 hours later, not 72.
        first_after_weekend = schedule.next_runs(london, datetime(2026, 3, 27, 8, tzinfo=UTC), 1)[0][0]
        self.assertEqual(first_after_weekend, datetime(2026, 3, 30, 5, tzinfo=UTC))
        self.assertEqual(first_after_weekend - datetime(2026, 3, 27, 6, tzinfo=UTC), timedelta(hours=71))

    def test_occurrences_are_after_the_start_and_up_to_the_end(self):
        found = schedule.occurrences(config(), at(23, 6), at(23, 7, 30))
        self.assertEqual([(m, job.name) for m, job in found], [(at(23, 7, 30), "Recheck")])
        self.assertEqual(schedule.occurrences(config(), at(23, 6, 0, 1), at(23, 7, 29)), [])
        self.assertEqual(len(schedule.occurrences(config(), at(20, 0), at(25, 0))), 6)

    def test_the_missed_rule_is_more_than_the_limit(self):
        found = config()
        due = at(23, 6)
        self.assertFalse(schedule.is_missed(due, due, found))
        self.assertFalse(schedule.is_missed(due, due + timedelta(minutes=20), found))
        self.assertTrue(schedule.is_missed(due, due + timedelta(minutes=20, seconds=1), found))
        self.assertTrue(schedule.is_missed(due, due + timedelta(hours=3), found))
        self.assertFalse(schedule.is_missed(due, due + timedelta(minutes=59), config(late_after_minutes=60)))

    def test_show_lists_the_jobs_and_the_next_five_runs_and_changes_nothing(self):
        clock = Clock(at(20, 8))
        before = self.snapshot()
        code, out, err = self.run_command("show", clock=clock.now)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.snapshot(), before)
        self.assertIn("config/schedule.json is not there, so the example config/schedule.example.json is used", out)
        self.assertIn("Day: practice. Time zone: UTC. It runs on: Mon, Tue, Wed, Thu, Fri.", out)
        self.assertRegex(out, r"Before the first open\s+06:00\s+run, agent, cite")
        self.assertRegex(out, r"Recheck\s+07:30\s+recheck")
        self.assertIn("more than 20 minutes late is not run", out)
        lines = [line for line in out.splitlines() if re.match(r"^  (Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d", line)]
        self.assertEqual(len(lines), 5)
        self.assertIn("Mon 23 Nov 06:00 UTC  Before the first open  (in 70 h)", lines[0])
        self.assertIn("Nothing runs until you start the scheduler: %s schedule start" % PM, out)
        self.assertIn("never approves, confirms or sends", out)

    def test_show_does_not_call_the_example_the_real_file_once_there_is_one(self):
        self.write_settings(jobs=[{"name": "Only", "at": "09:15", "steps": ["run"]}])
        out = self.run_command("show", clock=Clock(at(20, 8)).now)[1]
        self.assertNotIn("is not there", out)
        self.assertIn("Settings: config/schedule.json", out)
        self.assertRegex(out, r"Only\s+09:15\s+run")



# ---- running jobs and the loop ----------------------------------------------------------------------------------
class Loop(Case):
    def run_until(self, scheduler, end):
        scheduler.loop(stop=lambda: self.clock.moment >= end)

    def test_each_job_runs_its_steps_in_order_at_its_time(self):
        scheduler = self.scheduler(at(23, 5))
        out = capture(self.run_until, scheduler, at(23, 9))[1]
        self.assertEqual(self.steps.calls, [("run", "practice"), ("agent", "practice"), ("cite", "practice"), ("recheck", "practice")])
        self.assertEqual([(r["job"], r["outcome"]) for r in self.log()], [("Before the first open", "done"), ("Recheck", "done")])
        self.assertIn('Starting "Before the first open" for practice: run, agent, cite.', out)
        self.assertIn('"Before the first open" done in 3 min (run 1 min, agent 1 min, cite 1 min).', out)
        self.assertIn("Nothing waits for a person.", out)

    def test_the_loop_checks_the_clock_often_and_never_busy_waits(self):
        scheduler = self.scheduler(at(23, 5))
        capture(self.run_until, scheduler, at(23, 9))
        self.assertTrue(self.clock.sleeps)
        self.assertTrue(all(0.2 <= seconds <= schedule.POLL_SECONDS for seconds in self.clock.sleeps), max(self.clock.sleeps))

    def test_weekends_run_nothing(self):
        scheduler = self.scheduler(at(21, 0))
        capture(self.run_until, scheduler, at(22, 23))
        self.assertEqual(self.steps.calls, [])
        self.assertEqual(self.log(), [])

    def test_starting_after_a_job_neither_runs_it_nor_calls_it_missed(self):
        scheduler = self.scheduler(at(23, 10))
        capture(self.run_until, scheduler, at(23, 12))
        self.assertEqual(self.steps.calls, [])
        self.assertEqual(self.log(), [])

    def test_a_job_stops_at_its_first_failed_step_and_skips_the_rest(self):
        scheduler = self.scheduler(at(23, 5), codes={"agent": 1})
        out = capture(self.run_until, scheduler, at(23, 9))[1]
        self.assertEqual(self.steps.names, ["run", "agent", "recheck"])        # cite was skipped. The next job still runs.
        first, second = self.log()
        self.assertEqual(first["outcome"], "failed")
        self.assertEqual([(s["step"], s["exit_code"]) for s in first["steps"]], [("run", 0), ("agent", 1)])
        self.assertEqual(second["outcome"], "done")
        self.assertIn('"Before the first open" failed at step agent (exit code 1). Skipped: cite.', out)
        self.assertIn('schedule now --job "Before the first open"', out)

    def test_a_step_that_blows_up_fails_its_job_and_not_the_scheduler(self):
        scheduler = self.scheduler(at(23, 5), raises={"run": RuntimeError("disk full")})
        capture(self.run_until, scheduler, at(23, 9))
        first, second = self.log()
        self.assertEqual((first["outcome"], first["steps"][0]["exit_code"]), ("failed", 1))
        self.assertIn("disk full", first["note"])
        self.assertEqual(second["outcome"], "done")

    def test_a_machine_that_slept_past_the_limit_logs_missed_and_does_not_run_late(self):
        # The loop sleeps at 05:00 and the machine wakes at 07:00: the 06:00 job is an hour late.
        clock = self.clock = Clock(at(23, 5))
        self.steps = Steps(clock)
        scheduler = Scheduler(config(), self.tmp, clock=clock.now, sleep=clock.sleep_jumping_to(at(23, 7)), runner=self.steps,
                              waiting=NO_WAIT)
        out = capture(scheduler.loop, lambda: clock.moment >= at(23, 9))[1]
        self.assertEqual(self.steps.names, ["recheck"])            # the 06:00 job was never run. The 07:30 job was on time.
        missed, done = self.log()
        self.assertEqual((missed["job"], missed["outcome"], missed["steps"]), ("Before the first open", "missed", []))
        self.assertEqual(missed["scheduled_for"], "2026-11-23T06:00:00Z")
        self.assertEqual(missed["started_at"], "2026-11-23T07:00:00Z")
        self.assertIn("more than 20 minutes late", missed["note"])
        self.assertEqual(done["outcome"], "done")
        self.assertIn('"Before the first open" was due at 06:00 UTC. It is now 07:00 UTC, more than 20 minutes late, so it was NOT run', out)
        self.assertIn("schedule now --job", out)

    def test_a_job_a_little_late_still_runs_even_exactly_on_the_limit(self):
        for late in (timedelta(minutes=10), timedelta(minutes=20)):
            path = self.tmp / "runs" / "schedule.log.jsonl"
            if path.exists():
                path.unlink()
            clock = self.clock = Clock(at(23, 5, 59))
            self.steps = Steps(clock, takes=1)
            scheduler = Scheduler(config(), self.tmp, clock=clock.now, sleep=clock.sleep_jumping_to(at(23, 6) + late),
                                  runner=self.steps, waiting=NO_WAIT)
            capture(scheduler.loop, lambda: clock.moment >= at(23, 7))
            first = self.log()[0]
            self.assertEqual((first["job"], first["outcome"]), ("Before the first open", "done"), late)
            self.assertEqual(self.steps.names[:3], ["run", "agent", "cite"], late)

    def test_one_second_over_the_limit_is_missed(self):
        clock = self.clock = Clock(at(23, 5, 59))
        self.steps = Steps(clock, takes=1)
        scheduler = Scheduler(config(), self.tmp, clock=clock.now, sleep=clock.sleep_jumping_to(at(23, 6, 20, 1)),
                              runner=self.steps, waiting=NO_WAIT)
        capture(scheduler.loop, lambda: clock.moment >= at(23, 7))
        self.assertEqual([(r["job"], r["outcome"]) for r in self.log()], [("Before the first open", "missed")])
        self.assertEqual(self.steps.calls, [])

    def test_two_jobs_missed_together_are_each_logged(self):
        clock = self.clock = Clock(at(23, 5))
        self.steps = Steps(clock)
        scheduler = Scheduler(config(), self.tmp, clock=clock.now, sleep=clock.sleep_jumping_to(at(23, 9)), runner=self.steps,
                              waiting=NO_WAIT)
        capture(scheduler.loop, lambda: clock.moment >= at(23, 10))
        self.assertEqual([(r["job"], r["outcome"]) for r in self.log()], [("Before the first open", "missed"), ("Recheck", "missed")])
        self.assertEqual(self.steps.calls, [])

    def test_ctrl_c_in_a_step_stops_the_job_logs_it_and_stops_the_scheduler(self):
        for how in ("raise", "exit_code"):
            path = self.tmp / "runs" / "schedule.log.jsonl"
            if path.exists():
                path.unlink()
            if how == "raise":
                scheduler = self.scheduler(at(23, 5), raises={"agent": KeyboardInterrupt()})
            else:
                scheduler = self.scheduler(at(23, 5), codes={"agent": 130})
            with self.assertRaises(KeyboardInterrupt):
                capture(self.run_until, scheduler, at(23, 9))
            (record,) = self.log()
            self.assertEqual(record["outcome"], "failed")
            self.assertEqual(record["note"], "stopped by a person")
            self.assertEqual(record["steps"][-1], {"step": "agent", "exit_code": 130, "seconds": 60.0})
            self.assertNotIn("recheck", self.steps.names)

    def test_a_job_ends_by_listing_what_waits_and_never_decides(self):
        scheduler = self.scheduler(at(23, 5), waiting=lambda root, day: {"drafts": 2, "to_confirm": 1})
        out = capture(self.run_until, scheduler, at(23, 7))[1]
        self.assertIn("Waiting for a person: 2 drafts to decide and 1 explanation to confirm. Nothing was approved, confirmed or sent.", out)
        self.assertEqual(self.log()[0]["waiting"], {"drafts": 2, "to_confirm": 1})
        self.assertTrue(set(self.steps.names) <= set(schedule.STEPS))

    def test_a_failing_look_at_what_waits_does_not_stop_the_scheduler(self):
        def broken(root, day):
            raise OSError("cannot read")

        scheduler = self.scheduler(at(23, 5), waiting=broken)
        capture(self.run_until, scheduler, at(23, 7))
        self.assertEqual(self.log()[0]["waiting"], {"drafts": 0, "to_confirm": 0})

    def test_the_default_runner_prints_and_runs_the_real_commands_and_nothing_that_decides(self):
        support.copy_switch(self.tmp)       # the agent stage runs only with its switch in the folder
        ran = []

        def record(command, root):
            ran.append(command.shown())
            return 0

        clock = Clock(at(23, 5, 59, 59))
        scheduler = Scheduler(config(judge_after_cite=True), self.tmp, clock=clock.now, sleep=clock.sleep, waiting=NO_WAIT)
        with mock.patch.object(commands, "run_command", record):
            out = capture(scheduler.loop, lambda: clock.moment >= at(23, 7))[1]
        self.assertEqual(ran, ["python3 -m premarket run practice",
                               support.with_stage('claude -p "/premarket-run practice" --output-format stream-json --verbose --model claude-opus-5-5 --max-turns 100 --max-budget-usd 10'),
                               "python3 -m premarket cite practice", "python3 -m premarket judge practice"])
        self.assertIn("Running: python3 -m premarket run practice", out)
        for text in ran:
            for word in ("approve", "confirm", "--by", "--reject", "solve"):
                self.assertNotIn(word, text)


# ---- a day that pins its clock -----------------------------------------------------------------------------------
class AJobOnADayThatPinsItsClock(Case):
    """The practice morning is judged at 07:45 whenever it runs. A job at 13:30 must still see New York due."""

    def pin(self, clock="07:45", day="practice"):
        (self.tmp / "inputs" / day / "context").mkdir(parents=True)
        (self.tmp / "inputs" / day / "context" / "run_context.json").write_text(json.dumps({"clock_utc": clock}), encoding="utf-8")

    def jobs(self, **changes):
        return config(day="practice", jobs=[{"name": "London", "at": "07:00", "steps": ["run", "agent", "cite"]},
                                            {"name": "New York", "at": "13:30", "steps": ["recheck"]}], **changes)

    def run_job(self, name, trigger="schedule", moment=None, **changes):
        settings_ = self.jobs(**changes)
        job = next(job for job in settings_.jobs if job.name == name)
        told = []
        clock = Clock(moment or at(23, 6, 0))
        scheduler = Scheduler(settings_, self.tmp, clock=clock.now, sleep=clock.sleep, waiting=NO_WAIT,
                              runner=lambda step, day, root, at=None: told.append((step, at)) or 0)
        capture(scheduler.run_job, job, trigger, moment if trigger == "schedule" else None)
        return told, scheduler

    def test_each_step_of_a_job_is_told_the_jobs_own_time(self):
        self.pin()
        told, _ = self.run_job("New York", moment=at(23, 13, 30))
        self.assertEqual(told, [("recheck", "13:30")])
        told, _ = self.run_job("London", moment=at(23, 7, 0))
        self.assertEqual(told, [("run", "07:00"), ("agent", "07:00"), ("cite", "07:00")])

    def test_a_job_run_by_hand_uses_its_own_time_of_today_not_the_time_it_was_pressed(self):
        self.pin()
        told, _ = self.run_job("New York", trigger="now", moment=at(23, 8, 12))
        self.assertEqual(told, [("recheck", "13:30")])

    def test_the_time_is_the_jobs_in_utc_whatever_zone_the_settings_are_written_in(self):
        zone_or_skip(self, "America/New_York")
        self.pin()
        jobs = [{"name": "New York", "at": "08:30", "steps": ["recheck"]}]
        for month, day, moment, utc in ((11, 23, at(23, 13, 30), "13:30"), (7, 20, at(20, 12, 30, month=7), "12:30")):
            settings_ = config(day="practice", timezone="America/New_York", jobs=jobs)
            told = []
            clock = Clock(moment)
            scheduler = Scheduler(settings_, self.tmp, clock=clock.now, sleep=clock.sleep, waiting=NO_WAIT,
                                  runner=lambda step, day, root, at=None: told.append(at) or 0)
            capture(scheduler.run_job, settings_.jobs[0], "schedule", moment)
            self.assertEqual(told, [utc], month)       # 08:30 in New York is 13:30 UTC in November and 12:30 in July

    def test_a_day_that_pins_no_clock_is_run_as_before_and_the_runner_is_not_told_a_time(self):
        day = "plain_day"
        (self.tmp / "inputs" / day).mkdir(parents=True)      # a day with no run context: nothing is pinned
        told = []
        clock = Clock(at(23, 6, 0))
        settings_ = config(day=day)
        scheduler = Scheduler(settings_, self.tmp, clock=clock.now, sleep=clock.sleep, waiting=NO_WAIT,
                              runner=lambda step, day, root: told.append(step) or 0)    # no `at` to take: it must not be passed
        capture(scheduler.run_job, settings_.jobs[0], "now")
        self.assertEqual(told, ["run", "agent", "cite"], day)

    def test_the_log_line_says_which_time_every_market_was_judged_at(self):
        self.pin()
        settings_ = self.jobs()
        scheduler = Scheduler(settings_, self.tmp, clock=Clock(at(23, 13, 30)).now, waiting=NO_WAIT, runner=lambda s, d, r, at=None: 0)
        out = capture(scheduler.run_job, settings_.jobs[1], "schedule", at(23, 13, 30))[1]
        self.assertIn('Starting "New York" for practice: recheck. Every market is judged at 13:30 UTC, the time of the job.', out)

    def test_the_default_runner_starts_the_commands_with_that_time(self):
        support.copy_switch(self.tmp)       # the agent stage runs only with its switch in the folder
        self.pin()
        for runtime, agent, recheck in (
                ("cli", support.with_stage('PREMARKET_AT=07:00 claude -p "/premarket-run practice" --output-format stream-json --verbose --model claude-opus-5-5 --max-turns 100 --max-budget-usd 10'),
                 support.with_stage('PREMARKET_AT=13:30 claude -p "/premarket-run recheck practice" --output-format stream-json --verbose --model claude-opus-5-5 --max-turns 100 --max-budget-usd 10')),
                ("sdk", "PREMARKET_AT=07:00 python3 -m premarket.launch.agent_sdk practice",
                 "PREMARKET_AT=13:30 python3 -m premarket.launch.agent_sdk practice --recheck")):
            ran = []
            clock = Clock(at(23, 6, 59, 59))
            scheduler = Scheduler(self.jobs(agent_runtime=runtime), self.tmp, clock=clock.now, sleep=clock.sleep, waiting=NO_WAIT)
            with mock.patch.object(commands, "run_command", lambda command, root: ran.append((command.shown(), command.env)) or 0):
                capture(scheduler.loop, lambda: clock.moment >= at(23, 13, 31))
            self.assertEqual([shown for shown, _ in ran],
                             ["python3 -m premarket run practice --at 07:00", agent, "python3 -m premarket cite practice", recheck], runtime)
            self.assertEqual([env for _, env in ran], [{}, {"PREMARKET_AT": "07:00"}, {}, {"PREMARKET_AT": "13:30"}], runtime)

    def test_the_environment_of_the_started_command_carries_the_time_and_nothing_else_new(self):
        command = commands.step_command("recheck", "practice", "13:30")
        with mock.patch.object(subprocess, "run", return_value=mock.Mock(returncode=0)) as ran:
            commands.run_command(commands.step_command("recheck", "practice", "13:30", "sdk"), self.tmp, which=lambda name: None)
        self.assertEqual(ran.call_args.kwargs["env"]["PREMARKET_AT"], "13:30")
        self.assertNotIn("PREMARKET_AT", commands.step_command("recheck", "practice", runtime="sdk").env)
        self.assertEqual(command.env, {"PREMARKET_AT": "13:30"})


# ---- how the agent is started -----------------------------------------------------------------------------------
class TheSwitchHoldsForAScheduledJob(Case):
    """A job of the schedule starts the agent through the runner, so the switch in config/flags.json is asked, and a job whose
    switch is off starts no agent and says so on the day."""

    def test_with_the_switch_off_the_agent_step_starts_nothing_and_the_day_says_off(self):
        (self.tmp / "config").mkdir(parents=True, exist_ok=True)
        (self.tmp / "config" / "flags.json").write_text(json.dumps({"agent_enabled": False}), encoding="utf-8")
        ran = []
        clock = Clock(at(23, 6, 0))
        settings_ = config(jobs=[{"name": "London", "at": "06:00", "steps": ["run", "agent", "cite"]}])
        scheduler = Scheduler(settings_, self.tmp, clock=clock.now, sleep=clock.sleep, waiting=NO_WAIT)
        with mock.patch.object(commands, "run_command", lambda command, root: ran.append(command.shown()) or 0), \
                mock.patch.object(subprocess, "Popen", side_effect=AssertionError("Claude Code was started")):
            out = capture(scheduler.run_job, settings_.jobs[0], "now")[1]
        self.assertEqual(ran, ["python3 -m premarket run practice", "python3 -m premarket cite practice"])    # no agent step started
        status = json.loads((self.tmp / "runs" / "practice" / "agent_status.json").read_text(encoding="utf-8"))
        self.assertEqual(status["state"], "off")
        self.assertIn("The agent stage is switched off in config/flags.json", status["reason"])
        self.assertIn("The agent stage is switched off in config/flags.json", out)
        self.assertEqual(self.log()[0]["outcome"], "done")                        # a person turned it off on purpose: not a failure

    def test_with_the_switch_on_the_agent_step_is_started_by_the_runner(self):
        support.copy_switch(self.tmp)       # the agent stage runs only with its switch in the folder
        ran = []
        clock = Clock(at(23, 6, 0))
        settings_ = config(jobs=[{"name": "London", "at": "06:00", "steps": ["agent"]}])
        scheduler = Scheduler(settings_, self.tmp, clock=clock.now, sleep=clock.sleep, waiting=NO_WAIT)
        with mock.patch.object(commands, "run_command", lambda command, root: ran.append(command.shown()) or 0):
            capture(scheduler.run_job, settings_.jobs[0], "now")
        self.assertEqual(ran, [support.with_stage('claude -p "/premarket-run practice" --output-format stream-json --verbose --model '
                                                  "claude-opus-5-5 --max-turns 100 --max-budget-usd 10")])


class TheAgentRuntime(Case):
    def test_it_is_the_command_line_unless_the_settings_say_sdk(self):
        self.assertEqual(config().agent_runtime, "cli")
        self.assertEqual(config(agent_runtime="cli").agent_runtime, "cli")
        self.assertEqual(config(agent_runtime="sdk").agent_runtime, "sdk")

    def test_anything_else_is_a_plain_problem_that_says_the_two_ways(self):
        for value in ("agent", "SDK", "", None, True, 1, ["sdk"]):
            problems = problems_of(agent_runtime=value)
            self.assertEqual(len(problems), 1, value)
            self.assertIn('"agent_runtime" must be "cli" (Claude Code on the command line) or "sdk"', problems[0])
        self.assertIn("agent_runtime", schedule.SETTINGS)

    def test_the_default_runner_starts_the_agent_the_way_the_settings_say_and_everything_else_the_same(self):
        support.copy_switch(self.tmp)       # the agent stage runs only with its switch in the folder
        for runtime, agent, recheck in (("cli", support.with_stage('claude -p "/premarket-run practice" --output-format stream-json --verbose --model claude-opus-5-5 --max-turns 100 --max-budget-usd 10'),
                                         support.with_stage('claude -p "/premarket-run recheck practice" --output-format stream-json --verbose --model claude-opus-5-5 --max-turns 100 --max-budget-usd 10')),
                                        ("sdk", "python3 -m premarket.launch.agent_sdk practice",
                                         "python3 -m premarket.launch.agent_sdk practice --recheck")):
            ran = []
            clock = Clock(at(23, 5, 59, 59))
            scheduler = Scheduler(config(agent_runtime=runtime, jobs=[{"name": "A", "at": "06:00", "steps": ["run", "agent", "cite"]},
                                                                      {"name": "B", "at": "07:00", "steps": ["recheck"]}]),
                                  self.tmp, clock=clock.now, sleep=clock.sleep, waiting=NO_WAIT)
            with mock.patch.object(commands, "run_command", lambda command, root: ran.append(command.shown()) or 0):
                capture(scheduler.loop, lambda: clock.moment >= at(23, 7, 30))
            self.assertEqual(ran, ["python3 -m premarket run practice", agent, "python3 -m premarket cite practice", recheck], runtime)

    def test_a_job_with_the_sdk_never_approves_or_decides_either(self):
        for step in schedule.STEPS:
            words = commands.step_command(step, "practice", runtime="sdk").shown()
            for word in ("approve", "confirm", "--by", "--reject", "--refuse"):
                self.assertNotIn(word, words)

    def test_show_says_how_the_agent_is_started(self):
        self.write_settings(agent_runtime="sdk")
        out = self.run_command("show")[1]
        self.assertIn("The agent is started by Python, through the Claude Agent SDK (needs ANTHROPIC_API_KEY) (agent_runtime: sdk).", out)
        self.write_settings()
        self.assertIn("The agent is started by Claude Code on the command line (agent_runtime: cli).", self.run_command("show")[1])

    def test_cron_prints_the_sdk_command_and_what_cron_needs_for_it(self):
        self.write_settings(agent_runtime="sdk")
        out = self.run_command("cron", clock=Clock(at(20, 8)).now)[1]
        self.assertIn("schedule now --job", out)
        self.assertNotIn("claude -p", out)
        self.assertIn("ANTHROPIC_API_KEY", out)
        self.assertNotIn("put the folder of claude on", out)
        self.write_settings()
        out = self.run_command("cron", clock=Clock(at(20, 8)).now)[1]
        self.assertNotIn("claude -p", out)
        self.assertIn("put the folder of claude on", out)


# ---- the log ----------------------------------------------------------------------------------------------------
class TheLog(Case):
    def test_each_run_adds_one_json_line_of_the_agreed_shape(self):
        scheduler = self.scheduler(at(23, 5), codes={"cite": 1}, waiting=lambda root, day: {"drafts": 3, "to_confirm": 2})
        capture(scheduler.loop, lambda: self.clock.moment >= at(23, 9))
        raw = (self.tmp / "runs" / "schedule.log.jsonl").read_text(encoding="utf-8")
        self.assertTrue(raw.endswith("\n"))
        lines = raw.splitlines()
        self.assertEqual(len(lines), 2)
        for line in lines:
            record = json.loads(line)
            self.assertTrue({"job", "day", "started_at", "finished_at", "steps", "outcome", "waiting"} <= set(record))
            self.assertEqual(record["day"], "practice")
            self.assertTrue(ISO_Z.match(record["started_at"]) and ISO_Z.match(record["finished_at"]))
            self.assertIn(record["outcome"], ("done", "failed", "missed"))
            self.assertEqual(set(record["waiting"]), {"drafts", "to_confirm"})
            self.assertTrue(all(isinstance(n, int) for n in record["waiting"].values()))
            for step in record["steps"]:
                self.assertEqual(set(step), {"step", "exit_code", "seconds"})
                self.assertIn(step["step"], schedule.STEPS)
                self.assertIsInstance(step["exit_code"], int)
                self.assertIsInstance(step["seconds"], (int, float))
            self.assertEqual(record["trigger"], "schedule")
            self.assertTrue(ISO_Z.match(record["scheduled_for"]))
        first = json.loads(lines[0])
        self.assertEqual(first["started_at"], "2026-11-23T06:00:00Z")
        self.assertEqual(first["outcome"], "failed")
        self.assertEqual(first["waiting"], {"drafts": 3, "to_confirm": 2})
        self.assertEqual([s["seconds"] for s in first["steps"]], [60.0, 60.0, 60.0])

    def test_the_log_is_appended_to_never_overwritten(self):
        scheduler = self.scheduler(at(23, 5))
        capture(scheduler.loop, lambda: self.clock.moment >= at(23, 7))
        again = self.scheduler(at(24, 5))
        capture(again.loop, lambda: self.clock.moment >= at(24, 7))
        self.assertEqual([r["started_at"][:10] for r in self.log()], ["2026-11-23", "2026-11-24"])

    def test_status_shows_the_last_ten_with_outcome_and_duration_and_the_next_run(self):
        records = []
        for number in range(12):
            records.append({"job": "Job %d" % number, "day": "practice", "started_at": "2026-11-%02dT06:00:00Z" % (number + 1),
                            "finished_at": "2026-11-%02dT06:08:24Z" % (number + 1), "steps": [{"step": "run", "exit_code": 0, "seconds": 1.0}],
                            "outcome": "done", "waiting": {"drafts": 0, "to_confirm": 0}})
        records[-1].update(outcome="failed", steps=[{"step": "run", "exit_code": 0, "seconds": 1.0}, {"step": "agent", "exit_code": 3, "seconds": 9.0}])
        records.append({"job": "Recheck", "day": "practice", "started_at": "2026-11-20T09:12:00Z", "finished_at": "2026-11-20T09:12:00Z",
                        "steps": [], "outcome": "missed", "scheduled_for": "2026-11-20T07:30:00Z", "waiting": {"drafts": 0, "to_confirm": 0}})
        (self.tmp / "runs").mkdir()
        (self.tmp / "runs" / "schedule.log.jsonl").write_text("\n".join(json.dumps(r) for r in records) + "\nnot json\n", encoding="utf-8")
        before = self.snapshot()
        code, out, err = self.run_command("status", clock=Clock(at(20, 8)).now)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.snapshot(), before)
        rows = [line for line in out.splitlines() if line.startswith("  ")]
        self.assertEqual(len(rows), 10)
        self.assertIn("Last 10 runs", out)
        self.assertNotIn("Job 0 ", out)
        self.assertNotIn("Job 2 ", out)
        self.assertRegex(out, r"Job 11\s+failed\s+8 min 24 s, stopped at agent \(exit code 3\)")
        self.assertRegex(out, r"Job 10\s+done\s+8 min 24 s")
        self.assertRegex(out, r"Fri 20 Nov 07:30 UTC\s+Recheck\s+missed\s+not run: the machine was off or asleep")
        self.assertIn("Next: Before the first open at Mon 23 Nov 06:00 UTC (in 70 h).", out)
        self.assertIn("No scheduler is running now", out)

    def test_status_with_no_log_says_so(self):
        out = self.run_command("status", clock=Clock(at(20, 8)).now)[1]
        self.assertIn("No runs on record yet (runs/schedule.log.jsonl).", out)

    def test_the_log_reader_skips_what_is_not_a_run(self):
        path = self.tmp / "log.jsonl"
        path.write_text('{"job": "A"}\nnot json\n[1]\n{"x": 1}\n{"job": "B"}\n', encoding="utf-8")
        self.assertEqual([r["job"] for r in schedule.read_log(path)], ["A", "B"])
        self.assertEqual(schedule.read_log(self.tmp / "missing.jsonl"), [])


# ---- one scheduler at a time ------------------------------------------------------------------------------------
class OneAtATime(Case):
    def setUp(self):
        super().setUp()
        self.path = self.tmp / "runs" / "schedule.lock"

    def lock(self, pid=1000, alive=lambda pid: True):
        return Lock(self.path, alive=alive, pid=pid, now=lambda: at(23, 5))

    def test_taking_the_lock_writes_the_process_number(self):
        self.lock(1000).acquire()
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8")), {"pid": 1000, "started_at": "2026-11-23T05:00:00Z"})

    def test_a_second_scheduler_is_refused_while_the_first_is_alive(self):
        self.lock(1000).acquire()
        with self.assertRaises(LockHeld) as stopped:
            self.lock(2000).acquire()
        self.assertIn("A scheduler is already running (process 1000", str(stopped.exception))
        self.assertIn("Only one runs at a time", str(stopped.exception))
        self.assertIn("Ctrl+C", str(stopped.exception))
        self.assertIn("delete runs/schedule.lock", str(stopped.exception))
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["pid"], 1000)

    def test_a_stale_lock_from_a_dead_process_is_cleaned_with_a_message(self):
        self.lock(1000).acquire()
        out = capture(self.lock(2000, alive=lambda pid: False).acquire)[1]
        self.assertIn("Found a lock left by a scheduler that is no longer running (process 1000). Cleaning it up.", out)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["pid"], 2000)

    def test_a_lock_nobody_can_read_is_stale_unless_it_was_written_a_moment_ago(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("garbage", encoding="utf-8")
        with self.assertRaises(LockHeld) as stopped:
            self.lock(2000).acquire()
        self.assertIn("just starting", str(stopped.exception))
        old = 1_000_000_000
        os.utime(str(self.path), (old, old))
        out = capture(self.lock(2000).acquire)[1]
        self.assertIn("Cleaning it up", out)
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["pid"], 2000)

    def test_release_removes_only_its_own_lock(self):
        mine, other = self.lock(1000), self.lock(2000)
        mine.acquire()
        other.release()
        self.assertTrue(self.path.is_file())
        mine.release()
        self.assertFalse(self.path.exists())
        mine.release()                                          # twice is fine

    def test_a_process_number_is_alive_only_if_there_is_such_a_process(self):
        self.assertTrue(schedule.pid_alive(os.getpid()))
        for bad in (0, -1, None, "12", True):
            self.assertFalse(schedule.pid_alive(bad), bad)

    def test_start_refuses_to_run_beside_a_live_scheduler(self):
        self.lock(4242).acquire()
        scheduler_steps = Steps(Clock(at(23, 5)))
        code, out, err = self.run_command("start", clock=Clock(at(23, 5)).now, sleep=lambda s: None, runner=scheduler_steps,
                                          alive=lambda pid: True, stop=lambda: False)
        self.assertEqual(code, 1)
        self.assertIn("already running (process 4242", err)
        self.assertEqual(scheduler_steps.calls, [])
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["pid"], 4242)

    def test_now_refuses_too_so_two_agents_never_work_on_one_day(self):
        self.lock(4242).acquire()
        steps = Steps(Clock(at(23, 5)))
        code, out, err = self.run_command("now", clock=Clock(at(23, 5)).now, runner=steps, alive=lambda pid: True)
        self.assertEqual(code, 1)
        self.assertEqual(steps.calls, [])

    def test_start_cleans_a_stale_lock_runs_and_gives_the_lock_back(self):
        self.lock(4242).acquire()
        clock = Clock(at(23, 5))
        steps = Steps(clock)
        code, out, err = self.run_command("start", clock=clock.now, sleep=clock.sleep, runner=steps, alive=lambda pid: False,
                                          waiting=NO_WAIT, stop=lambda: clock.moment >= at(23, 7))
        self.assertEqual(code, 0, err)
        self.assertIn("no longer running (process 4242)", out)
        self.assertEqual(steps.names, ["run", "agent", "cite"])
        self.assertFalse(self.path.exists())

    def test_status_says_when_a_scheduler_is_running(self):
        self.lock(4242).acquire()
        out = self.run_command("status", clock=Clock(at(23, 5)).now, alive=lambda pid: True)[1]
        self.assertIn("A scheduler is running now (process 4242, since 2026-11-23T05:00:00Z).", out)
        out = self.run_command("status", clock=Clock(at(23, 5)).now, alive=lambda pid: False)[1]
        self.assertIn("No scheduler is running now", out)
        self.assertTrue(self.path.exists())            # status only looks: it does not clean


# ---- the commands -----------------------------------------------------------------------------------------------
class Commands(Case):
    def test_start_says_what_it_does_and_stops_cleanly_on_ctrl_c(self):
        clock = Clock(at(23, 5))

        def sleep(seconds):
            clock.sleep(seconds)
            if len(clock.sleeps) >= 3:
                raise KeyboardInterrupt

        steps = Steps(clock)
        code, out, err = self.run_command("start", clock=clock.now, sleep=sleep, runner=steps, waiting=NO_WAIT)
        self.assertEqual(code, 0, err)
        self.assertIn("Scheduler started for practice. Time zone UTC. Press Ctrl+C to stop it.", out)
        self.assertIn("Next: Before the first open at Mon 23 Nov 06:00 UTC", out)
        self.assertIn("It never approves, confirms or sends anything.", out)
        self.assertIn("Scheduler stopped. Nothing was left running.", out)
        self.assertFalse((self.tmp / "runs" / "schedule.lock").exists())
        self.assertEqual(steps.calls, [])

    def test_start_restores_the_signal_handler_it_changed(self):
        if not hasattr(__import__("signal"), "SIGTERM"):
            self.skipTest("no SIGTERM here")
        import signal
        before = signal.getsignal(signal.SIGTERM)
        clock = Clock(at(23, 5))
        self.run_command("start", clock=clock.now, sleep=clock.sleep, runner=Steps(clock), waiting=NO_WAIT,
                         stop=lambda: clock.moment >= at(23, 5, 2))
        self.assertEqual(signal.getsignal(signal.SIGTERM), before)

    def test_now_runs_the_first_job_and_says_so(self):
        clock = Clock(at(21, 12))                                         # a Saturday: now ignores the weekdays
        steps = Steps(clock)
        code, out, err = self.run_command("now", clock=clock.now, runner=steps, waiting=NO_WAIT)
        self.assertEqual(code, 0, err)
        self.assertEqual(steps.names, ["run", "agent", "cite"])
        self.assertIn('No --job given, so the first job runs: "Before the first open".', out)
        (record,) = self.log()
        self.assertEqual((record["trigger"], record["outcome"]), ("now", "done"))
        self.assertNotIn("scheduled_for", record)
        self.assertFalse((self.tmp / "runs" / "schedule.lock").exists())

    def test_now_runs_the_named_job_whatever_the_case(self):
        clock = Clock(at(23, 12))
        steps = Steps(clock)
        code = self.run_command("now", "--job", "recheck", clock=clock.now, runner=steps, waiting=NO_WAIT)[0]
        self.assertEqual((code, steps.names), (0, ["recheck"]))

    def test_now_says_failed_with_a_non_zero_exit(self):
        clock = Clock(at(23, 12))
        code, out, err = self.run_command("now", clock=clock.now, runner=Steps(clock, codes={"run": 2}), waiting=NO_WAIT)
        self.assertEqual(code, 1)
        self.assertIn("failed at step run (exit code 2). Skipped: agent, cite.", out)

    def test_now_with_an_unknown_job_lists_the_jobs(self):
        steps = Steps(Clock(at(23, 12)))
        code, out, err = self.run_command("now", "--job", "Rechek", runner=steps)
        self.assertEqual(code, 2)
        self.assertIn("There is no job called 'Rechek'. Did you mean 'Recheck'?", err)
        self.assertIn("The jobs are: 'Before the first open', 'Recheck'", err)
        self.assertEqual(steps.calls, [])

    def test_cron_prints_the_equivalent_lines_and_installs_nothing(self):
        before = self.snapshot()
        with mock.patch.object(subprocess, "run", side_effect=AssertionError("ran")), \
                mock.patch.object(subprocess, "Popen", side_effect=AssertionError("ran")), \
                mock.patch.object(os, "system", side_effect=AssertionError("ran")):
            code, out, err = self.run_command("cron", clock=Clock(at(20, 8)).now)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.snapshot(), before)                     # not even runs/ was made
        self.assertIn("CRON_TZ=UTC", out)
        lines = [line for line in out.splitlines() if re.match(r"^\d+ \d+ ", line)]
        self.assertEqual(len(lines), 2)
        self.assertRegex(lines[0], r"^0 6 \* \* 1-5 cd \S+ && mkdir -p runs && python3 -m premarket schedule now --job \"Before the first open\" "
                                   r">> runs/cron.log 2>&1$")
        self.assertRegex(lines[1], r"^30 7 \* \* 1-5 cd \S+ && mkdir -p runs && python3 -m premarket schedule now --job Recheck "
                                   r">> runs/cron.log 2>&1$")
        self.assertIn("Nothing was installed.", out)
        self.assertIn("the team's own scheduler", out)
        self.assertIn("stops at the first one that fails", out)
        self.assertIn("never approves, confirms or sends anything", out)
        self.assertIn("60 minutes before each market opens", out)
        for word in ("approve", "confirm"):
            self.assertNotIn(word + " practice", out)

    def test_cron_follows_the_settings(self):
        self.write_settings(timezone="UTC", weekdays=["Mon", "Wed", "Fri"], judge_after_cite=True,
                            jobs=[{"name": "Early", "at": "05:05", "steps": ["run", "cite"]}])
        out = self.run_command("cron", clock=Clock(at(20, 8)).now)[1]
        self.assertRegex(out, r"(?m)^5 5 \* \* 1,3,5 cd ")
        self.assertIn("python3 -m premarket schedule now --job Early >> runs/cron.log 2>&1", out)
        self.assertIn("# Early: run, cite, judge", out)

    def test_no_line_cron_prints_starts_claude_by_itself(self):
        # A bare `claude -p` would skip the switch in config/flags.json, the mark that nobody watches, and the limits of the run.
        for runtime in ("cli", "sdk"):
            self.write_settings(agent_runtime=runtime, jobs=[{"name": "London", "at": "06:00", "steps": ["run", "agent", "cite"]},
                                                              {"name": "New York", "at": "13:30", "steps": ["recheck"]}])
            code, out, err = self.run_command("cron", clock=Clock(at(20, 8)).now)
            self.assertEqual(code, 0, err)
            lines = [line for line in out.splitlines() if re.match(r"^\d+ \d+ ", line)]
            self.assertEqual(len(lines), 2)                                       # one line for each job
            for line in lines:
                self.assertIn("python3 -m premarket schedule now --job ", line)
            self.assertNotIn("claude -p", out)
            self.assertNotIn("claude -", "\n".join(lines))
            self.assertNotIn("--output-format", out)
        for line in schedule.cron_lines(config(), self.tmp):
            self.assertNotIn("claude", line)

    def test_cron_days(self):
        self.assertEqual(schedule.cron_days((0, 1, 2, 3, 4)), "1-5")
        self.assertEqual(schedule.cron_days((5, 6)), "0,6")
        self.assertEqual(schedule.cron_days((0, 2, 4)), "1,3,5")
        self.assertEqual(schedule.cron_days(tuple(range(7))), "*")
        self.assertEqual(schedule.cron_days((6,)), "0")
        self.assertEqual(schedule.cron_days((0, 1)), "1,2")

    def test_no_action_lists_the_actions(self):
        code, out, err = capture(schedule.command_schedule, argparse.Namespace(schedule_action=None, root=str(self.tmp)))
        self.assertEqual(code, 0)
        for word in ("show", "now", "start", "status", "cron"):
            self.assertIn(word, out)

    def test_it_registers_as_a_subcommand(self):
        parser = argparse.ArgumentParser(prog="python -m premarket")
        sub = parser.add_subparsers(dest="command")
        schedule.add_parser(sub)
        found = parser.parse_args(["schedule", "now", "--job", "Recheck"])
        self.assertEqual((found.command, found.schedule_action, found.job), ("schedule", "now", "Recheck"))
        self.assertEqual(parser.parse_args(["schedule"]).schedule_action, None)
        code, out, err = capture(schedule.command_schedule, parser.parse_args(["schedule", "show", "--root", str(self.tmp)]))
        self.assertEqual(code, 0)
        self.assertIn("Jobs", out)

    def test_this_file_starts_no_process_itself(self):
        source = (support.REPO_ROOT / "premarket" / "schedule" / "schedule.py").read_text(encoding="utf-8")
        for word in ("import subprocess", "os.system", "os.popen", "shell=True", "os.exec", "os.spawn", "os.fork"):
            self.assertNotIn(word, source)


if __name__ == "__main__":
    unittest.main()
