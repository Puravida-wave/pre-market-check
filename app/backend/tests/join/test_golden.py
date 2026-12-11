"""The join, part 3: the recorded answers under app/contract/real/ are the ones the App gives today, byte for byte, they hold nothing of
this machine, and scrub() replaces exactly what differs from one launch to the next. tests/join/conftest.py says what the other modules
of the join hold.

One case for each recorded name, so a failure names its moment and where the App first answered otherwise. The harness itself
(tests/golden_support.py) is held at the end: a change answered otherwise fails at its first difference, and so does every answer after
it; a morning a wrong change stops says what the App answered otherwise first; a key written in another place is a difference; and a
request the App does not serve is kept on its list, never as a match."""
from __future__ import annotations

import json
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest
import support
from capture.morning import a_morning_to_decide, who_you_are
from capture.mornings import COMMAND
from capture.recording import START, AppOf, Recording
from capture.scrub import (
    FIXED_CLOCK,
    FIXED_CURSOR,
    FIXED_DATE,
    FIXED_FINGERPRINT,
    FIXED_MINUTES,
    FIXED_PATH,
    FIXED_PORT,
    FIXED_SECONDS,
    FIXED_STAMP,
    FIXED_TIME,
    FIXED_TOKEN,
    FIXED_VERSION,
    FIXED_WHOLE_SECONDS,
    Varies,
    clocks_of_this_launch,
    held_secrets,
    of_this_machine,
    scrub,
)
from contract_support import RECORDED, endpoint_of, files_of, records_of
from fastapi import FastAPI
from fastapi.routing import APIRoute
from golden_support import Replayed, recorded, recorded_names, replay

from desk.core.checks import ChangeBody
from desk.core.context import Context, DeskContext
from desk.main import create_app
from desk.settings import SANDBOX, Settings

DESK = "/api/desk"
WHO_YOU_ARE = ((SANDBOX, (who_you_are,)),)       # the morning's step where a person says who they are, on a morning of its own
SAID_WHO = ("who.desk", "who.meta", "refused.only-your-own-role", "refused.bad-desk")    # what it keeps: a change, a read, two refusals
ANYWHERE = ("/Users/", "/home/", "/var/folders/", "C:\\\\Users")     # where a home or a temp folder lies on the usual machines


# ---- the recorded answers are the App's ----------------------------------------------------------------------------------------------
@pytest.mark.parametrize("name", recorded_names())
def test_the_app_answers_byte_for_byte_as_recorded(replayed: Replayed, name: str) -> None:
    difference = replayed.difference(name)
    assert difference is None, (f"{difference}\nRecord the App's answers again, then read what changed before you keep it:\n"
                                f"    {COMMAND}")


def test_the_pages_tests_name_the_command_that_records_the_answers_again() -> None:
    reader = support.REPO_ROOT / "app" / "frontend" / "src" / "contract" / "test" / "recorded.ts"
    assert f"export const COMMAND = '{COMMAND}'\n" in reader.read_text(encoding="utf-8")


def test_the_capture_keeps_no_answer_that_is_not_recorded(replayed: Replayed) -> None:
    kept = set(recorded_names())
    assert [f"{name} is not recorded yet." for name in replayed.names if name not in kept] == []


# ---- nothing of this machine is recorded --------------------------------------------------------------------------------------------
def held(files: dict[str, bytes]) -> list[str]:
    forms = (*of_this_machine(), *ANYWHERE)
    return sorted(f"{name} holds {form}" for name, raw in files.items() for form in forms if form in raw.decode("utf-8"))


def test_the_app_sent_no_folder_of_this_machine_in_any_answer(replayed: Replayed) -> None:
    assert replayed.leaks == (), "The App's own answer held a path of this machine, before any scrub."


def test_no_file_of_a_fresh_capture_holds_a_folder_of_a_machine(replayed: Replayed) -> None:
    assert held(files_of(replayed.folder)) == []


def test_no_recorded_file_holds_a_folder_of_a_machine() -> None:
    assert held(files_of(RECORDED)) == []


def test_the_only_token_on_record_is_the_fixed_word(replayed: Replayed) -> None:
    sessions = [(name, record) for folder in (replayed.folder, RECORDED) for name, record in records_of(folder).items()
                if endpoint_of(record["method"], record["path"]) == "GET /api/session"]
    assert sessions
    for name, record in sessions:
        assert record["answer"] == {"token": FIXED_TOKEN}, name


# ---- what differs from one launch to the next -----------------------------------------------------------------------------------------
BEGAN = datetime(2026, 12, 8, 10, 0, 0, tzinfo=UTC)
VARIES = Varies("tok-3f9a7c", 51234, ("/private/var/x/premarket_dash_1", "/var/x/premarket_dash_1", "/var/x"), BEGAN)


def scrubbed(value: object) -> object:
    return scrub(value, VARIES)


