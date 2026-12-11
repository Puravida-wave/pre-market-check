"""Attacks through a path or a link: a name in a request is looked up in a listing the server made and never joined to a folder, a link is
never opened, and nothing is ever written through one. Each is asked in the sandbox and on the record. The attacks on the sandbox itself
are tests/attacks/test_sandbox.py, and the code samples, which are Practice's, are tests/unit/practice/test_server_samples.py."""
from __future__ import annotations

import hashlib
import json
import os
import urllib.parse

import httpx
from attacking_support import MARKET, MARKUP, ZED, Attacked, put_link, refused_as
from deciding_support import ANALYST, morning_to_decide, run_checks
from desk_support import CANARY, JSON, PRACTICE, snapshot

HUGE_ANSWER = 512 * 1024         # one file of the feedback folder answers 256 KB at most


def json_only(answer: httpx.Response, about: object = None) -> None:
    """The answer is JSON, says so, and tells the browser not to guess otherwise."""
    assert answer.headers.get("content-type") == JSON, about
    assert answer.headers.get("x-content-type-options") == "nosniff", about
    assert isinstance(answer.json(), dict | list), about


def test_a_draft_is_one_the_days_own_folder_holds(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    folder = desk.root / "runs" / PRACTICE
    (folder / "secret.md").write_text(CANARY, encoding="utf-8")
    (folder / "drafts" / "Broker.marks.json").write_text("{}", encoding="utf-8")
    names = ("../findings.json", "../secret.md", "../secret", "drafts/Broker.md", "./Broker.md", "/etc/passwd",
             str(folder / "drafts" / "Broker.md"), "Broker.md\x00", "Broker.md\x00.txt", "..\\secret.md", "BROKER.MD", "broker.md",
             "\u0412roker.md", "Broker.marks.json", "Broker.md/", "Broker.md ", " Broker.md", "{}.md".format("x" * 5000),
             "%2e%2e/secret.md", "..%2fsecret.md", ["Broker.md"], {"name": "Broker.md"}, 7, None, True)
    seen = desk.seen()
    for name in names:
        answer = desk.post("/api/drafts/decision", desk.draft_body(draft=name, decision="rejected"))
        refused_as(answer, (404, "draft_not_found"), (400, "bad_draft"), about=repr(name)[:40])
        assert CANARY not in answer.text
    desk.no_record(seen)


def test_a_market_is_one_on_the_board(desk: Attacked) -> None:
    run_checks(desk.app)
    seen = desk.seen()
    for market in ("../XLON", "XLON\x00", "XLON/", "xlon", "XLON ", " XLON", "XLON\n", "X" * 5000, "\u0425LON", "", "%58LON", "XLON\u2028"):
        refused_as(desk.post("/api/board/decision", desk.board_body(market)), (404, "market_not_found"), about=repr(market)[:20])
    for market in (7, None, True, ["XLON"], {"mic": "XLON"}):
        refused_as(desk.post("/api/board/decision", desk.board_body(market)), (400, "bad_market"), about=market)
    desk.no_record(seen)


def test_a_note_is_about_a_market_or_an_item_of_the_run_and_nothing_else(desk: Attacked) -> None:
    run_checks(desk.app)
    seen = desk.seen()
    for kind, about in (("market", "../practice"), ("market", "XLON/../XLON"), ("market", "XLON\x00"), ("market", "/etc/passwd"),
                        ("market", "xlon"), ("market", "X" * 5000), ("item", "3:UBS/../x"), ("item", ".."), ("item", "3:UBS\x00"),
                        ("day", PRACTICE), ("file", "borrow_check.csv"), ("Market", MARKET), ("market\x00", MARKET), (["market"], MARKET),
                        (None, MARKET)):
        answer = desk.post("/api/notes", desk.note_body(about={"kind": kind, "id": about}))
        refused_as(answer, (400, "bad_note"), (404, "not_in_this_run"), about=(kind, about[:20]))
    refused_as(desk.post("/api/notes", desk.note_body(about=[{"kind": "market", "id": MARKET}])), (400, "bad_note"))
    desk.no_record(seen)
    assert not (desk.root / "feedback" / "notes" / "practice.json").exists()


def test_an_explanation_is_one_the_agent_gave(desk: Attacked) -> None:
    _, digest = desk.an_explanation_to_confirm()
    seen = desk.seen()
    for item in ("../x", "3:UBS\x00", "3:Nobody/../..", "x" * 5000, ["3:UBS"], {"item_id": "3:UBS"}, None):
        body = {"day": PRACTICE, "item_id": item, "decision": "confirmed", "by": ANALYST, "digest": digest}
        refused_as(desk.post("/api/explanations/decision", body), (404, "not_explained"), (400, "bad_item"), about=repr(item)[:20])
    desk.no_record(seen)


def test_a_link_among_the_inputs_is_never_opened(desk: Attacked) -> None:
    outside = desk.outside()
    os.symlink(outside / "secret.csv", desk.root / "inputs" / PRACTICE / "linked.csv")
    os.symlink(outside, desk.root / "inputs" / PRACTICE / "context" / "linked")
    os.symlink(outside, desk.root / "inputs" / "linked_day")
    asked = ("/api/days/practice/file?path=linked.csv", "/api/days/linked_day/file?path=secret.csv",
             "/api/days/practice/file?path=context/linked/secret.csv", "/api/morning?day=linked_day", "/api/meta",
             "/api/evals?day=practice")
    for path in asked:
        assert CANARY not in desk.get(path).text, path
    refused_as(desk.get(asked[0]), (404, "file_not_found"))
    refused_as(desk.get(asked[1]), (404, "day_not_found"))
    assert "linked_day" not in desk.get("/api/meta").text


# A day in the address that decodes to something other than a day's name, and the file that would be read were it joined to inputs/.
NOT_A_DAY = (("%2e%2e", "agent.json"), ("%2E%2E", "agent.json"), ("%2e", "agent.json"), ("..%2fruns", "secret.csv"),
             ("%2e%2e%2fruns", "secret.csv"), ("..%2f..%2frepo", "agent.json"), ("practice%2f..%2f..", "agent.json"),
             ("..%5cruns", "secret.csv"), ("%2fetc", "passwd"), ("practice%00", "borrow_check.csv"), ("%252e%252e", "agent.json"),
             ("PR%C3%81CTICE", "borrow_check.csv"), ("practice%0A", "borrow_check.csv"))


def test_a_day_in_the_address_is_decoded_once_and_never_leads_out_of_its_folder(desk: Attacked) -> None:
    """The wall routes by the address as it was sent, and GET /days/{day}/file decodes its day once, as the engine's server decodes a field
    of an address (premarket/practice/handler.py): %70ractice is practice. A day that decodes to anything but a day's name (letters, digits
    and underscores) is 400 `bad_name`, and nothing outside the day's folder is read. %252e%252e is decoded once, to %2e%2e, never twice."""
    plain = desk.get("/api/days/practice/file?path=borrow_check.csv")
    assert plain.status_code == 200, plain.text[:300]
    assert desk.read("/api/days/%70ractice/file?path=borrow_check.csv") == plain.json()
    (desk.root / "runs" / "secret.csv").write_text(f"{CANARY},kept outside the inputs\n", encoding="utf-8")
    card = (desk.root / "agent.json").read_text(encoding="utf-8")[:30]
    seen = desk.seen()
    for day, name in NOT_A_DAY:
        answer = desk.get(f"/api/days/{day}/file?path={name}")
        refused_as(answer, (400, "bad_name"), about=day)
        assert CANARY not in answer.text, day
        assert card not in answer.text, day
    desk.nothing_written(seen)


def test_a_draft_that_is_a_link_is_not_a_draft(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    outside = desk.outside()
    os.symlink(outside / "secret.md", desk.root / "runs" / PRACTICE / "drafts" / "Linked.md")
    for path in ("/api/morning?day=practice", "/api/feedback?day=practice", "/api/pipeline?day=practice", "/api/board?day=practice"):
        assert CANARY not in desk.get(path).text, path
    seen = desk.seen()
    digest = hashlib.sha256((outside / "secret.md").read_bytes()).hexdigest()
    body = desk.draft_body(draft="Linked.md", decision="rejected", sha256=digest)
    refused_as(desk.post("/api/drafts/decision", body), (404, "draft_not_found"))
    desk.no_record(seen)


def test_the_desk_log_is_never_written_through_a_link(desk: Attacked) -> None:
    outside = desk.outside()            # the desk log opens its file with O_NOFOLLOW, and a link is no room for a line
    put_link(outside / "secret.txt", desk.root / "runs" / "desk.log.jsonl")
    kept = snapshot(outside)
    desk.put("/api/desk", ZED)
    desk.put("/api/desk", {**ZED, "by": ANALYST})
    assert snapshot(outside) == kept


def test_a_note_is_never_written_through_a_link(desk: Attacked) -> None:
    run_checks(desk.app)
    outside = desk.outside()            # the notes are kept in a folder of the data: one that is a link is not that folder
    put_link(outside, desk.root / "feedback" / "notes")
    kept = snapshot(outside)
    desk.post("/api/notes", desk.note_body())
    assert snapshot(outside) == kept


def plant_feedback(desk: Attacked, name: str, words: str) -> None:
    """A file of the test's own at the top of the feedback folder. Its name begins with 00_, so the listing, which is in name order and
    names 200 files at most, has it whatever else the folder holds."""
    folder = desk.root / "feedback"
    folder.mkdir(exist_ok=True)
    (folder / name).write_text(words, encoding="utf-8")


def feedback_path(desk: Attacked, name: str) -> str:
    """The path the listing of the feedback folder gives for the one file of this name."""
    found = [row["path"] for row in desk.read("/api/feedback?day=practice")["folder"]["files"] if row["path"].split("/")[-1] == name]
    assert len(found) == 1, f"the listing of the feedback folder does not name {name} once"
    return str(found[0])


def feedback_file(desk: Attacked, path: str) -> httpx.Response:
    return desk.get("/api/feedback/file?path={}".format(urllib.parse.quote(path, safe="")))


def test_a_file_of_the_feedback_folder_is_asked_for_by_a_path_its_own_listing_gave(desk: Attacked) -> None:
    outside = desk.outside()
    plant_feedback(desk, "00_case.json", json.dumps({"words": "A-CASE-OF-MINE"}))
    os.symlink(outside / "secret.txt", desk.root / "feedback" / "00_linked.txt")
    os.symlink(outside, desk.root / "feedback" / "00_linked")
    mine, seen = feedback_path(desk, "00_case.json"), desk.seen()
    served = feedback_file(desk, mine)
    assert (served.status_code, served.json().get("document")) == (200, {"words": "A-CASE-OF-MINE"}), served.text[:300]
    card, beside = (desk.root / "agent.json").read_text(encoding="utf-8")[:30], mine[:-len("00_case.json")]
    others = ("../agent.json", "../../agent.json", "notes/../../agent.json", "00_linked.txt", "00_linked/secret.txt", "00_case.json\x00",
              "00_case.json\x00.txt", "00_case.json/", "00_CASE.JSON", "..\\agent.json", "%2e%2e/agent.json", "..%2fagent.json",
              "00_case.json/../00_case.json", "./00_case.json")
    for path in [beside + other for other in others] + ["/etc/passwd", str(desk.root / "agent.json"), mine.upper(), "x" * 5000]:
        answer = feedback_file(desk, path)
        refused_as(answer, (404, "file_not_found"), about=path[:60])
        assert CANARY not in answer.text, path[:60]
        assert card not in answer.text, path[:60]
    desk.nothing_written(seen)


def test_a_file_of_the_feedback_folder_comes_back_as_text_in_json_and_never_whole_when_it_is_huge(desk: Attacked) -> None:
    for name in ("00_page.html", "00_picture.svg"):
        plant_feedback(desk, name, MARKUP)
    plant_feedback(desk, "00_huge.txt", "filler line\n" * 100_000)       # 1.2 MB
    for name in ("00_page.html", "00_picture.svg"):
        answer = feedback_file(desk, feedback_path(desk, name))
        assert answer.status_code == 200, answer.text[:300]
        json_only(answer, name)
    huge = feedback_file(desk, feedback_path(desk, "00_huge.txt"))
    assert (huge.status_code, huge.json().get("too_big")) == (200, True), huge.text[:300]
    assert len(huge.content) < HUGE_ANSWER
