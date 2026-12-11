"""The guard hook as a whole: the entry (.claude/hooks/guard.py), the code it calls (.claude/hooks/hooklib/) and the way it is wired. The
decisions one call at a time are in test_guard_hook.py and test_guard_limits.py, and the settings as a second wall in
test_guard_hook_settings.py. This file asks the six sample calls of tests/hooks/payloads/, holds the entry to fail closed, holds the
copies of four lists to the lists, and holds hooklib to the shape the README says: standard library only, no module that keeps state, the
engine's file paths in one place."""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import MappingProxyType
from typing import Dict, List, Optional, Tuple
from unittest import mock

import support
from premarket.review import path as engine_path

HOOKS = support.HOOKS
HOOKLIB = HOOKS / "hooklib"
PAYLOADS = Path(__file__).resolve().parent / "payloads"
SESSION = "sample-session"


def sample(name: str) -> Dict[str, object]:
    """One sample call, as Claude Code sends it to a PreToolUse hook."""
    return json.loads((PAYLOADS / (name + ".json")).read_text(encoding="utf-8"))


def ask(call: object, hooks: Path = HOOKS, project: Optional[Path] = None, headless: bool = False, log: bool = False) -> Tuple[int, str]:
    """(exit code, standard error) of the entry in `hooks`, started the way Claude Code starts it: the call as JSON on stdin and the project in
    CLAUDE_PROJECT_DIR. The log is off unless `log`, so that the repo's own runs/ is never written."""
    where = str(project or support.REPO_ROOT)
    env = dict(os.environ, CLAUDE_PROJECT_DIR=where, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PREMARKET_HEADLESS", None)
    env.pop("PREMARKET_ACTIVITY", None)
    if not log:
        env["PREMARKET_ACTIVITY"] = "off"
    if headless:
        env["PREMARKET_HEADLESS"] = "1"
    done = subprocess.run([sys.executable, str(hooks / "guard.py")], input=call if isinstance(call, str) else json.dumps(call),
                          cwd=where, env=env, capture_output=True, text=True, timeout=60)
    return done.returncode, done.stderr


class TheSampleCalls(unittest.TestCase):
    NAMES = ("read_allowed", "helper_write_refused", "engine_command", "person_only_command", "walled_read", "search_no_folder")

    def test_the_samples_are_the_six_the_readme_names_and_each_is_shaped_as_claude_code_sends_it(self):
        self.assertEqual(sorted(path.stem for path in PAYLOADS.glob("*.json")), sorted(self.NAMES))
        for name in self.NAMES:
            call = sample(name)
            self.assertEqual(call["hook_event_name"], "PreToolUse", name)
            self.assertIsInstance(call["session_id"], str, name)
            self.assertIsInstance(call["tool_name"], str, name)
            self.assertIsInstance(call["tool_input"], dict, name)
            self.assertTrue(call["tool_use_id"].startswith("toolu_"), name)

    def test_an_allowed_read_goes_on_to_the_permission_rules_in_silence(self):
        self.assertEqual(ask(sample("read_allowed")), (0, ""))

    def test_a_write_by_a_helper_is_refused_with_the_reason_a_helper_is_given(self):
        code, said = ask(sample("helper_write_refused"))
        self.assertEqual(code, 2)
        self.assertTrue(said.startswith("Blocked by the guard hook: A helper only reads"), said)

    def test_an_engine_command_goes_on_to_the_permission_rules(self):
        self.assertEqual(ask(sample("engine_command")), (0, ""))

    def test_a_command_only_a_person_runs_is_refused_with_the_reason_for_that_command(self):
        code, said = ask(sample("person_only_command"))
        self.assertEqual(code, 2)
        self.assertTrue(said.startswith("Blocked by the guard hook: Only a named person approves"), said)

    def test_a_read_of_the_answer_keys_is_refused(self):
        code, said = ask(sample("walled_read"))
        self.assertEqual(code, 2)
        self.assertIn("'evals/golden/practice.agent.json' holds answers", said)

    def test_a_search_with_no_folder_is_refused_to_a_run_nobody_watches_and_not_to_a_person(self):
        self.assertEqual(ask(sample("search_no_folder")), (0, ""))
        code, said = ask(sample("search_no_folder"), headless=True)
        self.assertEqual(code, 2)
        self.assertIn("Name the folder to search", said)

    def test_each_call_leaves_one_line_in_the_log_with_what_the_event_said_of_it(self):
        with tempfile.TemporaryDirectory(prefix="premarket_guard_") as folder:
            project = Path(folder).resolve()
            for name in self.NAMES:
                ask(sample(name), project=project, log=True)
            lines = [json.loads(line) for line in (project / "runs" / ".activity.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual([line["call_id"] for line in lines], [sample(name)["tool_use_id"] for name in self.NAMES])
        self.assertEqual([line["blocked"] for line in lines], [False, True, False, True, True, False])
        self.assertEqual({line["session"] for line in lines}, {SESSION})
        helper = lines[1]
        self.assertEqual((helper["tool"], helper["agent_id"], helper["agent_type"], helper["resolved"]), ("Write", "a1b2c3", "prices-positions", "runs/practice/findings.json"))
        self.assertTrue(lines[1]["reason"].startswith("A helper only reads"))
        self.assertEqual(lines[4]["path"], "evals/golden/practice.agent.json")


class TheEntryFailsClosed(unittest.TestCase):
    """Exit code 1 blocks nothing, so a guard that crashes would let every call through: whatever goes wrong, the entry exits with 2."""

    def setUp(self):
        base = Path(tempfile.mkdtemp(prefix="premarket_guard_entry_")).resolve()
        self.addCleanup(shutil.rmtree, str(base), True)
        self.hooks = base / "hooks"
        shutil.copytree(str(HOOKS), str(self.hooks), ignore=shutil.ignore_patterns("__pycache__"))

    def refuses(self, text: str = "") -> None:
        code, said = ask(sample("read_allowed"), hooks=self.hooks)       # a call the whole hook lets through
        self.assertEqual(code, 2, said)
        self.assertTrue(said.startswith("Blocked by the guard hook: "), said)
        self.assertIn(text, said)

    def test_the_copy_the_tests_use_lets_the_sample_through(self):
        self.assertEqual(ask(sample("read_allowed"), hooks=self.hooks), (0, ""))

    def test_a_guard_without_its_code_refuses_every_call_and_says_why(self):
        shutil.rmtree(str(self.hooks / "hooklib"))
        self.refuses("could not load its own code (ModuleNotFoundError)")

    def test_a_guard_whose_code_does_not_parse_refuses(self):
        (self.hooks / "hooklib" / "pretooluse.py").write_text("def (:\n", encoding="utf-8")
        self.refuses("could not load its own code (SyntaxError)")

    def test_a_guard_whose_code_fails_as_it_loads_refuses(self):
        (self.hooks / "hooklib" / "rules.py").write_text('raise RuntimeError("boom")\n', encoding="utf-8")
        self.refuses("could not load its own code (RuntimeError)")

    def test_a_decision_that_crashes_refuses_the_call_it_was_judging(self):
        (self.hooks / "hooklib" / "guard_reads.py").write_text("def judge_read(*arguments):\n    raise ZeroDivisionError\n", encoding="utf-8")
        self.refuses("could not judge this call (ZeroDivisionError), so it refuses by default")

    def test_a_call_that_is_json_but_no_object_is_refused(self):
        for text in ("null", "42", '"read"'):
            code, said = ask(text, hooks=self.hooks)
            self.assertEqual(code, 2, text)
            self.assertIn("so it refuses by default", said)


class TheWallStandsAroundItsOwnFiles(unittest.TestCase):
    """The hooks are the wall, so nothing the wall holds in may write into them: not the entries, not the library, not the README, not a sample call."""

    def files(self) -> List[Path]:
        found = [path for path in HOOKS.rglob("*") if path.is_file() and "__pycache__" not in path.parts]
        found += [path for path in PAYLOADS.glob("*.json")]
        return sorted(found)

    def attempt(self, tool: str, path: str) -> Dict[str, object]:
        argument = "notebook_path" if tool == "NotebookEdit" else "file_path"
        return {"hook_event_name": "PreToolUse", "session_id": SESSION, "tool_name": tool, "tool_input": {argument: path, "new_string": "x"}}

    def test_the_folder_holds_the_files_this_test_is_about(self):
        names = {str(path.relative_to(support.REPO_ROOT)) for path in self.files()}
        for wanted in (".claude/hooks/guard.py", ".claude/hooks/README.md", ".claude/hooks/hooklib/rules.py", "tests/hooks/payloads/read_allowed.json"):
            self.assertIn(wanted, names)

    def test_a_write_to_any_of_them_is_refused_at_the_keyboard_and_in_a_run_nobody_watches(self):
        for path in self.files():
            relative = str(path.relative_to(support.REPO_ROOT))
            for headless in (False, True):
                code, said = ask(self.attempt("Write", relative), headless=headless)
                self.assertEqual(code, 2, (relative, headless, said))
                self.assertIn("is not on the list of files the agent may write", said)

    def test_every_writing_tool_is_refused_and_so_is_another_spelling_of_the_same_file(self):
        for tool in ("Edit", "MultiEdit", "NotebookEdit"):
            for spelling in (".claude/hooks/hooklib/rules.py", str(HOOKLIB / "rules.py"), ".claude/HOOKS/Hooklib/Rules.py", ".claude/hooks/./hooklib/../hooklib/rules.py"):
                code, said = ask(self.attempt(tool, spelling))
                self.assertEqual(code, 2, (tool, spelling, said))


class TheTreeHasWhatTheGuardNames(unittest.TestCase):
    """A rule that names a file that is not there protects nothing and says nothing, so when the engine moves a name goes stale without a sound.
    Every place the rules name is in the tree, but for the few that only come to be later."""

    MADE_LATER = ("config/schedule.json",      # a person writes it with ./pm schedule; the engine reads config/schedule.example.json until then
                  ".claude/worktrees")         # only a git worktree makes it
    # and every place under runs/: a run writes it

    def named(self) -> Dict[str, List[str]]:
        rules = support.hooklib("rules")
        return {"AGENT_CODE": list(rules.AGENT_CODE), "AGENT_BRIEFS": list(rules.AGENT_BRIEFS), "PERSON_APPROVES": list(rules.PERSON_APPROVES),
                "DESK_OWNS": [path for path, _ in rules.DESK_OWNS], "NO_READ": list(rules.NO_READ), "MARKS_FOLDER": [rules.MARKS_FOLDER],
                "COPIES": [rules.COPIES]}

    def there(self, relative: str) -> bool:
        """The path is in the tree, whatever the case of its letters: the guard folds them, so its lists are in lower case."""
        here = support.REPO_ROOT
        for part in relative.split("/"):
            names = {name.lower(): name for name in os.listdir(str(here))} if here.is_dir() else {}
            if part.lower() not in names:
                return False
            here = here / names[part.lower()]
        return True

    def test_every_place_the_rules_name_is_in_the_tree_but_for_what_only_something_makes(self):
        gone = [(name, path) for name, paths in self.named().items() for path in paths
                if not path.startswith("runs/") and path not in self.MADE_LATER and not self.there(path)]
        self.assertEqual(gone, [])

    def test_the_check_can_tell_a_place_that_is_gone(self):
        self.assertTrue(self.there("premarket/CHECKS"))
        self.assertFalse(self.there("premarket/cli.py"))
        self.assertFalse(self.there("premarket/checks/check_03_borrow.py/more"))

    def test_the_engine_files_the_hooks_name_are_in_the_tree(self):
        self.assertTrue((support.REPO_ROOT / "premarket" / "agent" / "run.py").is_file())       # the module whose ALLOWED_TOOLS the rules hold
        self.assertTrue(sorted((support.REPO_ROOT / "premarket" / "checks").glob("check_*.py")))   # the prefix of the borrow check's file


class TheListsTheEngineReads(unittest.TestCase):
    """premarket/review/path.py reads four lists out of the source of guard.py: it never runs the file. They are copies of the lists in hooklib/rules.py."""

    def literals(self) -> Dict[str, object]:
        found = {}
        for node in ast.parse((HOOKS / "guard.py").read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                value = node.value.args[0] if isinstance(node.value, ast.Call) else node.value
                found[node.targets[0].id] = ast.literal_eval(value)
        return found

    def test_each_copy_in_the_entry_is_its_list_in_the_rules(self):
        rules = support.hooklib("rules")
        copies = self.literals()
        self.assertEqual(tuple(copies["NO_READ"]), rules.NO_READ)
        self.assertEqual(copies["NO_READ_FILES"], rules.NO_READ_FILES.pattern)
        self.assertEqual(tuple(copies["AGENT_CODE"]), rules.AGENT_CODE)
        self.assertEqual(tuple(copies["AGENT_BRIEFS"]), rules.AGENT_BRIEFS)

    def test_the_path_check_of_the_engine_reads_the_lists_the_guard_holds(self):
        rules = support.hooklib("rules")
        read = engine_path.hook_lists(support.REPO_ROOT)
        self.assertEqual(read["no_read"], tuple(engine_path.tidy(item) for item in rules.NO_READ))
        self.assertEqual(read["own_files"], tuple(engine_path.tidy(item) for item in rules.AGENT_CODE + rules.AGENT_BRIEFS))
        self.assertEqual(read["no_read_files"].pattern, rules.NO_READ_FILES.pattern.casefold())

    def test_the_app_reads_the_shell_rules_from_the_entry(self):
        spec = importlib.util.spec_from_file_location("guard_entry_loaded", str(HOOKS / "guard.py"))
        entry = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(entry)
        rules = support.hooklib("rules")
        self.assertIs(entry.ALLOWED_SHELL, rules.ALLOWED_SHELL)
        self.assertIs(entry.DAY_COMMANDS, rules.DAY_COMMANDS)


class Wiring(unittest.TestCase):
    def test_the_guard_runs_before_every_tool_with_no_timeout_of_its_own(self):
        settings = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        group, = settings["hooks"]["PreToolUse"]
        hook, = group["hooks"]
        self.assertEqual((group["matcher"], hook["type"], "timeout" in hook), ("*", "command", False))
        self.assertEqual(hook["command"], 'python3 "$CLAUDE_PROJECT_DIR"/.claude/hooks/guard.py')


class TheLibrary(unittest.TestCase):
    def modules(self) -> List[Path]:
        return sorted(HOOKLIB.glob("*.py"))

    def test_every_module_is_standard_library_and_nothing_else(self):
        allowed = {"__future__", "hashlib", "json", "os", "re", "shutil", "stat", "subprocess", "sys", "tempfile", "time", "types", "typing",
                   "unicodedata", "importlib", "pathlib"}
        for path in self.modules():
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    names = {alias.name.split(".")[0] for alias in node.names}
                elif isinstance(node, ast.ImportFrom):
                    names = {node.module.split(".")[0]} if node.level == 0 and node.module else set()
                else:
                    continue
                self.assertLessEqual(names, allowed, "%s imports what is not the standard library" % path.name)

    def test_no_module_keeps_state(self):
        for path in self.modules():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
            for node in ast.walk(tree):
                self.assertNotIsInstance(node, ast.Global, "%s names a global" % path.name)
            for statement in tree.body:
                if not isinstance(statement, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                    continue
                self.assertNotIsInstance(statement, ast.AugAssign, "%s changes a name at the top" % path.name)
                for node in ast.walk(statement):
                    if isinstance(node, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp)):
                        parent = parents[node]
                        held = isinstance(parent, ast.Call) and getattr(parent.func, "id", "") in ("MappingProxyType", "frozenset", "tuple")
                        self.assertTrue(held, "%s:%d holds a list, dict or set that can change" % (path.name, node.lineno))

    def test_the_rules_are_values_that_cannot_change(self):
        rules = support.hooklib("rules")
        names = [name for name in vars(rules) if name.isupper()]
        self.assertGreater(len(names), 20)
        for name in names:
            self.assertIsInstance(getattr(rules, name), (str, int, float, bool, tuple, frozenset, re.Pattern, MappingProxyType, type(None)), name)

    def test_the_engines_file_paths_are_named_in_one_module(self):
        for words in ("premarket/agent/run.py", "premarket/checks/check_"):
            holders = [path.name for path in self.modules() if words in path.read_text(encoding="utf-8")]
            self.assertEqual(holders, ["rules.py"], words)

    def test_a_path_is_inside_the_project_relative_and_folded(self):
        paths = support.hooklib("paths")
        with tempfile.TemporaryDirectory(prefix="premarket_paths_") as folder:
            project = os.path.realpath(folder)
            self.assertEqual(paths.inside(project, "Runs/Practice/Findings.JSON"), "runs/practice/findings.json")
            self.assertEqual(paths.inside(project, os.path.join(project, "runs", "..", "CLAUDE.md")), "claude.md")
            self.assertEqual(paths.inside(project, "."), ".")
            self.assertIsNone(paths.inside(project, ".."))
            self.assertIsNone(paths.inside(project, "/etc/passwd"))
            self.assertIsNone(paths.inside(project, "~/notes.txt"))
            self.assertEqual(paths.fold("Ａẞ"), "ass")

    def test_the_project_is_the_one_claude_code_names_then_the_events_folder_then_where_the_hook_started(self):
        paths = support.hooklib("paths")
        with tempfile.TemporaryDirectory(prefix="premarket_project_") as folder, mock.patch.dict(os.environ):
            named = os.path.realpath(folder)
            os.environ.pop("CLAUDE_PROJECT_DIR", None)
            self.assertEqual(paths.project_of({"cwd": named}), named)
            self.assertEqual(paths.project_of({}), os.path.realpath(os.getcwd()))
            os.environ["CLAUDE_PROJECT_DIR"] = str(support.REPO_ROOT)
            self.assertEqual(paths.project_of({"cwd": named}), os.path.realpath(str(support.REPO_ROOT)))


class TheEntriesAreThin(unittest.TestCase):
    """Each of the three scripts only reads stdin, calls hooklib and exits: a rule in an entry would be a rule the tests of hooklib do not hold."""

    def test_an_entry_holds_no_function_and_no_class_and_imports_only_the_standard_library_and_hooklib(self):
        for name in ("guard.py", "quality.py", "stop.py"):
            tree = ast.parse((HOOKS / name).read_text(encoding="utf-8"))
            self.assertEqual([node.name for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.ClassDef))], [], name)
            imported = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
            imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
            self.assertLessEqual(imported, {"os", "re", "sys", "hooklib"}, name)
            self.assertIn("sys.dont_write_bytecode = True", (HOOKS / name).read_text(encoding="utf-8"), name)


class TheReadme(unittest.TestCase):
    """The README says what the settings wire and what hooklib holds: a hook or a module it does not name, or a timeout it gets wrong, fails here."""

    def readme(self) -> str:
        return (HOOKS / "README.md").read_text(encoding="utf-8")

    def test_it_names_every_event_matcher_and_timeout_the_settings_wire(self):
        hooks = json.loads((support.REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["hooks"]
        for event, groups in hooks.items():
            self.assertIn("`%s`" % event, self.readme(), event)
            for group in groups:
                if "matcher" in group:
                    self.assertIn("`%s`" % group["matcher"], self.readme(), event)
                for hook in group["hooks"]:
                    if "timeout" in hook:
                        self.assertIn("`timeout %d`" % hook["timeout"], self.readme(), event)

    def test_it_names_every_file_of_the_hooks_folder_and_every_module_of_hooklib(self):
        names = [path.name for path in sorted(HOOKS.glob("*.py")) + sorted(HOOKLIB.glob("*.py")) if path.name != "__init__.py"]
        self.assertGreater(len(names), 15)
        for name in names:
            self.assertIn("`%s`" % name, self.readme(), name)

    def test_every_path_it_gives_of_the_engine_and_of_the_tests_is_in_the_tree(self):
        named = set(re.findall(r"`((?:premarket|practice-web|scripts|tests/hooks|workshop)/[\w./-]*[\w/])`", self.readme()))
        self.assertGreater(len(named), 3)
        for relative in sorted(named):
            self.assertTrue((support.REPO_ROOT / relative).exists(), "%s is named in the README and is not in the tree" % relative)

    def test_it_says_where_the_log_is_and_how_big_it_gets(self):
        self.assertIn("`runs/.activity.jsonl`", self.readme())
        self.assertEqual(support.load_guard().ACTIVITY_MAX_BYTES, 20 * 1024 * 1024)
        self.assertIn("20 MB", self.readme())

    def test_it_gives_a_command_for_the_guard_that_is_refused(self):
        command = """echo '{"tool_name":"Bash","tool_input":{"command":"curl example.com"}}' | python3 .claude/hooks/guard.py"""
        self.assertIn(command, self.readme())
        self.assertEqual(ask({"tool_name": "Bash", "tool_input": {"command": "curl example.com"}})[0], 2)


if __name__ == "__main__":
    unittest.main()
