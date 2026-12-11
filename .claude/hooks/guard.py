#!/usr/bin/env python3
"""Guard hook (PreToolUse): the wall behind the rules in CLAUDE.md. This file is the entry: it reads the call from stdin and hands it to
hooklib/pretooluse.py, which judges it by the rules in hooklib/rules.py. Exit code 2 blocks the call and shows the reason to the agent. Exit
code 0 lets the permission rules in .claude/settings.json decide. A call it cannot understand is blocked, and so is a hook that cannot
load its own code (exit code 1 would block nothing).

Six rules: 1. Shell: an exact list of engine commands and one test command; every ./pm call is refused, and so is every command only a person
runs. 2. Inside runs/ the agent writes its findings, its pack and its drafts; the engine writes the rest. 3. Everywhere else it writes only the
files on a short list, and never the places that belong to people. 4. It reads none of the answer keys. 5. A run nobody watches, and every
helper, reads and searches this project only. 6. A run nobody watches uses the tools in RUN_TOOLS and no other; a helper only reads.
hooklib/pretooluse.py says them in full, and .claude/hooks/README.md says how to try them.

Standard library only. Try it by hand:
  echo '{"tool_name":"Bash","tool_input":{"command":"curl example.com"}}' | python3 .claude/hooks/guard.py
"""
import os
import re
import sys

sys.dont_write_bytecode = True   # a hook leaves no .pyc beside its code: that folder is part of what a run's fingerprint hashes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from hooklib.pretooluse import main
    from hooklib.rules import ALLOWED_SHELL, DAY_COMMANDS  # noqa: F401 - the App's Terminal tests read both from this file
except Exception as error:   # noqa: BLE001 - a guard that cannot load its code must not let the call through
    if __name__ != "__main__":
        raise
    print("Blocked by the guard hook: the hook could not load its own code (%s), so it refuses by default." % type(error).__name__,
          file=sys.stderr)
    sys.exit(2)

# Four lists that premarket/review/path.py reads out of the SOURCE of this file (it never runs it): they are copies, and the lists the hook
# holds are in hooklib/rules.py. tests/hooks/test_guard.py fails when a copy and its list differ. Change both together.
NO_READ = ("evals/golden", "evals/reference", "feedback", "examples/loop", "docs/example-runs", "docs/facilitator-guide.md", "scripts/build_scenarios.py",
           "workshop/finished",
           "history",   # history.db and its sealed files, which may keep what the desk said; a folder config/history.json names instead goes here too
           "runs/held_out/scorecard.md", "runs/held_out/scorecards.json", "runs/held_out/judge.md",
           "runs/held_out/judge.json", "runs/held_out/path.md", "runs/held_out/path.json")
NO_READ_FILES = re.compile(r"runs/held_out/drafts/[^/]+\.marks\.json")
AGENT_CODE = ("premarket/checks/check_03_borrow.py", "tests/test_borrow_rule.py")       # the borrow rule of chapter 3
AGENT_BRIEFS = (".claude/skills/premarket-run/skill.md",                                 # the skill
                ".claude/agents/systems-connectivity.md", ".claude/agents/prices-positions.md",   # the four helpers
                ".claude/agents/risk-changes.md", ".claude/agents/forecasts-alphas.md")

if __name__ == "__main__":
    main(sys.stdin)
