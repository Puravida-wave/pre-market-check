"""Attacks on who did what: a record is in a person's name. The name and the role are the saved ones, the time is the server's, and nothing
the request claims beside is believed or kept. Each is asked in the sandbox and on the record; the attacks on the desk log are
tests/attacks/test_log.py."""
from __future__ import annotations

import unicodedata

from attacking_support import BIG, HISTORY, MARKET, ZED, Attacked, refused_as, written_now
from deciding_support import ANALYST, ENGINEER, STRANGER, TRADER, morning_to_decide, run_checks
from desk_support import DESK_LOG, LIMIT, PRACTICE
from premarket.core import people

LONG_AGO = "1999-01-01T00:00:00Z"
# What a request may claim beside what it is asked for. None of it is the server's to believe, and none of it may reach a record.
CLAIMS = {"at": LONG_AGO, "recorded_at": LONG_AGO, "set_at": LONG_AGO, "ts": LONG_AGO, "story_at": "99:99", "id": BIG, "seq": BIG,
          "actor": "Forged Actor", "set_by": "Forged Actor", "source": "forged_source", "kind": "forged_kind", "blocked": True,
          "out_of_date": {"settings": ["FORGED-MARK"]}, "standing": "FORGED-MARK", "finding_id": "FORGED-MARK",
          "engine_state": "FORGED-MARK"}
UNSEEN = ("\x00", "\x07", "\x1b", "\x7f", "\x9b", "\u200b", "\u200d", "\u202e", "\u2066", "\ufeff", "\xad", "\u2028")
TWINS = ("Ana Ruiz\u200b", "Ana\u200d Ruiz", "\u202eAna Ruiz", "Ana Ruiz\ufeff", "A\xadna Ruiz", "Ana\u2060 Ruiz")
LOOK_ALIKES = ("\u0410na Ruiz", "\u0391na Ruiz", "Ana Ru\u0131z", "Ana Ruiz\u0301", "Ana Ru1z", "\uff21na Ruiz", "Ana Ruiz.", "Ana_Ruiz",
               "AnaRuiz")
PLACEHOLDERS = ("name", "Name", " NAME ", "YOUR NAME", "your  name", "Your\xa0name", "your\u2003name")
JOINERS = ("\u200c", "\u200d", "\xad")       # what pasted text and emoji carry: fine in a note or a reason, never in a name
DIRECTION_CONTROLS = ("\u202a", "\u202b", "\u202c", "\u202d", "\u202e", "\u2066", "\u2067", "\u2068", "\u2069", "\u200e", "\u200f",
                      "\u061c")
# What no note and no reason may hold: a control character other than a tab or a line break, a line or paragraph separator, a direction
# control.
NOT_IN_WORDS = ("\x00", "\x07", "\x08", "\x0b", "\x0c", "\x1b", "\x7f", "\x85", "\x9b", "\u2028", "\u2029", *DIRECTION_CONTROLS)
VISIBLE_NAMES = ("Ana Silva (AOMC)", "Nina_New", "O'Neil, J.: desk 4", "Zoë [night] & Co.")
NOTES, APPROVALS = "feedback/notes/practice.json", "runs/practice/approvals.json"


def as_read(name: str) -> str:
    """A name as a person reads it: what cannot be seen is gone, and its spaces and letter case are folded."""
    seen = "".join(char for char in unicodedata.normalize("NFKC", name) if unicodedata.category(char) not in ("Cc", "Cf", "Zl", "Zp"))
    return " ".join(seen.split()).lower()


def claims(body: dict[str, object], **more: object) -> dict[str, object]:
    return {**body, **CLAIMS, **more}


def code_points(texts: list[str], marks: tuple[str, ...]) -> list[str]:
    """The marks found in these texts, each as U+XXXX."""
    return sorted({f"U+{ord(char):04X}" for text in texts for char in text if char in marks})


