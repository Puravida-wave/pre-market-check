"""The engine's tools a person starts: the checks, the score and the path check in both modes, and in the sandbox alone the saved run and
making the copy again.

The engine is started the way the workshop app starts it: a new process, a list of words, no shell. A command a saved person starts has
its line on the desk log before it begins, and a second line when it did not finish: the log never says less than what happened. Each
is one entry of the App's list of processes (desk/sources/registry.py) from the moment it begins to its answer or its refusal, and its
answer carries the entry's id as `process`. The checks say each of their six steps there the moment the engine prints its line."""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from premarket.days import lock as day_lock
from premarket.practice.common import ApiError
from premarket.practice.runs import at_arguments, checks_ran, path_checked, score_made, use_saved

from desk.services.who import need_saved
from desk.services.words import PATH_CHECKED, SCORED, checks_run
from desk.sources.registry import Opened
from desk.sources.sandbox import ResetRefusedError
from desk.sources.unreadable import UnreadableError
from desk.views.desk import reset_answer

if TYPE_CHECKING:
    from desk.core.context import DeskApp

NOT_IN_REAL = "This tool works on the sandbox's copy, and the dashboard is showing the real record. Nothing was changed."
AT_IN_REAL = ("A time of day to judge the markets at is for the sandbox's copy alone: on the real record the checks run at the day's own "
              "clock. Nothing was run.")
AT_WORK = "A run of the agents is at work on %s. Wait for it to finish, or stop it, before you %s. Nothing was run."
LINE_AT_WORK = "A line typed in the Terminal is at work on %s. Wait for it to end: a line is stopped at %g minutes. Nothing ran."
STEPS_AT_WORK = "Something else is at work on %s: %s (%s). Wait for it to finish before you %s. Nothing was run."
AT_WORK_IN_THE_COPY = ("A run of the agents, a recheck, the scheduler or a line of the Terminal that this App started works in the copy. "
                       "Stop it, or let it end, first: making the copy again would take its files away while it writes them. "
                       "Nothing was reset.")
NO_RUN = "There is no run for %s yet. Run the checks first, then %s. Nothing was run."
NO_ANSWER_KEY = "%s has no answer key, so there is nothing to score its run against. Nothing was run."
RAN_AND_LEFT = "The path check ran and path.json is left as it is."    # not "Nothing was recorded": the engine had written the file
NO_STEPS = "%s The checks would not know their own steps. Nothing was run."
CHECKS_STEPS = 6           # the checks are steps 1 to 6 of workflow.json
# a step's line, as premarket/pipeline/steps.py `step_line` prints it
STEP_LINE = re.compile(r"(?P<n>[1-6]) (?P<key>[a-z]+) +(?P<summary>\S.*)")
NOT_FINISHED = "It stopped on an error before it could finish."   # a command that ended in an error that is not a refusal


def need_sandbox(app: DeskApp) -> None:
    """Refuse (403 `sandbox_only`) when the dashboard shows the real record: the tools are for the copy alone."""
    if app.sandbox is None:
        raise ApiError(403, "sandbox_only", NOT_IN_REAL)


def need_at(app: DeskApp, at: object) -> list[str]:
    """['--at', 'HH:MM'] for a time of day asked for, else []. Refuses 403 `sandbox_only` for any time asked for in real mode, and 400
    `bad_at` for one that is not HH:MM."""
    if at is None:
        return []
    if app.sandbox is None:
        raise ApiError(403, "sandbox_only", AT_IN_REAL)
    return at_arguments({"at": at})


def need_free(app: DeskApp, day: str, what: str) -> None:
    """The day's lock: one writer of a day at a time. Refuse (409 `run_in_progress`) while a run of the agents, a recheck or a scheduler job
    works on the day, or a line typed in the Terminal does, or any program holds the engine's lock of the day (premarket/days/lock.py: the
    checks, the cite check, a recheck, a job of the scheduler, whoever started them): `what` is what the person asked to do. Every change
    that starts work on a day asks it under the write lock, a line of the Terminal too, and starts its work before the lock is let go, so
    two never pass it at once."""
    if app.agent.at_work_on(day) is not None:
        raise ApiError(409, "run_in_progress", AT_WORK % (day, what))
    if app.terminal.at_work(day) is not None:
        raise ApiError(409, "run_in_progress", LINE_AT_WORK % (day, app.terminal.minutes))
    holder = app.source.work.steps_at_work(day)
    if holder is not None:
        raise ApiError(409, "run_in_progress", STEPS_AT_WORK % (day, day_lock.what_of(holder), day_lock.since_of(holder), what))


def need_run(app: DeskApp, day: str, what: str) -> None:
    """Refuse (409 `no_run`) before the checks have run on the day: `what` is what the person asked to do."""
    if not app.source.run.has_run(day):
        raise ApiError(409, "no_run", NO_RUN % (day, what))


def tracked(app: DeskApp, opened: Opened, command: Callable[[str], dict[str, Any]]) -> dict[str, Any]:
    """Run a command of this request as one entry of the App's list of processes: opened as it begins, closed with its answer (done) or
    its refusal (failed, with the refusal's sentence), and answered with the entry's id as `process`. The command is given that id, so
    what it prints can be kept there as it comes."""
    number = app.registry.hold(opened)
    try:
        answer = command(number)
    except ApiError as failure:
        app.registry.refused(number, failure.message)
        raise
    except UnreadableError as problem:
        app.registry.refused(number, str(problem))
        raise
    except Exception:
        app.registry.refused(number, NOT_FINISHED)
        raise
    app.registry.answered(number)
    return dict(answer, process=number)


