"""The area `session` (desk/api/session.py): GET /session, /start, /meta and /version answer as the contract recorded them, and these
tests hold what was never recorded too: the token to a page of this server only, a day that is not one, a field named twice.

GET /meta is also held to what is on disk and to the engine: the days, the states and the owners, and what it says when the routing table
cannot be read."""
from __future__ import annotations

import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import support
from deciding_support import (
    ANALYST,
    TRADER,
    change,
    morning_to_decide,
    passed_cite_check,
    run_checks,
    save_the_desk,
    write_draft,
    write_findings,
)
from desk_support import JSON, OWN, PORT, desk_log, done, not_a_day, read, refused
from fastapi.testclient import TestClient
from premarket.core.states import ALL_STATES
from premarket.days.sample_days import ABOUT
from premarket.schedule import schedule

from desk.core.context import DeskContext

THE_SEVEN = ["completed", "discrepancy", "known_explanation", "not_yet_due", "not_applicable", "missing_evidence", "technical_failure"]
SHIPPED = ["best_case", "held_out", "practice", "sample_day", "worst_case", "worst_case_t2"]     # the days that ship with the repo
OWN_DAYS = ["lab_day", "the_desks_own_day"]   # days that do not: the small day every copy of the repo has in the tests, and one made here
NOT_A_ROUTING_TABLE = ("not json {", "[1, 2]", '"routes"', '{"routes": []}', "")
ROUTES_NOT_A_TABLE = ('{"routes": 5}', '{"routes": "none"}', '{"routes": [1]}')
META = "/api/meta"


# ---- GET /session ------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("origin", [None, f"http://{OWN}", f"http://localhost:{PORT}"])
def test_the_token_goes_to_a_page_of_this_server_or_to_no_page(client: TestClient, context: DeskContext, origin: str | None) -> None:
    answer = client.get("/api/session", headers={"Origin": origin} if origin else {})
    assert answer.status_code == 200
    assert answer.headers["content-type"] == JSON
    assert answer.json() == {"token": context.token}


@pytest.mark.parametrize("headers", [{"Origin": "https://evil.example"}, {"Origin": "null"}, {"Origin": f"http://127.0.0.1:{PORT + 1}"},
                                     {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}])
def test_the_token_never_goes_to_another_site(client: TestClient, context: DeskContext, headers: dict[str, str]) -> None:
    answer = client.get("/api/session", headers=headers)
    assert refused(answer, 403, "bad_origin") == "This request came from another site, so it was refused."
    assert context.token not in answer.text


def test_only_the_page_and_the_session_hold_the_token(client: TestClient, context: DeskContext) -> None:
    for path in ("/api/start", "/api/meta", "/api/version?day=practice", "/api/board?day=practice", "/api/nothing"):
        answer = client.get(path)
        assert context.token not in answer.text, path
        assert context.token not in str(answer.headers), path


# ---- GET /start --------------------------------------------------------------------------------------------------------------------
def test_the_places_that_run_need_no_token(client: TestClient) -> None:
    places = client.get("/api/start").json()["places"]
    assert places
    assert all(place["url"].startswith("http://") for place in places)


# ---- GET /meta and /version --------------------------------------------------------------------------------------------------------
def test_meta_says_the_mode_and_the_day_the_app_opened_on(client: TestClient, context: DeskContext) -> None:
    meta = client.get("/api/meta").json()
    assert meta["mode"] == context.mode
    assert meta["day"] in [day["name"] for day in meta["days"]]
    assert meta["problems"] == []


# ---- GET /meta, held to what is on disk and to the engine ---------------------------------------------------------------------------
def days_on_disk(root: Path) -> list[tuple[str, str]]:
    """(name, trading date) of each folder under inputs/, in name order, as the day's own file says it."""
    found = []
    for folder in sorted((root / "inputs").iterdir()):
        if folder.is_dir() and not folder.name.startswith("."):
            context = json.loads((folder / "context" / "run_context.json").read_text(encoding="utf-8"))
            found.append((folder.name, context["trading_date"]))
    return found


def a_day_of_the_desks_own(root: Path) -> None:
    shutil.copytree(root / "inputs" / "best_case", root / "inputs" / OWN_DAYS[1])


def owners_of_the_routing_table(root: Path) -> list[str]:
    """The owners of config/routing.json as the file lists them: each once, in the order of its routes."""
    routes = json.loads((root / "config" / "routing.json").read_text(encoding="utf-8"))["routes"]
    return list(dict.fromkeys(route["owner"] for route in routes.values()))


