"""A file that does not fit its model is a file that cannot be read (docs/dashboard/contract.md, GET /evals): the path check, the judge's
result, what people marked and how far the judge agrees, and the judge's marks beside a draft are each held against the model of what the
App shows of them where they are read (desk/sources/run.py, desk/sources/marks.py). A file that fits is shown as it is. One that is JSON,
is an object and does not fit is `null` with its sentence in `problems`, the other parts of the answer still shown; it is never a 500 and
never a guess at what the file meant.

Each file is first the one the engine's own code writes (tests/misfit_support.py), so a test that spoils it proves that the same file
fitted a moment before. The App's own rule, on purpose: a file is shown only when it fits, and any other is a file that cannot be read. A
marks file that is not an object is not taken as no marks; it is a file that cannot be read, and says so."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from desk_support import PRACTICE, desk_log, read
from fastapi.testclient import TestClient
from logs_support import a_call
from misfit_support import (
    BROKER,
    CALIBRATION,
    Spoil,
    calibrated,
    judged,
    marked_by_a_person,
    path_asked,
    path_checked,
    spoil,
    with_,
    without,
)

from desk.core.context import DeskContext

EVALS = f"/api/evals?day={PRACTICE}"
MORNING = f"/api/morning?day={PRACTICE}"
AGENTS = f"/api/agents?day={PRACTICE}"
PATH_SAYS = "path.json cannot be read as the path check's result, so it is not shown."
JUDGE_SAYS = "judge.json cannot be read as the judge's result, so it is not shown."


def says(shown: dict[str, Any]) -> list[tuple[str, str]]:
    return [(problem["part"], problem["sentence"]) for problem in shown["problems"]]


def not_this(shown: dict[str, Any], part: str) -> None:
    """The other parts of GET /evals are still shown: the days, the number check and whether a key is there."""
    assert shown["cases"], shown
    assert shown["number_check"]["status"] == "none"
    assert shown["has_answer_key"] is not None
    assert part in shown


# ---- the path check ----------------------------------------------------------------------------------------------------------------
def test_a_path_check_that_fits_is_shown_as_it_is(client: TestClient, context: DeskContext) -> None:
    written = path_checked(client, context)
    shown = read(client, EVALS)
    assert shown["path"] == json.loads(written.read_text(encoding="utf-8"))
    assert shown["problems"] == []


SPOILED_PATHS: dict[str, Spoil] = {
    "a key gone": without("checks"), "a key too many": with_(secret=1), "a number that is text": with_(calls="4"),
    "a pair that is one": with_(log_lines=[1]), "no session": with_(session=None),
    "a check that is not an object": lambda path: dict(path, checks=[*path["checks"], "passed"]),
    "a pass that is a word": lambda path: dict(path, checks=[dict(path["checks"][0], passed="yes"), *path["checks"][1:]]),
    "a budget that is text": lambda path: dict(path, budget=dict(path["budget"], minutes="20")),
}


@pytest.mark.parametrize("spoiled", SPOILED_PATHS.values(), ids=SPOILED_PATHS)
def test_a_path_check_that_does_not_fit_is_null_with_its_sentence_and_the_rest_is_shown(client: TestClient, context: DeskContext,
                                                                                         spoiled: Spoil) -> None:
    spoil(path_checked(client, context), spoiled)
    shown = read(client, EVALS)
    assert shown["path"] is None
    assert says(shown) == [("path", PATH_SAYS)]
    not_this(shown, "path")


@pytest.mark.parametrize("held", ["[]", "5", '"path"', "null", "not json {"])
def test_a_path_check_that_is_not_an_object_is_null_with_its_sentence(client: TestClient, context: DeskContext, held: str) -> None:
    path_checked(client, context).write_text(held, encoding="utf-8")
    shown = read(client, EVALS)
    assert shown["path"] is None
    assert says(shown) == [("path", "path.json cannot be read as a JSON object.")]


def test_a_path_check_resting_on_a_guard_line_that_does_not_fit_is_refused_and_never_a_500(client: TestClient,
                                                                                           context: DeskContext) -> None:
    """The check reads the guard's log in the engine and keeps the lines it cites in its result. A line with no `session_id` (the hook
    writes one, null when the call has none) is a line that does not fit `GuardLine`: the answer is 409 `unreadable`, in the sentence of
    the file that cannot be read, and it says that the check ran, since the engine had written path.json by then."""
    lines = [a_call(1, "python3 -m premarket run practice", tool="Bash"), a_call(2, "runs/practice/evidence.json")]
    assert all("session_id" not in line for line in lines)
    answer = path_asked(client, context, *lines)
    assert (answer.status_code, answer.json()["error"]["code"]) == (409, "unreadable"), answer.text[:300]
    assert answer.json()["error"]["message"] == f"{PATH_SAYS} The path check ran and path.json is left as it is."
    shown = read(client, EVALS)
    assert (shown["path"], says(shown)) == (None, [("path", PATH_SAYS)])
    last = desk_log(context.root)[-1]
    assert (last["blocked"], last["text"]) == (True, answer.json()["error"]["message"])


# ---- the judge's result ------------------------------------------------------------------------------------------------------------
def test_a_judge_result_that_fits_is_shown_as_it_is_and_nobody_has_marked(client: TestClient, context: DeskContext) -> None:
    written = judged(context)
    shown = read(client, EVALS)
    assert shown["judge"] == dict(json.loads(written.read_text(encoding="utf-8")), labels=None)
    assert shown["problems"] == []


SPOILED_JUDGES: dict[str, Spoil] = {
    "a key gone": without("summary"), "a key too many": with_(secret=1), "advice that is not advice": with_(advisory=False),
    "a backend nobody has": with_(backend="telepathy"), "runs that are text": with_(runs="3"), "no drafts at all": with_(drafts=None),
    "a draft that is not graded or errored": lambda judge: dict(judge, drafts=[dict(judge["drafts"][0], status="great")]),
    "a grade with no quote": lambda judge: dict(judge, drafts=[dict(judge["drafts"][0], results=[{"id": "facts_cited"}])]),
    "a call that is a number": with_(calls=[1]),
}


@pytest.mark.parametrize("spoiled", SPOILED_JUDGES.values(), ids=SPOILED_JUDGES)
def test_a_judge_result_that_does_not_fit_is_null_with_its_sentence_and_the_rest_is_shown(client: TestClient, context: DeskContext,
                                                                                           spoiled: Spoil) -> None:
    spoil(judged(context), spoiled)
    shown = read(client, EVALS)
    assert shown["judge"] is None
    assert says(shown) == [("judge", JUDGE_SAYS)]
    not_this(shown, "judge")


def the_judges_row(shown: dict[str, Any]) -> dict[str, Any]:
    """The judge's row of GET /agents: the last of the team."""
    return shown["agents"][-1]


