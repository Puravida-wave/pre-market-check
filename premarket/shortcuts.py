"""Short commands for people who do not write code.

    ./pm                   the menu
    ./pm run               the checks for the practice morning
    ./pm run practice --at 14:15   the same, every market judged at 14:15
    ./pm set borrow.min_approval_ratio 0.85 --by "Ana Silva"   a person sets a limit the desk owns
    ./pm morning           run, agent and cite in one go, then what waits for a person
    ./pm help approve      what a shortcut runs, in full

(`pm.cmd` on Windows. Both start `python3 -m premarket.shortcuts`.)

A shortcut is only a short name for a real command. It prints the real command ("Running: ...") before it
runs it, so people learn what it does. Nothing here is new behaviour: the checks, the cite check, the
approval gate and the guard hook are the ones the repo already has.

Rules this file keeps:
  - A person decides. approve, reject and confirm need --by with a person's name. No shortcut makes one up,
    and the scheduler (premarket/schedule.py) can only run the steps run, agent, cite, recheck and judge.
  - `lab solve`, `lab workshop` and `lab example` are the facilitator's, and `lab unbuild` is for whoever builds a chapter by
    hand. None has a short command and none is ever offered.
  - Commands run as a list of words, never through a shell. Output is flushed as it comes.
  - `review` only looks. It writes nothing.

The real commands, and starting them, are premarket/commands.py. The guard hook does not let the agent run any of it, so
only a person can.
"""
from __future__ import annotations

import argparse
import difflib
import sys
import time

from premarket.approve import PLACEHOLDER_NAMES
from premarket.commands import ROOT, Command, engine, launch, quote, step_command
from premarket.lab import PRACTICE
from premarket.reading import DAY_NAME, counts, look, waiting_text
from premarket.textutil import PM, clip, complain, how_long, say
from premarket.timeutil import clock_text

DEFAULT_DAY = PRACTICE      # the day every command uses when none is named: the morning the app shows

STEP_TITLES = {
    "run": "The code runs every check and writes the evidence sheet.",
    "agent": "The agent investigates and writes its findings and drafts. This takes about 15 minutes.",
    "cite": "Code checks every quote in the findings against the files.",
    "recheck": "The agent runs the checks again and reads only what changed.",
    "judge": "An AI grades each draft against a written rubric. Its grades are advice; a person decides.",
    "path": "Code checks from the agent's action log whether it took the right path.",
}


class UsageError(Exception):
    """The person typed something this tool cannot use. The message says what, in plain words."""


def print_waiting(root, day):
    """The end of a morning: what waits for a person. Short. ./pm review has the detail."""
    info = look(root, day)
    number = counts(info)
    say()
    if not number["drafts"] and not number["to_confirm"]:
        say("Nothing waits for a person on %s." % day)
        return
    say("Waiting for a person on %s: %s." % (day, waiting_text(number)))
    say("Nothing was approved, confirmed or sent. Look at it with: %s review %s" % (PM, day))


def review(root, day):
    """./pm review: drafts with their decision, the approval gate, and the explanations to confirm. Only looks."""
    info = look(root, day)
    say("What waits for a person on %s. This only looks: it changes nothing." % day)
    for note in info["notes"]:
        say(note)
    say()
    drafts = info["drafts"]
    if not info["has_day"]:
        say("There is no run of %s yet (runs/%s is not there). Start with: %s morning %s" % (day, day, PM, day))
        return 0
    say("Drafts (runs/%s/drafts)" % day)
    if not drafts:
        say("  None yet. The agent writes them: %s agent %s" % (PM, day))
    width = max([len(d["name"]) for d in drafts] or [0])
    for draft in drafts:
        if draft["state"] == "approved" or draft["state"] == "rejected":
            status = "%s by %s%s" % (draft["state"], draft["by"] or "?", " on %s" % draft["at"][:10] if draft["at"] else "")
        elif draft["state"] == "changed":
            status = "waiting. It changed after it was decided, so it needs a new decision."
        else:
            status = "waiting."
        if draft["state"] in ("waiting", "changed"):
            status += " The approval gate is %s." % ("closed" if draft["problems"] else "open: you can approve it")
        say("  %-*s  %s" % (width, draft["name"], status))
    waiting = [d for d in drafts if d["state"] in ("waiting", "changed")]
    reasons = {}
    for draft in waiting:
        for problem in draft["problems"]:
            reasons.setdefault(problem, []).append(draft["name"])
    if reasons:
        say()
        say("Why the gate is closed")
        for problem, names in reasons.items():      # a reason that holds only some drafts names them
            say("  - " + (problem if len(names) == len(waiting) else "%s: %s" % (", ".join(names), problem)))
    entries = info["explained"]
    say()
    if entries:
        say("Explained away by the agent. A person confirms each one before any draft is approved")
        for entry in entries:
            say("  %s (engine said %s): %s" % (entry["item_id"], entry["engine_state"], entry["state"]))
            if entry["explanation"]:
                say("      the agent says: %s" % clip(entry["explanation"], 200))
    else:
        say("The agent explained nothing away (or there is no cite check yet).")
    say()
    first_draft = next((d["name"] for d in sorted(waiting, key=lambda d: bool(d["problems"]))), None)   # one the gate is open for, if any
    first_item = next((e["item_id"] for e in entries if e["state"] == "waiting"), None)
    if first_item or first_draft:
        say("To decide, with your own name")
        if first_item:
            say("  %s confirm %s --by NAME" % (PM, quote(first_item)))
        if first_draft:
            say("  %s approve %s --by NAME" % (PM, quote(first_draft)))
            say("  %s reject %s --by NAME --why \"the reason\"" % (PM, quote(first_draft)))
    else:
        say("Nothing waits for a decision.")
    return 0


