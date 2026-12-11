"""The join, part 1: the key table (app/contract/keys.json) is the contract's. Every key the table has is named in
docs/dashboard/contract.md (or in the row the contract points to), every key the contract names is in it, and the table's language and
the contract's reader do what they say. tests/contract_support.py has the table's language, and tests/join/conftest.py says what the other
modules of the join hold."""
from __future__ import annotations

import re
from pathlib import Path

import pytest
import support
from contract_support import ANY, KEYS, REFUSAL, TABLE, Shape, differences, endpoint_of, every_key, is_another_row, shape_of

CONTRACT = support.REPO_ROOT / "docs" / "dashboard" / "contract.md"
WORKSHOP_CONTRACT = support.REPO_ROOT / "docs" / "app.md"
A_REFUSAL_IN_THE_CONTRACT = '{"error": {"code": "snake_case", "message": "A plain sentence."}}'
THE_RULES_FOR_EVERY_ANSWER = "Two rules hold for every answer below."      # the paragraph that names `problems` and the ids

# A row whose keys the contract names somewhere else too: the row it says the answer is like, in its own words.
ALSO_NAMED_IN = {
    "GET /api/board": ((WORKSHOP_CONTRACT, "GET /api/board"),      # "as the workshop app's GET /board answers it (docs/app.md)"
                       (CONTRACT, "GET /api/morning")),            # the agent's record "as the board reads it"
    "GET /api/desk": ((WORKSHOP_CONTRACT, "GET /api/desk"),),      # "as the workshop app's GET /desk"
    "PUT /api/settings": ((CONTRACT, "GET /api/controls"),),       # "Answers the setting as `limits` shows it"
    "POST /api/notes": ((CONTRACT, "GET /api/feedback"),),         # the note is the one GET /feedback lists
    "GET /api/evals": ((CONTRACT, "GET /api/morning"),),           # `number_check` is the one GET /morning gives its keys
    "POST /api/scheduler/start": ((CONTRACT, "GET /api/scheduler"),),        # "Answers like `GET /scheduler`, with "process""
    "GET /api/processes/{id}": ((CONTRACT, "GET /api/processes"),),          # "One process as `GET /processes` lists it"
}


# ---- reading the contract -----------------------------------------------------------------------------------------------------------
ROW = re.compile(r"^\| `(GET|POST|PUT|DELETE) (/[^`?]*)(?:\?[^`]*)?` \| (.*) \|$", re.MULTILINE)
# What stands after a colon and is a value, never a key: "sandbox" or "real"; ["hook", "rule"]; "desk-dashboard".
VALUES = re.compile(r':\s*(?:"[^"]*"(?:,\s*"[^"]*")*\s+or\s+"[^"]*"|\["[^"]*"(?:,\s*"[^"]*")*\]|"[^"]*")')
QUOTED = re.compile(r'"(\w+)"')
INTRODUCED = re.compile(r"`(\w+)`: `")       # the prose gives a key its shape: `threads`: `[{"id", ...}]`


def rows_of(document: Path) -> dict[str, str]:
    """{"GET /api/meta": the words of its row} of the endpoint table of a contract."""
    return {f"{method} /api{path}": words for method, path, words in ROW.findall(document.read_text(encoding="utf-8"))}


def the_rules(document: Path = CONTRACT) -> str:
    """The paragraph of the contract that holds for every answer: what `problems` is, and whose the ids are. "" when it is gone."""
    lines = document.read_text(encoding="utf-8").splitlines()
    return next((line for line in lines if line.startswith(THE_RULES_FOR_EVERY_ANSWER)), "")


def named_keys(words: str) -> set[str]:
    """The keys a row names: every word in double quotes that is not a value (`"mode": "sandbox" or "real"` names `mode` only), and
    every word the prose introduces with its shape. A key the prose only mentions in passing (`where` is one sentence) is not read:
    the App's own answer shows that one, in the test of the keys."""
    return set(QUOTED.findall(VALUES.sub(":", words))) | set(INTRODUCED.findall(words))


def without_the_request(words: str) -> str:
    """The row of a change with what a person sends cut out: the first {...} of the row."""
    start, depth = words.find("{"), 0
    for at in range(max(start, 0), len(words) if start >= 0 else 0):
        depth += {"{": 1, "}": -1}.get(words[at], 0)
        if depth == 0:
            return words[:start] + words[at + 1:]
    return words


