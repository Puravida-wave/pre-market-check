"""`python3 -m premarket dashboard` and `python3 -m premarket start`, and `./pm dashboard` and `./pm start`: the engine's words for starting
the App (app/backend, `python3 -m desk`). The engine hands the terminal to the App as a process of its own, with the same options, and
never imports it. What the App does once started is held by app/backend/tests/test_launch.py, test_launch_ports.py and
test_launch_practice.py."""
from __future__ import annotations

import ast
import importlib.util
import os
import subprocess
import sys
import unittest
from argparse import Namespace
from unittest import mock

import support
from premarket.cli import cli, shortcuts

APP_SERVER = support.REPO_ROOT / "app" / "backend"
OPTIONS = ("--real", "--day", "--port", "--no-open", "--root")


def asked(**given):
    """The options of `dashboard` or `start` as the engine's parser gives them, each left out unless the test gives it."""
    return Namespace(**dict(dict(root=".", real=False, day=None, port=None, no_open=False), **given))


class TheShortCommands(unittest.TestCase):
    def test_pm_dashboard_and_pm_start_build_the_real_command(self):
        for verb in ("dashboard", "start"):
            table = [([], ["python3 -m premarket %s" % verb]), (["--real"], ["python3 -m premarket %s --real" % verb]),
                     (["--day", "worst_case"], ["python3 -m premarket %s --day worst_case" % verb]),
                     (["--real", "--day", "live", "--port", "8801", "--no-open"],
                      ["python3 -m premarket %s --real --day live --port 8801 --no-open" % verb]),
                     (["--port", "0", "--no-open"], ["python3 -m premarket %s --port 0 --no-open" % verb])]
            for rest, expected in table:
                with self.subTest(verb=verb, rest=rest):
                    self.assertEqual(shortcuts.plan_for(verb, rest).shown(), expected)

    def test_they_are_in_the_start_group_start_first_and_the_menu_names_them(self):
        self.assertEqual(dict(shortcuts.GROUPS)["Start"], ["start", "app", "dashboard", "dev", "ready"])
        for verb in ("start", "dashboard"):
            self.assertIn("%s [--real] [--day D]" % verb, shortcuts.menu_text())

    def test_a_bad_word_is_refused_in_a_plain_sentence(self):
        for verb in ("dashboard", "start"):
            for rest in (["--nope"], ["--port"], ["--port", "x"], ["extra"]):
                with self.subTest(verb=verb, rest=rest):
                    with self.assertRaises(shortcuts.UsageError):
                        shortcuts.plan_for(verb, rest)

    def test_each_subcommand_is_in_the_command_line_with_every_option(self):
        for verb in ("dashboard", "start"):
            with self.subTest(verb=verb):
                done = subprocess.run([sys.executable, "-m", "premarket", verb, "--help"], cwd=str(support.REPO_ROOT),
                                      env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"), capture_output=True, text=True, timeout=60)
                self.assertEqual(done.returncode, 0, done.stderr)
                for word in OPTIONS:
                    self.assertIn(word, done.stdout)


class TheHandOver(unittest.TestCase):
    def test_the_app_is_started_with_the_options_it_was_given_and_nothing_else(self):
        words, _ = cli.desk_command(asked(), with_practice=False)
        self.assertEqual(words, [sys.executable, "-m", "desk", "--root", "."])
        words, _ = cli.desk_command(asked(root="/r", real=True, day="worst_case", port=0, no_open=True), with_practice=True)
        self.assertEqual(words, [sys.executable, "-m", "desk", "--root", "/r", "--real", "--day", "worst_case", "--port", "0",
                                 "--no-open", "--with-practice"])

    def test_the_apps_server_and_this_engine_come_first_on_its_path_and_a_path_a_person_set_is_kept_after_them(self):
        first = [str(APP_SERVER), str(support.REPO_ROOT)]
        with mock.patch.dict(os.environ, clear=False):
            os.environ.pop("PYTHONPATH", None)
            _, env = cli.desk_command(asked(), with_practice=False)
            self.assertEqual(env["PYTHONPATH"].split(os.pathsep), first)
            os.environ["PYTHONPATH"] = "/somewhere/else"
            _, env = cli.desk_command(asked(), with_practice=False)
            self.assertEqual(env["PYTHONPATH"].split(os.pathsep), first + ["/somewhere/else"])

    def test_dashboard_starts_the_app_alone_and_start_starts_it_with_practice_in_the_place_of_this_program(self):
        for verb, beside in (("dashboard", False), ("start", True)):
            with self.subTest(verb=verb), mock.patch.object(cli, "command_desk", return_value=0) as hand_over:
                self.assertEqual(cli.main([verb, "--no-open"]), 0)
                self.assertEqual(hand_over.call_args.kwargs, {"with_practice": beside})


def found_but(*missing):
    """A stand-in for importlib.util.find_spec that finds every module but the ones named."""
    return lambda name: None if name in missing else object()


class TheAppIsStartedOnlyWhereItCanRun(unittest.TestCase):
    """The App needs Python 3.11 or later and its packages (app/backend/pyproject.toml). Where it cannot run, the engine says in one
    sentence what is missing and the one command that installs it, and exits 2: nothing is started, and no traceback is printed."""

    def test_a_python_older_than_3_11_is_named_with_the_command_that_installs_the_app_on_a_newer_one(self):
        problem = cli.desk_problem(version=(3, 9, 6), find=found_but())
        self.assertIn("Python 3.11 or later", problem)
        self.assertIn("Python 3.9.6", problem)
        self.assertIn('python3.11 -m pip install -e "%s"' % os.path.relpath(str(APP_SERVER)), problem)

    def test_a_python_without_the_apps_packages_names_them_and_the_command_that_installs_them(self):
        install = '%s -m pip install -e "%s"' % (os.path.basename(sys.executable), os.path.relpath(str(APP_SERVER)))
        for missing in (("fastapi",), ("uvicorn",), ("fastapi", "uvicorn")):
            with self.subTest(missing=missing):
                problem = cli.desk_problem(version=(3, 11, 9), find=found_but(*missing))
                self.assertEqual([name for name in ("fastapi", "uvicorn") if name in problem], list(missing))
                self.assertIn(install, problem)

    def test_a_python_that_can_run_the_app_has_no_problem(self):
        for version in ((3, 11, 0), (3, 13, 1)):
            with self.subTest(version=version):
                self.assertIsNone(cli.desk_problem(version=version, find=found_but()))

    def test_where_the_app_cannot_run_nothing_is_started_and_its_one_sentence_is_on_stderr_with_code_2(self):
        for given in ({"version": (3, 9, 6), "find": found_but()}, {"version": (3, 12, 1), "find": found_but("uvicorn")}):
            sentence = cli.desk_problem(**given)
            with self.subTest(given=given), mock.patch.object(cli, "desk_problem", return_value=sentence), \
                    mock.patch.object(cli.os, "execve") as started:
                code, out, err = support.capture(cli.command_desk, asked(), with_practice=False)
                self.assertEqual((code, out, err), (2, "", sentence + "\n"))
                self.assertEqual(started.call_count, 0)

    def test_the_check_asks_this_python_itself(self):
        problem = cli.desk_problem()
        if sys.version_info >= (3, 11) and all(importlib.util.find_spec(name) for name in ("fastapi", "uvicorn")):
            self.assertIsNone(problem)
        else:
            self.assertIsInstance(problem, str)


class TheEngineNeverImportsTheApp(unittest.TestCase):
    def test_no_file_of_the_engine_imports_the_app(self):
        found = []
        for path in sorted((support.REPO_ROOT / "premarket").rglob("*.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [alias.name for alias in node.names] if isinstance(node, ast.Import) else []
                names += [node.module or ""] if isinstance(node, ast.ImportFrom) else []
                found += [(path.name, name) for name in names if name.split(".")[0] == "desk"]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