# ---- reading what a person typed -----------------------------------------------------------------------------
class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(message)


def parse(rest, positionals=(), options=(), day=True):
    """Read the words after a shortcut. positionals and options are (name, argparse keywords)."""
    parser = _Parser(prog="pm", add_help=False, allow_abbrev=False)
    if day:
        parser.add_argument("--day", default=None)
    for name, keywords in positionals:
        parser.add_argument(name, **keywords)
    for name, keywords in options:
        parser.add_argument(name, **keywords)
    return parser.parse_args(list(rest))


def the_day(args, default=DEFAULT_DAY):
    """--day, or the day given as a word, or `default`. A day is a name like practice, never a path."""
    given = getattr(args, "day_word", None)
    named = getattr(args, "day", None)
    if given and named and given != named:
        raise UsageError("Two different days were given (%s and %s). Give one." % (given, named))
    if named is not None and not named.strip():
        raise UsageError("--day needs a name like practice.")
    day = named or given or default
    if not DAY_NAME.fullmatch(day):
        raise UsageError("A day is a name like practice: letters, digits and underscore. %r is not." % day)
    return day


DAY_WORD = ("day_word", {"nargs": "?", "default": None})


def person(args):
    """The name of the person who decides. Required. Nothing here ever makes one up."""
    name = (getattr(args, "by", None) or "").strip()
    if not name:
        raise UsageError("Say who decides: --by \"your name\". Nothing was recorded.")
    if name.lower() in PLACEHOLDER_NAMES:
        raise UsageError("Put your own name after --by, not %s. Nothing was recorded." % name)
    if name.startswith("-"):
        raise UsageError("Put your own name after --by. Nothing was recorded.")
    return name


def one_word(value, what, hint):
    value = (value or "").strip()
    if not value:
        raise UsageError("Say which %s. %s" % (what, hint))
    if value.startswith("-"):
        raise UsageError("%r is not a %s. %s" % (value, what, hint))
    return value


# ---- the shortcuts -------------------------------------------------------------------------------------------
class Step:
    def __init__(self, name, command, title="", advice="", note=""):
        self.name, self.command, self.title, self.advice, self.note = name, command, title, advice, note


class Plan:
    """What a shortcut does: steps to run in order, or a local look (review). ending: list what waits afterwards."""

    def __init__(self, steps=(), local=None, ending=False, day=DEFAULT_DAY, intro=""):
        self.steps, self.local, self.ending, self.day, self.intro = list(steps), local, ending, day, intro

    def commands(self):
        return [step.command for step in self.steps]

    def shown(self):
        return [command.shown() for command in self.commands()]


