"""Every lesson of the workshop has a place in the desk App, and a test that proves it (the gate `principles`).

docs/learning-map.md is the source of truth for the deck: its "Lesson" lines are the principles. docs/dashboard/principles.md says where
the App keeps each. This test reads both. A lesson with no row fails, a row for a lesson the deck no longer has fails, and a row fails when
the place it names is not a screen of the App or the test it names is not there.

A place is a screen a person opens from the bar, by the words of its tab: the `label` of each screen of the SCREENS list in
app/frontend/src/app/screens.ts, the one list the bar and the router are both built from, read from that file and never written here. The
bar holds those screens and nothing else. The run strip, the Terminal and the sandbox tools are drawn beside every screen and are not
screens: a row may name them in plain words beside a screen in bold, never in bold, so a bold word that is not a tab of the bar fails.

A test is named in one format for both kinds, `<path from the repo's root>::<name>`, as the page's own introduction says:
- `app/backend/tests/<path>.py::test_<name>`: a `def test_<name>` at the module's top or in a `Test*` class, which is what pytest collects.
  It is read from the source with ast: the module is never imported, so naming a test runs nothing of it.
- `app/frontend/src/<path>.test.ts(x)::<words>`: a test whose title, in `it(...)` or `test(...)`, holds those words.
A path anywhere else (the engine's tests/test_*.py, a file that is not a test), or one that leaves its folder, names no test."""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest
from support import REPO_ROOT

Row = dict[str, str]

LEARNING_MAP = REPO_ROOT / "docs" / "learning-map.md"
PRINCIPLES = REPO_ROOT / "docs" / "dashboard" / "principles.md"
SCREENS = REPO_ROOT / "app" / "frontend" / "src" / "app" / "screens.ts"
LESSONS_HEADING = "## The workshop's lessons"
PARTS_HEADING = "## The nine parts of an agent system"
WHERE, TESTS = "Where a person sees it", "Tests"
BACKEND_TESTS, FRONTEND_SRC = "app/backend/tests/", "app/frontend/src/"
WEB_TEST_FILES = (".test.ts", ".test.tsx")
PLACE_IN_BOLD = re.compile(r"\*\*([^*]+)\*\*")
CODE_SPAN = re.compile(r"`([^`]+)`")
TEST_REFERENCE = re.compile(r"`([^`\s]+\.(?:py|tsx?))::([^`]+)`")
# The title of a web test: the first string of `it('...')`, `test('...')` and `it.each(rows)('...')`, quotes escaped or not.
WEB_TEST = re.compile(r"\b(?:it|test)(?:\.each\([^)]*\))?\s*\(\s*(?P<quote>['\"`])"
                      r"(?P<title>(?:\\.|(?!(?P=quote)).)*)(?P=quote)", re.DOTALL)
# A field of a screen in the SCREENS list: its `id` or its `label`, each a quoted text.
SCREEN_FIELD = re.compile(r"\b(?P<field>id|label):\s*(?P<quote>['\"`])(?P<text>(?:\\.|(?!(?P=quote)).)*)(?P=quote)")
SCREENS_LIST = "export const SCREENS"


# ---- what the page, the deck and the bar say -------------------------------------------------------------------------------------------
def lessons_of_the_deck(text: str) -> list[str]:
    """The bullets under each "**Lesson:**" line of the learning map, in order."""
    found, inside = [], False
    for line in text.splitlines():
        if line.startswith("**Lesson:**"):
            inside = True
        elif inside and line.startswith("- "):
            found.append(line[2:].strip())
        elif inside and line.strip():
            inside = False
    return found


def table_under(page: str, heading: str) -> list[Row]:
    """The rows of the first table under a heading of the principles page, each as {column name: cell}. [] when the heading or its table
    is not there."""
    _, heading_found, after = page.partition(heading)
    section = after.split("\n## ", 1)[0] if heading_found else ""
    rows = [split_row(line) for line in section.splitlines() if line.startswith("|")]
    if len(rows) < 2:
        return []
    header, body = rows[0], rows[2:]
    return [dict(zip(header, cells, strict=False)) for cells in body]


