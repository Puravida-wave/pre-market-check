"""Command line: python3 -m premarket steps | run | naive | checks | cite | recheck | score | judge | path | approve | confirm
                                        | set | schedule | lab | usage | handover | export | app | ready

lab puts the repo in the workshop's start state, takes a chapter out to be built by hand and loads a finished example run.
usage and handover are about whether the agent gets used.
app starts the local web app: the chapters, the run, the board and the decisions, in a browser.
ready says whether this laptop is set for the session, and gives one line to send back.
naive is the one-script alert check from the desk's notebook. set is how the desk sets a limit under its own name.
export reads a day's morning for other tools, as plain lines or with --json (premarket/sdk.py). It only reads.
"""
from __future__ import annotations

import argparse
import os
import sys

from premarket.checks import CHECKS
from premarket.report import render_console
from premarket.runner import DEFAULT_CONFIG, REPO_ROOT, scenario_problem
from premarket.steps import execute, step_line, steps_table
from premarket.timeutil import AT_ENV, clock_text


def build_parser():
    parser = argparse.ArgumentParser(prog="python -m premarket", allow_abbrev=False,
                                     description="Pre-market checks agent: code computes, the agent "
                                                 "investigates, a person approves.")
    sub = parser.add_subparsers(dest="command")

    def add_paths(p):
        p.add_argument("--inputs-dir", dest="data_dir", default="inputs",
                       help="folder with the scenario folders (default: inputs)")
        p.add_argument("--runs-dir", dest="out", default="runs",
                       help="folder for the results (default: runs)")
        p.add_argument("--config", default=str(DEFAULT_CONFIG), help="thresholds file")

    def add_phase(p):
        p.add_argument("--phase", choices=["auto", "pre-open", "post-open"], default="auto",
                       help="auto: each market from its capture time. pre-open or post-open forces every "
                            "trading market (use the same value as the run)")

    def add_at(p):
        p.add_argument("--at", type=at_argument, default=os.environ.get(AT_ENV), metavar="HH:MM",
                       help="judge every market at this time of day (UTC) instead of at its own capture time "
                            "(default: %s if it is set, which the scheduler does for a job's own time, else clock_utc in "
                            "the day's context/run_context.json, if it has one)" % AT_ENV)

    sub.add_parser("steps", allow_abbrev=False, help="show the 13 steps of the workflow")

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

    cite = sub.add_parser("cite", allow_abbrev=False,
                          help="step 10: check the agent's findings.json against the inputs and the engine")
    cite.add_argument("scenario")
    add_phase(cite)
    add_paths(cite)

    recheck = sub.add_parser("recheck", allow_abbrev=False,
                             help="step 13: run again and report what changed; with two scenarios, compare them")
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
                           help="the AI judge grades the drafts against a rubric (a person's tool: the agent cannot run it)",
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
                             help="step 12 (a person): record a decision on a draft. Nothing is sent.")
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

    ready = sub.add_parser("ready", allow_abbrev=False,
                           help="is this laptop set for the session? (a person's tool: the agent cannot run it)")
    add_root(ready)

    from premarket.schedule import add_parser as add_schedule_parser
    add_schedule_parser(sub)
    return parser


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
    if command == "run":
        return command_run(args)
    if command == "naive":
        from premarket.naive import command_naive
        return command_naive(args)
    if command == "checks":
        return command_checks()
    if command == "cite":
        from premarket.verify import command_cite
        return command_cite(args)
    if command == "recheck":
        from premarket.diffing import command_recheck
        return command_recheck(args)
    if command == "score":
        from premarket.score import command_score
        return command_score(args)
    if command == "judge":
        from premarket.judge import command_judge
        return command_judge(args)
    if command == "path":
        from premarket.path import command_path
        return command_path(args)
    if command == "approve":
        from premarket.approve import command_approve
        return command_approve(args)
    if command == "confirm":
        from premarket.approve import command_confirm
        return command_confirm(args)
    if command == "set":
        from premarket.settings import command_set
        return command_set(args)
    if command == "lab":
        from premarket.lab import command_lab
        return command_lab(args)
    if command == "app":
        from premarket.server import command_app
        return command_app(args)
    if command == "ready":
        from premarket.ready import command_ready
        return command_ready(args)
    if command in ("usage", "handover"):
        from premarket import adoption
        return getattr(adoption, "command_" + command)(args)
    if command == "schedule":
        from premarket.schedule import command_schedule
        return command_schedule(args)
    if command == "export":
        from premarket.sdk import command_export
        return command_export(args)
    parser.print_help()
    return 2


def use_colour():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ


def command_run(args):
    problem = scenario_problem(args.scenario, args.data_dir, args.config)
    if problem:
        print(problem, file=sys.stderr)
        return 2
    try:
        run = execute(args.scenario, args.data_dir, args.out, args.config, args.phase, args.until, args.at)
    except (OSError, ValueError) as problem:
        print("The run could not start: %s" % problem, file=sys.stderr)
        return 2
    print("\n".join(step_line(step) for step in run.results))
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