def morning_step(step, day, at=None, runtime="cli"):
    flag = " --sdk" if runtime == "sdk" else ""
    installed = ("Is the Agent SDK installed, and is ANTHROPIC_API_KEY set? The lines above say how." if runtime == "sdk"
                 else "Is Claude Code installed? `%s ready` says." % PM)
    advice = {
        "run": "Check the day name (the folders in inputs/ are the days), then try again. `%s ready` checks this laptop." % PM,
        "agent": "%s `%s agent %s%s` runs just this step again." % (installed, PM, day, flag),
        "cite": "The cite check found problems in the agent's findings. Read the lines above. "
                "`%s agent %s%s` lets the agent try again." % (PM, day, flag),
        "recheck": "`%s ready` checks this laptop. `%s recheck %s%s` runs just this step again." % (PM, PM, day, flag),
        "judge": "`%s judge %s` runs just this step again." % (PM, day),
    }[step]
    note = ""
    if step in ("agent", "recheck"):
        note = "The agent works in this folder with the repo's own rules and guard. Press Ctrl+C to stop it."
    return Step(step, step_command(step, day, at, runtime), STEP_TITLES[step], advice, note)


def plan_single(step):
    def build(rest):
        args = parse(rest, positionals=[DAY_WORD])
        day = the_day(args)
        return Plan([morning_step(step, day)], day=day)
    return build


SDK_FLAG = ("--sdk", {"action": "store_true"})


def runtime_of(args):
    """sdk when --sdk was given: the agent is then started from Python through the Agent SDK, not by Claude Code."""
    return "sdk" if args.sdk else "cli"


def plan_agent(step):
    """agent and recheck, with --sdk to start the agent through the Agent SDK."""
    def build(rest):
        args = parse(rest, positionals=[DAY_WORD], options=[SDK_FLAG])
        day = the_day(args)
        return Plan([morning_step(step, day, runtime=runtime_of(args))], day=day)
    return build


def plan_run(rest):
    args = parse(rest, positionals=[DAY_WORD], options=[("--at", {"default": None})])
    day = the_day(args)
    return Plan([morning_step("run", day, time_of_day(args.at))], day=day)


def time_of_day(text):
    """--at as HH:MM, or None when it was left out. Anything else is a mistake to say so about."""
    if text is None:
        return None
    try:
        return clock_text(text)
    except ValueError as problem:
        raise UsageError(str(problem))


def plan_naive(rest):
    args = parse(rest, positionals=[DAY_WORD])
    day = the_day(args)
    return Plan([Step("naive", engine("naive", day))], day=day)


def plan_morning(rest):
    args = parse(rest, positionals=[DAY_WORD], options=[SDK_FLAG])
    day = the_day(args)
    steps = [morning_step(step, day, runtime=runtime_of(args)) for step in ("run", "agent", "cite")]
    return Plan(steps, ending=True, day=day, intro="Morning for %s: run, then agent, then cite. It stops at the first problem."
                                                   % day)


def plan_review(rest):
    args = parse(rest, positionals=[DAY_WORD])
    day = the_day(args)
    return Plan(local=lambda root: review(root, day), day=day)


def plan_confirm(rest):
    args = parse(rest, positionals=[("item", {"nargs": "?", "default": None})],
                 options=[("--by", {"default": ""}), ("--note", {"default": ""}), ("--refuse", {"action": "store_true"})])
    day = the_day(args)
    if args.item is None:        # no item: the real command lists the explanations. It records nothing.
        return Plan([Step("confirm", engine("confirm", day), advice="")], day=day)
    item = one_word(args.item, "item", "`%s review %s` lists them." % (PM, day))
    words = ["confirm", day, item, "--by", person(args)]
    if args.refuse:
        words.append("--refuse")
    if args.note.strip():
        words += ["--note", args.note.strip()]
    return Plan([Step("confirm", Command(words))], day=day)


def plan_approve(rest):
    args = parse(rest, positionals=[("draft", {"nargs": "?", "default": None})],
                 options=[("--by", {"default": ""}), ("--note", {"default": ""})])
    day = the_day(args)
    draft = one_word(args.draft, "draft", "`%s review %s` lists them." % (PM, day))
    words = ["approve", day, draft, "--by", person(args)]
    if args.note.strip():
        words += ["--note", args.note.strip()]
    return Plan([Step("approve", Command(words))], day=day)


def plan_reject(rest):
    args = parse(rest, positionals=[("draft", {"nargs": "?", "default": None})],
                 options=[("--by", {"default": ""}), ("--why", {"default": ""})])
    day = the_day(args)
    draft = one_word(args.draft, "draft", "`%s review %s` lists them." % (PM, day))
    by = person(args)
    if not args.why.strip():
        raise UsageError("Say why: --why \"the reason\". A rejection keeps its reason. Nothing was recorded.")
    return Plan([Step("reject", Command(["approve", day, draft, "--by", by, "--reject", "--note", args.why.strip()]))],
                day=day)


