"""What Claude Code's stream says, read in one place (premarket/agent/stream.py), and the small text helpers the command line and the app share
(premarket/core/textutil.py)."""
from __future__ import annotations

import io
import unittest
from unittest import mock

import support
from premarket.agent import stream as agent_stream
from premarket.core import textutil
from premarket.practice import activity, common


class OneListOfToolNames(unittest.TestCase):
    def test_the_guard_hook_names_the_tools_the_way_the_app_and_the_command_line_do(self):
        guard = support.load_guard()      # the hook is a script a run starts on its own: it keeps its own copy of the names
        for name in ("SHELL_TOOLS", "WRITE_TOOLS", "READ_TOOLS", "DELEGATE_TOOLS"):
            self.assertEqual(getattr(guard, name), getattr(agent_stream, name), name)

    def test_the_sentences_for_a_file_that_was_changed_cover_every_writing_tool(self):
        self.assertEqual(set(activity.EDIT_VERBS), set(agent_stream.WRITE_TOOLS))


class WhatTheResultMessageSays(unittest.TestCase):
    def test_a_success_gives_its_time_and_its_cost(self):
        self.assertEqual(agent_stream.result_facts({"type": "result", "subtype": "success", "duration_ms": 504000, "total_cost_usd": 0.43}),
                         (False, 504.0, 0.43))

    def test_an_error_flag_or_any_subtype_but_success_is_a_failure(self):
        self.assertTrue(agent_stream.result_facts({"is_error": True})[0])
        self.assertTrue(agent_stream.result_facts({"subtype": "error_max_turns"})[0])
        self.assertFalse(agent_stream.result_facts({"subtype": "success", "is_error": False})[0])

    def test_what_it_does_not_give_is_nothing_and_a_bool_is_not_a_number(self):
        self.assertEqual(agent_stream.result_facts({}), (False, None, None))
        self.assertEqual(agent_stream.result_facts({"duration_ms": True, "total_cost_usd": "free", "cost_usd": 1.5}), (False, None, 1.5))

    def test_the_turns_are_a_whole_number_the_result_says_or_none(self):
        self.assertEqual(agent_stream.turns_of({"type": "result", "num_turns": 31}), 31)
        for message in ({}, {"num_turns": True}, {"num_turns": 2.5}, {"num_turns": "31"}, {"num_turns": -1}):
            self.assertIsNone(agent_stream.turns_of(message), message)


class WhatTheCommandLinePrintedReadBack(unittest.TestCase):
    """`./pm agent` prints the stream as plain lines (premarket/launch/commands.py); a reader of what it printed, such as the App's live log,
    tells them apart here, by the same marks the printing puts on them."""

    def test_a_call_the_agents_words_and_how_the_run_ended_are_told_apart(self):
        self.assertEqual(agent_stream.printed_line("  reads inputs/practice/borrow_check.csv"),
                         ("call", "reads inputs/practice/borrow_check.csv"))
        self.assertEqual(agent_stream.printed_line("Agent: Step 8. I looked at the borrow check."),
                         ("said", "Step 8. I looked at the borrow check."))
        self.assertEqual(agent_stream.printed_line("The agent finished (8 min 24 s, 31 turns, cost $0.43)."),
                         ("finished", "The agent finished (8 min 24 s, 31 turns, cost $0.43)."))
        self.assertEqual(agent_stream.printed_line("The agent finished."), ("finished", "The agent finished."))
        self.assertEqual(agent_stream.printed_line("The agent stopped with an error."), ("failed", "The agent stopped with an error."))

    def test_any_other_line_is_not_one_of_the_agents(self):
        for line in ("Running: claude -p \"/premarket-run practice\"", "Error: something plain", "", "   ", "The agent finished early",
                     "The agent works in this folder with the repo's own rules and guard. Press Ctrl+C to stop it."):
            self.assertIsNone(agent_stream.printed_line(line), line)


class SmallTextHelpers(unittest.TestCase):
    def test_a_time_is_said_in_the_biggest_unit_that_fits(self):
        self.assertEqual([textutil.how_long(n) for n in (45, 504, 600, 3720, 7200)], ["45 s", "8 min 24 s", "10 min", "1 h 2 min", "2 h"])

    def test_a_cut_text_ends_in_the_mark_it_was_given(self):
        self.assertEqual(textutil.clip("a  b\nc", 10), "a b c")
        self.assertEqual(textutil.clip("x" * 20, 10), "x" * 7 + "...")
        self.assertEqual(textutil.clip("x" * 20, 10, "…"), "x" * 9 + "…")
        self.assertEqual(common.clip("x" * 400), "x" * 299 + "…")      # the app shows the one-character mark

    def test_a_count_takes_its_plural_unless_it_is_one(self):
        self.assertEqual((textutil.plural(1, "turn"), textutil.plural(2, "turn"), textutil.plural(2, "box", "boxes")),
                         ("1 turn", "2 turns", "2 boxes"))

    def test_a_line_over_the_limit_is_left_out_and_the_next_one_is_read(self):
        stream = io.BytesIO(b"first\n" + b"x" * 100 + b"\nlast\n")
        with mock.patch.object(textutil, "LINE_LIMIT", 20):
            self.assertEqual(list(textutil.lines_of(stream)), [b"first\n", b"last\n"])


if __name__ == "__main__":
    unittest.main()
