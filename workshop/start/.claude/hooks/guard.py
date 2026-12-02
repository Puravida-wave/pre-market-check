#!/usr/bin/env python3
"""Guard hook: the wall behind the rules in CLAUDE.md.

Claude Code runs this before a tool call and passes the call as JSON on stdin. Exit code 2 blocks the call and
shows the reason to the agent. Exit code 0 lets the permission rules in .claude/settings.json decide. A call it
cannot understand is blocked. (Exit code 1 would block nothing.)

One kind of call never reaches it (seen live on Claude Code 2.1.333): an Edit or Write of a file in a folder a deny
rule covers, such as inputs/, is refused by Claude Code itself first, and no hook is told. That refusal is the
other wall doing its work, and it leaves no line in the log.

Two kinds of caller. A run that starts by itself (the app, ./pm, the scheduler or the SDK runner set PREMARKET_HEADLESS=1) has nobody
to ask: it is held to the tools a run uses, to this project's own folders, and to the four named helpers. A person's own session in
this folder (no mark) keeps its own tools and its own questions: the participants build with Claude Code here. A call made by one of
the lead's helpers (the event carries an agent id) is restricted in both: it reads and searches inside this project, and does nothing else.

Six rules:
  1. Shell: an exact list of engine commands and one test command. Deciding is a person's job, so these are not on
     it: `approve`, `confirm` and `set` (the desk's limits), `schedule` (when it runs), and anything that acknowledges
     an alert, resubscribes a feed, fails over an engine or unpauses something. Nor is `score`: scoring a run against
     the answer keys is the person's test of the agent, so the agent cannot run it until its findings look right.
     `judge` is the same kind of test, of how the drafts read, so it is a person's too. So is `path`, which checks
     this log of the agent's own calls. The short command ./pm is not on the list at all: every ./pm call is refused,
     because ./pm starts the agent, the app and the person's own steps. The agent runs `python3 -m premarket`, spelled `python3` or `python`.
  2. Inside runs/: the agent writes its findings, its pack and its drafts. The engine writes the rest.
  3. Everywhere else the agent may write only the files listed below: the one check and the one test
     built in the borrow chapter, and the skill and the four specialists. The morning's files in inputs/ are
     evidence as they arrived, and config/ holds the desk's limits and times: both belong to people, and so do the
     answer keys, the workflow, the workshop folder, the engine, its own rules and this hook.
     To let the agent write another file, a person adds it to the list here. The job card is the one
     file in between: Claude may write it, but the "ask" rule in .claude/settings.json puts every edit
     to a person first, and that rule names the file by its exact spelling, so the hook lets only that spelling through. A run with
     nobody there to say yes cannot change it. A run that starts by itself writes none of the code or briefs on that
     list, because the engine and the agent's own helpers would run what it wrote with nobody to read the change, and
     not the job card either, which holds the model and the limits of the run itself.
  4. Reads: not the answer keys (a person's grades of drafts are one: evals/golden/judge_labels.json), not the
     reference answers of each day (evals/reference), not what the desk said of past drafts (feedback/, and its
     pristine copies in examples/loop), the finished chapters (workshop/finished), the finished example runs, the facilitator notes, or the scores,
     judge results and judge marks of the unseen day (held_out), which must stay unseen. The one new place it reads is memory/: the open issues a person
     approved. A search is refused when its folder holds one of those, or its glob names one. Paths are compared
     folded, on both sides: a different spelling of the same folder is the same folder. A place counts at any depth: a copy of the project inside
     it (a git worktree under .claude/worktrees) holds the same answers.
  5. Inside the project: a run nobody watches, and every helper, reads and searches this project only, never the folders beside it or the
     person's home folder. A search of a run nobody watches names a folder (inputs/<day>, runs/<day>): not the whole project.
  6. The tools: a run nobody watches uses the tools in RUN_TOOLS and no other, so a tool added to Claude Code tomorrow is not allowed by
     default. It starts only the helpers of .claude/agents/ (the four, less the judge). A helper reads, searches and lists, and nothing else.

Who writes the places that teach the agent: only a person. memory/, feedback/ and evals/reference/, a skill's schema.json
and examples/, the judge's definition (.claude/agents/judge.md) and the switch for the agent stage (config/flags.json) are
refused to every writing tool, in a run nobody watches and at the keyboard alike, each with its own reason below. The agent
reads memory/, a skill's schema.json and examples/, the judge's definition and the switch, and none of feedback/ or evals/reference/.

Every call it judges is also written, one JSON line each, to runs/.activity.jsonl. The app shows that log so a
person can watch the agent work. Writing it never changes a decision and never fails a call. A blocked call is
logged with its reason. A write is logged with the path as the agent spelled it (`path`) and as the hook resolved it (`resolved`: inside the
project, relative, folded), which is what the Stop hook matches. Set PREMARKET_ACTIVITY=off to switch it off.

What this hook cannot do: it cannot judge code. The check and the test the agent writes are run by
the engine, so a person reads every code change before approving it. That review is the control.

Standard library only. Try it by hand:
  echo '{"tool_name":"Bash","tool_input":{"command":"curl example.com"}}' | python3 .claude/hooks/guard.py
"""
import json
import os
import re
import stat
import sys
import time
import unicodedata

