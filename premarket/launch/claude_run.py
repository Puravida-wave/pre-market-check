"""The one place that starts `claude -p`. The app, `./pm agent` and the scheduler all start the agent through ClaudeRun.

A run is Claude Code started in the repo folder with `-p "/premarket-run <day>"`, `--output-format stream-json --verbose`, the
model and the limits of the job card (premarket/agent/run.py) and no flag that loosens permissions. So the repo's own settings and
the guard hook stay in force. It never goes through a shell, its input is closed (nobody can answer a question), and it is marked as
a run nobody watches (PREMARKET_HEADLESS=1 and the rest of the stage's environment: premarket/launch/headless.py).

What every caller gets the same way:

  - the refusals: the switch in config/flags.json, a guard hook that does not hold (premarket/launch/headless.py) and a Claude Code too old
    for the pinned models (the minimum `./pm ready` names). Each is said in the day's status and, but for the switch, in the log,
    whoever asked;
  - a process of its own (its own session on macOS and Linux), that is stopped, and killed five seconds later when it does not
    end, by a person, by the app closing, or when it outlives the minutes the job card allows;
  - the record: every line Claude Code prints goes to agent_record.Recorder, which writes runs/<day>/agent_status.json and a line
    of runs/agent.log.jsonl when the run ends, however it ends.

What differs is only what each caller does with the lines: `./pm agent` prints them as plain sentences (premarket/launch/commands.py) and
the app turns them into the activity feed (premarket/practice/agent.py). Both are given to read().
"""
from __future__ import annotations

import os
import signal
import subprocess
import threading
import time
from pathlib import Path

from premarket.agent import record as agent_record, run as agent_run, stage as agent_stage
from premarket.launch import headless, ready
from premarket.core.atomic import parse_json
from premarket.core.textutil import lines_of

STDERR_KEEP = 20       # lines of the error stream kept for the sentence that explains a failure
KILL_AFTER = 5.0       # seconds between asking Claude Code to stop and making it stop