def test_every_folder_of_inputs_is_a_day_with_its_trading_date_in_name_order(client: TestClient, context: DeskContext) -> None:
    a_day_of_the_desks_own(context.root)
    shown = read(client, META)["days"]
    assert [(day["name"], day["trading_date"]) for day in shown] == days_on_disk(context.root)
    assert [day["name"] for day in shown] == sorted(SHIPPED + OWN_DAYS)


def test_a_day_has_a_run_when_its_evidence_sheet_is_there(client: TestClient, context: DeskContext) -> None:
    assert [day["name"] for day in read(client, META)["days"] if day["has_run"]] == []
    run_checks(context)
    days = read(client, META)["days"]
    assert [day["has_run"] for day in days] == [(context.root / "runs" / day["name"] / "evidence.json").is_file() for day in days]
    assert [day["name"] for day in days if day["has_run"]] == ["practice"]


def test_a_day_that_ships_with_the_repo_is_a_sample_with_a_sentence_and_one_of_the_desks_own_is_neither(client: TestClient,
                                                                                                          context: DeskContext) -> None:
    a_day_of_the_desks_own(context.root)
    rows = {day["name"]: (day["sample"], day["about"]) for day in read(client, META)["days"]}
    assert {name: rows[name] for name in SHIPPED} == {name: (True, ABOUT[name]) for name in SHIPPED}
    assert [name for name in SHIPPED if not ABOUT[name].strip()] == []
    assert {name: rows[name] for name in OWN_DAYS} == dict.fromkeys(OWN_DAYS, (False, None))


def test_the_states_are_the_seven_in_the_engines_order(client: TestClient) -> None:
    shown = read(client, META)["states"]
    assert shown == THE_SEVEN
    assert shown == list(ALL_STATES)


def test_the_owners_are_the_routing_tables_each_once_in_the_order_of_its_routes(client: TestClient, context: DeskContext) -> None:
    shown = read(client, META)["owners"]
    assert shown == owners_of_the_routing_table(context.root)
    assert len(shown) > 1
    assert len(shown) == len(set(shown))


def test_a_route_added_to_the_table_adds_its_owner_after_the_others(client: TestClient, context: DeskContext) -> None:
    path = context.root / "config" / "routing.json"
    table = json.loads(path.read_text(encoding="utf-8"))
    before = read(client, META)["owners"]
    table["routes"]["zz_a_new_route"] = dict(next(iter(table["routes"].values())), owner="A New Owner")
    path.write_text(json.dumps(table), encoding="utf-8")
    assert read(client, META)["owners"] == [*before, "A New Owner"]


def owners_are_null_and_one_sentence_says_why(client: TestClient, context: DeskContext, text: str) -> None:
    """The routing file holds `text`: the page still opens, and its owners are null, never an empty list."""
    (context.root / "config" / "routing.json").write_text(text, encoding="utf-8")
    shown = read(client, META)
    assert shown["owners"] is None
    said = [problem["sentence"] for problem in shown["problems"] if problem["part"] == "owners"]
    assert len(said) == 1, shown["problems"]
    assert "routing.json" in said[0]
    assert said[0].endswith("."), said[0]
    assert "Traceback" not in said[0]


@pytest.mark.parametrize("text", NOT_A_ROUTING_TABLE)
def test_a_file_that_is_not_a_routing_table_gives_null_owners_and_one_plain_sentence(client: TestClient, context: DeskContext,
                                                                                     text: str) -> None:
    owners_are_null_and_one_sentence_says_why(client, context, text)


@pytest.mark.parametrize("text", ROUTES_NOT_A_TABLE)
def test_routes_that_are_not_a_table_are_said_in_the_same_way_and_do_not_stop_the_page(client: TestClient, context: DeskContext,
                                                                                       text: str) -> None:
    owners_are_null_and_one_sentence_says_why(client, context, text)


def test_a_routing_table_that_is_gone_is_said_the_same_way_and_the_rest_of_the_answer_is_there(client: TestClient,
                                                                                              context: DeskContext) -> None:
    (context.root / "config" / "routing.json").unlink()
    shown = read(client, META)
    assert shown["owners"] is None
    assert "routing.json" in " ".join(problem["sentence"] for problem in shown["problems"] if problem["part"] == "owners")
    assert shown["states"] == THE_SEVEN
    assert [day["name"] for day in shown["days"]] == sorted(SHIPPED + OWN_DAYS[:1])


