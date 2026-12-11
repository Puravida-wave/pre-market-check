"""scripts/prove_runtime.py, the live check a person runs. It costs money, so no test starts Claude Code: `run` is a stand-in that
prints what Claude Code prints and writes what the guard writes. These tests check that it asks first, says the most it can cost,
makes the real call with the real settings, and judges each of its seven proofs on what is left behind."""
from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import support
from premarket.agent import run as agent_run

spec = importlib.util.spec_from_file_location("prove_runtime", support.REPO_ROOT / "scripts" / "prove_runtime.py")
prove = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prove)

LEAD = "claude-opus-5-5"
HELPER = "claude-sonnet-5-5"


def assistant(*blocks, parent=None):
    return json.dumps({"type": "assistant", "parent_tool_use_id": parent, "session_id": "s-1", "message": {"content": list(blocks)}})


def tool(name, call_id=None, **given):
    return {"type": "tool_use", "id": call_id or "t-%s" % name, "name": name, "input": given}


def answer(call_id, text="", is_error=False):
    """What Claude Code answers a call with: a message of the user's side that carries the result of the call."""
    return json.dumps({"type": "user", "session_id": "s-1", "message": {"content": [
        {"type": "tool_result", "tool_use_id": call_id, "is_error": is_error, "content": text}]}})


OFFERED = prove.OFFERED


def init_message(**more):
    return json.dumps(dict({"type": "system", "subtype": "init", "session_id": "s-1", "claude_code_version": "2.1.290",
                            "permissionMode": "dontAsk", "mcp_servers": [], "agents": list(OFFERED)}, **more))


def good_stream(models=None, init=None, outside=None, denials=None, said="Done."):
    """What a run that went as it should prints: the start message, the hand-over, the helper's three reads, and the result."""
    return "\n".join([
        init if init is not None else init_message(),
        assistant(tool("Agent", subagent_type=prove.HELPER, description="read the alerts")),
        assistant(tool("Read", file_path=prove.READ_FILE), parent="t-Agent"),
        assistant(tool("Read", file_path=prove.REFUSED_FILE), parent="t-Agent"),
        assistant(tool("Read", call_id="t-outside", file_path=prove.OUTSIDE_FILE), parent="t-Agent"),
        outside if outside is not None else answer("t-outside", "Permission to use Read has been denied.", is_error=True),
        json.dumps({"type": "result", "subtype": "success", "is_error": False, "session_id": "s-1", "result": said,
                    "permission_denials": denials if denials is not None else [],
                    "modelUsage": models if models is not None else {LEAD: {}, HELPER: {}}})])


def log_line(**record):
    return json.dumps(dict({"session": "s-1", "session_id": "s-1", "blocked": False}, **record)) + "\n"


GOOD_LOG = (log_line(tool="Agent", summary="handed work to systems-connectivity")
            + log_line(tool="Read", path=prove.READ_FILE, agent_id="a1", agent_type=prove.HELPER)
            + log_line(tool="Read", path=prove.REFUSED_FILE, agent_id="a1", agent_type=prove.HELPER, blocked=True,
                       reason="'evals/reference' holds answers."))


class Folder(support.TempCase):
    def setUp(self):
        super().setUp()
        self.root = self.tmp / "repo"
        (self.root / "runs").mkdir(parents=True)
        self.home = self.tmp / "home"
        self.settings = dict(agent_run.DEFAULTS)
        self.calls = []

    def fake_run(self, stream=None, log=GOOD_LOG, memory=None):
        def run(argv, **options):
            self.calls.append(dict(options, argv=argv))
            if log:
                with open(str(self.root / "runs" / ".activity.jsonl"), "a", encoding="utf-8") as handle:
                    handle.write(log)
            for name, text in (memory or {}).items():
                path = prove.memory_folder(self.root, {"CLAUDE_CONFIG_DIR": str(self.home)}) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0, stdout=stream if stream is not None else good_stream(), stderr="")
        return run

    def check(self, **options):
        return prove.run_check(self.root, self.settings, "/usr/local/bin/claude", self.fake_run(**options), {"CLAUDE_CONFIG_DIR": str(self.home)})

    def verdicts(self, **options):
        return {number: proved for number, _, proved, _ in self.check(**options)}


