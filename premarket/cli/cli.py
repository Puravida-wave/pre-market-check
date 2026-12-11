"""Command line: python3 -m premarket steps | run | naive | checks | clocks | cite | recheck | score | judge | path | approve
                                        | confirm | set | skill | schedule | lab | usage | handover | export | app | dashboard | start
                                        | ready | history

lab puts the repo in the workshop's start state, takes a chapter out to be built by hand and loads a finished example run.
usage and handover are about whether the agent gets used.
app starts the local web app: the chapters, the run, the board and the decisions, in a browser.
dashboard starts the desk dashboard: the morning, the logs and what the desk said, in a browser.
start starts Practice (app) and the App (dashboard) together, with one page that asks where you want to work.
Both start the App (app/backend: `python3 -m desk`) as a process of its own: the engine never imports the App.
ready says whether this laptop is set for the session, and gives one line to send back.
naive is the one-script alert check from the desk's notebook. set is how the desk sets a limit under its own name.
export reads a day's morning for other tools, as plain lines or with --json (premarket/sdk.py). It only reads.
skill accepts a changed skill once the eval gate passes, and lists the accepted versions (premarket/launch/skill_versions.py).
history keeps the app's records in a database that only takes new rows: sync adds them, verify checks them, seal writes them to files
that never change (premarket/ledger/history.py). run, recheck, approve, confirm, set and skill accept do a sync when they are done.
run, cite and recheck each hold the lock of their day while they work (premarket/days/lock.py): one piece of work on a day at a
time, whoever started it.
"""
from __future__ import annotations

import argparse
import os
import sys

from premarket.days import lock as day_lock
from premarket.checks import CHECKS
from premarket.pipeline.report import render_console
from premarket.pipeline.runner import DEFAULT_CONFIG, REPO_ROOT, scenario_problem
from premarket.pipeline.steps import execute, step_line, steps_table
from premarket.core.textutil import say
from premarket.core.timeutil import AT_ENV, clock_text


