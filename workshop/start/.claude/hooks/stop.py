#!/usr/bin/env python3
"""Stop hook: the run cannot end while its findings are unfinished. This file is the entry: it reads the event from stdin and hands it to
hooklib/stop_decision.py. Exit code 2 refuses the stop and shows the reason to the agent, which then goes on working. Exit code 0 lets the
run end. A stop check that cannot run, and one that cannot load its own code, hold the run: they must not wave it through.

Standard library only. Try it by hand:
  echo '{"session_id":"s","stop_hook_active":false}' | python3 .claude/hooks/stop.py
"""
import os
import sys

sys.dont_write_bytecode = True   # a hook leaves no .pyc beside its code: that folder is part of what a run's fingerprint hashes
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from hooklib.stop_decision import main
except Exception as error:   # noqa: BLE001 - a check that cannot run must not wave the run through
    if __name__ != "__main__":
        raise
    print("Not finished. the stop check could not run (%s), so the run is held. Say so, and stop." % type(error).__name__, file=sys.stderr)
    sys.exit(2)

if __name__ == "__main__":
    main(sys.stdin)