PYTHON = r"python3?"      # the allow rules in settings.json name `python` and `python3` only: python3.12 is another spelling
NAME = r"\w+"   # a scenario name: letters, digits, underscore. No paths, no globs.
DAY_COMMANDS = ("cite", "recheck", "naive")      # the engine commands that take one day
ALLOWED_SHELL = re.compile(
    PYTHON + r" -m (premarket ("
    r"steps|checks|usage|handover"
    r"|run " + NAME + r"( --until [1-6])?( --phase (auto|pre-open|post-open))?"
    r"|(" + "|".join(DAY_COMMANDS) + ") " + NAME +
    r"|recheck " + NAME + " " + NAME +
    r")|unittest discover -s tests( -p test_\w+\.py)?( -v)?)")
# Commands that act on the live systems. None of them is the agent's to run, and each says so in its own words.
PERSON_ONLY = (
    (re.compile(r"\b(?:acknowledg\w*|ack)\b", re.IGNORECASE), "Acknowledging an alert belongs to a person."),
    (re.compile(r"\bresubscribe\w*", re.IGNORECASE), "Resubscribing a feed belongs to a person."),
    (re.compile(r"\bfail[ _-]?over\b", re.IGNORECASE), "Failing over to another engine belongs to a person."),
    (re.compile(r"\bunpause\w*", re.IGNORECASE), "Unpausing anything belongs to a person."),
)
LIMITS_BELONG_TO_THE_DESK = "The limits belong to the desk. A person sets them with ./pm set."
WHEN_IT_RUNS = "When it runs is the desk's decision."
# How the engine is named in a command: `python3 -m premarket approve ...` or the short command `./pm approve ...`.
ENGINE = r"(?:\bpremarket|(?<![\w/])\.[/\\]pm\b)"
# What only a person may run, and the reason the agent is given. The first match wins.
PERSON_COMMANDS = tuple((re.compile(ENGINE + " " + words), reason) for words, reason in (
    (r"approve\b",
     "Only a named person approves. Ask them to decide the draft in the app, or to run "
     "`./pm approve <draft> --by <their name>`."),
    (r"confirm\b",
     "Only a named person confirms an explanation you wrote. Ask them to check it and run "
     "`./pm confirm <item> --by <their name>`."),
    (r"set\b", LIMITS_BELONG_TO_THE_DESK),
    (r"schedule\b", WHEN_IT_RUNS),
    (r"score\b",
     "scoring a run against the answer keys is the person's test of your work. Ask them to run "
     "`python3 -m premarket score <day>`, then read runs/<day>/scorecard.md (never held_out's)."),
    (r"judge\b",
     "grading the drafts with the AI judge is the person's test of your work, and so are its labels and "
     "its calibration. Ask them to run `python3 -m premarket judge <day>`, then read "
     "runs/<day>/judge.md (never held_out's)."),
    (r"path\b",
     "checking the path you took, from your own action log, is the person's test of your work. Ask them to run "
     "`python3 -m premarket path <day>`, then read runs/<day>/path.md (never held_out's)."),
    (r"lab (?:solve|workshop)\b",
     "copying a finished chapter or the start state into place is the person's choice. Ask them to run it."),
    (r"lab example\b",
     "loading the finished example run is the person's choice. The example holds the answers, and loading it "
     "replaces your own findings, pack and drafts. Ask them to run `python3 -m premarket lab example <day>`."),
))
# Folders and files that belong to people, with the reason the agent is given. The first match wins.
DESK_OWNS = (
    ("config/schedule.json", WHEN_IT_RUNS),
    ("config/flags.json", "Whether the agent stage runs at all is the desk's decision. A person switches it in config/flags.json."),
    ("config", LIMITS_BELONG_TO_THE_DESK),
    ("inputs", "The morning's files are evidence as they arrived. Nobody edits them."),
    ("memory", "Memory holds the open issues a person approved. The agent never writes it: a person adds an issue, and signs it."),
    ("feedback", "What the desk said of past drafts, and the changes proposed from it, are a person's to write and to decide."),
    ("evals/reference", "The reference answers of each day are the test of the agent. A person writes them."),
    (".claude/agents/judge.md", "The judge's definition is a person's. A judge the agent can edit would mark its own work."),
)
# Files of a skill that say what its answer must look like and what a good one is. Changed by a person, with a test, never by a run.
SKILL_DATA = re.compile(r"\.claude/skills/[^/]+/(schema\.json|examples(/.*)?)")
SKILL_DATA_REASON = ("A skill's output format and its examples are what the agent is held to. A person changes them, with a "
                     "test and a review: the agent never edits the standard it is marked against.")