# ---- GET /version ------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize(("day", "status", "code"), not_a_day("../inputs", "", "a%20b", "practice%2F.."))
def test_a_day_that_is_not_one_is_refused(client: TestClient, day: str, status: int, code: str) -> None:
    refused(client.get(f"/api/version?day={day}"), status, code)


def test_the_version_is_the_days_and_moves_with_nothing_read(client: TestClient) -> None:
    first = client.get("/api/version?day=practice").json()["version"]
    client.get("/api/meta")
    assert client.get("/api/version?day=practice").json()["version"] == first
    assert client.get("/api/version").json()["version"] == first      # the App opened on practice


# ---- GET /version, held to everything a screen shows ---------------------------------------------------------------------------------
# A short text that changes when anything the screens show for the day changes, and not otherwise.
VERSION = re.compile(r"[0-9a-f]{8,40}")       # hex alone: it holds nothing of this machine, no / and no \
BORROW = "borrow.min_approval_ratio"
NOBODY_YET = "Ben Okoye"                       # a person the desk has not saved yet
READS = ("/api/morning", "/api/board", "/api/feedback", "/api/logs", "/api/evals", "/api/pipeline", "/api/controls", "/api/meta",
         "/api/desk")


def version_of(client: TestClient, day: str = "practice") -> str:
    """The version of a day, from an answer that holds it and nothing else."""
    answer = done(client.get(f"/api/version?day={day}"))
    assert sorted(answer) == ["version"]
    version: str = answer["version"]
    return version


def test_the_version_is_a_short_text_that_stays_while_nothing_changes_and_is_the_mornings(client: TestClient) -> None:
    first = version_of(client)
    assert VERSION.fullmatch(first), first
    assert [version_of(client) for _ in range(3)] == [first] * 3
    assert done(client.get("/api/morning?day=practice"))["version"] == first


def test_a_day_with_no_run_has_a_version_too_and_it_moves_when_the_run_is_made(client: TestClient, context: DeskContext) -> None:
    before = version_of(client, "best_case")
    assert version_of(client, "best_case") == before
    run_checks(context, "best_case")
    assert version_of(client, "best_case") != before


A_NOTE = {"day": "practice", "about": {"kind": "market", "id": "XLON"}, "text": "Seen.", "by": ANALYST}
A_LIMIT = {"key": BORROW, "value": 0.85, "by": ANALYST}
A_LIMIT_REFUSED = {"key": BORROW, "value": 5, "by": ANALYST}
A_PERSON = {"name": NOBODY_YET, "role": "engineer", "by": NOBODY_YET}
A_CALL_OF_THE_AGENTS = json.dumps({"ts": "2026-11-04T07:46:00Z", "tool": "Read"}) + "\n"


def changes_a_screen_shows(client: TestClient, context: DeskContext) -> list[tuple[str, Callable[[], object]]]:
    """(what it is, the change) for each change a screen shows, in the order a morning makes them, each sent as the page sends it."""
    root = context.root

    def sent(method: str, path: str, body: dict[str, Any]) -> Callable[[], object]:
        return lambda: done(change(client, context, method, path, body))

    def decide() -> object:
        draft = done(client.get("/api/morning?day=practice"))["decide"]["drafts"][0]
        body = {"day": "practice", "draft": draft["name"], "decision": "rejected", "by": ANALYST, "sha256": draft["sha256"]}
        return done(change(client, context, "POST", "/api/drafts/decision", body))

    def hold() -> object:
        london = next(market for market in done(client.get("/api/board?day=practice"))["markets"] if market["mic"] == "XLON")
        body = {"day": "practice", "market": "XLON", "decision": "hold", "by": TRADER, "digest": london["digest"]}
        return done(change(client, context, "POST", "/api/board/decision", body))

    def refusal() -> object:
        return refused(change(client, context, "PUT", "/api/settings", A_LIMIT_REFUSED), 400, "bad_setting")

    return [("the agents' findings", lambda: write_findings(root)), ("a draft", lambda: write_draft(root)),
            ("the number check", lambda: passed_cite_check(root)), ("a decision", decide),
            ("a note", sent("POST", "/api/notes", A_NOTE)), ("a limit", sent("PUT", "/api/settings", A_LIMIT)),
            ("a person", sent("PUT", "/api/desk", A_PERSON)), ("hold or trade", hold),
            ("a refusal, which is a line of the desk log", refusal),
            ("a call of the agents", lambda: (root / "runs" / ".activity.jsonl").write_text(A_CALL_OF_THE_AGENTS, encoding="utf-8")),
            ("a file of feedback", lambda: (root / "feedback" / "a_file.md").write_text("A line.\n", encoding="utf-8"))]