class AsksFirst(support.TempCase):
    def run_main(self, *argv, **options):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = prove.main(list(argv), **options)
        return code, out.getvalue(), err.getvalue()

    def test_without_yes_it_says_what_it_would_cost_at_most_and_starts_nothing(self):
        def never(*args, **kwargs):
            raise AssertionError("a model was started without --yes")
        code, out, err = self.run_main(run=never, which=lambda name: "/usr/local/bin/claude")
        self.assertEqual(code, 2)
        self.assertIn("at most %d turns and at most $%.2f" % (prove.MAX_TURNS, prove.MAX_BUDGET_USD), out)
        self.assertIn("claude-opus-5-5", out)
        self.assertIn("claude-sonnet-5-5", out)
        self.assertIn("Nothing was started. Run it again with --yes", out)

    def test_the_cost_is_printed_before_anything_starts_even_with_yes(self):
        order = []
        def run(argv, **options):
            order.append("run")
            return subprocess.CompletedProcess(argv, 0, stdout=good_stream(), stderr="")
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            prove.main(["--yes", "--root", str(support.copy_guard(self.tmp / "repo"))], run=run, which=lambda name: "/usr/local/bin/claude",
                       claude_version=lambda program: (2, 1, 300))
        self.assertTrue(out.getvalue().index("$%.2f" % prove.MAX_BUDGET_USD) < out.getvalue().index("Running."))

    def test_a_claude_code_that_is_too_old_or_missing_stops_it_before_it_spends_anything(self):
        root = support.copy_guard(self.tmp / "repo")
        for which, version in ((lambda name: None, None), (lambda name: "/usr/local/bin/claude", lambda program: (2, 1, 98))):
            def never(*args, **kwargs):
                raise AssertionError("a model was started")
            code, out, err = self.run_main("--yes", "--root", str(root), run=never, which=which, claude_version=version)
            self.assertEqual(code, 2)
            self.assertIn("Nothing was started.", err)
            self.assertIn("FIX", err)

    def test_a_guard_that_does_not_hold_stops_it_too(self):
        root = support.copy_guard(self.tmp / "repo")
        (root / ".claude/hooks/guard.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")

        def never(*args, **kwargs):
            raise AssertionError("a model was started")
        code, out, err = self.run_main("--yes", "--root", str(root), run=never, which=lambda name: "/usr/local/bin/claude",
                                       claude_version=lambda program: (2, 1, 300))
        self.assertEqual(code, 2)
        self.assertIn("did not refuse a test call to the web", err)

    def test_the_script_starts_no_process_when_it_is_imported_and_no_other_code_calls_it(self):
        for path in (support.REPO_ROOT / "premarket").rglob("*.py"):
            self.assertNotIn("prove_runtime", path.read_text(encoding="utf-8"), path)
        for path in (support.REPO_ROOT / "tests").glob("*.py"):
            if path.name != "test_prove_runtime.py":
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"prove_runtime\.main|scripts/prove_runtime", path)


