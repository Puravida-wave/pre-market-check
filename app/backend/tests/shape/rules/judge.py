"""Which rules judge which file, and what one file breaks.

The modules of app/backend/desk are held by SERVER_RULES; every file of app/backend/tests, and the helpers of the repo's tests/ they
import, by TEST_FILE_RULES; the modules of the engine by ENGINE_RULES. The tests run each rule over every file (tests/shape/);
judge_source judges one file, so a hook can ask it after an edit and hold the same rules by the same code."""
from __future__ import annotations

import re
from pathlib import Path

from shape.rules import exceptions, honest_tests, hygiene, layers, safety, size, twice
from shape.rules.exceptions import NO_BARE_EXCEPT, NO_BLIND_EXCEPT, NO_SWALLOWED_FAILURE, READER_SAYS_WHEN_IT_CANNOT_READ, offences
from shape.rules.files import is_a_repo_helper
from shape.rules.honest_tests import EVERY_TEST_ASSERTS, EVERY_TEST_RUNS, NO_SKIP, NO_SLEEP, NO_WEB_TOOL_IN_A_TEST
from shape.rules.hygiene import (
    FUTURE_ANNOTATIONS,
    NO_ASSERT_IN_THE_SERVER,
    NO_GLOBAL,
    NO_LEFTOVER_MARKS,
    NO_MUTABLE_MODULE_STATE,
    NO_UNSEEN_CHARACTER,
    PUBLIC_NAMES_SAY_WHAT_THEY_ANSWER,
    STANDARD_LIBRARY_ONLY,
)
from shape.rules.layers import (
    A_SCHEMA_IS_ONLY_MODELS,
    A_VIEW_NEVER_SPEAKS_HTTP,
    ONE_MODULE_STARTS_PROCESSES,
    ONLY_THE_COMMAND_PRINTS,
    SAY_WHICH_LAYER,
    THE_ENGINE_IMPORTS_NOTHING_OF_THE_APP,
    THE_SEAM_ALONE_TOUCHES_A_FILE,
    THE_SEAM_IMPORTS_NOTHING_OF_THE_SERVER,
    THE_SEAM_KNOWS_NO_HTTP,
    THE_SEAM_TAKES_NO_REQUEST,
)
from shape.rules.reading import REPO_ROOT, REPO_TESTS, TESTS, Rule, module_of, oldest_python, package_name, parse
from shape.rules.safety import NO_NETWORK_BUT_WHERE_THE_APP_BINDS, NO_SHELL_NO_EVAL, THE_TOKEN_COMES_FROM_SECRETS
from shape.rules.size import (
    FUNCTION_LENGTH,
    HELPER_LENGTH,
    MODULE_LENGTH,
    NESTING_DEPTH,
    PARAMETER_COUNT,
    TEST_LENGTH,
    TEST_MODULE_LENGTH,
    TEST_NESTING_DEPTH,
    TEST_PARAMETER_COUNT,
)
from shape.rules.tables import layer_of
from shape.rules.twice import NOTHING_TWICE

SERVER_RULES = (
    FUTURE_ANNOTATIONS, FUNCTION_LENGTH, PARAMETER_COUNT, NESTING_DEPTH, MODULE_LENGTH, NO_BARE_EXCEPT, NO_BLIND_EXCEPT,
    NO_SWALLOWED_FAILURE, READER_SAYS_WHEN_IT_CANNOT_READ, PUBLIC_NAMES_SAY_WHAT_THEY_ANSWER, STANDARD_LIBRARY_ONLY, SAY_WHICH_LAYER,
    THE_SEAM_ALONE_TOUCHES_A_FILE, A_VIEW_NEVER_SPEAKS_HTTP, THE_SEAM_KNOWS_NO_HTTP, THE_SEAM_IMPORTS_NOTHING_OF_THE_SERVER,
    THE_SEAM_TAKES_NO_REQUEST, A_SCHEMA_IS_ONLY_MODELS, ONE_MODULE_STARTS_PROCESSES, ONLY_THE_COMMAND_PRINTS, NO_MUTABLE_MODULE_STATE,
    NO_LEFTOVER_MARKS, NO_GLOBAL, NO_ASSERT_IN_THE_SERVER, NO_UNSEEN_CHARACTER, NOTHING_TWICE, NO_SHELL_NO_EVAL,
    THE_TOKEN_COMES_FROM_SECRETS, NO_NETWORK_BUT_WHERE_THE_APP_BINDS,
)
TEST_FILE_RULES = (
    FUTURE_ANNOTATIONS, HELPER_LENGTH, TEST_LENGTH, TEST_PARAMETER_COUNT, TEST_NESTING_DEPTH, TEST_MODULE_LENGTH, NO_BARE_EXCEPT,
    NO_BLIND_EXCEPT, NO_SWALLOWED_FAILURE, NO_LEFTOVER_MARKS, NO_GLOBAL, NO_UNSEEN_CHARACTER, NO_SLEEP, NO_SKIP, EVERY_TEST_ASSERTS,
    EVERY_TEST_RUNS, NO_WEB_TOOL_IN_A_TEST,
)
ENGINE_RULES = (THE_ENGINE_IMPORTS_NOTHING_OF_THE_APP,)
# NOTHING_TWICE reads every file of the engine and of desk: it is the source gate's (tests/source/), not a rule for one file alone.
SERVER_RULES_ALONE = tuple(rule for rule in SERVER_RULES if rule is not NOTHING_TWICE)