def test_the_token_is_replaced_wherever_it_stands() -> None:
    assert scrubbed({"token": "tok-3f9a7c", "list": [{"text": "X-App-Token: tok-3f9a7c."}]}) == {
        "token": FIXED_TOKEN, "list": [{"text": f"X-App-Token: {FIXED_TOKEN}."}]}


def test_the_port_is_replaced_after_either_name_of_this_computer_and_nowhere_else() -> None:
    assert scrubbed(["http://127.0.0.1:51234/api", "localhost:51234", "51234 rows", 51234]) == [
        f"http://127.0.0.1:{FIXED_PORT}/api", f"localhost:{FIXED_PORT}", "51234 rows", 51234]


def test_a_folder_of_this_machine_is_replaced_the_longest_form_first() -> None:
    assert scrubbed("/private/var/x/premarket_dash_1/repo/runs and /var/x/other") == f"{FIXED_PATH}/repo/runs and {FIXED_PATH}/other"
    assert scrubbed({"/var/x/premarket_dash_1/a.json": 1}) == {f"{FIXED_PATH}/a.json": 1}


def test_a_clock_with_no_date_is_replaced_only_where_the_same_answer_holds_it_in_full() -> None:
    answer = {"checked_at": "2026-12-08T10:03:59Z", "report": "First call 10:03:59Z, judged at 07:45:00Z."}
    assert clocks_of_this_launch(answer, VARIES) == {"10:03:59Z"}
    assert scrubbed(answer) == {"checked_at": FIXED_TIME, "report": f"First call {FIXED_CLOCK}, judged at 07:45:00Z."}
    assert scrubbed({"report": "First call 10:03:59Z."}) == {"report": "First call 10:03:59Z."}
    assert clocks_of_this_launch({"2026-12-08T10:00:01Z": [None, 7, "2026-11-04T07:45:00Z"]}, VARIES) == {"10:00:01Z"}


def test_the_minutes_the_path_check_measured_are_replaced_in_its_budget_and_in_its_sentence() -> None:
    answer = {"budget": {"tool_calls": 4, "minutes": 0.02, "max_minutes": 20},
              "detail": "4 tool calls (limit 200), 3.4 minutes (limit 20)."}
    assert scrubbed(answer) == {"budget": {"tool_calls": 4, "minutes": FIXED_MINUTES, "max_minutes": 20},
                                "detail": f"4 tool calls (limit 200), {FIXED_MINUTES:.1f} minutes (limit 20)."}
    told = {"last": {"minutes": 5.0}, "budget": None, "note": "It took 5.0 minutes."}
    assert scrubbed(told) == told


def test_the_seconds_a_line_of_the_terminal_took_are_replaced_and_no_other_number_is() -> None:
    answer = {"ok": True, "line": "python3 -m premarket steps", "exit": 0, "seconds": 0.4, "output": "1 Start", "truncated": False}
    assert scrubbed(answer) == {**answer, "seconds": FIXED_SECONDS}
    told = {"seconds": None, "exit": 2, "minutes": 0.4}
    assert scrubbed(told) == told


def test_the_whole_seconds_a_process_ran_are_replaced_and_stay_a_whole_number() -> None:
    answer = {"processes": [{"id": "p2", "seconds": 37, "steps": None, "output_tail": ["3 rows"]}], "problems": []}
    assert scrubbed(answer) == {"processes": [{**answer["processes"][0], "seconds": FIXED_WHOLE_SECONDS}], "problems": []}
    assert type(FIXED_WHOLE_SECONDS) is int
    told = {"exit": 3, "rows": 37, "lines": [37]}
    assert scrubbed(told) == told


def test_how_long_a_process_ran_is_replaced_in_the_live_logs_line_of_its_end_and_no_other_time_is() -> None:
    ended = ["Run the checks: done in 3 s. The checks ran, steps 1 to 6.", "Terminal: a: b: failed after 8 min 24 s. Exit code 2.",
             "Run of the agents: stopped after 1 h 2 min. Ana Ruiz stopped it.", "Score the run: done in 2 min."]
    assert scrubbed({"lines": [{"text": text} for text in ended]}) == {"lines": [
        {"text": f"Run the checks: done in {FIXED_WHOLE_SECONDS} s. The checks ran, steps 1 to 6."},
        {"text": f"Terminal: a: b: failed after {FIXED_WHOLE_SECONDS} s. Exit code 2."},
        {"text": f"Run of the agents: stopped after {FIXED_WHOLE_SECONDS} s. Ana Ruiz stopped it."},
        {"text": f"Score the run: done in {FIXED_WHOLE_SECONDS} s."}]}
    told = ["The agent finished (2 s, 3 turns, cost $0.01).", "done in 3 s.", "Step 1 of 6, Start: read in 3 s.", "Run: done in 3 sheets."]
    assert scrubbed(told) == told


