"""A local scheduler for the morning: step 1, the trigger, for a desk's own machine and for the workshop.

    python3 -m premarket schedule show      the jobs and the next five run times
    python3 -m premarket schedule now       run one job once, now
    python3 -m premarket schedule start     stay open in this terminal and run each job at its time
    python3 -m premarket schedule status    the last ten runs, and the next one
    python3 -m premarket schedule cron      the crontab lines for the team's own scheduler (prints only)

(`./pm schedule show` is the same thing.)

The times are in config/schedule.json (people own it; config/schedule.example.json is read when it is missing).
A job is a list of steps: run, agent, cite, recheck, judge. A job runs its steps in order and stops at the
first one that fails. Each step is the same command a person would type (premarket/launch/commands.py builds it).
The setting agent_runtime says how the agent and recheck steps start the agent: "cli" (the default) is Claude Code on
the command line, "sdk" is premarket/launch/agent_sdk.py, which starts it from Python through the Claude Agent SDK.

What it never does:
  - It never approves, confirms, rejects or sends anything. A job ends by listing what waits for a person.
  - It never installs anything: no crontab, no launchd, no task scheduler. `cron` only prints.
  - It never runs a job late. If the machine was asleep and a job's time passed by more than
    late_after_minutes, the job is logged as "missed" and left alone.
  - It never runs twice at once: runs/schedule.lock holds the process number of the one that is running.
  - It never works on a day that other work holds: a job holds its day's lock from its first step to its last
    (premarket/days/lock.py), and each step goes on inside it.

Each run adds one JSON line to runs/schedule.log.jsonl.

Time and the step runner are passed in (clock, sleep, runner), so tests never wait and never start Claude Code.
This file starts no process itself: its default runner is premarket/launch/commands.py.
"""
from __future__ import annotations

import argparse
import difflib
import functools
import json
import os
import re
import signal
import time
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from premarket.launch import commands
from premarket.days import lock as day_lock
from premarket.ledger import history
from premarket.core.atomic import parse_json
from premarket.launch.commands import quote
from premarket.launch.lab import PRACTICE
from premarket.days.reading import DAY_NAME, pinned_clock, waiting_counts, waiting_text
from premarket.core.textutil import PM, complain, how_long, plural, say
from premarket.core.timeutil import iso_z, parse_utc

CONFIG = "config/schedule.json"
EXAMPLE = "config/schedule.example.json"
LOG = "runs/schedule.log.jsonl"
LOCK = "runs/schedule.lock"
RUNS = "runs"                # where the steps write, and where each day's lock is (premarket/days/lock.py)
STEPS = commands.STEPS
DAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
WEEKDAY_WORDS = {"mon": 0, "monday": 0, "tue": 1, "tuesday": 1, "wed": 2, "wednesday": 2, "thu": 3, "thursday": 3,
                 "fri": 4, "friday": 4, "sat": 5, "saturday": 5, "sun": 6, "sunday": 6}
SETTINGS = ("day", "timezone", "weekdays", "jobs", "late_after_minutes", "judge_after_cite", "agent_runtime")
JOB_SETTINGS = ("name", "at", "steps")
DECISIONS = ("approve", "confirm", "reject", "send")
TIME_OF_DAY = re.compile(r"([01]?[0-9]|2[0-3]):([0-5][0-9])")
POLL_SECONDS = 30            # how often the loop looks at the clock, so a machine that slept is noticed within this
FRESH_LOCK_SECONDS = 5       # a lock nobody can read yet, younger than this, is a scheduler that is just starting
DAY_WAIT_SECONDS = 120       # how long a job waits for its day while other work holds it (a person's checks take seconds)
STATUS_LINES = 10
LAST_RUNS = 5          # how many of the last runs the apps show beside the next ones
NEXT_RUNS = 5
STARTED_BY = {"cli": "Claude Code on the command line",
              "sdk": "Python, through the Claude Agent SDK (needs ANTHROPIC_API_KEY)"}


# ---- the settings --------------------------------------------------------------------------------------------
class ConfigError(Exception):
    """The settings cannot be used. problems says what, in plain sentences."""

    def __init__(self, problems, source=CONFIG):
        super().__init__("\n".join(problems))
        self.problems = list(problems)
        self.source = source


@dataclass(frozen=True)
class Job:
    name: str
    hour: int
    minute: int
    steps: tuple

    @property
    def at(self):
        return "%02d:%02d" % (self.hour, self.minute)


@dataclass(frozen=True)
class Config:
    day: str
    timezone: str
    tz: object
    weekdays: tuple
    jobs: tuple
    late_after_minutes: int
    judge_after_cite: bool
    agent_runtime: str = "cli"
    source: str = CONFIG
    is_example: bool = False


