"""scripts/check_dashboard.py runs the gates of docs/dashboard/contract.md ("The harness"), in its order, and tells a person what failed and
why.

These tests hold it over the App's folders and run the script's own parts with small stand-ins: no gate is run here, so nothing starts,
nothing is built and no network is used. What they hold: the gates are the contract's table, every test file of the App is run by exactly
one gate, every gate reports even when one fails, a step that cannot run says what is missing, no step installs, fetches or starts
anything, every pytest step judges that every test ran and has a temp folder of its own, and every place a step names is in the tree, so a
place that was moved or removed is found. tests/gates/test_ci.py holds CI and the harness page."""
from __future__ import annotations

import io
import json
import posixpath
import re
from pathlib import Path
from unittest import mock

import pytest
import support
from scripts_support import script

check = script("check_dashboard")

REPO = support.REPO_ROOT
CONTRACT = REPO / "docs" / "dashboard" / "contract.md"
NOT_FOR_A_CHECK = ("npx", "pip", "pip3", "curl", "wget", "git", "gh", "install", "ci", "i", "add", "update")   # whole words of a command
PORTS_OF_THE_APPS = ("8765", "8800")
# Where the test files are, from the folder their runner runs in: pytest in app/backend, vitest in the App's web folder and in Practice's
# for the shared rules.
TEST_FILES = ((check.BACKEND, "tests"), (check.FRONTEND, "src"), (check.PRACTICE_WEB, "src/shared/rules"))


def harness_table() -> list[tuple[str, ...]]:
    """The rows of the table of "The harness" in docs/dashboard/contract.md: gate, what it holds, where."""
    section = CONTRACT.read_text(encoding="utf-8").split("\n## The harness", 1)[1].split("\n## ", 1)[0]
    rows = [tuple(cell.strip() for cell in line.strip().strip("|").split("|")) for line in section.splitlines() if line.startswith("|")]
    return rows[2:]


def places_named(where: str) -> list[str]:
    """The paths a "Where" cell names in backticks (a command or a job's name in backticks is not a path)."""
    return [token for token in re.findall(r"`([^`]+)`", where) if "/" in token and " " not in token]


def steps() -> list[check.Step]:
    """Every step of every gate, in order."""
    return [step for gate in check.build_gates() for step in gate.steps]


def words_after(step: check.Step, tool: str) -> tuple[str, ...]:
    """What a step gives the test runner it runs: the words after `pytest` or after `vitest`."""
    return step.command[step.command.index(tool) + 1:]


def under(path: str, folder: str) -> bool:
    """Whether a path is the folder or lies in it."""
    return path == folder or path.startswith(folder.rstrip("/") + "/")


def glob_matches(pattern: str, path: str) -> bool:
    """A glob as vitest reads one: `**` is any number of folders, `*` any name within one folder."""
    parts = re.split(r"(\*\*|\*)", pattern)
    return re.fullmatch("".join(".*" if part == "**" else "[^/]*" if part == "*" else re.escape(part) for part in parts), path) is not None


def runs(step: check.Step, folder: str, path: str) -> bool:
    """Whether a step runs this test file, a path from `folder`, as its test runner chooses: pytest runs what lies under a path it names and
    under none it ignores; vitest runs a file whose path holds a filter it names and that no --exclude glob matches."""
    if step.folder != folder:
        return False
    if "pytest" in step.command:
        words = words_after(step, "pytest")
        ignored = [word.split("=", 1)[1] for word in words if word.startswith("--ignore=")]
        return any(under(path, word) for word in words if not word.startswith("-")) and not any(under(path, word) for word in ignored)
    if "vitest" in step.command:
        words = words_after(step, "vitest")
        excluded = [words[at + 1] for at, word in enumerate(words) if word == "--exclude"]
        filters = [word for at, word in enumerate(words) if not word.startswith("-") and (at == 0 or words[at - 1] != "--exclude")]
        return any(name in path for name in filters) and not any(glob_matches(pattern, path) for pattern in excluded)
    return False


def is_test_file(path: Path) -> bool:
    """A module pytest collects (`test_*.py`), or a file vitest runs (`*.test.ts`, `*.test.tsx`)."""
    return (path.name.startswith("test_") and path.suffix == ".py") or path.name.endswith((".test.ts", ".test.tsx"))