AGENT_OUTPUTS = re.compile(r"runs/(\w+)/(findings\.json|readiness_pack\.md|drafts/[^/]+\.md)")   # (the day, the file): the Stop hook reads it too
# The only files outside runs/ the agent may write. Paths are compared folded, so keep them lower case.
AGENT_CODE = ("premarket/checks/check_03_borrow.py", "tests/test_borrow_rule.py")       # the borrow rule of chapter 3
AGENT_BRIEFS = (".claude/skills/premarket-run/skill.md",                                 # the skill
                ".claude/agents/systems-connectivity.md", ".claude/agents/prices-positions.md",   # the four helpers
                ".claude/agents/risk-changes.md", ".claude/agents/forecasts-alphas.md")
# Written only after a person says yes: the "ask" rule in .claude/settings.json stops each edit for a person.
PERSON_APPROVES = ("agent.json",)                                                           # the job card
# What the agent may not read: answers a participant has not earned yet, and what the desk said about past drafts.
NO_READ = ("evals/golden", "evals/reference", "feedback", "examples/loop", "docs/example-runs", "docs/facilitator-guide.md", "scripts/build_scenarios.py",
           "workshop/finished",
           "runs/held_out/scorecard.md", "runs/held_out/scorecards.json", "runs/held_out/judge.md",
           "runs/held_out/judge.json", "runs/held_out/path.md", "runs/held_out/path.json")
