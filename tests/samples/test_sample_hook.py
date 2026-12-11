"""SAMPLE 3 of 6: a hook, asked with a payload file. Copy this file to test what a hook decides about one call.

Claude Code hands a hook the call it is about to make, as JSON on standard input, and the hook answers with its exit code: 2 blocks the call and
what it wrote to standard error is shown to the agent; 0 lets the permission rules decide. A payload file is that JSON, kept as a file, so that the
call is read at a glance and a new case is a new file and no new code. The test:
  1. reads the payload file (tests/samples/payloads/, one call each);
  2. asks the real hook through `ask_the_guard`, which starts .claude/hooks/guard.py in its own process exactly as Claude Code does (nothing is
     mocked, and the hook writes nothing into runs/);
  3. checks the exit code and the words the agent is shown.
The guard's own tests, and the payloads they ask with, are in tests/hooks/ (see tests/hooks/__init__.py for how to run them).

Run only this file:  PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p "test_sample_hook.py" -v
"""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from guard_support import decide

PAYLOADS = Path(__file__).resolve().parent / "payloads"


def ask_the_guard(name):
    """Steps 1 and 2: the call in payloads/<name>.json, put to the guard. Returns (exit code, what the hook said)."""
    call = json.loads((PAYLOADS / (name + ".json")).read_text(encoding="utf-8"))
    return decide(call["tool_name"], **call["tool_input"])


class TheGuardReadingAPayload(unittest.TestCase):
    def test_a_call_that_reads_an_answer_key_is_blocked_and_the_agent_is_told_why(self):
        code, said = ask_the_guard("read_an_answer_key")
        self.assertEqual(code, 2)
        self.assertIn("evals/golden/practice.engine.json", said)
        self.assertIn("holds answers", said)

    def test_a_call_that_reads_a_data_file_is_left_to_the_permission_rules(self):
        self.assertEqual(ask_the_guard("read_a_data_file"), (0, ""))