def every_test_file() -> list[tuple[str, str]]:
    """Every test file of the App, and of the shared rules: (the folder its runner runs in, its path from there)."""
    found = []
    for folder, inside in TEST_FILES:
        base = REPO / folder
        found += [(folder, path.relative_to(base).as_posix()) for path in sorted((base / inside).rglob("*")) if is_test_file(path)]
    return found


def result(status: str) -> check.Result:
    return check.Result(status, 0.0, "the output of the step")


def one_step_gates(*keys: str) -> list[check.Gate]:
    return [check.Gate(key, "Gate " + key, (check.Step("step of " + key, ("python3", "-c", "pass")),)) for key in keys]


def run_main(arguments: list[str], gates: list[check.Gate], statuses: dict[str, str]) -> tuple[int, str, list[str]]:
    """main() over stand-in gates, where each step answers the status its label is given in `statuses`."""
    ran: list[str] = []

    def runner(step: check.Step, repo: Path, temp: str, timeout: int) -> check.Result:
        del repo, temp, timeout
        ran.append(step.label)
        return result(statuses.get(step.label, check.PASSED))

    out = io.StringIO()
    code = check.main(arguments, repo=REPO, gates=gates, runner=runner, out=out)
    return code, out.getvalue(), ran


def test_the_gates_are_the_rows_of_the_contract_in_its_order() -> None:
    assert [gate.name for gate in check.build_gates()] == [row[0] for row in harness_table()]


def test_every_file_and_folder_a_row_names_is_there() -> None:
    for gate, _holds, where in harness_table():
        for path in places_named(where):
            assert list(REPO.glob(path.rstrip("/"))), f"{gate} names {path}, which is not there"


def test_every_gate_has_a_key_and_a_step_to_run() -> None:
    gates = check.build_gates()
    assert len({gate.key for gate in gates}) == len(gates)
    assert all(gate.steps for gate in gates)


def test_every_test_file_of_the_app_is_run_by_exactly_one_gate() -> None:
    found = every_test_file()
    assert len(found) > 100, found
    for folder, path in found:
        by = [step.label for step in steps() if runs(step, folder, path)]
        assert len(by) == 1, f"{folder}/{path} is run by {len(by)} steps: {by}"


def test_every_place_a_gate_names_holds_a_test() -> None:
    found = every_test_file()
    for step in steps():
        if {"pytest", "vitest"} & set(step.command):
            assert any(runs(step, folder, path) for folder, path in found), f"{step.label} runs no test file"


def test_the_apps_imports_and_nothing_twice_are_judged_by_one_source_of_truth_and_not_by_the_screens_shape() -> None:
    boundaries = "src/rules/boundaries.test.ts"
    by = [(gate.key, step.label) for gate in check.build_gates() for step in gate.steps if runs(step, check.FRONTEND, boundaries)]
    assert by == [("source", "the App's boundaries")]


def test_the_tests_of_this_script_run_in_the_first_gate() -> None:
    first = check.build_gates()[0].steps[0]
    assert runs(first, check.BACKEND, "tests/gates/test_check_dashboard.py")
    assert "tests/gates" not in check.OWNED_FOLDERS.values()


def test_a_gate_owns_its_folder_and_a_new_test_file_anywhere_else_joins_the_first_gate_by_itself() -> None:
    first = check.build_gates()[0].steps[0]
    ignored = [word for word in first.command if word.startswith("--ignore=")]
    assert ignored == [f"--ignore={folder}" for folder in check.OWNED_FOLDERS.values()]
    assert runs(first, check.BACKEND, "tests/test_an_area_written_today.py")
    for key, folder in check.OWNED_FOLDERS.items():
        owned = check.owned_step(key)
        assert [word for word in words_after(owned, "pytest") if not word.startswith("-")] == [folder]
        assert runs(owned, check.BACKEND, f"{folder}/test_written_today.py")
        assert not runs(first, check.BACKEND, f"{folder}/test_written_today.py")


def test_a_gate_whose_folder_is_not_there_says_which(tmp_path: Path) -> None:
    assert check.missing(check.owned_step("page"), tmp_path, "") == "app/backend/tests/page is not there"
    (tmp_path / "app" / "backend" / "tests" / "page").mkdir(parents=True)
    assert check.missing(check.owned_step("page"), tmp_path, "") is None