def load_zone(name):
    """The time zone called name. UTC always works. Raises ValueError with a plain sentence when it is not known."""
    if name.upper() == "UTC":
        return timezone.utc
    try:
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    except ImportError:
        raise ValueError("This Python has no time zone names (it needs 3.9 or later). Use \"UTC\".")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise ValueError("The time zone %r is not known on this computer. Use a name like Europe/London or "
                         "America/New_York, or UTC. (On Windows the names need: pip install tzdata.)" % name)


def parse_config(data, source=CONFIG):
    """Settings from parsed JSON. Raises ConfigError listing every problem found, not only the first."""
    if not isinstance(data, dict):
        raise ConfigError(["%s must hold one block of settings, like %s." % (source, EXAMPLE)], source)
    problems = []
    for key in data:
        if key.startswith("_") or key in SETTINGS:
            continue
        close = difflib.get_close_matches(key, SETTINGS, n=1)
        problems.append("I do not know the setting %r.%s The settings are: %s." % (
            key, " Did you mean %r?" % close[0] if close else "", ", ".join(SETTINGS)))

    day = data.get("day", PRACTICE)
    if not isinstance(day, str) or not DAY_NAME.fullmatch(day.strip()):
        problems.append('"day" must be a name like practice: letters, digits and underscore.')
        day = PRACTICE
    day = day.strip()

    zone_name, tz = data.get("timezone", "UTC"), timezone.utc
    if not isinstance(zone_name, str) or not zone_name.strip():
        problems.append('"timezone" must be a name like UTC or Europe/London.')
        zone_name = "UTC"
    else:
        zone_name = zone_name.strip()
        try:
            tz = load_zone(zone_name)
        except ValueError as problem:
            problems.append(str(problem))

    weekdays, raw_days = [], data.get("weekdays", list(DAY_NAMES[:5]))
    if not isinstance(raw_days, list) or not raw_days:
        problems.append('"weekdays" must be a list like ["Mon", "Tue", "Wed", "Thu", "Fri"].')
    else:
        for item in raw_days:
            index = WEEKDAY_WORDS.get(item.strip().lower()) if isinstance(item, str) else None
            if index is None:
                problems.append("%r is not a weekday. Use Mon, Tue, Wed, Thu, Fri, Sat or Sun." % (item,))
            elif index not in weekdays:
                weekdays.append(index)

    jobs, raw_jobs = [], data.get("jobs")
    if not isinstance(raw_jobs, list) or not raw_jobs:
        problems.append('"jobs" must be a list with at least one job, like the one in %s.' % EXAMPLE)
    else:
        names = set()
        for number, entry in enumerate(raw_jobs, start=1):
            label = "Job %d" % number
            if not isinstance(entry, dict):
                problems.append("%s must be a block with a name, a time (at) and steps." % label)
                continue
            name = entry.get("name")
            if isinstance(name, str) and name.strip():
                name = name.strip()
                label = "Job %d (%s)" % (number, name)
                if name.lower() in names:
                    problems.append("%s: another job has the same name. Give each job its own name." % label)
                names.add(name.lower())
            else:
                problems.append("%s needs a name, so the log can say which job ran." % label)
                name = None
            for key in entry:
                if not key.startswith("_") and key not in JOB_SETTINGS:
                    close = difflib.get_close_matches(key, JOB_SETTINGS, n=1)
                    problems.append("%s: I do not know %r.%s A job has: %s." % (
                        label, key, " Did you mean %r?" % close[0] if close else "", ", ".join(JOB_SETTINGS)))
            at = entry.get("at")
            found = TIME_OF_DAY.fullmatch(at.strip()) if isinstance(at, str) else None
            if not found:
                problems.append('%s: %r is not a time. Write it in 24 hour HH:MM, like "06:00".' % (label, at))
            raw_steps, steps = entry.get("steps"), []
            if not isinstance(raw_steps, list) or not raw_steps:
                problems.append('%s: "steps" must be a list like ["run", "agent", "cite"].' % label)
            else:
                for step in raw_steps:
                    if isinstance(step, str) and step in STEPS:
                        steps.append(step)
                    elif isinstance(step, str) and step.strip().lower() in DECISIONS:
                        problems.append("%s: a job never %ss. A person decides. The steps are: %s." % (
                            label, step.strip().lower(), ", ".join(STEPS)))
                    else:
                        close = difflib.get_close_matches(str(step), STEPS, n=1)
                        problems.append("%s: %r is not a step.%s The steps are: %s." % (
                            label, step, " Did you mean %r?" % close[0] if close else "", ", ".join(STEPS)))
            if name and found and steps and len(steps) == len(raw_steps):
                jobs.append(Job(name, int(found.group(1)), int(found.group(2)), tuple(steps)))

    late = data.get("late_after_minutes", 20)
    if isinstance(late, bool) or not isinstance(late, int) or not 1 <= late <= 1440:
        problems.append('"late_after_minutes" must be a whole number of minutes from 1 to 1440, like 20.')
        late = 20
    judge = data.get("judge_after_cite", False)
    if not isinstance(judge, bool):
        problems.append('"judge_after_cite" must be true or false.')
        judge = False
    runtime = data.get("agent_runtime", "cli")
    if runtime not in commands.RUNTIMES:
        problems.append('"agent_runtime" must be "cli" (Claude Code on the command line) or "sdk" (the Claude Agent SDK).')
        runtime = "cli"
    if problems:
        raise ConfigError(problems, source)
    return Config(day, zone_name, tz, tuple(sorted(weekdays)), tuple(jobs), late, judge, runtime, source)


