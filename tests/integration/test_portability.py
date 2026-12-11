"""The engine stays standard library only, Python 3.9 compatible, with no network or subprocess."""
from __future__ import annotations

import ast
import re
import sys
import tempfile
import unittest
from pathlib import Path

import support

ALLOWED_THIRD_PARTY = set()
FORBIDDEN_IMPORTS = {"socket", "subprocess", "urllib", "http", "requests", "httpx", "ftplib", "smtplib",
                     "pandas", "numpy", "yaml", "telnetlib", "asyncio", "multiprocessing"}


# The lab tool runs the engine and the guard hook in child processes, so that it tests the files in the folder and not its own
# copy. The AI judge asks the Claude Code the person is signed in to. The short commands and the scheduler (commands.py)
# start the engine. claude_run.py is the one place that starts Claude Code (`claude -p`), for the app, `./pm agent` and the
# scheduler alike. signin.py asks `claude auth status` who is signed in, and nothing else. agent_sdk.py is the other way to
# start the agent: it uses asyncio, because the Agent SDK is async, and it asks the guard script about each call. The desk dashboard
# starts, for a person, a run of the agents or a recheck, the scheduler and the Terminal's lines and questions (dashboard/source/processes.py),
# and asks the guard hook about each line of the Terminal before it runs (dashboard/source/terminal.py), each as a list of words with no
# shell. Nothing else may start a process. Each file is named by its path from premarket/ (listed_as), never by its name alone.
MAY_USE = {"launch/lab.py": {"subprocess"}, "judge/judge.py": {"subprocess"}, "launch/commands.py": {"subprocess"},
           "launch/claude_run.py": {"subprocess"}, "launch/signin.py": {"subprocess"}, "launch/agent_sdk.py": {"asyncio"},
           "dashboard/source/processes.py": {"subprocess"}, "dashboard/source/terminal.py": {"subprocess"}}
# How a program starts another, by any name: the subprocess module, asyncio's create_subprocess_*, os.system, os.popen, os.exec*,
# os.spawn*, os.fork, os.posix_spawn, pty, multiprocessing, and the same modules loaded by name (__import__, importlib).
# Only the files named in MAY_USE, and each only the way it is named there, may do any of it.
PROCESS_MODULES = {"subprocess", "pty", "multiprocessing", "concurrent.futures.process"}
PROCESS_CALLS = re.compile(r"^(?:os\.(?:system|popen|exec\w*|spawn\w*|posix_spawn\w*|fork\w*)|\w*\.?create_subprocess_\w+|"
                           r"create_subprocess_\w+|asyncio\.subprocess\.\w+)$")
LOADS_BY_NAME = {"__import__", "import_module"}
# The one module that may import a package that is not in the standard library: the agent's SDK, and only inside a function,
# so the engine still runs without it.
MAY_IMPORT = {"launch/agent_sdk.py": {"claude_agent_sdk"}}


def dotted(node):
    """'os.system' for the call os.system(...), 'create_subprocess_exec' for a bare name, '' for anything else."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return ""


def process_starts(source):
    """What in this source can start a process: {'subprocess'} for the module, {'asyncio'} for create_subprocess_*, and so on.

    It looks at imports (also `from subprocess import run`), at calls, and at modules loaded by name, so a start cannot hide
    behind a different spelling than `import subprocess`."""
    tree = ast.parse(source)
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names if alias.name in PROCESS_MODULES}
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            if node.module in PROCESS_MODULES:
                found.add(node.module)
            if node.module == "asyncio" and any(alias.name.startswith("create_subprocess") or alias.name == "subprocess"
                                                for alias in node.names):
                found.add("asyncio")
            if node.module == "os" and any(PROCESS_CALLS.match("os." + alias.name) for alias in node.names):
                found.add("os")
        elif isinstance(node, ast.Call):
            name = dotted(node.func)
            if name.startswith("os.") and PROCESS_CALLS.match(name):
                found.add("os")
            elif name.split(".")[-1].startswith("create_subprocess_"):
                found.add("asyncio")
            elif name.split(".")[-1] in LOADS_BY_NAME and node.args and isinstance(node.args[0], ast.Constant) \
                    and str(node.args[0].value).split(".")[0] in PROCESS_MODULES | {"os"}:
                found.add(str(node.args[0].value).split(".")[0])
            elif name.split(".")[-1] in LOADS_BY_NAME and node.args and not isinstance(node.args[0], ast.Constant):
                found.add("a module loaded by a name made at run time")
    return found


ENGINE = support.REPO_ROOT / "premarket"


def engine_files(base=ENGINE):
    """The engine: everything under premarket/ except Practice's server (premarket/practice/). The server has its own rules below."""
    return sorted(path for path in base.rglob("*.py") if path.relative_to(base).parts[0] != "practice")


