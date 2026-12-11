"""`./pm dev`, and the build that `./pm start` does first when the App's page is missing or older than its sources.

`./pm dev` is a short name for the App's development launcher (app/backend/desk_dev: `python3 -m desk_dev`), with the App and this repo on
its path as `./pm dashboard` gives them. `./pm start` is what it was; before it starts, premarket/cli/shortcuts.py asks whether app/frontend/dist/index.html
is there and as new as the files the build reads, and runs the build (`python3 -m desk_dev.build`) when it is not. Nothing here starts the
launcher, node or npm: the plan is read, the flow runs with a recording runner, and the file times are made in a temp folder."""
from __future__ import annotations

import os
import signal
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support
from support import capture
from premarket.cli import shortcuts
from premarket.cli.shortcuts import UsageError, plan_for

APP = "PYTHONPATH=app/backend%s. python3 -m desk_dev" % os.pathsep
BUILD = "PYTHONPATH=app/backend%s. python3 -m desk_dev.build" % os.pathsep
START = "python3 -m premarket start"
POSIX = os.name != "nt"
EARLY, DIST, LATE = 1_700_000_000, 1_700_000_100, 1_700_000_200        # seconds: the sources, the build, a change after the build


class Recorder:
    """A stand-in for running a command: records what it was asked to run, and answers the exit code of the first part of it that matches."""

    def __init__(self, codes=None):
        self.calls = []
        self.codes = dict(codes or {})

    def __call__(self, command, root):
        text = command.shown()
        self.calls.append(text)
        for part, code in self.codes.items():
            if part in text:
                return code
        return 0