def load_config(root):
    """The settings: config/schedule.json, or the example when that is not there (Config.is_example says which)."""
    root = Path(root)
    real, example = root / CONFIG, root / EXAMPLE
    if real.is_file():
        path, source, is_example = real, CONFIG, False
    elif example.is_file():
        path, source, is_example = example, EXAMPLE, True
    else:
        raise ConfigError(["Neither %s nor %s is there. Copy the example from the repo, or ask whoever runs the "
                           "session." % (CONFIG, EXAMPLE)])
    try:
        data = parse_json(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as problem:
        raise ConfigError(["%s cannot be read (%s)." % (source, getattr(problem, "strerror", None) or problem)], source)
    except ValueError as problem:
        raise ConfigError(["%s is not valid JSON (%s). Look for a missing comma, quote or bracket." % (source, problem)],
                          source)
    config = replace(parse_config(data, source), is_example=is_example)
    inputs = root / "inputs"
    if inputs.is_dir() and not (inputs / config.day).is_dir():
        days = sorted(p.name for p in inputs.iterdir() if p.is_dir())
        raise ConfigError(["The day %r is not one of the folders in inputs/. The days are: %s." % (
            config.day, ", ".join(days) or "(none)")], source)
    return config


def steps_of(config, job):
    """The steps a job runs. With judge_after_cite, the judge follows the cite step."""
    steps = list(job.steps)
    if config.judge_after_cite and "cite" in steps and "judge" not in steps:
        steps.insert(max(i for i, step in enumerate(steps) if step == "cite") + 1, "judge")
    return steps


# ---- time ----------------------------------------------------------------------------------------------------
def utc_now():
    return datetime.now(timezone.utc)


def to_utc(day, job, tz):
    """The instant a job is due on a date: its wall-clock time in the config's time zone, as UTC.

    Instants are compared in UTC always: two times in the same zone compare by wall clock, which is wrong around
    a change of clocks."""
    return datetime(day.year, day.month, day.day, job.hour, job.minute, tzinfo=tz).astimezone(timezone.utc)


def upcoming(config, after):
    """Every (moment, job) after `after`, in time order, for ever. Moments are UTC. Weekdays are the zone's own."""
    day = after.astimezone(config.tz).date() - timedelta(days=1)
    for _ in range(800):          # more than two years: the loop cannot run away if the settings are odd
        if day.weekday() in config.weekdays:
            todays = sorted(((to_utc(day, job, config.tz), index, job) for index, job in enumerate(config.jobs)),
                            key=lambda row: (row[0], row[1]))
            for moment, _, job in todays:
                if moment > after:
                    yield moment, job
        day += timedelta(days=1)


def next_runs(config, now, count=NEXT_RUNS):
    found = []
    for pair in upcoming(config, now):
        found.append(pair)
        if len(found) >= count:
            break
    return found


def planned(config, now):
    """The next runs after `now` as rows for a screen or another tool: [{job, at (UTC), local}]."""
    return [{"job": job.name, "at": iso_z(moment), "local": stamp(moment, config.tz)} for moment, job in next_runs(config, now)]


def next_to_run(config, now):
    """planned() for what runs by itself: nothing while the settings are only the example. Nobody has set a schedule then,
    and nothing starts at the times of an example."""
    return [] if config.is_example else planned(config, now)


def occurrences(config, start, end):
    """The (moment, job) pairs with start < moment <= end, in time order."""
    found = []
    for moment, job in upcoming(config, start):
        if moment > end:
            break
        found.append((moment, job))
    return found


def is_missed(moment, now, config):
    """A job is missed when its time passed by more than late_after_minutes. Exactly on the limit still runs."""
    return now - moment > timedelta(minutes=config.late_after_minutes)


def stamp(moment, tz, with_date=True):
    local = moment.astimezone(tz)
    clock = ("%02d:%02d %s" % (local.hour, local.minute, local.tzname() or "")).strip()
    if not with_date:
        return clock
    return "%s %d %s %s" % (DAY_NAMES[local.weekday()], local.day, MONTHS[local.month - 1], clock)


# ---- one scheduler at a time ---------------------------------------------------------------------------------
class LockHeld(Exception):
    """Another scheduler is running. The message says which, and how to stop it."""


def pid_alive(pid):
    """Is a process with this number running? When that cannot be told, say yes: it is safer to refuse to start."""
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            kernel = ctypes.windll.kernel32
            handle = kernel.OpenProcess(0x1000, False, pid)      # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return kernel.GetLastError() == 5                 # access denied: it exists
            code = ctypes.c_ulong()
            ok = kernel.GetExitCodeProcess(handle, ctypes.byref(code))
            kernel.CloseHandle(handle)
            return bool(ok) and code.value == 259                 # STILL_ACTIVE
        except Exception:  # noqa: BLE001
            return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return True
    return True


class Lock:
    """runs/schedule.lock: a file holding the process number of the one scheduler that is running."""

    def __init__(self, path, alive=None, pid=None, now=None):
        self.path = Path(path)
        self.alive = alive or pid_alive
        self.pid = pid if pid is not None else os.getpid()
        self.now = now or utc_now

    def holder(self):
        """({"pid", "started_at"} or None when the file cannot be read, whether it was written a moment ago)."""
        try:
            data = parse_json(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            data = None
        if isinstance(data, dict) and isinstance(data.get("pid"), int) and not isinstance(data.get("pid"), bool):
            return data, False
        try:
            fresh = time.time() - self.path.stat().st_mtime < FRESH_LOCK_SECONDS
        except OSError:
            fresh = False
        return None, fresh

    def running(self):
        """The holder, when a live scheduler holds the lock. Looks only: it never cleans."""
        if not self.path.is_file():
            return None
        data, fresh = self.holder()
        if data is not None and self.alive(data["pid"]):
            return data
        return None

    def acquire(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(2):
            try:
                handle = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            except FileExistsError:
                data, fresh = self.holder()
                if data is not None and self.alive(data["pid"]):
                    raise LockHeld("A scheduler is already running (process %d, since %s). Only one runs at a time. "
                                   "Stop it with Ctrl+C in its terminal. If you are sure none is running, delete %s." % (
                                       data["pid"], data.get("started_at") or "an unknown time", LOCK))
                if data is None and fresh:
                    raise LockHeld("Another scheduler is just starting. Wait a moment and try again.")
                say("Found a lock left by a scheduler that is no longer running%s. Cleaning it up." % (
                    " (process %d)" % data["pid"] if data else ""))
                try:
                    self.path.unlink()
                except FileNotFoundError:
                    pass
                continue
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(json.dumps({"pid": self.pid, "started_at": iso_z(self.now())}) + "\n")
            return
        raise LockHeld("The lock could not be taken. If no scheduler is running, delete %s and try again." % LOCK)

    def release(self):
        data, _ = self.holder() if self.path.is_file() else (None, False)
        if data is not None and data.get("pid") == self.pid:
            try:
                self.path.unlink()
            except OSError:
                pass


# ---- the log -------------------------------------------------------------------------------------------------
def runs_among(records, limit=STATUS_LINES):
    """The last `limit` of the records that are runs (a run names its job), oldest first. A record that is not a run is skipped."""
    return [record for record in records if isinstance(record, dict) and isinstance(record.get("job"), str)][-limit:]


def read_log(path, limit=STATUS_LINES):
    """The last `limit` runs on record, oldest first. A line that is not a run is skipped. A log that cannot be read holds no runs here."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    found = []
    for line in text.splitlines():
        try:
            found.append(parse_json(line))
        except ValueError:
            continue
    return runs_among(found, limit)


def run_shown(record):
    """One line of the log, with the fields the apps show."""
    return {key: record.get(key) for key in ("job", "outcome", "started_at", "finished_at", "scheduled_for")
            if record.get(key) is not None}


def schedule_view(config, last):
    """What the apps show of the schedule `config`: its jobs with their steps, the next runs, and `last`, the last runs on record, oldest first
    (`runs_among`, `read_log`)."""
    return {"day": config.day, "timezone": config.timezone, "is_example": config.is_example,
            "jobs": [{"name": job.name, "at": job.at, "steps": steps_of(config, job)} for job in config.jobs],
            "next": planned(config, datetime.now(timezone.utc)), "last": [run_shown(record) for record in reversed(last)]}


def seconds_of(record):
    try:
        return (parse_utc(record["finished_at"]) - parse_utc(record["started_at"])).total_seconds()
    except (KeyError, TypeError, ValueError):
        return sum(step.get("seconds", 0) for step in record.get("steps", []) if isinstance(step, dict))


# ---- the scheduler -------------------------------------------------------------------------------------------
class Scheduler:
    def __init__(self, config, root, clock=None, sleep=None, runner=None, waiting=None, poll=POLL_SECONDS, day_wait=DAY_WAIT_SECONDS):
        self.config = config
        self.root = Path(root)
        self.day_wait = day_wait
        self.clock = clock or utc_now
        self.sleep = sleep or time.sleep
        self.runner = runner or self.run_step
        self.waiting = waiting or waiting_counts
        self.poll = poll
        self.log_path = self.root / LOG

    # -- small things
    def run_step(self, step, day, folder, at=None):
        return commands.run_step(step, day, folder, runtime=self.config.agent_runtime, at=at)

    def clock_of(self, job, scheduled_for, started):
        """The job's own time of day in UTC (HH:MM) when the day's run context pins every run to one clock, else None.

        A day that pins its clock (the practice morning) would judge a 13:30 recheck at 07:45, and New York would never be
        due. The steps are told the time of the job instead."""
        if pinned_clock(self.root / "inputs" / self.config.day) is None:
            return None
        moment = scheduled_for or to_utc(started.astimezone(self.config.tz).date(), job, self.config.tz)
        return "%02d:%02d" % (moment.hour, moment.minute)

    def when(self, moment, with_date=False):
        return stamp(moment, self.config.tz, with_date)

    def counts(self):
        try:
            number = self.waiting(self.root, self.config.day)
            return {"drafts": int(number["drafts"]), "to_confirm": int(number["to_confirm"])}
        except Exception:  # noqa: BLE001 - listing what waits must never stop the scheduler
            return {"drafts": 0, "to_confirm": 0}

    def write_log(self, record):
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(str(self.log_path), "a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + "\n")

    def next_text(self):
        pair = next(upcoming(self.config, self.clock()), None)
        if pair is None:
            return "No run is due."
        moment, job = pair
        return "Next: %s at %s (in %s)." % (job.name, self.when(moment, True), how_long((moment - self.clock()).total_seconds()))

    def say_waiting(self, number):
        if number["drafts"] or number["to_confirm"]:
            say("Waiting for a person: %s. Nothing was approved, confirmed or sent." % waiting_text(number))
        else:
            say("Nothing waits for a person.")

    def add_to_the_history(self):
        """Add what the job's steps wrote to the history, whatever the job's outcome. A history that cannot be updated is a line on stderr for
        each thing that went wrong, and changes nothing about the job: its outcome, its record and its exit code are the steps' own."""
        for sentence in history.sync_safely(self.root).sentences:
            complain(sentence)

    # -- one job
    def run_job(self, job, trigger="schedule", scheduled_for=None):
        """Run a job's steps in order, stop at the first that fails, log it, and say what waits. Returns the record.

        The job holds its day from its first step to its last (premarket/days/lock.py), so nothing else works on the day in between, and
        each step goes on inside that lock. A day that other work holds is waited for, `day_wait` seconds at most; then the job fails
        without running a step, and its note says what held the day."""
        config = self.config
        steps = steps_of(config, job)
        started = self.clock()
        clock = self.clock_of(job, scheduled_for, started)
        runner = functools.partial(self.runner, at=clock) if clock else self.runner
        say()
        say('%s  Starting "%s" for %s: %s.%s' % (self.when(started), job.name, config.day, ", ".join(steps),
                                                 " Every market is judged at %s UTC, the time of the job." % clock if clock else ""))
        done, skipped, note, outcome, interrupted = [], [], "", "done", False
        try:
            held = day_lock.take(self.root / RUNS, [config.day], 'the scheduler\'s job "%s"' % job.name, wait=self.day_wait)
        except (day_lock.DayBusy, OSError) as problem:
            held, outcome, skipped = None, "failed", list(steps)
            note = str(problem) if isinstance(problem, day_lock.DayBusy) else "The day's lock could not be taken (%s)." % (
                problem.strerror or problem)
        if held is not None:
            with held:
                for index, step in enumerate(steps):
                    began = self.clock()
                    try:
                        code = int(runner(step, config.day, self.root))
                    except KeyboardInterrupt:
                        code = 130
                    except Exception as problem:  # noqa: BLE001 - a step that blows up fails its job, not the scheduler
                        code, note = 1, "%s could not run: %s" % (step, problem)
                    done.append({"step": step, "exit_code": code, "seconds": round((self.clock() - began).total_seconds(), 1)})
                    if code != 0:
                        outcome, skipped = "failed", steps[index + 1:]
                        if code == 130:       # Ctrl+C: Claude Code and the engine both stop with 130
                            interrupted, note = True, "stopped by a person"
                        break
        finished = self.clock()
        self.add_to_the_history()
        number = self.counts()
        record = {"job": job.name, "day": config.day, "started_at": iso_z(started), "finished_at": iso_z(finished),
                  "steps": done, "outcome": outcome, "waiting": number, "trigger": trigger}
        if scheduled_for is not None:
            record["scheduled_for"] = iso_z(scheduled_for)
        if note:
            record["note"] = note
        self.write_log(record)
        total = (finished - started).total_seconds()
        if outcome == "done":
            say('%s  "%s" done in %s (%s).' % (self.when(finished), job.name, how_long(total),
                                              ", ".join("%s %s" % (s["step"], how_long(s["seconds"])) for s in done)))
        elif not done:
            say('%s  "%s" did not start: %s' % (self.when(finished), job.name, note))
        else:
            last = done[-1]
            say('%s  "%s" %s at step %s (exit code %d).%s' % (
                self.when(finished), job.name, "was stopped" if interrupted else "failed", last["step"], last["exit_code"],
                " Skipped: %s." % ", ".join(skipped) if skipped else ""))
            say("Run it again by hand when the cause is fixed: %s schedule now --job %s" % (PM, quote(job.name)))
        self.say_waiting(number)
        if interrupted:
            raise KeyboardInterrupt
        return record

    def record_missed(self, job, moment):
        """A job whose time passed while nothing was running (the machine was asleep or off). It is not run late."""
        now = self.clock()
        number = self.counts()
        late = how_long((now - moment).total_seconds())
        record = {"job": job.name, "day": self.config.day, "started_at": iso_z(now), "finished_at": iso_z(now),
                  "steps": [], "outcome": "missed", "waiting": number, "trigger": "schedule",
                  "scheduled_for": iso_z(moment),
                  "note": "due at %s, noticed %s later; more than %d minutes late, so it was not run" % (
                      self.when(moment), late, self.config.late_after_minutes)}
        self.write_log(record)
        say()
        say('%s  "%s" was due at %s. It is now %s, more than %d minutes late, so it was NOT run. The machine may have '
            "been asleep or off." % (self.when(now), job.name, self.when(moment), self.when(now), self.config.late_after_minutes))
        say("Run it by hand if you still want it: %s schedule now --job %s" % (PM, quote(job.name)))
        return record

    # -- the loop
    def loop(self, stop=None):
        """Sleep until the next job, run it, repeat. Only jobs due after the loop started are looked at: starting
        the scheduler at 10:00 does not run the 06:00 job, and does not call it missed."""
        last = self.clock()
        while not (stop and stop()):
            now = self.clock()
            due = occurrences(self.config, last, now)
            last = now
            for moment, job in due:
                if is_missed(moment, self.clock(), self.config):
                    self.record_missed(job, moment)
                else:
                    self.run_job(job, "schedule", moment)
            if due:
                continue             # time passed while the jobs ran: look again before sleeping
            pair = next(upcoming(self.config, now), None)
            if pair is None:
                return
            remaining = (pair[0] - self.clock()).total_seconds()
            self.sleep(min(self.poll, max(remaining, 0.2)))


# ---- the commands --------------------------------------------------------------------------------------------
def say_source(config):
    if config.is_example:
        say("%s is not there, so the example %s is used. To change the times, copy the example to %s and edit "
            "the copy." % (CONFIG, EXAMPLE, CONFIG))
    else:
        say("Settings: %s" % config.source)


def command_show(scheduler):
    config = scheduler.config
    say_source(config)
    days = ", ".join(DAY_NAMES[i] for i in config.weekdays)
    say("Day: %s. Time zone: %s. It runs on: %s." % (config.day, config.timezone, days))
    say("A job more than %d minutes late is not run. It is logged as missed." % config.late_after_minutes)
    say("The agent is started by %s (agent_runtime: %s)." % (STARTED_BY[config.agent_runtime], config.agent_runtime))
    say()
    say("Jobs")
    width = max(len(job.name) for job in config.jobs)
    for job in config.jobs:
        say("  %-*s  %s  %s" % (width, job.name, job.at, ", ".join(steps_of(config, job))))
    say()
    say("Next %d runs" % NEXT_RUNS)
    now = scheduler.clock()
    for moment, job in next_runs(config, now):
        say("  %s  %s  (in %s)" % (stamp(moment, config.tz), job.name, how_long((moment - now).total_seconds())))
    say()
    say("Nothing runs until you start the scheduler: %s schedule start" % PM)
    say("A job never approves, confirms or sends anything. A person decides.")
    return 0


def line_of(record, tz):
    shown = record.get("scheduled_for") if record.get("outcome") == "missed" else record.get("started_at")
    try:
        when = stamp(parse_utc(shown), tz)
    except (TypeError, ValueError):
        when = "unknown time"
    outcome = str(record.get("outcome") or "?")
    steps = [s for s in record.get("steps", []) if isinstance(s, dict)]
    if outcome == "done":
        detail = how_long(seconds_of(record))
    elif outcome == "failed":
        last = steps[-1] if steps else {}
        detail = "%s, stopped at %s (exit code %s)" % (how_long(seconds_of(record)), last.get("step", "?"),
                                                       last.get("exit_code", "?"))
        if record.get("note") == "stopped by a person":
            detail = "%s, stopped by a person at %s" % (how_long(seconds_of(record)), last.get("step", "?"))
    elif outcome == "missed":
        detail = "not run: the machine was off or asleep at its time"
    else:
        detail = ""
    return when, str(record.get("job")), outcome, detail


def command_status(scheduler, lock):
    config = scheduler.config
    records = read_log(scheduler.log_path)
    if records:
        say("Last %s (oldest first)" % plural(len(records), "run"))
        rows = [line_of(record, config.tz) for record in records]
        widths = [max(len(row[i]) for row in rows) for i in range(3)]
        for row in rows:
            say(("  %-*s  %-*s  %-*s  %s" % (widths[0], row[0], widths[1], row[1], widths[2], row[2], row[3])).rstrip())
    else:
        say("No runs on record yet (%s)." % LOG)
    say()
    say(scheduler.next_text())
    holder = lock.running()
    if holder:
        say("A scheduler is running now (process %d, since %s)." % (holder["pid"], holder.get("started_at") or "an unknown time"))
    else:
        say("No scheduler is running now. Start one with: %s schedule start" % PM)
    return 0


def pick_job(config, name):
    """The job to run now: the one named, else the first. Raises ConfigError (plain sentence) for an unknown name."""
    if not name:
        return config.jobs[0], True
    for job in config.jobs:
        if job.name.lower() == name.strip().lower():
            return job, False
    names = [job.name for job in config.jobs]
    close = difflib.get_close_matches(name, names, n=1, cutoff=0.4)
    raise ConfigError(["There is no job called %r.%s The jobs are: %s." % (
        name, " Did you mean %r?" % close[0] if close else "", ", ".join(repr(n) for n in names))])


def command_now(scheduler, lock, job_name):
    try:
        job, default = pick_job(scheduler.config, job_name)
    except ConfigError as problem:
        complain(str(problem))
        return 2
    try:
        lock.acquire()
    except LockHeld as problem:
        complain(str(problem))
        return 1
    try:
        if default:
            say('No --job given, so the first job runs: "%s".' % job.name)
        record = scheduler.run_job(job, "now")
    except KeyboardInterrupt:
        say()
        say("Stopped.")
        return 130
    finally:
        lock.release()
    return 0 if record["outcome"] == "done" else 1


def raise_interrupt(number, frame):
    raise KeyboardInterrupt


def command_start(scheduler, lock, stop=None):
    config = scheduler.config
    try:
        lock.acquire()
    except LockHeld as problem:
        complain(str(problem))
        return 1
    previous = {}
    number = getattr(signal, "SIGTERM", None)
    if number is not None:
        try:
            previous[number] = signal.signal(number, raise_interrupt)      # a plain `kill` stops it cleanly too
        except (ValueError, OSError):
            pass
    try:
        say_source(config)
        say("Scheduler started for %s. Time zone %s. Press Ctrl+C to stop it." % (config.day, config.timezone))
        for job in config.jobs:
            say("  %s at %s on %s: %s" % (job.name, job.at, ", ".join(DAY_NAMES[i] for i in config.weekdays),
                                          ", ".join(steps_of(config, job))))
        say(scheduler.next_text())
        say("It never approves, confirms or sends anything. A job that is more than %d minutes late is logged as "
            "missed and not run." % config.late_after_minutes)
        scheduler.loop(stop)
        return 0
    except KeyboardInterrupt:
        say()
        say("Scheduler stopped. Nothing was left running.")
        return 0
    finally:
        for number, handler in previous.items():
            try:
                signal.signal(number, handler)
            except (ValueError, OSError):
                pass
        lock.release()


def cron_days(weekdays):
    """Python weekdays (Mon=0) as cron's day-of-week field (Sun=0, Mon=1). Runs of three or more days become a range."""
    numbers = sorted({(day + 1) % 7 for day in weekdays})
    if len(numbers) == 7:
        return "*"
    parts, i = [], 0
    while i < len(numbers):
        j = i
        while j + 1 < len(numbers) and numbers[j + 1] == numbers[j] + 1:
            j += 1
        if j - i >= 2:
            parts.append("%d-%d" % (numbers[i], numbers[j]))
        else:
            parts += [str(n) for n in numbers[i:j + 1]]
        i = j + 1
    return ",".join(parts)


def cron_lines(config, root):
    """The crontab lines for the same jobs. Only text: nothing is installed.

    One line per job, and each runs `schedule now` for it: the steps go through the same runner as `./pm schedule start`, so the
    switch in config/flags.json is asked, the run is marked as one nobody watches, and its limits hold. A line never starts
    `claude -p` itself: started that way a run would skip every one of those."""
    lines = ["# Pre-market checks. The times come from %s." % config.source, "CRON_TZ=%s" % config.timezone]
    for job in config.jobs:
        lines.append("# %s: %s" % (job.name, ", ".join(steps_of(config, job))))
        lines.append("%d %d * * %s cd %s && mkdir -p runs && python3 -m premarket schedule now --job %s >> runs/cron.log 2>&1" % (
            job.minute, job.hour, cron_days(config.weekdays), quote(str(root)), quote(job.name)))
    return lines


def command_cron(scheduler):
    config = scheduler.config
    lines = cron_lines(config, scheduler.root)
    say_source(config)
    say()
    for line in lines:
        say(line)
    say()
    say("What this is")
    say("  These lines do what `%s schedule start` does, for the team's own scheduler. Nothing was installed." % PM)
    say("  Each line runs one job through the same runner, with its steps in order, and stops at the first one that fails.")
    say("  The agent is never started by a line of its own: the runner asks the switch in config/flags.json first.")
    say("  To use them, put them in the team's scheduler. For cron, run `crontab -e` and paste them.")
    say("  CRON_TZ makes cron use the time zone in the settings. If your cron does not know CRON_TZ, change the hours to")
    say("  the machine's own time zone instead.")
    if config.agent_runtime == "sdk":
        say("  Cron starts with a short PATH. Write the full path of python3 in the lines (`which python3` shows it).")
        say("  The agent needs ANTHROPIC_API_KEY (or your Bedrock or Vertex settings) in cron's own environment.")
    else:
        say("  Cron starts with a short PATH. Write the full path of python3 in the lines, and put the folder of claude on")
        say("  cron's PATH (`which python3` and `which claude` show them): the runner looks for it there.")
    say("  In production, the same steps belong in the team's scheduler about 60 minutes before each market opens, and")
    say("  one after it. Add an alert to a person when a line fails. A line never approves, confirms or sends anything.")
    return 0


def print_actions():
    say("The scheduler runs the morning by itself at set times. Pick one:")
    say("  show     the jobs and the next %d run times" % NEXT_RUNS)
    say("  now      run one job once, now (--job NAME picks it)")
    say("  start    stay open in this terminal and run each job at its time (Ctrl+C stops it)")
    say("  status   the last %d runs, and the next one" % STATUS_LINES)
    say("  cron     the crontab lines for the team's own scheduler (prints only)")
    say("Set the times in %s (copy %s to start)." % (CONFIG, EXAMPLE))


def command_schedule(args, clock=None, sleep=None, runner=None, alive=None, waiting=None, stop=None):
    """`python3 -m premarket schedule <action>`. The keyword arguments are for tests: time, sleep and steps are injected."""
    action = getattr(args, "schedule_action", None)
    if action is None:
        print_actions()
        return 0
    root = Path(getattr(args, "root", None) or commands.ROOT)
    try:
        config = load_config(root)
    except ConfigError as problem:
        complain("The schedule settings cannot be used (%s):" % problem.source)
        for line in problem.problems:
            complain("  - " + line)
        return 2
    scheduler = Scheduler(config, root, clock=clock, sleep=sleep, runner=runner, waiting=waiting)
    lock = Lock(root / LOCK, alive=alive, now=scheduler.clock)
    if action == "show":
        return command_show(scheduler)
    if config.is_example and action in ("status", "now"):
        say_source(config)
    if action == "status":
        return command_status(scheduler, lock)
    if action == "cron":
        return command_cron(scheduler)
    if action == "now":
        return command_now(scheduler, lock, getattr(args, "job", None))
    if action == "start":
        return command_start(scheduler, lock, stop)
    complain("I do not know %r." % action)
    return 2


# ---- the command line ----------------------------------------------------------------------------------------
def add_arguments(parser):
    """The actions of `schedule`, added to its parser under `python3 -m premarket`."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=str(commands.ROOT), help="the repo to use (default: this one)")
    actions = parser.add_subparsers(dest="schedule_action", metavar="ACTION")
    actions.add_parser("show", parents=[common], allow_abbrev=False, help="the jobs and the next %d run times" % NEXT_RUNS)
    now = actions.add_parser("now", parents=[common], allow_abbrev=False, help="run one job once, now")
    now.add_argument("--job", default=None, help="the job's name (default: the first job)")
    actions.add_parser("start", parents=[common], allow_abbrev=False,
                       help="stay open and run each job at its time. Ctrl+C stops it")
    actions.add_parser("status", parents=[common], allow_abbrev=False, help="the last %d runs, and the next one" % STATUS_LINES)
    actions.add_parser("cron", parents=[common], allow_abbrev=False,
                       help="print the crontab lines for the team's own scheduler (prints only)")


def add_parser(sub):
    """Register `schedule` on the subparsers of premarket/cli/cli.py: `schedule.add_parser(sub)`."""
    parser = sub.add_parser("schedule", allow_abbrev=False,
                            help="run the morning by itself at set times (show, now, start, status, cron)",
                            description="Run the morning by itself at the times in %s. A person still decides." % CONFIG)
    add_arguments(parser)
    return parser