def test_the_live_logs_cursor_is_replaced_in_its_answer_and_in_the_address_that_hands_it_back_and_keeps_its_day() -> None:
    # The cursor names the launch, at random, and byte offsets in logs that hold this machine's folders (desk/views/live_cursor.py).
    given = "c698c0276.practice.2.0.2334_1.40.3"
    assert scrubbed({"cursor": given, "path": f"/api/live?day=practice&after={given}"}) == {
        "cursor": FIXED_CURSOR % "practice", "path": f"/api/live?day=practice&after={FIXED_CURSOR % 'practice'}"}
    kept = ["c698c027.practice.1.0.0", "abc698c0276.practice.1.0.0", "Run the checks: done.", "sha 698c0276"]
    assert scrubbed(kept) == kept


def test_a_time_read_off_the_clock_of_this_launch_is_replaced_and_a_time_of_the_story_stays() -> None:
    assert scrubbed({"at": "2026-12-08T10:00:00Z", "later": "saved at 2026-12-08T10:03:59Z."}) == {
        "at": FIXED_TIME, "later": f"saved at {FIXED_TIME}."}
    assert scrubbed({"set_at": "2026-11-04T07:45:00Z", "just_before": "2026-12-08T09:59:59Z"}) == {
        "set_at": "2026-11-04T07:45:00Z", "just_before": "2026-12-08T09:59:59Z"}


def test_a_day_with_no_clock_is_replaced_from_the_day_of_this_launch_on_and_a_day_of_the_story_stays() -> None:
    assert scrubbed("alive: last run 2026-12-08, last decision 2026-12-09.") == f"alive: last run {FIXED_DATE}, last decision {FIXED_DATE}."
    story = {"day": "2026-11-04", "the_day_before": "2026-12-07", "a_time_just_before": "2026-12-08T09:59:59Z"}
    assert scrubbed(story) == story


def test_a_run_id_of_this_launch_gets_the_fixed_stamp_with_or_without_a_counter() -> None:
    assert scrubbed(["practice-20261208T100005Z", "practice-20261208T100005Z-2", "practice-20261104T074500Z"]) == [
        f"practice-{FIXED_STAMP}", f"practice-{FIXED_STAMP}", "practice-20261104T074500Z"]


def test_the_version_is_replaced_under_its_own_key_only() -> None:
    assert scrubbed({"version": "9f2c41aa07d3", "sha256": "9f2c41aa07d3", "inner": {"version": "none"}}) == {
        "version": FIXED_VERSION, "sha256": "9f2c41aa07d3", "inner": {"version": "none"}}


def test_the_hash_of_the_harness_an_agents_run_began_with_is_replaced_and_no_other_hash_is() -> None:
    began_with, read = "9f2c41aa" * 8, "07d3b1c2" * 8
    run = {"session_id": "s-1", "settings_fingerprint": began_with}
    assert scrubbed({"agent_runs": [run, {**run, "settings_fingerprint": None}], "sha256": read, "digest": began_with}) == {
        "agent_runs": [{**run, "settings_fingerprint": FIXED_FINGERPRINT}, {**run, "settings_fingerprint": None}],
        "sha256": read, "digest": began_with}


def test_nothing_else_changes_and_the_keys_keep_their_order() -> None:
    answer = {"zeta": 1, "alpha": None, "mid": [True, 0.85, "", "UBS"], "blank": ""}
    assert scrubbed(answer) == answer
    assert list(scrub(answer, VARIES)) == ["zeta", "alpha", "mid", "blank"]


def test_a_text_that_still_holds_the_token_or_a_folder_is_found() -> None:
    assert held_secrets("fine", VARIES) == []
    assert held_secrets("a tok-3f9a7c and /var/x/y", VARIES) == ["tok-3f9a7c", "/var/x"]


def test_the_folders_of_this_machine_are_the_repo_the_home_and_the_temp_folder() -> None:
    forms = of_this_machine()
    assert str(support.REPO_ROOT) in forms
    assert str(Path(tempfile.gettempdir()).resolve()) in forms
    assert all(len(form) > 1 for form in forms)


# ---- the harness itself ---------------------------------------------------------------------------------------------------------------
def the_app_saving(saving: Callable[[object], object]) -> AppOf:
    """create_app, with PUT /api/desk answered first by a route that passes the App's own endpoint the body `saving` makes of the one the
    page sent, under the App's own response model."""

    def made(settings: Settings, context: DeskContext) -> FastAPI:
        app = create_app(settings, context)
        [own] = [route for route in app.router.routes if isinstance(route, APIRoute) and route.path == DESK and "PUT" in route.methods]

        def put_desk(ctx: Context, body: ChangeBody) -> object:
            return own.endpoint(ctx, saving(body))

        app.router.routes.insert(0, APIRoute(DESK, put_desk, methods=["PUT"], response_model=own.response_model))
        return app

    return made