def listed_as(path, base=ENGINE):
    """The name MAY_USE and MAY_IMPORT give an engine file: its path from premarket/, like "lab.py" or "dashboard/source/terminal.py". A
    file of the same name in another folder is another file, and the entry of the one never lets the other through."""
    return path.relative_to(base).as_posix()


def process_starters(base=ENGINE):
    """{the file, as listed_as names it: what in it can start a process}, for each engine file that can start one. Each file is seen
    under its own name, so two files of the same name in two folders are both seen."""
    found = {listed_as(path, base): process_starts(path.read_text(encoding="utf-8")) for path in engine_files(base)}
    return {name: starts for name, starts in found.items() if starts}


def server_files():
    return sorted((support.REPO_ROOT / "premarket" / "practice").glob("*.py"))


class Portability(unittest.TestCase):
    def test_files_parse_as_python_3_9_and_postpone_annotations(self):
        for path in engine_files():
            with self.subTest(file=path.name):
                source = path.read_text(encoding="utf-8")
                tree = ast.parse(source, feature_version=(3, 9))  # a match statement or 3.10+ syntax fails here
                if source.strip():
                    self.assertIn("from __future__ import annotations", source)
                self.assertFalse([n for n in ast.walk(tree) if type(n).__name__ == "Match"])

    def test_only_standard_library_and_nothing_that_touches_the_network(self):
        stdlib = set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names") else None
        for path in engine_files():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                for name in names:
                    top = name.split(".")[0]
                    with self.subTest(file=listed_as(path), module=name):
                        self.assertTrue(top not in FORBIDDEN_IMPORTS or top in MAY_USE.get(listed_as(path), set()))
                        if stdlib is not None and top != "premarket" and top not in MAY_IMPORT.get(listed_as(path), set()):
                            self.assertIn(top, stdlib)

    def test_the_judge_imports_no_sdk_at_all_it_asks_the_claude_code_the_person_is_signed_in_to(self):
        text = (support.REPO_ROOT / "premarket" / "judge" / "judge.py").read_text(encoding="utf-8")
        tree = ast.parse(text)
        imported = [alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
        imported += [node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module]
        self.assertNotIn("anthropic", imported)
        self.assertNotIn("claude_agent_sdk", imported)
        self.assertNotIn("ANTHROPIC_API_KEY", text)

    def test_the_agent_sdk_is_imported_only_inside_a_function(self):
        tree = ast.parse((support.REPO_ROOT / "premarket" / "launch" / "agent_sdk.py").read_text(encoding="utf-8"))
        at_the_top = [alias.name for node in tree.body if isinstance(node, ast.Import) for alias in node.names]
        at_the_top += [node.module for node in tree.body if isinstance(node, ast.ImportFrom) and node.module]
        self.assertNotIn("claude_agent_sdk", [name.split(".")[0] for name in at_the_top])
        inside = [alias.name for function in ast.walk(tree) if isinstance(function, ast.FunctionDef)
                  for node in ast.walk(function) if isinstance(node, ast.Import) for alias in node.names]
        self.assertEqual(inside, ["claude_agent_sdk"])

    def test_only_the_modules_named_above_start_processes_and_only_the_way_they_are_named(self):
        self.assertEqual(process_starters(), MAY_USE)

    def test_a_file_is_listed_by_its_path_so_a_file_of_the_same_name_elsewhere_is_not_let_through_by_its_entry(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            listed, namesake = base / "dashboard" / "source" / "processes.py", base / "dashboard" / "handlers" / "processes.py"
            for path in (listed, namesake):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("import subprocess\n", encoding="utf-8")
            self.assertEqual(process_starters(base), {"dashboard/handlers/processes.py": {"subprocess"},
                                                      "dashboard/source/processes.py": {"subprocess"}})
            self.assertEqual(MAY_USE.get(listed_as(listed, base)), {"subprocess"})
            self.assertIsNone(MAY_USE.get(listed_as(namesake, base)))

    def test_no_file_imports_the_short_commands(self):
        # premarket/cli/shortcuts.py is the menu a person types at. The app, the SDK, the scheduler and the lab share what they need
        # through premarket/launch/commands.py, reading.py and textutil.py, so none of the files loads a menu to get a function.
        for path in engine_files() + server_files():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module] + ["%s.%s" % (node.module, alias.name) for alias in node.names]
                with self.subTest(file=path.name):
                    self.assertNotIn("premarket.cli.shortcuts", names)

    def test_the_check_itself_sees_every_way_to_start_a_process(self):
        for source, expected in (
                ("import subprocess", {"subprocess"}), ("from subprocess import run", {"subprocess"}),
                ("import subprocess as sp", {"subprocess"}), ("import asyncio\nasyncio.create_subprocess_exec('ls')", {"asyncio"}),
                ("from asyncio import create_subprocess_shell", {"asyncio"}),
                ("import asyncio\nasyncio.subprocess.PIPE\nloop.create_subprocess_exec('ls')", {"asyncio"}),
                ("import os\nos.system('ls')", {"os"}), ("import os\nos.popen('ls')", {"os"}), ("import os\nos.execv('a', [])", {"os"}),
                ("import os\nos.spawnl(0, 'a')", {"os"}), ("from os import system", {"os"}), ("import pty", {"pty"}),
                ("import multiprocessing", {"multiprocessing"}), ("__import__('subprocess')", {"subprocess"}),
                ("import importlib\nimportlib.import_module('subprocess').run(['ls'])", {"subprocess"}),
                ("__import__(name)", {"a module loaded by a name made at run time"}),
                ("import os\nos.getcwd()\nimport asyncio\nasyncio.sleep(1)", set())):
            self.assertEqual(process_starts(source), expected, source)

    def test_pyproject_has_no_dependencies(self):
        text = (support.REPO_ROOT / "pyproject.toml").read_text()
        self.assertIn("dependencies = []", text)
        self.assertIn(">=3.9", text)


# The web app listens on 127.0.0.1 and starts the person's own Claude Code, through premarket/launch/claude_run.py. It is standard
# library only, and it never calls out: no HTTP client, no mail, no other language runtime. Only the engine runner (child.py)
# and the terminal start a process here, and the engine always runs in a fresh one: the app never imports the code that computes.
SERVER_FORBIDDEN = {"urllib.request", "urllib3", "requests", "httpx", "ftplib", "smtplib", "telnetlib", "pandas", "numpy",
                    "yaml", "asyncio", "multiprocessing", "http.client", "xmlrpc", "imaplib", "poplib", "ssl"}
SERVER_MAY_START_PROCESSES = {"child.py": {"subprocess"}, "terminal.py": {"pty", "os"}}   # os.execve, after pty.fork


class ServerPortability(unittest.TestCase):
    def test_there_is_a_server_to_check(self):
        self.assertTrue({"__init__.py", "agent.py", "handler.py", "routes.py"} <= {path.name for path in server_files()})

    def test_files_parse_as_python_3_9_and_postpone_annotations(self):
        for path in server_files():
            with self.subTest(file=path.name):
                source = path.read_text(encoding="utf-8")
                tree = ast.parse(source, feature_version=(3, 9))
                self.assertIn("from __future__ import annotations", source)
                self.assertFalse([n for n in ast.walk(tree) if type(n).__name__ == "Match"])

    def test_only_standard_library_and_no_call_to_anything_outside(self):
        stdlib = set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names") else None
        for path in server_files():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module]
                for name in names:
                    with self.subTest(file=path.name, module=name):
                        self.assertNotIn(name, SERVER_FORBIDDEN)
                        self.assertNotIn(name.split(".")[0], SERVER_FORBIDDEN)   # urllib.parse is fine, urllib.request is not
                        if stdlib is not None and name.split(".")[0] != "premarket":
                            self.assertIn(name.split(".")[0], stdlib)

    def test_only_the_engine_runner_and_the_terminal_start_a_process_and_never_through_a_shell(self):
        found = {path.name: process_starts(path.read_text(encoding="utf-8")) for path in server_files()}
        self.assertEqual({name: starts for name, starts in found.items() if starts}, SERVER_MAY_START_PROCESSES)
        for path in server_files():
            source = path.read_text(encoding="utf-8")
            for bad in ("shell=True", "os.system", "os.popen", "eval(", "exec(", "pickle", "__import__"):
                with self.subTest(file=path.name, text=bad):
                    self.assertNotIn(bad, source)

    def test_nothing_in_the_server_names_a_path_of_this_machine(self):
        for path in server_files():
            with self.subTest(file=path.name):
                self.assertNotIn("/Users/", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