class ClaudeRun:
    """One run of `claude -p`. Build it, ask guard_refusal(), start() it, read() what it prints, then finish().

    argv: the whole command, program first (premarket/launch/commands.py builds it, with the model and the limits).
    day and mode ("run" or "recheck"): what the agent works on, which its record and its status are written for.
    settings: the job card's run settings. extra_env: what the command is started with besides this process's environment
    ({"PREMARKET_AT": "13:30"}). runs: the runs folder when it is not root/runs. version_of(program): `claude --version` as
    (major, minor, patch), or None when it cannot be told. It is asked once, before the run: a Claude Code that is too old is
    refused, and the record has a version even when the run's own start message does not say (when it does, that one wins)."""

    def __init__(self, root, argv, day, mode, settings, extra_env=None, runs=None, version_of=None):
        self.root = Path(root)
        self.argv = list(argv)
        self.day, self.mode, self.settings = day, mode, settings
        self.extra_env = dict(extra_env or {})
        self.runs = runs
        self.version_of = version_of
        self.recorder = agent_record.Recorder(self.root, day, mode, "cli", settings, runs=runs)
        self.version = None            # what version_of said, once it was asked
        self._asked = False
        self.process = None
        self.stopping = False          # a person (or the app closing) asked it to stop
        self.out_of_time = False       # it outlived the minutes the job card allows
        self.stderr = []               # the last lines of the error stream
        self._timer = None
        self._killer = None
        self._errors = None
        self._began = None

    # ---- before it starts ------------------------------------------------------------------------------
    def begin(self):
        """Say, on the board, that the agent was asked for and has not finished."""
        self.recorder.begin()

    def switch_refusal(self):
        """The sentence for why the agent must not start: the switch in config/flags.json is off, or cannot be read. None when it
        may. When it is off, the day's status says `off`."""
        return agent_stage.stay_off(self.root, self.day, self.runs)

    def claude_version(self):
        """(major, minor, patch) of the Claude Code this run would start, or None when it cannot be told or nobody asked."""
        if not self._asked and self.version_of is not None:
            self.version, self._asked = self.version_of(self.argv[0]), True
        return self.version

    def version_refusal(self):
        """The sentence for why the agent must not start: this Claude Code is older than the pinned models need (the sentence and
        the minimum are `./pm ready`'s). None when it is new enough, or when it cannot be told: the run then says so itself. A run
        that did not start is on the record as one the agent could not do, and the day's status says `unavailable`."""
        found = self.claude_version()
        if found is None:
            return None
        level, sentence, _ = ready.check_claude_version(self.argv[0], lambda program: found)
        if level != ready.FIX:
            return None
        self.recorder.finish(127, sentence)
        return sentence

    def guard_refusal(self, guard_check=headless.guard_problem):
        """The sentence for why the agent must not start: the guard hook does not hold. None when it does. A run that did not start
        is on the record as one that failed to."""
        problem = guard_check(self.root)
        if problem:
            self.recorder.finish(2, problem)
        return problem

    # ---- running it ------------------------------------------------------------------------------------
    def start(self):
        """Start Claude Code. Raises OSError when it cannot be started."""
        found = self.claude_version()
        if found is not None:
            self.recorder.claude_code_version = ".".join(str(number) for number in found)
        env = headless.environment(dict(os.environ, PYTHONUNBUFFERED="1", **self.extra_env))
        self.process = subprocess.Popen(
            self.argv, cwd=str(self.root), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            close_fds=True, shell=False, start_new_session=(os.name != "nt"))
        self._began = time.monotonic()
        self._timer = threading.Timer(agent_run.seconds_allowed(self.settings), self._time_is_up)
        self._timer.daemon = True
        self._timer.start()
        return self.process

    def read(self, on_line, on_error=None):
        """Give every line Claude Code prints to the record and to on_line(text, message), until its output ends.

        message is the line read as a JSON object, or None when it is not one. A line that on_line cannot make sense of is skipped:
        the run never stops because of what it reads. on_error(text) hears the lines of the error stream, from another thread."""
        self._errors = threading.Thread(target=self._read_errors, args=(on_error,), name="premarket-agent-errors", daemon=True)
        self._errors.start()
        try:
            for raw in lines_of(self.process.stdout):
                text = raw.decode("utf-8", "replace")
                message = parse(text)
                try:
                    if message is not None:
                        self.recorder.feed(message)
                    on_line(text, message)
                except Exception:   # noqa: BLE001 - a line this code cannot read is skipped, whatever it holds
                    continue
        except (OSError, ValueError):
            pass

    def _read_errors(self, on_error):
        try:
            for raw in lines_of(self.process.stderr):
                text = raw.decode("utf-8", "replace").strip()
                if text:
                    self.stderr = (self.stderr + [text])[-STDERR_KEEP:]
                    if on_error is not None:
                        on_error(text)
        except (OSError, ValueError):
            pass
        finally:
            try:
                self.process.stderr.close()
            except OSError:
                pass

    def running(self):
        return self.process is not None and self.process.poll() is None

    def stop(self, wait=False):
        """Ask it to end, and make it end five seconds later when it has not. wait=True returns once it is gone."""
        self.stopping = True
        self._signal(signal.SIGTERM)
        self._killer = threading.Timer(KILL_AFTER, self._signal, args=(getattr(signal, "SIGKILL", signal.SIGTERM),))
        self._killer.daemon = True
        self._killer.start()
        if wait:
            try:
                self.process.wait(KILL_AFTER + 1)
            except subprocess.TimeoutExpired:
                pass

    def _time_is_up(self):
        """The run outlived the minutes the job card allows: stop it. It ends as a failure, with a sentence that says why."""
        if not self.running():
            return
        self.out_of_time = True
        self._signal(signal.SIGTERM)
        self._killer = threading.Timer(KILL_AFTER, self._signal, args=(getattr(signal, "SIGKILL", signal.SIGTERM),))
        self._killer.daemon = True
        self._killer.start()

    def _signal(self, number):
        process = self.process
        if process is None or process.poll() is not None:
            return
        try:
            if os.name != "nt":
                os.killpg(process.pid, number)
            else:
                process.terminate()
        except (ProcessLookupError, PermissionError, OSError):
            pass

    # ---- when it ends ----------------------------------------------------------------------------------
    def finish(self):
        """Wait for it to end and write the record and the status. Returns the exit code, None when it cannot be told."""
        try:
            code = self.process.wait()
        except Exception:   # noqa: BLE001
            code = None
        for timer in (self._timer, self._killer):
            if timer is not None:
                timer.cancel()
        try:
            self.process.stdout.close()
        except OSError:
            pass
        if self._errors is not None:
            self._errors.join(2)
        self.recorder.took(time.monotonic() - self._began)
        self.recorder.finish_stream(code, stopped=self.stopping, out_of_time=self.out_of_time)
        return code


def parse(text):
    """One line of what Claude Code prints, as a dict, or None when it is not a JSON object."""
    if text.lstrip()[:1] != "{":
        return None
    try:
        message = parse_json(text)
    except ValueError:
        return None
    return message if isinstance(message, dict) else None