def plan_set(rest):
    args = parse(rest, positionals=[("key", {"nargs": "?", "default": None}), ("value", {"nargs": "?", "default": None})],
                 options=[("--by", {"default": ""}), ("--why", {"default": ""})], day=False)
    key = one_word(args.key, "setting", "For example: %s set borrow.min_approval_ratio 0.85 --by \"your name\"" % PM)
    value = one_word(args.value, "value", "A number for the limit, or none to unset it.")
    words = ["set", key, value, "--by", person(args)]
    if args.why.strip():
        words += ["--why", args.why.strip()]
    return Plan([Step("set", Command(words))])


def plan_score(rest):
    args = parse(rest, positionals=[DAY_WORD])
    day = the_day(args)
    return Plan([Step("score", engine("score", day))], day=day)


def plan_judge(rest):
    args = parse(rest, positionals=[DAY_WORD])
    day = the_day(args)
    return Plan([Step("judge", step_command("judge", day), STEP_TITLES["judge"])], day=day)


def plan_path(rest):
    args = parse(rest, positionals=[DAY_WORD])
    day = the_day(args)
    return Plan([Step("path", engine("path", day), STEP_TITLES["path"])], day=day)


def plan_plain(*words, flags=()):
    """A shortcut that is one fixed command, with a few flags a person may pass through."""
    def build(rest):
        args = parse(rest, options=list(flags), day=False)
        extra = []
        for flag, keywords in flags:
            value = getattr(args, flag.lstrip("-").replace("-", "_"))
            if keywords.get("action") == "store_true":
                if value:
                    extra.append(flag)
            elif value is not None:
                extra += [flag, str(value)]
        return Plan([Step(words[0], engine(*(list(words) + extra)))])
    return build


def plan_schedule(rest):
    return Plan([Step("schedule", engine("schedule", *rest))])


def plan_export(rest):
    args = parse(rest, positionals=[DAY_WORD], options=[("--json", {"action": "store_true"})])
    day = the_day(args)
    return Plan([Step("export", engine("export", day, *(["--json"] if args.json else [])))], day=day)


class Shortcut:
    def __init__(self, name, usage, summary, explain, plan, sample=()):
        self.name, self.usage, self.summary, self.explain, self.plan, self.sample = name, usage, summary, explain, plan, list(sample)