# The judge's marks beside the drafts of the unseen day: files of a folder the agent writes its own drafts in, so a pattern, not a prefix.
NO_READ_FILES = re.compile(r"runs/held_out/drafts/[^/]+\.marks\.json")
MARKS_FOLDER = "runs/held_out/drafts"
COPIES = ".claude/worktrees"             # a git worktree is a whole copy of the project, answers included
WILDCARDS = re.compile(r"[*?\[{]")
HEADLESS = "PREMARKET_HEADLESS"          # set by whatever starts the agent with nobody at the keyboard
OFF = ("", "0", "false", "no", "off")
SHELL_TOOLS = ("Bash", "PowerShell", "Monitor")
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
READ_TOOLS = ("Read", "Grep", "Glob")
SEARCH_GLOB = {"Grep": "glob", "Glob": "pattern"}   # the argument of a search that names files, not text
DELEGATE_TOOLS = ("Agent", "Task")
# The tools a run nobody watches may use: what a live run uses (Bash, Read, Grep, Glob, Write, Edit, Agent), the skill, the
# task list and ToolSearch, which need no permission of their own. NotebookEdit is a writing tool like the others and is judged on its
# notebook_path: no notebook is among the files a run writes, so it can only be refused, with the reason for the place. Every other name
# is refused. tests/test_guard_limits.py holds that every tool premarket/agent_run.py ALLOWED_TOOLS allows is named here.
RUN_TOOLS = ("Bash", "Write", "Edit", "MultiEdit", "NotebookEdit", "Read", "Grep", "Glob", "Agent", "Task", "Skill", "ToolSearch",
             "TodoWrite", "TaskCreate", "TaskGet", "TaskList", "TaskUpdate")