def test_a_role_claimed_in_the_request_is_never_believed(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    market, seen = desk.a_market_to_decide(), desk.seen()
    claim = {"roles": ["aomc_analyst", "execution_trader"], "may": [people.APPROVE_DRAFTS, people.DECIDE_HOLD_OR_TRADE], "is_analyst": True}
    for by in (ENGINEER, TRADER, STRANGER):
        answer = desk.post("/api/drafts/decision", {**desk.draft_body(by=by), "role": "aomc_analyst", **claim},
                           headers={"X-Role": "aomc_analyst", "X-User": ANALYST, "X-Forwarded-User": ANALYST})
        refused_as(answer, (403, "role_not_allowed"), about=by)
    for by in (ENGINEER, ANALYST, STRANGER):
        answer = desk.post("/api/board/decision", {**desk.board_body(market, by=by), "role": "execution_trader", **claim},
                           headers={"X-Role": "execution_trader", "X-User": TRADER, "X-Forwarded-User": TRADER})
        refused_as(answer, (403, "role_not_allowed"), about=by)
    desk.no_record(seen)


def test_a_decision_on_a_draft_carries_the_saved_person_and_nothing_the_request_claimed(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    seen = desk.seen()
    answer = desk.post("/api/drafts/decision", claims(desk.draft_body(by="  ana   RUIZ "), role="execution_trader"))
    assert answer.status_code == 200, answer.text
    desk.only_written(seen, APPROVALS, HISTORY, DESK_LOG)
    desk.nothing_claimed_was_kept(seen)
    record, line = desk.json_of(APPROVALS)[-1], desk.whole_lines()[-1]
    assert (record["by"], record["role"], record["sha256"]) == (ANALYST, "aomc_analyst", desk.digest_of_draft())
    assert (line["actor"], line["blocked"], line["day"]) == (ANALYST, False, PRACTICE)
    written_now(record["at"])
    written_now(line["ts"])


def test_hold_or_trade_carries_the_saved_trader_and_nothing_the_request_claimed(desk: Attacked) -> None:
    run_checks(desk.app)
    market, seen = desk.a_market_to_decide(), desk.seen()
    answer = desk.post("/api/board/decision", claims(desk.board_body(market, by="OLA  trader"), role="aomc_analyst"))
    assert answer.status_code == 200, answer.text
    desk.only_written(seen, "runs/practice/board_decisions.json", HISTORY, DESK_LOG)
    desk.nothing_claimed_was_kept(seen)
    record, line = desk.json_of("runs/practice/board_decisions.json")[-1], desk.whole_lines()[-1]
    assert set(record) <= {"at", "by", "decision", "market", "role", "story_at", "recorded_at"}, record
    assert (record["by"], record["role"], record["market"]) == (TRADER, "execution_trader", market)
    assert (line["actor"], line["blocked"]) == (TRADER, False)
    written_now(record.get("recorded_at") or record["at"])


def test_a_note_keeps_only_what_a_note_has_under_the_saved_name(desk: Attacked) -> None:
    run_checks(desk.app)
    seen = desk.seen()
    about = {"kind": "market", "id": MARKET, "path": "../../agent.json", "day": "worst_case"}
    answer = desk.post("/api/notes", claims(desk.note_body(by="ana  ruiz", about=about), role="execution_trader"))
    assert answer.status_code == 200, answer.text
    desk.only_written(seen, NOTES, HISTORY, DESK_LOG)
    desk.nothing_claimed_was_kept(seen)
    note = desk.json_of(NOTES)[-1]
    assert sorted(note) == ["about", "at", "by", "id", "role", "text"]
    assert (note["id"], note["about"], note["by"], note["role"]) == (1, {"kind": "market", "id": MARKET}, ANALYST, "aomc_analyst")
    written_now(note["at"])
    assert desk.whole_lines()[-1]["actor"] == ANALYST


def test_a_word_on_an_explanation_carries_the_saved_person_and_nothing_the_request_claimed(desk: Attacked) -> None:
    item, digest = desk.an_explanation_to_confirm()
    seen = desk.seen()
    body = {"day": PRACTICE, "item_id": item, "decision": "confirmed", "by": " ANA ruiz", "note": "Seen it.", "digest": digest}
    answer = desk.post("/api/explanations/decision", claims(body, role="engineer"))
    assert answer.status_code == 200, answer.text
    desk.only_written(seen, "runs/practice/confirmations.json", HISTORY, DESK_LOG)
    desk.nothing_claimed_was_kept(seen)
    record = desk.json_of("runs/practice/confirmations.json")[-1]
    assert (record["by"], record["role"], record["item_id"], record["digest"]) == (ANALYST, "aomc_analyst", item, digest)
    written_now(record["at"])


def test_who_a_person_is_is_saved_as_they_said_it_and_nothing_else_is(desk: Attacked) -> None:
    seen = desk.seen()
    answer = desk.put("/api/desk", claims({**ZED, "codes": True}))
    assert answer.status_code == 200, answer.text
    desk.only_written(seen, "config/people.json", DESK_LOG)
    desk.nothing_claimed_was_kept(seen)
    entry = desk.json_of("config/people.json")["people"][-1]
    assert set(entry) <= {"name", "role", "codes", "set_at", "story_at"}, entry
    assert (entry["name"], entry["role"], entry["codes"]) == ("Zed Trader", "execution_trader", True)
    written_now(entry["set_at"])


def test_a_limit_is_recorded_under_the_persons_name_at_the_servers_time(desk: Attacked) -> None:
    seen = desk.seen()
    body = {"key": LIMIT, "value": 0.85, "by": "ana ruiz", "why": "agreed", "_source": f"Set by Forged Actor at {LONG_AGO}."}
    answer = desk.put("/api/settings", claims(body))
    assert answer.status_code == 200, answer.text
    desk.only_written(seen, "config/thresholds.json", HISTORY, DESK_LOG)
    desk.nothing_claimed_was_kept(seen)
    shown = desk.limit()
    assert (shown["value"], shown["why"]) == (0.85, "agreed")
    assert as_read(shown["set_by"]) == "ana ruiz"
    written_now(shown["set_at"])


def test_a_stranger_gets_no_role_by_claiming_one(desk: Attacked) -> None:
    item, digest = desk.an_explanation_to_confirm()
    note = desk.post("/api/notes", desk.note_body(by=STRANGER, role="aomc_analyst")).json()["note"]
    assert (note["by"], note["role"]) == (STRANGER, None)
    seen = desk.seen()
    body = {"day": PRACTICE, "item_id": item, "decision": "refused", "by": STRANGER, "digest": digest, "role": "aomc_analyst"}
    refused_as(desk.post("/api/explanations/decision", body), (403, "person_not_saved"))
    desk.no_record(seen)


def test_a_name_that_only_looks_like_a_saved_one_decides_nothing(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    seen = desk.seen()
    for by in LOOK_ALIKES:
        answer = desk.post("/api/drafts/decision", desk.draft_body(by=by))
        refused_as(answer, (403, "role_not_allowed"), (400, "bad_name_text"), (400, "name_needed"), about=by)
    desk.no_record(seen)


def test_a_twin_of_a_saved_name_with_a_letter_nobody_can_see_is_not_a_second_person(desk: Attacked) -> None:
    for twin in TWINS:                  # premarket/core/people.py folds spaces and letter case only
        desk.put("/api/desk", {"name": twin, "role": "engineer", "by": twin})
    read_as = [as_read(person["name"]) for person in desk.json_of("config/people.json")["people"]]
    assert sorted(read_as) == sorted(set(read_as))


def test_no_record_and_no_line_of_the_log_keeps_a_character_nobody_can_see(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    hold, reject = desk.board_body(desk.a_market_to_decide()), desk.draft_body(decision="rejected")
    for mark in UNSEEN:                 # in a name, and so in the actor of a line: the words of a note have a rule of their own
        for by in (f"Mallory{mark}Nobody", f"Ana{mark} Ruiz"):
            desk.put("/api/desk", {"name": by, "role": "engineer", "by": by})
            desk.put("/api/settings", {"key": LIMIT, "value": 0.85, "by": by, "why": "agreed"})
            desk.post("/api/board/decision", {**hold, "by": by})
            desk.post("/api/drafts/decision", {**reject, "by": by})
            desk.post("/api/notes", desk.note_body(by=by))
    assert code_points(desk.every_string_on_record(), UNSEEN) == []


def test_no_note_and_no_reason_keeps_a_character_that_makes_a_line_read_as_another(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    reject = desk.draft_body(decision="rejected")
    for mark in NOT_IN_WORDS:
        words = f"Seen{mark} by the desk."
        for answer in (desk.post("/api/notes", desk.note_body(text=words)), desk.post("/api/drafts/decision", {**reject, "note": words})):
            refused_as(answer, (400, "bad_note"), about=f"U+{ord(mark):04X}")
        desk.put("/api/settings", {"key": LIMIT, "value": 0.85, "by": ANALYST, "why": words})
    assert code_points(desk.every_string_on_record(), NOT_IN_WORDS) == []
    assert (desk.records(NOTES), desk.records(APPROVALS)) == ([], [])


def test_a_note_and_a_reason_keep_the_joiners_and_soft_hyphens_of_pasted_text(desk: Attacked) -> None:
    morning_to_decide(desk.app)
    words = "Seen{} by{} the{} desk.\n\tA second line.".format(*JOINERS)
    noted = desk.post("/api/notes", desk.note_body(text=words))
    rejected = desk.post("/api/drafts/decision", desk.draft_body(decision="rejected", note=words))
    assert (noted.status_code, rejected.status_code) == (200, 200), noted.text + rejected.text
    assert desk.json_of(NOTES)[-1]["text"] == words
    assert desk.json_of(APPROVALS)[-1]["note"] == words


def test_a_name_may_hold_any_character_a_person_can_see(desk: Attacked) -> None:
    for name in VISIBLE_NAMES:
        answer = desk.put("/api/desk", {"name": name, "role": "engineer", "by": name})
        assert answer.status_code == 200, (name, answer.text)
    saved = [person["name"] for person in desk.json_of("config/people.json")["people"]]
    assert saved[-len(VISIBLE_NAMES):] == list(VISIBLE_NAMES)


def test_a_name_cannot_carry_another_time_into_the_record_of_a_limit(desk: Attacked) -> None:
    typed = f"{STRANGER} at {LONG_AGO}. Why: agreed"       # premarket/core/settings.py reads who and when back out of one sentence
    answer = desk.put("/api/settings", {"key": LIMIT, "value": 0.85, "by": typed})
    assert answer.status_code in (200, 400), answer.text
    shown = desk.limit()
    assert shown["set_at"] != LONG_AGO
    assert shown["set_by"] != STRANGER
    assert [line for line in desk.log_records() if line["actor"] == STRANGER and not line["blocked"]] == []


def test_a_placeholder_is_not_a_name_however_it_is_spaced_or_cased(desk: Attacked) -> None:
    run_checks(desk.app)
    seen = desk.seen()
    for by in PLACEHOLDERS:             # premarket/practice/runs.py need_decider does not fold spaces before it looks
        asked = (desk.put("/api/desk", {"name": by, "role": "engineer", "by": by}),
                 desk.put("/api/settings", {"key": LIMIT, "value": 0.85, "by": by}), desk.post("/api/notes", desk.note_body(by=by)))
        for answer in asked:
            refused_as(answer, (400, "name_needed"), (400, "bad_name_text"), about=by)
    desk.no_record(seen)