def build_parser():
    parser = argparse.ArgumentParser(prog="python -m premarket", allow_abbrev=False,
                                     description="Pre-market checks agent: code computes, the agent "
                                                 "investigates, a person approves.")
    sub = parser.add_subparsers(dest="command")

    def add_paths(p, config_help="thresholds file"):
        p.add_argument("--inputs-dir", dest="data_dir", default="inputs",
                       help="folder with the scenario folders (default: inputs)")
        p.add_argument("--runs-dir", dest="out", default="runs",
                       help="folder for the results (default: runs)")
        p.add_argument("--config", default=str(DEFAULT_CONFIG), help=config_help)

    def add_phase(p):
        p.add_argument("--phase", choices=["auto", "pre-open", "post-open"], default="auto",
                       help="auto: each market from its capture time. pre-open or post-open forces every "
                            "trading market (use the same value as the run)")

    def add_at(p):
        p.add_argument("--at", type=at_argument, default=os.environ.get(AT_ENV), metavar="HH:MM",
                       help="judge every market at this time of day (UTC) instead of at its own capture time "
                            "(default: %s if it is set, which the scheduler does for a job's own time, else clock_utc in "
                            "the day's context/run_context.json, if it has one)" % AT_ENV)

    sub.add_parser("steps", allow_abbrev=False, help="show the 16 steps of the workflow")

    run = sub.add_parser("run", allow_abbrev=False, help="steps 1 to 6: run all checks and write the evidence sheet")
    run.add_argument("scenario")
    run.add_argument("--until", type=int, choices=range(1, 7), metavar="N", default=6,
                     help="stop after step N (1 to 6) and print only those step lines")
    add_phase(run)
    add_at(run)
    add_paths(run)

    naive = sub.add_parser("naive", allow_abbrev=False,
                           help="the one-script alert check from the desk's notebook: unacknowledged errors, nothing else")
    naive.add_argument("scenario")
    naive.add_argument("--inputs-dir", dest="data_dir", default="inputs",
                       help="folder with the scenario folders (default: inputs)")

    sub.add_parser("checks", allow_abbrev=False, help="list the registered checks")

    clocks = sub.add_parser("clocks", allow_abbrev=False,
                            help="is each market's session on its own clock (summer time included), and does every time in the "
                                 "day's files say its time zone? Only reads.")
    clocks.add_argument("scenario")
    add_paths(clocks, config_help="a file in the config folder (default: config/thresholds.json). Only its folder is used, to find "
                                  "markets.json")

    cite = sub.add_parser("cite", allow_abbrev=False,
                          help="step 11: check the agent's findings.json against the inputs and the engine")
    cite.add_argument("scenario")
    add_phase(cite)
    add_paths(cite)

    recheck = sub.add_parser("recheck", allow_abbrev=False,
                             help="step 15: run again and report what changed; with two scenarios, compare them")
    recheck.add_argument("scenario_a")
    recheck.add_argument("scenario_b", nargs="?")
    add_phase(recheck)
    add_at(recheck)
    add_paths(recheck)

    score = sub.add_parser("score", allow_abbrev=False,
                           help="score the engine (and the agent, if findings exist) against the golden files")
    score.add_argument("scenario")
    add_phase(score)
    add_paths(score)
    score.add_argument("--golden-dir", default=str(REPO_ROOT / "evals" / "golden"))

    judge = sub.add_parser("judge", allow_abbrev=False, formatter_class=argparse.RawDescriptionHelpFormatter,
                           help="step 12: the AI judge grades the drafts against a rubric (a person's tool: the agent cannot run it)",
                           description="The AI judge grades how the drafts of a day read. It is advisory. It never grades numbers, "
                                       "states or owners.\n\n"
                                       "  judge <day>                                           grade every draft of runs/<day>/drafts/\n"
                                       "  judge run <day>                                       the same, for a day named label, calibrate or selftest\n"
                                       "  judge label <day> <draft> <criterion> pass|fail --by <name> [--note <why>]\n"
                                       "                                                        a person's own grade, kept to check the judge\n"
                                       "  judge calibrate                                       compare the judge with those grades\n"
                                       "  judge selftest                                        drafts known to be bad: the judge must fail them\n\n"
                                       "Settings: config/judge.json, next to the file given with --config. Rubric: evals/rubric.json.")
    judge.add_argument("words", nargs="*", metavar="day | label ... | calibrate | selftest",
                       help="what to do, as shown above")
    judge.add_argument("--by", default="", help="who grades (with label)")
    judge.add_argument("--note", default="", help="why, in a few words (with label)")
    judge.add_argument("--runs-dir", dest="out", default="runs", help="folder for the results (default: runs)")
    judge.add_argument("--config", default=str(DEFAULT_CONFIG), help="thresholds file; judge.json is read from the same folder")

    path = sub.add_parser("path", allow_abbrev=False,
                          help="did the agent take the right path? Code checks its action log (a person's tool: the agent cannot run it)")
    path.add_argument("scenario")
    path.add_argument("--runs-dir", dest="out", default="runs", help="folder for the results (default: runs)")
    path.add_argument("--config", default=str(DEFAULT_CONFIG), help="thresholds file; path.json is read from the same folder")

    approve = sub.add_parser("approve", allow_abbrev=False,
                             help="step 13 (a person): record a decision on a draft. Nothing is sent.")
    approve.add_argument("scenario")
    approve.add_argument("draft", help="file name of the draft in runs/<scenario>/drafts/")
    approve.add_argument("--by", required=True, help="who decides")
    approve.add_argument("--reject", action="store_true", help="record a rejection instead of an approval")
    approve.add_argument("--note", default="", help="why, in a few words")
    add_paths(approve)

    confirm = sub.add_parser("confirm", allow_abbrev=False,
                             help="a person confirms or refuses a problem the agent explained away (list them without an item)")
    confirm.add_argument("scenario")
    confirm.add_argument("item", nargs="?", help="the item id, for example 5:BorrowRunner_UBS")
    confirm.add_argument("--by", default="", help="who decides")
    confirm.add_argument("--refuse", action="store_true", help="refuse the explanation instead of confirming it")
    confirm.add_argument("--note", default="", help="why, in a few words")
    add_paths(confirm)

    set_ = sub.add_parser("set", allow_abbrev=False,
                          help="a person sets a limit the desk owns, under their own name (the agent cannot run it)")
    set_.add_argument("key", help="borrow.min_approval_ratio, or recheck.<route>, for example recheck.borrow_broker_side")
    set_.add_argument("value", help="a number above 0 and up to 1, or none to unset (borrow limit); whole minutes (recheck)")
    set_.add_argument("--by", required=True, help="who sets it")
    set_.add_argument("--why", default="", help="why, in a few words")
    set_.add_argument("--config", default=str(DEFAULT_CONFIG), help="thresholds file; routing.json is read from the same folder")

    def add_root(p):
        p.add_argument("--root", default=str(REPO_ROOT), help="the repo to read (default: this one)")

    lab = sub.add_parser("lab", allow_abbrev=False, help="the workshop's start state and finished chapters: workshop, solve, example "
                                                         "(facilitator only), and unbuild (to build a chapter by hand)")
    lab.add_argument("action", choices=["workshop", "solve", "unbuild", "example"],
                     help="workshop (put the repo in the workshop's start state), solve <chapter> (3 or 4: put its finished files "
                          "in place), or example [day] (load the finished example run). Those three are facilitator only. "
                          "unbuild <chapter> (3: take its finished files out again, to build them by hand) is for whoever builds it.")
    lab.add_argument("target", nargs="?", help="a chapter number (with solve and unbuild), or a day (with example, default practice)")
    lab.add_argument("--yes", action="store_true",
                     help="overwrite files that differ from every version the workshop ships. With workshop: also clear what the "
                          "last group left (the reset between two groups). With unbuild: also remove them. With example: replace "
                          "the agent's own findings, pack and drafts. A decision is never replaced.")
    add_root(lab)

    usage = sub.add_parser("usage", allow_abbrev=False, help="is the agent alive? writes runs/usage.md")
    usage.add_argument("--days", type=int, default=None, help="count only the last N days (default: all time)")
    add_root(usage)

    handover = sub.add_parser("handover", allow_abbrev=False,
                              help="write runs/handover.md, the note for the people who would run it for real")
    add_root(handover)

    export = sub.add_parser("export", allow_abbrev=False,
                            help="read a day's morning for other tools: markets, items, findings, drafts and what waits "
                                 "for a person (a person's tool: the agent cannot run it)")
    export.add_argument("scenario")
    export.add_argument("--json", action="store_true", help="print one JSON document, for other tools")
    add_root(export)

    app = sub.add_parser("app", allow_abbrev=False,
                         help="start the local web app (a person's tool: the agent cannot start it)")
    app.add_argument("--port", type=int, default=None,
                     help="port on 127.0.0.1 (default: 8765, or the next free one up to 8785 when 8765 is taken)")
    app.add_argument("--no-open", action="store_true", help="do not open a browser")
    app.add_argument("--root", default=".", help="the repo folder (default: the current folder)")

    dashboard = sub.add_parser("dashboard", allow_abbrev=False,
                               help="start the desk dashboard: the morning, the logs and what the desk said (a person's tool: "
                                    "the agent cannot start it)")
    dashboard.add_argument("--real", action="store_true",
                           help="show the repo's own record, and write what a person decides to it (default: a throwaway copy)")
    dashboard.add_argument("--day", default=None, help="the day it opens on (default: config/dashboard.json, else practice)")
    dashboard.add_argument("--port", type=int, default=None,
                           help="port on 127.0.0.1 (default: 8800, or the next free one up to 8820 when 8800 is taken; 0 picks a free one)")
    dashboard.add_argument("--no-open", action="store_true", help="do not open a browser")
    dashboard.add_argument("--root", default=".", help="the repo folder (default: the current folder)")

    start = sub.add_parser("start", allow_abbrev=False,
                           help="start Practice and the App together, and one page that asks where you want to work (a person's tool: "
                                "the agent cannot start it)")
    start.add_argument("--real", action="store_true",
                       help="open the App on the desk's own record, and write what a person decides to it (default: a throwaway copy)")
    start.add_argument("--day", default=None, help="the day the App opens on (default: config/dashboard.json, else practice)")
    start.add_argument("--port", type=int, default=None,
                       help="the App's port on 127.0.0.1, the page that is opened (default: 8800, or the next free one up to 8820); "
                            "Practice keeps its own, 8765 or the next free one up to 8785; 0 picks a free port for both")
    start.add_argument("--no-open", action="store_true", help="do not open a browser")
    start.add_argument("--root", default=".", help="the repo folder (default: the current folder)")

    ready = sub.add_parser("ready", allow_abbrev=False,
                           help="is this laptop set for the session? (a person's tool: the agent cannot run it)")
    add_root(ready)

    skill = sub.add_parser("skill", allow_abbrev=False,
                           help="the record of skill versions: accept a changed skill, or list its versions (a person's tool: the agent "
                                "cannot run it)")
    skill_actions = skill.add_subparsers(dest="skill_action", metavar="accept|versions", required=True)
    accept = skill_actions.add_parser("accept", allow_abbrev=False,
                                      help="accept a skill as its files are now: the eval gate runs, and the version is recorded only "
                                           "when it passes")
    accept.add_argument("skill", help="the skill's name, a folder of .claude/skills/")
    accept.add_argument("--because", required=True, help="the proposal, a file such as feedback/proposals/<date>-<skill>.md")
    accept.add_argument("--by", required=True, help="who accepts it: a person saved in config/people.json")
    add_root(accept)
    versions = skill_actions.add_parser("versions", allow_abbrev=False,
                                        help="the accepted versions of a skill (of every skill without a name), newest first")
    versions.add_argument("skill", nargs="?", default=None, help="the skill's name (default: every skill)")
    add_root(versions)

    history = sub.add_parser("history", allow_abbrev=False,
                             help="the history database: sync adds the records, verify checks them, seal writes them to files that never "
                                  "change (a person's tool: the agent cannot run it)")
    history.add_argument("action", choices=["sync", "verify", "seal"],
                         help="sync (add what runs/ and memory/ hold now), verify (is every row as it was written?) or seal (write the "
                              "rows since the last seal to a new file in the history's sealed folder)")
    add_root(history)

    from premarket.schedule.schedule import add_parser as add_schedule_parser
    add_schedule_parser(sub)
    return parser