def said_then_done(app: DeskApp, said: tuple[dict[str, Any], str, str], opened: Opened, command: Callable[[str], dict[str, Any]],
                   starts: str | None = None) -> dict[str, Any]:
    """Put a saved person's line on the desk log, then run the command as the process `opened` (`tracked`) and answer what it answers.
    `said` is (the person, the day, the line's words); `starts` names the work of the day's timeline the command starts (`checks`), so
    the timeline puts that work after the line. A command that does not finish leaves a second line, under the same name and day, with
    the sentence of the refusal."""
    who, day, words = said
    app.store.say(who["name"], "command", words, scenario=day, starts=starts)
    try:
        return tracked(app, opened, command)
    except ApiError as failure:
        app.store.add("person", who["name"], "blocked", failure.message, blocked=True, scenario=day)
        raise


def printed(app: DeskApp, process: str, text: str) -> None:
    """Keep what a command printed, as the answer gives it, as the output of its process."""
    for line in text.splitlines():
        app.registry.printed(process, line)


def heard_from_the_checks(app: DeskApp, process: str) -> Callable[[str], None]:
    """What hears each line the checks print as they print it: the line is kept as the process's output, and a step's line marks that
    step done with the engine's summary, heard in that printed line."""

    def heard(line: str) -> None:
        number = app.registry.printed(process, line)
        step = STEP_LINE.fullmatch(line)
        if step is not None:
            app.registry.step_done(process, int(step["n"]), step["summary"], line=number)

    return heard


def checks_steps(app: DeskApp) -> tuple[str, ...]:
    """The names of steps 1 to 6, in order, as workflow.json of the data names them. Refuses (409 `unreadable`) a workflow that cannot be
    read, before anything is said or run."""
    try:
        steps = app.source.run.workflow()["steps"]
    except UnreadableError as problem:
        raise ApiError(409, "unreadable", NO_STEPS % problem) from problem
    return tuple(step["name"] for step in sorted(steps, key=lambda step: step["n"]) if step["n"] <= CHECKS_STEPS)


def run_checks(app: DeskApp, day: str, body: dict[str, Any]) -> dict[str, Any]:
    """A saved person runs the checks, steps 1 to 6, for a day: at its own clock, or in the sandbox at a time of day written HH:MM."""
    who = need_saved(app, body)
    at = need_at(app, body.get("at"))
    need_free(app, day, "run the checks")
    opened = Opened("checks", day, who["name"], steps=checks_steps(app))

    def run(process: str) -> dict[str, Any]:
        run_id, lines = checks_ran(app, day, at=at, heard=heard_from_the_checks(app, process))
        for line in lines:      # the run's record: a step whose line was not heard as it came is done by the record's own line
            app.registry.step_done(process, line["n"], line["summary"])
        return {"ok": True, "run_id": run_id, "lines": lines}

    return said_then_done(app, (who, day, checks_run(day, at[1] if at else None)), opened, run, starts="checks")


def score_run(app: DeskApp, day: str, body: dict[str, Any]) -> dict[str, Any]:
    """A saved person scores the day's run against its answer key."""
    who = need_saved(app, body)
    need_run(app, day, "score it")
    if not app.source.days.has_answer_key(day):
        raise ApiError(409, "no_answer_key", NO_ANSWER_KEY % day)
    need_free(app, day, "score it")

    def run(process: str) -> dict[str, Any]:
        answer: dict[str, Any] = score_made(app, day, {})
        printed(app, process, answer["report"])
        return answer

    return said_then_done(app, (who, day, SCORED % day), Opened("score", day, who["name"]), run)


def check_path(app: DeskApp, day: str, body: dict[str, Any]) -> dict[str, Any]:
    """A saved person checks, from the run's log, whether the agents took the right path."""
    who = need_saved(app, body)
    need_run(app, day, "check the path")
    need_free(app, day, "check the path")

    def run(process: str) -> dict[str, Any]:
        answer = path_checked(app, day)
        printed(app, process, answer["report"])
        try:
            return dict(answer, result=app.source.run.path_check(day))
        except UnreadableError as problem:
            raise ApiError(409, "unreadable", f"{problem} {RAN_AND_LEFT}") from problem

    return said_then_done(app, (who, day, PATH_CHECKED % day), Opened("path", day, who["name"]), run)


def load_saved_run(app: DeskApp, day: str) -> dict[str, Any]:
    """Load the day's saved run, then run the number check and the path check over it. It writes the day, so it asks the day's gate first:
    the shared code's own refusal (409 `agent_busy`, the workshop app's) is then never reached here."""
    need_sandbox(app)
    need_free(app, day, "load the saved run")
    return tracked(app, Opened("saved_run", day, None), lambda _process: use_saved(app, day, {}))


def reset_sandbox(app: DeskApp, by: str) -> dict[str, Any]:
    """Make the copy again from the repo and answer when it was made, putting the line about it on the new copy's log. What was
    decided in the old copy goes with it. When the copy cannot be made, or a request is still reading the old one, the old one stays."""
    need_sandbox(app)
    if app.processes.any_at_work():
        raise ApiError(409, "run_in_progress", AT_WORK_IN_THE_COPY)

    def made_again(_process: str) -> dict[str, Any]:
        try:
            made_at = app.sandbox.reset(app.guard)
        except ResetRefusedError as refusal:
            raise ApiError(409, refusal.code, str(refusal)) from refusal
        app.store.add("person", by, "command", "made the sandbox again from the repo: what was decided in the old copy is gone")
        return reset_answer(made_at)

    return tracked(app, Opened("reset", None, by), made_again)
