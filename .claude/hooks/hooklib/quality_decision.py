"""The quality check: the rules of the desk App, said to the agent while it works and before it says it is done.

Claude Code runs this after an edit (PostToolUse of Edit, Write, MultiEdit, NotebookEdit) and when the agent is about to stop (Stop and
SubagentStop), and passes the event as JSON on stdin. Exit code 2 refuses: the reason on stderr is shown to the agent, which goes on working.
Exit code 0 lets the session go on. Standard library only, Python 3.9 or later (the App's rules it asks need 3.11, as app/backend does: below that
it says so and checks nothing). Set up by docs/dashboard/harness.md ("The quality hook").

This hook never locks a session. It is the opposite of the guard (guard.py), which refuses when it cannot run: a quality check that cannot
run (a file or tool is not there, an error of its own, a timeout, no room to keep its count) says so in one line on stderr and exits 0.
A file that is not the App's code, and a session that changed none, exit 0 at once and run nothing. The one lookup is for a module straight in
tests/: whether it is a helper of the App's tests depends on what those import, so the hook reads their imports first (about 0.15 s).

After an edit (part 1). When the file is the App's code, the rules that judge one file alone run on it, by the code the tests use:
  app/backend/**.py (the server, its tests, their rules)                  app/backend/tests/shape/rules/judge.py, judge_source (about 0.2 s)
  and the helpers of those tests: a module of tests/ that an App test imports (found by the rules, not listed here)
  premarket/practice/child.py (the engine's rule that it never imports the App, by the same judge)
  app/frontend/src/**  (every file, whatever its ending)                  src/rules/judge.ts, loaded by app/frontend/scripts/judge.run.mjs (about 1.5 s of CPU)
No test runner, no build, no browser. An offender exits 2 with `path:line  the rule's sentence  (what was found)`, one to a line. The rules
that read other files (a copy of the engine's code, the layout of src/shared, what a page shows) are left to part 2 and the whole run.
The TypeScript rules get EDIT_SECONDS; when they do not answer in time they are left to part 2, and the line says so.

Before stopping (part 2). When this session edited the App's code, the quick gates of scripts/check_dashboard.py run for what it edited:
`shape` for a Python file and `types` for a .ts or .tsx file (the shared library and Practice's screens, practice-web/src, are watched for
this gate alone). When one is red the stop is refused with its last lines and the sentence that
the agent may not say it is done while the check is red. The gates run once for one state of the files: when the files are as they were at
the last check (green, or let go red), nothing runs. On a busy machine (a load above BUSY_PER_CORE for each core, or QUALITY_MAX_LOAD_PER_CORE)
they are left to the whole run, and the line says so.

Loop guard, as in stop.py. A session is held at most MAX_HOLDS times (Stop and SubagentStop count together), then let go with one line, said
red, for a person to read. `stop_hook_active` says the agent went on from a hold: if the files are still as they were at that hold, nothing new
was done and the stop is let go at once, the same way. A hold is counted before it is made: a hook that cannot keep its count does not hold.
A check that turns green starts the count again.

State. The files this session edited, the state of them at the last check and the count of holds are kept in one small file in the system's
temporary folder, named by the project and the session (premarket-quality-<hash>.json). Nothing is written in the repo: the guard's log
(runs/.activity.jsonl) is the desk's record of what a run did, and this check is not part of it. A damaged note is started again.

Try it by hand:
  echo '{"hook_event_name":"PostToolUse","tool_name":"Edit","tool_input":{"file_path":"app/backend/desk/main.py"}}' | python3 .claude/hooks/quality.py"""
from __future__ import annotations

import json
import sys
from typing import Any, Dict, Optional

from .payload import event_name, read
from .quality_app import edited_file
from .quality_base import CannotRun, ROOT, STOP_EVENTS, note
from .quality_gates import GATES, busy, run_gates
from .quality_rules import judge
from .quality_state import fingerprint, keep, load_state, note_touched

MAX_HOLDS = 3
MAX_LINES = 20
HOLD = ("The dashboard checks are red, so you may not say it is done while the check is red. Fix what they name, run "
        "`python3 scripts/check_dashboard.py` and show its last lines. The last lines of the check:\n%s")
LET_GO = ("The dashboard checks are still red after %d of %d holds, so the stop was let go red. A person must read: "
          "python3 scripts/check_dashboard.py")


def after_edit(call: Dict[str, Any]) -> Optional[str]:
    """Part 1. The refusal for an edit that left an offender in a dashboard code file, or None."""
    relative = edited_file(call)
    if relative is None:
        return None
    note_touched(call, relative)
    found = judge(relative)
    if not found:
        return None
    shown = found[:MAX_LINES]
    more = ["... and %d more" % (len(found) - len(shown))] if len(found) > len(shown) else []
    return "\n".join(["%s breaks the dashboard rules (%d). Fix each before you go on:" % (relative, len(found))] + shown + more)


def settle(call: Dict[str, Any], state: Dict[str, Any], seen: str, tail: Optional[str]) -> Optional[str]:
    """The loop guard: the count of holds is kept before a hold is made. The refusal, or None when the stop is let go."""
    if tail is None:
        state.update(checked=seen, holds=0)
        keep(call, state)
        return None
    went_on_unchanged = call.get("stop_hook_active") is True and state["red"]["seen"] == seen
    state["red"] = {"seen": seen, "tail": tail}
    if went_on_unchanged or state["holds"] >= MAX_HOLDS:
        state["checked"] = seen
        keep(call, state)
        print(json.dumps({"systemMessage": LET_GO % (state["holds"], MAX_HOLDS)}))
        note(LET_GO % (state["holds"], MAX_HOLDS))
        return None
    state["holds"] += 1
    return HOLD % tail if keep(call, state) else None


def before_stop(call: Dict[str, Any]) -> Optional[str]:
    """Part 2. The refusal for a stop while the quick gates of what this session edited are red, or None."""
    state = load_state(call)
    touched = [name for name in state["touched"] if (ROOT / name).is_file()]
    gates = [key for key, suffixes in GATES if any(name.endswith(suffixes) for name in touched)]
    seen = fingerprint(touched) if gates else ""
    if not gates or seen == state["checked"]:
        return None
    if busy():
        note("The machine is busy, so the quality check left the gates (%s) to the whole run." % ", ".join(gates))
        return None
    red = state["red"]
    return settle(call, state, seen, red["tail"] if red["seen"] == seen else run_gates(gates))


def decide(call: Dict[str, Any]) -> Optional[str]:
    """The refusal for this event, or None to let it through."""
    event = event_name(call)
    if event in STOP_EVENTS:
        return before_stop(call)
    return after_edit(call) if event == "PostToolUse" else None


def main(stream: Any) -> None:
    """Decide on the event and exit: 2 with the reason on stderr to refuse, 0 in every other case, a failure of the check's own included."""
    sys.dont_write_bytecode = True
    try:
        call = read(stream)
        if not isinstance(call, dict):
            raise CannotRun("the event is not a JSON object")
        refusal = decide(call)
    except CannotRun as problem:
        note("The quality check could not run (%s), so it checked nothing." % problem)
        return
    except Exception as error:   # noqa: BLE001 - a check that fails by itself must never lock a session
        note("The quality check could not run (%s: %s), so it checked nothing." % (type(error).__name__, str(error)[:200]))
        return
    if refusal:
        note(refusal)
        sys.exit(2)