NOT_HELPERS = ("judge",)                # in .claude/agents/ but not the lead's: ./pm judge and the app start it, never the agent
COUNT_WORDS = {0: "no", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
PATH_ARGUMENTS = {"NotebookEdit": "notebook_path"}  # the argument a writing tool acts on; every other one acts on file_path
ACTIVITY_LOG = ("runs", ".activity.jsonl")
ACTIVITY_MAX_BYTES = 20 * 1024 * 1024   # a log this big stops growing: it is a view, not a record
ACTIVITY_ROOM = 256 * 1024              # the Stop hook's own lines may pass the limit by this much, so it can still count its holds
ACTIVITY_OFF = ("off", "0", "false", "no")
THE_CALL = None                         # the call being judged, so block() can log it with its reason


def block(message):
    note_activity(THE_CALL, True, message)   # never raises, never prints, never changes the exit code below
    print("Blocked by the guard hook: " + message, file=sys.stderr)
    sys.exit(2)


def fold(path):
    """Some file systems ignore case and letter forms, so compare the folded path."""
    return unicodedata.normalize("NFKC", path).casefold()


def check(call):
    tool = call.get("tool_name", "")
    tool = tool if isinstance(tool, str) else ""
    args = call.get("tool_input") or {}
    project = project_of(call)
    helper = is_helper(call)
    nobody = unattended()

    if tool.startswith("mcp__"):
        block("connectors are switched off in this repo. The agent reads files and runs the engine, nothing else.")

    # A helper reads, searches and lists. It writes nothing, runs nothing and starts no helper, in every mode.
    if helper and tool not in READ_TOOLS:
        block("A helper only reads: it cannot write a file, run a command or start another helper, so tell the lead what you found and let "
              "the lead do the rest.")

    # A run nobody watches has nobody to ask, so it uses the tools it needs and no other: a tool nobody has judged is refused.
    if nobody and tool not in RUN_TOOLS:
        block("a run that nobody watches does not use the %s tool: it reads and searches this project, writes its own files, runs the "
              "engine and hands work to its four helpers. Ask a person if you need more." % (tool or "unnamed"))

    if tool in DELEGATE_TOOLS and nobody:
        named = helper_names(project)
        if args.get("subagent_type") not in named:
            asked = args.get("subagent_type")
            block("Only the %s named helpers may be started (%s), and %s is not one of them. Start one of them by name." % (
                COUNT_WORDS.get(len(named), len(named)), ", ".join(named) or "none",
                "'%s'" % asked if isinstance(asked, str) and asked else "no helper"))

    # Any tool that carries a command is treated as a shell, whatever it is called.
    if tool in SHELL_TOOLS or (tool not in WRITE_TOOLS + READ_TOOLS and "command" in args):
        command = (args.get("command") or "").strip()
        for pattern, reason in PERSON_ONLY + PERSON_COMMANDS:
            if pattern.search(command):
                block(reason)
        if not ALLOWED_SHELL.fullmatch(command):
            block("only the engine commands may run: 'python3 -m premarket steps|checks', "
                  "'python3 -m premarket run|%s <day>', 'usage', 'handover' and "
                  "'python -m unittest discover -s tests'. `run <day>` also takes `--until 1` to `--until 6`. Nothing may "
                  "follow a command: no `2>&1`, no pipe, no `;` and no `&&`. " % "|".join(DAY_COMMANDS) +
                  "Ask a person to run anything else. Command was: " + command[:200])
        return

    if tool in WRITE_TOOLS:
        path = written_path(tool, args)
        relative = inside(project, path)
        if relative is None:
            block("The agent writes inside this project only. Path was: " + path)
        if relative == "runs" or relative.startswith("runs/"):
            if not AGENT_OUTPUTS.fullmatch(relative):
                block("inside runs/ the agent writes only findings.json, readiness_pack.md and "
                      "drafts/<owner>.md. The engine writes everything else. Path was: " + path)
            return
        if relative in AGENT_CODE or relative in AGENT_BRIEFS:
            if nobody:
                block("a run that nobody watches does not change the check, its test, the skill or the helpers' briefs. "
                      "The engine and the agent would run them with nobody to read the change. A person builds them "
                      "in Claude Code. Path was: " + path)
            return
        for folder, reason in DESK_OWNS:
            if relative == folder or relative.startswith(folder + "/"):
                block(reason)
        if SKILL_DATA.fullmatch(relative):
            block(SKILL_DATA_REASON)
        # The "ask" rule names agent.json by its exact spelling, so only that spelling goes through to it: AGENT.JSON, and the project
        # folder in other letters, are the same file on a disk that ignores case and are not what the rule names.
        if relative in PERSON_APPROVES:
            if nobody:
                block("a run that nobody watches does not change the job card. It holds the model and the limits of the run itself, "
                      "and nobody is there to say yes. Path was: " + path)
            if not is_the_card(project, path, relative):
                block("Write the job card as agent.json, exactly so and inside the project folder: the question to a person is asked "
                      "for that exact file. Path was: " + path)
            return
        block("'%s' is not on the list of files the agent may write. The list is the borrow check and its "
              "test, the skill and the four helpers, the job card with a person's yes, and the agent's own "
              "findings, pack and drafts under runs/. A person changes everything else, or adds a file to the list in "
              ".claude/hooks/guard.py." % relative)

    if tool in READ_TOOLS:
        if nobody or helper:      # a person's own session keeps Claude Code's question about a folder beside the project
            stray = outside_project(project, tool, args)
            if stray:
                block("The agent reads inside this project only, and '%s' is outside it. Ask a person to bring in what you need." % stray)
        if nobody and tool in SEARCH_GLOB and names_no_folder(project, tool, args):
            block("Name the folder to search, like inputs/<day> or runs/<day>: a search of the whole project, or of a folder that holds the "
                  "answer keys, is not allowed in a run that nobody watches.")
        secret = reached_secret(project, tool, args)
        if secret:
            block("'%s' holds answers. The answer keys, the finished chapters, the finished example runs, the "
                  "facilitator notes and the unseen day's scores are for people." % secret)
        return


def unattended():
    """True when the agent was started with nobody at the keyboard: by the app, ./pm, the scheduler or the SDK runner."""
    return os.environ.get(HEADLESS, "").strip().lower() not in OFF


def is_helper(call):
    """True for a call made by one of the lead's helpers: Claude Code puts an agent id in the event of a helper's call, and in no other."""
    agent_id = call.get("agent_id")
    return isinstance(agent_id, str) and bool(agent_id.strip())


def helper_names(project):
    """The helpers a run may start: the files of .claude/agents/ (their `name:` line, else the file's name), less the judge. Sorted.
    [] when the folder is not there."""
    folder = os.path.join(project, ".claude", "agents")
    try:
        files = sorted(entry for entry in os.listdir(folder) if entry.endswith(".md"))
    except OSError:
        return []
    names = []
    for entry in files:
        name = entry[:-3]
        try:
            with open(os.path.join(folder, entry), encoding="utf-8", errors="replace") as handle:
                head = handle.read(2000)
            found = re.match(r"---\r?\n(?:.*\r?\n)*?name:[ \t]*(\S+)", head)
            name = found.group(1) if found else name
        except OSError:
            pass
        if name not in NOT_HELPERS:
            names.append(name)
    return sorted(names)


def written_path(tool, args):
    """The file a writing tool acts on: notebook_path for a notebook, file_path for the others. A call that names two different files is
    refused, because the tool and the hook could read it differently."""
    wanted = PATH_ARGUMENTS.get(tool, "file_path")
    path = args.get(wanted)
    others = [args.get(name) for name in ("file_path", "notebook_path") if name != wanted and args.get(name)]
    if not isinstance(path, str) or not path:
        block("the tool call has no file path.")
    if any(other != path for other in others):
        block("the call names two different files, so it is not clear which one it would write. Name one file.")
    return path


def is_the_card(project, path, relative):
    """True when path is the job card in the exact spelling the "ask" rule names: the project's own agent.json, letter for letter, in
    the folder as the project is spelled, with the file's name as the last word of the path (no trailing slash, no other ending)."""
    if path.replace("\\", "/").split("/")[-1] != relative:
        return False
    path = os.path.expanduser(path)
    return os.path.realpath(path if os.path.isabs(path) else os.path.join(project, path)) == os.path.join(project, relative)


def is_secret(relative):
    """A place the agent may not read, or a file inside one, at any depth of the project. relative is folded."""
    padded = "/" + relative + "/"
    return any("/" + secret + "/" in padded for secret in NO_READ) or NO_READ_FILES.search(relative) is not None


def holds_secret(relative, glob=""):
    """A folder with a place the agent may not read inside it, or on the way to one at any depth: `evals` holds evals/golden, and so does
    a folder `evals` somewhere below the project. The project itself is not asked here (names_no_folder asks, for a run nobody watches). A
    copy of the project (a worktree) holds them all. The unseen day's drafts folder holds its marks, unless the glob can only match drafts."""
    if relative in ("", "."):
        return False
    parts = relative.split("/")
    if relative == COPIES or (relative.startswith(COPIES + "/") and len(parts) <= len(COPIES.split("/")) + 1):
        return True
    if relative.endswith(MARKS_FOLDER) and not fold(glob).endswith(".md"):
        return True
    return any(parts[-size:] == secret.split("/")[:size] for secret in NO_READ for size in range(1, len(secret.split("/"))))


def literal_head(glob):
    """The folders a glob names before its first wildcard: 'evals/golden/*.json' gives 'evals/golden'."""
    head = []
    for part in glob.replace("\\", "/").split("/"):
        if WILDCARDS.search(part):
            break
        head.append(part)
    return "/".join(head)


def names_a_secret(glob):
    text = fold(glob).replace("\\", "/")
    return any(secret in text for secret in NO_READ) or "marks.json" in text and "held_out" in text


def search_places(project, tool, args):
    """(the folder a Grep or Glob looks in, and the folder its glob starts at) as project paths, '' when the call gives none. A Grep looks in
    `path` and filters by `glob`; a Glob looks in `path` for `pattern`."""
    base = args.get("path") or ""
    glob = args.get(SEARCH_GLOB[tool])
    glob = glob if isinstance(glob, str) else ""
    return base, os.path.join(base, literal_head(glob)) if glob else base


def outside_project(project, tool, args):
    """The first place a read or a search would reach that is outside the project, as given, or None."""
    if tool == "Read":
        given = args.get("file_path") or args.get("path") or ""
        return given if given and inside(project, given) is None else None
    for place in search_places(project, tool, args):
        if place and inside(project, place) is None:
            return place
    return None


def names_no_folder(project, tool, args):
    """True when a search names no folder, or only the project itself, or a folder that holds a place of answers."""
    _, start = search_places(project, tool, args)
    folder = inside(project, start)
    return folder in (None, ".") or holds_secret(folder, args.get(SEARCH_GLOB[tool]) or "")


def reached_secret(project, tool, args):
    """The first place a read or a search would reach that is not the agent's to read, or None."""
    if tool == "Read":
        relative = inside(project, args.get("file_path") or args.get("path") or "")
        return relative if relative is not None and is_secret(relative) else None
    base = args.get("path") or ""
    glob = args.get(SEARCH_GLOB[tool])
    glob = glob if isinstance(glob, str) else ""
    folder = inside(project, base)
    if folder is not None and (is_secret(folder) or holds_secret(folder, glob)):
        return folder
    if not glob:
        return None
    if names_a_secret(glob):
        return fold(glob)
    head = inside(project, os.path.join(base, literal_head(glob)))
    return head if head is not None and (is_secret(head) or holds_secret(head, glob)) else None


def inside(project, path):
    """The folded path relative to the project ('.' for the project itself), or None when it points outside it.

    Both sides are folded before they are compared: a file system that ignores case (macOS, Windows) reads a different
    spelling of a folder as the same folder, so the hook must too. A path that starts with ~ is the home folder, as the tools read it."""
    path = os.path.expanduser(path)
    target = os.path.realpath(path if os.path.isabs(path) else os.path.join(project, path))
    root, target = fold(project), fold(target)
    if os.path.commonpath([target, root]) != root:
        return None
    return os.path.relpath(target, root).replace(os.sep, "/")


def project_of(call):
    return os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or call.get("cwd") or os.getcwd())


