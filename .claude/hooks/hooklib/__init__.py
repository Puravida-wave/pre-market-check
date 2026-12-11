"""hooklib: what the hooks of .claude/hooks/ are made of. Standard library only, no install, Python 3.9 or later.

The three scripts next to this folder (guard.py, quality.py, stop.py) are thin entries: each reads the event Claude Code sends on stdin, calls
this package and exits. The decisions are here, one module for each area, and the rules the guard holds are data in rules.py. No module keeps
state: what a function needs it is given, and what a hook remembers is written to a file (the activity log, a note in the temporary folder).

  payload.py        the event Claude Code sends, and who is calling
  paths.py          a path inside the project: relative, letter case folded
  activity.py       the log line the guard and the stop check write to runs/.activity.jsonl
  rules.py          the guard's rules as data
  refusal.py        how a decision says no
  guard_*.py        the guard's decisions: tools and helpers, shell, writes, reads and searches; pretooluse.py puts them in order
  stop_*.py         the stop check: what the session wrote, what is unfinished, the number check; stop_decision.py decides
  quality_*.py      the quality check: the App's code, the rules, the gates, the note; quality_decision.py decides

README.md in .claude/hooks/ says, for each hook, what it is wired to, what it allows and refuses, and how to try it.
"""