SHORTCUT_LIST = [
    Shortcut("app", "app", "open the app in your browser",
             "Starts the local web app on your own machine. Leave it running. Press Ctrl+C to stop it.",
             plan_plain("app", flags=[("--port", {"default": None, "type": int}), ("--no-open", {"action": "store_true"})])),
    Shortcut("ready", "ready", "check this laptop is set for the session",
             "Looks at Python, Claude Code and the files, and says READY or NOT READY. It changes nothing.",
             plan_plain("ready")),
    Shortcut("morning", "morning [day] [--sdk]", "run, agent and cite in one go",
             "Runs the three steps of the morning in order and stops at the first problem. It ends with what waits for a "
             "person. It never approves or sends anything. With --sdk the agent is started from Python through the Agent "
             "SDK.", plan_morning),
    Shortcut("run", "run [day] [--at HH:MM]", "the code checks and the evidence sheet",
             "The code runs every check and writes the evidence sheet. The agent is not involved. With --at, every "
             "market is judged at that time of day (UTC).", plan_run),
    Shortcut("naive", "naive [day]", "the one-script alert check, and what it misses",
             "The check from the desk's notebook: it keeps the alerts marked Error that nobody acknowledged, and says "
             "London is ready when there are none. It does not say what it read.", plan_naive),
    Shortcut("agent", "agent [day] [--sdk]", "the agent investigates and writes drafts",
             "Starts Claude Code in this folder. It investigates what the checks flagged and writes its findings and "
             "drafts. About 15 minutes. With --sdk it is started from Python through the Agent SDK instead (see docs/sdk.md).",
             plan_agent("agent")),
    Shortcut("cite", "cite [day]", "check every number the agent quotes",
             "Code opens every file the agent quoted and checks the number is really there.", plan_single("cite")),
    Shortcut("recheck", "recheck [day] [--sdk]", "after new files arrive: only what changed",
             "The agent runs the checks again and reads only what changed since the run before. With --sdk it is started "
             "through the Agent SDK.", plan_agent("recheck")),
    Shortcut("review", "review [day]", "what waits for a person (only looks)",
             "Lists the drafts with their decision, whether the approval gate is open, and the explanations the agent "
             "gave that a person must confirm. It changes nothing.", plan_review),
    Shortcut("confirm", "confirm ITEM --by NAME", "confirm an explanation the agent gave",
             "A person's word that the agent's explanation of a problem is right. Without ITEM it lists them.",
             plan_confirm, ["5:BorrowRunner_UBS", "--by", "Ana Silva"]),
    Shortcut("approve", "approve DRAFT --by NAME", "approve a draft (nothing is sent)",
             "A person approves the exact text of a draft. It is recorded with your name. Nothing is sent.",
             plan_approve, ["Broker.md", "--by", "Ana Silva"]),
    Shortcut("reject", "reject DRAFT --by NAME --why \"...\"", "reject a draft, with the reason",
             "A person rejects a draft and says why. It is always allowed.",
             plan_reject, ["Broker.md", "--by", "Ana Silva", "--why", "wrong owner"]),
    Shortcut("set", "set KEY VALUE --by NAME", "set a limit the desk owns, with your name",
             "A person sets the lowest share of a borrow request the desk accepts (borrow.min_approval_ratio, or none to "
             "unset it) or how long before a route is checked again (recheck.<route>, in minutes). It is recorded with "
             "your name, the time and why.", plan_set, ["borrow.min_approval_ratio", "0.85", "--by", "Ana Silva"]),
    Shortcut("score", "score [day]", "score the run against the answer key",
             "Marks the engine and the agent against the expected answers, and writes a scorecard.", plan_score),
    Shortcut("judge", "judge [day]", "an AI grades each draft against the rubric",
             "An AI judge reads the day's run and marks it.", plan_judge),
    Shortcut("path", "path [day]", "did the agent take the right path?",
             "Checks from the agent's action log whether it took the right path.", plan_path),
    Shortcut("usage", "usage", "is the agent being used?",
             "Says whether the agent is alive, dormant or never used, from what the runs left behind.",
             plan_plain("usage", flags=[("--days", {"default": None, "type": int})])),
    Shortcut("handover", "handover", "write the note for the people who run it for real",
             "Writes runs/handover.md: what each step needs before it can run for real.", plan_plain("handover")),
    Shortcut("schedule", "schedule ...", "run the morning by itself at set times",
             "The local scheduler: show, now, start, status, cron. Set the times in config/schedule.json.",
             plan_schedule, ["show"]),
    Shortcut("export", "export [day] [--json]", "pull the morning for other tools (only reads)",
             "Reads runs/<day>/ and prints the markets, the items, the findings, the drafts and what waits for a person. "
             "With --json it is one JSON document for other tools. It writes nothing and decides nothing (docs/sdk.md).",
             plan_export),
]
SHORTCUTS = {shortcut.name: shortcut for shortcut in SHORTCUT_LIST}

GROUPS = [
    ("Start", ["app", "ready"]),
    ("Run the morning", ["morning", "run", "naive", "agent", "cite", "recheck"]),
    ("A person decides", ["review", "confirm", "approve", "reject", "set"]),
    ("Check quality", ["score", "judge", "path"]),
    ("Keep it alive", ["usage", "handover", "schedule", "export"]),
]

FACILITATOR_ONLY = {"solve", "workshop", "lab", "reset", "example"}


def plan_for(name, rest=()):
    """The plan for one shortcut: the real commands it will run. Raises UsageError. This is the mapping tests check."""
    if name not in SHORTCUTS:
        raise UsageError("I do not know %r." % name)
    return SHORTCUTS[name].plan(list(rest))


# ---- the menu and the help -----------------------------------------------------------------------------------
def menu_text():
    width = max(len(s.usage) for s in SHORTCUT_LIST) + 2
    lines = ["Short commands for the pre-market agent.",
             "Each one shows the real command before it runs it, so you learn what it does.",
             "Every command works on %s, the morning the app shows, unless you name another day: %s run sample_day." % (DEFAULT_DAY, PM),
             ""]
    for title, names in GROUPS:
        lines.append(title)
        for name in names:
            shortcut = SHORTCUTS[name]
            lines.append("  %-*s%s" % (width, shortcut.usage, shortcut.summary))
        lines.append("")
    lines.append("%s help NAME shows the full command and what it does." % PM)
    lines.append("Deciding (confirm, approve, reject) always needs your own name. Nothing is ever sent from here.")
    return "\n".join(lines)


