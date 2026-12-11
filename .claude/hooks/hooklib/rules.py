"""The guard's rules as data: the tool names, the exact list of shell commands, the commands only a person runs, the places that belong to
people, the files the agent may write and the places it may not read. Standard library only. Nothing here runs and nothing here changes:
every name is a tuple, a string, a compiled pattern or a read-only mapping. The decisions that use them are in the guard_* modules.

To let the agent write one more file, or to wall one more place, a person edits this file and nothing else of hooklib. Two things stand
beside it for now: the four lists that premarket/review/path.py reads out of the source of guard.py (NO_READ, NO_READ_FILES, AGENT_CODE and
AGENT_BRIEFS are copied there, and tests/hooks/test_guard.py holds the copies equal to these), and the engine's own file paths, which are
named in one place below (AGENT_CODE).
"""
import re
from types import MappingProxyType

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
# These are the only lines of hooklib that name a file of the engine (premarket/): when the engine moves into subfolders, this is the one edit.
AGENT_CODE = ("premarket/checks/check_03_borrow.py", "tests/test_borrow_rule.py")       # the borrow rule of chapter 3
AGENT_BRIEFS = (".claude/skills/premarket-run/skill.md",                                 # the skill
                ".claude/agents/systems-connectivity.md", ".claude/agents/prices-positions.md",   # the four helpers
                ".claude/agents/risk-changes.md", ".claude/agents/forecasts-alphas.md")
# Written only after a person says yes: the "ask" rule in .claude/settings.json stops each edit for a person.
PERSON_APPROVES = ("agent.json",)                                                           # the job card
# What the agent may not read: answers a participant has not earned yet, and what the desk said about past drafts.
NO_READ = ("evals/golden", "evals/reference", "feedback", "examples/loop", "docs/example-runs", "docs/facilitator-guide.md", "scripts/build_scenarios.py",
           "workshop/finished",
           "history",   # history.db and its sealed files, which may keep what the desk said; a folder config/history.json names instead goes here too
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
SEARCH_GLOB = MappingProxyType({"Grep": "glob", "Glob": "pattern"})   # the argument of a search that names files, not text
DELEGATE_TOOLS = ("Agent", "Task")
# The tools a run nobody watches may use: what a live run uses (Bash, Read, Grep, Glob, Write, Edit, Agent), the skill, the
# task list and ToolSearch, which need no permission of their own. NotebookEdit is a writing tool like the others and is judged on its
# notebook_path: no notebook is among the files a run writes, so it can only be refused, with the reason for the place. Every other name
# is refused. tests/hooks/test_guard_limits.py holds that every tool premarket/agent/run.py ALLOWED_TOOLS allows is named here.
RUN_TOOLS = ("Bash", "Write", "Edit", "MultiEdit", "NotebookEdit", "Read", "Grep", "Glob", "Agent", "Task", "Skill", "ToolSearch",
             "TodoWrite", "TaskCreate", "TaskGet", "TaskList", "TaskUpdate")
NOT_HELPERS = ("judge",)                # in .claude/agents/ but not the lead's: ./pm judge and the app start it, never the agent
COUNT_WORDS = MappingProxyType({0: "no", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"})
PATH_ARGUMENTS = MappingProxyType({"NotebookEdit": "notebook_path"})  # the argument a writing tool acts on; every other one acts on file_path