def test_a_failing_gate_does_not_stop_the_next_one() -> None:
    code, text, ran = run_main([], one_step_gates("a", "b", "c"), {"step of a": check.FAILED})
    assert ran == ["step of a", "step of b", "step of c"]
    assert code == 1
    assert "2 of 3 gates passed." in text


def test_a_failing_step_shows_what_it_said_and_a_passing_one_does_not() -> None:
    _code, text, _ran = run_main([], one_step_gates("a", "b"), {"step of a": check.FAILED})
    assert text.count("the output of the step") == 1
    assert "step of a" in text


def test_every_step_of_a_gate_runs_even_when_the_first_fails() -> None:
    gate = check.Gate("g", "Gate g", (check.Step("one", ("x",)), check.Step("two", ("y",))))
    _code, _text, ran = run_main([], [gate], {"one": check.FAILED})
    assert ran == ["one", "two"]


def test_the_worst_step_is_the_status_of_the_gate() -> None:
    assert check.worst([result(check.PASSED), result(check.CANNOT)]) == check.CANNOT
    assert check.worst([result(check.CANNOT), result(check.FAILED), result(check.TIMED_OUT)]) == check.FAILED
    assert check.worst([result(check.PASSED)]) == check.PASSED


def test_only_runs_the_gates_named_and_a_wrong_key_is_refused_with_the_keys() -> None:
    _code, _text, ran = run_main(["--only", "a,c"], one_step_gates("a", "b", "c"), {})
    assert ran == ["step of a", "step of c"]
    code, text, ran = run_main(["--only", "nope"], one_step_gates("a", "b"), {})
    assert (code, ran) == (2, [])
    assert "nope" in text
    assert "a, b" in text


def test_list_names_every_gate_and_runs_nothing() -> None:
    code, text, ran = run_main(["--list"], one_step_gates("a", "b"), {})
    assert (code, ran) == (0, [])
    assert "Gate a" in text
    assert "Gate b" in text


def test_a_step_that_could_not_run_fails_the_run_unless_it_is_allowed() -> None:
    gates = one_step_gates("a")
    assert run_main([], gates, {"step of a": check.CANNOT})[0] == 1
    assert run_main(["--allow-missing"], gates, {"step of a": check.CANNOT})[0] == 0
    assert run_main(["--allow-missing"], gates, {"step of a": check.FAILED})[0] == 1


def test_a_failure_longer_than_the_limit_says_how_to_see_the_rest() -> None:
    out = io.StringIO()
    check.show_output(check.Result(check.FAILED, 0.0, "\n".join(f"line {n}" for n in range(10))), 3, out)
    assert "line 2" in out.getvalue()
    assert "line 3" not in out.getvalue()
    assert "7 more lines" in out.getvalue()


def web_repo(tmp_path: Path, scripts: dict[str, str]) -> Path:
    """A repo of its own with app/frontend/package.json holding these npm scripts."""
    (tmp_path / "app" / "frontend").mkdir(parents=True)
    (tmp_path / "app" / "frontend" / "package.json").write_text(json.dumps({"scripts": scripts}), encoding="utf-8")
    return tmp_path


def missing_of(repo: Path, *needs: check.Need, folder: str = ".") -> str | None:
    return check.missing(check.Step("x", ("x",), folder=folder, needs=needs), repo, "")


def test_a_script_that_package_json_does_not_have_is_named_with_its_folder(tmp_path: Path) -> None:
    repo = web_repo(tmp_path, {"build": "vite build"})
    assert missing_of(repo, check.Need("script", "typecheck"), folder="app/frontend") == "app/frontend/package.json has no script typecheck"


def test_a_script_that_package_json_has_is_not_missing(tmp_path: Path) -> None:
    assert missing_of(web_repo(tmp_path, {"typecheck": "tsc --noEmit"}), check.Need("script", "typecheck"), folder="app/frontend") is None


def test_a_file_that_is_not_there_is_named(tmp_path: Path) -> None:
    assert missing_of(web_repo(tmp_path, {}), check.Need("path", "tests/test_nothing.py")) == "tests/test_nothing.py is not there"


def test_a_missing_node_modules_says_where_to_install_and_that_nothing_is_installed_for_the_person(tmp_path: Path) -> None:
    repo = web_repo(tmp_path, {})
    for web in ("app/frontend", "practice-web"):
        assert missing_of(repo, check.Need("path", f"{web}/node_modules/.bin/vitest")) == (
            f"{web}/node_modules/.bin/vitest is not there (run npm ci in {web}; this script installs nothing)")