def split_row(line: str) -> list[str]:
    """The cells of one line of a markdown table."""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def first_cell(row: Row) -> str:
    """The lesson or the part a row is about, for a failure's sentence."""
    return row.get("Lesson") or row.get("Part") or ""


def screen_fields(source: str, field: str) -> list[str]:
    """The `id` or the `label` of each screen of the SCREENS list of screens.ts, in the order of the tabs. [] when there is no such list.
    The interface above the list (`label: string`) and its comments hold no quoted text, so they give nothing."""
    _, listed, after = source.partition(SCREENS_LIST)
    listing = after.split("\n]", 1)[0] if listed else ""
    return [found["text"] for found in SCREEN_FIELD.finditer(listing) if found["field"] == field]


# ---- what counts as a test that is there -----------------------------------------------------------------------------------------------
def web_titles(source: str) -> list[str]:
    """The titles of the tests a web file declares: what stands in the quotes of `it(...)` and `test(...)`, not a word in a comment or an
    import."""
    titles = []
    for found in WEB_TEST.finditer(source):
        line_start = source.rfind("\n", 0, found.start()) + 1
        if not source[line_start:found.start()].lstrip().startswith(("//", "*", "/*")):
            titles.append(found.group("title"))
    return titles


def python_tests(source: str, filename: str = "<source>") -> set[str]:
    """The tests pytest collects from a module, read from its source: each `def test*` at its top or in a `Test*` class. A helper, a def
    inside a test and a method of a class of another name are no test."""
    found: set[str] = set()
    for node in ast.parse(source, filename=filename).body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test"):
            found.add(node.name)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            found.update(inner.name for inner in node.body if isinstance(inner, ast.FunctionDef) and inner.name.startswith("test"))
    return found


def app_test_file(root: Path, path: str) -> Path | None:
    """The file a reference names, when it is a test of the App that is there: a .py under app/backend/tests, or a .test.ts(x) under
    app/frontend/src. None for a path anywhere else, one that leaves its folder, or a file that is not there."""
    if path.startswith(BACKEND_TESTS) and path.endswith(".py"):
        folder = root / BACKEND_TESTS
    elif path.startswith(FRONTEND_SRC) and path.endswith(WEB_TEST_FILES):
        folder = root / FRONTEND_SRC
    else:
        return None
    file = (root / path).resolve()
    return file if file.is_relative_to(folder.resolve()) and file.is_file() else None


def named_test_exists(root: Path, path: str, name: str) -> bool:
    """Whether the reference `path::name` names a test that is there: a test pytest collects under that name, or a vitest test whose title
    holds those words."""
    file = app_test_file(root, path)
    if file is None:
        return False
    source = file.read_text(encoding="utf-8")
    if file.suffix == ".py":
        return name in python_tests(source, str(file))
    return any(name in title for title in web_titles(source))


# ---- the page holds every lesson ------------------------------------------------------------------------------------------------------
@pytest.fixture
def deck() -> list[str]:
    """The lessons of docs/learning-map.md, in order."""
    return lessons_of_the_deck(LEARNING_MAP.read_text(encoding="utf-8"))


@pytest.fixture
def page() -> str:
    """docs/dashboard/principles.md as it is now."""
    return PRINCIPLES.read_text(encoding="utf-8")


@pytest.fixture
def lessons(page: str) -> list[Row]:
    """The rows of the page's table of lessons."""
    return table_under(page, LESSONS_HEADING)


@pytest.fixture
def parts(page: str) -> list[Row]:
    """The rows of the page's table of the nine parts."""
    return table_under(page, PARTS_HEADING)


@pytest.fixture
def places() -> list[str]:
    """The places a person can open: the label of each screen of app/frontend/src/app/screens.ts."""
    return screen_fields(SCREENS.read_text(encoding="utf-8"), "label")


def test_the_learning_map_still_has_its_lessons(deck: list[str]) -> None:
    """The deck's lessons are read, all of them: a reader that finds few has lost the map's shape."""
    assert len(deck) >= 20, "The lessons could not be read from docs/learning-map.md."