def help_text(name, root=ROOT):
    shortcut = SHORTCUTS[name]
    lines = ["%s %s" % (PM, shortcut.usage), "  " + shortcut.explain, ""]
    try:
        plan = shortcut.plan(shortcut.sample)
    except UsageError:
        plan = None
    if plan is not None and plan.local is not None:
        lines.append("It runs no command. It reads runs/%s/ (the drafts, approvals.json, confirmations.json and the "
                     "last cite check)." % plan.day)
    elif plan is not None:
        shown = [command.shown() for command in plan.commands()]
        lines.append("It runs:" if len(shown) == 1 else "It runs, in order, and stops at the first one that fails:")
        lines += ["  " + text for text in shown]
        if any(command.program == "claude" for command in plan.commands()):
            lines.append("The runner adds what keeps the run to this repo (the project's settings only, no connector the project did not name, "
                         "nothing that no rule allows) and the model and the limits of the job card. `%s agent` prints the whole command "
                         "before it starts." % PM)
        if plan.ending:
            lines.append("Then it lists what waits for a person.")
    if name in ("morning", "run", "naive", "agent", "cite", "recheck", "review", "score", "judge", "path", "export"):
        lines += ["", "Another day: %s %s sample_day (or --day sample_day)." % (PM, name)]
    return "\n".join(lines)


def suggest(word):
    return difflib.get_close_matches(word, list(SHORTCUTS) + ["help"], n=3, cutoff=0.5)


def unknown(word):
    complain("I do not know %r." % word)
    if word in FACILITATOR_ONLY:
        complain("That one is for whoever runs the session, so it has no short command.")
    else:
        close = suggest(word)
        if close:
            complain("Did you mean: %s?" % ", ".join(close))
    complain("")
    complain(menu_text())
    return 2


def command_help(rest):
    if not rest:
        say(menu_text())
        return 0
    name = rest[0]
    if name not in SHORTCUTS:
        return unknown(name)
    say(help_text(name))
    return 0


# ---- doing it -------------------------------------------------------------------------------------------------
def fail_text(plan, number, step, code):
    many = len(plan.steps) > 1
    lines = []
    if many:
        lines.append("Stopped at step %d of %d (%s): it ended with exit code %d. Nothing after it ran." % (
            number, len(plan.steps), step.name, code))
    else:
        lines.append("That ended with exit code %d." % code)
    if step.advice:
        lines.append("What to do: " + step.advice)
    if many:
        lines.append("Nothing was approved or sent.")
    return lines


def execute(plan, root=ROOT, runner=None):
    """Run a plan. Returns the exit code of the first step that failed, else 0."""
    if plan.local is not None:
        return plan.local(root)
    many = len(plan.steps) > 1
    if many and plan.intro:
        say(plan.intro)
    for number, step in enumerate(plan.steps, start=1):
        if many:
            say()
            say("Step %d of %d: %s. %s" % (number, len(plan.steps), step.name, step.title))
        elif step.note:
            say(step.note)
        started = time.monotonic()
        code = launch(step.command, root, runner)
        if code != 0:
            if many or step.advice:      # a single plain command already says what went wrong
                say()
                for line in fail_text(plan, number, step, code):
                    complain(line)
            return code
        if many:
            say("Step %d done in %s." % (number, how_long(time.monotonic() - started)))
    if plan.ending:
        print_waiting(root, plan.day)
    return 0


def main(argv=None, root=ROOT, runner=None):
    words = list(sys.argv[1:] if argv is None else argv)
    if not words or words[0] in ("-h", "--help", "menu"):
        say(menu_text())
        return 0
    name, rest = words[0], words[1:]
    if name == "help":
        return command_help(rest)
    if name not in SHORTCUTS:
        return unknown(name)
    if rest[:1] in (["-h"], ["--help"]) and name != "schedule":
        say(help_text(name))
        return 0
    try:
        plan = plan_for(name, rest)
    except UsageError as problem:
        complain(str(problem))
        complain("Try: %s help %s" % (PM, name))
        return 2
    return execute(plan, root, runner)


if __name__ == "__main__":
    sys.exit(main())