def answer_words(endpoint: str, words: str) -> str:
    """The part of a row that is about the answer."""
    return words if endpoint.startswith("GET ") else without_the_request(words)


def is_named(words: str, key: str) -> bool:
    """True when the words name a key, in double quotes as a shape writes it or in backticks as the prose does."""
    return f'"{key}"' in words or f"`{key}`" in words


# ---- 1. the table is the contract's --------------------------------------------------------------------------------------------------
ROWS = rows_of(CONTRACT)
OWN: dict[str, Shape] = {endpoint: shape for endpoint, shape in sorted(TABLE.items()) if endpoint != REFUSAL and not is_another_row(shape)}


def words_about(endpoint: str) -> str:
    """Everything the contract says of an endpoint's answer: its row, the rows it points to, and the rules for every answer."""
    also = [rows_of(document)[row] for document, row in ALSO_NAMED_IN.get(endpoint, ())]
    return " ".join([ROWS[endpoint], *also, the_rules()])


def test_it_has_one_row_for_every_endpoint_of_the_contract_and_no_other() -> None:
    assert sorted(endpoint for endpoint in TABLE if endpoint != REFUSAL) == sorted(ROWS)


def test_a_row_that_is_another_rows_names_a_row_that_is_there() -> None:
    pointing = {endpoint: shape for endpoint, shape in TABLE.items() if is_another_row(shape)}
    assert pointing
    for endpoint, shape in pointing.items():
        assert shape[1:] in OWN, f"{endpoint} says it answers like {shape[1:]}, and the table has no such row."


def test_every_key_it_has_is_named_by_the_contract() -> None:
    invented = [f"{endpoint}: {key}" for endpoint, shape in OWN.items()
                for key, _, _ in every_key(shape) if not is_named(words_about(endpoint), key)]
    assert invented == [], f"{KEYS.name} has keys that docs/dashboard/contract.md does not name for the endpoint."


def test_every_key_the_contract_names_is_in_it() -> None:
    left_out = [f"{endpoint}: {key}" for endpoint, shape in OWN.items()
                for key in sorted(named_keys(answer_words(endpoint, ROWS[endpoint])) - {key for key, _, _ in every_key(shape)})]
    assert left_out == [], f"docs/dashboard/contract.md names keys that {KEYS.name} does not have. Add them to the table."


def test_a_key_it_lets_be_absent_is_one_the_contract_marks_with_a_question_mark() -> None:
    unmarked = [f"{endpoint}: {key}" for endpoint, shape in OWN.items()
                for key, may_be_absent, _ in every_key(shape) if may_be_absent and f'"{key}"?' not in words_about(endpoint)]
    assert unmarked == []


def test_a_refusal_is_the_one_shape_the_contract_gives() -> None:
    assert A_REFUSAL_IN_THE_CONTRACT in CONTRACT.read_text(encoding="utf-8")
    assert TABLE[REFUSAL] == {"error": {"code": ANY, "message": ANY}}


def test_a_problem_is_a_part_and_a_sentence_wherever_an_answer_has_problems() -> None:
    assert '`problems` is a list of `{"part", "sentence"}`' in the_rules()
    with_problems = {endpoint: shape for endpoint, shape in OWN.items() if isinstance(shape, dict) and "problems" in shape}
    assert with_problems
    for endpoint, shape in with_problems.items():
        assert shape["problems"] == [{"part": ANY, "sentence": ANY}], endpoint


# ---- the table's language ------------------------------------------------------------------------------------------------------------
SHAPE = {"name": ANY, "unit?": ANY, "sandbox|null": {"made_at": ANY}, "days": [{"name": ANY}], "roles": {ANY: {"label": ANY}}}
GOOD = {"name": "practice", "sandbox": None, "days": [{"name": "a"}, {"name": "b"}], "roles": {"engineer": {"label": "Engineer"}}}


def test_a_value_of_exactly_the_shape_has_no_difference() -> None:
    assert differences(SHAPE, GOOD, "it") == []
    assert differences(SHAPE, {**GOOD, "unit": "minutes", "sandbox": {"made_at": "now"}}, "it") == []