def main():
    global THE_CALL
    try:
        call = json.load(sys.stdin)
        THE_CALL = call
        check(call)
    except SystemExit:
        raise
    except Exception as error:   # a guard that crashes must not let the call through
        block("the hook could not judge this call (%s), so it refuses by default." % type(error).__name__)
    note_activity(THE_CALL, False, None)   # the call was let through to the permission rules


# ---- the activity log: what the app shows while the agent works ---------------------------------------------
# Everything below is wrapped so that it can fail in any way and the decision above still stands.
def clip(value, limit=300):
    text = " ".join(str(value).split())
    return text if len(text) <= limit else text[:limit - 1] + "\u2026"


def hide_machine(text, project):
    """No path of this machine in the log: the project folder goes, and the home folder becomes ~."""
    text = str(text)
    roots = {project, os.path.realpath(project), os.environ.get("CLAUDE_PROJECT_DIR") or project}
    for root in sorted((r for r in roots if r and r != os.sep), key=len, reverse=True):
        text = re.sub(re.escape(root) + r"[/\\]", "", text)
        text = re.sub(re.escape(root) + r"(?![\w.\-])", ".", text)
    home = os.path.expanduser("~")
    if home and home not in (os.sep, "~"):
        text = text.replace(home, "~")
    return text


def shown_path(project, path):
    """A path as the agent asked for it, but from the project folder when it is inside it."""
    path = str(path)
    if os.path.isabs(path):
        target = os.path.realpath(path)
        if os.path.commonpath([target, project]) == project:
            return os.path.relpath(target, project).replace(os.sep, "/")
    return hide_machine(path, project)