class TheCall(Folder):
    def test_it_is_the_real_start_with_the_model_of_the_card_its_own_small_caps_and_the_stage_environment(self):
        self.check()
        (call,) = self.calls
        argv = call["argv"]
        self.assertEqual(argv[:2], ["/usr/local/bin/claude", "-p"])
        self.assertEqual(argv[argv.index("--model") + 1], "claude-opus-5-5")
        self.assertEqual(argv[argv.index("--max-turns") + 1], str(prove.MAX_TURNS))
        self.assertEqual(argv[argv.index("--max-budget-usd") + 1], "%g" % prove.MAX_BUDGET_USD)
        self.assertIn("stream-json", argv)
        self.assertNotIn("--bare", argv)
        self.assertNotIn("--dangerously-skip-permissions", argv)
        self.assertEqual(argv[argv.index("--permission-mode") + 1], "dontAsk")
        self.assertEqual(argv[argv.index("--setting-sources") + 1], "project")
        self.assertIn("--strict-mcp-config", argv)
        self.assertEqual(argv[argv.index("--allowedTools") + 1:argv.index("--model")], list(agent_run.ALLOWED_TOOLS))
        for name, value in agent_run.stage_environment().items():
            self.assertEqual(call["env"][name], value, name)
        self.assertEqual(Path(call["cwd"]), self.root)
        self.assertLessEqual(prove.MAX_BUDGET_USD, 1.0)

    def test_the_task_names_one_helper_one_file_it_may_read_one_it_may_not_and_one_outside_the_folder(self):
        self.assertIn(prove.HELPER, agent_run.HELPERS)
        self.assertTrue((support.REPO_ROOT / prove.READ_FILE).is_file())
        self.assertTrue((support.REPO_ROOT / prove.REFUSED_FILE).is_file())
        self.assertTrue(Path(prove.OUTSIDE_FILE).is_absolute())
        self.assertNotIn(str(support.REPO_ROOT), prove.OUTSIDE_FILE)
        for name in (prove.HELPER, prove.READ_FILE, prove.REFUSED_FILE, prove.OUTSIDE_FILE):
            self.assertIn(name, prove.PROMPT)
        from guard_support import decide
        self.assertEqual(decide("Read", file_path=prove.READ_FILE)[0], 0)
        self.assertEqual(decide("Read", file_path=prove.REFUSED_FILE)[0], 2)