DAY_WORK = ("run", "cite", "recheck")           # the commands that rewrite their day's files, each holding its day while it works


def days_of(args):
    """The days a command of DAY_WORK works on: its day, or both of a recheck that compares two."""
    if args.command == "recheck":
        return [day for day in (args.scenario_a, args.scenario_b) if day is not None]
    return [args.scenario]


def day_work(args):
    """Run, cite or recheck, holding the lock of each day it names while it works (premarket/days/lock.py): one piece of work on a day at
    a time, whoever started it. A day that other work holds is not worked on: what holds it goes to stderr, and the code is 2. A command
    the holder's own work started (a step of the scheduler's job, the agent inside it) goes on inside the lock its starter holds."""
    days = days_of(args)
    try:
        held = day_lock.take(args.out, days, "python3 -m premarket %s %s" % (args.command, " ".join(days)))
    except day_lock.DayBusy as busy:
        print(busy, file=sys.stderr)
        return 2
    except OSError as problem:
        print("The day's lock could not be taken in %s (%s), so nothing was run." % (args.out, problem.strerror or problem),
              file=sys.stderr)
        return 2
    with held:
        if args.command == "run":
            return synced(command_run(args), args)
        if args.command == "cite":
            from premarket.review.verify import command_cite
            return command_cite(args)
        from premarket.pipeline.diffing import command_recheck
        return synced(command_recheck(args), args)


