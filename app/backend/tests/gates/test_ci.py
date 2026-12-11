"""CI runs what scripts/check_dashboard.py runs, by the same command, and docs/dashboard/harness.md says what the script does.

These tests hold CI and the harness page, with the App's jobs. The workflow is read as jobs and steps, not as text
(tests/workflow_support.py): each job's commands are the expected ones, nothing is switched off, no command hides a failure, and the last
job waits for every other. Each way to switch a part of CI off is written below as a changed copy of the workflow, and each must have a
problem. One ruff holds the code: the version CI installs is the one app/backend[dev] pins."""
from __future__ import annotations

import re
import tomllib
from collections.abc import Callable

import pytest
import support
import workflow_support as workflow
from scripts_support import script

check = script("check_dashboard")

WORKFLOW = support.REPO_ROOT / ".github" / "workflows" / "ci.yml"
PAGE = support.REPO_ROOT / "docs" / "dashboard" / "harness.md"
BACKEND = support.REPO_ROOT / "app" / "backend" / "pyproject.toml"
ONE_COMMAND = "python3 scripts/check_dashboard.py"
RUFF = 'python3 -m pip install "ruff==${RUFF_VERSION}"'
STALE = 'stale="$(git status --porcelain --untracked-files=all -- %s)"'
SETUP_NODE = ("      - uses: actions/setup-node@v7\n        with:\n          node-version: 22\n          cache: npm\n"
              "          cache-dependency-path: |\n            app/frontend/package-lock.json\n"
              "            practice-web/package-lock.json\n\n      - name: Install the App's page packages")
APP_PAGE_PACKAGES = "      - name: Install the App's page packages\n        working-directory: app/frontend\n        run: npm ci\n\n"
APP_PAGE_BUILD = "      - name: Build the App's page\n        working-directory: app/frontend\n        run: npm run build\n"


def swap(text: str, old: str, new: str) -> str:
    """The workflow with one piece changed. The piece must be there: a mutant that changes nothing proves nothing."""
    assert old in text, old
    return text.replace(old, new, 1)


def without_lines(text: str, *needles: str) -> str:
    """The workflow less every line that holds one of these words."""
    lines = text.splitlines(keepends=True)
    kept = [line for line in lines if not any(needle in line for needle in needles)]
    assert len(kept) < len(lines), needles
    return "".join(kept)


# Each is a way to switch a part of CI off, or to leave it green when it is red. The workflow with the change must have a problem.
CI_MUTANTS: tuple[tuple[str, Callable[[str], str]], ...] = (
    ("the step `npm run typecheck` is deleted", lambda t: swap(t, "      - run: npm run typecheck\n", "")),
    ("the unit test step is commented out", lambda t: swap(t, "        run: python3 -m unittest discover -s tests",
                                                            "        # run: python3 -m unittest discover -s tests\n        run: true #")),
    ("`npm test` can no longer fail the job", lambda t: swap(t, "      - run: npm test ", "      - run: npm test || true ")),
    ("the web apps job is switched off", lambda t: swap(t, "  webapp:\n", "  webapp:\n    if: false\n")),
    ("the App's page is no longer built in CI", lambda t: swap(t, APP_PAGE_BUILD, "")),
    ("the App's committed bundle is no longer compared", lambda t: without_lines(t, "-- app/frontend/dist)")),
    ("Practice's committed bundle is no longer compared", lambda t: without_lines(t, "-- practice-web/dist)")),
    ("the final job no longer waits for the dashboard job", lambda t: swap(t, "needs: [python, webapp, dashboard, lint, evals]",
                                                                          "needs: [python, webapp, lint, evals]")),
    ("the dashboard job does not run the command", lambda t: swap(t, f"        run: {ONE_COMMAND}", "        run: echo skipped")),
    ("the dashboard job runs the command and hides its result", lambda t: swap(t, f"run: {ONE_COMMAND}", f"run: {ONE_COMMAND} || true")),
    ("the dashboard job has no Node", lambda t: swap(t, SETUP_NODE, "      - name: Install the App's page packages")),
    ("the dashboard job does not install the App's page", lambda t: swap(t, APP_PAGE_PACKAGES, "")),
    ("the dashboard job does not install the App's server", lambda t: without_lines(t, 'pip install -e "app/backend[dev]"')),
    ("the dashboard job is switched off", lambda t: swap(t, "  dashboard:\n", "  dashboard:\n    if: false\n")),
    ("bash is no longer the shell, so `| tee` hides a failing suite",
     lambda t: swap(t, "defaults:\n  run:\n    shell: bash\n\njobs:", "jobs:")),
    ("the check that the tests left the checkout clean is deleted",
     lambda t: without_lines(t, "git status --porcelain\n", 'test -z "$(git status --porcelain)"')),
    ("ruff is no longer pinned", lambda t: swap(t, RUFF, "python3 -m pip install ruff")),
    ("CI's ruff is not the App's", lambda t: swap(t, 'RUFF_VERSION: "', 'RUFF_VERSION: "1')),
    ("a job cannot fail the run", lambda t: swap(t, "  evals:\n", "  evals:\n    continue-on-error: true\n")),
)