SERVER_FILE = re.compile(r"app/backend/desk/.+\.py")
TEST_FILE = re.compile(r"app/backend/tests/.+\.py")
ENGINE_FILE = re.compile(r"premarket/.+\.py")


def name_of(rule: Rule) -> str:
    """The name a rule is kept under in its family, in small letters: `no_sleep` for NO_SLEEP. A test that holds it is named so."""
    families = (exceptions, honest_tests, hygiene, layers, safety, size, twice)
    names: dict[int, str] = {}
    for family in families:
        for name, value in vars(family).items():
            names.setdefault(id(value), name)   # the name it is first given, not a shorter one its proofs use
    return names[id(rule)].lower()


def syntax() -> str:
    """The sentence of the rule every file of the App keeps: it parses as the oldest Python the App runs on."""
    major, minor = oldest_python()
    return (f"Python {major:d}.{minor:d} syntax only: the code must run on the oldest Python the App runs on (requires-python in "
            "app/backend/pyproject.toml).")


def syntax_offences(files: list[Path]) -> list[str]:
    """Every file that does not parse as the oldest Python the App runs on, as failure lines."""
    found = []
    for path in files:
        try:
            parse(path.read_text(encoding="utf-8"))
        except SyntaxError as problem:
            found.append(f"{path.relative_to(REPO_ROOT).as_posix()}:{problem.lineno or 1:d}  {syntax()}  ({problem.msg})")
    return found


def rules_for(relative: str, folder: Path = TESTS, repo_tests: Path = REPO_TESTS) -> tuple[Rule, ...]:
    """The rules that judge the file at this path from the repo's root, with forward slashes; none for a file the rules do not hold."""
    if SERVER_FILE.fullmatch(relative):
        return SERVER_RULES_ALONE
    if ENGINE_FILE.fullmatch(relative):
        return ENGINE_RULES
    return TEST_FILE_RULES if TEST_FILE.fullmatch(relative) or is_a_repo_helper(relative, folder, repo_tests) else ()


def syntax_line(problem: SyntaxError, relative: str) -> str:
    """A file that does not parse, in the words of the rules: the file the error names (a helper read to find the others), or this one."""
    named = Path(problem.filename).resolve() if problem.filename and problem.filename != "<unknown>" else None
    shown = named.relative_to(REPO_ROOT).as_posix() if named is not None and REPO_ROOT in named.parents else relative
    return f"{shown}:{problem.lineno or 1:d}  {syntax()}  ({problem.msg})"


def judge_source(relative: str, source: str, folder: Path = TESTS, repo_tests: Path = REPO_TESTS) -> list[str]:
    """Every place one file breaks the rules of its kind, as failure lines. It judges that file alone; what it reads besides is what it
    needs to know: which helpers of the tests make a check, and which modules of the repo's tests/ the App's tests import."""
    try:
        rules = rules_for(relative, folder, repo_tests)
        name = package_name(REPO_ROOT / relative) if SERVER_FILE.fullmatch(relative) else Path(relative).stem
        module = module_of(source, name, layer_of(name), relative) if rules else None
    except SyntaxError as problem:
        return [syntax_line(problem, relative)]
    return [line for rule in rules for line in offences(rule, [module])] if module else []