def at_argument(text):
    """The value of --at: a time of day written HH:MM, or an error that says how to write it."""
    try:
        return clock_text(text)
    except ValueError as problem:
        raise argparse.ArgumentTypeError(str(problem))


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    command = args.command
    if command == "steps":
        print("\n".join(steps_table()))
        return 0
    if command in DAY_WORK:
        return day_work(args)
    if command == "naive":
        from premarket.core.naive import command_naive
        return command_naive(args)
    if command == "checks":
        return command_checks()
    if command == "clocks":
        from premarket.core.clocks import command_clocks
        return command_clocks(args)
    if command == "score":
        from premarket.days.score import command_score
        return command_score(args)
    if command == "judge":
        from premarket.judge.judge import command_judge
        return command_judge(args)
    if command == "path":
        from premarket.review.path import command_path
        return command_path(args)
    if command == "approve":
        from premarket.review.approve import command_approve
        return synced(command_approve(args), args)
    if command == "confirm":
        from premarket.review.approve import command_confirm
        return synced(command_confirm(args), args)
    if command == "set":
        from premarket.core.settings import command_set
        return synced(command_set(args), args)
    if command == "history":
        from premarket.ledger.history import command_history
        return command_history(args)
    if command == "skill":
        from premarket.launch.skill_versions import command_skill
        return synced(command_skill(args), args)
    if command == "lab":
        from premarket.launch.lab import command_lab
        return command_lab(args)
    if command == "app":
        from premarket.practice import command_app
        return command_app(args)
    if command in ("dashboard", "start"):
        return command_desk(args, with_practice=command == "start")
    if command == "ready":
        from premarket.launch.ready import command_ready
        return command_ready(args)
    if command in ("usage", "handover"):
        from premarket.skills import adoption
        return getattr(adoption, "command_" + command)(args)
    if command == "schedule":
        from premarket.schedule.schedule import command_schedule
        return command_schedule(args)
    if command == "export":
        from premarket.sdk import command_export
        return command_export(args)
    parser.print_help()
    return 2


APP_SERVER = REPO_ROOT / "app" / "backend"      # the App's server: started as a process of its own, never imported
APP_PYTHON = (3, 11)                            # the oldest Python the App runs on (app/backend/pyproject.toml, requires-python)
APP_PACKAGES = ("fastapi", "uvicorn")           # what the App needs that a Python does not come with
TOO_OLD = ("The App needs Python %d.%d or later and this is Python %s, so it was not started: install a newer Python (python.org), "
           "then run `%s` once and start the App with that Python (`python%d.%d -m premarket %s`).")