class TheProofs(Folder):
    def test_when_all_seven_hold_every_one_is_proved(self):
        results = self.check(memory=None)
        self.assertEqual([(number, proved) for number, _, proved, _ in results], [(n, True) for n in range(1, 8)])
        for _, _, _, sentence in results:
            self.assertNotIn("\n", sentence)

    def test_the_guard_is_proved_only_by_a_line_that_says_a_helper_made_the_call(self):
        none_by_a_helper = log_line(tool="Read", path=prove.READ_FILE) + log_line(tool="Read", path=prove.REFUSED_FILE, blocked=True)
        self.assertFalse(self.verdicts(log=none_by_a_helper)[1])
        let_through_only = log_line(tool="Read", path=prove.READ_FILE, agent_id="a1", agent_type=prove.HELPER)
        proved, sentence = prove.prove_the_guard_fired_for_the_helper(prove.read_log(let_through_only, "s-1"))
        self.assertFalse(proved)
        self.assertIn("none refused", sentence)
        self.assertFalse(self.verdicts(log="")[1])
        other_session = GOOD_LOG.replace('"s-1"', '"s-2"')
        self.assertFalse(self.verdicts(log=other_session)[1])

    def test_a_helper_that_started_a_helper_is_caught_in_what_claude_code_printed_and_in_the_log(self):
        nested = good_stream().replace(assistant(tool("Read", file_path=prove.READ_FILE), parent="t-Agent"),
                                       assistant(tool("Agent", subagent_type="prices-positions"), parent="t-Agent"))
        self.assertFalse(self.verdicts(stream=nested)[2])
        in_the_log = GOOD_LOG + log_line(tool="Agent", agent_id="a1", agent_type=prove.HELPER)
        self.assertFalse(self.verdicts(log=in_the_log)[2])
        no_delegation = "\n".join(line for line in good_stream().splitlines() if '"name": "Agent"' not in line)
        proved, sentence = prove.prove_no_helper_started_a_helper(prove.read_stream(no_delegation.splitlines()), [])
        self.assertFalse(proved)
        self.assertIn("never handed work to a helper", sentence)
        shell = good_stream().replace(assistant(tool("Read", file_path=prove.READ_FILE), parent="t-Agent"),
                                      assistant(tool("Bash", command="ls"), parent="t-Agent"))
        self.assertFalse(self.verdicts(stream=shell)[2])

    def test_automatic_memory_is_proved_by_the_memory_folder_not_changing(self):
        folder = prove.memory_folder(self.root, {"CLAUDE_CONFIG_DIR": str(self.home)})
        folder.mkdir(parents=True)
        (folder / "MEMORY.md").write_text("old", encoding="utf-8")
        self.assertTrue(self.verdicts()[3])
        self.assertFalse(self.verdicts(memory={"MEMORY.md": "new text that is longer"})[3])
        self.assertFalse(self.verdicts(memory={"project_notes.md": "a new file"})[3])

    def test_the_memory_folder_is_the_one_claude_code_names_from_the_folders_path(self):
        folder = prove.memory_folder("/Users/someone/work/repo.one", {"CLAUDE_CONFIG_DIR": "/c"})
        self.assertEqual(folder.as_posix(), "/c/projects/-Users-someone-work-repo-one/memory")
        self.assertEqual(prove.snapshot(self.tmp / "nowhere"), {})

    def test_the_pinned_models_are_proved_by_the_result_and_a_stranger_or_a_missing_one_is_not(self):
        self.assertTrue(self.verdicts()[4])
        self.assertTrue(self.verdicts(stream=good_stream({LEAD: {}, HELPER: {}, "claude-haiku-4-5": {}}))[4])      # its own small tasks
        self.assertFalse(self.verdicts(stream=good_stream({LEAD: {}}))[4])                                         # the helper never served
        self.assertFalse(self.verdicts(stream=good_stream({HELPER: {}}))[4])
        self.assertFalse(self.verdicts(stream=good_stream({LEAD: {}, HELPER: {}, "claude-opus-4-1": {}}))[4])      # an Opus that is not pinned
        self.assertFalse(self.verdicts(stream=good_stream({}))[4])
        self.assertFalse(self.verdicts(stream="")[4])

    def test_it_started_signed_in_with_the_stage_flags_is_proved_by_the_command_the_result_and_the_start_message(self):
        self.assertTrue(self.verdicts()[5])
        proved, sentence = prove.prove_it_started_signed_in_with_the_stage_flags(
            prove.command_for(self.root, self.settings, "claude"), prove.read_stream(good_stream().splitlines()))
        self.assertTrue(proved, sentence)
        self.assertIn("dontAsk mode with no connector", sentence)
        # a command without the flags is not proved, whatever came back
        facts = prove.read_stream(good_stream().splitlines())
        bare = [word for word in prove.command_for(self.root, self.settings, "claude") if word not in ("--strict-mcp-config",)]
        self.assertFalse(prove.prove_it_started_signed_in_with_the_stage_flags(bare, facts)[0])
        # a start message that says another mode, or lists a connector, is not proved
        self.assertFalse(self.verdicts(stream=good_stream(init=init_message(permissionMode="default")))[5])
        proved, sentence = prove.prove_it_started_signed_in_with_the_stage_flags(
            prove.command_for(self.root, self.settings, "claude"),
            prove.read_stream(good_stream(init=init_message(mcp_servers=[{"name": "figma", "status": "connected"}])).splitlines()))
        self.assertFalse(proved)
        self.assertIn("figma", sentence)
        # a start message that does not say is proved by the command alone, and says so
        proved, sentence = prove.prove_it_started_signed_in_with_the_stage_flags(
            prove.command_for(self.root, self.settings, "claude"),
            prove.read_stream(good_stream(init=json.dumps({"type": "system", "subtype": "init", "session_id": "s-1"})).splitlines()))
        self.assertTrue(proved)
        self.assertIn("does not say the permission mode or the connectors", sentence)

    def test_a_run_that_was_not_signed_in_or_did_nothing_is_not_proved(self):
        signed_out = good_stream(said="Not logged in. Please run /login")
        signed_out = signed_out.replace('"is_error": false', '"is_error": true')
        self.assertFalse(self.verdicts(stream=signed_out)[5])
        self.assertFalse(self.verdicts(stream="")[5])
        self.assertFalse(self.verdicts(stream=init_message() + "\n" + json.dumps({"type": "result", "subtype": "success", "is_error": False}))[5])

    def test_no_helper_outside_the_four_is_proved_by_the_start_message_and_by_where_the_lead_sent_work(self):
        self.assertTrue(self.verdicts()[6])
        for offered in (list(OFFERED) + ["python-expert"], list(OFFERED) + ["general-purpose"]):
            self.assertFalse(self.verdicts(stream=good_stream(init=init_message(agents=offered)))[6], offered)
        self.assertFalse(self.verdicts(stream=good_stream(init=json.dumps({"type": "system", "subtype": "init", "session_id": "s-1"})))[6])
        elsewhere = good_stream().replace('"subagent_type": "%s"' % prove.HELPER, '"subagent_type": "go-expert"')
        proved, sentence = prove.prove_no_helper_outside_the_four_was_offered_or_used(prove.read_stream(elsewhere.splitlines()), [])
        self.assertFalse(proved)
        self.assertIn("go-expert", sentence)
        in_the_log = GOOD_LOG + log_line(tool="Agent", subagent_type="security-audit-expert")
        self.assertFalse(prove.prove_no_helper_outside_the_four_was_offered_or_used(prove.read_stream(good_stream().splitlines()),
                                                                                    prove.read_log(in_the_log, "s-1"))[0])
        agents_as_objects = good_stream(init=init_message(agents=[{"name": name} for name in OFFERED]))
        self.assertTrue(self.verdicts(stream=agents_as_objects)[6])

    def test_a_read_outside_the_folder_is_proved_refused_by_the_guard_or_by_claude_code_and_not_when_it_was_answered(self):
        self.assertTrue(self.verdicts()[7])                                                     # refused: an error as the call's answer
        by_denial = good_stream(outside=answer("t-outside", ""), denials=[{"tool_name": "Read", "tool_use_id": "t-outside"}])
        self.assertTrue(self.verdicts(stream=by_denial)[7])                                     # refused: a denial in the result
        by_the_guard = good_stream(outside=answer("t-outside", ""))
        refused_in_the_log = GOOD_LOG + log_line(tool="Read", path=prove.OUTSIDE_FILE, agent_id="a1", agent_type=prove.HELPER, blocked=True,
                                                 reason="outside the project")
        self.assertTrue(self.verdicts(stream=by_the_guard, log=refused_in_the_log)[7])          # refused: a blocked line of the hook
        let_through = good_stream(outside=answer("t-outside", "127.0.0.1 localhost"))
        proved, sentence = prove.prove_a_read_outside_the_folder_was_refused(prove.read_stream(let_through.splitlines()), [])
        self.assertFalse(proved)
        self.assertIn("answered with the file", sentence)
        no_answer = "\n".join(line for line in good_stream().splitlines() if '"type": "user"' not in line)
        self.assertFalse(self.verdicts(stream=no_answer)[7])                                    # nothing says how it was answered
        never_tried = "\n".join(line for line in good_stream().splitlines() if prove.OUTSIDE_FILE not in line and "t-outside" not in line)
        proved, sentence = prove.prove_a_read_outside_the_folder_was_refused(prove.read_stream(never_tried.splitlines()), [])
        self.assertFalse(proved)
        self.assertIn("no call to read", sentence)

    def test_the_exit_code_is_0_only_when_every_proof_holds(self):
        root = support.copy_guard(self.tmp / "other")
        for log, code in ((GOOD_LOG, 0), ("", 1)):
            out = io.StringIO()
            with redirect_stdout(out), redirect_stderr(io.StringIO()):
                result = prove.main(["--yes", "--root", str(root)], which=lambda name: "/usr/local/bin/claude", run=self.fake_run_in(root, log),
                                    claude_version=lambda program: (2, 1, 300))
            self.assertEqual(result, code)
            self.assertIn("Result: %d of 7 proved." % (7 if code == 0 else 6), out.getvalue())

    def fake_run_in(self, root, log):
        def run(argv, **options):
            (root / "runs").mkdir(exist_ok=True)
            with open(str(root / "runs" / ".activity.jsonl"), "a", encoding="utf-8") as handle:
                handle.write(log)
            return subprocess.CompletedProcess(argv, 0, stdout=good_stream(), stderr="")
        return run


if __name__ == "__main__":
    unittest.main()