def test_every_lesson_of_the_deck_has_a_row_word_for_word(deck: list[str], lessons: list[Row]) -> None:
    """Each lesson of the deck is the first cell of a row, word for word."""
    have = {row.get("Lesson", "") for row in lessons}
    assert [lesson for lesson in deck if lesson not in have] == [], "These lessons have no row in docs/dashboard/principles.md."


def test_no_row_is_for_a_lesson_the_deck_no_longer_has(deck: list[str], lessons: list[Row]) -> None:
    """No row keeps a lesson the deck dropped or reworded."""
    known = set(deck)
    assert [row.get("Lesson", "") for row in lessons if row.get("Lesson", "") not in known] == [], (
        "These rows are not lessons of docs/learning-map.md.")


def test_there_are_nine_parts_and_none_twice(parts: list[Row]) -> None:
    """The table of the parts of an agent system has nine rows, each a part of its own."""
    names = [row.get("Part", "") for row in parts]
    assert len(names) == 9
    assert len(set(names)) == 9


def test_the_places_are_the_screens_the_bar_and_the_router_are_built_from(places: list[str]) -> None:
    """The places are read from screens.ts: every screen of its list has an id and a label, and no label is there twice."""
    ids = screen_fields(SCREENS.read_text(encoding="utf-8"), "id")
    assert places, "No screen could be read from app/frontend/src/app/screens.ts."
    assert len(ids) == len(places), f"A screen of screens.ts has no id or no label: {ids} against {places}."
    assert len(set(places)) == len(places), places


def test_every_row_names_a_place_a_person_can_open(lessons: list[Row], parts: list[Row], places: list[str]) -> None:
    """Each row names, in bold, where a person sees it, and every bold word is a screen of the App."""
    rows = lessons + parts
    nowhere = [first_cell(row) for row in rows if not PLACE_IN_BOLD.findall(row.get(WHERE, ""))]
    unknown = [(first_cell(row), place) for row in rows for place in PLACE_IN_BOLD.findall(row.get(WHERE, "")) if place not in places]
    assert nowhere == [], "No place, in bold, where a person sees it, in these rows."
    assert unknown == [], f"Not a screen of the App (the screens are {places}), in these rows."


def test_every_row_says_what_holds_it(lessons: list[Row], parts: list[Row]) -> None:
    """Each lesson says what holds it, and each part how this repo does it, in more than a word."""
    short = [first_cell(row) for row in lessons if len(row.get("What holds it", "")) <= 10]
    short += [first_cell(row) for row in parts if len(row.get("How this repo does it", "")) <= 10]
    assert short == [], "These rows do not say what holds them."


def test_every_row_names_a_test_that_is_there(lessons: list[Row], parts: list[Row]) -> None:
    """Each row names at least one test, every name in the page's one format, and every test it names is there."""
    rows = lessons + parts
    unnamed = [first_cell(row) for row in rows if not TEST_REFERENCE.findall(row.get(TESTS, ""))]
    unlike = [(first_cell(row), span) for row in rows for span in CODE_SPAN.findall(row.get(TESTS, ""))
              if not TEST_REFERENCE.fullmatch(f"`{span}`")]
    missing = [f"{path}::{name} (row: {first_cell(row)})" for row in rows for path, name in TEST_REFERENCE.findall(row.get(TESTS, ""))
               if not named_test_exists(REPO_ROOT, path, name)]
    assert unnamed == [], "No test is named for these rows."
    assert unlike == [], "These names of a test are not in the page's format, `<path>::<name>`."
    assert missing == [], "These tests are not there."


# ---- a test that is named is a test ---------------------------------------------------------------------------------------------------
WEB = ("import { it } from 'vitest'\n// it('a title in a comment', () => {})\nconst note = 'a word in a string'\n"
       "it('shows the bar', () => {})\n")
PYTHON = ("import pytest\n\n\ndef test_runs():\n    assert int('1') == 1\n\n\ndef helper():\n    return 1\n\n\n"
          "class TestReal:\n    def test_in_a_class(self):\n        assert int('2') == 2\n\n"
          "    def check_renamed(self):\n        return 2\n\n\n"
          "class NotATestClass:\n    def test_never_collected(self):\n        return 1\n\n\n"
          "def test_outer():\n    def test_inner():\n        return 1\n\n    assert test_inner() == 1\n")