def test_a_tool_that_is_not_installed_is_named(tmp_path: Path) -> None:
    said = missing_of(web_repo(tmp_path, {}), check.Need("tool", "no-such-tool-here"))
    assert said == "no-such-tool-here is not installed (this script installs nothing)"


def test_a_python_package_the_tests_need_is_asked_of_the_python3_the_step_runs_and_named_with_the_install(tmp_path: Path) -> None:
    repo = web_repo(tmp_path, {})
    said = missing_of(repo, check.Need("module", "json"), check.Need("module", "no_such_module_here"), check.Need("module", "nor_this_one"))
    assert said == ('python3 cannot import no_such_module_here, nor_this_one '
                    '(pip install -e "app/backend[dev]"; this script installs nothing)')
    assert missing_of(repo, check.Need("module", "json")) is None


def test_a_file_made_by_an_earlier_step_is_looked_for_in_the_temporary_folder(tmp_path: Path) -> None:
    repo, built = web_repo(tmp_path, {}), tmp_path / "built"
    step = check.Step("x", ("x",), needs=(check.Need("path", check.TEMP + "/dist/index.html"),))
    (built / "dist").mkdir(parents=True)
    assert check.missing(step, repo, str(built)) == f"{built / 'dist' / 'index.html'} is not there"
    (built / "dist" / "index.html").write_text("<html>", encoding="utf-8")
    assert check.missing(step, repo, str(built)) is None


def test_a_step_with_everything_it_needs_has_nothing_missing(tmp_path: Path) -> None:
    assert missing_of(web_repo(tmp_path, {}), check.Need("path", "app/frontend/package.json")) is None


def run_python(code: str, timeout: int = 20) -> check.Result:
    return check.run_step(check.Step("s", ("python3", "-c", code)), REPO, "", timeout)


def test_a_step_that_exits_zero_passed_and_its_output_is_kept() -> None:
    outcome = run_python("print('all well')")
    assert (outcome.status, outcome.output.strip()) == (check.PASSED, "all well")


def test_a_step_that_exits_nonzero_failed_with_its_output_and_its_error_stream() -> None:
    outcome = run_python("import sys; print('said'); print('and said', file=sys.stderr); sys.exit(3)")
    assert outcome.status == check.FAILED
    assert "said" in outcome.output
    assert "and said" in outcome.output


def test_a_program_that_is_not_there_could_not_run() -> None:
    assert check.run_step(check.Step("s", ("no-such-program-here",)), REPO, "", 5).status == check.CANNOT


def test_a_step_that_takes_too_long_timed_out() -> None:
    assert run_python("import time; time.sleep(30)", timeout=1).status == check.TIMED_OUT


def test_a_step_writes_no_bytecode_and_no_colour_and_gets_its_own_variables() -> None:
    step = check.Step("s", ("python3",), env=(("NODE_ENV", "test"),))
    with mock.patch.dict("os.environ", {"FORCE_COLOR": "0"}):
        env = check.environment(step)
    assert (env["PYTHONDONTWRITEBYTECODE"], env["NODE_ENV"], env["NO_COLOR"]) == ("1", "test", "1")
    assert "FORCE_COLOR" not in env


def test_no_command_installs_fetches_commits_or_names_a_port_of_the_apps() -> None:
    for step in steps():
        assert set(step.command) & set(NOT_FOR_A_CHECK) == set(), step.label
        assert not [port for port in PORTS_OF_THE_APPS if port in " ".join(step.command)], step.label


def test_npm_only_runs_a_script_and_the_tools_of_a_web_folder_come_from_its_node_modules() -> None:
    for step in steps():
        if step.command[0] == "npm":
            assert step.command[1] == "run", step.label
        elif step.folder in (check.FRONTEND, check.PRACTICE_WEB) and "vitest" not in step.command[:3]:
            assert step.command[0].startswith("node_modules/.bin/"), step.label


def test_the_folders_no_agent_reads_are_named_only_to_be_left_out() -> None:
    for step in steps():
        for at, word in enumerate(step.command):
            if word in check.NEVER_LINTED:
                assert step.command[at - 1] == "--extend-exclude", step.label


def test_the_vitest_steps_run_in_the_mode_the_tests_need_and_the_build_in_production() -> None:
    for step in steps():
        if "vitest" in step.command:
            assert ("NODE_ENV", "test") in step.env, step.label
        if step.command[0].endswith("/vite"):
            assert ("NODE_ENV", "production") in step.env, step.label