def without(method: str, path: str) -> AppOf:
    """create_app, with no endpoint for `method path`: as before the area that serves it landed."""

    def made(settings: Settings, context: DeskContext) -> FastAPI:
        app = create_app(settings, context)
        app.router.routes[:] = [route for route in app.router.routes
                                if not (isinstance(route, APIRoute) and route.path == path and method in route.methods)]
        return app

    return made


def as_sent(body: object) -> object:
    return body


def as_an_engineer(body: object) -> object:
    """A port that saves an execution trader as an engineer: a role they did not choose. A role that is not one is left as it came, so
    the capture's refusals are still refused and the morning goes on."""
    assert isinstance(body, dict), body
    return {**body, "role": "engineer"} if body["role"] == "execution_trader" else body


def as_somebody_else(body: object) -> object:
    """A port that saves the person who says who they are under a name they did not give. A press made for somebody else is left as it
    came, so the capture's refusal of it is still refused."""
    assert isinstance(body, dict), body
    return {**body, "name": "Tom Wrong", "by": "Tom Wrong"} if body["by"] == body["name"] else body


def asks_where_to_start(m: Recording) -> None:
    """The one request of the capture the App may not serve yet: where a person may start (GET /api/start)."""
    m.when_served("nothing-ran.start", "GET", START)


def test_a_change_answered_as_recorded_is_held_and_so_is_every_answer_after_it(tmp_path: Path) -> None:
    replayed = replay(tmp_path, mornings=WHO_YOU_ARE, app_of=the_app_saving(as_sent))
    assert replayed.names == SAID_WHO
    for name in SAID_WHO:
        assert replayed.difference(name) is None


def test_a_change_the_app_answers_otherwise_fails_at_its_first_difference_and_so_does_every_answer_after_it(tmp_path: Path) -> None:
    replayed = replay(tmp_path, mornings=WHO_YOU_ARE, app_of=the_app_saving(as_an_engineer))
    assert replayed.difference("who.desk") == 'who.desk.answer.people[6].role: recorded "execution_trader", the desk App "engineer"'
    assert replayed.difference("who.meta") == 'who.meta.answer.people[6].role: recorded "execution_trader", the desk App "engineer"'


def test_a_morning_a_wrong_change_stops_says_what_the_app_answered_otherwise_first(tmp_path: Path) -> None:
    with pytest.raises(KeyError, match="Tom Baker") as stopped:      # a later step reads the desk for a person it never saved
        replay(tmp_path, mornings=((SANDBOX, (who_you_are, a_morning_to_decide)),), app_of=the_app_saving(as_somebody_else))
    [note] = stopped.value.__notes__
    lines = note.splitlines()
    assert lines[0].startswith("The replay stopped before its end. Before then, the desk App answered "), note
    assert lines[1] == '  who.desk.answer.people[6].name: recorded "Tom Baker", the desk App "Tom Wrong"', note


def test_a_key_written_in_another_place_is_a_difference_at_its_first_line(tmp_path: Path) -> None:
    record = json.loads((RECORDED / "who.desk.json").read_text(encoding="utf-8"))
    moved = {"answer": record["answer"], **{key: value for key, value in record.items() if key != "answer"}}
    (tmp_path / "who.desk.json").write_text(json.dumps(moved, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    assert Replayed(tmp_path, ("who.desk",)).difference("who.desk") == (
        'who.desk, line 2: the same values, written otherwise: recorded `"method": "PUT",`, the desk App `"answer": {`')


def test_a_request_the_app_does_not_serve_is_kept_on_its_list_and_is_never_a_match(tmp_path: Path) -> None:
    replayed = replay(tmp_path, mornings=((SANDBOX, (asks_where_to_start,)),), app_of=without("GET", START))
    assert replayed.names == ()
    assert replayed.not_served == ("GET /api/start (nothing-ran.start): answered 404 `not_found`, not 200",)
    assert replayed.difference("nothing-ran.start") == (
        "nothing-ran.start: the capture kept no answer: the desk App was not asked it, or does not serve it.")


def test_a_name_that_was_never_recorded_says_so(tmp_path: Path) -> None:
    assert Replayed(tmp_path, ()).difference("nowhere.desk") == "nowhere.desk was never recorded."


def test_the_recorded_answers_of_a_change_are_listed_as_those_of_a_read_are() -> None:
    changes = recorded(f"PUT {DESK}")
    assert changes
    for name in changes:
        record = json.loads((RECORDED / f"{name}.json").read_text(encoding="utf-8"))
        assert (record["method"], record["path"]) == ("PUT", DESK), name
    assert recorded(f"GET {DESK}")
    assert not set(changes) & set(recorded(f"GET {DESK}"))
