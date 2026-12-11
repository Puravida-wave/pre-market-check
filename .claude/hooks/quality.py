#!/usr/bin/env python3
"""Quality hook: the desk App's rules, said to the agent while it works and before it says it is done. This file is the entry: it reads
the event from stdin and hands it to hooklib/quality_decision.py, which says what the rules are (hooklib/quality_decision.py has the full
account, and .claude/hooks/README.md says how to try it).

Claude Code runs this after an edit (PostToolUse of Edit, Write, MultiEdit, NotebookEdit) and when the agent is about to stop (Stop and
SubagentStop). Exit code 2 refuses: the reason on stderr is shown to the agent, which goes on working. Exit code 0 lets the session go on.

This hook never locks a session. It is the opposite of the guard (guard.py): a quality check that cannot run, and one that cannot load its
own code, say so in one line on stderr and exit 0.

Standard library only, Python 3.9 or later. Try it by hand:
  echo '{"hook_event_name":"PostToolUse","tool_name":"Edit","tool_input":{"file_path":"app/backend/desk/main.py"}}' | python3 .claude/hooks/quality.py
"""
import os
import sys

sys.dont_write_bytecode = True   # a hook leaves no .pyc beside its code: that folder is part of what a run's fingerprint hashes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from hooklib.quality_decision import main
except Exception as error:   # noqa: BLE001 - a check that fails by itself must never lock a session
    if __name__ != "__main__":
        raise
    print("The quality check could not run (could not load its own code: %s), so it checked nothing." % type(error).__name__, file=sys.stderr)
    sys.exit(0)

if __name__ == "__main__":
    main(sys.stdin)
