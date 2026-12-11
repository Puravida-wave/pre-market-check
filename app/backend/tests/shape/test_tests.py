"""The shape of the App's own tests, and what one file breaks when it is judged alone. The rules that make sense for tests hold every file
of app/backend/tests and the helpers of the repo's tests/ they import; the files that may break a rule are listed in
tests/shape/rules/tables.py, empty on purpose."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from shape.rules.exceptions import NO_BARE_EXCEPT, excused_paths
from shape.rules.files import app_test_files, files_of_the_tests, repo_helpers
from shape.rules.holding import assert_holds
from shape.rules.honest_tests import EVERY_TEST_ASSERTS, NO_SLEEP
from shape.rules.hygiene import dependencies
from shape.rules.judge import (
    ENGINE_RULES,
    SERVER_RULES,
    TEST_FILE_RULES,
    judge_source,
    name_of,
    rules_for,
    syntax,
    syntax_offences,
)
from shape.rules.layers import THE_ENGINE_IMPORTS_NOTHING_OF_THE_APP, THE_SEAM_IMPORTS_NOTHING_OF_THE_SERVER
from shape.rules.reading import PACKAGE, REPO_TESTS, TESTS, Module, Rule, parsed
from shape.rules.size import TEST_PARAMETER_COUNT
from shape.rules.tables import LAYERS
from shape.rules.twice import NOTHING_TWICE

SERVER = "app/backend/desk/views/morning.py"
CLEAN = '"""A module."""\nfrom __future__ import annotations\n'
BARE = "try:\n    x()\nexcept:\n    raise\n"
SLEEPS = '"""A helper."""\nfrom __future__ import annotations\n\nimport time\n\n\ndef settle():\n    time.sleep(1)\n'
LATER_PYTHON = "type X = int\n"


@pytest.fixture(scope="module")
def the_tests() -> list[Module]:
    return parsed(files_of_the_tests(), lambda path: path.stem)


def test_the_test_files_parse_as_the_oldest_python_the_app_runs_on() -> None:
    problems = syntax_offences(files_of_the_tests())
    assert problems == [], "\n".join(problems)


@pytest.mark.parametrize("rule", TEST_FILE_RULES, ids=[name_of(rule) for rule in TEST_FILE_RULES])
def test_every_file_of_the_tests_keeps_the_rule(rule: Rule, the_tests: list[Module]) -> None:
    assert len(the_tests) > 100, "the tests were not read, so the rule would hold for nothing"
    assert_holds(rule, the_tests)


def test_every_exception_has_a_reason_a_person_and_a_day() -> None:
    assert excused_paths() == set()


@pytest.mark.parametrize("entry", [
    "app/backend/desk/main.py: later", "no reason", ": a reason of enough words", "a/b.py: kept for three words",
    "a/b.py: kept for three words by the team on 2026-12-08", "a/b.py: kept for three words, by Team on 2026-12-08",
    "a/b.py: kept for three words, by Claude on 2026-12-08", "a/b.py: kept for three words, by Ada Lovelace on 2026-13-40",
    "a/b.py: kept, by Ada Lovelace on 2026-12-08", "a/b.py: kept for three words, by Ada Lovelace",
])
def test_a_bad_exception_is_refused(entry: str) -> None:
    with pytest.raises(ValueError, match=r"."):
        excused_paths((entry,))


def test_a_good_exception_names_its_file() -> None:
    assert excused_paths(("a/b.py: kept for three words, by Ada Lovelace on 2026-12-08",)) == {"a/b.py"}


def test_every_layer_is_of_a_folder_or_a_module_that_is_there() -> None:
    gone = [name for name in LAYERS if not ((PACKAGE / f"{name}.py").is_file() or (PACKAGE / name).is_dir())]
    assert gone == [], "LAYERS names folders or modules that desk does not have: take them out, or write them"


def test_every_folder_of_desk_is_in_a_layer() -> None:
    folders = sorted(path.name for path in PACKAGE.iterdir() if path.is_dir() and path.name != "__pycache__")
    assert [name for name in folders if name not in LAYERS] == []


def test_the_layers_are_the_seven_there_are() -> None:
    assert set(LAYERS.values()) == {"seam", "view", "action", "http", "schema", "command", "app"}


def test_every_dependency_the_rule_allows_is_imported_by_the_name_it_gives() -> None:
    allowed = dependencies()
    assert {"fastapi", "starlette", "uvicorn", "pydantic", "typing_extensions"} <= allowed
    assert [name for name in sorted(allowed) if importlib.util.find_spec(name) is None] == []


def test_a_server_file_that_breaks_a_rule_is_named_by_path_line_and_sentence() -> None:
    assert judge_source(SERVER, CLEAN + "\n" + BARE) == [f"{SERVER}:6  {NO_BARE_EXCEPT.sentence}  (except:)"]


def test_a_clean_file_has_no_offender() -> None:
    assert judge_source(SERVER, CLEAN) == []


@pytest.mark.parametrize("relative", [
    "app/frontend/src/main.tsx", "app/backend/desk/README.md", "app/backend/pyproject.toml", "tests/test_other.py",
    "docs/dashboard/contract.md", "scripts/check_dashboard.py", "practice-web/src/x.py",
])
def test_a_file_the_rules_do_not_hold_is_judged_by_nothing(relative: str) -> None:
    assert (rules_for(relative), judge_source(relative, BARE)) == ((), [])


def test_a_module_of_the_engine_is_judged_by_the_engines_rule_alone() -> None:
    relative = "premarket/practice/routes.py"
    assert rules_for(relative) == ENGINE_RULES
    assert judge_source(relative, BARE + "from desk import main\n") == [
        f"{relative}:5  {THE_ENGINE_IMPORTS_NOTHING_OF_THE_APP.sentence}  (imports desk)"]


def test_a_file_that_does_not_parse_is_named_with_the_syntax_sentence() -> None:
    found = judge_source(SERVER, CLEAN + LATER_PYTHON)
    assert [line.split("  ")[1] for line in found] == [syntax()]
    assert found[0].startswith(f"{SERVER}:3"), found


def test_a_test_file_is_held_to_the_rules_of_tests_and_a_server_file_to_those_of_the_server() -> None:
    relative = "app/backend/tests/test_morning.py"
    broken = CLEAN + "def test_a():\n    run()\n"
    assert [line.split("  ")[1] for line in judge_source(relative, broken)] == [EVERY_TEST_ASSERTS.sentence]
    assert EVERY_TEST_ASSERTS.sentence not in " ".join(judge_source(SERVER, broken))


def test_the_workshops_own_helpers_are_held_to_the_honesty_rules_and_not_to_the_size_limits() -> None:
    source = (CLEAN + "import time\n\n\ndef api(self, a, b, c, d, e, f):\n    pass\n\n\ndef wait_for(check):\n    time.sleep(1)\n\n\n"
              "def settle():\n    time.sleep(1)\n")
    assert judge_source("tests/server_support.py", source) == [f"tests/server_support.py:15  {NO_SLEEP.sentence}  (calls time.sleep)"]
    elsewhere = [line.split("  ")[1] for line in judge_source("app/backend/tests/desk_support.py", source)]
    assert elsewhere == [TEST_PARAMETER_COUNT.sentence, NO_SLEEP.sentence, NO_SLEEP.sentence]


def test_a_module_of_the_seam_that_imports_a_server_is_named_when_one_file_is_judged() -> None:
    relative = "app/backend/desk/sources/days.py"
    found = judge_source(relative, CLEAN + "from desk.views import morning\n")
    assert found == [f"{relative}:3  {THE_SEAM_IMPORTS_NOTHING_OF_THE_SERVER.sentence}  (imports desk.views)"]


def test_every_rule_of_the_server_but_the_one_that_reads_every_file_judges_one_file() -> None:
    assert set(rules_for(SERVER)) == set(SERVER_RULES) - {NOTHING_TWICE}
    assert rules_for("app/backend/tests/desk_support.py") == TEST_FILE_RULES
    assert rules_for("app/backend/tests/a_folder_written_today/new_support.py") == TEST_FILE_RULES


def folders(root: Path, app: dict[str, str], repo: dict[str, str]) -> tuple[Path, Path]:
    """An App's tests folder and a repo's tests/ folder under `root`, holding these modules (a name with a slash is in a subfolder)."""
    made = root / "app_tests", root / "tests"
    for folder, modules in zip(made, (app, repo), strict=True):
        for name, source in modules.items():
            path = folder / f"{name}.py"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding="utf-8")
    made[1].mkdir(exist_ok=True)
    return made


def test_every_file_under_the_apps_tests_is_judged_in_any_folder(tmp_path: Path) -> None:
    app, _repo = folders(tmp_path, {"test_a": "", "deep/inner/new_support": "", "deep/test_b": ""}, {})
    assert [path.relative_to(app).as_posix() for path in app_test_files(app)] == ["deep/inner/new_support.py", "deep/test_b.py",
                                                                                   "test_a.py"]


def test_a_helper_of_the_repos_tests_that_an_app_test_imports_and_that_sleeps_is_named_without_being_listed(tmp_path: Path) -> None:
    app, repo = folders(tmp_path, {"test_sample": "from new_support import settle\n"}, {"new_support": SLEEPS})
    assert repo_helpers(app, repo) == ("new_support",)
    found = judge_source("tests/new_support.py", SLEEPS, app, repo)
    assert found == [f"tests/new_support.py:8  {NO_SLEEP.sentence}  (calls time.sleep)"]


def test_the_same_module_that_no_app_test_imports_is_judged_by_nothing(tmp_path: Path) -> None:
    app, repo = folders(tmp_path, {"test_sample": "import os\n"}, {"new_support": SLEEPS})
    assert (repo_helpers(app, repo), judge_source("tests/new_support.py", SLEEPS, app, repo)) == ((), [])


def test_a_helper_of_a_helper_is_found_too_and_from_a_test_in_any_folder(tmp_path: Path) -> None:
    app, repo = folders(tmp_path, {"deep/test_sample": "import outer\n"}, {"outer": "import inner\n", "inner": SLEEPS})
    assert repo_helpers(app, repo) == ("inner", "outer")


def test_what_one_of_the_workshops_two_helpers_imports_is_the_workshops_and_is_not_searched(tmp_path: Path) -> None:
    app, repo = folders(tmp_path, {"test_sample": "import support\n"}, {"support": "import theirs\n", "theirs": SLEEPS})
    assert repo_helpers(app, repo) == ("support",)


def test_every_way_to_import_is_followed(tmp_path: Path) -> None:
    sample = "import a\nimport b.c as d\nfrom e import f\n\n\ndef late():\n    import g\n"
    app, repo = folders(tmp_path, {"test_sample": sample}, {"a": "", "b": "", "e": "", "g": "", "h": ""})
    assert repo_helpers(app, repo) == ("a", "b", "e", "g")


def test_a_name_the_apps_tests_have_themselves_is_theirs_and_not_the_repos(tmp_path: Path) -> None:
    app, repo = folders(tmp_path, {"test_sample": "import own_support\nimport shape.rules\n", "own_support": "", "shape/rules": ""},
                        {"own_support": SLEEPS, "shape": SLEEPS})
    assert repo_helpers(app, repo) == ()


def test_only_a_python_module_straight_in_the_repos_tests_is_a_helper(tmp_path: Path) -> None:
    app, repo = folders(tmp_path, {"test_sample": "import new_support\n"}, {"new_support": ""})
    paths = ("tests/new_support.py", "tests/sub/new_support.py", "scripts/new_support.py", "tests/new_support.txt")
    assert [rules_for(path, app, repo) == TEST_FILE_RULES for path in paths] == [True, False, False, False]


def test_a_test_that_does_not_parse_is_named_by_its_file_and_not_passed_over(tmp_path: Path) -> None:
    app, repo = folders(tmp_path, {"test_sample": LATER_PYTHON}, {})
    with pytest.raises(SyntaxError, match=r"test_sample\.py"):
        repo_helpers(app, repo)


def test_a_helper_that_does_not_parse_is_named_by_the_syntax_sentence(tmp_path: Path) -> None:
    app, repo = folders(tmp_path, {"test_sample": "import broken\n"}, {"broken": LATER_PYTHON})
    found = judge_source("tests/broken.py", LATER_PYTHON, app, repo)
    assert [line.split("  ")[1] for line in found] == [syntax()]


def test_the_helpers_of_the_real_tests_are_found_and_each_is_judged() -> None:
    helpers = repo_helpers()
    assert {"support", "server_support"} <= set(helpers)
    assert [name for name in helpers if not (REPO_TESTS / f"{name}.py").is_file()] == []
    assert {REPO_TESTS / f"{name}.py" for name in helpers} <= set(files_of_the_tests())
    assert all(rules_for(f"tests/{name}.py") == TEST_FILE_RULES for name in helpers)
    assert set(app_test_files()) <= set(files_of_the_tests())
    assert TESTS / "shape" / "test_tests.py" in files_of_the_tests()