def test_the_agents_say_done_of_a_judge_result_that_fits_with_the_time_it_says(client: TestClient, context: DeskContext) -> None:
    written = judged(context)
    shown = read(client, AGENTS)
    row = the_judges_row(shown)
    assert (row["name"], row["state"]) == ("judge", "done")
    assert row["last"]["at"] == json.loads(written.read_text(encoding="utf-8"))["judged_at"]
    assert [part for part, _ in says(shown) if part == "judge"] == []


@pytest.mark.parametrize("spoiled", SPOILED_JUDGES.values(), ids=SPOILED_JUDGES)
def test_the_agents_and_the_evals_give_one_verdict_on_one_judge_file(client: TestClient, context: DeskContext, spoiled: Spoil) -> None:
    """GET /agents once held only two things of judge.json (when it judged, how many drafts), so a file GET /evals could not read was
    `done` there. They are one read now: the same file is "cannot be read" in both, in the same sentence."""
    spoil(judged(context), spoiled)
    evals, agents = read(client, EVALS), read(client, AGENTS)
    assert evals["judge"] is None
    row = the_judges_row(agents)
    assert (row["state"], row["last"]) == (None, None)
    judged_in = [sentence for part, sentence in says(agents) if part == "judge"]
    assert judged_in == [JUDGE_SAYS] == [sentence for _, sentence in says(evals)]


# ---- what people marked, and how far the judge agrees --------------------------------------------------------------------------------
def test_what_people_marked_and_the_calibration_are_shown_with_the_judges_result(client: TestClient, context: DeskContext) -> None:
    judged(context)
    marked_by_a_person(context.root)
    calibrated(context.root)
    labels = read(client, EVALS)["judge"]["labels"]
    assert {mark["draft"] for mark in labels["marks"]} == {f"{BROKER}.md"}
    assert {mark["label"] for mark in labels["marks"]} == {"pass"}
    assert labels["agreement"]["status"] == "calibrated"
    assert [criterion["id"] for criterion in labels["agreement"]["criteria"]] == ["facts_cited"]


