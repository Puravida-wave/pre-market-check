"""The short commands (./pm): the menu, what each shortcut maps to, the safety rules, and the morning flow.

Nothing here starts Claude Code. The mapping is tested on the plan (the real commands a shortcut builds), the flow
with a recording runner, and the streaming with a small stand-in for `claude`. One smoke test runs ./pm for real in a
temp copy of the repo."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

import support
from support import capture
from premarket.agent import stream as agent_stream
from premarket.review import approve, gate
from premarket.launch import commands
from premarket.days import reading
from premarket.cli import shortcuts
from premarket.core import textutil
from premarket.cli.shortcuts import UsageError, plan_for
from premarket.core.textutil import PM

HOOK = support.REPO_ROOT / ".claude" / "hooks" / "guard.py"
POSIX = os.name != "nt"


def shown(name, *rest):
    return plan_for(name, rest).shown()


def launched(commands):
    """What a runner is handed for these shown commands: Claude Code also gets the stage's flags, and the model and the limits of
    the job card."""
    return [command + " %s --model claude-opus-5-5 --max-turns 100 --max-budget-usd 10" % support.STAGE if command.startswith("claude ")
            else command for command in commands]


class Recorder:
    """A stand-in for running a command: records what it was asked to run and answers with an exit code."""

    def __init__(self, codes=None):
        self.calls = []
        self.codes = dict(codes or {})

    def __call__(self, command, root):
        text = command.shown()
        self.calls.append(text)
        textutil.say("<output of %s>" % text)
        for part, code in self.codes.items():
            if part in text:
                return code
        return 0


class Menu(unittest.TestCase):
    def test_the_menu_lists_every_shortcut_in_the_order_of_the_morning(self):
        text = shortcuts.menu_text()
        last = -1
        for title, names in shortcuts.GROUPS:
            self.assertIn(title, text)
            for name in names:
                line = next((l for l in text.splitlines() if l.strip().startswith(shortcuts.SHORTCUTS[name].usage)), None)
                self.assertIsNotNone(line, name)
                self.assertGreater(text.index(line), last, name)
                last = text.index(line)
        self.assertEqual(sorted(n for _, names in shortcuts.GROUPS for n in names), sorted(shortcuts.SHORTCUTS))

    def test_the_groups_are_the_ones_the_morning_flows_through(self):
        self.assertEqual([title for title, _ in shortcuts.GROUPS],
                         ["Start", "Run the morning", "A person decides", "Check quality", "Keep it alive"])
        names = dict(shortcuts.GROUPS)
        self.assertEqual(names["Start"], ["start", "app", "dashboard", "dev", "ready"])
        self.assertEqual(names["Run the morning"], ["morning", "run", "naive", "clocks", "agent", "cite", "recheck"])
        self.assertEqual(names["A person decides"], ["review", "confirm", "approve", "reject", "set", "skill"])
        self.assertEqual(names["Check quality"], ["score", "judge", "path"])
        self.assertEqual(names["Keep it alive"], ["usage", "handover", "schedule", "export", "history"])

    def test_no_arguments_prints_the_menu(self):
        code, out, _ = capture(shortcuts.main, [])
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), shortcuts.menu_text().strip())
        for words in (["help"], ["--help"], ["menu"]):
            self.assertEqual(capture(shortcuts.main, words)[1].strip(), shortcuts.menu_text().strip(), words)

    def test_nothing_offers_a_lab_command(self):
        everything = [shortcuts.menu_text()] + [shortcuts.help_text(name) for name in shortcuts.SHORTCUTS]
        for text in everything:
            self.assertNotIn("lab solve", text)
            self.assertNotIn("lab example", text)
            self.assertNotIn("lab unbuild", text)
            self.assertNotIn("solve", text.lower().replace("resolve", ""))
        for name in ("solve", "unbuild", "workshop", "lab", "reset", "example"):
            self.assertNotIn(name, shortcuts.SHORTCUTS)
        for name in shortcuts.SHORTCUTS:
            for rest in ([], ["solve"], ["unbuild"], ["workshop"], ["example"], ["4"]):
                try:
                    plan = plan_for(name, rest)
                except UsageError:
                    continue
                for text in plan.shown():
                    self.assertNotIn("lab solve", text)
        
    def test_the_menu_says_plainly_that_a_person_decides(self):
        text = shortcuts.menu_text()
        self.assertIn("your own name", text)
        self.assertNotIn("!", text)
        self.assertNotIn(chr(0x2014), text)

    def test_help_shows_the_full_command_and_a_sentence(self):
        for name, shortcut in shortcuts.SHORTCUTS.items():
            text = shortcuts.help_text(name)
            self.assertIn("%s %s" % (PM, shortcut.usage), text, name)
            self.assertIn(shortcut.explain, text, name)
            if name not in ("review", "dev"):      # dev runs the App's own launcher: tests/unit/cli/test_dev_shortcut.py holds its command
                self.assertTrue("python3 -m premarket" in text or "claude -p" in text, name)
        self.assertIn('claude -p "/premarket-run practice"', shortcuts.help_text("agent"))
        self.assertIn("The runner adds what keeps the run to this repo", shortcuts.help_text("agent"))
        self.assertNotIn("The runner adds", shortcuts.help_text("run"))
        code, out, _ = capture(shortcuts.main, ["help", "run"])
        self.assertEqual(code, 0)
        self.assertIn("python3 -m premarket run practice", out)
        self.assertEqual(capture(shortcuts.main, ["run", "--help"])[1], out)

    def test_an_unknown_shortcut_gets_the_menu_and_a_did_you_mean(self):
        code, out, err = capture(shortcuts.main, ["rnu"])
        self.assertEqual(code, 2)
        self.assertIn("I do not know 'rnu'", err)
        self.assertIn("Did you mean: run", err)
        self.assertIn("Run the morning", err)
        self.assertIn("approve", capture(shortcuts.main, ["aprove"])[2])
        code, _, err = capture(shortcuts.main, ["help", "nonsense"])
        self.assertEqual(code, 2)

    def test_the_facilitators_commands_have_no_short_name_and_say_so(self):
        for word in ("solve", "lab", "example"):
            code, out, err = capture(shortcuts.main, [word, "3"])
            self.assertEqual(code, 2)
            self.assertIn("whoever runs the session", err)
            self.assertNotIn("lab solve", err)
        self.assertEqual(capture(shortcuts.main, ["solve", "3"])[1], "")


class Mapping(unittest.TestCase):
    def test_each_shortcut_builds_the_real_command(self):
        claude = ' --output-format stream-json --verbose'
        table = [
            ("app", [], ["python3 -m premarket app"]),
            ("app", ["--port", "9000", "--no-open"], ["python3 -m premarket app --port 9000 --no-open"]),
            ("ready", [], ["python3 -m premarket ready"]),
            ("run", [], ["python3 -m premarket run practice"]),
            ("run", ["sample_day"], ["python3 -m premarket run sample_day"]),
            ("run", ["--day", "worst_case"], ["python3 -m premarket run worst_case"]),
            ("run", ["worst_case", "--day", "worst_case"], ["python3 -m premarket run worst_case"]),
            ("run", ["practice", "--at", "14:15"], ["python3 -m premarket run practice --at 14:15"]),
            ("run", ["--at", "07:45"], ["python3 -m premarket run practice --at 07:45"]),
            ("naive", [], ["python3 -m premarket naive practice"]),
            ("naive", ["practice"], ["python3 -m premarket naive practice"]),
            ("clocks", [], ["python3 -m premarket clocks practice"]),
            ("clocks", ["sample_day"], ["python3 -m premarket clocks sample_day"]),
            ("agent", [], ['claude -p "/premarket-run practice"' + claude]),
            ("agent", ["held_out"], ['claude -p "/premarket-run held_out"' + claude]),
            ("cite", [], ["python3 -m premarket cite practice"]),
            ("cite", ["sample_day"], ["python3 -m premarket cite sample_day"]),
            ("recheck", [], ['claude -p "/premarket-run recheck practice"' + claude]),
            ("recheck", ["worst_case_t2"], ['claude -p "/premarket-run recheck worst_case_t2"' + claude]),
            ("morning", [], ["python3 -m premarket run practice", 'claude -p "/premarket-run practice"' + claude,
                             "python3 -m premarket cite practice"]),
            ("morning", ["--day", "sample_day"], ["python3 -m premarket run sample_day",
                                                  'claude -p "/premarket-run sample_day"' + claude,
                                                  "python3 -m premarket cite sample_day"]),
            ("confirm", [], ["python3 -m premarket confirm practice"]),
            ("confirm", ["5:BorrowRunner_UBS", "--by", "Ana Silva"],
             ['python3 -m premarket confirm practice 5:BorrowRunner_UBS --by "Ana Silva"']),
            ("confirm", ["5:X", "--by", "Ana", "--refuse", "--note", "not convinced"],
             ['python3 -m premarket confirm practice 5:X --by Ana --refuse --note "not convinced"']),
            ("approve", ["Broker.md", "--by", "Ana"], ["python3 -m premarket approve practice Broker.md --by Ana"]),
            ("approve", ["Financing & Stock Loan.md", "--by", "Ana", "--day", "worst_case"],
             ['python3 -m premarket approve worst_case "Financing & Stock Loan.md" --by Ana']),
            ("approve", ["Broker.md", "--by", "Ana", "--note", "checked the rows"],
             ['python3 -m premarket approve practice Broker.md --by Ana --note "checked the rows"']),
            ("reject", ["Broker.md", "--by", "Ana", "--why", "wrong owner"],
             ['python3 -m premarket approve practice Broker.md --by Ana --reject --note "wrong owner"']),
            ("set", ["borrow.min_approval_ratio", "0.85", "--by", "Ana Silva"],
             ['python3 -m premarket set borrow.min_approval_ratio 0.85 --by "Ana Silva"']),
            ("set", ["borrow.min_approval_ratio", "none", "--by", "Ana", "--why", "the room's number"],
             ['python3 -m premarket set borrow.min_approval_ratio none --by Ana --why "the room\'s number"']),
            ("set", ["recheck.borrow_broker_side", "10", "--by", "Ana"],
             ["python3 -m premarket set recheck.borrow_broker_side 10 --by Ana"]),
            ("score", [], ["python3 -m premarket score practice"]),
            ("score", ["held_out"], ["python3 -m premarket score held_out"]),
            ("judge", [], ["python3 -m premarket judge practice"]),
            ("judge", ["sample_day"], ["python3 -m premarket judge sample_day"]),
            ("path", [], ["python3 -m premarket path practice"]),
            ("path", ["sample_day"], ["python3 -m premarket path sample_day"]),
            ("usage", [], ["python3 -m premarket usage"]),
            ("usage", ["--days", "7"], ["python3 -m premarket usage --days 7"]),
            ("handover", [], ["python3 -m premarket handover"]),
            ("schedule", ["show"], ["python3 -m premarket schedule show"]),
            ("schedule", ["now", "--job", "Recheck"], ["python3 -m premarket schedule now --job Recheck"]),
            ("schedule", ["start"], ["python3 -m premarket schedule start"]),
            ("export", [], ["python3 -m premarket export practice"]),
            ("export", ["practice", "--json"], ["python3 -m premarket export practice --json"]),
            ("agent", ["--sdk"], ["python3 -m premarket.launch.agent_sdk practice"]),
            ("agent", ["practice", "--sdk"], ["python3 -m premarket.launch.agent_sdk practice"]),
            ("recheck", ["practice", "--sdk"], ["python3 -m premarket.launch.agent_sdk practice --recheck"]),
            ("morning", ["practice", "--sdk"], ["python3 -m premarket run practice", "python3 -m premarket.launch.agent_sdk practice",
                                                "python3 -m premarket cite practice"]),
        ]
        for name, rest, expected in table:
            with self.subTest(shortcut=name, rest=rest):
                self.assertEqual(shown(name, *rest), expected)

    def test_the_command_is_a_list_of_words_run_with_this_python(self):
        command = plan_for("run", ["sample_day"]).commands()[0]
        self.assertEqual(command.argv(), [sys.executable, "-m", "premarket", "run", "sample_day"])
        agent = plan_for("agent").commands()[0]
        self.assertEqual(agent.argv(), ["claude", "-p", "/premarket-run practice", "--output-format", "stream-json", "--verbose"])
        for name in shortcuts.SHORTCUTS:
            try:
                plan = plan_for(name, shortcuts.SHORTCUTS[name].sample)
            except UsageError:
                continue
            for command in plan.commands():
                self.assertIsInstance(command.argv(), list)
                self.assertTrue(all(isinstance(word, str) for word in command.argv()))

    def test_the_agent_is_started_without_a_flag_that_loosens_permissions(self):
        for name in ("agent", "recheck", "morning"):
            for rest in ([], ["--sdk"]):
                for command in plan_for(name, rest).commands():
                    for word in command.argv():
                        self.assertNotIn("dangerously", word)
                        self.assertNotIn("permission", word)
                        self.assertNotIn("accept", word.lower())
                        self.assertNotIn("allowedTools", word)

    def test_the_sdk_way_is_the_same_python_with_a_module_and_never_claude(self):
        agent = plan_for("agent", ["practice", "--sdk"]).commands()[0]
        self.assertEqual(agent.argv(), [sys.executable, "-m", "premarket.launch.agent_sdk", "practice"])
        self.assertIsNone(agent.program)
        recheck = plan_for("recheck", ["practice", "--sdk"]).commands()[0]
        self.assertEqual(recheck.argv(), [sys.executable, "-m", "premarket.launch.agent_sdk", "practice", "--recheck"])

    def test_without_the_flag_the_agent_is_still_claude_code_on_the_command_line(self):
        self.assertEqual(commands.step_command("agent", "practice").program, "claude")
        self.assertEqual(commands.step_command("agent", "practice", runtime="cli").program, "claude")
        self.assertEqual(shown("agent", "practice"), ['claude -p "/premarket-run practice"' + " --output-format stream-json --verbose"])
        self.assertEqual(commands.skill_prompt("agent", "practice"), "/premarket-run practice")
        self.assertEqual(commands.skill_prompt("recheck", "practice"), "/premarket-run recheck practice")

    def test_only_the_agent_steps_have_a_second_way_and_the_flag_is_in_the_help(self):
        for step in ("run", "cite", "judge"):
            self.assertEqual(commands.step_command(step, "practice", runtime="sdk").words, commands.step_command(step, "practice").words)
        self.assertEqual(commands.RUNTIMES, ("cli", "sdk"))
        for name in ("agent", "recheck", "morning"):
            self.assertIn("--sdk", shortcuts.SHORTCUTS[name].usage)
        with self.assertRaises(UsageError):
            plan_for("cite", ["--sdk"])

    def test_the_path_check_is_not_called_steps(self):
        self.assertEqual(shown("path"), ["python3 -m premarket path practice"])
        self.assertNotIn("steps", shown("path")[0])
        self.assertNotIn("steps", shortcuts.SHORTCUTS)

    def test_a_day_is_a_name_and_never_a_path(self):
        for rest in (["../x"], ["a/b"], ["lab day"], ["x;ls"], ["--day", "../x"], ["--day", ""], ["$HOME"]):
            with self.assertRaises(UsageError, msg=rest):
                plan_for("run", rest)
        with self.assertRaises(UsageError):
            plan_for("run", ["a", "--day", "b"])
        with self.assertRaises(UsageError):
            plan_for("run", ["a", "b"])

    def test_bad_words_are_refused_in_plain_sentences(self):
        for name, rest in (("run", ["--nope"]), ("usage", ["--days", "x"]), ("app", ["--port"]),
                           ("ready", ["x"])):
            with self.subTest(name=name, rest=rest):
                with self.assertRaises(UsageError):
                    plan_for(name, rest)
        code, _, err = capture(shortcuts.main, ["run", "--nope"])
        self.assertEqual(code, 2)
        self.assertIn("Try: %s help run" % PM, err)

    def test_the_quote_keeps_a_command_copyable(self):
        self.assertEqual(commands.quote("practice"), "practice")
        self.assertEqual(commands.quote("Ana Silva"), '"Ana Silva"')
        self.assertEqual(commands.quote("Financing & Stock Loan.md"), '"Financing & Stock Loan.md"')
        self.assertEqual(commands.quote("/premarket-run practice"), '"/premarket-run practice"')
        if POSIX:
            import shlex
            for word in ('say "hi" $HOME', "it's", "a;b", "x y"):
                self.assertEqual(shlex.split(commands.quote(word)), [word])


class APersonDecides(unittest.TestCase):
    """approve, reject and confirm never run without a name from the person, and nothing makes one up."""

    def test_no_name_means_no_command(self):
        for name, rest in (("approve", ["Broker.md"]), ("approve", ["Broker.md", "--by", ""]), ("approve", ["Broker.md", "--by", "   "]),
                           ("reject", ["Broker.md", "--why", "wrong owner"]), ("reject", ["Broker.md", "--by", "", "--why", "x"]),
                           ("confirm", ["5:X"]), ("confirm", ["5:X", "--by", " "]),
                           ("set", ["borrow.min_approval_ratio", "0.85"]), ("set", ["borrow.min_approval_ratio", "0.85", "--by", " "])):
            with self.subTest(name=name, rest=rest):
                with self.assertRaises(UsageError) as stopped:
                    plan_for(name, rest)
                self.assertIn("Nothing was recorded", str(stopped.exception))

    def test_the_word_name_from_the_menu_is_not_a_name(self):
        for placeholder in ("NAME", "name", "<name>", "Your Name", "your_name"):
            for name, rest in (("approve", ["Broker.md"]), ("confirm", ["5:X"]), ("reject", ["Broker.md", "--why", "x"]),
                               ("set", ["borrow.min_approval_ratio", "0.85"])):
                with self.subTest(placeholder=placeholder, name=name):
                    with self.assertRaises(UsageError):
                        plan_for(name, rest + ["--by", placeholder])

    def test_a_limit_needs_its_setting_its_value_and_a_name(self):
        for rest in ([], ["borrow.min_approval_ratio"], ["--by", "Ana"], ["borrow.min_approval_ratio", "--by", "Ana"]):
            with self.subTest(rest=rest):
                with self.assertRaises(UsageError):
                    plan_for("set", rest)

    def test_a_run_time_must_be_written_as_a_time_of_day(self):
        for at in ("7.45", "24:00", "07:60", "noon", ""):
            with self.subTest(at=at):
                with self.assertRaises(UsageError):
                    plan_for("run", ["practice", "--at", at])

    def test_a_reject_needs_its_reason_and_a_draft(self):
        with self.assertRaises(UsageError):
            plan_for("reject", ["Broker.md", "--by", "Ana"])
        with self.assertRaises(UsageError):
            plan_for("reject", ["Broker.md", "--by", "Ana", "--why", "  "])
        with self.assertRaises(UsageError):
            plan_for("approve", ["--by", "Ana"])
        with self.assertRaises(UsageError):
            plan_for("approve", ["--by", "Ana", "--day", "practice"])

    def test_no_shortcut_builds_an_approval_without_a_name(self):
        """Whatever a person types without --by, no plan holds a decision with an empty or made-up name."""
        tries = [[], ["x"], ["Broker.md"], ["5:X"], ["practice"], ["--day", "practice"], ["Broker.md", "--day", "practice"],
                 ["Broker.md", "--why", "because"]]
        for name in shortcuts.SHORTCUTS:
            for rest in tries:
                try:
                    plan = plan_for(name, rest)
                except UsageError:
                    continue
                for command in plan.commands():
                    words = command.words
                    if command.program is None and words[:1] in (["approve"], ["confirm"]) and len(words) > 2:
                        self.fail("%s %s built %s without a name" % (name, rest, command.shown()))

    def test_morning_and_the_menu_never_decide(self):
        for command in plan_for("morning").commands():
            self.assertNotIn(command.words[0], ("approve", "confirm"))
        for step in commands.STEPS:
            words = commands.step_command(step, "practice").words
            for word in ("approve", "confirm", "--by", "--reject", "--refuse"):
                self.assertNotIn(word, words)

    def test_the_guard_hook_does_not_let_the_agent_run_a_shortcut_or_the_scheduler(self):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=str(support.REPO_ROOT), PYTHONDONTWRITEBYTECODE="1", PREMARKET_ACTIVITY="off")
        for command in ("./pm approve Broker.md --by Ana", "sh pm run", "python3 pm", "python3 -m premarket.cli.shortcuts approve Broker.md --by Ana",
                        "python3 -m premarket schedule start",
                        "python3 -m premarket schedule now", "python3 -m premarket schedule cron"):
            done = subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": command}}),
                                  cwd=str(support.REPO_ROOT), env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 2, command)


class TheMorning(support.TempCase):
    def setUp(self):
        super().setUp()
        support.copy_switch(self.tmp)       # the agent stage runs only with its switch in the folder

    def run_main(self, *argv, codes=None):
        recorder = Recorder(codes)
        code, out, err = capture(shortcuts.main, list(argv), root=self.tmp, runner=recorder)
        return code, out, err, recorder

    def test_the_real_command_is_printed_before_it_runs(self):
        code, out, err, recorder = self.run_main("run")
        self.assertEqual(code, 0)
        self.assertEqual(recorder.calls, ["python3 -m premarket run practice"])
        self.assertLess(out.index("Running: python3 -m premarket run practice"),
                        out.index("<output of python3 -m premarket run practice>"))

    def test_the_exit_code_of_the_command_is_passed_on(self):
        for code in (0, 1, 2, 7):
            self.assertEqual(self.run_main("cite", codes={"cite": code})[0], code)
        code, out, err, _ = self.run_main("cite", codes={"cite": 1})
        self.assertIn("What to do", err)
        self.assertIn("The cite check found problems", err)

    def test_morning_runs_run_then_agent_then_cite_and_lists_what_waits(self):
        code, out, err, recorder = self.run_main("morning")
        self.assertEqual(code, 0, err)
        self.assertEqual(recorder.calls, launched(shown("morning")))
        self.assertIn("Step 1 of 3: run.", out)
        self.assertIn("Step 2 of 3: agent.", out)
        self.assertIn("Step 3 of 3: cite.", out)
        self.assertIn("Nothing waits for a person on practice.", out)

    def test_morning_stops_at_the_first_failing_step_and_says_which_and_what_to_do(self):
        code, out, err, recorder = self.run_main("morning", codes={"/premarket-run": 3})
        self.assertEqual(code, 3)
        self.assertEqual(recorder.calls, launched(shown("morning"))[:2])
        self.assertIn("Stopped at step 2 of 3 (agent)", err)
        self.assertIn("Nothing after it ran", err)
        self.assertIn("What to do:", err)
        self.assertIn("Claude Code", err)
        self.assertIn("Nothing was approved or sent", err)
        self.assertNotIn("Step 3 of 3", out)
        self.assertNotIn("Waiting for a person", out)

    def test_morning_stops_at_the_first_step_when_the_code_fails(self):
        code, out, err, recorder = self.run_main("morning", codes={"premarket run": 2})
        self.assertEqual(code, 2)
        self.assertEqual(len(recorder.calls), 1)
        self.assertIn("Stopped at step 1 of 3 (run)", err)

    def test_morning_stops_when_the_cite_check_fails(self):
        code, out, err, recorder = self.run_main("morning", codes={"premarket cite": 1})
        self.assertEqual(code, 1)
        self.assertEqual(len(recorder.calls), 3)
        self.assertIn("Stopped at step 3 of 3 (cite)", err)
        self.assertIn("lets the agent try again", err)

    def test_morning_takes_another_day(self):
        code, out, err, recorder = self.run_main("morning", "sample_day")
        self.assertEqual(recorder.calls, launched(shown("morning", "sample_day")))
        self.assertIn("sample_day", out)


class TheSdkWayOfTheMorning(support.TempCase):
    def test_the_step_that_fails_says_the_sdk_and_the_key_and_how_to_run_just_it_again(self):
        recorder = Recorder({"premarket.launch.agent_sdk": 127})
        code, out, err = capture(shortcuts.main, ["morning", "practice", "--sdk"], root=self.tmp, runner=recorder)
        self.assertEqual(code, 127)
        self.assertEqual(recorder.calls, ["python3 -m premarket run practice", "python3 -m premarket.launch.agent_sdk practice"])
        self.assertIn("Is the Agent SDK installed, and is ANTHROPIC_API_KEY set?", err)
        self.assertIn("%s agent practice --sdk" % PM, err)
        self.assertNotIn("Is Claude Code installed?", err)

    def test_an_sdk_step_does_not_look_for_claude(self):
        command = plan_for("agent", ["--sdk"]).commands()[0]
        self.assertIsNone(command.program)
        with mock.patch.object(subprocess, "run", return_value=mock.Mock(returncode=0)) as ran:
            code = commands.run_command(command, self.tmp, which=lambda name: self.fail("looked for %s" % name))
        self.assertEqual(code, 0)
        self.assertEqual(ran.call_args.args[0], [sys.executable, "-m", "premarket.launch.agent_sdk", "practice"])

    def test_the_result_line_is_one_sentence_for_both_ways(self):
        self.assertEqual(commands.result_text(False, 504.0, 0.4321, 31), "The agent finished (8 min 24 s, 31 turns, cost $0.43).")
        self.assertEqual(commands.result_text(True), "The agent stopped with an error.")
        self.assertEqual(commands.result_text(False, 2.0, None, 1), "The agent finished (2 s, 1 turn).")


class ClaudeIsMissing(support.TempCase):
    def test_it_says_so_in_plain_words_and_starts_nothing(self):
        command = commands.step_command("agent", "practice")
        with mock.patch.object(subprocess, "Popen", side_effect=AssertionError("started")), \
                mock.patch.object(subprocess, "run", side_effect=AssertionError("started")):
            code, out, err = capture(commands.run_command, command, self.tmp, which=lambda name: None)
        self.assertEqual(code, 127)
        self.assertIn("Claude Code was not found on this machine", err)
        self.assertIn("ready", err)

    def test_the_morning_stops_there_with_advice(self):
        support.copy_switch(self.tmp)       # the agent stage runs only with its switch in the folder
        code, out, err = capture(shortcuts.main, ["morning"], root=self.tmp,
                                 runner=lambda command, root: commands.run_command(command, root, which=lambda n: None)
                                 if command.program else 0)
        self.assertEqual(code, 127)
        self.assertIn("Claude Code was not found", err)
        self.assertIn("Stopped at step 2 of 3 (agent)", err)


class WhatTheAgentPrints(unittest.TestCase):
    def lines(self, message):
        state = {"failed": False, "seen_result": False}
        return commands.agent_lines(json.dumps(message), state), state

    def test_what_the_agent_says_and_does_becomes_plain_lines(self):
        lines, _ = self.lines({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "Step 8.   I looked at\nthe borrow check."},
            {"type": "tool_use", "name": "Bash", "input": {"command": "python3 -m premarket run practice"}},
            {"type": "tool_use", "name": "Read", "input": {"file_path": "inputs/practice/borrow_check.csv"}},
            {"type": "tool_use", "name": "Write", "input": {"file_path": "runs/practice/findings.json"}},
            {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "prices-positions"}},
            {"type": "tool_use", "name": "Skill", "input": {"skill": "premarket-run"}}]}})
        self.assertEqual(lines, ["Agent: Step 8. I looked at the borrow check.", "  runs python3 -m premarket run practice",
                                 "  reads inputs/practice/borrow_check.csv", "  writes runs/practice/findings.json",
                                 "  hands work to prices-positions", "  uses the skill premarket-run"])

    def test_the_result_line_gives_the_time_and_the_cost(self):
        lines, state = self.lines({"type": "result", "subtype": "success", "is_error": False, "duration_ms": 504000,
                                   "total_cost_usd": 0.4321})
        self.assertEqual(lines, ["The agent finished (8 min 24 s, cost $0.43)."])
        self.assertFalse(state["failed"])
        lines, state = self.lines({"type": "result", "subtype": "error_max_turns", "is_error": True})
        self.assertEqual(lines, ["The agent stopped with an error."])
        self.assertTrue(state["failed"])

    def test_the_result_line_gives_the_turns_when_the_stream_says_them(self):
        lines, _ = self.lines({"type": "result", "subtype": "success", "is_error": False, "duration_ms": 504000, "num_turns": 31,
                               "total_cost_usd": 0.4321})
        self.assertEqual(lines, ["The agent finished (8 min 24 s, 31 turns, cost $0.43)."])

    def test_a_run_that_ends_its_helpers_one_by_one_says_its_total_cost_once(self):
        # Each result message of one run carries the run's total so far (total_cost_usd), so a run with four helpers would print the
        # same total five times, and a person would add them up. The cost is said again only when it changed.
        state = {"failed": False, "seen_result": False}
        said = [commands.agent_lines(json.dumps({"type": "result", "subtype": "success", "is_error": False, "duration_ms": ms,
                                                 "num_turns": turns, "total_cost_usd": cost}), state)
                for ms, turns, cost in ((70000, 18, 3.2312), (1000, 1, 3.2312), (266000, 42, 3.2312), (2000, 1, 3.5))]
        self.assertEqual(said, [["The agent finished (1 min 10 s, 18 turns, cost $3.23)."], ["The agent finished (1 s, 1 turn)."],
                                ["The agent finished (4 min 26 s, 42 turns)."], ["The agent finished (2 s, 1 turn, cost $3.50)."]])

    def test_every_line_it_prints_of_the_stream_reads_back_as_what_it_is(self):
        lines, _ = self.lines({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "I looked."}, {"type": "tool_use", "name": "Agent", "input": {"subagent_type": "prices-positions"}}]}})
        ended, _ = self.lines({"type": "result", "subtype": "error_max_turns", "is_error": True, "num_turns": 2})
        self.assertEqual([agent_stream.printed_line(line) for line in lines + ended],
                         [("said", "I looked."), ("call", "hands work to prices-positions"),
                          ("failed", "The agent stopped with an error (2 turns).")])

    def test_what_it_does_not_know_is_skipped_and_never_stops_the_run(self):
        state = {"failed": False, "seen_result": False}
        for raw in ("", "   ", "{not json", "[1, 2]", '{"type": "system"}', '{"type": "user"}', '{"type": "assistant"}',
                    '{"type": "assistant", "message": {"content": 5}}', '{"type": "result", "duration_ms": "x"}'):
            self.assertIsInstance(commands.agent_lines(raw, state), list, raw)
        self.assertEqual(commands.agent_lines("Error: something plain", state), ["Error: something plain"])


@unittest.skipUnless(POSIX and " " not in sys.executable, "needs a POSIX shell script that can name this Python")
class TheAgentStream(support.TempCase):
    """A stand-in for `claude` that prints what Claude Code prints, so the streaming is tested for real."""

    def make_claude(self, exit_code=0, result=None):
        folder = self.tmp / "bin"
        folder.mkdir()
        result = result or {"type": "result", "subtype": "success", "is_error": False, "duration_ms": 1500, "total_cost_usd": 0.1}
        script = folder / "claude"
        script.write_text(
            "#!%s\nimport json, os, sys\n"
            "open(os.environ['FAKE_CLAUDE_LOG'], 'w').write(json.dumps({'argv': sys.argv[1:], 'cwd': os.getcwd(), "
            "'stdin_tty': sys.stdin.isatty(), 'headless': os.environ.get('PREMARKET_HEADLESS')}))\n"
            "print(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': 'Step 8. Looking.'}, "
            "{'type': 'tool_use', 'name': 'Bash', 'input': {'command': 'python3 -m premarket run practice'}}]}}), flush=True)\n"
            "print('a plain message', flush=True)\nprint(json.dumps(%r), flush=True)\nsys.exit(%d)\n" % (sys.executable, result, exit_code),
            encoding="utf-8")
        script.chmod(0o755)
        self.log = self.tmp / "claude.log"
        return script

    def run_agent(self, script, step="agent", day="practice", guarded=True):
        root = self.tmp / "repo"
        root.mkdir(exist_ok=True)
        support.copy_switch(root)
        if guarded:
            support.copy_guard(root)
        with mock.patch.dict(os.environ, {"FAKE_CLAUDE_LOG": str(self.log)}):
            return capture(commands.run_command, commands.step_command(step, day), root, which=lambda name: str(script))

    def test_it_runs_in_the_repo_folder_with_the_skill_and_prints_plain_lines(self):
        code, out, err = self.run_agent(self.make_claude())
        self.assertEqual(code, 0, err)
        self.assertEqual(out.splitlines(), ["Agent: Step 8. Looking.", "  runs python3 -m premarket run practice", "a plain message",
                                            "The agent finished (2 s, cost $0.10)."])
        seen = json.loads(self.log.read_text(encoding="utf-8"))
        self.assertEqual(seen["argv"], ["-p", "/premarket-run practice", "--output-format", "stream-json", "--verbose"])
        self.assertEqual(os.path.realpath(seen["cwd"]), os.path.realpath(str(self.tmp / "repo")))
        self.assertFalse(seen["stdin_tty"])

    def test_it_is_marked_as_a_run_nobody_watches(self):
        self.run_agent(self.make_claude())
        self.assertEqual(json.loads(self.log.read_text(encoding="utf-8"))["headless"], "1")
        self.assertNotIn("PREMARKET_HEADLESS", os.environ)

    def test_it_does_not_start_without_the_guard_hook_and_says_why_in_plain_words(self):
        code, out, err = self.run_agent(self.make_claude(), guarded=False)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("The agent was not started: .claude/hooks/guard.py is missing, so nothing the agent does is blocked.", err)
        self.assertFalse(self.log.exists())

    def test_the_schedulers_agent_step_goes_the_same_way_and_stops_the_job_when_the_guard_does_not_hold(self):
        script = self.make_claude()
        root = self.tmp / "repo"
        root.mkdir()
        support.copy_switch(root)
        runner = lambda command, folder: commands.run_command(command, folder, which=lambda name: str(script))
        with mock.patch.dict(os.environ, {"FAKE_CLAUDE_LOG": str(self.log)}):
            code, out, err = capture(commands.run_step, "agent", "practice", root, runner=runner)
        self.assertEqual(code, 2)              # a failed step: the scheduler's job stops here
        self.assertIn("The agent was not started", err)
        self.assertFalse(self.log.exists())

    def test_a_recheck_asks_for_the_recheck(self):
        self.run_agent(self.make_claude(), step="recheck", day="worst_case_t2")
        self.assertEqual(json.loads(self.log.read_text(encoding="utf-8"))["argv"][1], "/premarket-run recheck worst_case_t2")

    def test_its_exit_code_is_passed_on(self):
        self.assertEqual(self.run_agent(self.make_claude(exit_code=3))[0], 3)

    def test_an_error_result_fails_the_step_even_when_it_exits_with_zero(self):
        script = self.make_claude(result={"type": "result", "subtype": "error_during_execution", "is_error": True})
        code, out, err = self.run_agent(script)
        self.assertEqual(code, 1)
        self.assertIn("The agent stopped with an error.", out)


class ReviewOnlyLooks(support.TempCase):
    def setUp(self):
        super().setUp()
        self.root = self.tmp
        self.copy_scenario("practice")
        shutil.copytree(str(support.REPO_ROOT / "config"), str(self.root / "config"))
        self.folder = self.runs / "practice"
        drafts = self.folder / "drafts"
        drafts.mkdir(parents=True)
        for name in ("Broker.md", "Execution desk.md", "Financing & Stock Loan.md"):
            (drafts / name).write_text("Draft for %s.\n" % name, encoding="utf-8")
        self.entry = {"item_id": "5:BorrowRunner_UBS", "engine_state": "discrepancy", "finding_id": "F-1",
                      "explanation": "A known maintenance window.", "citations": []}

    def cite(self, explained=()):
        support.passed_cite_check(self.runs, "practice", self.inputs, self.root / "config", explained=list(explained))

    def snapshot(self):
        found = {}
        for here, _, files in os.walk(str(self.tmp)):
            for name in files:
                path = os.path.join(here, name)
                with open(path, "rb") as stream:
                    found[path] = (stream.read(), os.stat(path).st_mtime_ns)
        return found

    def review(self):
        code, out, err = capture(shortcuts.main, ["review", "practice"], root=self.root)
        self.assertEqual(code, 0, err)
        return out

    def test_it_lists_the_drafts_and_says_the_gate_is_closed_while_an_explanation_waits(self):
        self.cite([self.entry])
        approve.record_decision(self.folder, self.folder / "drafts" / "Broker.md", "Ana")
        out = self.review()
        self.assertIn("Broker.md", out)
        self.assertRegex(out, r"Broker\.md\s+approved by Ana")
        self.assertRegex(out, r"Execution desk\.md\s+waiting\. The approval gate is closed")
        self.assertRegex(out, r"Financing & Stock Loan\.md\s+waiting\. The approval gate is closed")
        self.assertIn("Why the gate is closed", out)
        self.assertIn("5:BorrowRunner_UBS", out)
        self.assertIn("5:BorrowRunner_UBS (engine said discrepancy): waiting", out)
        self.assertIn("A known maintenance window.", out)
        self.assertIn('%s confirm 5:BorrowRunner_UBS --by NAME' % PM, out)
        self.assertIn('%s approve "Execution desk.md" --by NAME' % PM, out)

    def test_it_says_the_gate_is_open_once_a_person_has_confirmed(self):
        self.cite([self.entry])
        gate.record_confirmation(self.folder, "5:BorrowRunner_UBS", "Ana")
        out = self.review()
        self.assertRegex(out, r"Broker\.md\s+waiting\. The approval gate is open: you can approve it")
        self.assertNotIn("Why the gate is closed", out)
        self.assertRegex(out, r"5:BorrowRunner_UBS \(engine said discrepancy\): confirmed")

    def test_without_a_cite_check_the_gate_is_closed_and_says_why(self):
        out = self.review()
        self.assertIn("There is no cite check on record", out)
        self.assertRegex(out, r"Broker\.md\s+waiting\. The approval gate is closed")

    def test_a_draft_changed_after_it_was_decided_needs_a_new_decision(self):
        self.cite()
        approve.record_decision(self.folder, self.folder / "drafts" / "Broker.md", "Ana")
        (self.folder / "drafts" / "Broker.md").write_text("Edited afterwards.\n", encoding="utf-8")
        out = self.review()
        self.assertRegex(out, r"Broker\.md\s+waiting\. It changed after it was decided")

    def test_a_rejection_shows_who_and_a_decided_draft_is_not_waiting(self):
        self.cite()
        approve.record_decision(self.folder, self.folder / "drafts" / "Broker.md", "Ana", reject=True, note="wrong owner")
        out = self.review()
        self.assertRegex(out, r"Broker\.md\s+rejected by Ana")
        self.assertEqual(reading.waiting_counts(self.root, "practice"), {"drafts": 2, "to_confirm": 0})

    def test_it_changes_nothing_on_disk(self):
        self.cite([self.entry])
        approve.record_decision(self.folder, self.folder / "drafts" / "Broker.md", "Ana")
        before = self.snapshot()
        self.review()
        capture(shortcuts.main, ["review", "--day", "no_such_day"], root=self.root)
        self.assertEqual(self.snapshot(), before)

    def test_it_runs_no_command(self):
        with mock.patch.object(subprocess, "run", side_effect=AssertionError("ran")), \
                mock.patch.object(subprocess, "Popen", side_effect=AssertionError("ran")):
            self.cite([self.entry])
            self.review()

    def test_counts_are_what_waits_for_a_person(self):
        self.cite([self.entry])
        self.assertEqual(reading.waiting_counts(self.root, "practice"), {"drafts": 3, "to_confirm": 1})
        gate.record_confirmation(self.folder, "5:BorrowRunner_UBS", "Ana")
        self.assertEqual(reading.waiting_counts(self.root, "practice"), {"drafts": 3, "to_confirm": 0})
        self.assertEqual(reading.waiting_counts(self.root, "no_such_day"), {"drafts": 0, "to_confirm": 0})
        self.assertEqual(reading.waiting_text({"drafts": 2, "to_confirm": 1}), "2 drafts to decide and 1 explanation to confirm")
        self.assertEqual(reading.waiting_text({"drafts": 1, "to_confirm": 0}), "1 draft to decide")
        self.assertEqual(reading.waiting_text({"drafts": 0, "to_confirm": 0}), "nothing")

    def test_a_day_with_no_run_says_where_to_start(self):
        out = capture(shortcuts.main, ["review", "worst_case"], root=self.root)[1]
        self.assertIn("There is no run of worst_case yet", out)
        self.assertIn("%s morning worst_case" % PM, out)

    def test_decisions_that_cannot_be_read_do_not_stop_the_look(self):
        self.cite()
        (self.folder / "approvals.json").write_text("{not json", encoding="utf-8")
        out = self.review()
        self.assertIn("cannot be read", out)
        self.assertRegex(out, r"Broker\.md\s+waiting")

    def test_the_end_of_a_morning_lists_the_drafts_and_the_explanations(self):
        self.cite([self.entry])
        code, out, err = capture(shortcuts.main, ["morning"], root=self.root, runner=Recorder())
        self.assertEqual(code, 0, err)
        self.assertIn("Waiting for a person on practice: 3 drafts to decide and 1 explanation to confirm.", out)
        self.assertIn("Nothing was approved, confirmed or sent.", out)
        self.assertIn("%s review practice" % PM, out)


class RealRun(support.TempCase):
    """./pm for real, in a temp copy of the repo."""

    @unittest.skipUnless(POSIX and shutil.which("python3"), "needs sh and python3")
    def test_pm_runs_the_real_commands(self):
        repo = support.copy_repo(self.tmp / "repo")
        env = {key: value for key, value in os.environ.items() if key not in ("PYTHONPATH", "PYTHONSAFEPATH")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        def pm(*argv):
            return subprocess.run([str(repo / "pm")] + list(argv), cwd=str(self.tmp), env=env, capture_output=True, text=True,
                                  timeout=300)

        menu = pm()
        self.assertEqual(menu.returncode, 0, menu.stderr)
        self.assertIn("Run the morning", menu.stdout)
        run = pm("run")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Running: python3 -m premarket run practice", run.stdout)
        self.assertTrue((repo / "runs" / "practice" / "evidence.json").is_file())
        cite = pm("cite")
        self.assertEqual(cite.returncode, 2)
        self.assertIn("What to do", cite.stderr)
        review = pm("review", "practice")
        self.assertEqual(review.returncode, 0, review.stderr)
        self.assertIn("None yet", review.stdout)
        refused = pm("approve", "Broker.md", "--by", "Ana")
        self.assertNotEqual(refused.returncode, 0)
        self.assertFalse((repo / "runs" / "practice" / "approvals.json").exists())
        nameless = pm("approve", "Broker.md")
        self.assertEqual(nameless.returncode, 2)
        self.assertIn("Say who decides", nameless.stderr)
        module = subprocess.run([sys.executable, "-m", "premarket.cli.shortcuts", "usage"], cwd=str(repo), env=env,
                                capture_output=True, text=True, timeout=300)
        self.assertIn("Running: python3 -m premarket usage", module.stdout)
        self.assertIn("run but not used", module.stdout)

    def test_the_launchers_are_there(self):
        script = (support.REPO_ROOT / "pm").read_text(encoding="utf-8")
        self.assertTrue(script.startswith("#!/bin/sh\n"))
        self.assertIn('exec python3 -m premarket.cli.shortcuts "$@"', script)
        self.assertIn("exec python -m premarket.cli.shortcuts", script)
        if POSIX:
            self.assertTrue(os.access(str(support.REPO_ROOT / "pm"), os.X_OK))
        windows = (support.REPO_ROOT / "pm.cmd").read_text(encoding="utf-8")
        self.assertIn("python -m premarket.cli.shortcuts %*", windows)


if __name__ == "__main__":
    unittest.main()
