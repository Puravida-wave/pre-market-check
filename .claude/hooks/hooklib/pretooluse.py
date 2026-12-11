"""The guard hook, PreToolUse: the wall behind the rules in CLAUDE.md.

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
     To let the agent write another file, a person adds it to the list in hooklib/rules.py. The job card is the one
     file in between: Claude may write it, but the "ask" rule in .claude/settings.json puts every edit
     to a person first, and that rule names the file by its exact spelling, so the hook lets only that spelling through. A run with
     nobody there to say yes cannot change it. A run that starts by itself writes none of the code or briefs on that
     list, because the engine and the agent's own helpers would run what it wrote with nobody to read the change, and
     not the job card either, which holds the model and the limits of the run itself.
  4. Reads: not the answer keys (a person's grades of drafts are one: evals/golden/judge_labels.json), not the
     reference answers of each day (evals/reference), not what the desk said of past drafts (feedback/, its
     pristine copies in examples/loop, and the history database that may keep it, history/), the finished chapters (workshop/finished), the finished example runs, the facilitator notes, or the scores,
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

Try it by hand:
  echo '{"tool_name":"Bash","tool_input":{"command":"curl example.com"}}' | python3 .claude/hooks/guard.py
"""
import sys

from . import activity, guard_reads, guard_shell, guard_tools, guard_writes
from .paths import project_of
from .payload import carries_a_command, is_helper, read, tool_input, tool_name, unattended
from .refusal import BLOCKED, Refusal
from .rules import READ_TOOLS, WRITE_TOOLS


def decide(call):
    """Judge one call, in the order of the rules above. Returns when the call may go on to the permission rules; raises Refusal (a
    SystemExit with exit code 2) when it may not. Any other exception is a failure of the hook itself: main turns it into a refusal."""
    tool = tool_name(call)
    args = tool_input(call)
    project = project_of(call)
    helper = is_helper(call)
    nobody = unattended()
    guard_tools.judge_tool(tool, args, project, helper, nobody)
    if carries_a_command(tool, args):
        guard_shell.judge_shell(args)
        return
    if tool in WRITE_TOOLS:
        guard_writes.judge_write(tool, args, project, nobody)
        return
    if tool in READ_TOOLS:
        guard_reads.judge_read(tool, args, project, nobody, helper)


def refuse(call, message):
    """Say no: write the call and its reason to the log, show the reason to the agent on stderr and leave with exit code 2."""
    activity.note_activity(call, True, message)   # never raises, never prints, never changes the exit code below
    print(BLOCKED + message, file=sys.stderr)
    sys.exit(2)


def check(call):
    """decide, and when it refuses: log, say why on stderr and exit with 2. Returns when the call may go on to the permission rules."""
    try:
        decide(call)
    except Refusal as refusal:
        refuse(call, refusal.message)


def main(stream):
    """The hook: read the event from this stream, judge it, and either exit with 2 or return (the call goes on to the permission rules).
    An event it cannot read, or a failure of its own, refuses too: a guard that crashes must not let the call through."""
    call = None
    try:
        call = read(stream)
        check(call)
    except SystemExit:
        raise
    except Exception as error:   # a guard that crashes must not let the call through
        refuse(call, "the hook could not judge this call (%s), so it refuses by default." % type(error).__name__)
    activity.note_activity(call, False, None)   # the call was let through to the permission rules