@pytest.mark.parametrize("step", [step for step in steps() if "pytest" in step.command], ids=lambda step: step.label)
def test_every_pytest_step_judges_that_every_test_ran_in_a_temp_folder_of_its_own(step: check.Step) -> None:
    words = words_after(step, "pytest")
    assert "--every-test-runs" in words
    temps = [word.split("=", 1)[1] for word in words if word.startswith("--basetemp=")]
    assert len(temps) == 1
    assert temps[0].startswith(check.TEMP + "/")
    assert [word for other in steps() for word in other.command].count(f"--basetemp={temps[0]}") == 1


def places_named_by(step: check.Step) -> list[str]:
    """The places of the tree a step names, from the repo: its folder, the paths it needs, and the paths in its command. What is installed
    (node_modules) or made by the run ({temp}) is left out, and so are vitest's filters, which are parts of a path (a test above holds
    them), and the folders ruff is told to leave out, which a copy of the repo may not have."""
    command = step.command[:step.command.index("vitest")] if "vitest" in step.command else step.command
    left_out = [command[at + 1] for at, word in enumerate(command[:-1]) if word == "--extend-exclude"]
    words = [word for word in command if "/" in word and not word.startswith(("-", "node_modules/", check.TEMP)) and word not in left_out]
    needs = [need.what for need in step.needs if need.kind == "path" and check.TEMP not in need.what and "/node_modules/" not in need.what]
    return [step.folder, *needs, *(posixpath.normpath(f"{step.folder}/{word}") for word in words)]


def is_in_the_tree(place: str) -> bool:
    """Whether a place, a path or a glob from the repo, is there. "." is the repo itself, which a glob cannot be asked for."""
    return place == "." or bool(list(REPO.glob(place)))


def test_every_place_a_step_names_is_in_the_tree_so_a_place_moved_or_removed_is_found() -> None:
    for step in steps():
        assert [place for place in places_named_by(step) if not is_in_the_tree(place)] == [], step.label


def test_a_folder_that_is_only_left_out_need_not_be_there_so_a_copy_without_it_still_runs_every_gate() -> None:
    lint = check.build_gates()[-1].steps[0]
    assert [place for place in places_named_by(lint) if place in check.NEVER_LINTED] == []


def test_the_repo_itself_is_in_the_tree_and_a_place_that_is_not_there_is_not() -> None:
    assert is_in_the_tree(".")
    assert is_in_the_tree(check.RUNNER)
    assert not is_in_the_tree("app/backend/tests/a_folder_nobody_made")


def folders_of_a_bundle(tmp_path: Path) -> tuple[Path, Path]:
    committed, built = tmp_path / "committed", tmp_path / "built"
    for folder in (committed, built):
        (folder / "assets").mkdir(parents=True)
        (folder / "index.html").write_text("<html>", encoding="utf-8")
        (folder / "assets" / "a.js").write_text("one", encoding="utf-8")
    return committed, built


def test_two_folders_with_the_same_files_do_not_differ(tmp_path: Path) -> None:
    assert check.differences(*folders_of_a_bundle(tmp_path)) == []


def test_a_file_that_changed_one_that_was_added_and_one_that_is_gone_are_each_named(tmp_path: Path) -> None:
    committed, built = folders_of_a_bundle(tmp_path)
    (built / "assets" / "a.js").write_text("two", encoding="utf-8")
    (built / "assets" / "new.js").write_text("x", encoding="utf-8")
    (committed / "assets" / "old.js").write_text("x", encoding="utf-8")
    assert check.differences(committed, built) == [
        "only in the committed bundle: assets/old.js", "only in the built bundle: assets/new.js", "differs: assets/a.js"]


def test_the_internal_step_exits_one_and_says_how_to_build_it_when_they_differ(tmp_path: Path) -> None:
    committed, built = folders_of_a_bundle(tmp_path)
    (built / "assets" / "a.js").write_text("two", encoding="utf-8")
    out = io.StringIO()
    assert check.same_files(str(committed), str(built), out) == 1
    assert "differs: assets/a.js" in out.getvalue()
    assert "Run: cd app/frontend && npm run build, then commit app/frontend/dist, new files included." in out.getvalue()
    assert check.same_files(str(committed), str(committed), io.StringIO()) == 0