def test_a_missing_key_and_a_key_nobody_named_are_both_differences() -> None:
    without = {key: value for key, value in GOOD.items() if key != "name"}
    assert differences(SHAPE, without, "it") == ["it has no `name`, which the contract names."]
    assert differences(SHAPE, {**GOOD, "extra": 1}, "it") == ["it has `extra`, which the contract does not name."]


def test_a_nested_key_is_held_too_and_the_sentence_says_where() -> None:
    nested = {**GOOD, "days": [{"name": "a"}, {"name": "b", "more": 1}], "roles": {"engineer": {}}}
    assert differences(SHAPE, nested, "it") == ["it.days[1] has `more`, which the contract does not name.",
                                                "it.roles.engineer has no `label`, which the contract names."]


def test_null_is_only_for_a_key_that_may_be_null_and_a_list_is_a_list() -> None:
    assert differences(SHAPE, {**GOOD, "days": None}, "it") == ["it.days is not a list, and the contract says it is one."]
    assert differences(SHAPE, {**GOOD, "roles": []}, "it") == ["it.roles is not an object with keys, and the contract names its keys."]


@pytest.mark.parametrize("value", [None, 0, "", [], {"anything": 1}])
def test_any_value_goes_where_the_contract_names_no_keys(value: object) -> None:
    assert differences({"morning": ANY}, {"morning": value}, "it") == []


def test_a_row_can_be_another_rows() -> None:
    table = {"GET /a": {"x": ANY}, "POST /a": "=GET /a"}
    assert shape_of("POST /a", table) == {"x": ANY}


def test_every_key_is_read_at_any_depth_with_its_marks() -> None:
    assert sorted(every_key(SHAPE)) == [("days", False, False), ("label", False, False), ("made_at", False, False),
                                        ("name", False, False), ("name", False, False), ("roles", False, False),
                                        ("sandbox", False, True), ("unit", True, False)]


def test_a_request_belongs_to_the_row_of_its_method_and_path() -> None:
    assert endpoint_of("GET", "/api/morning?day=practice") == "GET /api/morning"
    assert endpoint_of("GET", "/api/days/practice/file?path=borrow_check.csv") == "GET /api/days/{day}/file"
    assert endpoint_of("POST", "/api/sandbox/checks") == "POST /api/sandbox/checks"


def test_a_request_for_one_process_belongs_to_the_row_of_any_id_and_the_list_to_its_own() -> None:
    assert endpoint_of("GET", "/api/processes/p12") == "GET /api/processes/{id}"
    assert endpoint_of("GET", "/api/processes?day=practice") == "GET /api/processes"
    assert endpoint_of("GET", "/api/processes/p1/more") == "GET /api/processes/p1/more"


# ---- the contract's reader -------------------------------------------------------------------------------------------------------------
def test_a_word_in_quotes_is_a_key_and_what_stands_after_a_colon_is_a_value() -> None:
    words = '`{"app": "desk-dashboard", "mode": "sandbox" or "real", "day", "who": "code", "agent" or "person", "unit"?}`'
    assert named_keys(words) == {"app", "mode", "day", "who", "unit"}


def test_a_list_of_values_names_no_key_and_a_shape_the_prose_introduces_does() -> None:
    words = '`harness`: `[{"part", "held_by": ["hook", "rule"], "ok"}]`. `where` is one sentence.'
    assert named_keys(words) == {"harness", "part", "held_by", "ok"}


def test_what_a_person_sends_is_not_the_answer() -> None:
    row = '`{"day"?, "about": {"kind": "market" or "item", "id"}, "text", "by"}`. A note. Answers `{"ok": true, "note"}`.'
    assert named_keys(answer_words("POST /api/notes", row)) == {"ok", "note"}
    assert named_keys(answer_words("GET /api/notes", row)) == {"day", "about", "kind", "id", "text", "by", "ok", "note"}
    assert without_the_request("No body here.") == "No body here."


def test_the_rows_of_the_contract_are_read_with_the_api_before_the_path() -> None:
    assert '{"version"}' in ROWS["GET /api/version"]
    assert "Sandbox only." in ROWS["POST /api/sandbox/reset"]