@pytest.mark.parametrize("odd", [{"by": 5}, {"at": 7}, {"note": ["why"]}], ids=lambda odd: next(iter(odd)))
def test_a_mark_that_does_not_fit_makes_the_labels_null_with_a_sentence_that_names_the_file(client: TestClient, context: DeskContext,
                                                                                            odd: dict[str, Any]) -> None:
    judged(context)
    path = marked_by_a_person(context.root)
    labels = json.loads(path.read_text(encoding="utf-8"))
    labels["labels"][0].update(odd)
    path.write_text(json.dumps(labels), encoding="utf-8")
    shown = read(client, EVALS)
    assert shown["judge"] is not None
    assert shown["judge"]["labels"] is None
    assert says(shown) == [("labels", "judge_labels.json cannot be read as what people marked, so it is not shown.")]


SPOILED_CALIBRATIONS: dict[str, Spoil] = {
    "a status nobody has": with_(status="great"), "labelled drafts that are text": with_(labelled_drafts="8"),
    "an agreement that is text": with_(overall_agreement="95%"), "a criterion that is not an object": with_(criteria=["facts_cited"]),
    "a criterion with an id that is a number": with_(criteria=[{"id": 5}]), "a reason that is a number": with_(reason=3),
}


@pytest.mark.parametrize("spoiled", SPOILED_CALIBRATIONS.values(), ids=SPOILED_CALIBRATIONS)
def test_a_calibration_that_does_not_fit_makes_the_labels_null_and_the_agreement_is_never_taken_for_none_yet(
        client: TestClient, context: DeskContext, spoiled: Spoil) -> None:
    judged(context)
    marked_by_a_person(context.root)
    spoil(calibrated(context.root), spoiled)
    shown = read(client, EVALS)
    assert shown["judge"]["labels"] is None
    assert says(shown) == [("labels", f"{CALIBRATION} cannot be read as what the last calibration measured, so it is not shown.")]


# ---- the judge's marks beside a draft ----------------------------------------------------------------------------------------------
def marks_of(shown: dict[str, Any]) -> dict[str, Any]:
    """The marks of each draft of GET /morning, by the draft's name."""
    return {draft["name"]: draft["marks"] for draft in shown["decide"]["drafts"]}


def test_the_marks_beside_a_draft_that_fit_are_shown_as_they_are(client: TestClient, context: DeskContext) -> None:
    judged(context)
    shown = read(client, MORNING)
    on_file = json.loads((context.root / "runs" / PRACTICE / "drafts" / f"{BROKER}.marks.json").read_text(encoding="utf-8"))
    assert marks_of(shown) == {f"{BROKER}.md": on_file}
    assert shown["problems"] == []


def test_a_draft_the_judge_has_not_marked_has_no_marks_and_nothing_is_said(client: TestClient, context: DeskContext) -> None:
    judged(context)
    (context.root / "runs" / PRACTICE / "drafts" / f"{BROKER}.marks.json").unlink()
    shown = read(client, MORNING)
    assert marks_of(shown) == {f"{BROKER}.md": None}
    assert shown["problems"] == []


SPOILED_MARKS: dict[str, Spoil] = {
    "a key gone": without("results"), "a key too many": with_(secret=1), "advice that is not advice": with_(advisory="yes"),
    "a pass that is a word": with_(passed_all="yes"), "a status nobody has": with_(status="great"),
    "a note that is a number": with_(note=3),
    "a grade that is not one": with_(results=["pass"]),
}


@pytest.mark.parametrize("spoiled", SPOILED_MARKS.values(), ids=SPOILED_MARKS)
def test_marks_that_do_not_fit_are_null_with_their_sentence_and_the_draft_is_still_there_to_decide(client: TestClient,
                                                                                                    context: DeskContext,
                                                                                                    spoiled: Spoil) -> None:
    judged(context)
    spoil(context.root / "runs" / PRACTICE / "drafts" / f"{BROKER}.marks.json", spoiled)
    shown = read(client, MORNING)
    assert marks_of(shown) == {f"{BROKER}.md": None}
    assert says(shown) == [("marks", f"{BROKER}.marks.json cannot be read as the judge's marks on a draft, so it is not shown.")]
    assert [draft["state"] for draft in shown["decide"]["drafts"]] == ["waiting"]


@pytest.mark.parametrize("held", ["[]", "5", "null", "not json {"])
def test_marks_that_are_not_an_object_are_not_no_marks(client: TestClient, context: DeskContext, held: str) -> None:
    judged(context)
    marks: Path = context.root / "runs" / PRACTICE / "drafts" / f"{BROKER}.marks.json"
    marks.write_text(held, encoding="utf-8")
    shown = read(client, MORNING)
    assert marks_of(shown) == {f"{BROKER}.md": None}
    assert says(shown) == [("marks", f"{BROKER}.marks.json cannot be read as a JSON object.")]