NO_PACKAGES = "The App needs %s, which this Python does not have, so it was not started: run `%s` once, then start it again."


def install_command(python):
    """The one command that installs the App's packages with `python`, as the README says it, with the App's folder named from here."""
    try:
        folder = os.path.relpath(str(APP_SERVER))
    except ValueError:              # Windows: another drive than this one
        folder = str(APP_SERVER)
    return '%s -m pip install -e "%s"' % (python, folder)


def desk_problem(version=None, find=None, verb="dashboard"):
    """The one sentence that says why the App cannot start with this Python, or None: a Python older than APP_PYTHON, or one without
    APP_PACKAGES. Each names the one command that installs what is missing. `version` and `find` are this Python's own unless given."""
    import importlib.util
    version = tuple(sys.version_info[:3]) if version is None else tuple(version)
    find = importlib.util.find_spec if find is None else find
    if version[:2] < APP_PYTHON:
        newer = "python%d.%d" % APP_PYTHON
        return TOO_OLD % (APP_PYTHON + (".".join(map(str, version)), install_command(newer)) + APP_PYTHON + (verb,))
    missing = [name for name in APP_PACKAGES if find(name) is None]
    if missing:
        return NO_PACKAGES % (" and ".join(missing), install_command(os.path.basename(sys.executable) or "python3"))
    return None


def desk_command(args, with_practice):
    """(the words, the environment) of the App's own command for `dashboard` and `start`: `python3 -m desk` with the same options, the
    App's server and this repo's engine first on its path, so a person sets nothing by hand."""
    words = [sys.executable, "-m", "desk", "--root", args.root]
    words += ["--real"] if args.real else []
    words += ["--day", args.day] if args.day is not None else []
    words += ["--port", str(args.port)] if args.port is not None else []
    words += ["--no-open"] if args.no_open else []
    words += ["--with-practice"] if with_practice else []
    path = [str(APP_SERVER), str(REPO_ROOT)] + ([os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else [])
    return words, dict(os.environ, PYTHONPATH=os.pathsep.join(path))


def command_desk(args, with_practice=False):
    """Start the App in the place of this program, so Ctrl+C, a plain kill and a closed terminal reach it as they reach any program, and
    its exit code is the command's. Windows has no exec that keeps the process: there the App runs as a child, and its code is returned.
    A Python the App cannot run on (desk_problem) starts nothing: its one sentence goes to stderr, and the code is 2."""
    problem = desk_problem(verb="start" if with_practice else "dashboard")
    if problem:
        print(problem, file=sys.stderr)
        return 2
    words, env = desk_command(args, with_practice)
    sys.stdout.flush()
    sys.stderr.flush()
    if os.name == "nt":
        import subprocess
        return subprocess.call(words, env=env)
    os.execve(sys.executable, words, env)


def synced(code, args):
    """The exit code of a command that wrote, after what it wrote is added to the history. A history that cannot be updated says so on
    stderr and does not change the code (premarket/ledger/history.py, catch_up). set writes under config/, skill accept under the runs folder of the
    repo it was given (skill versions only looks, so it adds nothing), and the others under the runs folder."""
    from premarket.ledger.history import catch_up
    if args.command == "set":
        return catch_up(code, config=args.config)
    if args.command == "skill":
        return catch_up(code, runs=os.path.join(args.root, "runs")) if args.skill_action == "accept" else code
    return catch_up(code, runs=args.out)


def use_colour():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ


def command_run(args):
    problem = scenario_problem(args.scenario, args.data_dir, args.config)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    try:   # each step's line is printed the moment its step is done, so a person, or the App that started it, sees the steps tick
        run = execute(args.scenario, args.data_dir, args.out, args.config, args.phase, args.until, args.at,
                      done=lambda step: say(step_line(step)))
    except (OSError, ValueError) as problem:
        print("The run could not start: %s" % problem, file=sys.stderr)
        return 2
    if args.until == 6:
        print()
        print(render_console(run.evidence, run.written, colour=use_colour()))
    return 0


def command_checks():
    print("%-4s %-30s %-8s %-22s %s" % ("ID", "Name", "SOP step", "Stream", "Files"))
    for module in CHECKS:
        files = ", ".join(module.FILES) if module.FILES else "(none: guidance only)"
        print("%-4s %-30s %-8s %-22s %s" % (module.CHECK_ID, module.NAME, module.SOP_STEP, module.STREAM, files))
    return 0