def expected_commands() -> dict[str, tuple[str, ...]]:
    """The commands each job must run: Practice's npm scripts come from the gates themselves, the rest is what the workflow was written to
    run."""
    practice = tuple(f"npm run {need.what}" for gate in check.build_gates() for step in gate.steps if step.folder == check.PRACTICE_WEB
                     for need in step.needs if need.kind == "script")
    return {
        "python": ('python3 -m unittest discover -s tests -v 2>&1 | tee "$RUNNER_TEMP/unittest.log"', "git status --porcelain",
                   'test -z "$(git status --porcelain)" || { echo "::error::a test wrote into the checkout (files above)"; exit 1; }'),
        "webapp": ("npm ci", *practice, "npm test", "npm run build", "npm ci", "npm run build",
                   STALE % "practice-web/dist", STALE % "app/frontend/dist"),
        "dashboard": ("npm ci", "npm ci", 'python3 -m pip install -e "app/backend[dev]"', ONE_COMMAND),
        "lint": (RUFF, "ruff check --output-format=github ."),
        "evals": ('python3 scripts/ci_evals_gate.py --runs-dir "$RUNNER_TEMP/evals"',),
    }


def the_apps_ruff() -> str:
    """The ruff app/backend[dev] installs: one exact version, or the whole requirement when it is not pinned to one."""
    with BACKEND.open("rb") as file:
        dev = tomllib.load(file)["project"]["optional-dependencies"]["dev"]
    wanted = [requirement for requirement in dev if re.match(r"ruff\b", requirement)]
    return wanted[0].removeprefix("ruff==") if len(wanted) == 1 else " ".join(wanted)


def ruff_problems(text: str) -> list[str]:
    """CI and the App hold the code with one ruff: the version CI installs is the one app/backend[dev] pins."""
    ci = str(workflow.mapping(workflow.load(text).get("env")).get("RUFF_VERSION", ""))
    return [] if ci == the_apps_ruff() else [f"CI installs ruff {ci or '(no version)'} and app/backend[dev] installs {the_apps_ruff()}"]


def problems(text: str) -> list[str]:
    toolchains = {"dashboard": ("actions/setup-python", "actions/setup-node"), "webapp": ("actions/setup-node",)}
    return workflow.problems(text, expected_commands(), exactly=("dashboard",), toolchains=toolchains) + ruff_problems(text)


def the_workflow() -> str:
    return WORKFLOW.read_text(encoding="utf-8")


def test_the_workflow_as_it_is_has_no_problem() -> None:
    assert problems(the_workflow()) == []


def test_the_dashboard_job_runs_the_one_command_a_person_runs_and_nothing_else_of_its_own() -> None:
    job = workflow.jobs_of(workflow.load(the_workflow()))["dashboard"]
    assert workflow.commands_of(job)[-1] == ONE_COMMAND
    assert ONE_COMMAND in PAGE.read_text(encoding="utf-8")


@pytest.mark.parametrize(("what", "change"), CI_MUTANTS, ids=[what for what, _ in CI_MUTANTS])
def test_every_way_to_switch_a_part_of_ci_off_is_found(what: str, change: Callable[[str], str]) -> None:
    assert problems(change(the_workflow())) != [], f"CI would stay green when: {what}"


def test_a_problem_names_the_job() -> None:
    found = problems(swap(the_workflow(), "  webapp:\n", "  webapp:\n    if: false\n"))
    assert found == ["job webapp is switched off with `if: false`"]


def test_a_ruff_that_is_not_the_apps_is_named_with_both_versions() -> None:
    found = problems(swap(the_workflow(), 'RUFF_VERSION: "', 'RUFF_VERSION: "1'))
    assert found == [f"CI installs ruff 1{the_apps_ruff()} and app/backend[dev] installs {the_apps_ruff()}"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", the_apps_ruff()), "app/backend[dev] pins ruff to one version"


def test_the_reader_takes_a_commented_step_for_no_step_and_a_text_block_for_its_lines() -> None:
    text = ("jobs:\n  a:\n    steps:\n      # - run: one\n      - run: |\n          two  # not a comment of the shell\n          # three\n"
            "          four\n      - run: five # six\n")
    job = workflow.jobs_of(workflow.load(text))["a"]
    assert workflow.commands_of(job) == ["two  # not a comment of the shell", "four", "five"]


def the_page() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_the_page_names_the_command_and_every_gate_key() -> None:
    assert ONE_COMMAND in the_page()
    assert [gate.name for gate in check.build_gates() if f"`{gate.key}`" not in the_page()] == []


def test_the_page_names_what_fails_a_test_that_did_not_run() -> None:
    assert [name for name in ("app/backend/tests/ran.py", check.RUNNER, check.JUDGE) if f"`{name}`" not in the_page()] == []


def test_the_page_says_how_a_guide_quotes_a_file() -> None:
    assert "quoted: path:first-last" in the_page()


def test_the_page_says_the_two_things_harness_means_here() -> None:
    assert [words for words in ("the agent's harness", "the code's harness") if words not in the_page().lower()] == []