def activity_text(tool, args, project):
    """(summary, extra fields) for one call. The summary is what a person reads first."""
    extra = {}
    if tool in DELEGATE_TOOLS:
        target, description = args.get("subagent_type"), args.get("description")
        if isinstance(target, str) and target:
            extra["subagent_type"] = clip(target, 80)
        if isinstance(description, str) and description:
            extra["description"] = clip(description, 200)
        summary = "handed work to %s" % (extra.get("subagent_type") or "a helper")
    elif tool in SHELL_TOOLS or (tool not in WRITE_TOOLS + READ_TOOLS and "command" in args):
        summary = hide_machine(clip(args.get("command") or ""), project)
    elif tool in WRITE_TOOLS + READ_TOOLS:
        path = args.get(PATH_ARGUMENTS.get(tool, "file_path")) or args.get("file_path") or args.get("notebook_path") or args.get("path") or ""
        if path:
            extra["path"] = clip(shown_path(project, path))
        if tool in WRITE_TOOLS and isinstance(path, str) and path:
            extra["resolved"] = clip(inside(project, path) or "", 300)    # where the write lands: the Stop hook goes by this, not by the spelling
        if isinstance(args.get("pattern"), str):
            extra["pattern"] = hide_machine(clip(args["pattern"], 200), project)
        summary = extra.get("path") or extra.get("pattern") or tool
    elif tool == "Skill":
        summary = clip("skill %s %s" % (args.get("skill") or "", args.get("args") or ""))
    else:
        summary = tool or "a call the hook could not read"
    return summary, extra


