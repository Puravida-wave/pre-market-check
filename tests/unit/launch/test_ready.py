"""The ready check: is this laptop set for the session? Every test works on a temp copy of the repo."""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import unittest
from unittest import mock

import support
from premarket.agent import run as agent_run
from premarket.launch import lab as lab_module
from premarket.launch import ready, signin
from premarket.launch.lab import Lab
from premarket.practice import port_is_free


def found(name):
    """Every command answers. `python3` is the Python running the tests, so the hook really starts with it."""
    return sys.executable if name == "python3" else "/usr/bin/" + name


def without(*missing):
    return lambda name: None if name in missing else found(name)


def free(port):
    return True


def busy(port):
    return False


def signed_in(program):
    return True


def signed_out(program):
    return False


def unsure(program):
    return None


def sdk_there(name):
    return object()


def new_enough(program):
    return (2, 1, 300)


class ReadyCase(support.TempCase):
    def setUp(self):
        super().setUp()
        self.repo = support.copy_repo(self.tmp / "repo")

    def results(self, which=found, is_free=free, version=None, probe=None, root=None, asked=signed_in, environ=None, claude=new_enough,
                find=sdk_there):
        return ready.run_all(root or self.repo, which=which, is_free=is_free, version=version, environ=environ or {},
                             probe=probe, signed_in=asked, claude_version=claude, find=find)

    def by_name(self, **options):
        return {name: (level, sentence) for name, level, sentence, _ in self.results(**options)}

    def command(self, which=found, is_free=free, probe=None, asked=signed_in, claude=new_enough, find=sdk_there):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = ready.command_ready(argparse.Namespace(root=str(self.repo)), which=which, is_free=is_free,
                                       environ={}, probe=probe, signed_in=asked, claude_version=claude, find=find)
        return code, out.getvalue()

    def real_command(self, **environment):
        """`python -m premarket ready` as a person runs it: its own process, the copy's own code, bytecode on.
        It asks for a `claude` that is not there, so what this laptop's Claude Code says does not matter."""
        env = dict(os.environ, PREMARKET_CLAUDE=str(self.tmp / "no-such-claude"), **environment)
        for name in ("PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "PYTHONSAFEPATH"):
            env.pop(name, None)
        done = subprocess.run([sys.executable, "-m", "premarket", "ready"], cwd=str(self.repo), env=env,
                              capture_output=True, text=True, timeout=300)
        return done.returncode, done.stdout + done.stderr

    def snapshot(self):
        return sorted((path.relative_to(self.repo).as_posix(), path.stat().st_size if path.is_file() else -1)
                      for path in self.repo.rglob("*"))


class TheActivityLog(ReadyCase):
    """The guard stops adding lines to runs/.activity.jsonl at 20 MB, and the stop check can then not see what a run wrote. `ready` says so
    before that point, and calls a full log something to fix."""

    def grow(self, size):
        path = self.repo / "runs" / ".activity.jsonl"
        path.parent.mkdir(exist_ok=True)
        with open(str(path), "wb") as handle:
            handle.truncate(size)          # a sparse file: no disk used
        return path

    def test_the_limit_is_the_guards_own(self):
        self.assertEqual(ready.ACTIVITY_LOG_LIMIT, support.load_guard().ACTIVITY_MAX_BYTES)

    def test_no_log_and_a_small_log_are_fine(self):
        level, sentence = self.by_name()["activity log"]
        self.assertEqual(level, ready.OK)
        self.assertIn("no activity log yet", sentence)
        self.grow(3 * 1024 * 1024)
        level, sentence = self.by_name()["activity log"]
        self.assertEqual(level, ready.OK)
        self.assertIn("3 MB of 20 MB", sentence)

    def test_a_log_that_is_nearly_full_is_a_note_that_says_what_happens_and_what_to_do(self):
        self.grow(17 * 1024 * 1024)
        level, sentence = self.by_name()["activity log"]
        self.assertEqual(level, ready.NOTE)
        self.assertIn("17 MB of 20 MB", sentence)
        self.assertIn("stop check can no longer see what a run wrote", sentence)
        self.assertIn("Save the file somewhere and delete it", sentence)
        code, text = self.command()
        self.assertEqual(code, 0, text)

    def test_a_full_log_is_something_to_fix(self):
        self.grow(20 * 1024 * 1024)
        level, sentence = self.by_name()["activity log"]
        self.assertEqual(level, ready.FIX)
        self.assertIn("is full", sentence)
        self.assertIn("holds every run", sentence)
        code, text = self.command()
        self.assertEqual(code, 1, text)
        self.assertIn("activity log", text.splitlines()[-1])

    def test_it_only_looks(self):
        self.grow(17 * 1024 * 1024)
        before = self.snapshot()
        self.results()
        self.assertEqual(self.snapshot(), before)


class TheVersionOfClaudeCode(ReadyCase):
    """The models are pinned by their full names, and an older Claude Code rejects them: too old is one FIX line that says to update it."""

    def test_the_minimum_is_the_version_that_knows_the_pinned_models(self):
        # Opus 5.5, the lead's model, needs 2.1.280 and Sonnet 5.5, the helpers', needs 2.1.284 (Claude Code docs, model configuration).
        self.assertEqual(ready.MINIMUM_CLAUDE, (2, 1, 284))
        self.assertEqual(agent_run.DEFAULTS["model"], "claude-opus-5-5")
        self.assertEqual(agent_run.HELPER_MODEL, "claude-sonnet-5-5")

    def test_a_new_enough_claude_code_says_its_version_and_it_goes_in_the_line_to_send_back(self):
        for version in ((2, 1, 284), (2, 1, 300), (2, 2, 0), (3, 0, 0)):
            self.assertEqual(self.by_name(claude=lambda program: version)["Claude Code version"],
                             (ready.OK, "Claude Code %d.%d.%d." % version))
        self.assertIn("| Claude Code 2.1.300 |", ready.last_line(self.results()))

    def test_an_older_one_is_one_fix_line_that_says_why_and_how_to_update_and_installs_nothing(self):
        for old in ((2, 1, 98), (2, 1, 283)):
            level, sentence = self.by_name(claude=lambda program: old)["Claude Code version"]
            self.assertEqual(level, ready.FIX)
            self.assertIn("Claude Code %d.%d.%d is older than 2.1.284, which the pinned models need" % old, sentence)
            self.assertIn("Update Claude Code: type `claude update`", sentence)
            self.assertIn("`curl -fsSL https://claude.ai/install.sh | bash`", sentence)
            self.assertIn("nothing is installed here", sentence)
            self.assertNotIn("\n", sentence)                      # one line
        code, text = self.command(claude=lambda program: (2, 1, 98))
        self.assertEqual(code, 1, text)
        self.assertEqual([line for line in text.splitlines() if line.strip().startswith("FIX")].__len__(), 1)
        self.assertTrue(text.splitlines()[-1].startswith("NOT READY | fix: Claude Code version"), text.splitlines()[-1])

    def test_a_version_that_cannot_be_told_is_a_note_and_no_claude_is_not_asked_about(self):
        self.assertEqual(self.by_name(claude=lambda program: None)["Claude Code version"][0], ready.NOTE)
        asked = []
        level, sentence = self.by_name(which=without("claude"), claude=lambda program: asked.append(program))["Claude Code version"]
        self.assertEqual((level, asked), (ready.OK, []))
        self.assertIn("was not checked: it was not found above", sentence)

    def test_claude_dash_dash_version_is_read_from_what_it_prints(self):
        def ran(output):
            return lambda command, **options: mock.Mock(stdout=output)
        self.assertEqual(signin.claude_version("claude", run=ran("2.1.98 (Claude Code)\n")), (2, 1, 98))
        self.assertEqual(signin.claude_version("claude", run=ran("  2.1.332 (Claude Code)")), (2, 1, 332))
        self.assertIsNone(signin.claude_version("claude", run=ran("error: no such option\n")))
        self.assertIsNone(signin.claude_version("claude", run=ran("")))
        def missing(command, **options):
            raise FileNotFoundError("claude")
        self.assertIsNone(signin.claude_version("claude", run=missing))
        def slow(command, **options):
            raise subprocess.TimeoutExpired(command, 8)
        self.assertIsNone(signin.claude_version("claude", run=slow))


class TheModelEveryRunUses(ReadyCase):
    def test_the_line_says_which_model_and_where_the_limits_are_set(self):
        level, sentence = self.by_name()["agent model"]
        self.assertEqual(level, ready.OK)
        self.assertEqual(sentence, "Every run of the agent uses the model `claude-opus-5-5`, whatever model each person has set in their own Claude "
                                   "Code, and stops at 100 turns, 30 minutes or $10 (the job card, agent.json).")
        self.assertEqual(ready.check_model(self.repo)[2], "model claude-opus-5-5")

    def test_a_card_with_no_block_means_the_defaults(self):
        card = json.loads((self.repo / "agent.json").read_text())
        card.pop("run")
        (self.repo / "agent.json").write_text(json.dumps(card), encoding="utf-8")
        self.assertIn("uses the model `claude-opus-5-5`", self.by_name()["agent model"][1])

    def test_a_model_name_that_cannot_be_used_is_a_fix_with_the_sentence(self):
        card = json.loads((self.repo / "agent.json").read_text())
        card["run"]["model"] = "fable 2"
        (self.repo / "agent.json").write_text(json.dumps(card), encoding="utf-8")
        level, sentence = self.by_name()["agent model"]
        self.assertEqual(level, ready.FIX)
        self.assertIn("agent.json (run): model must be a plain model name like opus", sentence)
        self.assertIn("fix: agent model", ready.last_line(self.results()))


class AFreshCopy(ReadyCase):
    def test_a_fresh_copy_has_nothing_to_fix(self):
        results = self.results()
        self.assertEqual([(name, sentence) for name, level, sentence, _ in results if level != ready.OK], [])
        self.assertEqual(len(results), 14)

    def test_the_command_says_ready_and_returns_0(self):
        code, text = self.command()
        self.assertEqual(code, 0, text)
        lines = text.splitlines()
        self.assertTrue(lines[-1].startswith("READY | Python "), lines[-1])
        self.assertTrue(lines[-1].endswith("| Claude Code found | Claude Code 2.1.300 | Claude Code signed in | model claude-opus-5-5"),
                        lines[-1])
        self.assertIn("python3 -m premarket app", text)

    def test_it_names_the_folder_and_never_its_full_path(self):
        _, text = self.command()
        self.assertIn("Ready check for repo", text)
        self.assertNotIn(str(self.repo.parent), text)   # the output is sent to someone else

    def test_it_leaves_the_files_and_the_runs_as_they_were(self):
        before = self.snapshot()
        self.command()
        self.assertEqual(self.snapshot(), before)
        self.assertFalse((self.repo / "runs").exists())

    def test_it_is_wired_into_the_command_line(self):
        with mock.patch.object(signin, "claude_signed_in", signed_in):      # whatever this laptop's Claude Code says
            code, text = support.run_cli("ready", "--root", str(self.repo))
        last = text.splitlines()[-1]
        self.assertTrue(last.startswith("READY") or last.startswith("NOT READY"), last)
        self.assertEqual(code, 0 if last.startswith("READY") else 1)

    def test_a_folder_named_from_where_you_stand_works_like_a_full_path(self):
        results = self.results(root=os.path.relpath(str(self.repo)))
        self.assertEqual([(name, sentence) for name, level, sentence, _ in results if level != ready.OK], [])

    def test_how_far_the_room_has_built_is_not_counted_in_the_line_or_in_the_lines_above_it(self):
        with contextlib.redirect_stdout(io.StringIO()):
            lab_module.command_solve(self.repo, "3", True)
        self.assertNotIn("parts built", self.by_name())
        text = self.command()[1]
        self.assertNotIn("built", text.splitlines()[-1])
        self.assertNotRegex(text, r"\bof 16\b|\bparts?\b")

    def test_the_agent_may_not_run_it(self):
        code = lab_module.run_hook(Lab(self.repo), {"tool_name": "Bash", "tool_input": {"command": "python3 -m premarket ready"}})
        self.assertEqual(code, 2)


class AsAPersonRunsIt(ReadyCase):
    """The real command, in its own process. An in-process call would import the live repo's engine, not the copy's."""

    def test_it_prints_a_verdict_and_leaves_no_bytecode_of_its_own(self):
        code, text = self.real_command()
        last = text.splitlines()[-1]
        self.assertTrue(last.startswith("READY") or last.startswith("NOT READY"), text)
        self.assertEqual(code, 0 if last.startswith("READY") else 1)
        self.assertNotIn("Traceback", text)
        # Python caches the package's __init__ and __main__ before any of our code runs. Nothing else may appear:
        # not the engine, not the checks, not the server.
        cached = [path.name for path in self.repo.rglob("*.pyc")]
        self.assertEqual([name for name in cached if not name.startswith(("__init__.", "__main__."))], [])
        self.assertEqual({path.parent.parent.name for path in self.repo.rglob("*.pyc")} - {"premarket"}, set())
        self.assertFalse((self.repo / "runs").exists())

    def test_a_mistake_in_the_file_a_pair_writes_gives_a_line_not_a_traceback(self):
        (self.repo / "premarket" / "checks" / "check_03_borrow.py").write_text("def broken(:\n", encoding="utf-8")
        code, text = self.real_command()
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", text)
        self.assertNotIn(str(self.repo), text)
        self.assertNotIn(os.path.realpath(str(self.repo)), text)
        self.assertIn("The engine could not run practice", text)
        self.assertTrue(text.splitlines()[-1].startswith("NOT READY | fix: "), text)
        self.assertIn("engine", text.splitlines()[-1])

    def test_a_missing_config_file_does_not_put_the_folder_path_in_the_output(self):
        (self.repo / "config" / "thresholds.json").unlink()
        code, text = self.real_command()
        self.assertEqual(code, 1)
        self.assertNotIn(str(self.repo.parent), text)
        self.assertNotIn(os.path.realpath(str(self.repo.parent)), text)
        self.assertIn("config/thresholds.json", text)


class WhatItCatches(ReadyCase):
    def test_an_old_python(self):
        level, sentence = self.by_name(version=(3, 8, 10))["Python version"]
        self.assertEqual(level, ready.FIX)
        self.assertIn("Python 3.8.10", sentence)
        self.assertIn("3.9 or later", sentence)

    def test_no_python3_command_is_a_blocker(self):
        code, text = self.command(which=without("python3"))
        self.assertEqual(code, 1)
        self.assertIn("blocks nothing", text)
        self.assertTrue(text.splitlines()[-1].startswith("NOT READY | fix: python3 command | Python "))
        self.assertIn("Fix the line marked FIX", text)

    def test_a_python3_that_is_only_a_shortcut_is_a_blocker(self):
        # On Windows the name can be on the PATH and still start nothing: the Microsoft Store shortcut.
        level, sentence = self.by_name(probe=lambda executable: None)["python3 command"]
        self.assertEqual(level, ready.FIX)
        self.assertIn("does not start Python", sentence)
        self.assertEqual(self.command(probe=lambda executable: None)[0], 1)

    def test_a_python3_that_is_too_old_is_a_blocker(self):
        level, sentence = self.by_name(probe=lambda executable: (3, 7, 9))["python3 command"]
        self.assertEqual(level, ready.FIX)
        self.assertIn("Python 3.7.9", sentence)

    def test_the_probe_really_starts_the_command(self):
        self.assertEqual(lab_module.python_version_of(sys.executable), tuple(sys.version_info[:3]))
        self.assertIsNone(lab_module.python_version_of(str(self.tmp / "no-such-python")))
        stub = self.tmp / "stub.py"                   # a command that answers, but not with a version
        stub.write_text("print('Python was not found')\n", encoding="utf-8")
        self.assertIsNone(lab_module.python_version_of(str(stub)))

    def test_no_claude_command_is_a_note_and_goes_in_the_last_line(self):
        code, text = self.command(which=without("claude"))
        self.assertEqual(code, 0)
        self.assertEqual(self.by_name(which=without("claude"))["Claude Code"][0], ready.NOTE)
        self.assertIn("| Claude Code not found |", text.splitlines()[-1])

    def test_the_claude_command_can_be_named_in_the_environment(self):
        level, sentence, _ = ready.check_claude(without("claude"), {"PREMARKET_CLAUDE": "claude-work"})
        self.assertEqual(level, ready.OK)
        self.assertIn("`claude-work`", sentence)

    def test_a_full_path_to_claude_is_shown_by_its_name_only(self):
        for which in (found, lambda name: None):
            _, sentence, _ = ready.check_claude(which, {"PREMARKET_CLAUDE": "/Users/someone/tools/claude-work"})
            self.assertIn("`claude-work`", sentence)
            self.assertNotIn("/Users/someone", sentence)

    def test_a_folder_copied_without_its_hidden_files(self):
        shutil.rmtree(self.repo / ".claude")
        code, text = self.command()
        results = self.by_name()
        self.assertEqual(code, 1)
        self.assertEqual(results["files"][0], ready.FIX)
        self.assertIn(".claude/settings.json", results["files"][1])
        self.assertIn(".claude/hooks/guard.py", results["files"][1])
        self.assertEqual(results["guard hook"][0], ready.FIX)
        self.assertEqual(len(results), 14)   # every line is still there
        self.assertIn("Fix the", text)

    def test_a_folder_with_nothing_in_it_still_gets_every_line(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        results = self.results(root=empty)
        self.assertEqual(len(results), 14)
        self.assertEqual({name for name, level, _, _ in results if level == ready.FIX},
                         {"files", "guard hook", "engine"})
        for _, _, sentence, _ in results:
            self.assertNotIn(str(self.tmp), sentence)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs a file system that refuses this user")
    def test_a_folder_that_cannot_be_written_to(self):
        os.chmod(self.repo, 0o555)
        self.addCleanup(os.chmod, self.repo, 0o755)
        level, sentence = self.by_name()["write access"]
        self.assertEqual(level, ready.FIX)
        self.assertIn("cannot be written to", sentence)

    def test_an_engine_that_cannot_start(self):
        (self.repo / "premarket" / "pipeline" / "runner.py").write_text("def broken(:\n", encoding="utf-8")
        results = self.by_name()
        self.assertEqual(results["engine"][0], ready.FIX)
        self.assertIn("could not run practice", results["engine"][1])
        self.assertEqual(self.command()[0], 1)

    def test_a_hook_that_lets_everything_through(self):
        (self.repo / ".claude" / "hooks" / "guard.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        level, sentence = self.by_name()["guard hook"]
        self.assertEqual(level, ready.FIX)
        self.assertIn("did not refuse", sentence)

    def test_a_hook_that_refuses_everything(self):
        (self.repo / ".claude" / "hooks" / "guard.py").write_text("import sys\nsys.exit(2)\n", encoding="utf-8")
        level, sentence = self.by_name()["guard hook"]
        self.assertEqual(level, ready.FIX)
        self.assertIn("must allow", sentence)

    @unittest.skipIf(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                     "needs a file system that refuses this user")
    def test_a_hook_that_python_cannot_open(self):
        hook = self.repo / ".claude" / "hooks" / "guard.py"     # Python exits 2 for this too: not a refusal
        os.chmod(hook, 0o000)
        self.addCleanup(os.chmod, hook, 0o644)
        self.assertEqual(self.by_name()["guard hook"][0], ready.FIX)

    def test_settings_that_no_longer_run_the_hook(self):
        (self.repo / ".claude" / "settings.json").write_text('{"permissions": {"deny": []}}', encoding="utf-8")
        level, sentence = self.by_name()["guard hook"]
        self.assertEqual(level, ready.FIX)
        self.assertIn("Bash, Write, Edit", sentence)

    def test_a_busy_default_port_is_fine_because_the_app_takes_the_next_free_one(self):
        only_the_default_is_taken = lambda port: port != 8765
        code, text = self.command(is_free=only_the_default_is_taken)
        level, sentence = self.by_name(is_free=only_the_default_is_taken)["app port"]
        self.assertEqual((code, level), (0, ready.OK))
        self.assertIn("Port 8765 is busy, so the app will start on the next free port (8766 now)", sentence)
        self.assertTrue(text.splitlines()[-1].startswith("READY"), text.splitlines()[-1])
        level, sentence = self.by_name(is_free=lambda port: port not in (8765, 8766, 8767))["app port"]
        self.assertEqual(level, ready.OK)
        self.assertIn("(8768 now)", sentence)

    def test_a_free_default_port_is_said_plainly(self):
        self.assertEqual(self.by_name(is_free=free)["app port"], (ready.OK, "Port 8765 is free for the app."))

    def test_no_free_port_at_all_is_a_note_with_the_way_round_it(self):
        code, _ = self.command(is_free=busy)
        level, sentence = self.by_name(is_free=busy)["app port"]
        self.assertEqual((code, level), (0, ready.NOTE))
        self.assertIn("Ports 8765 to 8785 are all in use", sentence)
        self.assertIn("--port 8786", sentence)


class SignIn(ReadyCase):
    """Can the agent run? Claude Code must be signed in. `claude auth status` says so, with no model call."""

    def test_a_signed_in_claude_says_the_agent_can_run_and_goes_in_the_last_line(self):
        self.assertEqual(self.by_name(asked=signed_in)["Claude sign-in"],
                         (ready.OK, "Claude Code is signed in, so the agent can run."))
        code, text = self.command(asked=signed_in)
        self.assertEqual(code, 0)
        self.assertIn("| Claude Code signed in |", text.splitlines()[-1])

    def test_a_signed_out_claude_is_a_blocker_that_says_exactly_what_to_do(self):
        level, sentence = self.by_name(asked=signed_out)["Claude sign-in"]
        self.assertEqual(level, ready.FIX)
        self.assertEqual(sentence, signin.not_signed_in())
        for words in ("not signed in", "Type `claude` in this terminal, then /login", "which -a claude", "ANTHROPIC_API_KEY",
                      "Bedrock or Vertex", "./pm agent --sdk"):
            self.assertIn(words, sentence)
        code, text = self.command(asked=signed_out)
        self.assertEqual(code, 1)
        self.assertIn("Fix the line marked FIX", text)
        self.assertTrue(text.splitlines()[-1].startswith("NOT READY | fix: Claude sign-in | "), text.splitlines()[-1])
        self.assertIn("| Claude Code signed out |", text.splitlines()[-1])

    def test_a_signed_out_claude_with_a_key_for_the_sdk_is_a_note_that_names_the_key_and_never_its_value(self):
        secret = "sk-ant-not-a-real-key-123"
        environ = {"ANTHROPIC_API_KEY": secret, "CLAUDE_CODE_USE_VERTEX": "1"}
        level, sentence = self.by_name(asked=signed_out, environ=environ)["Claude sign-in"]
        self.assertEqual(level, ready.NOTE)
        self.assertIn("ANTHROPIC_API_KEY, CLAUDE_CODE_USE_VERTEX set (values are not shown)", sentence)
        self.assertIn("`./pm agent --sdk` can run the agent with it", sentence)
        self.assertNotIn(secret, sentence)
        self.assertNotIn(secret, " ".join(str(part) for result in self.results(asked=signed_out, environ=environ)
                                          for part in result))

    def test_an_empty_setting_is_not_a_key(self):
        self.assertEqual(self.by_name(asked=signed_out, environ={"ANTHROPIC_API_KEY": ""})["Claude sign-in"][0], ready.FIX)

    def test_an_answer_that_cannot_be_read_is_a_note_and_never_a_blocker(self):
        level, sentence = self.by_name(asked=unsure)["Claude sign-in"]
        self.assertEqual(level, ready.NOTE)
        self.assertIn("Could not tell whether Claude Code is signed in", sentence)
        self.assertIn("/login", sentence)
        self.assertEqual(self.command(asked=unsure)[0], 0)

    def test_without_a_claude_command_it_asks_nothing(self):
        def never(program):
            raise AssertionError("asked %r" % program)
        level, sentence = self.by_name(which=without("claude"), asked=never)["Claude sign-in"]
        self.assertEqual(level, ready.OK)
        self.assertIn("was not checked", sentence)

    def test_it_asks_the_claude_the_environment_names(self):
        asked = []
        self.results(which=lambda name: "/opt/" + name, asked=lambda program: asked.append(program) or True,
                     environ={"PREMARKET_CLAUDE": "claude-work"})
        self.assertEqual(asked, ["/opt/claude-work"])

    def test_the_sign_in_check_can_fail_without_hiding_the_other_lines(self):
        def broken(program):
            raise RuntimeError("boom")
        results = self.results(asked=broken)
        self.assertEqual(len(results), 14)
        self.assertEqual({name for name, level, _, _ in results if level == ready.FIX}, {"Claude sign-in"})


class AskingClaude(unittest.TestCase):
    """`claude auth status`, with the process mocked: nothing here starts a real Claude Code."""

    def ask(self, stdout="", error=None):
        run = mock.Mock(return_value=mock.Mock(stdout=stdout, returncode=0), side_effect=error)
        return signin.claude_signed_in("/opt/claude", run), run

    def test_logged_in_true_is_signed_in_and_false_is_signed_out(self):
        self.assertIs(self.ask('{"loggedIn": true, "authMethod": "claude.ai"}')[0], True)
        self.assertIs(self.ask('{"loggedIn": false}')[0], False)

    def test_it_runs_one_short_command_with_no_shell_no_input_and_a_time_limit(self):
        _, run = self.ask('{"loggedIn": true}')
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], ["/opt/claude", "auth", "status"])
        keywords = run.call_args.kwargs
        self.assertEqual(keywords["stdin"], subprocess.DEVNULL)
        self.assertEqual(keywords["timeout"], signin.SECONDS)
        self.assertTrue(0 < signin.SECONDS <= 15)
        self.assertNotIn("shell", keywords)

    def test_what_it_cannot_tell_is_none_and_never_a_guess(self):
        for stdout in ("", "Not logged in", "[]", "null", '{"loggedIn": "yes"}', '{"loggedIn": null}', "{}",
                       '{"type": "result"}\n{"type": "assistant"}'):
            self.assertIsNone(self.ask(stdout)[0], stdout)
        for error in (OSError("no such file"), subprocess.TimeoutExpired(["claude"], signin.SECONDS),
                      subprocess.SubprocessError("odd")):
            self.assertIsNone(self.ask('{"loggedIn": false}', error)[0], error)

    def test_the_credentials_are_found_by_name_and_their_values_are_never_returned(self):
        environ = {"ANTHROPIC_API_KEY": "secret-one", "CLAUDE_CODE_USE_BEDROCK": "1", "ANTHROPIC_AUTH_TOKEN": "",
                   "PATH": "/usr/bin"}
        self.assertEqual(signin.credentials_in(environ), ("ANTHROPIC_API_KEY", "CLAUDE_CODE_USE_BEDROCK"))
        self.assertEqual(signin.credentials_in({}), ())
        self.assertNotIn("secret-one", signin.not_signed_in(signin.credentials_in(environ)))


class ThePortProbe(unittest.TestCase):
    def test_it_sees_a_listening_port_and_a_free_one(self):
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        port = listener.getsockname()[1]
        try:
            self.assertFalse(port_is_free(port))
        finally:
            listener.close()
        self.assertTrue(port_is_free(port))


if __name__ == "__main__":
    unittest.main()


class TheAgentStage(ReadyCase):
    """What `ready` says about the Python package of the Agent SDK, the switch of the agent stage and the model: notes, never fixes."""

    def test_the_agent_sdk_package_is_a_note_either_way_and_never_a_blocker(self):
        level, sentence = self.by_name(find=lambda name: None)["Agent SDK package"]
        self.assertEqual(level, ready.NOTE)
        self.assertIn("not installed, so `./pm agent --sdk` will not start", sentence)
        self.assertIn("`./pm agent` does not need it", sentence)
        self.assertIn('python3 -m pip install -e ".[sdk]"', sentence)
        code, text = self.command(find=lambda name: None)
        self.assertEqual(code, 0, text)
        self.assertTrue(text.splitlines()[-1].startswith("READY | "))
        self.assertEqual(self.by_name(find=lambda name: object())["Agent SDK package"][0], ready.OK)
        self.assertIn("`./pm agent --sdk` can start", self.by_name()["Agent SDK package"][1])

    def test_the_package_is_looked_up_by_the_name_the_sdk_is_imported_by(self):
        asked = []
        self.results(find=lambda name: asked.append(name))
        self.assertEqual(asked, ["claude_agent_sdk"])

    def test_the_agent_stage_switched_off_is_a_note_that_says_who_turns_it_on(self):
        self.assertEqual(self.by_name()["agent stage"][0], ready.OK)
        (self.repo / "config" / "flags.json").write_text(json.dumps({"agent_enabled": False}), encoding="utf-8")
        level, sentence = self.by_name()["agent stage"]
        self.assertEqual(level, ready.NOTE)
        self.assertIn("The agent stage is switched off in config/flags.json", sentence)
        self.assertIn("A person turns it back on", sentence)
        code, text = self.command()
        self.assertEqual(code, 0, text)
        self.assertIn("| agent stage off", text.splitlines()[-1])

    def test_a_missing_switch_or_one_without_the_key_is_off_too_and_the_line_says_what_to_write(self):
        (self.repo / "config" / "flags.json").unlink()
        level, sentence = self.by_name()["agent stage"]
        self.assertEqual(level, ready.NOTE)
        self.assertIn("config/flags.json is missing, so the agent stage stays off", sentence)
        self.assertIn('{"agent_enabled": true}', sentence)
        self.assertEqual(self.by_name()["files"][0], ready.FIX)            # and the folder is incomplete without it
        (self.repo / "config" / "flags.json").write_text('{"agent_enabld": true}', encoding="utf-8")
        level, sentence = self.by_name()["agent stage"]
        self.assertEqual(level, ready.NOTE)
        self.assertIn("has no agent_enabled setting", sentence)
        self.assertIn("| agent stage off", ready.last_line(self.results()))

    def test_a_short_model_name_on_the_card_is_a_note_to_put_a_full_name_there(self):
        card = json.loads((self.repo / "agent.json").read_text(encoding="utf-8"))
        card["run"]["model"] = "opus"
        (self.repo / "agent.json").write_text(json.dumps(card), encoding="utf-8")
        level, sentence = self.by_name()["agent model"]
        self.assertEqual(level, ready.NOTE)
        self.assertIn("names the model `opus`, a short name that moves to a newer model over time", sentence)
        self.assertIn("claude-opus-5-5", sentence)

    def test_the_folder_must_hold_the_stop_check_the_switch_and_the_judge(self):
        for name in (".claude/hooks/stop.py", "config/flags.json", ".claude/agents/judge.md"):
            self.assertIn(name, ready.NEEDED)