def test_the_version_moves_with_everything_a_screen_shows(client: TestClient, context: DeskContext) -> None:
    save_the_desk(context.root)
    run_checks(context)
    seen = [version_of(client)]
    for what, make in changes_a_screen_shows(client, context):
        make()
        seen.append(version_of(client))
        assert seen[-1] != seen[-2], what
    assert len(set(seen)) == len(seen)


def set_with_the_engines_own_command(context: DeskContext) -> None:
    """A limit set with the engine's own `set`, as in a terminal: it writes config/thresholds.json and no line of the desk log. The file is
    named in full, so that the command can reach no copy of the repo but the sandbox's."""
    thresholds = context.root / "config" / "thresholds.json"
    assert context.sandbox.folder in thresholds.parents
    code, out = support.run_cli("set", BORROW, "0.85", "--by", ANALYST, "--why", "tested", "--config", str(thresholds))
    assert code == 0, out


def a_person_put_in_by_hand(context: DeskContext) -> None:
    """A person put in config/people.json by hand, and not through a screen."""
    path = context.root / "config" / "people.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["people"].append({"name": NOBODY_YET, "role": "engineer", "codes": True, "set_at": "2026-11-04T07:50:00Z", "story_at": "07:50"})
    path.write_text(json.dumps(saved, indent=2) + "\n", encoding="utf-8")


def the_job_card_changed(context: DeskContext) -> None:
    """One number of the job card, agent.json, changed in the file."""
    path = context.root / "agent.json"
    card = json.loads(path.read_text(encoding="utf-8"))
    card["job"]["minutes_today"] += 30
    path.write_text(json.dumps(card, indent=2) + "\n", encoding="utf-8")


def a_file_of_feedback(context: DeskContext) -> None:
    """A file the desk left under feedback/."""
    (context.root / "feedback" / "another_file.md").write_text("A line.\n", encoding="utf-8")


def the_memory_a_person_approved(context: DeskContext) -> None:
    """The day's memory, memory/practice.json, changed by a person (GET /feedback shows it as `memory`)."""
    path = context.root / "memory" / "practice.json"
    memory = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(dict(memory, open_issues=[])) + "\n", encoding="utf-8")


def a_scheduler_started_in_a_terminal(context: DeskContext) -> None:
    """runs/schedule.lock taken by the engine's own lock, as `python3 -m premarket schedule start` takes it in a terminal (GET /scheduler
    shows it running)."""
    schedule.Lock(context.root / "runs" / "schedule.lock").acquire()


@pytest.mark.parametrize("make", [set_with_the_engines_own_command, a_person_put_in_by_hand, the_job_card_changed, a_file_of_feedback,
                                  the_memory_a_person_approved, a_scheduler_started_in_a_terminal])
def test_the_version_moves_for_a_change_that_leaves_no_line_on_the_desk_log(client: TestClient, context: DeskContext,
                                                                            make: Callable[[DeskContext], None]) -> None:
    save_the_desk(context.root)
    run_checks(context)
    before, lines = version_of(client), desk_log(context.root)
    make(context)
    assert desk_log(context.root) == lines, "this change is meant to leave the desk log as it was"
    assert version_of(client) != before


def test_reading_never_moves_the_version(client: TestClient, context: DeskContext) -> None:
    run_checks(context)
    first = version_of(client)
    for path in READS:
        done(client.get(path))
    assert version_of(client) == first


def test_in_real_mode_the_version_moves_when_a_decision_is_recorded_on_the_repo(real_client: TestClient) -> None:
    context: DeskContext = real_client.app.state.context
    save_the_desk(context.root)
    morning_to_decide(context)
    before = version_of(real_client)
    draft = done(real_client.get("/api/morning?day=practice"))["decide"]["drafts"][0]
    body = {"day": "practice", "draft": draft["name"], "decision": "rejected", "by": ANALYST, "sha256": draft["sha256"]}
    done(change(real_client, context, "POST", "/api/drafts/decision", body))
    assert version_of(real_client) != before