def activity_record(call, project, blocked, reason):
    tool = call.get("tool_name") if isinstance(call.get("tool_name"), str) else ""
    args = call.get("tool_input") if isinstance(call.get("tool_input"), dict) else {}
    summary, extra = activity_text(tool, args, project)
    named = {key: clip(call[key], 80) for key in ("agent_id", "agent_type", "subagent_type")
             if isinstance(call.get(key), str) and call.get(key)}
    if named.get("subagent_type"):
        extra.setdefault("subagent_type", named["subagent_type"])
    session = call.get("session_id") if isinstance(call.get("session_id"), str) else None
    record = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "session": session, "session_id": session,
        "tool": tool or None,
        "summary": summary,
        "blocked": bool(blocked),
        "reason": hide_machine(clip(reason, 500), project) if reason else None,
        "agent": named.get("agent_type") or named.get("subagent_type"),
    }
    if named.get("agent_id"):
        record["agent_id"] = named["agent_id"]
    if named.get("agent_type"):
        record["agent_type"] = named["agent_type"]
    if isinstance(call.get("tool_use_id"), str):
        record["call_id"] = clip(call["tool_use_id"], 80)
    record.update({key: value for key, value in extra.items() if value})
    return record


def append_activity(project, record, limit=ACTIVITY_MAX_BYTES):
    """Add one record (a dict) as one line of runs/.activity.jsonl, unless the log is `limit` bytes long. It raises on any trouble:
    callers decide what that means."""
    line = json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
    folder = os.path.join(project, ACTIVITY_LOG[0])
    os.makedirs(folder, exist_ok=True)
    # No symlink, and never wait on a pipe: a log that is not a plain file is not written.
    flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    handle = os.open(os.path.join(folder, ACTIVITY_LOG[1]), flags, 0o644)
    try:
        info = os.fstat(handle)
        if stat.S_ISREG(info.st_mode) and info.st_size < limit:
            os.write(handle, line.encode("utf-8"))
    finally:
        os.close(handle)


def note_activity(call, blocked, reason):
    """Append one line to runs/.activity.jsonl. Whatever goes wrong here, the caller never hears of it."""
    try:
        if os.environ.get("PREMARKET_ACTIVITY", "").strip().lower() in ACTIVITY_OFF:
            return
        call = call if isinstance(call, dict) else {}
        project = project_of(call)
        append_activity(project, activity_record(call, project, blocked, reason))
    except Exception:   # noqa: BLE001 - a log must never change what the hook decides
        pass


if __name__ == "__main__":
    main()