SCREENS_SAMPLE = ("export interface Screen {\n  /** The first part of the address: `board` is `#/board`. */\n"
                  "  id: string\n  label: string\n}\n\n"
                  "export const SCREENS: readonly Screen[] = [\n  { id: 'board', label: 'Board', load: () => import('./a') },\n"
                  "  {\n    id: \"run\",\n    label: \"Run\",\n  },\n]\n\nconst OTHER = [{ id: 'not', label: 'Not a screen' }]\n")


def write(root: Path, path: str, text: str) -> None:
    """A file of a made-up repo, at its path from the root."""
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")


def test_a_web_test_is_the_title_in_its_it_or_test_call() -> None:
    """The title in `it(...)`, `test(...)` and `it.each(...)(...)`, in any of the three quotes, escapes kept as written."""
    assert web_titles(WEB) == ["shows the bar"]
    assert web_titles("test(\"says it's here\", () => {})\nit.each([1])('row %s', () => {})\nit('doesn\\'t fail', () => {})") == [
        "says it's here", "row %s", "doesn\\'t fail"]


def test_a_word_of_a_web_file_that_is_not_in_a_title_is_no_test() -> None:
    """A word of an import, a comment or a string of the file is in no title."""
    for word in ("import", "a title in a comment", "a word in a string", "vitest"):
        assert not any(word in title for title in web_titles(WEB)), word


def test_a_python_test_is_a_def_test_at_the_top_or_in_a_test_class(tmp_path: Path) -> None:
    """What pytest collects is a test; a helper, a method of another name, a class of another name and a def inside a test are not."""
    path = f"{BACKEND_TESTS}sample/test_sample.py"
    write(tmp_path, path, PYTHON)
    assert python_tests(PYTHON) == {"test_runs", "test_in_a_class", "test_outer"}
    for name in ("test_runs", "test_in_a_class", "test_outer"):
        assert named_test_exists(tmp_path, path, name), name
    for name in ("helper", "check_renamed", "test_never_collected", "test_inner", "test_run"):
        assert not named_test_exists(tmp_path, path, name), name


def test_a_named_test_is_there_only_in_the_apps_own_test_folders(tmp_path: Path) -> None:
    """A reference to an old test, to a file that is not a test, to a file that is not there, or one that leaves its folder names no
    test; a vitest test is named by words of its title."""
    write(tmp_path, "tests/test_dashboard_old.py", PYTHON)
    write(tmp_path, f"{FRONTEND_SRC}features/Bar.test.tsx", WEB)
    write(tmp_path, f"{FRONTEND_SRC}features/Bar.tsx", WEB)
    assert named_test_exists(tmp_path, f"{FRONTEND_SRC}features/Bar.test.tsx", "shows the bar")
    assert named_test_exists(tmp_path, f"{FRONTEND_SRC}features/Bar.test.tsx", "the bar")
    assert not named_test_exists(tmp_path, f"{FRONTEND_SRC}features/Bar.test.tsx", "a word in a string")
    for path in ("tests/test_dashboard_old.py", f"{BACKEND_TESTS}../../../tests/test_dashboard_old.py", f"{BACKEND_TESTS}test_gone.py"):
        assert not named_test_exists(tmp_path, path, "test_runs"), path
    assert not named_test_exists(tmp_path, f"{FRONTEND_SRC}features/Bar.tsx", "shows the bar")


def test_the_places_are_the_labels_of_the_screens_list_and_of_nothing_else() -> None:
    """The labels come from the SCREENS list only, in its order and in any quote: not from the interface above it or a list after it."""
    assert screen_fields(SCREENS_SAMPLE, "label") == ["Board", "Run"]
    assert screen_fields(SCREENS_SAMPLE, "id") == ["board", "run"]
    assert screen_fields(SCREENS_SAMPLE.replace(SCREENS_LIST, "export const TABS"), "label") == []


def test_a_row_with_no_place_in_bold_names_none() -> None:
    """A place is a word in bold; a row without one names none."""
    assert PLACE_IN_BOLD.findall("a screen, with no bold word") == []
    assert PLACE_IN_BOLD.findall("**Logs** and **Evals**") == ["Logs", "Evals"]