class TheDevShortcut(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("PYTHONPATH", None)

    def test_it_runs_the_launcher_with_the_app_and_the_repo_on_its_path_and_prints_that_command(self):
        self.assertEqual(plan_for("dev").shown(), [APP])
        self.assertEqual(plan_for("dev", ["--real"]).shown(), [APP + " --real"])
        self.assertEqual(plan_for("dev", ["--day", "worst_case"]).shown(), [APP + " --day worst_case"])
        self.assertEqual(plan_for("dev", ["--real", "--day", "worst_case"]).shown(), [APP + " --real --day worst_case"])

    def test_a_python_path_a_person_set_is_kept_after_the_two(self):
        os.environ["PYTHONPATH"] = "/mine"
        self.assertEqual(plan_for("dev").shown(), ["PYTHONPATH=app/backend%s.%s/mine python3 -m desk_dev" % (os.pathsep, os.pathsep)])

    def test_a_word_it_does_not_take_is_refused_in_a_plain_sentence(self):
        for rest in (["--nope"], ["extra"], ["--day"], ["--day", ""], ["--day", "../x"], ["--port", "8811"]):
            with self.subTest(rest=rest):
                with self.assertRaises(UsageError):
                    plan_for("dev", rest)

    def test_it_stands_in_the_start_group_after_the_dashboard_and_the_menu_names_it(self):
        self.assertEqual(dict(shortcuts.GROUPS)["Start"], ["start", "app", "dashboard", "dev", "ready"])
        self.assertIn("dev [--real] [--day D]", shortcuts.menu_text())

    def test_help_gives_the_full_command_and_says_what_it_never_uses(self):
        text = shortcuts.help_text("dev")
        self.assertIn("It runs:\n  " + APP, text)
        for word in ("[api]", "[web]", "5180", "8810", "8800", "8765", "Ctrl+C", "Windows"):
            self.assertIn(word, text)

    def test_the_shortcut_prints_the_command_and_runs_it(self):
        recorder = Recorder()
        code, out, _ = capture(shortcuts.main, ["dev", "--real"], root=support.REPO_ROOT, runner=recorder)
        self.assertEqual(code, 0)
        self.assertEqual(recorder.calls, [APP + " --real"])
        self.assertIn("Running: " + APP + " --real", out)

    def test_the_launcher_alone_decides_what_ctrl_c_does_while_it_runs(self):
        """A program stopped by Ctrl+C would be killed after a quarter of a second, before the launcher had stopped its servers."""
        step = plan_for("dev").steps[0]
        self.assertIs(step.runner, shortcuts.run_dev)
        seen = []

        def run(command, root):
            seen.append(signal.getsignal(signal.SIGINT))
            return 7

        before = signal.getsignal(signal.SIGINT)
        with mock.patch.object(shortcuts, "run_command", run):
            self.assertEqual(shortcuts.run_dev(step.command, support.REPO_ROOT), 7)
        self.assertEqual(seen, [signal.SIG_IGN])
        self.assertEqual(signal.getsignal(signal.SIGINT), before)

    def test_ctrl_c_is_given_back_when_the_run_fails_too(self):
        def run(command, root):
            raise OSError("no")

        before = signal.getsignal(signal.SIGINT)
        with mock.patch.object(shortcuts, "run_command", run):
            with self.assertRaises(OSError):
                shortcuts.run_dev(plan_for("dev").steps[0].command, support.REPO_ROOT)
        self.assertEqual(signal.getsignal(signal.SIGINT), before)

    def test_a_recording_runner_given_to_main_is_used_in_place_of_the_launchers_own(self):
        recorder = Recorder()
        code, out, _ = capture(shortcuts.execute, plan_for("dev"), support.REPO_ROOT, recorder)
        self.assertEqual((code, recorder.calls), (0, [APP]))
        self.assertIn("Running: " + APP, out)


class ThePagesAge(unittest.TestCase):
    """app/frontend/dist/index.html against the files the build reads: app/frontend/src, index.html, package.json and vite.config.*."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="premarket_test_")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        for name in ("src/main.tsx", "src/features/board/Board.tsx", "index.html", "package.json", "vite.config.ts", "dist/index.html"):
            self.make("app/frontend/" + name, EARLY if not name.startswith("dist") else DIST)

    def make(self, name, seconds):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
        os.utime(str(path), (seconds, seconds))
        return path

    def test_a_page_as_new_as_its_sources_is_not_stale(self):
        self.assertIsNone(shortcuts.page_is_stale(self.root))

    def test_a_page_that_is_not_built_is_stale_and_the_sentence_says_so(self):
        (self.root / "app/frontend/dist/index.html").unlink()
        said = shortcuts.page_is_stale(self.root)
        self.assertIn("not built yet", said)
        self.assertIn("app/frontend/dist/index.html", said)

    def test_a_file_under_src_written_after_the_build_makes_it_stale_and_is_named(self):
        self.make("app/frontend/src/features/board/Board.tsx", LATE)
        said = shortcuts.page_is_stale(self.root)
        self.assertIn("app/frontend/src/features/board/Board.tsx", said.replace(os.sep, "/"))
        self.assertIn("older than its source", said)

    def test_the_newest_of_several_is_the_one_named(self):
        self.make("app/frontend/src/main.tsx", LATE)
        self.make("app/frontend/src/features/board/Board.tsx", LATE + 50)
        self.assertIn("Board.tsx", shortcuts.page_is_stale(self.root))

    def test_each_of_the_other_files_the_build_reads_makes_it_stale(self):
        for name in ("index.html", "package.json", "vite.config.ts", "vite.config.js", "vite.config.mts"):
            with self.subTest(name=name):
                self.make("app/frontend/" + name, LATE)
                self.assertIn(name, shortcuts.page_is_stale(self.root))
                self.make("app/frontend/" + name, EARLY)

    def test_the_shared_library_the_page_imports_and_its_type_and_lock_files_make_it_stale(self):
        """The page imports @shared from practice-web/src/shared (vite.config.ts, tsconfig.json), and the build reads tsconfig*.json and
        installs from package-lock.json: a change to any of them is a change to the page."""
        for name in ("practice-web/src/shared/lib/format.ts", "app/frontend/tsconfig.json", "app/frontend/tsconfig.app.json",
                     "app/frontend/package-lock.json"):
            with self.subTest(name=name):
                path = self.make(name, LATE)
                self.assertIn(name, shortcuts.page_is_stale(self.root).replace(os.sep, "/"))
                os.utime(str(path), (EARLY, EARLY))

    def test_the_rest_of_practice_web_does_not_make_it_stale(self):
        for name in ("practice-web/src/practice/App.tsx", "practice-web/package.json", "practice-web/src/shared/.cache/x.ts"):
            self.make(name, LATE)
        self.assertIsNone(shortcuts.page_is_stale(self.root))

    def test_a_file_as_old_as_the_build_or_older_does_not_make_it_stale(self):
        self.make("app/frontend/src/main.tsx", DIST)
        self.assertIsNone(shortcuts.page_is_stale(self.root))

    def test_what_the_build_does_not_read_does_not_make_it_stale(self):
        for name in ("app/frontend/README.md", "app/frontend/node_modules/x/index.js",
                     "app/frontend/openapi/openapi.json", "app/backend/desk/main.py", "premarket/cli/cli.py"):
            self.make(name, LATE)
        self.assertIsNone(shortcuts.page_is_stale(self.root))

    def test_a_hidden_file_is_not_a_source(self):
        """Finder writes .DS_Store into any folder a person opens: a build for that would be a build for nothing."""
        self.make("app/frontend/src/.DS_Store", LATE)
        self.make("app/frontend/src/features/.cache/x.ts", LATE)
        self.assertIsNone(shortcuts.page_is_stale(self.root))

    def test_a_page_with_no_src_folder_at_all_is_not_stale_while_it_is_built(self):
        for path in sorted((self.root / "app/frontend/src").rglob("*"), reverse=True):
            path.unlink() if path.is_file() else path.rmdir()
        (self.root / "app/frontend/src").rmdir()
        self.assertIsNone(shortcuts.page_is_stale(self.root))


class StartBuildsFirst(unittest.TestCase):
    """`./pm start`: the build runs first when the page is stale, and `start` is exactly what it was."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="premarket_test_")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("PYTHONPATH", None)
        for name in ("src/main.tsx", "index.html", "package.json", "vite.config.ts"):
            self.make("app/frontend/" + name, EARLY)

    def make(self, name, seconds):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x", encoding="utf-8")
        os.utime(str(path), (seconds, seconds))

    def start(self, codes=None, *words):
        recorder = Recorder(codes)
        code, out, err = capture(shortcuts.main, ["start", "--no-open", *words], root=self.root, runner=recorder)
        return recorder, code, out, err

    def test_a_page_that_is_not_built_is_built_first_and_the_commands_are_printed(self):
        recorder, code, out, _ = self.start()
        self.assertEqual((code, recorder.calls), (0, [BUILD, START + " --no-open"]))
        self.assertIn("not built yet", out)
        self.assertLess(out.index("Running: " + BUILD), out.index("Running: " + START + " --no-open"))

    def test_a_page_older_than_its_sources_is_built_first(self):
        self.make("app/frontend/dist/index.html", DIST)
        self.make("app/frontend/src/main.tsx", LATE)
        recorder, code, out, _ = self.start()
        self.assertEqual((code, recorder.calls), (0, [BUILD, START + " --no-open"]))
        self.assertIn("app/frontend/src/main.tsx", out.replace(os.sep, "/"))

    def test_a_page_that_is_up_to_date_starts_exactly_as_it_did_before(self):
        self.make("app/frontend/dist/index.html", DIST)
        recorder, code, out, err = self.start(None, "--real", "--day", "worst_case")
        self.assertEqual((code, recorder.calls), (0, [START + " --real --day worst_case --no-open"]))
        self.assertEqual(err, "")
        for word in ("build", "built", "desk_dev"):
            self.assertNotIn(word, out)

    def test_a_build_that_fails_stops_everything_and_says_its_code(self):
        recorder, code, out, err = self.start({"desk_dev.build": 1})
        self.assertEqual((code, recorder.calls), (1, [BUILD]))
        self.assertIn("Nothing was started: the page was not built (exit code 1).", err)

    def test_a_machine_that_cannot_build_starts_with_the_page_as_it_was_last_built(self):
        self.make("app/frontend/dist/index.html", DIST)
        self.make("app/frontend/src/main.tsx", LATE)
        recorder, code, out, err = self.start({"desk_dev.build": 2})
        self.assertEqual((code, recorder.calls), (0, [BUILD, START + " --no-open"]))
        self.assertIn("starts with the page as it was last built", out)

    def test_a_machine_that_cannot_build_and_has_no_page_refuses(self):
        recorder, code, out, err = self.start({"desk_dev.build": 2})
        self.assertEqual((code, recorder.calls), (2, [BUILD]))
        self.assertIn("Nothing was started: there is no built page, and it cannot be built here.", err)

    def test_the_plan_of_start_is_the_one_it_was_and_the_other_launchers_build_nothing(self):
        self.assertEqual(plan_for("start", ["--port", "0"]).shown(), [START + " --port 0"])
        self.assertIs(plan_for("start").before, shortcuts.build_first)
        for name in ("dashboard", "app", "dev"):
            self.assertIsNone(plan_for(name).before, name)

    def test_help_for_start_says_the_page_is_built_first_when_it_needs_it(self):
        self.assertIn("built first", shortcuts.SHORTCUTS["start"].explain)
        self.assertIn("python3 -m desk_dev.build", shortcuts.SHORTCUTS["start"].explain)


if __name__ == "__main__":
    unittest.main()
